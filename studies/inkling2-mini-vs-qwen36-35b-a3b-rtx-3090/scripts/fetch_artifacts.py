#!/usr/bin/env python3
"""Download and verify the exact GGUF files recorded in the HF lock."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "artifacts" / "huggingface-lock.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=("Inkling 2 Mini", "Qwen3.6-35B-A3B"))
    parser.add_argument("--quant", choices=("Q4_K_M", "IQ3_S"))
    parser.add_argument(
        "--output", type=Path, default=ROOT / "artifacts" / "cache"
    )
    args = parser.parse_args()

    try:
        import huggingface_hub  # noqa: F401
    except ImportError:
        print('Install the pinned client with: python -m pip install -r requirements-tools.txt', file=sys.stderr)
        return 2

    lock = json.loads(LOCK.read_text())
    selected = [
        item
        for item in lock["artifacts"]
        if (args.model is None or item["model"] == args.model)
        and (args.quant is None or item["quantization"] == args.quant)
    ]
    if not selected:
        parser.error("No artifacts match the requested model/quantization filters")

    args.output.mkdir(parents=True, exist_ok=True)
    for item in selected:
        target_dir = args.output / item["model"].lower().replace(" ", "-") / item["quantization"].lower()
        target_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "hf", "download", item["repository"], item["path"],
                "--revision", item["revision"], "--local-dir", str(target_dir),
            ],
            check=True,
        )
        path = target_dir / item["path"]
        actual_size = path.stat().st_size
        actual_hash = sha256(path)
        if actual_size != item["size_bytes"] or actual_hash != item["sha256"]:
            raise SystemExit(
                f"Integrity check failed for {path}: size={actual_size}, sha256={actual_hash}"
            )
        print(f"verified {item['model']} {item['quantization']}: {actual_size} bytes {actual_hash}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
