#!/usr/bin/env python3
"""Acquire one RunPod Secure RTX 3090, retrying every listed region safely."""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMAGE = "runpod/pytorch@sha256:3e874356857adfa3e8faa3fd913b65bd127f77a0fe2e489513e7775e1c1e16b1"
RUN = ROOT / "runs" / "inkblot-120-accuracy-2026-11-28-01"


def utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def cli(args: list[str], timeout: int = 180) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def parsed(text: str):
    try:
        return json.loads(text)
    except Exception:
        return None


def values(data, *keys):
    if isinstance(data, dict):
        for key in keys:
            if data.get(key) is not None:
                yield data[key]
        for value in data.values():
            yield from values(value, *keys)
    elif isinstance(data, list):
        for item in data:
            yield from values(item, *keys)


def append_jsonl(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(row, ensure_ascii=False) + "\n")
        stream.flush()


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--model", choices=("inkling-2-mini", "qwen3.6-35b-a3b"), required=True)
    args = p.parse_args()
    name = f"{args.model}-inkblot120-accuracy"
    status_path = RUN / "preflight" / f"{args.model}-pod.json"
    attempts_path = RUN / "preflight" / "secure-region-attempts.jsonl"
    sweep = 0
    while True:
        sweep += 1
        dc_result = cli(["runpodctl", "datacenter", "list", "-o", "json"])
        dc_data = parsed(dc_result.stdout)
        if dc_result.returncode or dc_data is None:
            append_jsonl(attempts_path, {"at_utc": utc(), "model": args.model, "sweep": sweep, "stage": "list_regions", "returncode": dc_result.returncode, "result": "retry"})
            print(json.dumps({"model": args.model, "sweep": sweep, "region_list_failed": True}), flush=True)
            time.sleep(30)
            continue
        if isinstance(dc_data, dict):
            regions = dc_data.get("datacenters", dc_data.get("data", []))
        else:
            regions = dc_data
        region_ids = [x.get("id") for x in regions if isinstance(x, dict) and x.get("id")]
        # Try all listed regions in every sweep; no Community Cloud or alternate SKU.
        for region in region_ids:
            started = utc()
            result = cli([
                "runpodctl", "pod", "create", "--image", IMAGE,
                "--gpu-id", "NVIDIA GeForce RTX 3090", "--gpu-count", "1",
                "--cloud-type", "SECURE", "--data-center-ids", region,
                "--container-disk-in-gb", "100", "--volume-in-gb", "0",
                "--ports", "22/tcp", "--name", name, "-o", "json",
            ])
            response = parsed(result.stdout)
            pod_ids = [x for x in values(response, "id", "podId") if isinstance(x, str) and len(x) >= 8]
            pod_id = pod_ids[0] if pod_ids else None
            # Do not persist/print raw CLI JSON or stderr: pod responses include SSH public-key env data.
            err = (result.stderr + " " + result.stdout).casefold()
            if pod_id:
                get_result = cli(["runpodctl", "pod", "get", pod_id, "--include-machine", "-o", "json"])
                pod_data = parsed(get_result.stdout)
                machine_list = list(values(pod_data, "machine"))
                machine = machine_list[0] if machine_list and isinstance(machine_list[0], dict) else {}
                body = pod_data.get("pod", pod_data) if isinstance(pod_data, dict) else {}
                started_at = None
                for obj in (body, machine):
                    if isinstance(obj, dict) and obj.get("createdAt"):
                        started_at = obj["createdAt"]
                record = {
                    "pod_id": pod_id,
                    "name": name,
                    "model": args.model,
                    "cloud_type": "SECURE",
                    "secure_cloud_region": region,
                    "gpu": "NVIDIA GeForce RTX 3090",
                    "gpu_count": 1,
                    "rate_usd_per_gpu_hour": 0.50,
                    "container_disk_gb": 100,
                    "volume_gb": 0,
                    "image": IMAGE,
                    "created_at": started_at,
                    "create_observed_at_utc": started,
                    "pod_record_captured_at_utc": utc(),
                    "runtime_status": body.get("runtimeStatus") if isinstance(body, dict) else None,
                    "desired_status": body.get("desiredStatus") if isinstance(body, dict) else None,
                }
                status_path.parent.mkdir(parents=True, exist_ok=True)
                status_path.write_text(json.dumps(record, indent=2) + "\n")
                append_jsonl(attempts_path, {"at_utc": started, "model": args.model, "sweep": sweep, "region": region, "returncode": result.returncode, "pod_id": pod_id, "result": "created"})
                print(json.dumps({"model": args.model, "pod_created": True, "region": region, "sweep": sweep}), flush=True)
                return
            if "no longer any instances" in err or "not enough capacity" in err or "no capacity" in err:
                category = "capacity_unavailable"
            elif "rate limit" in err:
                category = "rate_limited"
            else:
                category = "create_failed"
            append_jsonl(attempts_path, {"at_utc": started, "model": args.model, "sweep": sweep, "region": region, "returncode": result.returncode, "result": category})
        print(json.dumps({"model": args.model, "pod_created": False, "regions_checked": len(region_ids), "sweep": sweep, "retry_in_seconds": 60}), flush=True)
        time.sleep(60)


if __name__ == "__main__":
    main()
