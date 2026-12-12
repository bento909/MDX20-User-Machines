# SYN-GC — Technical Design

## Current State (read this first)

**2026-12-10 (later): ARPG removed, WAVE added — identical to SYN-GP's
own addition** (same day). See `../SYN-GP/DESIGN.md`'s own entry; this
machine's only difference from SYN-GP is still just STP1/STP2's
derivation, unaffected by this change.

---

**2026-12-10: forked from SYN-GP, differing only in STP1/STP2's
derivation.** See `../SYN-GP/DESIGN.md` for everything shared (the
oscillator, GRP's power-of-two index shortcut, why the UP loop is
software not a hardware `do`, cycle-budget status) — not repeated here.

`STP1`/`STP2` now use the exact two-step lookup RAT1/RAT2 used to use
before SYN-RB's own recursive-oscillator rewrite: raw dial value
(recovered via `>>17 + 64`) → `STP_IDX_TABLE[raw]` (128 entries,
mechanically generated as `idx = raw*13/128`, confirmed landing raw=64
exactly on index 6 of 13, the unison/k=0 entry) → `STP_TABLE[idx]` (the
actual signed step count, stored as 24-bit two's complement: e.g. -12
is `$FFFFF4`).

**Verified by direct render + measurement**: `STP1=127` → index 12 →
k=+12 → one full octave per hop. Two hops measured via zero-crossing
period: 70→~35→~17.5 samples, i.e. exactly halving twice — `2^(12/12)
= 2.0` to the precision this measurement can resolve.

## Curated step list, and why these 13

`-12, -7, -5, -3, -2, -1, 0, 1, 2, 3, 5, 7, 12` — octave (±12),
fifth-like (±7), third-like (±3/±5), second-like (±1/±2), unison (0).
Deliberately skips ±4, ±6, ±8 through ±11: not every integer step is
included, same "curated, not mechanically generated" philosophy
RAT1/RAT2 originally applied to JI fractions, just applied to step
*counts* here instead. First-pass choice, not validated by ear —
exactly the same caveat RAT1/RAT2's own original entries carried.

## Still open

Same open items as `SYN-GP` (not confirmed by ear, GRP index-boundary
mapping unverified beyond one data point, STP magnitude vs. GRP's N
relationship, no cycle budget measured) — plus, specific to this
machine: whether these particular 13 step values are the right curated
set, or whether a different spread (e.g. finer around unison, coarser
at the extremes) would feel better once there's real listening to go
on.
