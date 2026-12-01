#!/usr/bin/env python3
"""Render article figures directly from the retained run summaries."""
import csv
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"
OUT = ROOT / "assets"
INKLING = "inkling-2-mini"
QWEN = "qwen3.6-35b-a3b"
COLORS = {INKLING: "#28679a", QWEN: "#b34e2c"}
NAMES = {INKLING: "Inkling 2 Mini", QWEN: "Qwen3.6-35B-A3B"}
PAPER, INK, GRID, MUTED = "#f3f0e7", "#171918", "#d5d2ca", "#565a58"


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def text(x, y, value, size=20, color=INK, weight=400, anchor="start", family="Arial, sans-serif"):
    return (f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" '
            f'font-weight="{weight}" text-anchor="{anchor}" fill="{color}">{html.escape(str(value))}</text>')


def begin(width, height, title, desc):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'role="img" aria-labelledby="title desc"><title id="title">{html.escape(title)}</title>'
            f'<desc id="desc">{html.escape(desc)}</desc><rect width="100%" height="100%" fill="{PAPER}"/>')


def save(name, parts):
    (OUT / name).write_text("\n".join(parts + ["</svg>"]), encoding="utf-8")


def speed_figure(speed):
    rows = [r for r in speed if r["case"] == "near-capacity"]
    rows.sort(key=lambda r: (int(r["context_k"]), 0 if r["quant"] == "Q4_K_M" else 1))
    width, height, left, right = 1280, 690, 300, 1170
    p = [begin(width, height, "Near-capacity generation speed on RTX 3090",
               "Median decode tokens per second for three repeats at each context and quantization. Qwen was faster in all four rows.")]
    p += [text(64, 62, "Qwen decoded faster in every tested row", 34, INK, 700),
          text(64, 99, "Median generation speed · one RTX 3090 per model · 3 near-capacity repeats", 18, MUTED)]
    maxv, y0, step = 130, 155, 116
    for tick in (0, 25, 50, 75, 100, 125):
        x = left + (right-left) * tick / maxv
        p.append(f'<line x1="{x:.1f}" y1="130" x2="{x:.1f}" y2="590" stroke="{GRID}" stroke-width="1"/>')
        p.append(text(x, 616, tick, 15, MUTED, 400, "middle"))
    p.append(text((left+right)/2, 647, "Generated tokens per second", 16, MUTED, 400, "middle"))
    for i, row in enumerate(rows):
        y = y0 + i * step
        label = f'{row["quant"]} · {row["context_k"]}K'
        p.append(text(left-18, y+24, label, 19, INK, 700, "end"))
        for j, model in enumerate((INKLING, QWEN)):
            item = next(x for x in rows if x["quant"] == row["quant"] and x["context_k"] == row["context_k"] and x["model"] == model)
            val = float(item["decode_tps_median"])
            yy = y + j*35
            bar = (right-left)*val/maxv
            p.append(f'<rect x="{left}" y="{yy}" width="{bar:.1f}" height="24" rx="3" fill="{COLORS[model]}"/>')
            p.append(text(left+bar+10, yy+19, f'{val:.1f}', 16, INK, 700))
        a = float(next(x for x in rows if x["quant"] == row["quant"] and x["context_k"] == row["context_k"] and x["model"] == INKLING)["decode_tps_median"])
        b = float(next(x for x in rows if x["quant"] == row["quant"] and x["context_k"] == row["context_k"] and x["model"] == QWEN)["decode_tps_median"])
        p.append(text(right, y+28, f'{b/a:.2f}×', 18, QWEN_COLOR, 700, "end"))
    for i, model in enumerate((INKLING, QWEN)):
        x = 68 + i*230
        p.append(f'<rect x="{x}" y="666" width="18" height="14" fill="{COLORS[model]}"/>')
        p.append(text(x+28, 679, NAMES[model], 15, MUTED))
    p.append(text(1210, 679, "Prompt sizes: 58.5K / 117.5K / 235.4K tokens", 14, MUTED, 400, "end"))
    return p


QWEN_COLOR = COLORS[QWEN]


