# Qwen3.6 vs Qwen4 vs Inkling 2 Mini on RTX 3090s

A fixed, vanilla comparison of Qwen3.6-35B-A3B, Qwen4-35B-A3B, and Inkling 2 Mini at 64K and 128K contexts using Q4_K_M GGUFs. Each model ran in its own Secure Cloud pod with one RTX 3090 (24 GB); the runs overlapped. On this fixed suite, Qwen4 returned more correct answers at 64K while Qwen3.6 had a higher median decode rate in these runs. Each model used a separate host, so the speed comparison includes host variation. Qwen4 did not fit at 128K; the failed load is preserved as a result.

## Study files

- [Article](ARTICLE.md)
- [Results report](REPORT.md)
- [Methods](METHODS.md)
- [Limitations](LIMITATIONS.md)
- [Sources and provenance](SOURCES.md)
- [License and attribution](NOTICE.md)
- [Full sanitized run data](runs/qwen-3way-2026-12-04-01/README.md)
- [Pinned model/runtime artifacts](artifacts/huggingface-lock.json)
- [Frozen quality and tool cases](benchmarks/)
- [Figures and plotting data](assets/)

## Headline results

| Model | Tested artifact | Context | Correct | Near-capacity decode | Fits? |
|---|---:|---:|---:|---|
| Qwen3.6-35B-A3B | ggml-org Q4_K_M, automatic conversion | 64K | 114/150 (76.0%) | 125.0 tok/s | Yes |
| Qwen3.6-35B-A3B | ggml-org Q4_K_M, automatic conversion | 128K | 114/150 (76.0%) | 104.3 tok/s | Yes |
| Qwen4-35B-A3B | ggml-org Q4_K_M, imatrix calibrated | 64K | 136/150 (90.7%) | 113.5 tok/s | Yes* |
| Qwen4-35B-A3B | ggml-org Q4_K_M, imatrix calibrated | 128K | Not scored | Not run | **No: KV-cache OOM** |
| Inkling 2 Mini | bartowski Q4_K_M, imatrix | 64K | 123/150 (82.0%) | 68.8 tok/s | Yes |
| Inkling 2 Mini | bartowski Q4_K_M, imatrix | 128K | 123/150 (82.0%) | 51.9 tok/s | Yes |

![Vanilla results overview](assets/overview.png)

![Near-capacity decode speed](assets/decode-throughput.png)

![Context fit and peak VRAM](assets/gpu-memory-fit.png)

![Quality and output-cap hits](assets/accuracy-150-suite.png)

At each loadable context we reran the full 150-item suite. The same correct totals and cap-hit counts were observed at both contexts for Qwen3.6 and Inkling. Uncapped-only diagnostic accuracy was 114/117 (97.4%) for Qwen3.6, 136/146 (93.2%) for Qwen4, and 123/129 (95.3%) for Inkling; these denominators differ, so the all-150 score remains primary.

*The 64K Qwen4 fit means all model layers were placed on CUDA. Its 20B-parameter n-gram table is lazily mapped from disk; it is not fully resident in VRAM.

## Scope

These are scores on one frozen 150-question set and throughput from three repeated near-capacity runs per loadable cell. Each repeat reused the same prompt for its model/context; the three repeats are not three independent prompt samples. Results describe these tested GGUF artifacts, not model families in general. All artifacts carry the same Q4_K_M label, but their conversion/calibration provenance differs; see [SOURCES.md](SOURCES.md). No CPU model-layer offload or speculative decoding was used.
