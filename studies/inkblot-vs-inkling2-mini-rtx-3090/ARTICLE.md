# Inkblot vs Inkling 2 Mini on RTX 3090: Q4_K_M and IQ3_S compared

On a 120-trial agentic suite and a synthetic algebra holdout, Inkblot-2-mini scored 90 vs 87 at Q4_K_M and tied the base at 81 at IQ3_S. The evidence does not support a general gain.

## Findings first

I compared Ex0bit's Inkblot-2-mini with the model it is built from, Thinking Machines' Inkling 2 Mini, on one RTX 3090 24GB. Both models were converted and quantized the same way with the same pinned llama.cpp build, and both ran with identical runtime settings. Within those conditions:

- **Q4_K_M:** Inkblot scored 90/120 on a 40-task agentic coding and tool-use suite run three times, against 87/120 for the base. On a 60-item synthetic algebra holdout, the base scored 60/60 and Inkblot 59/60.
- **IQ3_S (generic llama.cpp recipe):** Inkblot and the base both scored 81/120 on the suite and 60/60 on the algebra set.
- **IQ3_S (ISTA-DASLab GSQ-RCO, base model only):** 84/120 on the suite and 60/60 on algebra. This file uses a different quantization method, so this is an encoding comparison of the base model, rather than evidence about Inkblot weight changes.
- **Speed:** at Q4_K_M, Inkblot was about 0.5–1.5% slower than the base. At generic IQ3_S, the two were within about 1%.

I ran no statistical significance test; statistical superiority is not established. Taken together, the results do not support a general Inkblot gain on this suite or this math set. They also do not replicate the evaluations Ex0bit reported, for reasons explained below.

## What was claimed

The Inkblot-2-mini model card and the Recursive-Self-Improving-Loopers repository report DeepScaleR-Test (n=64) rising from 50.0% for the base to 68.8% after three generations and 70.3% after four. They report LiveCodeBench v6 (n=32) at 34.4% to 40.6%, along with GSM8K test (n=128) and a 2025–2026 Olympiad set (n=64). The authors describe generating and self-checking candidate solutions. The identity, size, item IDs, and split rules of the "blind math" set they mention are not disclosed. The repository's training code expects local `data/train_math.jsonl` and `data/gate_math.jsonl` files, but those files, their problem IDs, and a source inventory are absent from the public checkout. The original X post returned HTTP 403 when I tried to read it, so I took the claims from the public card and repository.

## Methods

