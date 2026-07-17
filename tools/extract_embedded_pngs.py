#!/usr/bin/env python3
"""Carve structurally valid embedded PNG files from a binary."""

from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path


SIGNATURE = b"\x89PNG\r\n\x1a\n"


def png_end(data: bytes, start: int) -> tuple[int, int, int]:
    cursor = start + len(SIGNATURE)
    width = height = 0
    first = True
    while cursor + 12 <= len(data):
        length = struct.unpack_from(">I", data, cursor)[0]
        kind = data[cursor + 4 : cursor + 8]
        end = cursor + 12 + length
        if end > len(data):
            raise ValueError("PNG chunk exceeds binary")
        if first:
            if kind != b"IHDR" or length != 13:
                raise ValueError("invalid first PNG chunk")
            width, height = struct.unpack_from(">II", data, cursor + 8)
            first = False
        cursor = end
        if kind == b"IEND":
            return cursor, width, height
    raise ValueError("PNG has no IEND chunk")


def extract(source: Path, output: Path) -> None:
    data = source.read_bytes()
    output.mkdir(parents=True, exist_ok=True)
    manifest = []
    cursor = 0
    while True:
        start = data.find(SIGNATURE, cursor)
        if start < 0:
            break
        cursor = start + 1
        try:
            end, width, height = png_end(data, start)
        except ValueError:
            continue
        name = f"png_{len(manifest):03d}_{start:08x}_{width}x{height}.png"
        (output / name).write_bytes(data[start:end])
        manifest.append(
            {"index": len(manifest), "offset": start, "size": end - start,
             "width": width, "height": height, "file": name}
        )
        cursor = end
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Extracted {len(manifest)} PNG files from {source} into {output}")
    for item in manifest:
        print(f"{item['index']:3}: 0x{item['offset']:08X} {item['width']}x{item['height']} {item['size']} bytes")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    extract(args.source, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
