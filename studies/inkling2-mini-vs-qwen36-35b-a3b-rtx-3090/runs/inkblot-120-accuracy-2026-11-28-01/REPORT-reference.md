# Inkling 2 Mini vs Inkblot-2-mini — independent check

Credits: Thinking Machines / Inkling 2 Mini; Ex0bit / Inkblot-2-mini; the Recursive-Self-Improving-Loopers project; llama.cpp; MAJOR//minor for the 120-trial agentic coding/tool-use task suite. The tested GGUFs were converted and quantized with llama.cpp; no Unsloth artifact was used.

## Claim and disclosure

The public model card and repository report DeepScaleR-Test (n=64) at 50.0% for the base, 68.8% after three generations, and 70.3% after four generations. They report LiveCodeBench v6 (n=32) at 34.4% to 40.6%, GSM8K test (n=128), and a 2025–2026 Olympiad set (n=64). The authors describe generating and self-checking candidate solutions, but the identity, size, item IDs, and split rules for the claimed “blind math” set are not disclosed. The repo's training code expects local `data/train_math.jsonl` and `data/gate_math.jsonl`; those files, the problem IDs, and a source inventory are absent from its public checkout. The X post itself returned HTTP 403, so the claims above were taken from the public card and repository.

## Setup

Both arms used Thinking Machines `Inkling-2-Mini` revision `c9d028302cd0f035fdf8e7e91f089a4ce94d2195` and Ex0bit `Inkblot-2-mini` revision `fb0b924f46a74331e34ce4f4288177f9dc0383c8`, respectively. Both source checkpoints were converted to FP16 GGUF and quantized with the same pinned llama.cpp converter and `Q4_K_M` quantizer. The tested GGUFs are each about 17.48 GB; exact byte counts and SHA-256 are in `logs/weights.md`. Each quantizer reported fallback quantization for 24 of 704 tensors.

Engine: llama.cpp tag b12810, commit `ca123ba76311290ec6ab041dd2058fed8d9f03d2`, which includes PR #33073 (Inkling-2-Mini DFlash2) and PR #33060 (fused CUDA Inkling 2 kernels). CUDA build flags were `-DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=86`. Both models used identical runtime settings: 99 GPU layers, context 16,384, batch 2,048, microbatch 512, F16 K/V cache, flash attention auto, 8 threads. Quality sampling was greedy (`temperature=0`, `top_p=1`, `top_k=0`). Hardware: RTX 3090 24GB.

## Speed

Each measurement is the median of three separate llama-bench invocations. Prefill processed the same 512-token benchmark prompt at depth 0 or 8,192; decode generated 128 tokens at the same two context points. Raw JSON and stderr are retained under `logs/remote/remote/`.

| Context | Metric | Inkling 2 Mini | Inkblot-2-mini |
|---|---|---:|---:|
| 0 | Prefill, 512 tokens | 2,455.3 tok/s | 2,443.0 tok/s |
| 0 | Decode, 128 tokens | 92.5 tok/s | 91.7 tok/s |
| 8,192 | Prefill, 512 tokens | 1,732.8 tok/s | 1,707.0 tok/s |
| 8,192 | Decode, 128 tokens | 86.2 tok/s | 84.9 tok/s |

Inkblot was about 0.5–1.5% slower across these medians. One base empty-context prefill replicate was a marked outlier (394.6 tok/s vs 2,455.3 and 2,483.5); the median is reported and all three raw runs are retained.

## Quality

The evaluation used a 120-trial agentic coding/tool-use task suite: 40 tasks, three repetitions per task. The same task definitions and model-specific 120-row schedule were used for each arm. Scores are fixed-scorer passes over all trials.

| Category | Inkling 2 Mini | Inkblot-2-mini |
|---|---:|---:|
| Coding | 18/36 | 21/36 |
| Multi-step | 12/18 | 12/18 |
| Structured data | 15/18 | 12/18 |
| Terminal/system | 21/24 | 24/24 |
| Tool use | 21/24 | 21/24 |
| **Overall** | **87/120 (72.5%)** | **90/120 (75.0%)** |

