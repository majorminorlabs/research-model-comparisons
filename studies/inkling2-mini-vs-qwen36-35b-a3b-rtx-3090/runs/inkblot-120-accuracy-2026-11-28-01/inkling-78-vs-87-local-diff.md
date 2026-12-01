# Inkling 78/120 vs 87/120: setup and trial differences

This comparison uses the saved rerun records and the earlier Inkblot study (`inkblot-vs-inkling2-mini-3090`). No new model runs were made.

## Finding

The 9-trial net gap is exactly accounted for by 15 binary outcome flips: 12 earlier passes became failures and 3 earlier failures became passes. All 120 task/repetition keys and schedule seeds match, and no Inkling trial was truncated in either run.

| Category | Earlier 87/120 | New 78/120 | Changed trials |
|---|---:|---:|---|
| Coding | 18/36 | 21/36 | CO02_1, CO02_2, CO02_3: fail → pass |
| Multi-step | 12/18 | 6/18 | MU02_1, MU02_2, MU02_3 and MU03_1, MU03_2, MU03_3: pass → fail |
| Structured data | 15/18 | 15/18 | none |
| Terminal/system | 21/24 | 15/24 | TE07_1, TE07_2, TE07_3 and TE08_1, TE08_2, TE08_3: pass → fail |
| Tool use | 21/24 | 21/24 | none |
| **Total** | **87/120** | **78/120** | **−9 net** |

### What the changed raw outputs show

- **CO02 (three gains):** the earlier answer added `if not xs: raise ValueError(...)` before `return max(xs)`. The restricted-Python AST scorer rejects `raise`, so the answer failed despite the nonempty test cases. The rerun returned only `return max(xs)` and passed. This accounts for all three coding gains.
- **MU02 (three losses):** the earlier trace made the expected four successful calls in order. The rerun added `list_file("archive")`; the simulator rejected the directory-listing request. The model then copied, verified, and deleted the file and returned the correct final JSON. The scorer still rejects the extra invalid action.
- **MU03 (three losses):** the earlier trace called D, B, C, A. In the rerun, the first action attempted `complete_task("A")` before its dependencies. The simulator rejected it. The model then completed D, B, C, A and returned the right final JSON, but the scorer rejects any dependency violation in the trace.
- **TE07 (three losses):** old output `du -h --max-depth=1 .` is on the allowlist. New output `find . -maxdepth 1 -mindepth 1 -exec du -h {} +` is a plausible read-only way to report immediate-child usage, but is not one of the frozen allowlist strings. No command was executed; these three are scorer misses for an unlisted alternative, not truncated or malformed answers.
- **TE08 (three losses):** old output `ss -ltnp` is allowlisted. New output `ss -tnlp` contains the same `ss` flags in a different order and is not listed. The fixed scorer marks it wrong; the command was not executed. These are likely allowlist false negatives for an equivalent spelling.

Each of these five task behaviors repeated identically across its three repetitions in each run. The changed outputs were complete, valid JSON, and had ordinary `stop` finish reasons. The suite's strict scores are faithfully reproduced; the TE07/TE08 results should be described with the allowlist limitation.

## Byte-identity checks

The following files are byte-identical between the earlier study's `suite/` and this run's frozen `suite/`: `DATA/tasks.json`, `DATA/common-config.json`, `DATA/scoring.json`, `schedule-base.json`, `src/__init__.py`, `src/run_v2.py`, `src/tools.py`, and `src/validate.py`. For example, the SHA-256 values are `e25d98078fc7d231aa13466d26c8bb8234911be91b1ff3592f7f7822c49b41e2` for `DATA/tasks.json`, `32a588dedc406bc06912544b538394741577a65de12b41f915b5d1367b6832c0` for `DATA/scoring.json`, and `e33565006dde04986b38a8fc1a64cab9448330c8c458aff78d7cd23a319536ac` for `schedule-base.json`. The unused `schedule-adapter.json` and held-out math file were not part of this base-model comparison.

The schedules share all 120 task IDs, repetitions, and seeds. The per-trial API requests in both raw directories use the same user prompts, no system message, the same tool definitions, and the same request controls: temperature 0, top-p 1, top-k 0, min-p 0, schedule seed plus tool-turn index, max 4,096 tokens for non-tool requests, max 1,024 tokens for each tool turn, and `chat_template_kwargs: {"enable_thinking": true}`. The harness itself is byte-identical. No explicit reasoning-effort value or Jinja override was supplied. The embedded `tokenizer.chat_template` strings extracted from both local GGUFs are also byte-identical (6,868 bytes; SHA-256 `53a9035f3255945704b5857657cfb00c1165090c0641c4f782a0cbf268cc16dc`); both rely on that model template and enable thinking. Neither run set an explicit system prompt.

