# SYN-GC ("Group, Curated") — Design Brief

## The idea

A sibling of `SYN-GP`, differing in exactly one mechanism: `STP1`/`STP2`
pick from a **curated list of 13 step counts** instead of `SYN-GP`'s
direct bipolar-integer arithmetic. See `SYN-GP/BRIEF.md` for the full
group-theory rationale (GRP, the closed EDO group, why this exists at
all) — not repeated here.

This exists as a deliberate **A/B comparison pair**: when discussing
how `STP1`/`STP2` should map the dial to a step count, two reasonable
options came up — direct bipolar arithmetic (every EDO step is equally
"nice" by construction, so no curation is needed) versus a curated list
of deliberately melodic-sounding step sizes (matching this project's
own established curation philosophy, e.g. RAT1/RAT2's old JI fractions,
or ARAT's block-period table). Rather than resolve that by reasoning
alone, both got built so they can be compared directly by ear.

## The one real difference

| | SYN-GP | SYN-GC |
|---|---|---|
| STP1/STP2 range | every integer -16..+15 | 13 curated values: -12,-7,-5,-3,-2,-1,0,1,2,3,5,7,12 |
| Lookup | direct arithmetic (one shift) | table + 128-entry IDX_TABLE (same scheme RAT1/RAT2 used to use) |
| Musical shape | linear, exhaustive | octave/fifth/third/second-shaped, deliberately skips "boring" intervals like ±4, ±6, ±8-11 |

Everything else — GRP's 8 curated EDOs, the oscillator, the
per-step ceiling-fold loop, the no-floor down loop, BASE/PROB/ARPG/
ARAT/ENVC — is byte-for-byte identical to `SYN-GP`.

## Status

**EXPLORATORY — not yet certified or hardware-tested.** Built
2026-12-10 alongside SYN-GP, same "don't certify yet, audition in the
harness" scope. Verified by direct measurement: `STP1=127` (the curated
`+12` entry, i.e. a full octave of whatever EDO `GRP` selects) produced
exactly two period-halvings over two hops at `GRP`'s N=12 setting —
`2^(12/12) = 2.0` exactly, as expected.
