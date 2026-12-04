# Publication figures

Figures use the warm-paper palette from MAJOR//MINOR CUDA Recipes (`#e7dfcc` paper, `#0a0a08` ink, muted grid, rust and blue accents). `figure-data.json` contains the plotted measurements and the publisher-specific Q4_K_M provenance for each artifact. Regenerate SVG and PNG outputs with:

```sh
python3 -m pip install -r requirements-graphics.txt
python3 scripts/render_figures.py
```

The overview is the primary site image. Supporting figures show near-capacity decode rate, context fit/peak VRAM and quality/cap hits. Reported values remain in the evidence tables with their recorded precision; labels are rounded for readability.
