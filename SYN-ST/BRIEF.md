# SYN-ST (working name) — Design Brief

## Where this starts

`SYN-ST` is a fork of `SYN-RB`'s own beta checkpoint (2026-11-14) --
same compounding-ratio bounce-arp synth voice, same `BASE`/`RAT1`/
`RAT2`/`PROB`/`ARPG`/`ARAT`/`ENVC` mechanics, same recursive (coupled-
form rotation) oscillator. See `../SYN-RB/BRIEF.md` and
`../SYN-RB/DESIGN.md` for the full derivation of all of that -- it is
not re-explained here. This brief covers only what's NEW: the
Shepard-tone mechanism this fork exists to add.

## Why this is its own machine, not a SYN-RB feature

Shepard tones were tried directly inside `SYN-RB` once already
(2026-11-12/13) and reverted -- repeated listening tests described it
as "robotic death" and "grinding noise with bleeps," on top of a real
locked-index bug. The user's own read on why, confirmed directly: that
failure rode on the OLD table-based (32-entry wavetable + linear
interpolation) oscillator, which had its own real correctness and
quality problems independent of Shepard tones specifically. Now that
`SYN-RB` has been rebuilt around a recursive, mathematically exact
sine oscillator (confirmed clean and audible across its whole range,
2026-11-14), revisiting Shepard tones on THIS foundation is expected
to avoid the old failure mode entirely -- hence a fresh fork rather
than reopening the old, abandoned attempt.

## The idea in one sentence

An "infinite ladder" of octave-spaced tones: as the voice's pitch
climbs or falls and approaches the point where it would otherwise fold
an octave (SYN-RB's own existing ceiling-fold mechanism, inherited
here unchanged), a second "shadow" oscillator -- already sitting
exactly where the fold is about to land -- crossfades in as the main
voice crossfades out, so the fold itself becomes inaudible and the
ear perceives pitch climbing (or falling) forever.

## Mechanism (first-draft plan, not yet implemented)

- **One shadow oscillator**, not a whole independent "ladder" of
  voices: it's always exactly 2 octaves away from the main oscillator
  (`CUR_FREQ * 4` or `CUR_FREQ / 4`, whichever direction the main
  voice is currently folding toward), recomputed via the SAME
  `COMPUTE_THETA` subroutine SYN-RB already has, whenever `CUR_FREQ`
  changes (TRIG, or a hop). No new table, no new subroutine needed for
  the frequency side of this -- just one more call to existing code
  with a scaled `CUR_FREQ`.
- **Crossfade weight** derived from how close `CUR_FREQ` is to the
  fold ceiling (SYN-RB's own `SYNRB_HOP_APPLY` -- here, `SYNST_
  HOP_APPLY` -- already computes exactly this proximity as part of its
  existing ceiling check) -- main voice's gain falls, shadow's gain
  rises, as that proximity increases, swapping roles cleanly at the
  moment of an actual fold (shadow becomes the new main).
- **Cost estimate** (worked through with the user before this fork):
  one shadow voice is another full rotation (~13 instructions: 2
  loads, 4 mpy, sub, add, 2 stores) plus a crossfade-weight multiply
  and an accumulate, ~16-17 instructions/sample, ~545 cycles/block.
  SYN-RB's own measured baseline (quick-check, not full certify):
  **MKI 1469 / MKII 1241 / MKI SRAM 1246** against ceilings of
  3073/3000/3073 -- comfortably under 50%, with the recursive
  oscillator rewrite having made this machine substantially CHEAPER
  than its own table-based predecessor was. One shadow voice (covering
  one direction) fits easily; a SECOND shadow voice (covering the
  other direction, `+/- 2 octaves` as originally asked) roughly
  doubles that added cost -- estimated ~2550 MKI total, still with
  real margin, but worth measuring for real once built rather than
  trusting the estimate alone (quick-check has historically read
  optimistic vs. the full exhaustive certifier elsewhere in this
  project).
- **Open question, not yet settled**: does the shadow oscillator need
  its OWN persistent quadrature state (`OSC2_X`/`OSC2_Y`), or can it
  share phase information with the main voice given the exact 4x
  frequency relationship? SYN-RB's own history (§3a in its DESIGN.md)
  already found that "derive one voice's index from another's" is a
  real bug trap (locked-index bug, "grinding" sound) -- the safe
  default, per that lesson, is an independently-advancing, fully
  separate quadrature state for the shadow voice, not a derived one.
  Revisit only with direct evidence a derived approach is both correct
  and meaningfully cheaper.
