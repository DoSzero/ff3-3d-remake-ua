#!/usr/bin/env python3
"""Compose localized Menu/Map buttons into the original FF3 atlas geometry."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).with_name("vendor")))
from PIL import Image


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("generated", type=Path)
    parser.add_argument("--generated-map", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    original = Image.open(args.original).convert("RGBA")
    generated = Image.open(args.generated).convert("RGBA")
    generated_map = Image.open(args.generated_map).convert("RGBA") if args.generated_map else generated
    if original.size != (256, 160):
        raise ValueError(f"unexpected original size: {original.size}")
    output = original.copy()
    # Crops from the inspected 1584x1024 imagegen result.
    sources = [(12, 16, 642, 374), (8, 492, 622, 837)]
    source_images = [generated, generated_map]
    targets = [(0, 0, 128, 64), (0, 96, 128, 160)]
    for source_image, source_box, target_box in zip(source_images, sources, targets):
        original_tile = original.crop(target_box)
        alpha_box = original_tile.getchannel("A").getbbox()
        if alpha_box is None:
            raise ValueError(f"empty target tile: {target_box}")
        content = source_image.crop(source_box).resize(
            (alpha_box[2] - alpha_box[0], alpha_box[3] - alpha_box[1]), Image.Resampling.LANCZOS
        )
        tile = Image.new("RGBA", (128, 64), (0, 0, 0, 0))
        tile.alpha_composite(content, (alpha_box[0], alpha_box[1]))
        tile.putalpha(original_tile.getchannel("A"))
        output.alpha_composite(tile, (target_box[0], target_box[1]))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    output.save(args.output, format="PNG", optimize=True)
    print(f"built {args.output} size={output.size}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
