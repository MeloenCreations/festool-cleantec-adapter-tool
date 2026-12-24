#!/usr/bin/env python3
"""Generate finished-printed-adapter showcase photos via Nano Banana 3 (Google AI Studio).

Usage:
    NANO_BANANA_API_KEY="..." python3 scripts/generate_gallery_images.py
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from generate_guide_images import DEFAULT_MODELS, call_image_api  # noqa: E402

OUT_DIR = ROOT / "static" / "gallery"

STYLE_BASE = (
    "Authentic close-up documentary workshop photograph on a warm solid beechwood workbench, "
    "natural window daylight from the side, crisp focus, genuine tactile matte-black 3D-printed PETG "
    "surface with subtle uniform fine horizontal FDM print layer lines and clean chamfered rims, "
    "zero floating graphics, zero text, zero brand logos, zero watermarks."
)

GALLERY_SHOTS: list[tuple[str, str]] = [
    (
        "finished-cleantec-d27",
        f"{STYLE_BASE} Close-up 45-degree workshop photo of a finished custom 3D-printed matte-black PETG "
        "cylindrical stepped vacuum adapter (about 75 mm tall) securely fitted onto the dark grey bayonet "
        "nose of a corrugated dust-extraction hose that has a distinctive muted forest-green twist locking "
        "collar ring (Festool CLEANTEC D27 style). The opposite lower cylindrical end of the matte-black PETG "
        "adapter slides cleanly over the round rear dust exhaust port of a compact charcoal woodworking "
        "orbital sander resting on the beechwood bench with a light dusting of pale wood shavings nearby. "
        "Clean functional fit, realistic PETG satin-matte sheen, zero brand text or logos.",
    ),
    (
        "finished-32-to-35-reducer",
        f"{STYLE_BASE} Close-up 45-degree workbench photo of a finished custom 3D-printed matte-black PETG "
        "stepped cylindrical vacuum hose reducer (32 mm narrow end smoothly tapering via a short conical "
        "waist to a 35 mm wider end, total length about 75 mm, 2.5 mm thick walls with a clean 0.8 mm "
        "chamfered lead-in edge). The finished printed adapter sits prominently in sharp focus on the "
        "beechwood bench right between a dark grey ribbed 32 mm household vacuum hose cuff on the left "
        "and a 35 mm brushed-metal vacuum wand end on the right, showing clearly how it bridges both sizes. "
        "Subtle authentic FDM PETG layer lines, no caliper, zero text or logos.",
    ),
]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", help="Override Nano Banana model slug.")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing images.")
    args = parser.parse_args(argv)

    api_key = (os.environ.get("NANO_BANANA_API_KEY") or os.environ.get("GEMINI_API_KEY") or "").strip()
    if not api_key:
        print("Set NANO_BANANA_API_KEY or GEMINI_API_KEY in the environment.", file=sys.stderr)
        return 2

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    models = (args.model,) if args.model else DEFAULT_MODELS
    chosen_model: str | None = None

    for slug, prompt in GALLERY_SHOTS:
        dest = OUT_DIR / f"{slug}.jpg"
        if dest.exists() and not args.overwrite:
            print(f"Skipping existing {dest.relative_to(ROOT)}")
            continue
        candidates = (chosen_model,) if chosen_model else models
        last_err: Exception | None = None
        for model in candidates:
            try:
                print(f"Generating {slug}.jpg via {model}...")
                raw, _mime = call_image_api(api_key, model, prompt)
                dest.write_bytes(raw)
                chosen_model = model
                print(f"Wrote {dest.relative_to(ROOT)} ({len(raw):,} bytes)")
                last_err = None
                break
            except Exception as exc:  # noqa: BLE001
                print(f"  {model} failed: {exc}", file=sys.stderr)
                last_err = exc
        if last_err is not None:
            raise RuntimeError(f"Could not generate {slug}.jpg") from last_err
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