**Weights.** I used Inkling 2 Mini at revision `c9d028302cd0f035fdf8e7e91f089a4ce94d2195` and Inkblot-2-mini at revision `fb0b924f46a74331e34ce4f4288177f9dc0383c8`. Each was converted to FP16 GGUF and then quantized with the same llama.cpp converter and quantizer. The Q4_K_M files are each about 17.48 GB, and each quantizer reported fallback quantization for 24 of 704 tensors. For IQ3_S, both models were quantized with the same llama.cpp `IQ3_S` command, which reported 3.8657 bpw; the same 24 tensors, all down-expert tensors, fell back to `IQ4_NL`. The ISTA-DASLab file is a non-uniform, per-tensor gradient-searched GSQ-RCO IQ3_S encoding of the base model that reports 3.4375 bpw. Inkblot did not receive GSQ-RCO in this study. Byte counts, SHA-256 hashes, and conversion commands are in [logs/weights.md](https://github.com/majorminorlabs/research-model-comparisons/blob/main/studies/inkblot-vs-inkling2-mini-rtx-3090/logs/weights.md).

**Engine and settings.** llama.cpp tag b12810 (commit `ca123ba76311290ec6ab041dd2058fed8d9f03d2`), which includes PR #33073 (Inkling-2-Mini DFlash2) and PR #33060 (fused CUDA Inkling 2 kernels), built for compute capability 8.6. Quality runs used 99 GPU layers, a 16,384-token context, batch 2,048, microbatch 512, F16 K/V cache, flash attention on auto, and 8 threads. Quality runs used greedy decoding.

**Suite.** The MAJOR//minor agentic suite has 40 tasks across coding, multi-step, structured data, terminal/system, and tool use. Each task ran three times, for 120 trials per arm, and was scored by a fixed scorer. Three repeats of 40 tasks are not 120 independent tasks. Under greedy decoding the repeats of a task are strongly correlated, and a 3-trial difference is the size of one task flipping in all three repeats.

**Held-out math.** Post-release Parametric Algebra 60 is a locally generated set of 30 linear-equation and 30 quadratic-root-sum problems, created after the base model, Inkblot, and the pinned loop-repository revision were published. I searched the public loop repository's code, tests, docs, and results and found none of these problem IDs. That shows the set is disjoint from the disclosed loop. It does not rule out pretraining exposure to generic algebra patterns. Each item got one greedy answer, scored by exact match after normalizing integers and fractions. Prompts and keys are in [suite/heldout_math.jsonl](https://github.com/majorminorlabs/research-model-comparisons/blob/main/studies/inkblot-vs-inkling2-mini-rtx-3090/suite/heldout_math.jsonl).

**Speed.** Each figure is the median of three separate llama-bench runs: 512-token prefill and 128-token decode, at context depth 0 and 8,192.

## Q4_K_M results

| Category | Inkling 2 Mini | Inkblot-2-mini |
|---|---:|---:|
| Coding | 18/36 | 21/36 |
| Multi-step | 12/18 | 12/18 |
| Structured data | 15/18 | 12/18 |
| Terminal/system | 21/24 | 24/24 |
| Tool use | 21/24 | 21/24 |
| **Overall** | **87/120 (72.5%)** | **90/120 (75.0%)** |

Inkblot went from 0/3 to 3/3 on CO02 (maximum integer in a nonempty list) and TE06 (recursive search for a literal `ERROR`). It went from 3/3 to 0/3 on ST06 (quantity × unit price per product). All 240 trials completed, none were truncated by context, and a repeated-span scan found no output loops.

On algebra, the base scored 60/60 and Inkblot 59/60. Inkblot's miss was a blank output on QUAD23.

| Depth | Metric | Inkling 2 Mini | Inkblot-2-mini |
|---|---|---:|---:|
| 0 | Prefill | 2,455.3 tok/s | 2,443.0 tok/s |
| 0 | Decode | 92.5 tok/s | 91.7 tok/s |
| 8,192 | Prefill | 1,732.8 tok/s | 1,707.0 tok/s |
| 8,192 | Decode | 86.2 tok/s | 84.9 tok/s |

One base prefill replicate at depth 0 was an outlier (394.6 tok/s). The median is reported, and all raw runs are retained under [logs/remote/](https://github.com/majorminorlabs/research-model-comparisons/tree/main/studies/inkblot-vs-inkling2-mini-rtx-3090/logs/remote).

## IQ3_S results

| Category | DASLab IQ3_S base | llama.cpp IQ3_S base | llama.cpp IQ3_S Inkblot |
|---|---:|---:|---:|
| Coding | 21/36 | 21/36 | 21/36 |
| Multi-step | 9/18 | 6/18 | 12/18 |
| Structured data | 15/18 | 15/18 | 12/18 |
| Terminal/system | 18/24 | 18/24 | 18/24 |
| Tool use | 21/24 | 21/24 | 18/24 |
| **Overall** | **84/120** | **81/120** | **81/120** |
| Held-out math | 60/60 | 60/60 | 60/60 |

In the matched generic pair, Inkblot gained six multi-step trials and lost three structured-data trials and three tool-use trials, for a net of zero. The only clean weight comparison at IQ3_S is therefore a tie. The DASLab file scored three trials above the generic IQ3_S base and three below the Q4_K_M base. Because only the base model was tested with GSQ-RCO, that result says something about the quantization method and nothing about Inkblot. No IQ3_S trial was length-truncated, and no repeated-span loops were found.

Median decode at depth 0 was 99.5 tok/s for DASLab, 95.1 tok/s for the generic base, and 94.8 tok/s for generic Inkblot. At depth 8,192, generic Inkblot was 1.0% faster on prefill and 0.4% slower on decode than the generic base. Medians are in [iq3-speed-medians.csv](https://github.com/majorminorlabs/research-model-comparisons/blob/main/studies/inkblot-vs-inkling2-mini-rtx-3090/results/iq3-addition/iq3-speed-medians.csv).

## Filled context and a draft-model check

With F16 K/V, the DASLab file produced 32 tokens after a 389,088-token filled prompt, peaking at 24,076 MiB. At 393,184 prompt tokens it ran out of memory. The generic IQ3_S files, which are larger, failed to allocate KV cache at the 389,088-token prompt and succeeded at 131,040 prompt tokens plus 32 output tokens. These runs show that generation succeeded after a filled prompt. They do not show long-context reasoning or retrieval quality.

I also ran a two-prompt check with a DSpark Q8_0 draft model on the DASLab base. The server accepted 248 of 397 draft tokens (62.5%), and median client decode rose from 84.7 to 105.7 tok/s on two responses capped at 192 tokens. Two prompts are too few to support any general speedup claim.

## Caveats

- The algebra set is synthetic and elementary. Every arm scored 59 or 60 out of 60, so it sits at a ceiling and cannot separate the models. It is not Ex0bit's blind-math set, and it is not a contest benchmark. I did not replicate any contest benchmark cleanly.
- I did not run LiveCodeBench v6. Its release spans May 2023–April 2025, the base card gives no training cutoff, and the n=32 item IDs and verifier revision are undisclosed. With that information missing, I could not set up a contamination-controlled window. This was a provenance limitation, not a hardware one.
- All suite differences are a few task-level flips under greedy decoding, on one GPU and one engine build, with no significance test.

Per-trial outputs, databases, and raw responses are in [results/](https://github.com/majorminorlabs/research-model-comparisons/tree/main/studies/inkblot-vs-inkling2-mini-rtx-3090/results). The full study is at [the study repository](https://github.com/majorminorlabs/research-model-comparisons/tree/main/studies/inkblot-vs-inkling2-mini-rtx-3090).

## Credits and sources

- Thinking Machines for [Inkling 2 Mini](https://huggingface.co/thinkingmachines/Inkling-2-Mini)
- Ex0bit for [Inkblot-2-mini](https://huggingface.co/Ex0bit/Inkblot-2-mini) and the [original post](https://x.com/Ex0byt/status/2126127328921034777) (not readable during this study)
- The [Recursive-Self-Improving-Loopers](https://github.com/eelbaz/Recursive-Self-Improving-Loopers) project
- ISTA-DASLab (Institute of Science and Technology Austria) for [GSQ-RCO GGUF](https://huggingface.co/ISTA-DASLab/Inkling-2-Mini-GSQ-RCO-GGUF)
- [llama.cpp b12810](https://github.com/ggml-org/llama.cpp/tree/b12810), including [PR #33073](https://github.com/ggml-org/llama.cpp/pull/33073) and [PR #33060](https://github.com/ggml-org/llama.cpp/pull/33060)
- [LiveCodeBench](https://github.com/LiveCodeBench/LiveCodeBench), referenced but not run
- MAJOR//minor for the 120-trial agentic coding and tool-use suite

No Unsloth artifacts were used.
