# Methods and reproduction

The retained report is the technical record. Five model/encoding arms each completed 120 trials (40 fixed tasks, three greedy repetitions). The model revisions and artifact hashes are in [logs/weights.md](logs/weights.md). Runtime: llama.cpp b12810 (`ca123ba76311290ec6ab041dd2058fed8d9f03d2`), CUDA sm_86, RTX 3090 24GB, 99 GPU layers, 16,384 context for quality, batch 2,048, microbatch 512, F16 K/V, flash attention auto, eight threads. Quality requests explicitly set temperature 0, top_p 1 and top_k 0 in `suite/src/run_v2.py`.

`suite/DATA/common-config.json` is inherited suite metadata, including sampling values that were overridden in the runner. It is retained as supplied and must not be read as the actual sampling configuration. The runner and recorded measurement JSON define effective settings. Schedule names use `adapter` for Inkblot, which was served as a full model rather than a runtime LoRA adapter.

Run from this study directory with Python 3 (standard library only):

```sh
python3 -m suite.src.validate
python3 scripts/aggregate-iq3-results.py
```

The first command exercises task/scorer validity. The second recomputes IQ3_S suite totals, math totals, speed medians, and available context telemetry from retained evidence. It writes the analysis JSON and speed CSV. It does not rerun GPU inference.

For a fresh suite run, start the pinned llama-server with the model and settings above, then use separate output directories:

```sh
python3 -m suite.src.run_v2 --api http://127.0.0.1:8080/v1 --model base --schedule schedule-base.json --db ../rerun/base.sqlite --raw-dir ../rerun/base-raw
python3 -m suite.src.run_v2 --api http://127.0.0.1:8080/v1 --model adapter --schedule schedule-adapter.json --db ../rerun/inkblot.sqlite --raw-dir ../rerun/inkblot-raw
```

Use `python3 scripts/score-heldout-math.py http://127.0.0.1:8080/v1 MODEL_ID rerun/math.jsonl` against the same server for math. Prompts and answer keys are frozen in `suite/heldout_math.jsonl`; `make-heldout-math.py` documents the deterministic generator. Serving setup and model downloads are the reader's responsibility; cloud orchestration is not included.

Speed metrics are medians of three llama-bench runs. Context probes used filled prompts and a 32-token continuation with one-second VRAM samples. The measured DASLab success at 389,120 total tokens and failure at 393,216 bound capacity within one 4,096-token interval under these settings. The generic IQ3_S files failed allocation at the successful DASLab depth, but their exact maxima were not measured. DSpark used only two capped 192-token responses.

The algebra set contains 30 linear equations and 30 quadratic-root-sum problems. Fresh instances establish a limited post-release provenance boundary, not freedom from pretraining on algebra patterns. LiveCodeBench v6 was not run. No general model ranking or statistical superiority is inferred.

## Publication analysis update

The supplied `iq3-analysis-original.json` was generated before the final context-capacity probes. Re-running the retained aggregator leaves suite scores, math scores, repetition checks, and speed figures unchanged, while adding peak VRAM summaries from the later context CSV files to `iq3-analysis.json`. Both versions are retained. The added summaries confirm the report’s 24,076 MiB successful DASLab probe and 24,110 MiB failed next interval.
