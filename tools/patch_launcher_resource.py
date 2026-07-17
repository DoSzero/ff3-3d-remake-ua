#!/usr/bin/env python3
"""Replace one compressed Qt resource in FF3_Launcher.exe without shifting data."""

from __future__ import annotations

import argparse
import struct
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path


DEFAULT_ZLIB_OFFSET = 0x497BDF


def french_only_xml(path: Path) -> bytes:
    root = ET.parse(path).getroot()
    selected = [entry for entry in root.findall("entry") if entry.get("language") == "fr"]
    if len(selected) != 1:
        raise ValueError(f"expected exactly one French entry, found {len(selected)}")
    new_root = ET.Element("root")
    new_root.append(selected[0])
    ET.indent(new_root, space="  ")
    return ET.tostring(new_root, encoding="utf-8", xml_declaration=True)


def patch(executable: Path, xml: Path, output: Path, zlib_offset: int) -> None:
    data = bytearray(executable.read_bytes())
    outer_offset = zlib_offset - 8
    old_outer_size = struct.unpack_from(">I", data, outer_offset)[0]
    old_raw_size = struct.unpack_from(">I", data, outer_offset + 4)[0]
    old_stream_capacity = old_outer_size - 4
    decompressor = zlib.decompressobj()
    old_raw = decompressor.decompress(bytes(data[zlib_offset:]))
    old_stream_size = len(data) - zlib_offset - len(decompressor.unused_data)
    if old_stream_size != old_stream_capacity or len(old_raw) != old_raw_size:
        raise ValueError("resource size fields do not match the zlib stream")

    raw = french_only_xml(xml)
    compressed = zlib.compress(raw, 9)
    if len(compressed) > old_stream_capacity:
        raise ValueError(
            f"new stream ({len(compressed)}) exceeds slot ({old_stream_capacity})"
        )
    struct.pack_into(">I", data, outer_offset, len(compressed) + 4)
    struct.pack_into(">I", data, outer_offset + 4, len(raw))
    data[zlib_offset : zlib_offset + old_stream_capacity] = (
        compressed + bytes(old_stream_capacity - len(compressed))
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)
    print(
        f"Patched {output}: XML {old_raw_size}->{len(raw)} bytes, "
        f"zlib {old_stream_size}->{len(compressed)} bytes"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("xml", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--zlib-offset", type=lambda value: int(value, 0), default=DEFAULT_ZLIB_OFFSET)
    args = parser.parse_args()
    patch(args.executable, args.xml, args.output, args.zlib_offset)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
