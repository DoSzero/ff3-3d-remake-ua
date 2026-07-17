#!/usr/bin/env python3
"""Split and rebuild Final Fantasy III's strings.dat Qt catalog container."""

from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path


QM_MAGIC = bytes.fromhex("3cb86418caef9c95cd211cbf60a1bddd")


def split(source: Path, output: Path) -> None:
    data = source.read_bytes()
    if len(data) < 4:
        raise ValueError("container is too short")
    count = struct.unpack_from("<I", data)[0]
    table_end = 4 + count * 8
    if table_end > len(data):
        raise ValueError("catalog table exceeds the container")
    output.mkdir(parents=True, exist_ok=True)
    cursor = table_end
    catalogs = []
    for index in range(count):
        catalog_id, size = struct.unpack_from("<II", data, 4 + index * 8)
        end = cursor + size
        blob = data[cursor:end]
        if len(blob) != size or not blob.startswith(QM_MAGIC):
            raise ValueError(f"invalid QM catalog {index}")
        name = f"{index}_{catalog_id}.qm"
        (output / name).write_bytes(blob)
        catalogs.append({"index": index, "id": catalog_id, "file": name})
        cursor = end
    if cursor != len(data):
        raise ValueError("unexpected trailing container data")
    manifest = {"format": "FF3-STRINGS-1", "source": source.name, "catalogs": catalogs}
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Split {count} catalogs into {output}")


def build(source: Path, output: Path) -> None:
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("format") != "FF3-STRINGS-1":
        raise ValueError("unsupported manifest format")
    catalogs = manifest["catalogs"]
    table = bytearray(struct.pack("<I", len(catalogs)))
    payload = bytearray()
    for expected, item in enumerate(catalogs):
        if item.get("index") != expected:
            raise ValueError(f"catalog index mismatch at {expected}")
        blob = (source / item["file"]).read_bytes()
        if not blob.startswith(QM_MAGIC):
            raise ValueError(f"{item['file']} is not a QM catalog")
        table += struct.pack("<II", int(item["id"]), len(blob))
        payload += blob
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(table + payload)
    print(f"Built {output} ({len(catalogs)} catalogs, {output.stat().st_size} bytes)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p_split = sub.add_parser("split")
    p_split.add_argument("source", type=Path)
    p_split.add_argument("output", type=Path)
    p_build = sub.add_parser("build")
    p_build.add_argument("source", type=Path)
    p_build.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "split":
            split(args.source, args.output)
        else:
            build(args.source, args.output)
        return 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
