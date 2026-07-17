#!/usr/bin/env python3
"""Apply the Ukrainian FF3 launcher terminology to Qt Linguist TS catalogs."""

from __future__ import annotations

import argparse
import xml.etree.ElementTree as ET
from pathlib import Path


TRANSLATIONS = {
    "Video": "Відео",
    "VIDEO": "ВІДЕО",
    "Keyboard": "Клавіатура",
    "KEYBOARD": "КЛАВІАТУРА",
    "Controller": "Геймпад",
    "CONTROLLER": "ГЕЙМПАД",
    "Settings": "Налаштування",
    "SETTINGS": "НАЛАШТУВАННЯ",
    "Resolution": "Роздільна здатність",
    "Display": "Режим екрана",
    "Fullscreen": "На весь екран",
    "Full screen": "На весь екран",
    "Windowed": "У вікні",
    "Pause the game when running in background": "Призупиняти гру у фоновому режимі",
    "Play": "Грати",
    "PLAY": "ГРАТИ",
    "OK": "ГАРАЗД",
    "Cancel": "Скасувати",
    "CANCEL": "СКАСУВАТИ",
}


def patch(path: Path) -> int:
    tree = ET.parse(path)
    root = tree.getroot()
    changed = 0
    for message in root.iter("message"):
        source = message.find("source")
        translation = message.find("translation")
        if source is None or translation is None or source.text not in TRANSLATIONS:
            continue
        wanted = TRANSLATIONS[source.text]
        if translation.text != wanted:
            translation.text = wanted
            translation.attrib.pop("type", None)
            changed += 1
    ET.indent(tree, space="    ")
    tree.write(path, encoding="utf-8", xml_declaration=True)
    # ElementTree omits the TS doctype, but lrelease does not require it.
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    for path in args.files:
        print(f"{path}: {patch(path)} translations changed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
