#!/usr/bin/env python3
"""Switch the FF3 French text converter from CP1252 to UTF-8."""

from __future__ import annotations

import argparse
from pathlib import Path


OLD = b"UTF-8\0\0\0CP1252\0\0SJIS\0"
NEW = b"UTF-8\0\0\0UTF-8\0\0\0SJIS\0"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    data = args.source.read_bytes()
    count = data.count(OLD)
    if count != 1:
        raise ValueError(f"expected one encoding table, found {count}")
    patched = data.replace(OLD, NEW, 1)
    labels = {
        b"Reprendre": "Далі".encode("utf-8") + b"\0",
        b"Quitter": "Вих.".encode("utf-8"),
    }
    for old, new in labels.items():
        if len(old) != len(new) or patched.count(old) != 1:
            raise ValueError(f"unexpected embedded label {old!r}")
        patched = patched.replace(old, new, 1)
    if len(patched) != len(data):
        raise AssertionError("executable size changed")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(patched)
    print(f"patched {args.source} -> {args.output} ({len(data)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
