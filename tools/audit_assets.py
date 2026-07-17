#!/usr/bin/env python3
"""Inventory FF3 assets that may contain non-localized visible text."""

from __future__ import annotations

import argparse
import json
import re
import struct
from collections import Counter
from pathlib import Path


VISIBLE_NAME = re.compile(r"title|menu|battle|item|command|config|gallery|name|font|button|window|logo|help", re.I)
LATIN = re.compile(rb"[\x20-\x7e]{4,}")
WORDS = re.compile(r"\b(?:attack|magic|guard|item|resume|quit|continue|new game|load|save|settings|sound|play|"
                   r"attaque|magie|garde|objet|reprendre|quitter|charger|sauveg|nouvelle partie)\b", re.I)


def png_size(data: bytes) -> list[int] | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 24:
        return list(struct.unpack(">II", data[16:24]))
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    assets = []
    magic_counts = Counter()
    for path in args.game.rglob("*"):
        if not path.is_file():
            continue
        relative = str(path.relative_to(args.game)).replace("\\", "/")
        data = path.read_bytes()
        size = png_size(data)
        magic = "png" if size else data[:4].hex()
        magic_counts[magic] += 1
        strings = []
        if path.suffix.lower() in {".exe", ".dat", ".bin", ".pak", ".ncgr", ".nscr"} and len(data) < 10_000_000:
            for raw in LATIN.findall(data):
                text = raw.decode("ascii", errors="ignore")
                if WORDS.search(text):
                    strings.append(text[:200])
        if size or strings or VISIBLE_NAME.search(relative):
            assets.append({
                "path": relative,
                "extension": path.suffix,
                "bytes": len(data),
                "magic": magic,
                "png_size": size,
                "name_priority": bool(VISIBLE_NAME.search(relative)),
                "visible_strings": strings[:30],
            })
    report = {"asset_count": len(assets), "magic_counts": dict(magic_counts), "assets": assets}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"candidates={len(assets)} report={args.output}")
    print(f"png_disguised={sum(1 for item in assets if item['png_size'] and item['extension'].lower() != '.png')}")
    print(f"string_hits={sum(1 for item in assets if item['visible_strings'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
