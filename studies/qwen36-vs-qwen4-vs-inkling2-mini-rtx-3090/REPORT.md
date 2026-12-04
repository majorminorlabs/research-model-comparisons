# Results

## Summary

| Model | Tested artifact | Context | Quality correct | Quality accuracy | Cap hits | Prompt tokens, median | Prefill tok/s | Decode tok/s (median; min–max, n=3) | TTFT | Visible retrieval | Peak VRAM | Fit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Qwen3.6-35B-A3B | ggml-org Q4_K_M, automatic conversion | 64K | 114/150 | 76.0% | 33 | 58,473 | 3,981.5 | 125.0 (124.9–125.1) | 14.91 s | 0/3 | 21,439 MiB | Yes |
| Qwen3.6-35B-A3B | ggml-org Q4_K_M, automatic conversion | 128K | 114/150 | 76.0% | 33 | 117,449 | 2,993.2 | 104.3 (103.6–104.5) | 39.48 s | 3/3 | 22,783 MiB | Yes |
| Qwen4-35B-A3B | ggml-org Q4_K_M, imatrix calibrated | 64K | 136/150 | 90.7% | 4 | 58,485 | 3,688.2 | 113.5 (112.1–113.6) | 15.97 s | 3/3 | 22,840 MiB | Yes* |
| Qwen4-35B-A3B | ggml-org Q4_K_M, imatrix calibrated | 128K | — | — | — | — | — | — | — | — | — | **No: KV-cache allocation OOM** |
| Inkling 2 Mini | bartowski Q4_K_M, imatrix | 64K | 123/150 | 82.0% | 21 | 58,471 | 1,182.9 | 68.8 (64.9–69.5) | 49.69 s | 3/3 | 20,581 MiB | Yes |
| Inkling 2 Mini | bartowski Q4_K_M, imatrix | 128K | 123/150 | 82.0% | 21 | 117,456 | 791.8 | 51.9 (51.2–55.7) | 151.11 s | 3/3 | 22,821 MiB | Yes |

All speed values are medians of three near-capacity repeats; the table gives each repeat range for decode. The per-repeat ranges are in [`near-capacity-repeat-ranges.csv`](runs/qwen-3way-2026-12-04-01/analysis/near-capacity-repeat-ranges.csv). TTFT is the median first-token latency in either reasoning or visible content. Visible retrieval requires the exact code to appear in the final user-visible answer. Qwen3.6 at 64K included the code in reasoning in all three runs, but not in the final answer. The same prompt and code were repeated three times per model/context, so these are repeatability checks, not three independent retrieval samples.

*Qwen4 fit means its requested context loaded and every model layer was placed on CUDA. Its artifact also contains a 20B-parameter n-gram embedding table that llama.cpp lazily maps from disk; the table is not fully resident in the reported GPU VRAM. For the Qwen4 64K run, 99 five-second telemetry samples recorded 922.8–940.8 GiB `MemAvailable` and 34.7–43.8 GiB cgroup memory usage. The two startup samples before its 128K failure recorded 940.8–940.9 GiB `MemAvailable` and 34.76–34.80 GiB cgroup usage. Host memory telemetry is preserved, but it does not isolate residency of the mapped table pages or page-cache behavior.

## 64K comparison

We reran the complete 150-question suite separately at every context that loaded. At 64K, Qwen4 answered 136 correctly, Qwen3.6 114, and Inkling 123. The 128K Qwen3.6 and Inkling runs independently produced the same respective totals and cap-hit counts as their 64K runs. Qwen4's score exceeded Qwen3.6's by 22 questions (14.7 percentage points) and Inkling's by 13 (8.7 points). Qwen3.6 had a 125.0 tok/s median on its three repeats, versus 113.5 for Qwen4. Their within-arm ranges were 124.9–125.1 and 112.1–113.6 tok/s. Inkling had a 68.8 tok/s median (64.9–69.5). These are observed results on separate hosts, not a matched-host speed comparison.

On uncapped outputs only, the diagnostic results were 136/146 (93.2%) for Qwen4, 114/117 (97.4%) for Qwen3.6, and 123/129 (95.3%) for Inkling. Qwen3.6 missed 3 of its 117 uncapped outputs and had 33 capped outputs, compared with Qwen4's 10 uncapped misses and 4 capped outputs; the capped answers were all incorrect in this sample. That comparison describes this 2,048-token budget and does not rank the models at other budgets. Those denominators differ, so this is not the primary comparison. The all-case Wilson 95% intervals were 84.9–94.4% for Qwen4, 68.6–82.1% for Qwen3.6, and 75.1–87.3% for Inkling. This is a single fixed sample; no paired significance test was run.

## 128K comparison

Qwen3.6 loaded and scored 114/150; Inkling loaded and scored 123/150. Near-capacity decode was 104.3 and 51.9 tokens/sec respectively. Qwen4 failed to allocate its KV cache at 128K, so its accuracy, speed, and retrieval scores at that context are not available. Do not treat the missing values as zero. Qwen3.6 and Inkling were each scored separately on all 150 items and all 13 mock-tool cases at 128K; their quality and tool counts matched their respective 64K results.

## Short-prompt timings

These are medians of three short-prompt repeats. They provide a low-context reference; the near-capacity runs remain the primary speed comparison.

| Model | Tested artifact | Context | Prompt tokens | Prefill tok/s | Decode tok/s | TTFT | End to end |
|---|---|---:|---:|---:|---:|---:|---:|
| Qwen3.6-35B-A3B | ggml-org Q4_K_M, automatic conversion | 64K | 21 | 250.4 | 156.1 | 0.13 s | 1.77 s |
| Qwen3.6-35B-A3B | ggml-org Q4_K_M, automatic conversion | 128K | 21 | 64.0 | 154.9 | 0.51 s | 2.18 s |
| Qwen4-35B-A3B | ggml-org Q4_K_M, imatrix calibrated | 64K | 33 | 223.1 | 128.6 | 0.19 s | 1.66 s |
| Inkling 2 Mini | bartowski Q4_K_M, imatrix | 64K | 25 | 172.6 | 87.7 | 0.23 s | 2.14 s |
| Inkling 2 Mini | bartowski Q4_K_M, imatrix | 128K | 25 | 151.4 | 84.7 | 0.25 s | 2.29 s |

The full six-repeat short/near-capacity records for each loaded row are in `analysis/speed-summary.csv`.

## Tool checks

Thirteen deterministic mock-tool cases were run per loadable row. At both 64K and 128K, Qwen3.6 had 13/13 exact tool names, 13/13 exact arguments, and 12/13 expected final-answer checks. Qwen4 had the same counts at 64K, its only loaded context. Inkling had 12/13 exact names, 12/13 exact arguments, and 13/13 final-answer checks at both contexts. These structural checks do not measure execution success in an external simulator.

## Machine-readable detail

Per-item scores, per-run speed records, startup and memory telemetry, server logs, prompts, responses, and context-allocation outcomes are retained under [`runs/qwen-3way-2026-12-04-01/`](runs/qwen-3way-2026-12-04-01/). The package README describes its contents, and `checksums.sha256` validates the released data.
