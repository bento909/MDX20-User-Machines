#!/usr/bin/env python3
"""Compose a 32x24 mono icon for SYN-GC. Top motif: the same 12-point
EDO lattice as SYN-GP's own icon, but connected through only a
curated subset of positions, in sequence -- an irregular polygon,
the visual counterpart of GC's own "curated step list" design (vs.
GP's regular, complete-table ring). Bottom label 'GC' reuses the
existing G glyph; C is new, matched to the same ~8px block weight as
the rest of the family."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from compose_icons import (
    WIDTH, HEIGHT, GLYPHS, blank_grid, set_pixel, place_label,
    to_rows, render, write_pbm,
)

GLYPHS["C"] = [
    ".#####.",
    "#######",
    "##.....",
    "##.....",
    "##.....",
    "##.....",
    "#######",
    ".#####.",
]


def bres_line(grid, x0, y0, x1, y1):
    """General-case line (Bresenham) -- same primitive as SYN-GP's own
    icon, duplicated locally rather than imported across machine
    folders (diag_line only covers 45-degree/horizontal runs)."""
    dx, dy = abs(x1 - x0), abs(y1 - y0)
    sx = 1 if x1 > x0 else -1
    sy = 1 if y1 > y0 else -1
    x, y = x0, y0
    if dx >= dy:
        err = dx
        for _ in range(dx + 1):
            set_pixel(grid, x, y)
            err -= 2 * dy
            if err < 0:
                y += sy
                err += 2 * dx
            x += sx
    else:
        err = dy
        for _ in range(dy + 1):
            set_pixel(grid, x, y)
            err -= 2 * dx
            if err < 0:
                x += sx
                err += 2 * dy
            y += sy


def lattice_points(n=12, cx=16, cy=6, rx=9, ry=5):
    pts = []
    for i in range(n):
        theta = 2 * math.pi * i / n
        x = round(cx + rx * math.cos(theta))
        y = round(cy + ry * math.sin(theta))
        pts.append((x, y))
    return pts


def lattice_motif(grid, n=12, cx=16, cy=6, rx=9, ry=5, indices=None):
    """A closed polygon through N evenly spaced lattice points,
    squashed vertically to fit the icon's top band. `indices`
    restricts which positions are connected, in sequence -- an
    irregular subset reads as an irregular shape, unlike GP's own
    regular ring."""
    pts = lattice_points(n, cx, cy, rx, ry)
    order = indices if indices is not None else list(range(n))
    for i in range(len(order)):
        x0, y0 = pts[order[i]]
        x1, y1 = pts[order[(i + 1) % len(order)]]
        bres_line(grid, x0, y0, x1, y1)


if __name__ == "__main__":
    g = blank_grid()
    # curated subset: 0 (unison), 3 (minor third), 5 (fourth),
    # 7 (fifth), 9 (sixth) -- connected in sequence, leaves an
    # irregular pentagon vs. GP's own regular 12-gon
    lattice_motif(g, n=12, indices=[0, 3, 5, 7, 9])
    place_label(g, ["G", "C"])
    rows = to_rows(g)
    render(rows, "SYN-GC")
    out = Path(__file__).resolve().parent / "SYNGC_icon.pbm"
    write_pbm(rows, str(out))
    print(f"wrote {out}")
