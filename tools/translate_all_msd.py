#!/usr/bin/env python3
"""Create a machine-translated Ukrainian draft of every FF3 MSDA file."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).with_name("vendor")))
sys.path.insert(0, str(Path(__file__).parent))

import torch
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

import ff3_msd


MODEL_NAME = "Helsinki-NLP/opus-mt-fr-uk"
VARIABLE_RE = re.compile(r"%[^%\n\0]+%")
SPLIT_RE = re.compile(r"([\n\0]|%[^%\n\0]+%)")


def translatable_parts(text: str) -> list[str]:
    return [
        part
        for part in SPLIT_RE.split(text)
        if part and part not in ("\n", "\0") and not VARIABLE_RE.fullmatch(part) and part.strip()
    ]


def translate_lines(
    lines: list[str], tokenizer, model, device: torch.device, batch_size: int,
    memory: dict[str, str], memory_path: Path,
) -> dict[str, str]:
    result: dict[str, str] = {}
    for start in range(0, len(lines), batch_size):
        batch = lines[start : start + batch_size]
        protected = []
        spacing = []
        for line in batch:
            leading = line[: len(line) - len(line.lstrip())]
            trailing = line[len(line.rstrip()) :]
            protected.append(line.strip())
            spacing.append((leading, trailing))
        encoded = tokenizer(
            protected, return_tensors="pt", padding=True, truncation=True, max_length=512
        ).to(device)
        with torch.inference_mode():
            generated = model.generate(**encoded, max_new_tokens=512, num_beams=2)
        decoded = tokenizer.batch_decode(generated, skip_special_tokens=True)
        for source, translated, (leading, trailing) in zip(batch, decoded, spacing):
            result[source] = leading + translated + trailing
        memory.update(result)
        memory_path.parent.mkdir(parents=True, exist_ok=True)
        memory_path.write_text(
            json.dumps(memory, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        done = min(start + batch_size, len(lines))
        print(f"translated {done}/{len(lines)} unique lines", flush=True)
    return result


def replace_parts(text: str, memory: dict[str, str]) -> str:
    return "".join(memory.get(part, part) for part in SPLIT_RE.split(text))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--memory", type=Path, default=Path("work/fr_uk_memory.json"))
    parser.add_argument(
        "--overrides", type=Path, default=Path("translations/manual_overrides.json"),
        help="Exact source-fragment to Ukrainian replacements applied after machine translation",
    )
    parser.add_argument("--model-cache", type=Path, default=Path("models"))
    parser.add_argument("--batch-size", type=int, default=32)
    args = parser.parse_args()

    documents = {path: ff3_msd.load_msd(path) for path in sorted(args.source.glob("*.msd"))}
    lines = sorted(
        {
            part
            for document in documents.values()
            for entry in document["entries"]
            if entry["encoding"] in ("utf-8", "cp1252")
            for part in translatable_parts(entry["text"])
        },
        key=lambda value: (len(value), value),
    )
    memory = {}
    if args.memory.exists():
        memory = json.loads(args.memory.read_text(encoding="utf-8"))
    overrides = {}
    if args.overrides.exists():
        overrides = json.loads(args.overrides.read_text(encoding="utf-8"))
        memory.update(overrides)
    pending = [line for line in lines if line not in memory]
    print(f"files={len(documents)} unique_lines={len(lines)} pending={len(pending)}")

    if pending:
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        print(f"loading {MODEL_NAME} on {device}")
        os.environ["HF_HUB_OFFLINE"] = "1"
        tokenizer = AutoTokenizer.from_pretrained(
            MODEL_NAME, cache_dir=args.model_cache, local_files_only=True
        )
        model = AutoModelForSeq2SeqLM.from_pretrained(
            MODEL_NAME, cache_dir=args.model_cache, local_files_only=True
        ).to(device)
        model.eval()
        memory.update(
            translate_lines(
                pending, tokenizer, model, device, args.batch_size, memory, args.memory
            )
        )

    # Manual terminology and QA corrections always win over cached model output.
    memory.update(overrides)

    args.output.mkdir(parents=True, exist_ok=True)
    issues = []
    for source_path, document in documents.items():
        for entry in document["entries"]:
            if entry["encoding"] not in ("utf-8", "cp1252"):
                continue
            original = entry["text"]
            translated = replace_parts(original, memory)
            if Counter(VARIABLE_RE.findall(original)) != Counter(VARIABLE_RE.findall(translated)):
                issues.append(f"{source_path.name}:{entry['index']}: variable mismatch")
            entry["text"] = translated
            entry["encoding"] = "utf-8"
        target = args.output / source_path.name
        target.write_bytes(ff3_msd.build_msd(document))
        # Parsing the result catches damaged tables, terminators, and UTF-8.
        ff3_msd.load_msd(target)
    if issues:
        raise ValueError("\n".join(issues[:50]))
    print(f"built and verified {len(documents)} Ukrainian draft files in {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
