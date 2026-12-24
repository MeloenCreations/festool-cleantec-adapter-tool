#!/usr/bin/env python3
"""Generate cohesive editorial blog images via Nano Banana 3 (Google AI Studio).

Usage:
    NANO_BANANA_API_KEY="..." python3 scripts/generate_blog_images.py
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from generate_guide_images import DEFAULT_MODELS, call_image_api  # noqa: E402

OUT_DIR = ROOT / "static" / "blog"

STYLE_BASE = (
    "Editorial studio documentary photography on a clean warm light-beechwood workshop bench, "
    "soft natural north-window daylight, crisp focus, shallow natural depth of field, "
    "neutral light grey-cream wall backdrop, authentic physical hardware and household materials, "
    "zero floating graphics, zero text, zero brand logos, zero watermarks, zero neon colors."
)

BLOG_SHOTS: list[tuple[str, str]] = [
    (
        "vacuum-bags-compared",
        f"{STYLE_BASE} Side-by-side 45-degree editorial product comparison on the beechwood bench: "
        "on the left, a classic brown kraft paper vacuum cleaner dust bag with a plain blank cardboard collar; "
        "on the right, a crisp white multi-layer synthetic microfiber fleece vacuum cleaner dust bag with a "
        "clean plastic mounting flange and rubber seal ring, showing the soft woven fleece texture clearly. "
        "In the softly blurred background sits a clean translucent grey bagless cyclone dust bin. "
        "Completely blank surfaces with zero printed letters, numbers, or brand logos.",
    ),
    (
        "hepa-filters-explained",
        f"{STYLE_BASE} Crisp 45-degree macro-editorial photograph on the beechwood bench of two clean vacuum filters: "
        "in the foreground, a rectangular white finely pleated HEPA filter cassette framed in matte dark grey plastic "
        "with a visible continuous black EPDM rubber perimeter sealing gasket; slightly behind to the right, "
        "a round cylindrical pleated workshop cartridge filter with a dark rubber end cap. "
        "Sharp directional daylight highlights the dense uniform paper-and-microfiber accordion pleats. "
        "Zero printed text, codes, or brand logos anywhere.",
    ),
    (
        "vacuum-hose-sizes",
        f"{STYLE_BASE} Crisp 45-degree workshop bench flat-lay showing three matte dark grey and matte black "
        "vacuum hose cuffs of noticeably different diameters (small, medium, and large corrugated hoses entering from "
        "the left edge) facing a clean matte black cylindrical stepped vacuum adapter sleeve resting in the center "
        "beside a closed brushed stainless steel vernier caliper. Clean utilitarian hardware look, "
        "zero readable text, zero numbers on the caliper screen, zero brand logos.",
    ),
    (
        "workshop-vs-household-vacuum",
        f"{STYLE_BASE} Clean editorial woodworking bench scene: a compact matte charcoal-and-grey random orbital "
        "sander resting on a smooth freshly sanded oak board, its rear round dust port neatly joined via a matte "
        "black cylindrical adapter sleeve to a dark grey corrugated dust extraction hose curving cleanly off to "
        "the right, with a small scatter of fine pale oak wood dust beside the board. Natural daylight, calm "
        "craftsman workshop aesthetic, zero brand logos or readable text.",
    ),
]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", help="Override Nano Banana model slug.")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing images.")
    parser.add_argument("--slug", help="Generate only one slug.")
    args = parser.parse_args(argv)

    api_key = (os.environ.get("NANO_BANANA_API_KEY") or os.environ.get("GEMINI_API_KEY") or "").strip()
    if not api_key:
        print("Set NANO_BANANA_API_KEY or GEMINI_API_KEY in the environment.", file=sys.stderr)
        return 2

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    models = (args.model,) if args.model else DEFAULT_MODELS
    chosen_model: str | None = None

    for slug, prompt in BLOG_SHOTS:
        if args.slug and slug != args.slug:
            continue
        dest = OUT_DIR / f"{slug}.jpg"
        if dest.exists() and not args.overwrite:
            print(f"Skipping existing {dest.relative_to(ROOT)}")
            continue
        candidates = (chosen_model,) if chosen_model else models
        last_err: Exception | None = None
        for model in candidates:
            try:
                print(f"Generating {slug}.png via {model}...")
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
            raise RuntimeError(f"Could not generate {slug}.png") from last_err
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
