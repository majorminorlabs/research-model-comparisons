#!/usr/bin/env python3
"""Freeze fixed, locally retained accuracy prompts from revision-pinned datasets."""

from __future__ import annotations

import hashlib
import json
import random
from collections import defaultdict
from pathlib import Path

from datasets import load_dataset


ROOT = Path(__file__).resolve().parents[1]
LOCK_PATH = ROOT / "benchmarks" / "data-lock.json"
OUT_PATH = ROOT / "benchmarks" / "frozen" / "quality-cases.jsonl"


def sample_uniform(rows: list[dict], count: int, seed: int) -> list[tuple[int, dict]]:
    if len(rows) < count:
        raise ValueError(f"requested {count} samples from only {len(rows)} rows")
    return random.Random(seed).sample(list(enumerate(rows)), count)


def sample_mmlu(rows: list[dict], count: int, seed: int) -> list[dict]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[str(row["category"])].append(row)
    rng = random.Random(seed)
    categories = sorted(groups)
    for category in categories:
        groups[category].sort(key=lambda r: str(r["question_id"]))
        rng.shuffle(groups[category])
    picked: list[dict] = []
    cursor = 0
    while len(picked) < count:
        category = categories[cursor % len(categories)]
        if groups[category]:
            picked.append(groups[category].pop())
        cursor += 1
        if cursor > count * len(categories) * 4 and len(picked) < count:
            raise RuntimeError("MMLU-Pro categories exhausted before reaching sample size")
    return picked


def mmlu_case(row: dict) -> dict:
    labels = [chr(ord("A") + i) for i in range(len(row["options"]))]
    choices = "\n".join(f"{label}. {text}" for label, text in zip(labels, row["options"]))
    prompt = (
        "Choose the single best answer. Think through the question, then make your final response "
        "a single option letter only.\n\n"
        f"Question: {row['question']}\n\nOptions:\n{choices}\n\nAnswer:"
    )
    return {
        "id": f"mmlu_pro:{row['question_id']}",
        "dataset": "TIGER-Lab/MMLU-Pro",
        "category": f"knowledge_reasoning/{row['category']}",
        "scorer": "option_letter",
        "expected": str(row["answer"]).strip().upper(),
        "prompt": prompt,
    }


def gsm_case(row: dict, source_index: int) -> dict:
    final = row["answer"].rsplit("####", 1)[-1].strip().replace(",", "")
    prompt = (
        "Solve this math word problem. You may reason before answering, but the final response "
        "must contain the final number clearly.\n\n"
        f"Problem: {row['question']}\n\nFinal answer:"
    )
    return {
        "id": f"gsm8k:test-row-{source_index}",
        "source_index": source_index,
        "dataset": "openai/gsm8k",
        "category": "math_reasoning",
        "scorer": "numeric_final",
        "expected": final,
        "prompt": prompt,
    }


def arc_case(row: dict) -> dict:
    choices = row["choices"]
    rendered = "\n".join(
        f"{label}. {text}" for label, text in zip(choices["label"], choices["text"])
    )
    prompt = (
        "Choose the single best answer. Think through the question, then make your final response "
        "a single option letter only.\n\n"
        f"Question: {row['question']}\n\nOptions:\n{rendered}\n\nAnswer:"
    )
    return {
        "id": f"arc_challenge:{row['id']}",
        "dataset": "allenai/ai2_arc",
        "category": "science_reasoning",
        "scorer": "option_letter",
        "expected": str(row["answerKey"]).strip().upper(),
        "prompt": prompt,
    }


def main() -> None:
    lock = json.loads(LOCK_PATH.read_text())
    seed = int(lock["selection_seed"])
    count = int(lock["items_per_dataset"])
    sources = {item["id"]: item for item in lock["datasets"]}

    mmlu_src = sources["TIGER-Lab/MMLU-Pro"]
    mmlu = load_dataset(
        mmlu_src["id"], mmlu_src["config"], split=mmlu_src["split"], revision=mmlu_src["revision"]
    )
    gsm_src = sources["openai/gsm8k"]
    gsm = load_dataset(
        gsm_src["id"], gsm_src["config"], split=gsm_src["split"], revision=gsm_src["revision"]
    )
    arc_src = sources["allenai/ai2_arc"]
    arc = load_dataset(
        arc_src["id"], arc_src["config"], split=arc_src["split"], revision=arc_src["revision"]
    )

    cases = [mmlu_case(row) for row in sample_mmlu(list(mmlu), count, seed)]
    cases += [gsm_case(row, source_index) for source_index, row in sample_uniform(list(gsm), count, seed)]
    cases += [arc_case(row) for _, row in sample_uniform(list(arc), count, seed)]
    cases.sort(key=lambda item: item["id"])

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = "".join(json.dumps(case, ensure_ascii=False, sort_keys=True) + "\n" for case in cases)
    OUT_PATH.write_text(payload)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    manifest = {
        "lock": "benchmarks/data-lock.json",
        "case_file": str(OUT_PATH.relative_to(ROOT)),
        "case_count": len(cases),
        "sha256": digest,
        "category_counts": {
            category: sum(case["category"].startswith(category) for case in cases)
            for category in ["knowledge_reasoning", "math_reasoning", "science_reasoning"]
        },
    }
    (OUT_PATH.parent / "quality-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
