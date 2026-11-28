# Inkblot vs Inkling 2 Mini on RTX 3090

Model comparison · study date 2026-11-27 · publication version v1.0.0

| Encoding | Inkling 2 Mini | Inkblot-2-mini | Math, base / Inkblot |
|---|---:|---:|---:|
| Matched llama.cpp Q4_K_M | 87/120 | 90/120 | 60/60 / 59/60 |
| Matched llama.cpp IQ3_S | 81/120 | 81/120 | 60/60 / 60/60 |
| DASLab GSQ-RCO IQ3_S (base only) | 84/120 | — | 60/60 / — |

The suite contains 40 tasks repeated three times. Greedy repetitions are not 120 independent tasks. The elementary synthetic math set is too easy to establish contest-math gains. The DASLab encoding differs from the generic IQ3_S files and does not isolate model weight changes.

DASLab completed a 389,088-token filled prompt plus 32 generated tokens (389,120 total), peaking at 24,076 MiB sampled VRAM. This is a capacity test, not a long-context reasoning benchmark. A two-prompt DSpark check measured 62.5% acceptance and 1.25× median client decode speedup.

- [Site article](ARTICLE.md) · [Canonical site page](https://majorminor.xyz/research/inkblot-vs-inkling2-mini-rtx-3090)
- [Citation](CITATION.bib)
- [Technical report](REPORT.md)
- [Methods and reproduction](METHODS.md)
- [Model provenance and hashes](logs/weights.md)
- [IQ3_S analysis](results/iq3-addition/iq3-analysis.json)
- [Speed medians](results/iq3-addition/iq3-speed-medians.csv)
- [Prompts and scoring](suite/DATA/)
- [Evidence checksums](SHA256SUMS)

## Evidence boundary

The publication includes benchmark outputs, databases, prompts, scorers, measurement JSON, context VRAM samples, benchmark stderr, and model hash records. Weights, cloud administration records, account records, session notes, temporary process files, and copied upstream repositories are excluded. Original measurements and database rows remain unchanged. Absolute `/workspace/study/` references are historical paths inside the benchmark container, not paths on the reader's machine.

Source hash manifests describe the original model artifacts; they are not checksums of this public package. Use `SHA256SUMS` to verify included publication files. Server logs are excluded; DSpark evidence is the retained API responses and reported measurements. The published report preserves the study's stated findings and limitations.

Credits: Thinking Machines, Ex0bit, ISTA-DASLab, llama.cpp, Recursive-Self-Improving-Loopers, and MAJOR//minor's task suite. No Unsloth artifact was tested.
