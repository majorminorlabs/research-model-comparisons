#!/usr/bin/env python3
"""Rebuild streaming metrics from retained SSE events, including reasoning channels."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir", type=Path, help="One model's archived run directory")
    args = parser.parse_args()
    report = []
    for event_file in sorted(args.run_dir.rglob("speed/**/repeat-*/stream-events.jsonl")):
        case_dir = event_file.parent
        metrics_file = case_dir / "metrics.json"
        if not metrics_file.exists():
            continue
        original = json.loads(metrics_file.read_text())
        initial_file = case_dir / "metrics-initial.json"
        if not initial_file.exists():
            initial_file.write_text(json.dumps(original, indent=2, ensure_ascii=False) + "\n")
        first_token_s = None
        first_reasoning_s = None
        first_content_s = None
        reasoning: list[str] = []
        visible: list[str] = []
        usage: dict = {}
        timings: dict = {}
        for raw_line in event_file.read_text().splitlines():
            try:
                event = json.loads(raw_line)
                line = event.get("line", "")
                elapsed = event.get("elapsed_seconds")
                if not line.startswith("data: ") or line[6:] == "[DONE]":
                    continue
                payload = json.loads(line[6:])
            except (json.JSONDecodeError, TypeError):
                continue
            choices = payload.get("choices") or []
            if choices:
                delta = choices[0].get("delta") or {}
                content = delta.get("content")
                think = delta.get("reasoning_content")
                if content:
                    visible.append(content)
                    if first_content_s is None:
                        first_content_s = elapsed
                if think:
                    reasoning.append(think)
                    if first_reasoning_s is None:
                        first_reasoning_s = elapsed
                if (content or think) and first_token_s is None:
                    first_token_s = elapsed
            if payload.get("usage"):
                usage = payload["usage"]
            if payload.get("timings"):
                timings = payload["timings"]

        end_to_end = original.get("end_to_end_seconds")
        completion = usage.get("completion_tokens", original.get("completion_tokens"))
        tps = None
        if completion and first_token_s is not None and end_to_end and end_to_end > first_token_s:
            tps = completion / (end_to_end - first_token_s)
        visible_text = "".join(visible)
        reasoning_text = "".join(reasoning)
        (case_dir / "generated-text.txt").write_text(visible_text)
        (case_dir / "reasoning-text.txt").write_text(reasoning_text)
        metrics = {
            **original,
            "ttft_seconds": first_token_s,
            "ttft_channel": "first_content_or_reasoning_token",
            "first_reasoning_token_seconds": first_reasoning_s,
            "first_visible_content_token_seconds": first_content_s,
            "completion_tokens": completion,
            "decode_tokens_per_second": tps,
            "server_prompt_eval_tokens": timings.get("prompt_n", original.get("server_prompt_eval_tokens")),
            "server_prompt_eval_ms": timings.get("prompt_ms", original.get("server_prompt_eval_ms")),
            "server_decode_tokens": timings.get("predicted_n", original.get("server_decode_tokens")),
            "server_decode_ms": timings.get("predicted_ms", original.get("server_decode_ms")),
            "generated_content_chunks": sum(bool(x) for x in visible),
            "generated_reasoning_chunks": sum(bool(x) for x in reasoning),
            "metrics_reconciled_from_raw_stream": True,
        }
        if metrics["server_prompt_eval_tokens"] and metrics["server_prompt_eval_ms"]:
            metrics["server_prompt_eval_tokens_per_second"] = (
                metrics["server_prompt_eval_tokens"] * 1000 / metrics["server_prompt_eval_ms"]
            )
        if metrics["server_decode_tokens"] and metrics["server_decode_ms"]:
            metrics["server_decode_tokens_per_second"] = (
                metrics["server_decode_tokens"] * 1000 / metrics["server_decode_ms"]
            )
        if original.get("case") == "near-capacity":
            expected = original.get("retrieval_expected", "ZX-7319-QP")
            metrics["retrieval_success"] = expected in visible_text
            metrics["retrieval_any_channel"] = expected in (reasoning_text + visible_text)
            metrics["retrieval_reasoning_only"] = expected in reasoning_text and expected not in visible_text
            metrics["retrieval_checked_channels"] = ["content", "reasoning_content"]
        metrics_file.write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + "\n")
        report.append({
            "metrics": str(metrics_file),
            "ttft_seconds": first_token_s,
            "visible_content_chunks": metrics["generated_content_chunks"],
            "reasoning_chunks": metrics["generated_reasoning_chunks"],
            "completion_tokens": completion,
            "reconciled": True,
        })
    report_path = args.run_dir / "speed-metrics-reconciliation.json"
    report_path.write_text(json.dumps({"run_dir": str(args.run_dir), "files": report}, indent=2) + "\n")
    reconciled_rows = [
        json.loads(metrics_file.read_text())
        for metrics_file in sorted(args.run_dir.glob("speed/**/repeat-*/metrics.json"))
    ]
    for source_file in sorted((args.run_dir / "scores").glob("speed-*.json")):
        if source_file.stem.endswith(("-reconciled", "-initial")):
            continue
        summary_file = source_file.with_name(source_file.stem + "-reconciled.json")
        # Keep the original aggregate untouched; this derived file reflects the
        # metrics rebuilt from each retained SSE stream above.
        summary = json.loads(source_file.read_text())
        summary["results"] = reconciled_rows
        summary["metrics_reconciled_from_raw_stream"] = True
        summary_file.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"reconciled_metrics": len(report), "report": str(report_path)}, indent=2))


if __name__ == "__main__":
    main()
