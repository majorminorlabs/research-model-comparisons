#!/usr/bin/env python3
"""Transfer, execute, export, and delete one accuracy-only Secure Cloud pod."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tarfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN_ID = "inkblot-120-accuracy-2026-11-28-01"
RUN = ROOT / "runs" / RUN_ID


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def cmd(args, timeout=120):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def jload(text):
    try:
        return json.loads(text)
    except Exception:
        return None


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")


def get_ssh(pod_id: str):
    result = cmd(["runpodctl", "pod", "get", pod_id, "-o", "json"])
    obj = jload(result.stdout)
    if result.returncode or not isinstance(obj, dict):
        return None
    ssh = obj.get("ssh") or {}
    key = ssh.get("ssh_key") or {}
    ip, port, path = ssh.get("ip"), ssh.get("port"), key.get("path")
    if not (ip and port and path):
        return None
    return str(ip), str(port), str(Path(path).expanduser())


def remote(sshargs, target: str, command: str, timeout=60):
    return cmd(["ssh", *sshargs, target, command], timeout=timeout)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--model", choices=("inkling-2-mini", "qwen3.6-35b-a3b"), required=True)
    args = p.parse_args()
    slug = args.model
    model_name = "Inkling 2 Mini" if slug == "inkling-2-mini" else "Qwen3.6-35B-A3B"
    pod_file = RUN / "preflight" / f"{slug}-pod.json"
    pod = json.loads(pod_file.read_text())
    pod_id = pod["pod_id"]
    target = None
    key_path = None
    ip = port = None
    for attempt in range(180):
        data = get_ssh(pod_id)
        if data:
            ip, port, key_path = data
            sshargs = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=6", "-o", "StrictHostKeyChecking=accept-new", "-i", key_path, "-p", port]
            probe = remote(sshargs, f"root@{ip}", "true", timeout=10)
            if probe.returncode == 0:
                target = f"root@{ip}"
                break
        if attempt % 6 == 0:
            print(json.dumps({"model": slug, "stage": "waiting_for_ssh", "elapsed_seconds": attempt * 10}), flush=True)
        time.sleep(10)
    if not target:
        write_json(RUN / "preflight" / f"{slug}-ssh-failure.json", {"model": slug, "pod_id": pod_id, "time_utc": now(), "error": "SSH did not become reachable"})
        return 2

    sshargs = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "-o", "StrictHostKeyChecking=accept-new", "-i", key_path, "-p", port]
    scpargs = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "-o", "StrictHostKeyChecking=accept-new", "-i", key_path, "-P", port]
    remote_root = "/workspace/accuracy-rerun"
    bundle = RUN / "source-bundle-v2.tar.gz"
    mk = remote(sshargs, target, f"mkdir -p {shlex.quote(remote_root)}", timeout=30)
    if mk.returncode:
        return 3
    cp = cmd(["scp", *scpargs, str(bundle), f"{target}:{remote_root}/source-bundle.tar.gz"], timeout=300)
    if cp.returncode:
        write_json(RUN / "preflight" / f"{slug}-transfer-failure.json", {"model": slug, "time_utc": now(), "stage": "source_bundle_upload", "returncode": cp.returncode})
        return 4
    extract = remote(sshargs, target, f"cd {remote_root} && tar -xzf source-bundle.tar.gz && chmod +x scripts/run_inkblot_accuracy_pod.sh", timeout=60)
    if extract.returncode:
        return 5

    remote_model_dir = f"{remote_root}/runs/{RUN_ID}/models/{slug}"
    launch = (
        f"mkdir -p {shlex.quote(remote_model_dir)}; "
        f"nohup env MODEL_SLUG={shlex.quote(slug)} MODEL_NAME={shlex.quote(model_name)} "
        f"bash {remote_root}/scripts/run_inkblot_accuracy_pod.sh "
        f"> {remote_root}/launch-{slug}.log 2>&1 < /dev/null & echo $! > {remote_root}/launch-{slug}.pid"
    )
    started = remote(sshargs, target, launch, timeout=30)
    if started.returncode:
        return 6
    print(json.dumps({"model": slug, "stage": "remote_run_started", "region": pod.get("secure_cloud_region")}), flush=True)

    complete = False
    exit_seen = False
    for poll in range(240):
        query = (
            f"if test -f {remote_model_dir}/complete.json; then cat {remote_model_dir}/complete.json; "
            f"elif test -f {remote_root}/launch-{slug}.pid && kill -0 $(cat {remote_root}/launch-{slug}.pid) 2>/dev/null; "
            "then echo RUNNING; else echo EXITED_NO_COMPLETE; fi"
        )
        check = remote(sshargs, target, query, timeout=30)
        state = check.stdout.strip() if check.returncode == 0 else "SSH_RETRY"
        if state.startswith("{"):
            data = jload(state)
            if data and data.get("status") == "complete":
                complete = True
                write_json(RUN / "preflight" / f"{slug}-remote-completion.json", data | {"observed_at_utc": now()})
                print(json.dumps({"model": slug, "stage": "remote_run_complete", "polls": poll}), flush=True)
                break
        if state == "EXITED_NO_COMPLETE":
            exit_seen = True
            print(json.dumps({"model": slug, "stage": "remote_run_exited_without_complete", "polls": poll}), flush=True)
            break
        if poll % 2 == 0:
            print(json.dumps({"model": slug, "stage": "running_accuracy_trials", "elapsed_minutes": poll // 2}), flush=True)
        time.sleep(30)

    # Export all records even if the runner failed or timed out; never discard a partial run.
    remote_tar = f"{remote_root}/export-{slug}.tar.gz"
    tar_cmd = f"tar -czf {remote_tar} -C {remote_root}/runs/{RUN_ID}/models {shlex.quote(slug)} && sha256sum {remote_tar}"
    tar_result = remote(sshargs, target, tar_cmd, timeout=900)
    if tar_result.returncode:
        write_json(RUN / "preflight" / f"{slug}-export-failure.json", {"model": slug, "pod_id": pod_id, "time_utc": now(), "stage": "remote_archive", "returncode": tar_result.returncode})
        return 7
    archive_local = RUN / "exports" / f"{slug}-pod-runs.tar.gz"
    archive_local.parent.mkdir(parents=True, exist_ok=True)
    get = cmd(["scp", *scpargs, f"{target}:{remote_tar}", str(archive_local)], timeout=900)
    if get.returncode:
        write_json(RUN / "preflight" / f"{slug}-export-failure.json", {"model": slug, "pod_id": pod_id, "time_utc": now(), "stage": "archive_download", "returncode": get.returncode})
        return 8
    digest = sha(archive_local)
    remote_digest = re.search(r"\b([0-9a-f]{64})\b", tar_result.stdout)
    if not remote_digest or remote_digest.group(1) != digest:
        write_json(RUN / "preflight" / f"{slug}-export-failure.json", {"model": slug, "pod_id": pod_id, "time_utc": now(), "stage": "archive_sha256_mismatch", "local_sha256": digest, "remote_sha256": remote_digest.group(1) if remote_digest else None})
        return 8
    (archive_local.with_suffix(archive_local.suffix + ".sha256")).write_text(f"{digest}  {archive_local.name}\n")
    extract_to = RUN / "models"
    extract_to.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive_local, "r:gz") as tf:
        # The archive contains only the model-specific run directory.
        for member in tf.getmembers():
            if not (member.name == slug or member.name.startswith(slug + "/")):
                raise RuntimeError("unexpected archive member path")
        tf.extractall(extract_to, filter="data")
    local_model = extract_to / slug
    write_json(RUN / "preflight" / f"{slug}-export-verification.json", {
        "model": slug,
        "archive": str(archive_local.relative_to(ROOT)),
        "archive_sha256": digest,
        "archive_bytes": archive_local.stat().st_size,
        "local_model_directory": str(local_model.relative_to(ROOT)),
        "remote_run_complete": complete,
        "remote_process_exited_without_complete": exit_seen,
        "copied_at_utc": now(),
    })
    print(json.dumps({"model": slug, "stage": "export_verified", "archive_sha256": digest, "complete": complete}), flush=True)

    # Stop and delete only after the raw export has been copied locally.
    stop = cmd(["runpodctl", "pod", "stop", pod_id, "-o", "json"], timeout=120)
    stop_data = jload(stop.stdout) or {}
    stopped = RUN / "preflight" / f"{slug}-pod-final-status.json"
    status = {
        "id": pod_id,
        "model": slug,
        "desiredStatus": stop_data.get("desiredStatus"),
        "runtimeStatus": None,
        "createdAt": pod.get("created_at"),
        "costPerHr": pod.get("rate_usd_per_gpu_hour"),
        "gpuId": pod.get("gpu"),
        "gpuCount": pod.get("gpu_count"),
        "containerDiskInGb": pod.get("container_disk_gb"),
        "secureCloudRegion": pod.get("secure_cloud_region"),
        "local_stop_observed_at_utc": now(),
    }
    for _ in range(24):
        info = cmd(["runpodctl", "pod", "get", pod_id, "-o", "json"], timeout=60)
        obj = jload(info.stdout)
        if isinstance(obj, dict):
            status["desiredStatus"] = obj.get("desiredStatus", status["desiredStatus"])
            status["runtimeStatus"] = obj.get("runtimeStatus")
        if status["runtimeStatus"] in ("stopped", "terminated") or status["desiredStatus"] in ("EXITED", "TERMINATED"):
            break
        time.sleep(5)
    write_json(stopped, status)
    delete = cmd(["runpodctl", "pod", "delete", pod_id, "-o", "json"], timeout=120)
    delete_data = jload(delete.stdout) or {}
    write_json(RUN / "preflight" / f"{slug}-pod-delete.json", {"model": slug, "pod_id": pod_id, "returncode": delete.returncode, "observed_at_utc": now(), "response_status": delete_data.get("status")})
    absent = False
    for _ in range(24):
        listing = cmd(["runpodctl", "pod", "list", "-o", "json"], timeout=60)
        data = jload(listing.stdout)
        pods = data if isinstance(data, list) else (data or {}).get("pods", [])
        if not any(isinstance(x, dict) and x.get("id") == pod_id for x in pods):
            absent = True
            break
        time.sleep(5)
    write_json(RUN / "preflight" / f"{slug}-pod-absent.json", {"model": slug, "pod_id": pod_id, "absent_from_pod_list": absent, "checked_at_utc": now()})
    if not absent:
        print(json.dumps({"model": slug, "stage": "pod_still_listed_after_delete"}), flush=True)
        return 9

    # Calculate a local estimate from RunPod's create/stop interval; invoice may vary.
    try:
        created = dt.datetime.strptime(pod["created_at"].removesuffix(" UTC"), "%Y-%m-%d %H:%M:%S.%f %z")
        ended = dt.datetime.fromisoformat(status["local_stop_observed_at_utc"])
        hours = (ended - created).total_seconds() / 3600
        status["elapsed_billable_hours_estimate"] = hours
        status["gpu_cost_estimate_usd"] = hours * float(pod["rate_usd_per_gpu_hour"])
        write_json(stopped, status)
    except Exception:
        pass
    print(json.dumps({"model": slug, "stage": "pod_deleted_and_absent", "archive_sha256": digest}), flush=True)
    return 0 if complete else 10


if __name__ == "__main__":
    raise SystemExit(main())
