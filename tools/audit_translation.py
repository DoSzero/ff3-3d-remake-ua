#!/usr/bin/env python3
"""Audit the FF3 Ukrainian draft for Russian, French, mojibake and unchanged text."""

from __future__ import annotations

import argparse
import json
import re
import csv
from collections import Counter
from pathlib import Path

import ff3_msd


RU_LETTERS = re.compile(r"[ыэъёЫЭЪЁ]")
RU_WORDS = re.compile(
    r"\b(?:они|она|оно|этот|эта|это|эти|был|была|были|будет|могут|можно|"
    r"нужно|надо|только|теперь|сейчас|здесь|ещ[её]|очень|котор|почему|потому|"
    r"ничего|никогда|давай|давайте|возьми|возьмите|получил|получила|получили|"
    r"защит|оружие|враг|враги|урон|ловкость|состояни)\w*\b",
    re.IGNORECASE,
)
FR_WORDS = re.compile(
    r"\b(?:le|la|les|un|une|des|du|de|et|est|sont|avec|pour|dans|vous|nous|"
    r"pas|plus|sur|que|qui|aux|au|ce|cette|ces|votre|attaque|objet|quitter|reprendre)\b",
    re.IGNORECASE,
)
MOJIBAKE = re.compile(r"(?:Ã.|Â.|Ð.|Ñ.|â€|ï¿½)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("translated", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--tsv", type=Path, help="Optional reviewer-friendly TSV report")
    args = parser.parse_args()

    issues = []
    counts = Counter()
    for source_path in sorted(args.source.glob("*.msd")):
        target_path = args.translated / source_path.name
        source = ff3_msd.load_msd(source_path)
        target = ff3_msd.load_msd(target_path)
        for old, new in zip(source["entries"], target["entries"]):
            text = new["text"]
            kinds = []
            if RU_LETTERS.search(text):
                kinds.append("russian_letters")
            if RU_WORDS.search(text):
                kinds.append("russian_words")
            if FR_WORDS.search(text) or re.search(r"[àâçéèêëîïôùûüÿœæ]", text, re.I):
                kinds.append("french")
            if MOJIBAKE.search(text):
                kinds.append("mojibake")
            if text == old["text"] and re.search(r"[A-Za-zÀ-ÿ]", text):
                kinds.append("unchanged_latin")
            if kinds:
                counts.update(kinds)
                issues.append({
                    "file": source_path.name,
                    "index": new["index"],
                    "kinds": kinds,
                    "source": old["text"],
                    "translation": text,
                })

    report = {"summary": dict(counts), "issue_count": len(issues), "issues": issues}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.tsv:
        args.tsv.parent.mkdir(parents=True, exist_ok=True)
        with args.tsv.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream, delimiter="\t")
            writer.writerow(["file", "index", "kinds", "source_fr", "translation_ua", "correction"])
            for issue in issues:
                writer.writerow([
                    issue["file"], issue["index"], ",".join(issue["kinds"]),
                    issue["source"], issue["translation"], "",
                ])
    print(json.dumps(report["summary"], ensure_ascii=False))
    print(f"issues={len(issues)} report={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