def memory_figure(matrix):
    width, height, left, right = 1280, 700, 360, 1175
    rows = sorted(matrix, key=lambda r: (int(r["context_k"]), 0 if r["quant"] == "Q4_K_M" else 1, r["model"]))
    p = [begin(width, height, "All eight configurations fit on one RTX 3090",
               "Peak measured GPU memory for each model, quantization, and context. Every row loaded with all eligible layers on CUDA and no CPU layer or expert offload.")]
    p += [text(64, 62, "All eight model and context rows fit", 34, INK, 700),
          text(64, 99, "Peak GPU memory · each model on its own RTX 3090 24 GB", 18, MUTED)]
    maxv, y0, step = 24576, 150, 59
    for tick in (0, 4096, 8192, 12288, 16384, 20480, 24576):
        x = left + (right-left)*tick/maxv
        p.append(f'<line x1="{x:.1f}" y1="125" x2="{x:.1f}" y2="620" stroke="{GRID}" stroke-width="1"/>')
        p.append(text(x, 645, f'{tick/1024:.0f}', 14, MUTED, 400, "middle"))
    p.append(text((left+right)/2, 676, "MiB of GPU memory · 24 GiB = 24,576 MiB", 16, MUTED, 400, "middle"))
    for i, row in enumerate(rows):
        y = y0 + i*step
        if i % 2 == 0:
            p.append(f'<rect x="48" y="{y-8}" width="1170" height="54" fill="#eae6dc"/>')
        title = f'{row["quant"]} · {row["context_k"]}K · {NAMES[row["model"]]}'
        p.append(text(left-20, y+21, title, 15, INK, 600, "end"))
        val = float(row["peak_gpu_memory_mib"])
        bar = (right-left)*val/maxv
        p.append(f'<rect x="{left}" y="{y}" width="{bar:.1f}" height="27" rx="3" fill="{COLORS[row["model"]]}"/>')
        p.append(text(left+bar+9, y+20, f'{val:,.0f} MiB', 14, INK, 700))
    return p


def accuracy_figure(quality):
    rows = []
    for model in (INKLING, QWEN):
        for quant, ctx in (("Q4_K_M", 64), ("IQ3_S", 128)):
            summary = next(r for r in quality if r["model"] == model and r["quant"] == quant and int(r["context_k"]) == ctx and r["suite"] == "quality" and r["category"] == "ALL")
            tool = {r["category"]: r for r in quality if r["model"] == model and r["quant"] == quant and int(r["context_k"]) == ctx and r["suite"] == "tools"}
            rows.append({"model": model, "quant": quant, "context_k": ctx, "correct": int(summary["correct"]),
                         "cases": int(summary["cases"]), "cap_hits": int(summary["output_cap_hits"]),
                         "uncapped_accuracy": float(summary["accuracy_on_uncapped_outputs"]),
                         "calls": {k: f'{int(v["correct"])}/{int(v["cases"])}' for k,v in tool.items()}})
    width, height, left, right = 1280, 760, 345, 835
    p = [begin(width, height, "Accuracy and output-cap hits on the 150-item suite",
               "All-case score and cap hits for Q4_K_M at 64K and IQ3_S at 128K. Uncapped scores are diagnostic; tool checks count name, argument, and final-answer correctness.")]
    p += [text(62, 62, "Accuracy depends on the output cap", 34, INK, 700),
          text(62, 99, "150 questions · shared 2,048-token output cap · primary score includes capped answers", 18, MUTED)]
    for tick in (0, 25, 50, 75, 100):
        x = left + (right-left)*tick/100
        p.append(f'<line x1="{x:.1f}" y1="135" x2="{x:.1f}" y2="585" stroke="{GRID}"/>')
        p.append(text(x, 609, f'{tick}%', 14, MUTED, 400, "middle"))
    for i, row in enumerate(rows):
        y = 160 + i*112
        val = 100*row["correct"]/row["cases"]
        bar = (right-left)*val/100
        label = f'{NAMES[row["model"]]} · {row["quant"]}/{row["context_k"]}K'
        p.append(text(left-20, y+10, label, 17, INK, 700, "end"))
        p.append(f'<rect x="{left}" y="{y+22}" width="{bar:.1f}" height="26" rx="3" fill="{COLORS[row["model"]]}"/>')
        p.append(text(left+bar+10, y+42, f'{row["correct"]}/{row["cases"]} · {val:.1f}%', 15, INK, 700))
        p.append(text(left, y+75, f'{row["cap_hits"]} answers hit cap · uncapped diagnostic {100*row["uncapped_accuracy"]:.1f}%', 14, MUTED))
        calls = row["calls"]
        p.append(text(885, y+31, f'Tool checks  name {calls["call_names"]}  ·  args {calls["arguments"]}  ·  final {calls["final_answer"]}', 13, INK))
    p += [text(62, 665, "The uncapped subset excludes only outputs that hit the cap; it is not the headline score.", 15, MUTED),
          text(62, 694, "Tool checks: 13 calls per condition. A correct call name or JSON argument does not guarantee a correct final answer.", 15, MUTED)]
    return p, rows


