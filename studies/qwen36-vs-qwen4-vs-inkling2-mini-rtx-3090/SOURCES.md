# Sources and artifact provenance

## Base model cards

- [Qwen3.6-35B-A3B](https://huggingface.co/Qwen/Qwen3.6-35B-A3B)
- [Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B)
- [Inkling 2 Mini](https://huggingface.co/thinkingmachines/Inkling-2-Mini)

## Tested GGUF artifacts

- [ggml-org Qwen3.6 GGUF](https://huggingface.co/ggml-org/Qwen3.6-35B-A3B-GGUF), Q4_K_M
- [ggml-org Qwen4 GGUF](https://huggingface.co/ggml-org/Qwen4-35B-A3B-GGUF), Q4_K_M
- [bartowski Inkling GGUF](https://huggingface.co/bartowski/Inkling-2-Mini-GGUF), Q4_K_M

Exact revisions, file paths, sizes, SHA-256 values and quantization provenance are in [`artifacts/huggingface-lock.json`](artifacts/huggingface-lock.json). The quantization labels match; calibration and conversion processes are publisher-specific.

## Runtime

- [llama.cpp pinned revision](https://github.com/ggml-org/llama.cpp/tree/74e7f44650e264c311e777cd894e24f9847dc050), b12969.
- Container image: `runpod/pytorch:1.0.3-cu1281-torch291-ubuntu2404`, pinned by digest in the artifact lock.
- Hardware: one Secure Cloud NVIDIA RTX 3090 with 24 GB VRAM per model arm.

## Evaluation datasets

Dataset revisions, sample method and licenses are recorded in [`benchmarks/data-lock.json`](benchmarks/data-lock.json): TIGER-Lab MMLU-Pro (MIT), OpenAI GSM8K (MIT), and AI2 ARC Challenge (CC BY-SA 4.0).
