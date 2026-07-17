#!/usr/bin/env python3
"""Extract, rebuild, and validate Final Fantasy III (3D Remake) MSDA files."""

from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path


MAGIC = b"MSDA"
HEADER_SIZE = 16
RECORD_SIZE = 12


class MsdError(ValueError):
    pass


def decode_text(raw: bytes) -> tuple[str, str]:
    # Steam language depots use UTF-8 where possible, Windows-1252 for
    # Western European accented text, and CP932 in a handful of Japanese
    # fallback scenes. CP1252 must be attempted before CP932: many French
    # byte pairs are technically valid Shift-JIS but decode as mojibake.
    for encoding in ("utf-8", "cp1252", "cp932"):
        try:
            return raw.decode(encoding), encoding
        except UnicodeDecodeError:
            pass
    return raw.decode("utf-8", errors="surrogateescape"), "utf-8-surrogateescape"


def encode_text(text: str, encoding: str) -> bytes:
    if encoding == "utf-8-surrogateescape":
        return text.encode("utf-8", errors="surrogateescape")
    return text.encode(encoding)


def load_msd(path: Path) -> dict:
    data = path.read_bytes()
    if len(data) < HEADER_SIZE or data[:4] != MAGIC:
        raise MsdError(f"{path}: not an MSDA file")

    count = struct.unpack_from("<I", data, 8)[0]
    table_end = HEADER_SIZE + count * RECORD_SIZE
    if table_end > len(data):
        raise MsdError(f"{path}: record table exceeds file size")

    records = []
    offsets = []
    for index in range(count):
        pos = HEADER_SIZE + index * RECORD_SIZE
        record_id = data[pos : pos + 8]
        offset = struct.unpack_from("<I", data, pos + 8)[0]
        offsets.append(offset)
        records.append((record_id, offset))

    if offsets != sorted(offsets):
        raise MsdError(f"{path}: string offsets are not ordered")
    if offsets and offsets[0] < table_end:
        raise MsdError(f"{path}: first string overlaps the record table")

    entries = []
    for index, (record_id, offset) in enumerate(records):
        end = offsets[index + 1] if index + 1 < count else len(data)
        if not table_end <= offset <= end <= len(data):
            raise MsdError(f"{path}: invalid bounds for entry {index}")
        chunk = data[offset:end]
        if not chunk.endswith(b"\0\0"):
            raise MsdError(f"{path}: entry {index} has no two-byte terminator")
        raw = chunk[:-2]
        text, encoding = decode_text(raw)
        entries.append(
            {
                "index": index,
                "id_hex": record_id.hex(),
                "encoding": encoding,
                "text": text,
            }
        )

    return {
        "format": "FF3-MSDA-1",
        "source": path.name,
        "header_hex": data[:HEADER_SIZE].hex(),
        "gap_hex": data[table_end : offsets[0]].hex() if offsets else data[table_end:].hex(),
        "entries": entries,
    }


def build_msd(document: dict) -> bytes:
    if document.get("format") != "FF3-MSDA-1":
        raise MsdError("unsupported JSON format")
    header = bytearray.fromhex(document["header_hex"])
    if len(header) != HEADER_SIZE or header[:4] != MAGIC:
        raise MsdError("invalid preserved header")
    entries = document["entries"]
    struct.pack_into("<I", header, 8, len(entries))
    gap = bytes.fromhex(document.get("gap_hex", ""))
    cursor = HEADER_SIZE + len(entries) * RECORD_SIZE + len(gap)
    table = bytearray()
    payload = bytearray()

    for expected_index, entry in enumerate(entries):
        if entry.get("index", expected_index) != expected_index:
            raise MsdError(f"entry index mismatch at {expected_index}")
        record_id = bytes.fromhex(entry["id_hex"])
        if len(record_id) != 8:
            raise MsdError(f"entry {expected_index}: id must be exactly 8 bytes")
        raw = encode_text(entry["text"], entry.get("encoding", "utf-8"))
        table += record_id + struct.pack("<I", cursor)
        chunk = raw + b"\0\0"
        payload += chunk
        cursor += len(chunk)

    return bytes(header) + bytes(table) + gap + bytes(payload)


def write_json(document: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def cmd_extract(args: argparse.Namespace) -> None:
    write_json(load_msd(args.input), args.output)
    print(f"Extracted {args.input} -> {args.output}")


def cmd_build(args: argparse.Namespace) -> None:
    data = build_msd(read_json(args.input))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(data)
    print(f"Built {args.output} ({len(data)} bytes)")


def cmd_verify(args: argparse.Namespace) -> None:
    document = load_msd(args.input)
    rebuilt = build_msd(document)
    original = args.input.read_bytes()
    if rebuilt != original:
        raise MsdError(f"{args.input}: lossless round-trip mismatch")
    print(f"OK: {args.input} ({len(document['entries'])} entries, byte-identical round-trip)")


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    sub = result.add_subparsers(dest="command", required=True)
    extract = sub.add_parser("extract", help="extract an MSDA file to editable JSON")
    extract.add_argument("input", type=Path)
    extract.add_argument("output", type=Path)
    extract.set_defaults(func=cmd_extract)
    build = sub.add_parser("build", help="build an MSDA file from JSON")
    build.add_argument("input", type=Path)
    build.add_argument("output", type=Path)
    build.set_defaults(func=cmd_build)
    verify = sub.add_parser("verify", help="check parsing and byte-identical rebuilding")
    verify.add_argument("input", type=Path)
    verify.set_defaults(func=cmd_verify)
    return result


def main() -> int:
    try:
        args = parser().parse_args()
        args.func(args)
        return 0
    except (MsdError, OSError, UnicodeError, KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
