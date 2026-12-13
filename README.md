# Runes 2.0

Symbolic order emerging from chaos. A standard-library Python terminal artwork using 24 runic glyphs and the original per-symbol coefficients. The coefficients are artistic parameters, not historical interpretations.

## Run

```bash
python3 main.py
python3 main.py --palette frost --stats
python3 main.py --palette ember --seed 2026
python3 main.py --palette druid --repeat --repeat-cycles 2 --cycle-length 200
python3 main.py --width 60 --height 20 --frames 10 --delay 0 --no-color
python3 -m unittest -v
```

Palettes: obsidian, frost, ember, druid, lunar. Space pauses, P switches palette, R resets, Q or Escape exits. Ctrl-C also exits. No root privileges or third-party packages required. Linux terminal with runic glyph support recommended. Dimensions are detected at startup; restart after resizing. For redirected output, use a finite frame count.

## Model

Double-buffered local diffusion, bounded excitation and inhibition, bilinear upstream transport, circular phase averaging, mirrored coupling, stochastic spore injection and rune inheritance. Simulation and rendering random streams are independent. Repeat restores the initial field and RNG state. The default birth and retention thresholds were retuned for the new model. Entropy is normalized rune-frequency Shannon entropy; coherence is the magnitude of the mean phase vector. Neither is a physical measurement.

This is an artistic model, not a physical or historical simulation. Large grids may be CPU intensive. Terminal appearance depends on fonts and color support.

GPL-3.0-only; see LICENSE.
