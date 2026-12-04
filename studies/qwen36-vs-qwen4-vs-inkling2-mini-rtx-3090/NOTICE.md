# Attribution and licensing

This study does not distribute model weights. The tested artifacts and upstream models remain subject to their source repositories' terms. Exact identities are pinned in `artifacts/huggingface-lock.json`.

The frozen 150-question benchmark sample includes adapted source material: 50 MMLU-Pro questions by TIGER-Lab (MIT; [dataset card](https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro)), 50 GSM8K questions by OpenAI (MIT), and 50 ARC-Challenge questions by the Allen Institute for AI (CC BY-SA 4.0). The ARC-derived questions and adaptations are shared under CC BY-SA 4.0 with attribution to [AI2 ARC](https://huggingface.co/datasets/allenai/ai2_arc), revision `210d026faf9955653af8916fad021475a3f00453`. Dataset revisions, file hash and sampling procedures are in `benchmarks/data-lock.json` and `benchmarks/frozen/quality-manifest.json`.

The benchmark case files retain dataset source identifiers. The study's original research notes, plots and analysis code are provided under the MIT License. That license does not apply to ARC-derived content, model-generated responses or other upstream materials. Model-generated responses are included as study evidence; this repository does not grant a separate license to those responses, and any applicable model or upstream terms still apply. The model outputs and measurements are not model weights.
