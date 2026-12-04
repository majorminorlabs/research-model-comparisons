# Vanilla three-model run data

This directory contains the sanitized measurements for the Qwen3.6-35B-A3B, Qwen4-35B-A3B, and Inkling 2 Mini comparison. It preserves the attempted 64K/128K matrix, per-case benchmark records, raw responses, stream timings, GPU/host telemetry, and runtime logs.

## Conditions

- Secure Cloud RTX 3090, 24 GB VRAM, one GPU per isolated model run.
- Q4_K_M GGUFs, llama.cpp b12969, engine-default KV cache, no CPU layer offload, no speculative decoding.
- Greedy decoding on the fixed 150-question and 13-case mock-tool suites; shared 2,048-token output cap.
- Three short-prompt and three near-capacity speed/retrieval repetitions for each loaded row.

The exact artifact revisions, file hashes and runtime image digest are in [`artifacts/huggingface-lock.json`](../../artifacts/huggingface-lock.json). The results and limitations are summarized in [`REPORT.md`](../../REPORT.md).

## Directory map

- `analysis/`: matrix, all-case and per-item scores, tool summary, speed medians and per-repeat ranges, aggregate results, and validation report.
- Model folders: prompts, responses, exact run settings, startup outcomes, timing streams, logs, and telemetry.
- Large `server.log` captures are gzip-compressed as `.log.gz`; decompress to inspect.
- `sanitization-report.json`: transformations applied to the released copy.
- `checksums.sha256`: SHA-256 for each run-package data file, excluding the checksum manifest.

Qwen4 at 128K failed while allocating a 640 MiB CUDA KV-cache buffer. The row remains in `analysis/matrix.csv`; no performance or quality score exists for that condition.
