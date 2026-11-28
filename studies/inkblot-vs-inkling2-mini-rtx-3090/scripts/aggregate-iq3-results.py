#!/usr/bin/env python3
"""Summarize the retained IQ3_S SQLite, math, speed, and context artifacts."""
import csv
import json
import re
import sqlite3
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results/iq3-addition"
LOGS = ROOT / "logs/remote/iq3-addition"
TASKS = {x["id"]: x for x in json.loads((ROOT / "suite/DATA/tasks.json").read_text())}
ARMS = {
    "daslab-iq3": "daslab-iq3",
    "base-llama-iq3": "base-llama-iq3",
    "inkblot-llama-iq3": "inkblot-llama-iq3",
}

summary = {"suite": {}, "math": {}, "speed_medians_tps": {}, "context": {}, "repetition": {}}
for arm, db_name in ARMS.items():
    db = sqlite3.connect(RESULTS / f"{db_name}.sqlite")
    rows = db.execute("select task_id,success,failure_class,response,raw_path from trials order by task_id,repetition").fetchall()
    categories = {}
    failures = {}
    repeated_rows = []
    for tid, success, failure, response, raw_path in rows:
        category = TASKS[tid]["category"]
        item = categories.setdefault(category, {"passed": 0, "trials": 0})
        item["passed"] += int(success or 0)
        item["trials"] += 1
        if not success:
            failures[failure or "unclassified"] = failures.get(failure or "unclassified", 0) + 1
        tokens = re.findall(r"\w+|[^\w\s]", response or "", re.UNICODE)
        found = None
        for width in range(8, 17):
            for i in range(max(0, len(tokens) - width * 2)):
                gram = tokens[i:i + width]
                if tokens[i + width:i + 2 * width] == gram and tokens[i + 2 * width:i + 3 * width] == gram:
                    found = " ".join(gram)
                    break
            if found:
                break
        if found:
            repeated_rows.append({"task_id": tid, "sequence": found[:180]})
    summary["suite"][arm] = {
        "trials": len(rows), "passed": sum(int(r[1] or 0) for r in rows),
        "categories": categories, "failures": failures,
    }
    summary["repetition"][arm] = {"responses_with_8plus_token_sequence_repeated_three_times": len(repeated_rows), "examples": repeated_rows[:5]}
    math_path = RESULTS / f"{arm}-heldout-math.jsonl"
    if math_path.exists():
        math_rows = [json.loads(line) for line in math_path.read_text().splitlines() if line.strip()]
        summary["math"][arm] = {
            "n": len(math_rows), "correct": sum(bool(r.get("correct")) for r in math_rows),
            "unanswered": sum(r.get("extracted") is None for r in math_rows),
        }
    db.close()

speed_prefixes = {
    "daslab-iq3": "base-daslab-GSQ-RCO",
    "base-llama-iq3": "base-llama",
    "inkblot-llama-iq3": "inkblot-llama",
}
for arm, prefix in speed_prefixes.items():
    metrics = {}
    for label, filename, want in [
        ("prefill_512_at_depth_0", "speed-empty", (512, 0, 0)),
        ("decode_128_at_depth_0", "speed-empty", (0, 128, 0)),
        ("prefill_512_at_depth_8192", "prefill-8k", (512, 0, 8192)),
        ("decode_128_at_depth_8192", "speed-8k", (0, 128, 8192)),
    ]:
        values = []
        for path in sorted(LOGS.glob(f"{prefix}-{filename}-r*.json")):
            data = json.loads(path.read_text())
            for row in data:
                key = (row.get("n_prompt"), row.get("n_gen"), row.get("n_depth"))
                if key == want and isinstance(row.get("avg_ts"), (int, float)):
                    values.append(float(row["avg_ts"]))
        metrics[label] = {"median_tps": statistics.median(values) if values else None, "runs": len(values), "values_tps": values}
    summary["speed_medians_tps"][arm] = metrics

fit_path = LOGS / "iq3-context-fit.csv"
if fit_path.exists():
    summary["context"]["fit_records"] = [line.split(",") for line in fit_path.read_text().splitlines() if line.strip()]
for path in sorted(LOGS.glob("*-context-*-vram.csv")):
    vals = []
    for line in path.read_text().splitlines():
        m = re.search(r",\s*(\d+)\s*MiB", line)
        if m:
            vals.append(int(m.group(1)))
    if vals:
        summary["context"][path.stem] = {"peak_vram_mib": max(vals), "samples": len(vals)}

(RESULTS / "iq3-analysis.json").write_text(json.dumps(summary, indent=2) + "\n")
with (RESULTS / "iq3-speed-medians.csv").open("w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["arm", "metric", "median_tps", "runs", "values_tps"])
    for arm, metrics in summary["speed_medians_tps"].items():
        for metric, row in metrics.items():
            writer.writerow([arm, metric, row["median_tps"], row["runs"], ";".join(map(str, row["values_tps"]))])
print(json.dumps({"analysis": str(RESULTS / "iq3-analysis.json"), "speed_medians": str(RESULTS / "iq3-speed-medians.csv"), "suite": summary["suite"], "math": summary["math"], "context": summary["context"], "repetition": summary["repetition"]}, indent=2))
