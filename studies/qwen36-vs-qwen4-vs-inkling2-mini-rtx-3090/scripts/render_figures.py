#!/usr/bin/env python3
"""Render publication charts from assets/figure-data.json in the CUDA Recipes palette."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator
from matplotlib.font_manager import FontProperties, fontManager

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "assets" / "figure-data.json").read_text())
OUT = ROOT / "assets"
FONT_DIR = OUT / "fonts"
fontManager.addfont(str(FONT_DIR / "Anton-Regular.ttf"))
fontManager.addfont(str(FONT_DIR / "IBMPlexMono-Regular.ttf"))
ANTON = FontProperties(fname=str(FONT_DIR / "Anton-Regular.ttf"))
MONO = FontProperties(fname=str(FONT_DIR / "IBMPlexMono-Regular.ttf"))
BG, INK, GRID, MUTED = "#e7dfcc", "#0a0a08", "#b8ad96", "#514e44"
RED = "#a3401c"
plt.rcParams.update({
    "figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG,
    "text.color": INK, "axes.labelcolor": INK, "xtick.color": MUTED,
    "ytick.color": INK, "font.family": "IBM Plex Mono", "font.size": 10,
    "svg.fonttype": "path", "axes.titleweight": "bold",
})
rows=[]
for model in DATA["models"]:
    for row in model["rows"]:
        rows.append({**row, "model":model["label"], "color":model["color"], "model_id":model["id"]})
labels=[f"{r['model']}  ·  {r['context_k']}K" for r in rows]

def finish(fig, stem):
    fig.savefig(OUT/f"{stem}.svg", bbox_inches="tight", pad_inches=.16)
    fig.savefig(OUT/f"{stem}.png", dpi=190, bbox_inches="tight", pad_inches=.16)
    plt.close(fig)

def style_axis(ax, xmax, step):
    ax.set_xlim(0, xmax)
    ax.xaxis.set_major_locator(MultipleLocator(step))
    ax.grid(axis="x", color=GRID, linewidth=.7)
    ax.set_axisbelow(True)
    ax.spines[:].set_visible(False)
    ax.tick_params(axis="both", length=0, pad=7)
    for tick in ax.get_xticklabels() + ax.get_yticklabels(): tick.set_fontproperties(MONO)

# Main overview: all six matrix rows; absence is visibly distinguished from a zero score.
fig, axes=plt.subplots(1,2,figsize=(13.2,6.6),sharey=True,gridspec_kw={"width_ratios":[1,1]})
fig.subplots_adjust(left=.28,right=.985,top=.79,bottom=.18,wspace=.28)
y=list(range(len(rows)))
for ax in axes: ax.set_yticks(y,labels)
axes[0].invert_yaxis()
for i,r in enumerate(rows):
    if r["quality_correct"] is not None:
        pct=100*r["quality_correct"]/r["quality_total"]
        axes[0].barh(i,pct,color=r["color"],height=.58)
        axes[0].text(pct+1.3,i,f"{r['quality_correct']}/150  ·  {pct:.1f}%",va="center",ha="left",fontsize=9,color=INK)
    else:
        axes[0].text(2,i,"No score · load failed",va="center",ha="left",fontsize=9,color=RED,fontweight="bold")
    if r["decode_tps"] is not None:
        axes[1].barh(i,r["decode_tps"],color=r["color"],height=.58)
        axes[1].text(r["decode_tps"]+2,i,f"{r['decode_tps']:.1f}",va="center",ha="left",fontsize=9,color=INK)
    else:
        axes[1].text(2,i,"Not run · KV-cache OOM",va="center",ha="left",fontsize=9,color=RED,fontweight="bold")
axes[0].set_title("150-question accuracy",loc="left",fontsize=13,pad=13)
axes[0].set_xlabel("Correct answers (%)",labelpad=10); style_axis(axes[0],110,20)
axes[1].set_title("Near-capacity decode",loc="left",fontsize=13,pad=13)
axes[1].set_xlabel("Generated tokens per second",labelpad=10); style_axis(axes[1],155,25)
fig.text(.03,.95,"ONE SECURE RTX 3090 PER MODEL.",fontsize=19,fontweight="bold",ha="left",color=INK,fontproperties=ANTON)
fig.text(.03,.895,"ggml-org Q4_K_M (Qwen) · bartowski imatrix Q4_K_M (Inkling) · 24 GB each · 64K / 128K · b12969",fontsize=10,color=MUTED,ha="left",fontproperties=MONO)
fig.text(.03,.065,"Decode values are medians of 3 repeated runs. The models ran on separate hosts. Qwen4’s 20B n-gram table is lazy-mapped from disk; missing scores are not zeros.",fontsize=9,color=MUTED,ha="left",fontproperties=MONO)
finish(fig,"overview")

# Throughput, with the failed cell explicitly retained.
fig,ax=plt.subplots(figsize=(9.2,5.8)); fig.subplots_adjust(left=.34,right=.97,top=.78,bottom=.18)
ax.set_yticks(y,labels); ax.invert_yaxis()
for i,r in enumerate(rows):
    if r["decode_tps"] is None: ax.text(2,i,"Not run · KV-cache OOM",va="center",color=RED,fontweight="bold")
    else:
        ax.barh(i,r["decode_tps"],color=r["color"],height=.56)
        ax.text(r["decode_tps"]+2,i,f"{r['decode_tps']:.1f} tok/s",va="center",fontsize=9,color=INK)
ax.set_title("Near-capacity decode speed",loc="left",fontsize=14,pad=14,fontproperties=ANTON)
ax.set_xlabel("Generated tokens per second · median of 3 repetitions",labelpad=10); style_axis(ax,155,25)
fig.text(.03,.95,"DECODE AT THE CONTEXT EDGE",fontsize=18,fontweight="bold",ha="left",color=INK,fontproperties=ANTON)
fig.text(.03,.89,"Near-capacity prompts were ~90% of context. ggml-org Qwen Q4_K_M; bartowski imatrix Inkling Q4_K_M.",fontsize=10,color=MUTED,ha="left",fontproperties=MONO)
finish(fig,"decode-throughput")

# GPU memory fit.
fitrows=[r for r in rows if r["peak_vram_mib"] is not None]
fig,ax=plt.subplots(figsize=(9.2,5.8)); fig.subplots_adjust(left=.36,right=.96,top=.76,bottom=.23)
yf=list(range(len(fitrows))); flabels=[f"{r['model']}  ·  {r['context_k']}K" for r in fitrows]
ax.set_yticks(yf,flabels); ax.invert_yaxis()
for i,r in enumerate(fitrows):
    ax.barh(i,r["peak_vram_mib"]/1024,color=r["color"],height=.58)
    ax.text(r["peak_vram_mib"]/1024+.25,i,f"{r['peak_vram_mib']:,} MiB",va="center",fontsize=9,color=INK)
ax.axvline(24,color=RED,linewidth=1.1,linestyle="--")
ax.set_title("All loaded model layers placed on CUDA",loc="left",fontsize=13,pad=13,fontproperties=ANTON)
ax.set_xlabel("Peak GPU memory (GiB) · RTX 3090 capacity 24 GiB",labelpad=10); style_axis(ax,26,4)
fig.text(.03,.95,"CONTEXT FIT HAS A HARD EDGE",fontsize=18,fontweight="bold",ha="left",color=INK,fontproperties=ANTON)
fig.text(.03,.89,"Peak GPU memory sampled every 5 seconds. Qwen: ggml-org Q4_K_M; Inkling: bartowski imatrix Q4_K_M. Qwen4’s n-gram table is lazy-mapped from disk.",fontsize=10,color=MUTED,ha="left",fontproperties=MONO)
fig.text(.03,.065,"Qwen4 64K fit means all model layers were placed on CUDA, not that the disk-mapped table was resident. At 128K, its 640 MiB KV-cache allocation failed.",fontsize=9,color=RED,ha="left",fontproperties=MONO)
finish(fig,"gpu-memory-fit")

# Accuracy and cap-hit counts.
fig,axes=plt.subplots(1,2,figsize=(13.0,6.4),sharey=True,gridspec_kw={"width_ratios":[1,1]})
fig.subplots_adjust(left=.28,right=.985,top=.79,bottom=.18,wspace=.28)
for ax in axes: ax.set_yticks(y,labels)
axes[0].invert_yaxis()
for i,r in enumerate(rows):
    if r["quality_correct"] is None:
        axes[0].text(1,i,"Not scored",va="center",color=RED,fontweight="bold")
        axes[1].text(.5,i,"No run",va="center",color=RED,fontweight="bold")
    else:
        pct=100*r["quality_correct"]/r["quality_total"]
        axes[0].barh(i,pct,color=r["color"],height=.56)
        axes[0].text(pct+1.1,i,f"{pct:.1f}%",va="center",fontsize=9,color=INK)
        axes[1].barh(i,r["cap_hits"],color=r["color"],height=.56)
        axes[1].text(r["cap_hits"]+0.8,i,str(r["cap_hits"]),va="center",fontsize=9,color=INK)
axes[0].set_title("All-case score",loc="left",fontsize=13,pad=13,fontproperties=ANTON); axes[0].set_xlabel("Correct answers (%)",labelpad=10); style_axis(axes[0],110,20)
axes[1].set_title("Output-cap hits",loc="left",fontsize=13,pad=13,fontproperties=ANTON); axes[1].set_xlabel("Answers reaching 2,048-token cap",labelpad=10); style_axis(axes[1],40,10)
fig.text(.03,.95,"A FIXED QUESTION SET, A SHARED OUTPUT CAP",fontsize=17,fontweight="bold",ha="left",color=INK,fontproperties=ANTON)
fig.text(.03,.895,"150 items · 50 each from MMLU-Pro, GSM8K, ARC-Challenge · ggml-org Qwen Q4_K_M · bartowski imatrix Inkling Q4_K_M",fontsize=10,color=MUTED,ha="left",fontproperties=MONO)
fig.text(.03,.065,"All-case accuracy is primary. Uncapped-only scores are diagnostic and use model-specific subsets.",fontsize=9,color=MUTED,ha="left",fontproperties=MONO)
finish(fig,"accuracy-150-suite")
print("Rendered overview, throughput, fit, and accuracy as SVG + PNG")
