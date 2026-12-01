# Inkling 2 Mini vs. Qwen3.6-35B-A3B

## Purpose and status

This runbook documents the single-GPU comparison and how to reproduce it on Secure Cloud RTX 3090s. Inkling and Qwen ran in separate pods. The public run trees contain canonical test records; original pod snapshots and acquisition metadata remain in the local evidence copy.

Both models use their original lab checkpoints as the base. Third-party GGUF conversions are allowed; no fine-tuned or otherwise modified model variants are included. Model files, datasets, runtime, prompts, responses, logs, telemetry, and scores must be retained with immutable identifiers and SHA-256 checksums.

## Hardware and execution rules

- One NVIDIA RTX 3090 (24 GB VRAM) per model pod, on RunPod Secure Cloud.
- Before deployment, check every Secure Cloud region for the exact RTX 3090 SKU. Retry placement across all Secure Cloud regions if necessary; do not use Community Cloud or substitute a different GPU. Log each checked region and placement outcome.
- Run the models on two separate pods, with the same pod template, CPU/RAM/disk allocation, driver, runtime build, and command-line settings wherever the model architecture allows. Acquire and start each independently; do not keep one idle while waiting for the other. Keep each pod's logs, model cache, and run files isolated and labeled by model.
- Do not use CPU fallback for model layers or experts, and do not use a second GPU. Use `-ngl 99` and inspect the startup log to verify all eligible model layers are on the GPU. Any unplanned CPU placement, except the Inkling token-embedding lookup described below, invalidates that attempt and is recorded.
- Keep parallel requests at one. Disable prompt caching (`--no-cache-prompt`) and similarity slot reuse; do not load a drafter or use speculative decoding or concurrent workloads. Preserve llama.cpp default batch and KV cache settings identically for both models.
- A load failure, out-of-memory error, or inability to reach the requested context is a result. Record it and stop that attempt; do not lower the context or change quantization to make it pass.
- Shut down each pod when its assigned model/configuration work is complete, and verify the stopped state.

The selected Inkling IQ3_S conversion stores its BF16 token embedding in host memory; llama.cpp uses the CPU for this lookup in its normal execution path. This is part of that published artifact's design, not fallback placement of model layers or experts. Record its host memory use and disclose it in results.

## Locked model artifacts

`artifacts/huggingface-lock.json` pins each exact file by Hugging Face repository revision, byte size, and file SHA-256. Download by the pinned commit, never by `main`. Install `requirements-tools.txt`, then run `python3 scripts/fetch_artifacts.py`; it downloads and verifies all four model files.

| Model | Quant | HF repository and file | Size (bytes) | SHA-256 |
|---|---|---|---:|---|
| Inkling 2 Mini | Q4_K_M | `bartowski/Inkling-2-Mini-GGUF` / `Inkling-2-Mini-Q4_K_M.gguf` | 18,658,096,192 | `ed38ac618a24ee65142c27073783a80aa3b100546a21212d59690c9081945a9b` |
| Qwen3.6-35B-A3B | Q4_K_M | `ggml-org/Qwen3.6-35B-A3B-GGUF` / `Qwen3.6-35B-A3B-Q4_K_M.gguf` | 20,542,732,576 | `f4ffe03c9139e6a905a5d346f77d9fabdd179367c3280dfd005d1e75ca5ed8c8` |
| Inkling 2 Mini | IQ3_S | `ISTA-DASLab/Inkling-2-Mini-GSQ-RCO-GGUF` / `Inkling-2-Mini-GSQ-RCO-IQ3_S.gguf` | 11,425,259,648 | `8a3515374c3cd9b65a1677b17e805bb1e32df8e98756e5f0d2fe1837d62aa4cb` |
| Qwen3.6-35B-A3B | IQ3_S | `nace-ai/Qwen3.6-35B-A3B-GGUF` / `IQ3_S/Qwen3.6-35B-A3B-IQ3_S.gguf` | 13,676,723,168 | `1e8c103c7bea0ad98ce7146ce47d054d4dc9cc2de4e020779948b325f0ff1926` |

