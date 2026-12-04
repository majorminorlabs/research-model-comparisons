# MAJOR//minor model comparisons

Independent comparisons of model behavior, quantization, speed, and resource fit. Each study retains its own protocol, results, and limitations; results from different protocols are not a pooled leaderboard.

| Study | Hardware | Main finding |
|---|---|---|
| [Qwen3.6 vs Qwen4 vs Inkling 2 Mini](studies/qwen36-vs-qwen4-vs-inkling2-mini-rtx-3090/) | RTX 3090 24GB | At 64K, ggml-org Qwen4 Q4_K_M led the fixed accuracy suite at 136/150; ggml-org Qwen3.6 Q4_K_M had a higher median decode rate in its separate-host run. Qwen4 did not fit at 128K. |
| [Inkling 2 Mini vs Qwen3.6-35B-A3B](studies/inkling2-mini-vs-qwen36-35b-a3b-rtx-3090/) | RTX 3090 24GB | Qwen decoded 1.8–2.0× faster; Inkling scored 11 more of 150 at each tested accuracy configuration. All eight rows fit, including IQ3_S at 256K. |
| [Inkblot vs Inkling 2 Mini](studies/inkblot-vs-inkling2-mini-rtx-3090/) | RTX 3090 24GB | Matched IQ3_S: 81/120 each. Q4_K_M: base 87/120, Inkblot 90/120. |

## Organization

Use `studies/<models-and-hardware>/` for each comparison. Keep follow-up runs and corrections within the owning study. Each study includes a report, methods, machine-readable results, prompts/scorers, provenance, and an evidence checksum manifest. Add a row here and an entry in `comparisons.json` when publishing a new study. Version releases when published evidence changes.

This repository follows the account's [research repository conventions](https://github.com/majorminorlabs/.github). Hardware deployment recipes remain in their separate repositories.

Model weights are not distributed here. Model and upstream code rights remain with their respective owners; see study provenance and credits.