The overall difference was +3 trials for Inkblot. It improved on coding task CO02 (maximum integer in a nonempty list) and terminal task TE06 (recursive search for literal `ERROR`): each moved from 0/3 to 3/3. Structured-data task ST06 (compute quantity × unit price for each product) moved from 3/3 to 0/3, a concrete category regression. Failures across the three repetitions were: base—18 code-test failures, 6 tool-action/final mismatches, 3 incorrect commands, 3 incorrect structured results, and 3 tool-turn limits; Inkblot—15 code-test failures, 9 tool-action/final mismatches, and 6 incorrect structured results. All 240 suite trials completed. No incomplete or context-truncated suite trials were recorded. An 8-token repeated-span detector (five occurrences) found no loops among the retained assistant outputs. Per-trial logs and outputs are retained in `results/`.

### Held-out math

The held-out set was **Post-release Parametric Algebra 60**, a locally generated fixed set of 30 linear-equation and 30 quadratic-root-sum problems. It was generated after publication of the base model, Inkblot, and the pinned loop-repo revision; generated problem instances therefore postdate the recursive self-training loop documented in those public artifacts. The official base card does not disclose an exact training cutoff. The public loop repo was searched, including code, tests, docs, and result files; no problem IDs were found, and its expected train/gate data files were absent. This establishes disjointness from the disclosed loop, not from unknown pretraining exposure to generic algebra patterns.

Scoring used one greedy answer per item, extracting a boxed answer or final integer/fraction and exact-normalizing integers/fractions. Inkling 2 Mini scored **60/60**, with 0 unanswered; Inkblot scored **59/60**, with 1 unanswered. The unanswered response was a blank output for QUAD23. Full prompts, answer keys, and raw responses are retained in `results/`.

### LiveCodeBench v6

Not run. The official v6 release covers May 2023–April 2025. The base card gives a release date but no training cutoff; the reported n=32 live-test item IDs and verifier/container revision are also undisclosed. Thus no clean post-cutoff, contamination-controlled window can be established from public artifacts. This is a provenance limitation, not a GPU-capacity finding.

## Run notes, cost, and takeaway

Two startup attempts failed before scoring due to a doubled suite path and an adapter schedule filter mismatch. Both issues were corrected; the final SQLite databases contain exactly 120 completed rows per arm. The initial attempts and recovery details are retained in `logs/runner-recovery.md` and `logs/remote/`.

The run used an RTX 3090 24GB at a listed rate of $0.50/GPU-hour. It ran for 2.337934 GPU-hours; the corresponding estimated compute charge was $1.17. After all logs, results, and tested weights were collected and verified, the compute instance was stopped and deleted; a follow-up inventory check confirmed it was absent.

The headline result did not reproduce on the available independent checks: the suite moved only from 87/120 to 90/120, while the small synthetic math holdout slightly favored the base (60/60 vs 59/60). These tasks do not replicate Ex0bit's undisclosed blind-math set or the reported LiveCodeBench slice. The speed runs show a small, consistent Inkblot slowdown, and structured-data performance regressed. This evidence is too limited to confirm the claimed general gains.

## Sources

