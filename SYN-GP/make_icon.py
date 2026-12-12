#!/usr/bin/env python3
"""Compose a 32x24 mono icon for SYN-GP. Top motif: a closed 12-gon
(every equal division of the octave connected in sequence, N=12 shown
as the family's own default) -- a regular, unbroken ring, echoing
GP's own "nothing curated, every step equally nice" design (a
COMPLETE 32-entry lookup table, see memory). Bottom label 'GP' reuses
the existing G and P glyphs unchanged."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from compose_icons import (
    WIDTH, HEIGHT, GLYPHS, blank_grid, set_pixel, place_label,
    to_rows, render, write_pbm,
)


def bres_line(grid, x0, y0, x1, y1):
    """General-case line (Bresenham) -- diag_line only covers 45-degree
    and horizontal runs, which isn't enough to connect arbitrary EDO
    lattice points into a closed polygon."""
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
    """A closed polygon through N evenly spaced points (an EDO
    lattice), squashed vertically to fit the icon's top band.
    `indices`, if given, restricts which of the N positions are
    actually connected, in sequence -- GC's own curated-subset motif
    reuses this with a sparse, non-regular list, reading as an
    irregular shape instead of GP's own regular ring."""
    pts = lattice_points(n, cx, cy, rx, ry)
    order = indices if indices is not None else list(range(n))
    for i in range(len(order)):
        x0, y0 = pts[order[i]]
        x1, y1 = pts[order[(i + 1) % len(order)]]
        bres_line(grid, x0, y0, x1, y1)


if __name__ == "__main__":
    g = blank_grid()
    lattice_motif(g, n=12)
    place_label(g, ["G", "P"])
    rows = to_rows(g)
    render(rows, "SYN-GP")
    out = Path(__file__).resolve().parent / "SYNGP_icon.pbm"
    write_pbm(rows, str(out))
    print(f"wrote {out}")
