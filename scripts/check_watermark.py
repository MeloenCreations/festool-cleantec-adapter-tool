#!/usr/bin/env python3
"""Verify MeloenCreations watermarks in .stl and .scad files found online.

Usage:
    python3 scripts/check_watermark.py path/to/file.stl [more_files...]
    python3 scripts/check_watermark.py path/to/adapter.scad
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import generate  # noqa: E402


def inspect_file(path: Path) -> dict[str, object]:
    suffix = path.suffix.lower()
    if suffix == ".stl":
        info = generate.read_stl_watermark(path.read_bytes())
        info["file"] = str(path)
        info["type"] = "stl"
        return info
    if suffix == ".scad":
        info = generate.read_scad_watermark(path.read_text(encoding="utf-8", errors="replace"))
        info["file"] = str(path)
        info["type"] = "scad"
        return info
    raise ValueError(f"Unsupported file extension: {path.suffix} (expected .stl or .scad)")


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("Usage: python3 scripts/check_watermark.py <file.stl|file.scad> [...]", file=sys.stderr)
        return 2

    any_verified = False
    for raw in argv[1:]:
        p = Path(raw)
        if not p.is_file():
            print(f"[ERROR] File not found: {p}", file=sys.stderr)
            continue
        try:
            info = inspect_file(p)
        except Exception as exc:  # noqa: BLE001
            print(f"[ERROR] {p}: {exc}", file=sys.stderr)
            continue
        if info.get("verified"):
            any_verified = True
        print(json.dumps(info, indent=2))
    return 0 if any_verified else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