These are unmodified-source quantizations, not a uniform quantization recipe. Inkling IQ3_S is ISTA-DASLab's non-uniform GSQ-RCO allocation; Qwen IQ3_S is Nace's imatrix quantization. Report quantization provenance alongside every result. Do not interpret the labels as equal bit allocation or equal quantization error. Both source model IDs and their pinned revisions are recorded in the lock file.

The primary engine is llama.cpp for both models, pinned to b12833 (`31b1752ed2019a89dc9957d7880f74db9c1384e5`). This tag contains Inkling GPU fix PR #33186, merge commit `2881150433e320c3167fd54745d37b993863da2c`; ancestry was verified against the tag. Do not use the prior b12611 pin.

### Optional Strata arm

The primary comparison remains llama.cpp only. Strata v0.2.23 is excluded from the primary run and may be added as a separate Inkling IQ3_S arm only if the pre-run cost estimate leaves room. Strata's manifest pins the same ISTA-DASLab file bytes as the primary IQ3_S artifact: 11,425,259,648 bytes, SHA-256 `8a3515374c3cd9b65a1677b17e805bb1e32df8e98756e5f0d2fe1837d62aa4cb`, from HF commit `357051619a8805c032e58a9976cea9bddb0832cd`.

If added, test only Inkling IQ3_S at 128K and 256K with Strata v0.2.23, default mode, Turbo off, Fast off, and no drafter/speculative decoding. Keep these rows separate from llama.cpp results and use the same prompts and scoring. Attribute Strata's published speed figures to Strata/Niko Veit (@coldniko) as vendor claims; they are not measurements from this study. Strata's source is MIT licensed.

## Context matrix

Context means the configured maximum sequence length. Context entries below are the only requested test sizes. Q4_K_M is never tested at 256K.

| Quant | Context | Attempt |
|---|---:|---|
| Q4_K_M | 64K (65,536) | Both models |
| Q4_K_M | 128K (131,072) | Both models; record fit failure if it does not load/run |
| IQ3_S | 128K (131,072) | Both models |
| IQ3_S | 256K (262,144) | Both models; record fit failure if it does not load/run |

For each context, save the configured context, exact prompt token count, reserved output tokens, and actual maximum sequence occupancy. Long-context accuracy cases should fill the usable prompt budget to the same target occupancy for both models and place retrieval targets at fixed relative positions. Context sizes are not silently reduced on failure.

## Measurements

### Speed

Measure prompt-processing throughput (from server-reported timings), time to first generated token (content or reasoning channel), time to first user-visible content token, decode tokens/second, end-to-end latency, and peak GPU/host memory. Compare models only at the same quantization, configured context, prompt token count, and output-token cap. Run one request at a time with three repeats per short and near-capacity retrieval prompt. Preserve per-request stream events and timings; report median, p10, p90, and failures. Retrieval success means the exact code appears in user-visible content; also report code appearances in the reasoning channel separately. Initial Qwen TTFT/content extraction omitted its separate reasoning channel; the raw stream events are retained and the final reported metrics were reconciled from those events. First generated-token latency and first visible-content latency are separate metrics.

### Accuracy

Use the 150-item frozen suite (50 MMLU-Pro, 50 GSM8K, 50 ARC-Challenge) for accuracy at Q4_K_M/64K and IQ3_S/128K. The initial run used a 384-token completion cap; Qwen's default reasoning channel consumed that budget before many final answers. Those scores and raw traces are retained as diagnostic data, not comparable accuracy. A corrected, separate evaluation uses a shared 2,048-token cap for both models and saves exact prompts, responses, reference answers, scoring code, and item-level judgments without overwriting the initial data. The deterministic needle retrieval case runs at all four allowed model/quant/context rows and reports exact retrieval success alongside prompt occupancy. Use deterministic settings where supported. Report category scores, aggregate scores, confidence intervals, and invalid/failed outputs. The fixed suite does not cover coding; add a pinned code-execution benchmark as a separately approved follow-up if coding is needed.

