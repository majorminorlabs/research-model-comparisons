#!/usr/bin/env python3
"""Summarize the unchanged Inkblot 120-trial suite without changing its scores."""
from __future__ import annotations

import argparse
import csv
import json
import sqlite3
from collections import Counter
from pathlib import Path


def load_trial_raw(raw_path: str | None, raw_root: Path) -> dict:
    if not raw_path:
        return {}
    try:
        path = Path(raw_path)
        if not path.exists():
            path = raw_root / path.name
        return json.loads(path.read_text())
    except Exception as exc:
        return {"_raw_read_error": type(exc).__name__}


def finish_reasons(raw: dict) -> list[str | None]:
    result = []
    interaction = raw.get("interaction") or {}
    for body in interaction.get("responses") or []:
        response = body.get("response") or {}
        choices = response.get("choices") or []
        result.append(choices[0].get("finish_reason") if choices else None)
    return result


def calls_from(raw: dict) -> list[dict]:
    calls = []
    interaction = raw.get("interaction") or {}
    for turn, body in enumerate(interaction.get("responses") or [], 1):
        response = body.get("response") or {}
        choices = response.get("choices") or []
        if not choices:
            continue
        msg = choices[0].get("message") or {}
        for call in msg.get("tool_calls") or []:
            fn = call.get("function") or {}
            arg_text = fn.get("arguments") or "{}"
            try:
                args = json.loads(arg_text)
                json_valid = True
            except Exception:
                args = None
                json_valid = False
            calls.append({
                "turn": turn,
                "name": fn.get("name"),
                "arguments_json_valid": json_valid,
                "arguments_object_valid": json_valid and isinstance(args, dict) and "tool" not in args,
            })
    return calls


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--database", type=Path, required=True)
    p.add_argument("--tasks", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--raw-root", type=Path)
    p.add_argument("--model", required=True)
    args = p.parse_args()
    if args.raw_root is None:
        args.raw_root = args.database.parent / "raw"
    tasks = {x["id"]: x for x in json.loads(args.tasks.read_text())}
    db = sqlite3.connect(args.database)
    db.row_factory = sqlite3.Row
    rows = [dict(x) for x in db.execute("SELECT * FROM trials ORDER BY task_id,repetition")]
    db.close()

    category = Counter()
    cap_summary = Counter()
    call_summary = Counter()
    uncapped_success = uncapped_trials = final_uncapped_success = final_uncapped_trials = 0
    detailed = []
    for row in rows:
        task = tasks.get(row["task_id"], {})
        cat = task.get("category", "unknown")
        category[(cat, "trials")] += 1
        category[(cat, "successes")] += int(row.get("success") or 0)
        raw = load_trial_raw(row.get("raw_path"), args.raw_root)
        reasons = finish_reasons(raw)
        any_cap = "length" in reasons
        final_cap = bool(reasons and reasons[-1] == "length")
        cap_summary["any_response_cap_trials"] += int(any_cap)
        cap_summary["final_response_cap_trials"] += int(final_cap)
        cap_summary["any_response_cap_responses"] += sum(x == "length" for x in reasons)
        cap_summary["trials_with_missing_raw"] += int("_raw_read_error" in raw)
        success = int(row.get("success") or 0)
        if not any_cap:
            uncapped_trials += 1
            uncapped_success += success
        if not final_cap:
            final_uncapped_trials += 1
            final_uncapped_success += success
        tools_expected = task.get("expected_calls") is not None
        call_summary["tool_trials"] += int(tools_expected)
        calls = calls_from(raw)
        for call in calls:
            call_summary["observed_calls"] += 1
            call_summary["json_arguments_valid"] += int(call["arguments_json_valid"])
            call_summary["object_arguments_valid"] += int(call["arguments_object_valid"])
            allowed = {
                (x.get("function") or {}).get("name", x.get("name"))
                for x in task.get("tool_definitions", [])
            }
            call_summary["known_tool_name"] += int(call["name"] in allowed)
        trace = (raw.get("tool_trace") or [])
        call_summary["simulator_calls"] += len(trace)
        call_summary["simulator_successes"] += sum(bool(x.get("ok")) for x in trace)
        detailed.append({
            "model": args.model,
            "task_id": row["task_id"],
            "repetition": row["repetition"],
            "category": cat,
            "status": row.get("status"),
            "success": success,
            "failure_class": row.get("failure_class"),
            "finish_reasons": reasons,
            "any_response_cap_hit": any_cap,
            "final_response_cap_hit": final_cap,
            "tool_calls": calls,
        })

    args.out.mkdir(parents=True, exist_ok=True)
    cats = []
    for cat in sorted({key[0] for key in category}):
        n = category[(cat, "trials")]
        k = category[(cat, "successes")]
        cats.append({"category": cat, "successes": k, "trials": n, "accuracy": k / n if n else None})
    total_success = sum(int(x.get("success") or 0) for x in rows)
    total = len(rows)
    report = {
        "model": args.model,
        "trials": total,
        "successes": total_success,
        "accuracy": total_success / total if total else None,
        "category_scores": cats,
        "cap_hits": {
            **cap_summary,
            "trial_score_with_all_trials": {"successes": total_success, "trials": total},
            "score_excluding_any_trial_with_any_capped_turn": {"successes": uncapped_success, "trials": uncapped_trials, "accuracy": uncapped_success / uncapped_trials if uncapped_trials else None},
            "score_excluding_trials_with_capped_final_response": {"successes": final_uncapped_success, "trials": final_uncapped_trials, "accuracy": final_uncapped_success / final_uncapped_trials if final_uncapped_trials else None},
        },
        "tool_call_parsing": dict(call_summary),
        "score_rule_note": "The suite's original fixed scorer and truncation rule remain authoritative. Cap-excluded slices are additional diagnostics; they do not replace the official all-trial score.",
    }
    (args.out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    with (args.out / "trials.csv").open("w", newline="") as stream:
        fields = list(detailed[0]) if detailed else ["model", "task_id", "repetition", "category", "status", "success", "failure_class", "finish_reasons", "any_response_cap_hit", "final_response_cap_hit", "tool_calls"]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in detailed:
            writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v for k, v in row.items()})
    print(json.dumps({"model": args.model, "trials": total, "successes": total_success, "cap_hit_trials": cap_summary["any_response_cap_trials"], "tool_calls": call_summary["observed_calls"], "summary": str(args.out / "summary.json")}, indent=2))


if __name__ == "__main__":
    main()