- [Ex0bit post](https://x.com/Ex0byt/status/2126127328921034777) (not independently readable during this study)
- [Ex0bit / Inkblot-2-mini model card](https://huggingface.co/Ex0bit/Inkblot-2-mini)
- [Recursive-Self-Improving-Loopers repository](https://github.com/eelbaz/Recursive-Self-Improving-Loopers)
- [Thinking Machines / Inkling 2 Mini](https://huggingface.co/thinkingmachines/Inkling-2-Mini)
- [llama.cpp b12810](https://github.com/ggml-org/llama.cpp/tree/b12810), [PR #33073](https://github.com/ggml-org/llama.cpp/pull/33073), [PR #33060](https://github.com/ggml-org/llama.cpp/pull/33060)
- [LiveCodeBench](https://github.com/LiveCodeBench/LiveCodeBench)

## IQ3_S addition — measured

Credits: ISTA-DASLab (Deep Algorithms and Systems Lab, Institute of Science and Technology Austria) for GSQ+RCO; Thinking Machines for Inkling 2 Mini; Ex0bit for Inkblot-2-mini; llama.cpp b12810 and PRs #33073 and #33060; and MAJOR//minor for the copied 120-trial suite. Unsloth artifacts were not used. LiveCodeBench v6 remains excluded for the provenance reasons above.

The DASLab file is its non-uniform, per-tensor gradient-searched GSQ-RCO IQ3_S encoding. The DASLab GGUF reports 3.4375 bpw. The two matched comparison files were each converted from their pinned F16 GGUF and quantized with the same llama.cpp `IQ3_S` command. llama.cpp reports 3.8657 bpw and fallback quantization for 24 of 704 tensors; all 24 were down-expert tensors and fell back to `IQ4_NL`. This uniform recipe is not the same method as DASLab GSQ-RCO. Inkblot did not receive GSQ-RCO in this run. Revisions, byte sizes, SHA-256 checks, and conversion commands are recorded in `logs/weights.md`.

### Speed

Each figure is the median of three separate llama-bench runs on the same RTX 3090 24GB hardware. Prefill measures 512 tokens at the stated existing context depth; decode generates 128 tokens at that depth. All used F16 K/V cache and the pinned b12810 build. Raw JSON and stderr files, plus calculated medians, are retained in `logs/remote/iq3-addition/` and `results/iq3-addition/iq3-speed-medians.csv`.

| Arm | Prefill at depth 0 | Decode at depth 0 | Prefill at depth 8,192 | Decode at depth 8,192 |
|---|---:|---:|---:|---:|
| Phase 2 Q4_K_M base | 2,455.3 tok/s | 92.5 tok/s | 1,732.8 tok/s | 86.2 tok/s |
| Phase 2 Q4_K_M Inkblot | 2,443.0 tok/s | 91.7 tok/s | 1,707.0 tok/s | 84.9 tok/s |
| DASLab GSQ-RCO IQ3_S base | 2,478.5 tok/s | 99.5 tok/s | 1,774.2 tok/s | 92.1 tok/s |
| llama.cpp IQ3_S base | 2,416.4 tok/s | 95.1 tok/s | 1,720.9 tok/s | 87.6 tok/s |
| llama.cpp IQ3_S Inkblot | 2,412.5 tok/s | 94.8 tok/s | 1,737.9 tok/s | 87.2 tok/s |

The two matched generic IQ3_S arms were within 0.2% on empty-context prefill and 0.4% on empty-context decode; at depth 8,192, Inkblot was 1.0% faster on prefill and 0.4% slower on decode. These are small differences across three runs.

### Quality

The Phase 2 Q4_K_M base scored 87/120 on the suite and 60/60 on the same synthetic held-out math set. The IQ3_S comparison scores are:

| Arm | Suite | Difference from Q4_K_M base | Held-out math |
|---|---:|---:|---:|
| Phase 2 Q4_K_M base | 87/120 (72.5%) | Reference | 60/60 |
| DASLab GSQ-RCO IQ3_S base | 84/120 (70.0%) | −3 trials | 60/60 |
| llama.cpp IQ3_S base | 81/120 (67.5%) | −6 trials | 60/60 |
| llama.cpp IQ3_S Inkblot | 81/120 (67.5%) | −6 trials | 60/60 |

The final SQLite database contains 120 completed DASLab trials, scoring 84/120; this completed database is used in this report. Results by category:

| Category | DASLab IQ3_S | llama.cpp base IQ3_S | Inkblot IQ3_S |
|---|---:|---:|---:|
| Coding | 21/36 | 21/36 | 21/36 |
| Multi-step | 9/18 | 6/18 | 12/18 |
| Structured data | 15/18 | 15/18 | 12/18 |
| Terminal/system | 18/24 | 18/24 | 18/24 |
| Tool use | 21/24 | 21/24 | 18/24 |

Failures were 15 code-test failures, 6 tool-turn-limit failures, 6 tool-action/final mismatches, 3 incorrect structured results, and 6 incorrect commands for DASLab; 15 code-test failures, 15 tool-action/final mismatches, 3 incorrect structured results, and 6 incorrect commands for llama.cpp base IQ3_S; and 15 code-test failures, 9 tool-action/final mismatches, 3 tool-turn-limit failures, 6 incorrect structured results, and 6 incorrect commands for Inkblot IQ3_S. No trial ended with a length truncation. An adjacent-span scan found no response in any IQ3_S arm with an 8-token-or-longer sequence repeated three times. Raw per-trial logs and SQLite databases are retained under `results/iq3-addition/`.

All three IQ3_S arms scored 60/60 on held-out math, with zero unanswered. This set is the previously documented Post-release Parametric Algebra 60; it is not Ex0bit's undisclosed blind-math set. The result does not establish performance on a contest benchmark.

### Filled context and draft check

The DASLab GSQ-RCO IQ3_S file passed an actual 32-token generation after a 389,088-token filled prompt, for 389,120 tokens total, using F16 K/V. Peak sampled VRAM was 24,076 MiB on the RTX 3090 24GB. A 393,184-token filled prompt plus 32 output failed with CUDA out-of-memory (24,110 MiB peak), bounding the measured DASLab capacity to 389,120–393,216 total tokens in this 4,096-token search interval. The matched llama.cpp base and Inkblot IQ3_S files both failed at the same 389,088-token prompt while allocating the 12,160 MiB KV cache; sampled VRAM reached 12,092 MiB before allocation failed. Those larger GGUFs passed at 131,040 plus 32 tokens with F16 K/V, with earlier peaks 17,316 and 17,296 MiB. Raw JSON, stderr, and one-second VRAM samples are retained under `logs/remote/`.

A two-prompt DSpark Q8_0 draft check used the DASLab base model with the same prompts and greedy settings, first without then with the draft. The server reported 121 accepted of 205 draft tokens on one prompt and 127/192 on the other: 248/397 (62.5%) overall. Median client decode speed was 84.7 tok/s without the draft and 105.7 tok/s with it, a 1.25× speedup on these two capped 192-token responses. This is a short check, not a broad performance claim. Raw API responses and server logs are retained with the other results.

### Takeaway

Inkblot's earlier +3-trial Q4_K_M suite result did not survive the matched generic IQ3_S comparison: Inkblot and base both scored 81/120, while all three IQ3_S math scores were tied at 60/60. Inkblot IQ3_S gained six multi-step trials over the matched base arm but lost three structured-data and three tool-use trials. The DASLab base IQ3_S file scored three trials above the generic IQ3_S base and three below the Q4_K_M base, but its quantization method differs. The result supports no general Inkblot gain on this held-out suite and math set. LiveCodeBench v6 was not run.

### Compute and artifact collection

The IQ3_S addition used an RTX 3090 24GB for 12.433637 GPU-hours; at $0.50 per GPU-hour the estimated compute charge was $6.22. The full 193,714,867,699-byte model tree, all speed JSON and medians, suite databases, raw trial outputs, math results, and logs were copied locally. SHA-256 checks matched for all 120 model/source files and all 482 log/result files. The study instance was stopped and deleted after the pull; a follow-up lookup returned not found and the study instance was absent from the inventory.

## Sources

- [Ex0bit post](https://x.com/Ex0byt/status/2126127328921034777) (not independently readable during this study)
- [Ex0bit / Inkblot-2-mini model card](https://huggingface.co/Ex0bit/Inkblot-2-mini)
- [Recursive-Self-Improving-Loopers repository](https://github.com/eelbaz/Recursive-Self-Improving-Loopers)
- [Thinking Machines / Inkling 2 Mini](https://huggingface.co/thinkingmachines/Inkling-2-Mini)
- [ISTA-DASLab GSQ-RCO GGUF](https://huggingface.co/ISTA-DASLab/Inkling-2-Mini-GSQ-RCO-GGUF)
- [llama.cpp b12810](https://github.com/ggml-org/llama.cpp/tree/b12810), [PR #33073](https://github.com/ggml-org/llama.cpp/pull/33073), [PR #33060](https://github.com/ggml-org/llama.cpp/pull/33060)
- [LiveCodeBench](https://github.com/LiveCodeBench/LiveCodeBench)