Raw-capture limitation shared by both runs: the identical harness stores a reference to the mutable conversation `messages` list for each request, then appends later tool turns before writing the trial JSON. Consequently, a tool trial's serialized `request.messages` snapshots can show later conversation messages that were not present in that earlier HTTP request. The HTTP client serializes and sends the body immediately, so this recorder aliasing did not change the actual run or its score; the final transcript, tool responses, and trace are still retained. The per-turn request bodies are not individually faithful snapshots, however. Preserve this as a data-capture caveat and deep-copy request bodies in any future run.

One stale metadata wrinkle: the byte-identical `DATA/common-config.json` says context 16,384, flash attention off, temperature 1/top-p .95/top-k 20. It was not read by the harness. The recorded launch command, actual API request bodies, and server logs are the runtime evidence: those show the values listed above, with the runtime differences below. In particular, do not infer the executed sampling or flash-attention mode from `common-config.json`.

## Model artifact and runtime differences

| Setting | Earlier 87/120 run | New 78/120 run |
|---|---|---|
| GGUF | `base-Q4_K_M.gguf`, 17,478,094,208 bytes | `Inkling-2-Mini-Q4_K_M.gguf`, 18,658,096,192 bytes |
| Artifact source/revision | Locally generated from `thinkingmachines/Inkling-2-Mini` @ `c9d028302cd0f035fdf8e7e91f089a4ce94d2195` | `bartowski/Inkling-2-Mini-GGUF` @ `ad66863fd3b7f3236c0b7a0862412c9e00f78a6e`; source model revision in the lock is the same Thinking Machines commit |
| Quantization recipe | llama.cpp b12810 FP16 conversion then generic `llama-quantize ... Q4_K_M`; no imatrix input shown in the retained command | Bartowski imatrix Q4_K_M file; exact quantizer executable/build is not stated in the local artifact record |
| GGUF SHA-256 | `e5b1fcd398333f533c7ffcb36062d6a77aa52329f45fe317a89839b55aab9416` | `ed38ac618a24ee65142c27073783a80aa3b100546a21212d59690c9081945a9b` |
| llama.cpp | b12810, `ca123ba76311290ec6ab041dd2058fed8d9f03d2` | b12833, `31b1752ed2019a89dc9957d7880f74db9c1384e5` |
| Context / slots | 16,384; server log shows 4 slots | 65,536; explicit one slot |
| Threads | 8 | 32 |
| Batch / microbatch | 2,048 / 512 | 2,048 / 512 |
| KV cache | F16 K/V, explicitly selected | F16 K/V, resolved from defaults in the captured server log |
| Flash attention | auto, explicitly selected in launch script | auto in captured server log (not explicitly set in the command) |
| Prompt cache | Enabled by default; earlier log shows prompt-prefix reuse | Disabled with `--no-cache-prompt`; similarity set to 0 |
| GPU layers | 99 | 99 |

Both files are Q4_K_M derived from the same pinned upstream model revision, but they are **not the same quantized artifact**. The new file is about 1.18 GB larger and uses a different imatrix quantization. The model's embedded chat template is not a difference; its bytes match. The engine commit, configured context, thread count, slots, and prompt-cache settings also differ. Batch sizes, effective F16 KV, effective flash-attention mode, sampling controls, output caps, and suite inputs match.

## Interpretation and runbook caveat

The direct scored-output accounting is clear: two multi-step tasks each added one simulator violation on all three repetitions; two terminal answers fell outside the fixed command allowlist on all three repetitions; the coding task improved on all three repetitions. That produces −12 + 3 = −9. There is no evidence of truncation, invalid JSON, malformed tool arguments, or a changed suite/scorer.

The comparison cannot identify whether the changed generations came from the different quantized GGUF, b12810→b12833, 16K→64K context, or the other server changes; those variables changed together. The 78/120 is a valid result for the exact new artifact/runtime and frozen scorer. It is **not a controlled same-artifact/same-runtime reproduction** of 87/120 and should not be presented as a nine-point model regression. Cite both configured results with this caveat; also explain the TE07/TE08 allowlist limitation if using category scores. No rerun is warranted for this local read-only investigation.

## Evidence paths

- Earlier DB and raw outputs: `the earlier study’s `results/base.sqlite`` and `the earlier study’s `results/base-raw/``.
- Earlier setup and artifact evidence: `the earlier study’s `logs/engine-flags.md``, `logs/weights.md`, `logs/remote/remote/base-server.log`, and `logs/remote/remote/gguf-hashes.sha256`.
- New trial DB, raw outputs, runtime logs, artifact lock, and request captures: `models/inkling-2-mini/` within this run directory.
- The three request examples to inspect side by side are `base_CO02_1.json`, `base_MU02_1.json`, `base_MU03_1.json`, `base_TE07_1.json`, and `base_TE08_1.json` in each run's raw-output directory.
