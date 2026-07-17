#!/usr/bin/env python3
"""Fit generated localized title-menu rows into the original FF3 PNG atlas."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).with_name("vendor")))
from PIL import Image


def row_boxes(image: Image.Image) -> list[tuple[int, int, int, int]]:
    alpha = image.convert("RGBA").getchannel("A")
    runs: list[tuple[int, int]] = []
    active = False
    start = 0
    for y in range(alpha.height):
        occupied = alpha.crop((0, y, alpha.width, y + 1)).getbbox() is not None
        if occupied and not active:
            start = y
            active = True
        if active and (not occupied or y == alpha.height - 1):
            end = y if not occupied else y + 1
            runs.append((start, end))
            active = False
    boxes = []
    for top, bottom in runs:
        box = alpha.crop((0, top, alpha.width, bottom)).getbbox()
        if box is None:
            continue
        boxes.append((box[0], top + box[1], box[2], top + box[3]))
    return boxes


def build(original_path: Path, generated_path: Path, output_path: Path) -> None:
    original = Image.open(original_path).convert("RGBA")
    generated = Image.open(generated_path).convert("RGBA")
    target_boxes = row_boxes(original)
    source_boxes = row_boxes(generated)
    if len(target_boxes) != 5 or len(source_boxes) != 5:
        raise ValueError(
            f"expected five rows, got target={len(target_boxes)} source={len(source_boxes)}"
        )
    output = Image.new("RGBA", original.size, (0, 0, 0, 0))
    for source_box, target_box in zip(source_boxes, target_boxes):
        row = generated.crop(source_box)
        target_height = target_box[3] - target_box[1]
        scale = target_height / row.height
        width = round(row.width * scale)
        row = row.resize((width, target_height), Image.Resampling.LANCZOS)
        x = target_box[0]
        if x + width > output.width:
            width = output.width - x
            row = row.resize((width, target_height), Image.Resampling.LANCZOS)
        output.alpha_composite(row, (x, target_box[1]))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output.save(output_path, format="PNG", optimize=True)
    print(f"Built {output_path} at {output.size}; rows={row_boxes(output)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("generated", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.original, args.generated, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
