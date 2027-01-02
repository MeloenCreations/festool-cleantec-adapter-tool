#!/usr/bin/env python3
"""Write a vacuum adapter OpenSCAD file, or rebuild the web tool."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import unicodedata
import zlib
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCAD_PATH = ROOT / "scad" / "cleantec_adapter.scad"
PAGE_TEMPLATE = ROOT / "web" / "page.template.html"
INDEX_PATH = ROOT / "index.html"
PLACEHOLDER = "___SCAD_SOURCE___"
GEOMETRY_PLACEHOLDER = "___GEOMETRY_JSON___"
PRESETS_PLACEHOLDER = "___PRESETS_JSON___"
SELLER_PLACEHOLDER = "___SELLER_JSON___"
CATALOG_PLACEHOLDER = "___CATALOG_JSON___"
SHIPPING_PLACEHOLDER = "___SHIPPING_JSON___"
BASE_PREFIX_PLACEHOLDER = "___BASE_PREFIX___"
SEO_HEAD_PLACEHOLDER = "___SEO_HEAD___"
HTML_LANG_PLACEHOLDER = "___HTML_LANG___"
LANGUAGE_MENU_PLACEHOLDER = "___LANGUAGE_MENU___"
LANGUAGE_MENU_CSS_PLACEHOLDER = "___LANGUAGE_MENU_CSS___"
PRESETS_PATH = ROOT / "presets.json"
SHIPPING_PATH = ROOT / "shipping.json"
DEFAULT_SELLER = {
    "company_name": "MeloenCreations",
    "owner_name": "Jeroen Schipper",
    "address": "Loosduinseweg 495a, 2571 AG Den Haag, Nederland",
    "kvk": "42138346",
    "btw_id": "NL004447993B36",
    "support_email": "contact@meloencreations.com",
    "carrier": "PostNL",
    "fit_window_days": 30,
}
SERVE_HOST = "127.0.0.1"
SERVE_PORT = 8765
RENDER_LOCK = threading.Lock()
PRINT_ALLOWANCE = 0.2
LEAD_IN_CHAMFER = 0.8
RENDER_TIMEOUT_SECONDS = 60
WATERMARK_BRAND = "MeloenCreations"
WATERMARK_URL = "https://vacuumadapter.com/"
WATERMARK_VERSION = "MC-VAC-1"
WATERMARK_MAGIC = b"MCWM1:"
TOP_STYLES = ("cleantec", "dyson", "tube")
STOPPER_SIDES = ("none", "inside", "outside", "both")
CLEANTEC_OD = 44.5
CLEANTEC_H = 45.4
CLEANTEC_EXIT_D = 32.0
DYSON_OD = 34.1
DYSON_ID = 28.5
DYSON_H = 32.0

PARAM_PATTERNS = {
    "top_style": re.compile(r'^top_style = "[^"]+";', re.M),
    "top_diameter": re.compile(r"^top_diameter = [^;]+;", re.M),
    "top_measurement": re.compile(r'^top_measurement = "[^"]+";', re.M),
    "top_wall_length": re.compile(r"^top_wall_length = [^;]+;", re.M),
    "diameter": re.compile(r"^diameter = [^;]+;", re.M),
    "measurement": re.compile(r'^measurement = "[^"]+";', re.M),
    "optimize_print": re.compile(r"^optimize_print = [^;]+;", re.M),
    "print_allowance": re.compile(r"^print_allowance = [^;]+;", re.M),
    "wall_length": re.compile(r"^wall_length = [^;]+;", re.M),
    "wall_thickness": re.compile(r"^wall_thickness = [^;]+;", re.M),
    "alignment": re.compile(r'^alignment = "[^"]+";', re.M),
    "angle": re.compile(r"^angle = [^;]+;", re.M),
    "stopper_side": re.compile(r'^stopper_side = "[^"]+";', re.M),
    "stopper_length": re.compile(r"^stopper_length = [^;]+;", re.M),
    "stopper_height": re.compile(r"^stopper_height = [^;]+;", re.M),
    "lead_in_chamfer": re.compile(r"^lead_in_chamfer = [^;]+;", re.M),
    "top_label": re.compile(r'^top_label = "[^"]*";', re.M),
    "bottom_label": re.compile(r'^bottom_label = "[^"]*";', re.M),
}


def sanitize_scad_label(raw: str | None, max_len: int = 20) -> str:
    """Return an OpenSCAD-safe ASCII engraving label (quotes/backslashes stripped)."""
    if not raw:
        return ""
    norm = unicodedata.normalize("NFKD", str(raw).strip())
    ascii_str = norm.encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^A-Za-z0-9 .+\-_/]+", " ", ascii_str)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:max_len].strip()


def default_end_labels(
    top_style: str,
    top_diameter: float,
    diameter: float,
) -> tuple[str, str]:
    """Derive clean size/connector engraving labels when none are explicitly given."""
    def fmt_mm(val: float) -> str:
        rounded = round(float(val), 1)
        if abs(rounded - round(rounded)) < 1e-6:
            return f"{int(round(rounded))}mm"
        return f"{rounded:.1f}mm"

    if top_style == "cleantec":
        top_lbl = "FESTOOL D27"
    elif top_style == "dyson":
        top_lbl = "DYSON V6"
    else:
        top_lbl = fmt_mm(top_diameter)
    bottom_lbl = fmt_mm(diameter)
    return top_lbl, bottom_lbl


def fmt(value: float) -> str:
    if not math.isfinite(value):
        raise ValueError("Values must be finite numbers.")
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return text if text not in ("", "-0") else "0"


def tube_diameters(diameter: float, measurement: str, thickness: float) -> tuple[float, float]:
    if measurement == "outer":
        return diameter - 2 * thickness, diameter
    if measurement == "inner":
        return diameter, diameter + 2 * thickness
    raise ValueError('measurement must be "inner" or "outer".')


def eased_diameter(
    diameter: float,
    measurement: str,
    optimize: bool,
    print_allowance: float = PRINT_ALLOWANCE,
) -> float:
    if not optimize:
        return diameter
    eased = diameter - print_allowance if measurement == "outer" else diameter + print_allowance
    if eased <= 0:
        raise ValueError(
            "The print allowance removes the whole diameter. Reduce the allowance or turn optimization off."
        )
    return eased


def top_dims(
    top_style: str,
    top_diameter: float,
    top_measurement: str,
    top_length: float,
    thickness: float,
    optimize: bool,
    print_allowance: float = PRINT_ALLOWANCE,
) -> tuple[float, float, float]:
    """Return (outer diameter, exit / inner diameter, height) for the top end."""
    if top_style == "cleantec":
        # Female socket: open the exit bore; outer shell stays nominal.
        exit_d = CLEANTEC_EXIT_D + print_allowance if optimize else CLEANTEC_EXIT_D
        return CLEANTEC_OD, exit_d, CLEANTEC_H
    if top_style == "dyson":
        od = DYSON_OD - print_allowance if optimize else DYSON_OD
        return od, DYSON_ID, DYSON_H
    if top_style == "tube":
        sized = eased_diameter(top_diameter, top_measurement, optimize, print_allowance)
        tube_id, tube_od = tube_diameters(sized, top_measurement, thickness)
        if tube_id <= 0.5:
            raise ValueError(
                "Wall thickness leaves no airflow in the top tube. Reduce it or increase the top diameter."
            )
        return tube_od, tube_id, top_length
    raise ValueError('top_style must be "cleantec", "dyson", or "tube".')


def validate(
    diameter: float,
    measurement: str,
    length: float,
    thickness: float,
    alignment: str = "center",
    angle: float = 0,
    optimize: bool = False,
    top_style: str = "cleantec",
    top_diameter: float = 28,
    top_measurement: str = "inner",
    top_length: float = 40,
    stopper_side: str = "none",
    stopper_length: float = 4,
    stopper_height: float = 3,
    print_allowance: float = PRINT_ALLOWANCE,
    lead_in_chamfer: float = LEAD_IN_CHAMFER,
) -> tuple[float, float, float, float, float]:
    if top_style not in TOP_STYLES:
        raise ValueError('top_style must be "cleantec", "dyson", or "tube".')
    if measurement not in ("inner", "outer"):
        raise ValueError('measurement must be "inner" or "outer".')
    if top_measurement not in ("inner", "outer"):
        raise ValueError('top_measurement must be "inner" or "outer".')
    if alignment not in ("center", "edge"):
        raise ValueError('alignment must be "center" or "edge".')
    if stopper_side not in STOPPER_SIDES:
        raise ValueError('stopper_side must be "none", "inside", "outside", or "both".')
    for name, value in (
        ("diameter", diameter),
        ("length", length),
        ("wall thickness", thickness),
        ("top diameter", top_diameter),
        ("top length", top_length),
    ):
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name.capitalize()} must be a positive number.")
    if not math.isfinite(angle) or angle < -90 or angle > 90:
        raise ValueError("Angle must be from -90 to 90 degrees.")
    if not math.isfinite(print_allowance) or print_allowance < 0:
        raise ValueError("Print allowance must be zero or a positive number.")
    if not math.isfinite(lead_in_chamfer) or lead_in_chamfer < 0:
        raise ValueError("Lead-in chamfer must be zero or a positive number.")
    if stopper_side != "none":
        for name, value in (("stopper length", stopper_length), ("stopper height", stopper_height)):
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name.capitalize()} must be a positive number.")
    sized = eased_diameter(diameter, measurement, optimize, print_allowance)
    tube_id, tube_od = tube_diameters(sized, measurement, thickness)
    if tube_id <= 0.5:
        raise ValueError(
            "Wall thickness leaves no airflow. Reduce it or increase the diameter."
        )
    top_od, top_id, top_h = top_dims(
        top_style,
        top_diameter,
        top_measurement,
        top_length,
        thickness,
        optimize,
        print_allowance,
    )
    if stopper_side in ("inside", "both"):
        min_bore = min(tube_id, top_id) / 2
        if min_bore - stopper_height <= 0.5:
            raise ValueError(
                "Inside stopper closes the airflow. Reduce stopper height or increase the diameter."
            )
    return tube_id, tube_od, top_od, top_id, top_h


def substitute(
    source: str,
    diameter: float,
    measurement: str,
    length: float,
    thickness: float,
    alignment: str = "center",
    angle: float = 0,
    optimize: bool = False,
    top_style: str = "cleantec",
    top_diameter: float = 28,
    top_measurement: str = "inner",
    top_length: float = 40,
    stopper_side: str = "none",
    stopper_length: float = 4,
    stopper_height: float = 3,
    print_allowance: float = PRINT_ALLOWANCE,
    lead_in_chamfer: float = LEAD_IN_CHAMFER,
    top_label: str | None = None,
    bottom_label: str | None = None,
) -> str:
    validate(
        diameter,
        measurement,
        length,
        thickness,
        alignment,
        angle,
        optimize,
        top_style,
        top_diameter,
        top_measurement,
        top_length,
        stopper_side,
        stopper_length,
        stopper_height,
        print_allowance,
        lead_in_chamfer,
    )
    def_top_lbl, def_bot_lbl = default_end_labels(top_style, top_diameter, diameter)
    safe_top_lbl = sanitize_scad_label(def_top_lbl if top_label is None else top_label)
    safe_bot_lbl = sanitize_scad_label(def_bot_lbl if bottom_label is None else bottom_label)
    replacements = {
        "top_style": f'top_style = "{top_style}";',
        "top_diameter": f"top_diameter = {fmt(top_diameter)};",
        "top_measurement": f'top_measurement = "{top_measurement}";',
        "top_wall_length": f"top_wall_length = {fmt(top_length)};",
        "diameter": f"diameter = {fmt(diameter)};",
        "measurement": f'measurement = "{measurement}";',
        "optimize_print": f"optimize_print = {'true' if optimize else 'false'};",
        "print_allowance": f"print_allowance = {fmt(print_allowance)};",
        "wall_length": f"wall_length = {fmt(length)};",
        "wall_thickness": f"wall_thickness = {fmt(thickness)};",
        "alignment": f'alignment = "{alignment}";',
        "angle": f"angle = {fmt(angle)};",
        "stopper_side": f'stopper_side = "{stopper_side}";',
        "stopper_length": f"stopper_length = {fmt(stopper_length)};",
        "stopper_height": f"stopper_height = {fmt(stopper_height)};",
        "lead_in_chamfer": f"lead_in_chamfer = {fmt(lead_in_chamfer)};",
        "top_label": f'top_label = "{safe_top_lbl}";',
        "bottom_label": f'bottom_label = "{safe_bot_lbl}";',
    }
    updated = source
    for key, pattern in PARAM_PATTERNS.items():
        updated, count = pattern.subn(replacements[key], updated, count=1)
        if count != 1:
            raise RuntimeError(f"Could not find the {key} assignment in the OpenSCAD template.")
    fit = f", print fit {fmt(print_allowance)} mm" if optimize else ""
    top_note = {
        "cleantec": "CLEANTEC",
        "dyson": "Dyson V6",
        "tube": f"tube {top_measurement} {fmt(top_diameter)} mm",
    }[top_style]
    stop = (
        f", stopper {stopper_side} {fmt(stopper_length)}x{fmt(stopper_height)} mm"
        if stopper_side != "none"
        else ""
    )
    note = (
        f"// Top {top_note}, bottom {measurement} diameter {fmt(diameter)} mm, "
        f"length {fmt(length)} mm, wall {fmt(thickness)} mm, "
        f"{alignment}, angle {fmt(angle)} deg{stop}{fit}.\n"
    )
    fp = hashlib.sha256(note.strip().encode("utf-8")).hexdigest()[:8]
    watermark_header = (
        f"// Generated by {WATERMARK_BRAND} Vacuum Adapter Configurator ({WATERMARK_URL})\n"
        f"// Watermark ID: {WATERMARK_VERSION}-{fp} | License: Personal, non-commercial use only.\n"
    )
    return note + watermark_header + updated


def load_template() -> str:
    return SCAD_PATH.read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def openscad_supports_manifold(binary: str = "openscad") -> bool:
    """Return True if the installed OpenSCAD binary advertises --backend."""
    try:
        res = subprocess.run(
            [binary, "--help"],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return "--backend" in ((res.stdout or "") + (res.stderr or ""))


def verify_manifold_output(output: str) -> None:
    """Ensure OpenSCAD reported a valid manifold mesh under Manifold or CGAL."""
    if re.search(r"Status:\s+NoError\b", output):
        return
    if re.search(r"Simple:\s+yes\b", output):
        return
    if re.search(r"Status:\s+\S+", output):
        raise RuntimeError(f"OpenSCAD Manifold reported an error:\n{output.strip()}")
    if re.search(r"Simple:\s+no\b", output):
        raise RuntimeError(f"OpenSCAD CGAL mesh is not manifold:\n{output.strip()}")


def verify_binary_stl(data: bytes) -> int:
    """Validate binary STL header length and triangle count; return facet count."""
    if len(data) < 84:
        raise RuntimeError("Rendered STL is truncated (fewer than 84 bytes).")
    count = struct.unpack_from("<I", data, 80)[0]
    expected = 84 + count * 50
    if count == 0 or len(data) != expected:
        raise RuntimeError(
            f"Rendered binary STL size mismatch: got {len(data)} bytes for {count} triangles."
        )
    return count


def _clean_ascii(text: str, max_len: int) -> str:
    return "".join(ch if 32 <= ord(ch) <= 126 else "_" for ch in text)[:max_len]


def _extract_scad_fingerprint(scad_text: str) -> str:
    m = re.search(rf"{re.escape(WATERMARK_VERSION)}-([0-9a-fA-F]{{8}})", scad_text)
    if m:
        return m.group(1).lower()
    return hashlib.sha256(scad_text.encode("utf-8")).hexdigest()[:8]


def apply_stl_watermark(
    data: bytes,
    *,
    source: str = "FREE",
    fingerprint: str = "",
) -> bytes:
    """Stamp 80-byte binary STL header and redundant low-byte triangle attribute signatures.

    Vertex positions, normals, and facet count are untouched. Each attribute uint16
    stores a 7-bit ASCII byte in the low byte (high byte 0x00, bit 15 always 0) so
    VisCAM/SolidView RGB flags are never triggered and all slicers ignore it cleanly.
    """
    count = verify_binary_stl(data)
    clean_source = _clean_ascii(source or "FREE", 22)
    clean_fp = _clean_ascii(fingerprint, 8)
    parts = [WATERMARK_BRAND, "vacuumadapter.com", WATERMARK_VERSION, clean_source]
    if clean_fp:
        parts.append(clean_fp)
    header_text = " | ".join(parts)
    if len(header_text) > 80:
        header_text = " | ".join(
            [WATERMARK_BRAND, "vacuumadapter.com", clean_source, clean_fp]
        ).rstrip(" |")[:80]
    header_bytes = header_text.encode("ascii").ljust(80, b"\x00")[:80]

    out = bytearray(data)
    out[0:80] = header_bytes

    body = f"{WATERMARK_VERSION}|{clean_source}|{clean_fp}"
    crc = f"{zlib.crc32(body.encode('ascii')) & 0xFFFF:04x}"
    sig = WATERMARK_MAGIC + f"{body}|{crc}".encode("ascii") + b"\x00"
    sig_len = len(sig)

    if count >= sig_len:
        starts = [0]
        if count >= sig_len * 3:
            starts.extend([count // 2, count - sig_len])
        for start in starts:
            for i, byte_val in enumerate(sig):
                struct.pack_into("<H", out, 84 + (start + i) * 50 + 48, byte_val & 0x7F)
    return bytes(out)


def read_stl_watermark(data: bytes) -> dict[str, object]:
    """Inspect a binary STL for the 80-byte header and hidden triangle-attribute watermark."""
    count = verify_binary_stl(data)
    header = data[0:80].split(b"\x00", 1)[0].decode("ascii", errors="replace").strip()
    header_verified = (WATERMARK_BRAND in header) or (WATERMARK_VERSION in header)

    attr_bytes = bytes(
        struct.unpack_from("<H", data, 84 + i * 50 + 48)[0] & 0xFF for i in range(count)
    )
    matches: list[dict[str, str]] = []
    pos = 0
    while True:
        idx = attr_bytes.find(WATERMARK_MAGIC, pos)
        if idx == -1:
            break
        end = attr_bytes.find(b"\x00", idx + len(WATERMARK_MAGIC))
        if end == -1 or end - idx > 120:
            pos = idx + 1
            continue
        raw_payload = attr_bytes[idx + len(WATERMARK_MAGIC) : end].decode("ascii", errors="replace")
        segs = raw_payload.split("|")
        if len(segs) == 4:
            version, src, fp, crc = segs
            expected_crc = f"{zlib.crc32(f'{version}|{src}|{fp}'.encode('ascii')) & 0xFFFF:04x}"
            if crc == expected_crc:
                matches.append(
                    {
                        "triangle_offset": str(idx),
                        "version": version,
                        "source": src,
                        "fingerprint": fp,
                    }
                )
        pos = end + 1

    return {
        "triangles": count,
        "header": header,
        "header_verified": header_verified,
        "attribute_matches": matches,
        "attribute_verified": bool(matches),
        "verified": header_verified or bool(matches),
        "source": matches[0]["source"] if matches else "",
        "fingerprint": matches[0]["fingerprint"] if matches else "",
    }


def read_scad_watermark(text: str) -> dict[str, object]:
    """Inspect an OpenSCAD file for MeloenCreations attribution and logo geometry."""
    id_match = re.search(rf"{re.escape(WATERMARK_VERSION)}-([0-9a-fA-F]{{8}})", text)
    has_brand = (
        WATERMARK_BRAND in text
        or "vacuumadapter.com" in text
        or "apps.meloencreations.com/vacuum" in text
    )
    has_logo_module = "module melon_logo_2d(" in text
    logo_enabled = bool(re.search(r"^\s*watermark_logo\s*=\s*true\s*;", text, re.M))
    return {
        "header_verified": has_brand,
        "watermark_id": id_match.group(0) if id_match else "",
        "has_logo_geometry": has_logo_module,
        "logo_enabled": logo_enabled,
        "verified": has_brand or bool(id_match) or has_logo_module,
    }


def render_stl(
    scad_text: str,
    dest: Path,
    *,
    timeout: int = RENDER_TIMEOUT_SECONDS,
    binary: str = "openscad",
    use_lock: bool = True,
    watermark_source: str = "FREE",
    watermark_id: str | None = None,
) -> str:
    """Render an OpenSCAD model to a verified, watermarked binary STL and return log output."""
    def _run() -> str:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            scad_path = folder / "adapter.scad"
            stl_path = folder / "adapter.stl"
            scad_path.write_text(scad_text, encoding="utf-8")
            env = os.environ.copy()
            env["QT_QPA_PLATFORM"] = "offscreen"
            cmd = [binary, "--export-format=binstl"]
            if openscad_supports_manifold(binary):
                cmd.append("--backend=manifold")
            cmd.extend(["-o", str(stl_path), str(scad_path)])
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env,
                start_new_session=True,
            )
            try:
                stdout, stderr = proc.communicate(timeout=timeout)
            except subprocess.TimeoutExpired as exc:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except OSError:
                    proc.kill()
                proc.communicate()
                raise RuntimeError(f"OpenSCAD timed out after {timeout}s.") from exc
            output = (stderr or "") + (stdout or "")
            if proc.returncode != 0 or not stl_path.exists():
                detail = output.strip() or "OpenSCAD failed."
                raise RuntimeError(detail)
            verify_manifold_output(output)
            raw = stl_path.read_bytes()
            fp = watermark_id if watermark_id is not None else _extract_scad_fingerprint(scad_text)
            watermarked = apply_stl_watermark(raw, source=watermark_source, fingerprint=fp)
            dest.write_bytes(watermarked)
            return output

    if use_lock:
        with RENDER_LOCK:
            return _run()
    return _run()


def make_server(port: int = SERVE_PORT) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def _cors(self) -> None:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")

        def do_OPTIONS(self) -> None:  # noqa: N802
            self.send_response(204)
            self._cors()
            self.end_headers()

        def do_GET(self) -> None:  # noqa: N802
            if self.path.split("?", 1)[0] not in ("/", "/index.html"):
                self.send_error(404)
                return
            data = INDEX_PATH.read_bytes()
            self.send_response(200)
            self._cors()
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self) -> None:  # noqa: N802
            if self.path.split("?", 1)[0] != "/stl":
                self.send_error(404)
                return
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length <= 0 or length > 1_000_000:
                self._send_text(400, "Unexpected model size.")
                return
            scad_text = self.rfile.read(length).decode("utf-8")
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    dest = Path(tmp) / "adapter.stl"
                    render_stl(scad_text, dest)
                    data = dest.read_bytes()
            except RuntimeError as exc:
                self._send_text(422, str(exc))
                return
            self.send_response(200)
            self._cors()
            self.send_header("Content-Type", "model/stl")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _send_text(self, status: int, message: str) -> None:
            body = message.encode("utf-8", errors="replace")
            self.send_response(status)
            self._cors()
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt: str, *args) -> None:
            print(f"{self.address_string()} {fmt % args}")

    return ThreadingHTTPServer((SERVE_HOST, port), Handler)


def serve(port: int = SERVE_PORT) -> None:
    server = make_server(port)
    bound = server.server_address[1]
    print(f"Open http://{SERVE_HOST}:{bound}/")
    print("Download STL on that page renders the model with OpenSCAD.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        server.server_close()


def extract_geometry_constants(source: str) -> dict[str, dict[str, float]]:
    """Extract only the 12 public outer/inner envelope constants needed for the 2D SVG diagram."""
    def _num(name: str) -> float:
        m = re.search(rf"^{re.escape(name)}\s*=\s*([0-9.]+)\s*;", source, re.M)
        if not m:
            raise RuntimeError(f"Missing {name} in OpenSCAD template.")
        val = float(m.group(1))
        return int(val) if val.is_integer() else val

    return {
        "cleantec": {
            "od": _num("cleantec_od_nom"),
            "h": _num("cleantec_h"),
            "exitD": _num("cleantec_exit_d_nom"),
            "boreD": _num("bore_d_nom"),
            "mouthD": _num("mouth_d_nom"),
        },
        "dyson": {
            "od": _num("dyson_od_nom"),
            "id": _num("dyson_id_nom"),
            "h": _num("dyson_h"),
            "rimH": _num("dyson_rim_h"),
            "grooveH": _num("dyson_groove_h"),
            "grooveTaperH": _num("dyson_groove_taper_h"),
            "grooveD": _num("dyson_groove_d"),
        },
    }


def _localize_markup(page: str, lang: str) -> str:
    """Resolve the template's `[[Dutch||English]]` pairs so the first HTML is already in `lang`.

    An aria-label pair also keeps both texts as data attributes for the in-page language switch.
    """
    head, marker, scripts = page.partition('<script type="application/json"')

    def aria(m: re.Match[str]) -> str:
        nl, en = m.groups()
        return f'aria-label="{nl if lang == "nl" else en}" data-aria-nl="{nl}" data-aria-en="{en}"'

    head = re.sub(r'aria-label="\[\[([^"]*?)\|\|([^"]*?)\]\]"', aria, head)
    head = re.sub(r"\[\[(.*?)\|\|(.*?)\]\]", lambda m: m.group(1 if lang == "nl" else 2), head)
    return head + marker + scripts


def build_page(
    template: str | None = None,
    presets_json: str | None = None,
    seller: dict[str, object] | None = None,
    *,
    lang: str = "en",
    public_base_url: str = "https://vacuumadapter.com",
    path_prefix: str = "",
    catalog_summary: dict[str, object] | None = None,
) -> str:
    source = template if template is not None else load_template()
    page = PAGE_TEMPLATE.read_text(encoding="utf-8")
    norm_lang = "nl" if str(lang).lower() == "nl" else "en"
    page = _localize_markup(page, norm_lang)
    if HTML_LANG_PLACEHOLDER in page:
        page = page.replace(HTML_LANG_PLACEHOLDER, norm_lang)
    if BASE_PREFIX_PLACEHOLDER in page:
        page = page.replace(BASE_PREFIX_PLACEHOLDER, path_prefix.rstrip("/"))
    if LANGUAGE_MENU_PLACEHOLDER in page:
        from shop import language_menu
        from shop.config import home_path

        base = path_prefix.rstrip("/")
        menu = language_menu.render(lang=norm_lang, base=base, href=lambda code: f"{base}{home_path(code)}")
        page = page.replace(LANGUAGE_MENU_PLACEHOLDER, menu)
        page = page.replace(LANGUAGE_MENU_CSS_PLACEHOLDER, language_menu.CSS.strip("\n"))
    if SEO_HEAD_PLACEHOLDER in page:
        from shop.seo import build_homepage_seo_head

        seo_head = build_homepage_seo_head(
            lang=norm_lang,
            public_base_url=public_base_url,
            path_prefix=path_prefix,
            seller=seller or DEFAULT_SELLER,
        )
        page = page.replace(SEO_HEAD_PLACEHOLDER, seo_head)
    if GEOMETRY_PLACEHOLDER in page:
        geom_json = json.dumps(extract_geometry_constants(source), ensure_ascii=False)
        page = page.replace(GEOMETRY_PLACEHOLDER, geom_json)
    elif PLACEHOLDER in page:
        if "</" in source:
            raise RuntimeError("The OpenSCAD source contains '</', which cannot be embedded in the page.")
        page = page.replace(PLACEHOLDER, source.rstrip() + "\n")
    else:
        raise RuntimeError(f"{PAGE_TEMPLATE.name} is missing {GEOMETRY_PLACEHOLDER}.")
    if PRESETS_PLACEHOLDER in page:
        raw_presets = presets_json if presets_json is not None else PRESETS_PATH.read_text(encoding="utf-8")
        if "</" in raw_presets:
            raise RuntimeError("presets.json contains '</', which cannot be embedded in the page.")
        page = page.replace(PRESETS_PLACEHOLDER, raw_presets.strip())
    if SHIPPING_PLACEHOLDER in page:
        shipping = json.loads(SHIPPING_PATH.read_text(encoding="utf-8"))
        shipping = {code: rate for code, rate in shipping.items() if not rate.get("paused")}
        page = page.replace(SHIPPING_PLACEHOLDER, json.dumps(shipping, ensure_ascii=False).replace("<", "\\u003c"))
    if SELLER_PLACEHOLDER in page:
        seller_json = json.dumps(seller or DEFAULT_SELLER, ensure_ascii=False)
        if "</" in seller_json:
            raise RuntimeError("Seller JSON contains '</', which cannot be embedded in the page.")
        page = page.replace(SELLER_PLACEHOLDER, seller_json)
    if CATALOG_PLACEHOLDER in page:
        if catalog_summary is None:
            from shop.adapters_views import catalog_summary as _build_catalog_summary
            from shop.models_seed import DEFAULT_TOOL_MODELS

            catalog_summary = _build_catalog_summary(DEFAULT_TOOL_MODELS)
        cat_json = json.dumps(catalog_summary, ensure_ascii=False).replace("<", "\\u003c")
        page = page.replace(CATALOG_PLACEHOLDER, cat_json)
    return page


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--top",
        choices=TOP_STYLES,
        default="cleantec",
        help="Top end: CLEANTEC socket, Dyson V6 connector, or a sized tube (default cleantec).",
    )
    parser.add_argument(
        "--top-diameter",
        type=float,
        default=28,
        help="Top tube diameter in mm when --top=tube (default 28).",
    )
    parser.add_argument(
        "--top-measurement",
        choices=("inner", "outer"),
        default="inner",
        help="Whether --top-diameter is the inner or the outer diameter (default inner).",
    )
    parser.add_argument(
        "--top-length",
        type=float,
        default=40,
        help="Top tube length in mm when --top=tube (default 40).",
    )
    parser.add_argument("--diameter", type=float, default=28, help="Bottom tube diameter in mm (default 28).")
    parser.add_argument(
        "--measurement",
        choices=("inner", "outer"),
        default="inner",
        help="Whether --diameter is the inner or the outer diameter (default inner).",
    )
    parser.add_argument("--length", type=float, default=40, help="Straight bottom tube length in mm (default 40).")
    parser.add_argument("--thickness", type=float, default=3, help="Tube wall thickness in mm (default 3).")
    parser.add_argument(
        "--alignment",
        choices=("center", "edge"),
        default="center",
        help="Center the bottom tube, or shift it until one outer wall lines up with the top (default center).",
    )
    parser.add_argument(
        "--angle",
        type=float,
        default=0,
        help="Bend between the top and the bottom tube, in degrees from -90 to 90 (default 0).",
    )
    parser.add_argument(
        "--optimize-print",
        action="store_true",
        help="Ease sized diameters by the print allowance: an inner diameter prints larger, an outer diameter smaller. Also eases the Dyson outer diameter, opens the CLEANTEC bore and shelves, and cuts stopper outer corners at 45 degrees to the horizontal edges.",
    )
    parser.add_argument(
        "--print-allowance",
        type=float,
        default=PRINT_ALLOWANCE,
        help=f"Clearance in mm applied when --optimize-print is set (default {PRINT_ALLOWANCE}).",
    )
    parser.add_argument(
        "--stopper",
        choices=STOPPER_SIDES,
        default="none",
        help="Ridge between the top and bottom: none, inside, outside, or both (default none).",
    )
    parser.add_argument(
        "--stopper-length",
        type=float,
        default=4,
        help="Stopper length along the axis in mm (default 4).",
    )
    parser.add_argument(
        "--stopper-height",
        type=float,
        default=3,
        help="Stopper height out from the wall in mm (default 3).",
    )
    parser.add_argument(
        "--lead-in-chamfer",
        type=float,
        default=LEAD_IN_CHAMFER,
        help=f"45-degree lead-in chamfer on sized-tube mating faces in mm (default {LEAD_IN_CHAMFER}).",
    )
    parser.add_argument(
        "--top-label",
        type=str,
        default=None,
        help="Optional text engraved on the top (vacuum) side. Defaults to connector/size; pass '' to omit.",
    )
    parser.add_argument(
        "--bottom-label",
        type=str,
        default=None,
        help="Optional text engraved on the bottom (tool) side. Defaults to size; pass '' to omit.",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Where to write the file. A .stl suffix renders an STL; anything else writes OpenSCAD.",
    )
    parser.add_argument(
        "--serve",
        action="store_true",
        help=f"Serve the page at http://{SERVE_HOST}:{SERVE_PORT}/ and render STL downloads with OpenSCAD.",
    )
    parser.add_argument(
        "--build-page",
        action="store_true",
        help="Rebuild index.html from the OpenSCAD source and the page template.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.build_page:
        INDEX_PATH.write_text(build_page(), encoding="utf-8")
        print(f"Wrote {INDEX_PATH.relative_to(ROOT)}")
    if args.output is None and not args.build_page and not args.serve:
        args.output = Path("-")
    if args.output is not None:
        text = substitute(
            load_template(),
            args.diameter,
            args.measurement,
            args.length,
            args.thickness,
            args.alignment,
            args.angle,
            args.optimize_print,
            args.top,
            args.top_diameter,
            args.top_measurement,
            args.top_length,
            args.stopper,
            args.stopper_length,
            args.stopper_height,
            args.print_allowance,
            args.lead_in_chamfer,
            args.top_label,
            args.bottom_label,
        )
        if str(args.output) == "-":
            sys.stdout.write(text)
        elif args.output.suffix.lower() == ".stl":
            args.output.parent.mkdir(parents=True, exist_ok=True)
            render_stl(text, args.output)
            print(f"Wrote {args.output}")
        else:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(text, encoding="utf-8")
            print(f"Wrote {args.output}")
    if args.serve:
        serve()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2)
