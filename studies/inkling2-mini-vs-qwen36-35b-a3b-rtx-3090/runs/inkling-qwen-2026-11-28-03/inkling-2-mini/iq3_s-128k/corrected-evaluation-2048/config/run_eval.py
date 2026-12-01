#!/usr/bin/env python3
"""Run the frozen QA or mock-tool suite against a local llama.cpp server."""

from __future__ import annotations

import argparse
import ast
import json
import operator
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
QUALITY = ROOT / "benchmarks" / "frozen" / "quality-cases.jsonl"
TOOLS_CASES = ROOT / "benchmarks" / "tool-cases.jsonl"
TOOL_SPEC = ROOT / "benchmarks" / "tool-spec.json"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def write_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n")


def post_json(url: str, body: dict, timeout: int = 3600) -> tuple[dict, float, str]:
    payload = json.dumps(body, ensure_ascii=False).encode()
    request = urllib.request.Request(
        url, data=payload, headers={"Content-Type": "application/json"}, method="POST"
    )
    start = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8", "replace")
            status = str(response.status)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        status = str(exc.code)
    except Exception as exc:
        # Preserve transport failures as data so an interrupted case is visible.
        raw = json.dumps({"transport_error": type(exc).__name__, "message": str(exc)})
        status = "transport_error"
    elapsed = time.monotonic() - start
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        parsed = {"non_json_body": raw}
    return {"status": status, "body": parsed}, elapsed, raw


def option_letter(text: str) -> str | None:
    patterns = [
        r"(?im)^\s*(?:final\s+)?answer\s*(?:is|:)?\s*[`*_]*([A-J])[`*_]*\s*[.!]?\s*$",
        r"(?im)^\s*[`*_]*([A-J])[`*_]*\s*[.!]?\s*$",
    ]
    for pattern in patterns:
        matches = re.findall(pattern, text)
        if matches:
            return matches[-1].upper()
    return None


def numeric_final(text: str) -> str | None:
    markers = list(re.finditer(r"####\s*([-+]?(?:\d[\d,]*)(?:\.\d+)?)", text))
    if markers:
        return markers[-1].group(1).replace(",", "")
    markers = list(re.finditer(r"(?i)(?:final\s+answer|answer)\s*[:=]?\s*\$?\s*([-+]?(?:\d[\d,]*)(?:\.\d+)?)", text))
    if markers:
        return markers[-1].group(1).replace(",", "")
    numbers = re.findall(r"(?<![A-Za-z])\$?([-+]?(?:\d[\d,]*)(?:\.\d+)?)(?![A-Za-z])", text)
    return numbers[-1].replace(",", "") if numbers else None


def score_quality(case: dict, text: str) -> dict:
    scorer = case["scorer"]
    parsed = option_letter(text) if scorer == "option_letter" else numeric_final(text)
    expected = str(case["expected"]).strip().replace(",", "")
    return {"parsed": parsed, "expected": expected, "correct": parsed == expected}


def calculator(expression: str) -> float:
    operators = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.USub: operator.neg,
        ast.UAdd: operator.pos,
    }

    def visit(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.UnaryOp) and type(node.op) in operators:
            return operators[type(node.op)](visit(node.operand))
        if isinstance(node, ast.BinOp) and type(node.op) in operators:
            return operators[type(node.op)](visit(node.left), visit(node.right))
        raise ValueError("unsupported calculator expression")

    return round(visit(ast.parse(expression, mode="eval")), 2)


def dispatch(name: str, args: dict, mock: dict) -> dict:
    if name == "lookup_order":
        return mock["orders"].get(args.get("order_id"), {"error": "order not found"})
    if name == "calculator":
        try:
            return {"result": calculator(args["expression"])}
        except Exception as exc:  # returned as a deterministic mock tool error
            return {"error": str(exc)}
    if name == "search_product":
        q = str(args.get("query", "")).casefold()
        found = [p for p in mock["products"] if q in p["name"].casefold()]
        return {"products": found}
    if name == "get_stock":
        sku = str(args.get("sku", ""))
        return {"sku": sku, "quantity": mock["stock"].get(sku), "in_stock": mock["stock"].get(sku, 0) > 0}
    if name == "get_weather":
        city = str(args.get("city", "")).title()
        return {"city": city, **mock["weather"].get(city, {"error": "no mock forecast"})}
    return {"error": "unknown mock tool"}


def call_shape(message: dict) -> list[dict]:
    calls = []
    for call in message.get("tool_calls") or []:
        function = call.get("function", {})
        try:
            arguments = json.loads(function.get("arguments") or "{}")
        except json.JSONDecodeError:
            arguments = {"_invalid_json": function.get("arguments")}
        calls.append({"name": function.get("name"), "arguments": arguments, "id": call.get("id")})
    return calls


