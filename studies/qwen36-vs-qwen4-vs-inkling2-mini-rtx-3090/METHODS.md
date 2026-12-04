# Methods

## Question and matrix

We compared Qwen3.6-35B-A3B, Qwen4-35B-A3B, and Thinking Machines Inkling 2 Mini at configured context lengths of 65,536 and 131,072 tokens. The locked artifact was one Q4_K_M GGUF per model. Each model ran in a separate, isolated Secure Cloud RunPod instance with one NVIDIA RTX 3090 and 24 GB VRAM. The three cards were on distinct hosts, and the runs overlapped. The guest reported an AMD EPYC 7H12 64-Core CPU and 1.0 TiB RAM for Qwen3.6, an AMD EPYC 7763 64-Core CPU and 1.0 TiB RAM for Qwen4, and an AMD EPYC 7H12 64-Core CPU and 503 GiB RAM for Inkling. Each pod exposed 32 threads to the run and had the same measured cgroup CPU quota. The host CPU/RAM/storage differences were not matched or controlled.

The runtime was llama.cpp b12969, commit `74e7f44650e264c311e777cd894e24f9847dc050`, built with CUDA for `86-real` (RTX 3090 compute capability 8.6). Startup logs show `flash_attn=auto` and Flash Attention enabled for all loaded model/context rows. The same server flags were used: `--n-gpu-layers 99`, 32 inference and batch threads, one parallel slot, prompt caching disabled, and prompt similarity set to zero. KV-cache types and batch/ubatch sizes were left at llama.cpp defaults. No explicit flash-attention option was set. No CPU model-layer or expert offload or speculative decoding was used, and no settings were tuned per model. Full model-layer CUDA placement was required for a row to count as loaded.

The tested artifact provenance is printed beside each score in `REPORT.md`: both Qwen files are ggml-org Q4_K_M (Qwen3.6 automatic conversion; Qwen4 imatrix-calibrated), while Inkling is bartowski Q4_K_M imatrix. Exact base-model and GGUF revisions, file sizes and hashes, plus the container image digest, are recorded in [`artifacts/huggingface-lock.json`](artifacts/huggingface-lock.json). Qwen4's 36.0 GB file contains a 20B-parameter n-gram embedding table that llama.cpp accesses lazily from disk. Its startup log reports mmap loading and CPU-mapped model buffers of 272.81 MiB and 13,428.04 MiB. All model layers were placed on CUDA at 64K, but the logs and host-memory telemetry do not isolate which mapped table pages were resident or in page cache. Qwen4 guest `MemAvailable` and cgroup memory samples are summarized in `REPORT.md`; storage throughput was not measured.

## Quality

The frozen 150-item set combines 50 MMLU-Pro, 50 GSM8K and 50 ARC-Challenge questions. Sampling revisions, selection seed and case-file hash are in `benchmarks/data-lock.json` and `benchmarks/frozen/quality-manifest.json`. Each case was sent as one user message with no system message, using the GGUF/llama.cpp default chat template. No explicit thinking-mode override was set. We used temperature 0, top_p 1 and seed 20261128. The full quality suite was run separately at each context that loaded. Each run used the same 2,048-token `max_tokens` completion cap, which includes generated reasoning and visible content tokens. Scoring parsed the visible answer text; a capped answer could still count as correct if it contained the expected answer, but none of the capped outputs did in this sample. The primary score is correct answers divided by all 150 cases; capped answers remain in this score. Uncapped-only accuracy is reported as a diagnostic because it uses a different subset for each model; the uncapped-only results are 114/117 (97.4%) for Qwen3.6, 136/146 (93.2%) for Qwen4, and 123/129 (95.3%) for Inkling. Wilson 95% intervals are descriptive; we did not run a paired significance test.

## Tool format

The fixed 13-case suite uses mock tool specifications. We report exact call-name, argument and expected-final-answer checks separately. This is a structural assessment, not live tool execution.

## Long-prompt speed and retrieval

Each loadable model/context cell had three short-prompt runs and three near-capacity prompt runs. The near-capacity prompts were approximately 90% of the configured context. The results report medians across three repeats using the same fixed prompt for a model/context cell, and give the min–max decode range. The 3 repeats therefore measure run-to-run variation for one prompt, not variation across prompts. Prefill speed is prompt-evaluation tokens per second; decode speed is generated tokens per second. TTFT is wall-clock time to the first token in any channel. GPU peak memory is the maximum sampled by `nvidia-smi` telemetry at 5-second intervals. Sampling began before server startup and ended after the quality, tool and speed work for each loaded row; the reported peak covers that full server-row window. The same exact near-capacity prompt and code were repeated three times per model/context. The retrieval check counts success only when the code appears in the final user-visible answer; a code present only in a reasoning channel does not count. These repeats do not establish performance across independent long-context prompts or general long-context reasoning.

## Fit and failures

A row is a fit only if the requested context loaded and passed the CUDA placement audit. Qwen4 at 128K failed while requesting a 640 MiB CUDA KV-cache allocation (`cudaMalloc failed: out of memory`). Its failure is retained, and no quality, speed or retrieval score is reported for that row.

## Reproduction data

The sanitized run package retains the requests, responses, scoring detail, logs, environment metadata and telemetry. Large server logs have `.log.gz` suffixes. `checksums.sha256` covers the files in the run package. The public `scripts/audit_sanitized_release.py` scanner passed with zero findings on the released run archive. Its source hash and scan counts are recorded in `runs/qwen-3way-2026-12-04-01/sanitization-report.json`. Model weights are not included.
