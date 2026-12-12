#!/usr/bin/env python3
"""Compose a 32x24 mono icon for SYN-ST. Top motif: an ascending
staircase (tread + riser, 45-degree-free rectilinear steps) --
Shepard-tone perpetual-rise illusion, the machine's own shadow-voice
character. Bottom label 'ST' reuses the existing S and T glyphs
unchanged."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from compose_icons import (
    WIDTH, HEIGHT, GLYPHS, blank_grid, set_pixel, place_label,
    to_rows, render, write_pbm,
)


def stair_motif(grid):
    """An ascending staircase: each step is a horizontal tread
    followed by a vertical riser up to the next tread -- reads
    clearly as 'perpetually rising' at this resolution, echoing the
    Shepard-tone shadow voice's own endless fold-and-rise."""
    steps = [(3, 10), (9, 8), (15, 6), (21, 4), (27, 2)]
    for i in range(len(steps) - 1):
        x0, y0 = steps[i]
        x1, y1 = steps[i + 1]
        for x in range(x0, x1 + 1):
            set_pixel(grid, x, y0)
        for y in range(y1, y0 + 1):
            set_pixel(grid, x1, y)


if __name__ == "__main__":
    g = blank_grid()
    stair_motif(g)
    place_label(g, ["S", "T"])
    rows = to_rows(g)
    render(rows, "SYN-ST")
    out = Path(__file__).resolve().parent / "SYNST_icon.pbm"
    write_pbm(rows, str(out))
    print(f"wrote {out}")
