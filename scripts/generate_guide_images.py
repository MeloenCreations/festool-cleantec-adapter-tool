#!/usr/bin/env python3
"""Generate consistent workshop-bench measuring-guide photos via Nano Banana 3 (Google AI Studio).

Usage:
    NANO_BANANA_API_KEY="..." python3 scripts/generate_guide_images.py

Never commit API keys into the repository. Generated images are written to
`static/guide/<slug>.png` and automatically shown in the configurator's
Measuring Guide tab alongside the technical SVG caliper diagrams.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "static" / "guide"

DEFAULT_MODELS = (
    "gemini-nano-banana-3",
    "gemini-3.1-flash-image-preview",
    "gemini-2.5-flash-image",
)

STYLE_BASE = (
    "Editorial studio product photography on a clean warm beechwood workshop bench, "
    "soft natural north-window daylight, crisp focus, high clarity instructional manual photo, "
    "neutral cream background, stainless steel digital vernier caliper (no readable text on screen), "
    "zero floating graphics, zero watermarks, zero neon colors, authentic physical woodworking and household hardware."
)

SHOTS: list[tuple[str, str]] = [
    (
        "slides-over",
        f"{STYLE_BASE} Close-up 45-degree angle of stainless steel vernier caliper outer jaws accurately "
        "measuring the OUTSIDE diameter of a matte black cylindrical plastic power-tool dust extraction port "
        "near the rim, showing clearly how to measure the outer port diameter so an adapter can slide over it.",
    ),
    (
        "slides-in",
        f"{STYLE_BASE} Close-up 45-degree angle of stainless steel vernier caliper upper INSIDE measuring jaws "
        "inserted inside the round opening of a matte dark grey vacuum hose rubber cuff, "
        "measuring the internal bore diameter so an adapter tube can slide inside.",
    ),
    (
        "tapered-port",
        f"{STYLE_BASE} Close-up 45-degree workshop photo using the EXACT SAME full-length brushed stainless steel "
        "digital vernier caliper from the reference image (complete with its long graduated millimeter beam extending "
        "all the way out to the right, both small upper inside jaws, both long lower outside jaws, silver LCD housing "
        "with three small buttons, top locking screw, and bottom thumb roller). A hand holds the caliper horizontally "
        "so its two long lower outside jaws squarely clamp across the outside diameter of a slightly tapered matte dark "
        "grey vacuum wand tube resting horizontally on the warm beechwood bench, positioned clearly midway along the "
        "taper about 15 mm back from the open mouth rim (clearly NOT at the narrow tip edge). The caliper beam must "
        "be completely straight, continuous, and anatomically accurate with no missing jaws or truncated beam.",
    ),
    (
        "connectors-id",
        f"{STYLE_BASE} Side-by-side overhead flat-lay comparison on a beechwood bench of two matte dark grey "
        "vacuum fittings: on the left a cylindrical twist-lock hose bayonet plug with three small outer lugs, "
        "on the right a smooth round cordless vacuum accessory tip with a circumferential retaining groove near the mouth; "
        "no brand logos or text.",
    ),
    (
        "ruler-fallback",
        f"{STYLE_BASE} Overhead close-up of a brushed stainless steel metric ruler held squarely across the widest "
        "center diameter of a matte dark grey round vacuum hose opening standing upright on the beechwood bench, "
        "clearly showing how to measure inner and outer diameter straight across the center without a caliper; "
        "sharp millimeter tick marks, no brand logos or text.",
    ),
    (
        "cleantec-d27",
        f"{STYLE_BASE} Crisp 45-degree close-up studio photo of the exact cylindrical dust-extractor "
        "bayonet hose sleeve shown in the reference image, resting naturally on the light beechwood workshop bench "
        "beside a stainless steel digital vernier caliper: matte black cylindrical front plug barrel with recessed "
        "L-shaped bayonet twist-lock channels molded into the outside, a distinct bright lime-green rotating collar "
        "ring with textured grip ribs and small airflow bypass window around the middle, and a smooth matte black "
        "rear sleeve body. Keep the exact hardware geometry and proportions from the reference photo, but leave "
        "the black rear barrel completely blank with zero embossed text, zero letters, and zero brand logos.",
    ),
    (
        "dyson-v6",
        f"{STYLE_BASE} Crisp 45-degree close-up studio photo of a smooth matte dark grey cordless vacuum accessory "
        "male tubular tip on the beechwood bench, clearly highlighting the distinct circumferential outer retaining "
        "groove positioned near the open mouth edge, with a stainless steel vernier caliper resting beside it; "
        "no brand logos, no text.",
    ),
]


def call_image_api(
    api_key: str,
    model: str,
    prompt: str,
    ref_image: Path | None = None,
) -> tuple[bytes, str]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    parts: list[dict[str, object]] = []
    if ref_image is not None:
        ext = ref_image.suffix.lower()
        mime = "image/jpeg" if ext in (".jpg", ".jpeg") else "image/png"
        parts.append(
            {
                "inlineData": {
                    "mimeType": mime,
                    "data": base64.b64encode(ref_image.read_bytes()).decode("ascii"),
                }
            }
        )
    parts.append({"text": prompt})
    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": {
            "responseModalities": ["IMAGE"],
            "imageConfig": {"aspectRatio": "16:9"},
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        body = json.loads(resp.read().decode("utf-8"))

    for cand in body.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            inline = part.get("inlineData") or part.get("inline_data")
            if inline and inline.get("data"):
                mime = inline.get("mimeType") or inline.get("mime_type") or "image/png"
                return base64.b64decode(inline["data"]), mime
    raise RuntimeError(f"Model {model} returned no inline image data.")


def generate_all(
    api_key: str,
    models: tuple[str, ...],
    out_dir: Path,
    overwrite: bool = False,
    only_slug: str | None = None,
    ref_image: Path | None = None,
) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    chosen_model: str | None = None

    for slug, prompt in SHOTS:
        if only_slug and slug != only_slug:
            continue
        dest = out_dir / f"{slug}.png"
        if dest.exists() and not overwrite:
            print(f"Skipping existing {dest.relative_to(ROOT)} (use --overwrite to regenerate)")
            written.append(dest)
            continue

        candidates = (chosen_model,) if chosen_model else models
        last_err: Exception | None = None
        for model in candidates:
            try:
                print(f"Generating {slug}.png via {model}...")
                raw, _mime = call_image_api(api_key, model, prompt, ref_image=ref_image)
                dest.write_bytes(raw)
                chosen_model = model
                written.append(dest)
                print(f"Wrote {dest.relative_to(ROOT)} ({len(raw):,} bytes)")
                last_err = None
                break
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", errors="replace")[:300]
                print(f"  {model} HTTP {exc.code}: {detail}", file=sys.stderr)
                last_err = exc
            except Exception as exc:  # noqa: BLE001
                print(f"  {model} failed: {exc}", file=sys.stderr)
                last_err = exc
        if last_err is not None:
            raise RuntimeError(f"Could not generate {slug}.png") from last_err
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", help="Override Nano Banana model slug.")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing images.")
    parser.add_argument("--slug", help="Only generate a single shot slug (e.g. cleantec-d27).")
    parser.add_argument("--ref", type=Path, help="Optional reference photo path to match geometry.")
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    args = parser.parse_args(argv)

    api_key = (os.environ.get("NANO_BANANA_API_KEY") or os.environ.get("GEMINI_API_KEY") or "").strip()
    if not api_key:
        print("Set NANO_BANANA_API_KEY or GEMINI_API_KEY in the environment.", file=sys.stderr)
        return 2

    models = (args.model,) if args.model else DEFAULT_MODELS
    generate_all(
        api_key,
        models,
        args.out_dir,
        overwrite=args.overwrite,
        only_slug=args.slug,
        ref_image=args.ref,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
