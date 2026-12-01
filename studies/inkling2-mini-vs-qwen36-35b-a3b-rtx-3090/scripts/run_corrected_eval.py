#!/usr/bin/env python3
"""Run the corrected 2,048-token accuracy/tool pass for one row on its pod."""
from __future__ import annotations

import argparse
import hashlib
import json
import signal
import subprocess
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def healthy(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=3) as response:
            return response.status == 200
    except Exception:
        return False


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=["inkling-2-mini", "qwen3.6-35b-a3b"], required=True)
    parser.add_argument("--quant", choices=["q4_k_m", "iq3_s"], required=True)
    parser.add_argument("--context", type=int, choices=[65536, 131072], required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--llama-server", type=Path, required=True)
    parser.add_argument("--artifact-root", type=Path, default=ROOT / "artifacts" / "cache")
    parser.add_argument("--seed", type=int, default=20261128)
    parser.add_argument("--max-tokens", type=int, default=2048)
    parser.add_argument("--startup-timeout", type=int, default=1800)
    args = parser.parse_args()

    model_path = args.artifact_root / args.model / args.quant
    candidates = list(model_path.rglob("*.gguf")) if model_path.exists() else []
    if len(candidates) != 1:
        raise SystemExit(f"Expected one GGUF under {model_path}; found {len(candidates)}")
    model_file = candidates[0]
    lock = json.loads((ROOT / "artifacts" / "huggingface-lock.json").read_text())
    model_key = args.model
    quant_key = args.quant.upper()
    locked = next(
        item for item in lock["artifacts"]
        if item["model"].lower().replace(" ", "-") == model_key
        and item["quantization"] == quant_key
    )
    actual_hash = sha256(model_file)
    if model_file.stat().st_size != locked["size_bytes"] or actual_hash != locked["sha256"]:
        raise SystemExit("Model file does not match the immutable Hugging Face lock")

    row = ROOT / "runs" / args.run_id / args.model / f"{args.quant}-{args.context // 1024}k"
    out = row / f"corrected-evaluation-{args.max_tokens}"
    out.mkdir(parents=True, exist_ok=False)
    config = out / "config"
    config.mkdir()
    for source, target in [
        (ROOT / "scripts" / "run_eval.py", config / "run_eval.py"),
        (ROOT / "scripts" / "audit_gpu_placement.py", config / "audit_gpu_placement.py"),
        (ROOT / "artifacts" / "huggingface-lock.json", config / "huggingface-lock.json"),
        (ROOT / "benchmarks" / "data-lock.json", config / "data-lock.json"),
        (ROOT / "benchmarks" / "frozen" / "quality-cases.jsonl", config / "quality-cases.jsonl"),
        (ROOT / "benchmarks" / "frozen" / "quality-manifest.json", config / "quality-manifest.json"),
        (ROOT / "benchmarks" / "tool-spec.json", config / "tool-spec.json"),
        (ROOT / "benchmarks" / "tool-cases.jsonl", config / "tool-cases.jsonl"),
    ]:
        target.write_bytes(source.read_bytes())

    label = f"{args.quant}-{args.context // 1024}k-corrected-{args.max_tokens}"
    command = [
        str(args.llama_server), "--model", str(model_file),
        "--ctx-size", str(args.context), "--n-gpu-layers", "99",
        "--threads", "32", "--threads-batch", "32", "--parallel", "1",
        "--no-cache-prompt", "--slot-prompt-similarity", "0", "--no-webui",
        "--metrics", "--perf", "--verbose", "--port", "8080",
    ]
    (out / "server-command.json").write_text(json.dumps({
        "argv": command, "model_sha256": actual_hash, "context": args.context,
        "quant": quant_key, "started_at_utc": utc(), "purpose": "corrected accuracy/tool pass",
    }, indent=2) + "\n")
    (out / "environment").mkdir()
    for name, cmd in [
        ("llama-server-version.txt", [str(args.llama_server), "--version"]),
        ("nvidia-smi.txt", ["nvidia-smi", "-q"]),
        ("gpu-list.csv", ["nvidia-smi", "--query-gpu=name,uuid,memory.total,driver_version", "--format=csv"]),
    ]:
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False)
        (out / "environment" / name).write_text(result.stdout)

    log_file = (out / "server.log").open("w")
    process = subprocess.Popen(command, stdout=log_file, stderr=subprocess.STDOUT, text=True)
    started = time.monotonic()
    while time.monotonic() - started < args.startup_timeout:
        if healthy("http://127.0.0.1:8080/health"):
            break
        if process.poll() is not None:
            break
        time.sleep(2)
    else:
        (out / "status.json").write_text(json.dumps({"status": "startup_timeout", "time_utc": utc()}, indent=2) + "\n")
        process.send_signal(signal.SIGTERM)
        process.wait(timeout=60)
        log_file.close()
        return

    if not healthy("http://127.0.0.1:8080/health"):
        (out / "status.json").write_text(json.dumps({"status": "load_failed", "return_code": process.poll(), "time_utc": utc()}, indent=2) + "\n")
        log_file.close()
        return

    audit_path = out / "placement-audit.json"
    audit = subprocess.run(
        ["python3", str(ROOT / "scripts" / "audit_gpu_placement.py"), str(out / "server.log")],
        stdout=audit_path.open("w"), stderr=subprocess.STDOUT, check=False,
    )
    if audit.returncode != 0:
        (out / "status.json").write_text(json.dumps({"status": "invalid_gpu_placement", "time_utc": utc()}, indent=2) + "\n")
        process.send_signal(signal.SIGTERM)
        process.wait(timeout=60)
        log_file.close()
        return

    statuses = {}
    for kind in ("quality", "tools"):
        eval_cmd = [
            "python3", str(ROOT / "scripts" / "run_eval.py"),
            "--base-url", "http://127.0.0.1:8080", "--run-dir", str(out),
            "--kind", kind, "--label", label, "--model-id", "local-model",
            "--seed", str(args.seed), "--max-tokens", str(args.max_tokens),
        ]
        with (out / f"{kind}-runner.log").open("w") as stream:
            result = subprocess.run(eval_cmd, stdout=stream, stderr=subprocess.STDOUT, check=False)
        statuses[kind] = {"return_code": result.returncode, "finished_at_utc": utc()}
        if result.returncode:
            break
    process.send_signal(signal.SIGTERM)
    try:
        process.wait(timeout=60)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
    log_file.close()
    (out / "server-stop.json").write_text(json.dumps({"return_code": process.returncode, "stopped_at_utc": utc()}, indent=2) + "\n")
    (out / "status.json").write_text(json.dumps({"status": "complete" if len(statuses) == 2 and all(x["return_code"] == 0 for x in statuses.values()) else "evaluation_error", "evaluations": statuses, "time_utc": utc()}, indent=2) + "\n")


if __name__ == "__main__":
    main()