def accuracy120_figure():
    src = RUNS / "inkblot-120-accuracy-2026-11-28-01/models"
    data = {}
    for model, short in ((INKLING, "inkling-2-mini"), (QWEN, "qwen3.6-35b-a3b")):
        info = json.loads((src / short / "analysis/summary.json").read_text())
        data[model] = info
    categories = ["coding", "multi_step", "structured_data", "terminal_system", "tool_use"]
    labels = {"coding":"Coding", "multi_step":"Multi-step", "structured_data":"Structured data", "terminal_system":"Terminal / system", "tool_use":"Tool use"}
    width, height, left, right = 1280, 720, 320, 1040
    p = [begin(width, height, "Separate 120-trial suite accuracy follow-up",
               "At Q4_K_M and 64K, Inkling scored 78 of 120 and Qwen scored 72 of 120. Qwen had 15 capped trials; the scores are separate from the 150-item suite.")]
    p += [text(62, 62, "120-trial follow-up uses a different suite", 34, INK, 700),
          text(62, 99, "Q4_K_M · 64K · 40 tasks × 3 repetitions · separate from the 150-question suite", 18, MUTED)]
    maxv=100; row_y=150; group=90
    for tick in (0, 20, 40, 60, 80, 100):
        x = left+(right-left)*tick/maxv
        p.append(f'<line x1="{x:.1f}" y1="125" x2="{x:.1f}" y2="615" stroke="{GRID}"/>')
        p.append(text(x, 641, f'{tick}%', 14, MUTED, 400, "middle"))
    for i, cat in enumerate(categories):
        y=row_y+i*group
        p.append(text(left-18,y+30,labels[cat],16,INK,600,"end"))
        for j,model in enumerate((INKLING,QWEN)):
            score=next(x for x in data[model]["category_scores"] if x["category"]==cat)
            yy=y+j*31
            pct=100*score["accuracy"]
            bar=(right-left)*pct/maxv
            p.append(f'<rect x="{left}" y="{yy}" width="{bar:.1f}" height="20" rx="2" fill="{COLORS[model]}"/>')
            p.append(text(left+bar+8,yy+16,f'{score["successes"]}/{score["trials"]}',14,INK,600))
    ink=data[INKLING]; qwen=data[QWEN]
    p += [text(62, 660, f'Inkling {ink["successes"]}/120 · no capped trials', 16, COLORS[INKLING], 700),
          text(410, 660, f'Qwen {qwen["successes"]}/120 · {qwen["cap_hits"]["any_response_cap_trials"]} trials hit an output cap', 16, COLORS[QWEN], 700),
          text(62, 691, "Qwen: 72/105 when trials with any cap hit are excluded (diagnostic only). The earlier Inkling 87/120 used another GGUF and runtime.", 14, MUTED)]
    return p, data


def main():
    OUT.mkdir(exist_ok=True)
    base = RUNS / "inkling-qwen-2026-11-28-03/analysis"
    speed = read_csv(base / "speed-summary.csv")
    matrix = read_csv(base / "matrix.csv")
    quality = read_csv(base / "quality-tool-summary.csv")
    speed_rows = [r for r in speed if r["case"] == "near-capacity"]
    quality_parts, quality_data = accuracy_figure(quality)
    run120_parts, run120_data = accuracy120_figure()
    save("decode-throughput.svg", speed_figure(speed))
    save("gpu-memory-fit.svg", memory_figure(matrix))
    save("accuracy-150-suite.svg", quality_parts)
    save("accuracy-120-suite.svg", run120_parts)
    data = {
        "source_files": ["runs/inkling-qwen-2026-11-28-03/analysis/speed-summary.csv",
                         "runs/inkling-qwen-2026-11-28-03/analysis/matrix.csv",
                         "runs/inkling-qwen-2026-11-28-03/analysis/quality-tool-summary.csv",
                         "runs/inkblot-120-accuracy-2026-11-28-01/models/*/analysis/summary.json"],
        "figures": {
            "decode-throughput.svg": [{"model":r["model"],"quant":r["quant"],"context_k":int(r["context_k"]),"decode_tps_median":float(r["decode_tps_median"]),"repeats":int(r["repeats"]),"prompt_tokens_median":int(r["prompt_tokens_median"])} for r in speed_rows],
            "gpu-memory-fit.svg": [{"model":r["model"],"quant":r["quant"],"context_k":int(r["context_k"]),"loaded":r["loaded"].lower()=="true","all_layers_cuda":r["all_layers_cuda"].lower()=="true","peak_gpu_memory_mib":float(r["peak_gpu_memory_mib"])} for r in matrix],
            "accuracy-150-suite.svg": quality_data,
            "accuracy-120-suite.svg": {m:{"successes":d["successes"],"trials":d["trials"],"cap_hits":d["cap_hits"],"category_scores":d["category_scores"]} for m,d in run120_data.items()}
        }
    }
    (OUT / "figure-data.json").write_text(json.dumps(data, indent=2)+"\n", encoding="utf-8")
    print(f"Rendered {len(data['figures'])} evidence figures from frozen analysis files")


if __name__ == "__main__":
    main()
