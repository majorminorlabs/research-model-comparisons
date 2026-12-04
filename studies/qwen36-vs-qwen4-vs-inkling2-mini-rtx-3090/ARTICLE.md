# Qwen3.6 vs Qwen4 vs Inkling 2 Mini on RTX 3090s

*I ran three models at 64K and 128K context, with one 24 GB RTX 3090 per model. At 64K, one model got the most answers right and another decoded a little faster. At 128K, one of them didn't load.*

At 64K context, Qwen4 got the most questions right on my 150-question set: 136 out of 150. Qwen3.6 got 114, but its median decode rate was about 10% higher (125.0 vs 113.5 tok/s). Inkling 2 Mini landed in between on accuracy (123) and was well behind both on speed. Each model ran on its own host, so the speed numbers include host differences as well as model differences. At 128K, Qwen3.6 and Inkling both loaded and ran. Qwen4 didn't. It ran out of GPU memory while allocating its KV cache, so it has no 128K scores at all.

![Overview of vanilla results for all three models at 64K and 128K](/research/model-comparisons/qwen36-vs-qwen4-vs-inkling2-mini-rtx-3090/overview.png)

## What I tested

I tested three models:

- [Qwen3.6-35B-A3B](https://huggingface.co/Qwen/Qwen3.6-35B-A3B), using the [ggml-org GGUF](https://huggingface.co/ggml-org/Qwen3.6-35B-A3B-GGUF)
- [Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B), using the [ggml-org GGUF](https://huggingface.co/ggml-org/Qwen4-35B-A3B-GGUF)
- [Inkling 2 Mini](https://huggingface.co/thinkingmachines/Inkling-2-Mini) from Thinking Machines, using the [bartowski GGUF](https://huggingface.co/bartowski/Inkling-2-Mini-GGUF)

All three were Q4_K_M files. That's a common 4-bit quantization format for llama.cpp. The Q4_K_M files came from different conversion and calibration processes. These results describe the tested GGUF files. The study's artifact lock has the exact revisions, file sizes and hashes.

Each model got its own Secure Cloud RunPod pod with one RTX 3090 (24 GB VRAM), and each card was on a separate host. The runs overlapped in time. The hosts weren't matched. Qwen3.6 and Inkling reported AMD EPYC 7H12 CPUs, Qwen4 reported an EPYC 7763, and reported RAM ranged from 503 GiB to 1.0 TiB. Each pod exposed 32 threads to the run and had the same measured cgroup CPU quota. Beyond that, I didn't control CPU, RAM or storage.

The runtime was [llama.cpp b12969, pinned to commit `74e7f44`](https://github.com/ggml-org/llama.cpp/tree/74e7f44650e264c311e777cd894e24f9847dc050), built with CUDA. Every model used the same server flags: `--n-gpu-layers 99`, 32 inference and batch threads, one parallel slot, prompt caching off, prompt similarity set to zero, and llama.cpp's default KV-cache types and batch sizes. The KV cache is the memory a model uses to hold the conversation so far, and it grows with context length. I did not set flash attention explicitly; llama.cpp used `flash_attn=auto`, and startup logs show flash attention enabled for all loaded rows. The CUDA build targeted `86-real`. I also didn't offload any model layers or experts to the CPU, didn't use speculative decoding, and didn't tune anything per model. A run only counted as loaded if the requested context loaded and every model layer was placed on CUDA.

I tested two context sizes, 65,536 tokens (64K) and 131,072 tokens (128K).

## How the quality requests worked

The quality suite is a fixed set of 150 questions: 50 from MMLU-Pro (broad knowledge across subjects), 50 from GSM8K (grade-school math word problems) and 50 from ARC-Challenge (science reasoning).

Each question went out as a single user message with no system message, through each GGUF's default llama.cpp chat template. I didn't set any thinking-mode override, so each model followed its template's default. Sampling was temperature 0, top_p 1, seed 20261128. Every request had the same 2,048-token `max_tokens` cap, and that cap counts reasoning tokens and visible answer text together. Scoring parsed only the visible answer text.

At every context that loaded, I reran the full 150-question suite and the 13-case tool suite separately. No result was carried over from one context to the other.

## Quality at 64K

Accuracy is the number of correct answers out of all 150 questions. Capped answers remain in the 150-item score. A capped answer could still score as correct if the expected answer made it into the visible text, but none did in these results.

| Model | Tested GGUF | Correct | Accuracy | Wilson 95% interval | Hit output cap |
|---|---|---:|---:|---:|---:|
| Qwen4-35B-A3B | ggml-org Q4_K_M, imatrix calibrated | 136/150 | 90.7% | 84.9–94.4% | 4/150 |
| Inkling 2 Mini | bartowski Q4_K_M, imatrix | 123/150 | 82.0% | 75.1–87.3% | 21/150 |
| Qwen3.6-35B-A3B | ggml-org Q4_K_M, automatic conversion | 114/150 | 76.0% | 68.6–82.1% | 33/150 |

Qwen4 got 22 more answers right than Qwen3.6 (14.7 percentage points) and 13 more than Inkling (8.7 points).

The Wilson interval is a descriptive range for each score on its own. This is one fixed sample of questions, and I didn't run a paired significance test or adjust for multiple comparisons. Treat the intervals as a rough sense of the uncertainty and nothing more.

The cap-hit column matters a lot here. Qwen3.6 ran out of room on 33 questions, more than one in five. Inkling hit the cap 21 times and Qwen4 only 4. I also kept an uncapped-only diagnostic that scores each model only on the answers that finished under the cap:

| Model | Uncapped-only correct | Rate |
|---|---:|---:|
| Qwen3.6-35B-A3B | 114/117 | 97.4% |
| Inkling 2 Mini | 123/129 | 95.3% |
| Qwen4-35B-A3B | 136/146 | 93.2% |

The denominators differ, so each model is being graded on a different subset of questions. The all-case score out of 150 is the primary result.

![Accuracy on the 150-question suite with output-cap hits](/research/model-comparisons/qwen36-vs-qwen4-vs-inkling2-mini-rtx-3090/accuracy-150-suite.png)

## Speed at 64K

For speed, I filled about 90% of the context window with a long prompt and ran it three times for each model and context. All three repeats in a cell used the same prompt. The ranges below show run-to-run variation on that one prompt, not variation across different prompts.

Prefill is how fast the model reads the prompt, and decode is how fast it writes the reply. Time to first token (TTFT) counts any output, including reasoning text the user doesn't see. Speed values are medians of the three repeats. Peak VRAM is the highest reading from `nvidia-smi` samples taken every five seconds, from before server startup until quality, tool and speed work for that model/context row finished.

| Model | Tested GGUF | Prompt tokens | Prefill tok/s | Decode tok/s, median (range) | TTFT | Peak VRAM |
|---|---|---:|---:|---:|---:|---:|
| Qwen3.6-35B-A3B | ggml-org Q4_K_M, automatic conversion | 58,473 | 3,981.5 | 125.0 (124.9–125.1) | 14.91 s | 21,439 MiB |
| Qwen4-35B-A3B | ggml-org Q4_K_M, imatrix calibrated | 58,485 | 3,688.2 | 113.5 (112.1–113.6) | 15.97 s | 22,840 MiB |
| Inkling 2 Mini | bartowski Q4_K_M, imatrix | 58,471 | 1,182.9 | 68.8 (64.9–69.5) | 49.69 s | 20,581 MiB |

Qwen3.6 decoded at a median of 125.0 tok/s, against 113.5 for Qwen4. That's about a 10% gap. Each model was on a different machine with a different CPU and RAM report, though, so some of that gap could be the host. This wasn't a matched-host comparison. Inkling was much slower at both stages, and it took about 50 seconds to start answering a 58K-token prompt.

![Near-capacity decode throughput by model and context](/research/model-comparisons/qwen36-vs-qwen4-vs-inkling2-mini-rtx-3090/decode-throughput.png)

Qwen4 has a quirk worth knowing about. Its Q4_K_M file is 36.0 GB and includes a 20B-parameter n-gram embedding table that llama.cpp maps lazily from disk. The startup log reports mmap loading and CPU-mapped model buffers of 272.81 MiB and 13,428.04 MiB. At 64K, 99 five-second host-memory samples recorded 922.8–940.8 GiB `MemAvailable` and 34.7–43.8 GiB cgroup memory use. Those figures do not isolate which mapped table pages were resident or in page cache. When I say Qwen4 fit at 64K, I mean every model layer was placed on CUDA and the context loaded. The entire file was not in the 24 GB of VRAM. I did not measure storage throughput.

## 128K: two fit, one didn't

| Model | Tested GGUF | Loaded at 128K? | Correct | Decode tok/s, median (range) | TTFT | Peak VRAM |
|---|---|---|---:|---:|---:|---:|
| Qwen3.6-35B-A3B | ggml-org Q4_K_M, automatic conversion | Yes | 114/150 (76.0%) | 104.3 (103.6–104.5) | 39.48 s | 22,783 MiB |
| Inkling 2 Mini | bartowski Q4_K_M, imatrix | Yes | 123/150 (82.0%) | 51.9 (51.2–55.7) | 151.11 s | 22,821 MiB |
| Qwen4-35B-A3B | ggml-org Q4_K_M, imatrix calibrated | **No, KV-cache OOM** | Not scored | Not run | Not run | Not available |

Qwen4 failed when llama.cpp requested a 640 MiB CUDA allocation for the KV cache (`cudaMalloc failed: out of memory`). Two host-memory samples during startup showed 940.8–940.9 GiB `MemAvailable` and 34.76–34.80 GiB cgroup memory use; these do not isolate mapped table-page residency or page-cache behavior. Since Qwen4 never loaded, I could not run its quality, speed or retrieval tests at 128K. Those cells are missing, not zero.

The failure is specific to this file, this runtime, this GPU and these default settings. A lower-precision KV cache or offloading part of the model to system RAM might change the outcome. That would be a separate experiment, and I didn't run it.

Both models that loaded at 128K landed on the same totals they got at 64K, with the same cap-hit counts (33 for Qwen3.6, 21 for Inkling). The 128K results came from separate full runs of the suite. The quality suite measures the same fixed questions at both context settings; it does not measure long-context reasoning.

Speed did drop. With a near-capacity prompt of about 117K tokens, Qwen3.6 went from 125.0 to 104.3 tok/s, and Inkling went from 68.8 to 51.9. Inkling's time to first token grew to about two and a half minutes (151.11 s).

![Context fit and peak GPU memory](/research/model-comparisons/qwen36-vs-qwen4-vs-inkling2-mini-rtx-3090/gpu-memory-fit.png)

## The long-prompt retrieval check

Each near-capacity prompt had an exact code hidden in it, and the model had to return that code. A run counts when the code appears in the final answer. Code appearing only in reasoning does not count.

| Model | Tested GGUF | 64K visible retrieval | 128K visible retrieval |
|---|---|---:|---:|
| Qwen3.6-35B-A3B | ggml-org Q4_K_M, automatic conversion | 0/3 | 3/3 |
| Qwen4-35B-A3B | ggml-org Q4_K_M, imatrix calibrated | 3/3 | Not run |
| Inkling 2 Mini | bartowski Q4_K_M, imatrix | 3/3 | 3/3 |

Qwen3.6 at 64K found the code in all three runs. It wrote the code in its reasoning every time but never put it in the visible final answer, so it scores 0/3 under the rule. At 128K it got 3/3.

All three repeats in a cell reused one prompt and code. A 3/3 result shows repeatability on that lookup. The repeats are not independent samples, and the check does not measure long-context reasoning in general.

## Tool-call format

I also ran 13 deterministic tool-use cases against mock tool definitions. Each case checks whether the model called the right tool name, whether it passed the exact arguments expected, and whether its final answer contained the expected terms.

| Model | Tested GGUF | Exact tool name | Exact arguments | Expected final answer |
|---|---|---:|---:|---:|
| Qwen3.6-35B-A3B | ggml-org Q4_K_M, automatic conversion | 13/13 | 13/13 | 12/13 |
| Qwen4-35B-A3B | ggml-org Q4_K_M, imatrix calibrated | 13/13 | 13/13 | 12/13 |
| Inkling 2 Mini | bartowski Q4_K_M, imatrix | 12/13 | 12/13 | 13/13 |

Qwen3.6 and Inkling were run separately at 64K and 128K, and each got matching counts at both contexts. Qwen4 has 64K results only, since it didn't load at 128K. These checks evaluate parsed output structure. No calls were executed against an external service. The 13 cases provide a small sample.

## Limits

- This is one fixed 150-question sample. It doesn't represent everything people use these models for, and it has no coding questions.
- The 2,048-token cap shapes the scores, especially for Qwen3.6. A different cap would probably give different numbers.
- Speed comes from one llama.cpp build, one set of flags and three same-prompt repeats on one host per model. That can't estimate host-to-host variation, so I wouldn't carry these numbers over to other machines, GPUs, runtimes or settings.

## Sources

- Model cards: [Qwen3.6-35B-A3B](https://huggingface.co/Qwen/Qwen3.6-35B-A3B), [Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B), [Inkling 2 Mini](https://huggingface.co/thinkingmachines/Inkling-2-Mini)
- Tested GGUFs (Q4_K_M): [ggml-org/Qwen3.6-35B-A3B-GGUF](https://huggingface.co/ggml-org/Qwen3.6-35B-A3B-GGUF), [ggml-org/Qwen4-35B-A3B-GGUF](https://huggingface.co/ggml-org/Qwen4-35B-A3B-GGUF), [bartowski/Inkling-2-Mini-GGUF](https://huggingface.co/bartowski/Inkling-2-Mini-GGUF)
- Runtime: [llama.cpp b12969 at commit 74e7f44650e264c311e777cd894e24f9847dc050](https://github.com/ggml-org/llama.cpp/tree/74e7f44650e264c311e777cd894e24f9847dc050), container `runpod/pytorch:1.0.3-cu1281-torch291-ubuntu2404` pinned by digest
- Datasets: TIGER-Lab MMLU-Pro (MIT), OpenAI GSM8K (MIT), AI2 ARC Challenge (CC BY-SA 4.0). The study's data lock records the revisions, the selection seed and the case-file hash.
