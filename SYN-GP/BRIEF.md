# SYN-GP ("Group") — Design Brief

## The idea

A fork of `SYN-RB`, replacing its hand-curated RAT1/RAT2 just-intonation
fraction tables with a genuine **closed multiplicative group modulo the
octave**. Instead of multiplying the current note by one of 13/7 curated
"nice" fractions each hop, `SYN-GP` multiplies by a fixed number of steps
of an **equal division of the octave (EDO)** — so every reachable pitch
is provably a member of one well-defined, finite, closed set, no matter
how long the bounce chain runs.

This grew directly out of a conversation about SYN-RB's own math: the
user correctly pointed out that RAT1/RAT2's curated fractions do NOT
actually form a closed group (products of two table entries land outside
the table), and asked for a dial that controls the size of a *genuinely*
closed group. The mathematical answer: true closure under multiplication
mod-octave requires the generator to be a rational power of 2 (an EDO
step, `2^(1/N)`) — any real JI ratio (3/2, 5/4, …) has an irrational
log₂ and generates an infinite, never-repeating subgroup instead. So
`SYN-GP` trades JI exoticism for genuine, dial-controllable closure.

## The knobs

| Knob | What it controls |
|---|---|
| **BASE** | Starting frequency every trig. Unchanged from SYN-RB. |
| **GRP** | Which curated EDO (N) generates the group: 4, 5, 7, 8, 10, 12, 19, 31 — an 8-entry curated list, not a continuous/linear N. 12 is standard Western tuning; 19/31 are historically significant near-JI equal temperaments; the smaller ones (4/5/7/8/10) are deliberately sparser/more alien. |
| **STP1** | How many steps of GRP's generator a hop applies: a DIRECT signed integer, -16..+15, read straight off the dial (no curation) — every EDO step is equally "nice" by construction, unlike JI fractions, so there's nothing to curate. |
| **STP2** | Same as STP1, the other candidate. |
| **PROB** | Bipolar: which step count each hop uses (STP1 or STP2) — same RVRS-style pick as SYN-RB. |
| **ARPG** | Per-hop volume decay. Unchanged from SYN-RB. |
| **ARAT** | Hop period. Unchanged from SYN-RB. |
| **ENVC** | Per-hop envelope character. Unchanged from SYN-RB. |

## What's genuinely different from SYN-RB, mechanically

- Each hop multiplies `CUR_FREQ` by `g^k` (g = 2^(1/N), k = the chosen
  STP's step count), not a single table-fetched ratio — applied via a
  loop of up to 16 individual multiplies (hops are rare events, not
  per-sample, so this is cheap).
- The ceiling-fold (SYN-RB's existing overflow-safe octave-fold) runs
  **once per step inside that loop**, not once per hop — a single EDO
  step can be small, but 16 of them compounded can cross several
  octaves (e.g. N=4, k=16 is exactly `2^4` = 16×).
- Going down (negative k) has **no floor-fold at all**, same explicit
  "allow subsonic" decision SYN-RB already made — a down-chain can
  shrink `CUR_FREQ` indefinitely.

## Status

**EXPLORATORY — not yet certified or hardware-tested.** Built
2026-12-10 specifically to audition in `mds-harness`, per direct user
request ("don't bother to certify them yet, I will run them in the
harness"). Verified by direct render+measurement (not yet by ear):
climbing with STP1=+15 steps of a 12-EDO semitone produces the expected
~2.38× frequency jump per hop (632→~1520→~3570Hz); STP1=-16 descends as
expected, eventually hitting the oscillator's own known low-frequency
quantization floor (an accepted SYN-RB tradeoff, not a new bug — see
DESIGN.md).

Sibling: `SYN-GC` (same engine, differs only in how STP1/STP2 derive
their step count — a curated list instead of direct arithmetic) — built
as a deliberate A/B pair to compare by ear.
