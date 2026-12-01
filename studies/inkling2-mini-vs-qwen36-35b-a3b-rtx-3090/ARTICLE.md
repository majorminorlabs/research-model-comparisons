# Inkling 2 Mini vs Qwen3.6-35B-A3B on one RTX 3090

On one NVIDIA RTX 3090 24 GB, Qwen3.6-35B-A3B decoded 1.8 to 2.0 times faster in all four tested configurations. Inkling 2 Mini scored 11 more correct answers on each primary 150-question condition and six more on the separate 120-trial suite. On the 150-question suite, uncapped-only scores were close, while Qwen hit the shared output cap more often.

## Setup

Each model ran on its own RunPod Secure Cloud pod with one RTX 3090 24 GB. We used no Community Cloud instances and no other GPUs. Inference used [llama.cpp b12833](https://github.com/ggml-org/llama.cpp/tree/b12833), commit `31b1752ed2019a89dc9957d7880f74db9c1384e5`, which includes the Inkling fix from PR #33186. Speculative decoding was off, and the study had no Strata arm.

We tested four configurations per model:

- Q4_K_M at 64K context
- Q4_K_M at 128K context
- IQ3_S at 128K context
- IQ3_S at 256K context

The weights come from the official base checkpoints: [Inkling 2 Mini](https://huggingface.co/thinkingmachines/Inkling-2-Mini) from Thinking Machines and [Qwen3.6-35B-A3B](https://huggingface.co/Qwen/Qwen3.6-35B-A3B) from Qwen. The GGUF files we tested are third-party quantizations:

| Model | Q4_K_M | IQ3_S |
|---|---|---|
| Inkling 2 Mini | [bartowski](https://huggingface.co/bartowski/Inkling-2-Mini-GGUF) | [ISTA-DASLab, GSQ-RCO](https://huggingface.co/ISTA-DASLab/Inkling-2-Mini-GSQ-RCO-GGUF) |
| Qwen3.6-35B-A3B | [ggml-org](https://huggingface.co/ggml-org/Qwen3.6-35B-A3B-GGUF) | [Nace, imatrix](https://huggingface.co/nace-ai/Qwen3.6-35B-A3B-GGUF) |

The two IQ3_S files were made with different methods, so they are not a matched quantization recipe. Any IQ3_S comparison reflects these specific files as well as the underlying models. The [research package](https://github.com/majorminorlabs/research-model-comparisons/tree/main/studies/inkling2-mini-vs-qwen36-35b-a3b-rtx-3090) includes `artifacts/huggingface-lock.json` with the exact GGUF identities and pins. The procedure is in the [runbook](https://github.com/majorminorlabs/research-model-comparisons/blob/main/studies/inkling2-mini-vs-qwen36-35b-a3b-rtx-3090/RUNBOOK.md).

## Memory fit

All eight configurations loaded, including both models at IQ3_S/256K. Every eligible model layer and expert ran on CUDA, with no CPU layer or expert offload. Peak VRAM stayed below 24,576 MiB in every configuration. Inkling IQ3_S keeps a BF16 token embedding in host memory for its standard lookup path. That embedding is a lookup table, not offloaded layers or experts.

![Peak VRAM across all eight tested configurations](/research/model-comparisons/inkling2-mini-vs-qwen36-35b-a3b-rtx-3090/gpu-memory-fit.svg)

## Speed near full context

We ran three repeats per configuration, with prompts sized close to the context limit: about 58.5K tokens at 64K, 117.5K at 128K, and 235.4K at 256K. Each value below is the median of those three runs. Prompt rate measures how fast the model processes the input. Decode rate measures how fast it generates output after that. Both are in tokens per second.

| Quant | Context | Inkling prompt | Inkling decode | Qwen prompt | Qwen decode |
|---|---:|---:|---:|---:|---:|
| Q4_K_M | 64K | 1,214.7 | 62.18 | 3,966.1 | 123.99 |
| Q4_K_M | 128K | 841.8 | 51.89 | 3,013.8 | 104.19 |
| IQ3_S | 128K | 844.7 | 56.93 | 2,787.1 | 102.07 |
| IQ3_S | 256K | 521.9 | 41.28 | 1,921.4 | 77.29 |

![Near-capacity decode speed on one RTX 3090](/research/model-comparisons/inkling2-mini-vs-qwen36-35b-a3b-rtx-3090/decode-throughput.svg)

Qwen was faster at both stages in every configuration. Its prompt processing ran 3.3 to 3.7 times faster than Inkling's, and its decode ran 1.8 to 2.0 times faster. At IQ3_S/256K, Qwen still decoded at 77.29 tokens per second, compared with 41.28 for Inkling. At 128K, Inkling decoded faster with its IQ3_S file than with its Q4_K_M file (56.93 vs 51.89). Qwen's two 128K decode rates were close (102.07 and 104.19).

The speed runs also checked retrieval: did the model return an exact code from the prompt in its visible answer? Exact retrieval was 3/3 for each model in every configuration except Qwen Q4_K_M/64K. There, Qwen's visible answers did not contain the code in any of the three runs. The code did appear in Qwen's reasoning output all three times. Because the check only counts the final visible answer, that configuration scores 0/3.

## 150-question accuracy suite

This fixed question set has 50 MMLU-Pro, 50 GSM8K, and 50 ARC-Challenge questions. The main configurations for this suite were Q4_K_M/64K and IQ3_S/128K. The 2,048-token answer cap applied equally to both models. The main score is the all-case score, which counts all 150 questions, including answers that hit the cap. Wilson 95% intervals were 76.6–88.4% for Inkling and 68.6–82.1% for Qwen at Q4_K_M; at IQ3_S they were 73.6–86.2% and 65.7–79.8%, respectively. The intervals overlap; no significance test was run.

| Model/configuration | Correct (all cases) | Cap hits | Uncapped accuracy | Tool name · arguments · final answer |
|---|---:|---:|---:|---|
| Inkling Q4_K_M/64K | 125/150 (83.3%) | 20 | 125/130 (96.2%) | 13/13 · 13/13 · 13/13 |
| Qwen Q4_K_M/64K | 114/150 (76.0%) | 33 | 114/117 (97.4%) | 13/13 · 13/13 · 12/13 |
| Inkling IQ3_S/128K | 121/150 (80.7%) | 23 | 121/127 (95.3%) | 13/13 · 13/13 · 13/13 |
| Qwen IQ3_S/128K | 110/150 (73.3%) | 35 | 109/115 (94.8%) | 13/13 · 13/13 · 12/13 |

![Accuracy, cap hits, and tool checks on the 150-question suite](/research/model-comparisons/inkling2-mini-vs-qwen36-35b-a3b-rtx-3090/accuracy-150-suite.svg)

Inkling answered 11 more questions correctly at both quantizations: 125 vs 114 at Q4_K_M/64K and 121 vs 110 at IQ3_S/128K. Qwen hit the 2,048-token cap more often, 33 and 35 times compared with Inkling's 20 and 23.

Uncapped accuracy counts only answers that finished under the cap. By that measure the models are close: 96.2% vs 97.4% at Q4_K_M and 95.3% vs 94.8% at IQ3_S. This number is diagnostic only. Each model's uncapped subset has a different size and contains different questions, so it does not replace the all-case score. One capped Qwen IQ3_S answer was scored correct. That is why its all-case count (110) is one higher than its uncapped count (109).

Tool checks covered name selection and arguments, then scored the final answer too. Tool names and arguments were correct in 13 of 13 checks for both models in both configurations. For the final answer, Inkling scored 13/13 in both configurations and Qwen scored 12/13 in both. A correctly parsed tool call does not guarantee that the tool runs correctly or that the final answer is right.

## Separate 120-trial task suite

This is a different evaluation from the 150-question suite. It has 40 tasks, unchanged from earlier runs, each repeated three times. The tasks cover coding, multi-step work, structured data, terminal and system tasks, and tool use. The 120 scores are three repeats of 40 tasks, not 120 unique tasks. It ran only at Q4_K_M/64K with greedy decoding. Non-tool responses were capped at 4,096 tokens and each tool turn at 1,024 tokens.

| Category | Inkling | Qwen |
|---|---:|---:|
| Coding | 21/36 | 21/36 |
| Multi-step | 6/18 | 0/18 |
| Structured data | 15/18 | 12/18 |
| Terminal/system | 15/24 | 21/24 |
| Tool use | 21/24 | 18/24 |
| Overall | 78/120 (65.0%) | 72/120 (60.0%) |

![Category scores on the separate 120-trial suite](/research/model-comparisons/inkling2-mini-vs-qwen36-35b-a3b-rtx-3090/accuracy-120-suite.svg)

Coding scores tied. Inkling led on multi-step work (6/18 to 0/18), structured-data tasks (15/18 to 12/18), and tool-use tasks (21/24 to 18/24). Qwen led on terminal/system tasks, 21/24 to 15/24.

Inkling hit no caps in this suite. Qwen hit the cap in at least one turn in 15 trials, and 12 of those were capped final responses. Excluding all 15 trials gives Qwen 72/105 (68.6%). Excluding only the 12 capped final responses gives 72/108 (66.7%). These are diagnostic subsets. Qwen's score for the full suite remains 72/120.

All 111 Inkling calls and 87 Qwen calls passed the suite’s JSON and schema checks. Simulator execution varied: 72/111 Inkling calls (64.9%) and 33/87 Qwen calls (37.9%) succeeded.

### The earlier 87/120 Inkling result

An earlier Inkling run on this 120-trial suite scored 87/120. It used a locally quantized GGUF, llama.cpp b12810, and a 16K context; the rerun used the bartowski imatrix Q4_K_M file, b12833, and a 64K context. Trial-level changes account for the net nine-point difference: two multi-step tasks added an invalid simulator action, two terminal answers used plausible commands outside the fixed allowlist, and one coding answer passed in the rerun after the earlier `raise` statement was rejected by the scorer. Each behavior repeated on all three task repetitions. Because artifact and runtime changed together, the scores do not isolate a cause and are not evidence of a model regression. The item-level comparison is in [the trial-difference note](https://github.com/majorminorlabs/research-model-comparisons/blob/main/studies/inkling2-mini-vs-qwen36-35b-a3b-rtx-3090/runs/inkblot-120-accuracy-2026-11-28-01/inkling-78-vs-87-local-diff.md).

## Which model suits a 24 GB RTX 3090?

For these files and llama.cpp b12833, Qwen is the speed choice; Inkling scored higher on the two all-case accuracy results. All eight rows fit without CPU layer or expert offload, including IQ3_S at 256K. The 150-question results favor Inkling under the shared 2,048-token cap, while uncapped-only scores were within 1.2 percentage points. The separate 120-trial suite also gave Inkling the higher all-case score, though Qwen's score without any capped turns was 68.6%. These results are specific to the tested RTX 3090 and pinned GGUF/runtime setup; results on other hardware remain unknown.
