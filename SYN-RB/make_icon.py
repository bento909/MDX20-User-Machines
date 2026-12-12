#!/usr/bin/env python3
"""Compose a 32x24 mono icon for SYN-RB. Top motif: two concentric
orbit rings (the recursive-rotation oscillator at the engine's core)
plus a radius tick on the outer ring -- the inner ring is WAVE's own
second rotation at a harmonic ratio, blended Lissajous-style into the
outer one. Bottom label 'RB' reuses the existing B glyph; R is new,
matched to the same ~8px block weight as the rest of the family."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from compose_icons import (
    WIDTH, HEIGHT, GLYPHS, blank_grid, stamp, set_pixel, place_label,
    diag_line, to_rows, render, write_pbm,
)

GLYPHS["R"] = [
    "#######.",
    "########",
    "##....##",
    "########",
    "#######.",
    "##..##..",
    "##...##.",
    "##....##",
]


def diamond(grid, cx, cy, r):
    """A diamond ring -- equal dx/dy legs throughout, same proven shape
    already used by loop_motif/reel_motif/SYN-PX's own pulse mark."""
    diag_line(grid, cx - r, cy, cx, cy - r)
    diag_line(grid, cx, cy - r, cx + r, cy)
    diag_line(grid, cx + r, cy, cx, cy + r)
    diag_line(grid, cx, cy + r, cx - r, cy)


def orbit_motif(grid):
    """Outer orbit ring (the main rotation) + a smaller offset inner
    ring (WAVE's harmonic second rotation) + a radius tick on the
    outer ring reading as the rotating phase vector."""
    diamond(grid, 16, 7, 7)
    diamond(grid, 18, 6, 3)
    diag_line(grid, 16, 7, 20, 3)
    set_pixel(grid, 16, 7)


if __name__ == "__main__":
    g = blank_grid()
    orbit_motif(g)
    place_label(g, ["R", "B"])
    rows = to_rows(g)
    render(rows, "SYN-RB")
    out = Path(__file__).resolve().parent / "SYNRB_icon.pbm"
    write_pbm(rows, str(out))
    print(f"wrote {out}")
