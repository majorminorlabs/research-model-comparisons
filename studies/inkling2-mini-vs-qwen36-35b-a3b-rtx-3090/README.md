# Inkling 2 Mini vs. Qwen3.6-35B-A3B

We compared Inkling 2 Mini and Qwen3.6-35B-A3B using pinned GGUF files on separate RunPod Secure Cloud RTX 3090s. All eight model, quantization, and context rows loaded without CPU layer or expert offload.

## Results and data

- [Runbook and benchmark findings](RUNBOOK.md)
- [Article](ARTICLE.md)
- [Release checks for contributors](CONTRIBUTING.md)
- [License](LICENSE) and [third-party notices](NOTICE.md)
- [Filterable CSV/JSON analysis](runs/inkling-qwen-2026-11-28-03/analysis/)
- [Complete per-model run records, raw traces, logs, telemetry, and checksums](runs/inkling-qwen-2026-11-28-03/)
- [Large raw server logs](runs/large-server-logs.tar.gz) with a SHA-256 sidecar.
- [Exact Hugging Face artifact lock](artifacts/huggingface-lock.json)
- [Evidence figures and figure data](assets/)

The SVG figures are rendered from the retained speed, memory, accuracy, and trial summaries. Regenerate them from this directory with `python3 scripts/make_article_graphics.py`; it uses only the Python standard library.

The public tree contains the prompts, outputs, trial records, runtime configuration, telemetry, and checksums needed to reproduce and inspect the runs. Five server logs exceed Git's per-file limit, so they are in a compressed archive. From this study directory, verify and restore them with:

```sh
(cd runs && shasum -a 256 -c large-server-logs.tar.gz.sha256)
tar -xzf runs/large-server-logs.tar.gz -C .
shasum -a 256 -c SHA256SUMS
```

The original pod snapshots and acquisition records remain in the local evidence copy. The public release omits pod identity metadata and duplicate pod snapshots. The reproduction commands use the sanitized, versioned files included here.

The tested matrix was Q4_K_M at 64K and 128K, and IQ3_S at 128K and 256K. All eight rows loaded with every model layer on the GPU and no CPU layer/expert offload. Each row includes speed runs; accuracy and tool-call suites were run at Q4_K_M/64K and IQ3_S/128K.

Accuracy uses a shared 2,048-token output cap. Some answers hit the cap, especially Qwen's reasoning-heavy outputs. Those cases count as incorrect in the all-case score; uncapped-only accuracy is also reported for interpretation. See the runbook for the full caveat and numerical results.

The separate 120-trial Inkblot accuracy rerun uses the original 120-trial suite and scorer at Q4_K_M/64K, with 4,096-token non-tool and 1,024-token tool-turn caps. It is stored in `runs/inkblot-120-accuracy-2026-11-28-01/` and is not combined with the 150-item suite. The runbook reports scores, cap hits, category breakdowns, tool-call parsing, and the comparison caveat against the earlier Inkling 87/120 study.

To reproduce the run, follow [RUNBOOK.md](RUNBOOK.md), install the pinned tools, fetch and verify artifacts with `python3 scripts/fetch_artifacts.py`, and provision one Secure Cloud RTX 3090 for each model. The public files include the completed measurements. Original pod snapshots and failed-attempt records remain in the local evidence copy.
