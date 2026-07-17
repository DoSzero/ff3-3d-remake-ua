#!/usr/bin/env python3
"""Install or remove the FF3 Ukrainian localization patch."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
import ff3_msd
import patch_ff3_dialogue_encoding
import patch_launcher_resource

BACKUP_NAME = ".ff3_ua_backup"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def candidates() -> list[Path]:
    result = []
    for drive in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        result.append(Path(f"{drive}:/Program Files (x86)/Steam/steamapps/common/Final Fantasy III"))
        result.append(Path(f"{drive}:/steam/steamapps/common/Final Fantasy III"))
        result.append(Path(f"{drive}:/SteamLibrary/steamapps/common/Final Fantasy III"))
    return result


def find_game(value: str | None) -> Path:
    if value:
        path = Path(value).resolve()
        if (path / "FF3_Win32.exe").is_file() and (path / "files").is_dir():
            return path
        raise ValueError(f"Not a Final Fantasy III folder: {path}")
    for path in candidates():
        if (path / "FF3_Win32.exe").is_file() and (path / "files").is_dir():
            return path
    entered = input("Path to Final Fantasy III: ").strip().strip('"')
    return find_game(entered)


def ensure_not_running() -> None:
    if os.name != "nt":
        return
    listing = subprocess.run(["tasklist", "/FI", "IMAGENAME eq FF3_Win32.exe"], capture_output=True, text=True).stdout
    if "FF3_Win32.exe" in listing:
        raise RuntimeError("Close Final Fantasy III before installing or removing the patch.")


def backup(game: Path, relative: Path) -> None:
    source = game / relative
    target = game / BACKUP_NAME / relative
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


def install(game: Path) -> None:
    ensure_not_running()
    backup_dir = game / BACKUP_NAME
    backup_dir.mkdir(exist_ok=True)
    installed = []

    for patch_path in sorted((ROOT / "payload" / "msd").glob("*.json")):
        patch = json.loads(patch_path.read_text(encoding="utf-8"))
        relative = Path("files") / patch["file"]
        source = game / relative
        backup(game, relative)
        original = game / BACKUP_NAME / relative
        if sha256(original) != patch["source_sha256"]:
            raise ValueError(f"Unsupported source file (select French in Steam first): {relative}")
        document = ff3_msd.load_msd(original)
        if len(document["entries"]) != len(patch["entries"]):
            raise ValueError(f"Entry count mismatch: {relative}")
        for entry, replacement in zip(document["entries"], patch["entries"]):
            if entry["id_hex"] != replacement["id_hex"]:
                raise ValueError(f"Entry ID mismatch: {relative}")
            entry["text"] = replacement["text"]
            entry["encoding"] = "utf-8"
        source.write_bytes(ff3_msd.build_msd(document))
        installed.append(str(relative))

    relative = Path("FF3_Launcher.exe")
    backup(game, relative)
    patch_launcher_resource.patch(
        game / BACKUP_NAME / relative,
        ROOT / "payload" / "launcher_fr_resource.xml",
        game / relative,
        patch_launcher_resource.DEFAULT_ZLIB_OFFSET,
    )
    installed.append(str(relative))

    relative = Path("FF3_Win32.exe")
    backup(game, relative)
    executable = (game / BACKUP_NAME / relative).read_bytes()
    if executable.count(patch_ff3_dialogue_encoding.OLD) != 1:
        raise ValueError("Unsupported FF3_Win32.exe version")
    executable = executable.replace(patch_ff3_dialogue_encoding.OLD, patch_ff3_dialogue_encoding.NEW, 1)
    for old, new in {b"Reprendre": "Далі".encode() + b"\0", b"Quitter": "Вих.".encode()}.items():
        if executable.count(old) != 1 or len(old) != len(new):
            raise ValueError(f"Unsupported embedded label: {old!r}")
        executable = executable.replace(old, new, 1)
    (game / relative).write_bytes(executable)
    installed.append(str(relative))

    asset_patches = json.loads((ROOT / "payload" / "asset_patches.json").read_text(encoding="utf-8"))
    for delta in asset_patches:
        relative = Path(delta["file"])
        backup(game, relative)
        original = game / BACKUP_NAME / relative
        if sha256(original) != delta["source_sha256"]:
            raise ValueError(f"Unsupported French image asset: {relative}")
        data = zlib.decompress(bytes.fromhex(delta["target_zlib_hex"]))
        (game / relative).write_bytes(data)
        if sha256(game / relative) != delta["target_sha256"]:
            raise ValueError(f"Image verification failed: {relative}")
        installed.append(str(relative))

    (backup_dir / "installed.json").write_text(json.dumps(installed, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Installed Ukrainian localization: {len(installed)} files")
    print("Steam updates or file verification can remove the patch; run install.bat again afterwards.")


def uninstall(game: Path) -> None:
    ensure_not_running()
    backup_dir = game / BACKUP_NAME
    manifest = backup_dir / "installed.json"
    if not manifest.exists():
        raise ValueError("Localization backup was not found")
    installed = json.loads(manifest.read_text(encoding="utf-8"))
    for name in installed:
        source = backup_dir / name
        target = game / name
        if source.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    print(f"Restored original files: {len(installed)}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("install", "uninstall"))
    parser.add_argument("game", nargs="?", help="Path to the Final Fantasy III folder")
    args = parser.parse_args()
    try:
        game = find_game(args.game)
        print(f"Game: {game}")
        install(game) if args.action == "install" else uninstall(game)
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
