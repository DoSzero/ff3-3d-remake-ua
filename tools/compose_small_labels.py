#!/usr/bin/env python3
"""Convert imagegen UI labels into exact-size FF3 PNG sprite assets."""

from __future__ import annotations

import argparse
import sys
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).with_name("vendor")))
from PIL import Image, ImageChops


def fit(image: Image.Image, size: tuple[int, int], padding: int = 1) -> Image.Image:
    box = image.getchannel("A").getbbox()
    if box is None:
        raise ValueError("empty generated label")
    image = image.crop(box)
    scale = min((size[0] - 2 * padding) / image.width, (size[1] - 2 * padding) / image.height)
    image = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))), Image.Resampling.LANCZOS)
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    out.alpha_composite(image, ((size[0] - image.width) // 2, (size[1] - image.height) // 2))
    return out


def black_on_white(path: Path) -> Image.Image:
    source = Image.open(path).convert("RGB")
    gray = source.convert("L")
    alpha = ImageChops.invert(gray).point(lambda value: 0 if value < 12 else min(255, value * 3))
    out = Image.new("RGBA", source.size, (20, 20, 20, 0))
    out.putalpha(alpha)
    return out


def outlined_on_checker(path: Path) -> Image.Image:
    source = Image.open(path).convert("RGBA")
    gray = source.convert("L")
    width, height = source.size
    wall = bytearray(1 if value < 205 else 0 for value in gray.tobytes())
    outside = bytearray(width * height)
    queue = deque()
    for x in range(width):
        queue.extend(((x, 0), (x, height - 1)))
    for y in range(height):
        queue.extend(((0, y), (width - 1, y)))
    while queue:
        x, y = queue.popleft()
        index = y * width + x
        if outside[index] or wall[index]:
            continue
        outside[index] = 1
        if x: queue.append((x - 1, y))
        if x + 1 < width: queue.append((x + 1, y))
        if y: queue.append((x, y - 1))
        if y + 1 < height: queue.append((x, y + 1))
    alpha = Image.frombytes("L", source.size, bytes(0 if outside[i] else 255 for i in range(width * height)))
    source.putalpha(alpha)
    return source


def auto_buttons(original_path: Path, generated_path: Path) -> Image.Image:
    original = Image.open(original_path).convert("RGBA")
    generated = Image.open(generated_path).convert("RGBA")
    out = original.copy()
    crops = [(15, 15, 1515, 500), (15, 515, 1515, 1005)]
    targets = [(0, 0, 120, 40), (0, 40, 120, 80)]
    for crop, target in zip(crops, targets):
        tile = generated.crop(crop).resize((120, 40), Image.Resampling.LANCZOS)
        mask = original.crop(target).getchannel("A")
        tile.putalpha(mask)
        out.alpha_composite(tile, (target[0], target[1]))
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("name", "new", "auto"))
    parser.add_argument("original", type=Path)
    parser.add_argument("generated", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    original = Image.open(args.original)
    if args.kind == "name":
        result = fit(black_on_white(args.generated), original.size, 2)
    elif args.kind == "new":
        result = fit(outlined_on_checker(args.generated), original.size, 0)
    else:
        result = auto_buttons(args.original, args.generated)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result.save(args.output, format="PNG", optimize=True)
    print(f"built {args.output} size={result.size}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
