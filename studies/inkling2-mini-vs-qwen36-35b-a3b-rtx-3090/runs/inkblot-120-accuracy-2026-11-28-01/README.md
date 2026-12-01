# Inkblot 120-trial accuracy rerun

Accuracy-only evaluation of the exact Inkblot 120-trial suite used by the Inkblot-vs-Inkling study. This run is independent of the repository's 150-item MMLU-Pro/GSM8K/ARC-Challenge suite.

## Result

| Model | Score | Accuracy | Capped trials (any / final) |
|---|---:|---:|---:|
| Inkling 2 Mini Q4_K_M | 78/120 | 65.0% | 0 / 0 |
| Qwen3.6-35B-A3B Q4_K_M | 72/120 | 60.0% | 15 / 12 |

Full categories, cap-excluded diagnostics, tool parsing, simulator results, and per-trial rows are in each model's `analysis/summary.json` and `analysis/trials.csv`. See the “120-trial Inkblot accuracy rerun” section of the top-level `RUNBOOK.md` for interpretation and comparability caveats.

The read-only local comparison against the earlier Inkling 87/120 run, including suite hashes, runtime/artifact differences, and every flipped trial, is in [`inkling-78-vs-87-local-diff.md`](inkling-78-vs-87-local-diff.md).

## Reproduction

The source suite is retained under `suite/`; its 40 task definitions, fixed scorers, tool simulator, and base schedule were copied unchanged from the source study. The run used the Q4_K_M files in the repository's `artifacts/huggingface-lock.json`, llama.cpp b12833 commit `31b1752ed2019a89dc9957d7880f74db9c1384e5`, 65,536-token context, greedy sampling, and one independent Secure Cloud RTX 3090 per model. It did not run speed, memory, or context sweeps.

On each Secure Cloud pod, after preparing the pinned environment and transferring this run's source bundle, the exact suite launch was:

```sh
cd /workspace/accuracy-rerun
MODEL_SLUG=inkling-2-mini MODEL_NAME='Inkling 2 Mini' bash scripts/run_inkblot_accuracy_pod.sh
MODEL_SLUG=qwen3.6-35b-a3b MODEL_NAME='Qwen3.6-35B-A3B' bash scripts/run_inkblot_accuracy_pod.sh
```

Each command was run only on its matching model pod. `scripts/run_inkblot_accuracy_pod.sh` builds/loads the pinned engine and locked model, verifies GPU placement, then invokes the untouched `python3 -m src.run_v2 --api http://127.0.0.1:8080/v1 --model base --schedule schedule-base.json --db ... --raw-dir ...` harness. The suite caps are 4,096 tokens per non-tool turn and 1,024 tokens per tool turn, with a six-tool-turn limit. All commands, exact model hashes, engine build hashes, run configuration, and environment records are retained in each model's `config/` and `environment/` directories.

To regenerate derived summaries locally:

```sh
python3 scripts/summarize_inkblot_accuracy.py \
  --database runs/inkblot-120-accuracy-2026-11-28-01/models/inkling-2-mini/results/trials.sqlite \
  --tasks runs/inkblot-120-accuracy-2026-11-28-01/suite/DATA/tasks.json \
  --out runs/inkblot-120-accuracy-2026-11-28-01/models/inkling-2-mini/analysis \
  --raw-root runs/inkblot-120-accuracy-2026-11-28-01/models/inkling-2-mini/results/raw \
  --model inkling-2-mini

python3 scripts/summarize_inkblot_accuracy.py \
  --database runs/inkblot-120-accuracy-2026-11-28-01/models/qwen3.6-35b-a3b/results/trials.sqlite \
  --tasks runs/inkblot-120-accuracy-2026-11-28-01/suite/DATA/tasks.json \
  --out runs/inkblot-120-accuracy-2026-11-28-01/models/qwen3.6-35b-a3b/analysis \
  --raw-root runs/inkblot-120-accuracy-2026-11-28-01/models/qwen3.6-35b-a3b/results/raw \
  --model qwen3.6-35b-a3b
```

The public copy includes the frozen suite and canonical per-model records. Original pod archives, acquisition records, and failed-attempt logs remain in the local evidence copy. Five oversized server logs are available in `runs/large-server-logs.tar.gz`.

## Retained files

- `suite/`: frozen input suite, schedule, and scorer sources.
- `models/<model>/results/`: exact trial database and raw per-trial requests, responses, and tool traces.
- `models/<model>/logs/`: bootstrap, server, validation, and runner logs.
- `models/<model>/environment/`: GPU/system/build facts and timestamps.
- `models/<model>/analysis/`: derived item-level rows and summaries.
- `public-suite-source-manifest.json`: portable source identification for the unchanged frozen suite.
- `runs/large-server-logs.tar.gz`: original server logs omitted from direct Git storage because of file-size limits.

Do not merge these results with the 150-case suite or treat the earlier Inkling 87/120 from a different runtime/artifact configuration as a controlled same-build comparison. The local evidence copy retains the original archives and acquisition files omitted from the public tree.