### Tool calling

Use fixed tool schemas and deterministic mock tools, not live web services. Include single-call, multi-call, malformed-argument recovery, and tool-result follow-up cases. Capture the raw assistant tool-call payloads, parsed calls, mock-tool inputs/outputs, success criteria, and traces. Score call selection, argument correctness, execution success, and final-answer correctness separately.

### Additional useful checks

Report model-load reliability and repeated-run variance. A small image-input set is a useful optional second phase because both model families support image input, but it is outside this text-first comparison unless added to the test matrix before launch.

## Run procedure

1. Download each file using the repo revision and file path in `artifacts/huggingface-lock.json`; verify byte count and SHA-256 before inference.
2. Use `runpod/pytorch:1.0.3-cu1281-torch291-ubuntu2404` pinned to the linux/amd64 manifest digest in `artifacts/huggingface-lock.json` for both pods. In a Python virtual environment, run `bash scripts/bootstrap_pod.sh 'Inkling 2 Mini'` on the Inkling pod and `bash scripts/bootstrap_pod.sh 'Qwen3.6-35B-A3B'` on the Qwen pod. This fetches the locked files, verifies size and SHA-256, and builds llama.cpp from b12833 with CUDA. Save the image identifier/digest returned by RunPod for each pod.
3. Retry every Secure Cloud region for the exact RTX 3090 SKU. Do not use a different GPU or Community Cloud. Start the Inkling test as soon as its Secure Cloud pod is secured; continue searching and start Qwen on its own pod when secured. Capture each pod's configuration/region, GPU UUID and `nvidia-smi -q`, driver, kernel, CPU/RAM, disk, and start/stop timestamps.
4. For every matrix row, start a fresh server with the context set to that row using this fixed argument template (substitute only the pinned local model path and context): `llama-server --model MODEL.gguf --ctx-size CONTEXT --n-gpu-layers 99 --threads 32 --threads-batch 32 --parallel 1 --no-cache-prompt --slot-prompt-similarity 0 --no-webui --metrics --perf --verbose --port 8080`. Do not load a draft model or enable speculative decoding. Preserve engine defaults for batch sizes, KV cache types, flash attention, and chat templates, and record the resolved startup settings. Save the full command and complete stdout/stderr.
5. Confirm the actual context allocation and GPU placement from engine logs before sending requests. If the model does not load at the requested context without CPU layer/expert fallback, record the failure and move on.
6. The original matrix runner records speed at each loadable row and initial quality/tool cases at Q4_K_M/64K and IQ3_S/128K. Its 384-token evaluation cap is insufficient for Qwen's default reasoning template, so do not use those initial scores as final accuracy/tool results. Repeat those same evaluations for both models with the corrected shared 2,048-token cap, saving them in a separate directory. Save raw request and response bodies, streaming events, token counts, timing data, evaluator output, GPU telemetry, and errors. Do not omit failed cases from the item-level files.
7. The runner stops the server after every matrix row. After each pod completes, copy its full run directory back locally while SSH is still available; generate and verify the recursive SHA-256 manifest.
8. Once the local copy is verified, stop and delete both pods. Save billing/export records and note every interruption or region retry. If the time-cap watchdog stops a pod first, preserve it until its run directory has been exported and verified.

## Retained data and publication

Every run gets a unique ID and this layout:

```text
runs/<run-id>/
  README.md                 # run summary and reproduction commands
  config/                   # lock files, launch args, dataset/evaluator revisions
  environment/              # pod metadata, GPU/driver/build details
  logs/                     # server stdout/stderr, build logs, system logs
  raw/                      # exact prompts, raw responses, tool traces
  telemetry/                # per-run GPU, VRAM, CPU, RAM, timing samples
  scores/                   # item-level scores and aggregate summaries
  SHA256SUMS               # checksums for the public release files
```

Retain raw data before aggregating it: prompts and requests, responses (including reasoning fields returned by the API), token counts, tool calls and results, server and build logs, telemetry, and failed or interrupted attempts. Record Secure Cloud placement attempts. Copy each complete run directory locally, verify its SHA-256 manifest, and keep the untouched archive alongside any derived tables. Never print or save API keys in logs.

