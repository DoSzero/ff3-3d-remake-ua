#!/usr/bin/env python3
"""Build a redistributable FF3 Ukrainian patch without proprietary game files."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import zlib
from pathlib import Path

import ff3_msd


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def replacement_patch(source: bytes, target: bytes) -> dict:
    return {
        "source_sha256": sha256(source),
        "target_sha256": sha256(target),
        "target_zlib_hex": zlib.compress(target, 9).hex(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--version", default="0.1.0-alpha")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    out = args.output
    if out.exists():
        shutil.rmtree(out)
    (out / "payload" / "msd").mkdir(parents=True)
    (out / "tools").mkdir()

    original_dir = root / "backup" / "french_msd_originals"
    translated_dir = root / "build" / "msd_ua"
    for translated_path in sorted(translated_dir.glob("*.msd")):
        original_path = original_dir / translated_path.name
        original = ff3_msd.load_msd(original_path)
        translated = ff3_msd.load_msd(translated_path)
        if len(original["entries"]) != len(translated["entries"]):
            raise ValueError(f"entry count mismatch: {translated_path.name}")
        patch = {
            "format": "FF3-UA-MSDA-PATCH-1",
            "file": translated_path.name,
            "source_sha256": sha256(original_path.read_bytes()),
            "entries": [
                {"id_hex": entry["id_hex"], "text": entry["text"]}
                for entry in translated["entries"]
            ],
        }
        (out / "payload" / "msd" / f"{translated_path.stem}.json").write_text(
            json.dumps(patch, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
        )

    asset_specs = [
        ("files/title_items_i.NCGR", "title_items_i.NCGR.french-original", "title_items_i.ua.NCGR"),
        ("files/auto.NCGR", "auto.NCGR.french-original", "auto.ua.NCGR"),
        ("files/name_i.NCGR", "name_i.NCGR.french-original", "name_i.ua.NCGR"),
        ("files/new_i.NCGR", "new_i.NCGR.french-original", "new_i.ua.NCGR"),
        ("files/m009_menubutton_i.NCBR", "m009_menubutton_i.NCBR.french-original", "m009_menubutton_i.ua.NCBR"),
    ]
    asset_patches = []
    for relative, original_name, target_name in asset_specs:
        patch = replacement_patch(
            (root / "backup" / original_name).read_bytes(),
            (root / "build" / target_name).read_bytes(),
        )
        patch["file"] = relative
        asset_patches.append(patch)
    (out / "payload" / "asset_patches.json").write_text(
        json.dumps(asset_patches, separators=(",", ":")), encoding="utf-8"
    )
    shutil.copy2(root / "work" / "launcher_fr_resource.xml", out / "payload" / "launcher_fr_resource.xml")
    for name in ("ff3_msd.py", "patch_launcher_resource.py", "patch_ff3_dialogue_encoding.py"):
        shutil.copy2(root / "tools" / name, out / "tools" / name)
    for name in ("installer.py", "gui_installer.py", "install.bat", "uninstall.bat", "RELEASE_README.md"):
        shutil.copy2(root / "release_src" / name, out / ("README.md" if name == "RELEASE_README.md" else name))
    (out / "VERSION").write_text(args.version + "\n", encoding="utf-8")
    print(f"release={out} msd_patches=211 version={args.version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
