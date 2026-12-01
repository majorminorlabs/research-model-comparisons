# Third-party materials and attribution

Except where stated below, the benchmark code, original prompts, analysis,
documentation, and result records in this repository are provided under the
MIT License in `LICENSE`.

## Model files

This repository does not include model weights. The tested files are available
from these upstream repositories. Follow the terms shown by each source:

- Inkling 2 Mini, base model: [Thinking Machines](https://huggingface.co/thinkingmachines/Inkling-2-Mini), Apache-2.0.
- Inkling Q4_K_M: [bartowski](https://huggingface.co/bartowski/Inkling-2-Mini-GGUF), Apache-2.0.
- Inkling IQ3_S: [ISTA-DASLab](https://huggingface.co/ISTA-DASLab/Inkling-2-Mini-GSQ-RCO-GGUF), Apache-2.0.
- Qwen3.6-35B-A3B, base model: [Qwen](https://huggingface.co/Qwen/Qwen3.6-35B-A3B), Apache-2.0.
- Qwen Q4_K_M: [ggml-org](https://huggingface.co/ggml-org/Qwen3.6-35B-A3B-GGUF), Apache-2.0.
- Qwen IQ3_S: [Nace.AI](https://huggingface.co/nace-ai/Qwen3.6-35B-A3B-GGUF), Apache-2.0.

Exact revisions, filenames, sizes, and SHA-256 values are in
`artifacts/huggingface-lock.json`. The Q4_K_M and IQ3_S files are third-party
quantizations; the repository records each quantization source separately.

## 150-item accuracy suite

The frozen sample includes 50 questions from each dataset below. The sampled
records retain the dataset's attribution and license:

- MMLU-Pro, by TIGER-Lab. MIT. [Dataset and license](https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro). Revision: `b189ec765aa7ed75c8acfea42df31fdae71f97be`.
- GSM8K, by OpenAI. MIT. [Dataset and license](https://huggingface.co/datasets/openai/gsm8k). Revision: `740312add88f781978c0658806c59bc2815b9866`.
- AI2 ARC Challenge, by Allen Institute for AI. CC BY-SA 4.0. The sampled ARC records and adaptations remain under that license. [Dataset and license](https://huggingface.co/datasets/allenai/ai2_arc). Revision: `210d026faf9955653af8916fad021475a3f00453`.

Sampling and file hashes are recorded in `benchmarks/data-lock.json` and
`benchmarks/frozen/quality-manifest.json`.

## External runtime

llama.cpp is not vendored. The comparison used the pinned b12833 revision
recorded in `artifacts/huggingface-lock.json`; its source is available under
the [llama.cpp MIT license](https://github.com/ggml-org/llama.cpp/tree/31b1752ed2019a89dc9957d7880f74db9c1384e5/LICENSE).