## Approved cost gate and run state

The approved ceiling is 12 billable hours per pod, two Secure Cloud RTX 3090 pods, 100 GB container disk each, with no persistent volume or Strata arm. At the quoted $0.50/GPU-hour rate, the GPU portion is capped at $12.00; the reviewed estimate including disks was $12.33 before taxes/account-specific charges. A watchdog stops each pod before its 12-hour limit to preserve time for export. Do not extend the cap without a new review. The Secure Cloud allocation was performed one pod at a time; both happened to land in EU-CZ-1.

### Reproduction commands

The original pods have been deleted. To repeat the matrix, provision one Secure Cloud RTX 3090 pod per model and set the pod ID, region, creation time, and image digest for each pod. Run the matching command from the repository root:

```sh
python3 scripts/run_matrix.py --model inkling-2-mini --run-id inkling-qwen-2026-11-28-03 --llama-server /workspace/llama.cpp/build/bin/llama-server --pod-id "$INKLING_POD_ID" --pod-region "$INKLING_REGION" --pod-started-at-utc "$INKLING_STARTED_AT_UTC" --container-image "$CONTAINER_IMAGE"
python3 scripts/run_matrix.py --model qwen3.6-35b-a3b --run-id inkling-qwen-2026-11-28-03 --llama-server /workspace/llama.cpp/build/bin/llama-server --pod-id "$QWEN_POD_ID" --pod-region "$QWEN_REGION" --pod-started-at-utc "$QWEN_STARTED_AT_UTC" --container-image "$CONTAINER_IMAGE"
```

Run each command on the matching model pod. The runner checks each GGUF against `huggingface-lock.json`, starts the allowed contexts in sequence, saves the launch command and server log, samples GPU telemetry every five seconds, and measures speed for every row that loads. Initial quality and tool runs remain as diagnostics; corrected evaluations use `scripts/run_eval.py --max-tokens 2048` in separate Q4_K_M/64K and IQ3_S/128K directories. Results go under `runs/inkling-qwen-2026-11-28-03/<model>/`. A load failure is recorded before the runner moves to the next row. Check startup logs for GPU layer placement. Copy and verify the full run directories before deleting the pods; then generate the checksum manifest with `scripts/check_archive.py`.


## Completed run results

All eight requested model/quant/context combinations loaded on one RTX 3090. Startup logs and placement audits report all eligible layers on CUDA (49/49 Inkling, 41/41 Qwen); there were no fit failures and no CPU layer/expert offload. Peak GPU memory ranged from 15,533 to 22,578 MiB for Inkling and 15,848 to 22,518 MiB for Qwen. Each matrix row has short and near-capacity speed cases with three repeats. The near-capacity prompt sizes were approximately 58.5K tokens at 64K, 117.5K at 128K, and 235.4K at 256K.

| Model | Quant / context | Accuracy (150 cases, 2,048-token cap) | Capped answers | Accuracy among uncapped | Tool calls (name / args / final) | Near-cap prompt tok/s | Decode tok/s | Near-cap visible retrieval |
|---|---|---:|---:|---:|---|---:|---:|---:|
| Inkling 2 Mini | Q4_K_M / 64K | 125/150 (83.3%) | 20 | 125/130 (96.2%) | 13/13 / 13/13 / 13/13 | 1,214.7 | 62.18 | 3/3 |
| Qwen3.6-35B-A3B | Q4_K_M / 64K | 114/150 (76.0%) | 33 | 114/117 (97.4%) | 13/13 / 13/13 / 12/13 | 3,966.1 | 123.99 | 0/3 visible; 3/3 appeared in reasoning |
| Inkling 2 Mini | Q4_K_M / 128K | — | — | — | — | 841.8 | 51.89 | 3/3 |
| Qwen3.6-35B-A3B | Q4_K_M / 128K | — | — | — | — | 3,013.8 | 104.19 | 3/3 |
| Inkling 2 Mini | IQ3_S / 128K | 121/150 (80.7%) | 23 | 121/127 (95.3%) | 13/13 / 13/13 / 13/13 | 844.7 | 56.93 | 3/3 |
| Qwen3.6-35B-A3B | IQ3_S / 128K | 110/150 (73.3%) | 35 | 109/115 (94.8%) | 13/13 / 13/13 / 12/13 | 2,787.1 | 102.07 | 3/3 |
| Inkling 2 Mini | IQ3_S / 256K | — | — | — | — | 521.9 | 41.28 | 3/3 |
| Qwen3.6-35B-A3B | IQ3_S / 256K | — | — | — | — | 1,921.4 | 77.29 | 3/3 |