def run_quality(args: argparse.Namespace, run_dir: Path) -> None:
    cases = read_jsonl(QUALITY)
    rows = []
    for index, case in enumerate(cases, 1):
        case_dir = run_dir / "quality" / case["category"].replace("/", "__") / case["id"].replace("/", "_")
        request_body = {
            "model": args.model_id,
            "messages": [{"role": "user", "content": case["prompt"]}],
            "temperature": 0,
            "top_p": 1,
            "seed": args.seed,
            "max_tokens": args.max_tokens,
            "stream": False,
        }
        write_json(case_dir / "request.json", request_body)
        response, elapsed, raw = post_json(args.base_url.rstrip("/") + "/v1/chat/completions", request_body)
        write_json(case_dir / "response.json", response)
        (case_dir / "response.raw.json").write_text(raw)
        choices = response["body"].get("choices", []) if isinstance(response["body"], dict) else []
        message = choices[0].get("message", {}) if choices else {}
        content = message.get("content") or ""
        score = score_quality(case, content)
        row = {
            "case_id": case["id"], "dataset": case["dataset"], "category": case["category"],
            "http_status": response["status"], "elapsed_seconds": elapsed,
            "prompt_tokens": response["body"].get("usage", {}).get("prompt_tokens") if isinstance(response["body"], dict) else None,
            "completion_tokens": response["body"].get("usage", {}).get("completion_tokens") if isinstance(response["body"], dict) else None,
            **score,
        }
        write_json(case_dir / "score.json", row)
        rows.append(row)
        print(f"[{index}/{len(cases)}] {case['id']} correct={score['correct']} elapsed={elapsed:.2f}s")
    write_json(run_dir / "scores" / f"quality-{args.label}.json", {"label": args.label, "results": rows})


def run_tools(args: argparse.Namespace, run_dir: Path) -> None:
    cases = read_jsonl(TOOLS_CASES)
    spec = json.loads(TOOL_SPEC.read_text())
    rows = []
    for index, case in enumerate(cases, 1):
        case_dir = run_dir / "tools" / case["id"]
        messages = [{"role": "user", "content": case["prompt"]}]
        request_log = []
        response_log = []
        observed_calls: list[dict] = []
        total_elapsed = 0.0
        final_content = ""
        for turn in range(4):
            body = {
                "model": args.model_id,
                "messages": messages,
                "tools": spec["tools"],
                "tool_choice": "auto",
                "temperature": 0,
                "top_p": 1,
                "seed": args.seed,
                "max_tokens": args.max_tokens,
                "stream": False,
            }
            response, elapsed, raw = post_json(args.base_url.rstrip("/") + "/v1/chat/completions", body)
            request_log.append(body)
            response_log.append({"parsed": response, "raw": raw, "elapsed_seconds": elapsed})
            total_elapsed += elapsed
            choices = response["body"].get("choices", []) if isinstance(response["body"], dict) else []
            if not choices:
                break
            message = choices[0].get("message", {})
            calls = call_shape(message)
            final_content = message.get("content") or ""
            messages.append(message)
            if not calls:
                break
            observed_calls.extend([{k: v for k, v in c.items() if k != "id"} for c in calls])
            for call in calls:
                result = dispatch(call["name"], call["arguments"], spec["mock_data"])
                messages.append({
                    "role": "tool", "tool_call_id": call["id"],
                    "name": call["name"], "content": json.dumps(result, sort_keys=True),
                })

        expected = case["expected_calls"]
        observed_core = [{"name": c["name"], "arguments": c["arguments"]} for c in observed_calls]
        names_exact = [c["name"] for c in observed_core] == [c["name"] for c in expected]
        args_exact = [c["arguments"] for c in observed_core] == [c["arguments"] for c in expected]
        final_ok = all(term.casefold() in final_content.casefold() for term in case["expected_final_contains"])
        row = {
            "case_id": case["id"], "http_statuses": [r["parsed"]["status"] for r in response_log],
            "elapsed_seconds": total_elapsed, "expected_calls": expected,
            "observed_calls": observed_core, "call_names_exact": names_exact,
            "arguments_exact": args_exact, "final_text": final_content,
            "final_contains_expected": final_ok,
        }
        write_json(case_dir / "requests.json", request_log)
        write_json(case_dir / "responses.json", response_log)
        write_json(case_dir / "messages.json", messages)
        write_json(case_dir / "score.json", row)
        rows.append(row)
        print(f"[{index}/{len(cases)}] {case['id']} calls={names_exact and args_exact} final={final_ok}")
    write_json(run_dir / "scores" / f"tools-{args.label}.json", {"label": args.label, "results": rows})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True, help="llama-server OpenAI-compatible base URL")
    parser.add_argument("--label", required=True, help="model/quant/context label for output paths")
    parser.add_argument("--model-id", default="local-model")
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--kind", choices=["quality", "tools"], required=True)
    parser.add_argument("--seed", type=int, default=20261128)
    parser.add_argument("--max-tokens", type=int, default=2048,
                        help="Completion budget shared by quality and tool cases")
    args = parser.parse_args()
    args.run_dir.mkdir(parents=True, exist_ok=True)
    write_json(args.run_dir / f"eval-config-{args.label}.json", {
        "kind": args.kind, "label": args.label, "base_url": args.base_url,
        "model_id": args.model_id, "seed": args.seed, "temperature": 0,
        "max_tokens": args.max_tokens,
        "parallel_requests": 1, "started_at_utc": utc_now(),
    })
    if args.kind == "quality":
        run_quality(args, args.run_dir)
    else:
        run_tools(args, args.run_dir)


if __name__ == "__main__":
    main()
