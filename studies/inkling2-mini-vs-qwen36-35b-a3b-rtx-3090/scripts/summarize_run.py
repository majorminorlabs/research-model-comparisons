#!/usr/bin/env python3
"""Build filterable comparison tables from an untouched archived run."""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
from pathlib import Path


def read_json(path: Path):
    return json.loads(path.read_text()) if path.exists() else None


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def median(values):
    values = [x for x in values if isinstance(x, (int, float)) and math.isfinite(x)]
    return statistics.median(values) if values else None


def wilson(successes: int, total: int, z: float = 1.96):
    if total == 0:
        return None, None
    p = successes / total
    denominator = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denominator
    radius = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return max(0, center - radius), min(1, center + radius)


def peak_gpu_mib(telemetry: Path):
    values = []
    if not telemetry.exists():
        return None
    for line in telemetry.read_text().splitlines():
        try:
            record = json.loads(line)
            fields = [part.strip() for part in record.get("gpu", "").split(",")]
            values.append(float(fields[4]))
        except (ValueError, IndexError, json.JSONDecodeError):
            continue
    return max(values) if values else None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args()
    run_dir = args.run_dir
    analysis = run_dir / "analysis"
    matrix_rows, speed_rows, quality_rows, tool_rows = [], [], [], []

    for model_dir in sorted(p for p in run_dir.iterdir() if p.is_dir() and p.name in {"inkling-2-mini", "qwen3.6-35b-a3b"}):
        for row_dir in sorted(p for p in model_dir.iterdir() if p.is_dir() and (p.name.endswith("-64k") or p.name.endswith("-128k") or p.name.endswith("-256k"))):
            quant, ctx_label = row_dir.name.rsplit("-", 1)
            context_k = int(ctx_label[:-1])
            load = read_json(row_dir / "load-result.json") or {}
            placement = read_json(row_dir / "placement-audit.json") or {}
            telemetry = peak_gpu_mib(row_dir / "telemetry" / "gpu.jsonl")
            matrix_rows.append({
                "model": model_dir.name, "quant": quant.upper(), "context_k": context_k,
                "loaded": load.get("loaded"), "startup_seconds": load.get("startup_seconds"),
                "all_layers_cuda": placement.get("passes_no_cpu_layer_offload"),
                "layer_count": placement.get("model_layer_count"),
                "reported_full_gpu_layer_offload": placement.get("reported_full_gpu_layer_offload"),
                "peak_gpu_memory_mib": telemetry,
            })

            speed_files = list((row_dir / "scores").glob("speed-*-reconciled.json"))
            if not speed_files:
                speed_files = list((row_dir / "scores").glob("speed-*.json"))
            speed_file = next(iter(speed_files), None)
            speed = read_json(speed_file) if speed_file else None
            if speed:
                grouped = {}
                for item in speed.get("results", []):
                    if item.get("case") in {"short", "near-capacity"}:
                        grouped.setdefault(item["case"], []).append(item)
                for case, repeats in grouped.items():
                    speed_rows.append({
                        "model": model_dir.name, "quant": quant.upper(), "context_k": context_k,
                        "case": case, "repeats": len(repeats),
                        "prompt_tokens_median": median([x.get("server_prompt_eval_tokens") or x.get("prompt_tokens") for x in repeats]),
                        "prompt_eval_tps_median": median([x.get("server_prompt_eval_tokens_per_second") for x in repeats]),
                        "decode_tps_median": median([x.get("server_decode_tokens_per_second") for x in repeats]),
                        "ttft_any_channel_median_s": median([x.get("ttft_seconds") for x in repeats]),
                        "ttft_visible_content_median_s": median([x.get("first_visible_content_token_seconds") for x in repeats]),
                        "end_to_end_median_s": median([x.get("end_to_end_seconds") for x in repeats]),
                        "visible_retrieval_successes": sum(x.get("retrieval_success") is True for x in repeats) if case == "near-capacity" else None,
                        "retrieval_repeats": len(repeats) if case == "near-capacity" else None,
                    })

            corrected = row_dir / "corrected-evaluation-2048"
            if corrected.exists():
                q_file = next(iter((corrected / "scores").glob("quality-*.json")), None)
                q_data = read_json(q_file) if q_file else None
                if q_data:
                    by_category = {}
                    response_meta = {}
                    for score_path in (corrected / "quality").rglob("score.json"):
                        case_score = read_json(score_path) or {}
                        response = read_json(score_path.with_name("response.json")) or {}
                        choices = response.get("body", {}).get("choices", [])
                        response_meta[case_score.get("case_id")] = {
                            "finish_reason": choices[0].get("finish_reason") if choices else None,
                            "output_was_capped": bool(choices and choices[0].get("finish_reason") == "length"),
                        }
                    for result in q_data.get("results", []):
                        quality_rows.append({"model": model_dir.name, "quant": quant.upper(), "context_k": context_k, **result, **response_meta.get(result.get("case_id"), {})})
                        category = result.get("category", "unknown")
                        by_category.setdefault(category, []).append(result)
                    by_category["ALL"] = list(q_data.get("results", []))
                    for category, results in by_category.items():
                        correct = sum(x.get("correct") is True for x in results)
                        low, high = wilson(correct, len(results))
                        uncapped = [x for x in results if not response_meta.get(x.get("case_id"), {}).get("output_was_capped")]
                        uncapped_correct = sum(x.get("correct") is True for x in uncapped)
                        tool_rows.append({
                            "model": model_dir.name, "quant": quant.upper(), "context_k": context_k,
                            "suite": "quality", "category": category, "cases": len(results),
                            "correct": correct, "accuracy": correct / len(results) if results else None,
                            "wilson95_low": low, "wilson95_high": high,
                            "output_cap_hits": sum(response_meta.get(x.get("case_id"), {}).get("output_was_capped", False) for x in results),
                            "uncapped_outputs": len(uncapped),
                            "accuracy_on_uncapped_outputs": uncapped_correct / len(uncapped) if uncapped else None,
                        })
                t_file = next(iter((corrected / "scores").glob("tools-*.json")), None)
                t_data = read_json(t_file) if t_file else None
                if t_data:
                    results = t_data.get("results", [])
                    for key, label in [("call_names_exact", "call_names"), ("arguments_exact", "arguments"), ("final_contains_expected", "final_answer")]:
                        successes = sum(x.get(key) is True for x in results)
                        low, high = wilson(successes, len(results))
                        tool_rows.append({
                            "model": model_dir.name, "quant": quant.upper(), "context_k": context_k,
                            "suite": "tools", "category": label, "cases": len(results),
                            "correct": successes, "accuracy": successes / len(results) if results else None,
                            "wilson95_low": low, "wilson95_high": high,
                        })

    write_csv(analysis / "matrix.csv", matrix_rows)
    write_csv(analysis / "speed-summary.csv", speed_rows)
    write_csv(analysis / "quality-items.csv", quality_rows)
    write_csv(analysis / "quality-tool-summary.csv", tool_rows)
    summary = {
        "run_id": run_dir.name,
        "matrix_rows": matrix_rows,
        "speed_summary": speed_rows,
        "quality_tool_summary": tool_rows,
        "quality_items_csv": "quality-items.csv",
        "method_note": "Accuracy/tool tables use the separately stored corrected-evaluation-2048 pass; initial 384-token scores remain in raw run folders as diagnostics.",
    }
    (analysis / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"analysis_dir": str(analysis), "matrix_rows": len(matrix_rows), "speed_rows": len(speed_rows), "quality_items": len(quality_rows), "score_groups": len(tool_rows)}, indent=2))


if __name__ == "__main__":
    main()