Accuracy and tools were deliberately sampled at the agreed two configurations only (Q4_K_M/64K and IQ3_S/128K). The shared 2,048-token output cap is part of the tested workload, and cap hits are reported separately. The scorer evaluates whether a usable final answer is correct; a length-capped response can still be scored correct if it contains the correct answer. One Qwen IQ3_S/128K capped response was scored correct, so its all-case score is 110/150 while its uncapped-only accuracy is 109/115. The uncapped-only column is a diagnostic slice, not the primary score. This is a 150-case text suite with small per-category samples; it should not be generalized as a broad model leaderboard. It is a distinct frozen sample of 50 MMLU-Pro, 50 GSM8K, and 50 ARC-Challenge cases, not the 120-trial Inkblot suite. Do not compare these percentages directly with Inkblot results or combine the datasets in an article.

Speed is measured from llama.cpp server timings and reconciled raw SSE event streams. At 64K Qwen's retrieval code was present in the reasoning channel all 3 times, but not in visible final content within the measured response; the visible retrieval criterion therefore scores 0/3. At the other rows the exact code was visible 3/3. Do not compare a model's hidden reasoning output as if it were a user-facing answer.

The comparisons are directly on one 3090 each, but the GGUF quantizations have different provenance: Inkling IQ3_S is ISTA-DASLab GSQ-RCO while Qwen IQ3_S is Nace imatrix. These are not a controlled same-recipe quantization comparison. The locked sources and hashes are in `artifacts/huggingface-lock.json`. llama.cpp b12833 commit `31b1752ed2019a89dc9957d7880f74db9c1384e5` includes the Inkling GPU fix. No speculative decoder was used.

### Retention verification and teardown

The public run trees retain the canonical prompts, outputs, tool traces, SQLite trial databases, logs, environment details, GPU telemetry, run configuration, and checksums. Five server logs larger than Git’s file limit are bundled at `runs/large-server-logs.tar.gz`; verify them with its SHA-256 sidecar. Original pod snapshots and acquisition records remain in the local evidence copy. Both pods were deleted after local export verification.

The capped run window was approximately 2h 09m for Inkling and 1h 35m for Qwen at $0.50/GPU-hour, or approximately $1.87 combined GPU charges, before any storage, tax, or account-specific charges. Use the retained creation/stop timestamps and account billing records for an invoice-exact total.

### 120-trial Inkblot accuracy rerun (separate from the 150-item suite)

This follow-up reran accuracy only on the exact 120-trial suite, prompts, scoring, and three-repetition schedule from `the earlier Inkblot study’s frozen suite`, identified in that study's `REPORT.md`. The frozen copy and source manifest are retained under `runs/inkblot-120-accuracy-2026-11-28-01/suite/`. Both models used the locked Q4_K_M GGUF, llama.cpp b12833 (`31b1752ed2019a89dc9957d7880f74db9c1384e5`), greedy decoding, and 65,536-token context on separate RunPod Secure Cloud RTX 3090s. No speed, memory, or context-length benchmark was run. No CPU layer/expert offload or speculative decoder was used.

The original harness and scorers were left unchanged. The completion caps were raised to 4,096 tokens for non-tool turns and 1,024 tokens per tool turn (up to six tool turns), from the earlier 2,048-token evaluation cap. These caps are part of this run's protocol; truncation still occurred. `analysis/summary.json` for each model includes the all-trial score, cap-excluded diagnostic slices, category scores, and tool-call parsing details.

| Model | All trials | Coding | Multi-step | Structured data | Terminal/system | Tool use | Capped trials (any / final) | Score excluding any capped trial | Tool arguments valid / object / known name | Simulator calls successful |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Inkling 2 Mini Q4_K_M | 78/120 (65.0%) | 21/36 | 6/18 | 15/18 | 15/24 | 21/24 | 0 / 0 | 78/120 (65.0%) | 111/111 / 111/111 / 111/111 | 72/111 |
| Qwen3.6-35B-A3B Q4_K_M | 72/120 (60.0%) | 21/36 | 0/18 | 12/18 | 21/24 | 18/24 | 15 / 12 | 72/105 (68.6%) | 87/87 / 87/87 / 87/87 | 33/87 |

Qwen also scores 72/108 (66.7%) when excluding only trials whose final response hit the cap. Those cap-excluded scores are diagnostic subsets; the official all-trial scores remain 78/120 and 72/120 under the suite's fixed scorer. The Qwen result is sensitive to output length: 15 trials had at least one capped assistant turn, including 12 capped final responses. This is the measured result at the specified 4,096/1,024-token caps; do not describe it as uncapped performance.

The earlier Inkling Inkblot study reported 87/120. A read-only local comparison confirmed that the 120-trial prompts, task definitions, tool schemas, schedule/seeds, runner, and scorer are byte-identical. The 9-trial net difference comes from 12 pass-to-fail flips on MU02, MU03, TE07, and TE08, offset by 3 fail-to-pass flips on CO02. The changed multi-step outputs add one invalid tool action; the changed terminal outputs are plausible equivalent commands outside the frozen command allowlist; the old CO02 outputs contain a `raise` rejected by the safe AST scorer. No flipped trial was truncated. However, this was not a matched-artifact/runtime rerun: the earlier file was locally quantized from the pinned upstream source with llama.cpp b12810 and run at 16K; the new file is Bartowski's imatrix Q4_K_M artifact and ran with b12833 at 64K. Threads, slots, and prompt caching also differ. The data do not isolate which of those bundled differences changed generation. Report 78/120 as the measured score for the new setup, not as evidence of a nine-point model regression; note the command allowlist limitation for TE07/TE08. The identical harness also retains tool-turn request message lists by reference, so later tool history can appear in earlier serialized request snapshots; this did not affect inference but limits exact per-turn request archival. Keep it separate from the 150-item MMLU-Pro/GSM8K/ARC-Challenge results above. Full trial-level findings and exact artifact/runtime details are in [`runs/inkblot-120-accuracy-2026-11-28-01/inkling-78-vs-87-local-diff.md`](runs/inkblot-120-accuracy-2026-11-28-01/inkling-78-vs-87-local-diff.md).

Tool parsing succeeded for every observed call on both models: valid JSON, object-shaped arguments, and recognized tool names. This is parsing only; simulator execution succeeded on 72/111 Inkling calls and 33/87 Qwen calls. The suite has 42 trials containing tool-use expectations per model. The retained analysis CSV and per-trial traces preserve the individual tool actions and outcomes.

Prompts, outputs/reasoning returned by the server, tool traces, SQLite trial databases, environment details, GPU telemetry, and run configuration are in `runs/inkblot-120-accuracy-2026-11-28-01/`. The five oversized server logs are bundled at `runs/large-server-logs.tar.gz`. Original pod archives and the failed-attempt export remain in the local evidence copy. The completed-run GPU charges were $0.1533 for Inkling and $0.2452 for Qwen, approximately $0.3985 total before storage, tax, or account-specific charges. The failed no-trial attempt cost about $0.0809 and is documented in the local research copy.

For reproduction commands, immutable configs, manifests, and item-level outcomes, see the run folder’s `README.md` and each model’s `config/`, `logs/`, `results/`, and `analysis/` directories. This accuracy rerun has its own run ID and remains separate from the 150-item suite.
