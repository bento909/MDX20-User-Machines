# SYN-ST — Technical Design

## Current State (read this first; everything below is history/rationale)

**2026-12-10 (later): ARPG removed, WAVE added as a THIRD simultaneous
voice** on top of the existing Shepard shadow — user's own explicit
choice despite this machine already being over MKI budget. Ported
from SYN-RB/SYN-GP's own WAVE addition; `COMPUTE_THETA` was already
generic here (built for the Shepard shadow), so the port was simpler
than feared. New state: `COS_THETA3`/`SIN_THETA3` (Y+27/28),
`OSC3_X`/`OSC3_Y` (Y+29/30); `y_workset_words` 30→31. Blend order:
main+shadow combine first (unchanged), THEN WAVE blends into that
combined result. The old dead `WAVE` slot (Y+7, inherited from pre-
rewrite SYN-RB) was renamed `DEAD` to avoid a name collision with the
new real WAVE at Y+5 (ARPG's old slot) -- `mds_pack.py` enforces a
4-character param-name limit, so the obvious "UNUSED" failed first.
Assembled+rendered clean (zero flat-runs) at WAVE=0/127. Not yet
confirmed by ear, no fresh cycle budget measured for this addition
(already over at 3133 before it; expect it to be worse now).

---

**2026-12-10: `BASE`'s calibration RECALIBRATED for the real 44.1kHz
hardware rate — same fix as `SYN-RB`'s own** (inherited the bug since
this machine forked from SYN-RB before the fix). `BASE_SCALE_M` and
`ARAT_TABLE`'s ms-comments in `SYNST.asm56k` corrected exactly as
SYN-RB's — see `../SYN-RB/DESIGN.md`'s own 2026-12-10 entry for the
full derivation; not repeated here. Not yet re-confirmed by ear.

---

**2026-11-14, LATER THE SAME DAY: the Shepard-tone mechanism is
IMPLEMENTED -- one shadow oscillator, crossfaded in as the main voice
approaches its fold ceiling.** Verified both mathematically (the exact
crossfade-weight formula simulated in Python before being written as
asm, confirmed to never overflow across the whole `CUR_FREQ` range)
and on the real build: `SHADOW_WEIGHT` genuinely rises (observed up to
~0.83) as a hop-chain climbs toward the ceiling, and resets to 0 right
after each fold -- the ladder pattern is real, not a no-op. Full
render sanity checks (flat-runs, large jumps) pass clean both at
default settings and while actively climbing/folding.

**Design actually implemented** (see `SYNST.asm56k`'s own header,
"The Shepard-tone mechanism," for the full derivation):
- Shadow voice frequency = `CUR_FREQ/2` (ONE octave below main, not
  two) -- deliberately matching this file's own inherited fold-by-one-
  octave mechanism exactly, so the shadow is always sitting at exactly
  what the main voice becomes right after a fold.
- `COMPUTE_THETA` was made generic (input/output via scratch Y-memory,
  `THETA_IN`/`THETA_OUT_COS`/`THETA_OUT_SIN`, not hardcoded to the main
  voice) so both voices' coefficients come from ONE shared routine, not
  a duplicated copy -- called via a new `REFRESH_VOICES` wrapper from
  both `TRIG` and `SYNST_HOP_APPLY`.
- `SHADOW_WEIGHT` recomputed at the same cadence (once per hop/TRIG,
  not per sample or per block) -- `diff = CUR_FREQ - THRESH` ($300000),
  scaled by a precomputed reciprocal constant, DELIBERATELY targeting
  ~0.9 rather than exactly 1.0 at the ceiling for overflow safety
  margin (confirmed by sweeping the ENTIRE CUR_FREQ range in Python
  before writing the real shift sequence -- every intermediate step of
  the 4-bit compensating shift stays safely under 1.0 in magnitude
  across the whole range). The negative case (`CUR_FREQ < THRESH`) is
  branched to `SHADOW_WEIGHT=0` BEFORE any multiply/shift, never fed
  into the shift sequence at all.
- Per-sample cost: both voices' coefficients are now reloaded EVERY
  sample inside the loop (not once per block) -- this chip only has 4
  general data registers (x0/x1/y0/y1), not enough to hold both
  voices' state AND coefficients simultaneously, so main's own
  coefficients get reloaded fresh each sample purely to free up x1/y1
  for the shadow's. Costs 2 extra moves/sample; a deliberate, cheap
  tradeoff over needing a register this chip doesn't have.

**CONFIRMED, 2026-12-10: cycle budget EXCEEDED on MKI.** Full exhaustive
`mds-certifier.exe --certify` (via `build.py SYN-ST`, not the quick
check): **MKI=3138, MKII=2751, MKI SRAM=2752** against ceilings of
3073/3000/3073. MKII and MKI SRAM are comfortably under; **MKI is 65
cycles over budget** — exactly the risk this section's own quick-check
(2870, optimistic as predicted from SYN-RB's own precedent) had flagged.
Being over budget is not a hard "won't run" — it means the worst-case
all-16-tracks-simultaneously real-time deadline on MKI is no longer
*guaranteed* met (unlike every other machine in this project, which sits
under budget and so IS guaranteed). The machine itself renders fine (see
the clean render check below); the risk is specifically a real-time
underrun under adversarial worst-case load at 16 tracks on MKI
specifically — lighter real-world use (fewer tracks, less worst-case
parameter combinations) may well be fine in practice. Still worth a real
trim before calling this shippable without caveats. Candidate trims, not
yet attempted: reducing the main voice's per-sample coefficient-reload
cost (see "Design actually implemented" above — 2 extra moves/sample
were a deliberate tradeoff, now the thing to revisit first), or a
cheaper/less-than-full-precision shadow voice.

**Also not yet confirmed by ear** -- verified by raw-sample
measurement and the `SHADOW_WEIGHT` probe above, not yet by an actual
listening pass. Both voices are seeded in phase at `TRIG` (a first-
draft choice flagged in `SYNST.asm56k`'s own `TRIG` comment, not
verified to be the best one).

---

**2026-11-14: forked from `SYN-RB`'s own beta checkpoint, as-is.** At
this point, `SYNST.asm56k`/`SYNST.json` are MECHANICALLY IDENTICAL to
`SYN-RB`'s own `SYNRB.asm56k`/`SYNRB.json` at the moment of the fork
(every `SYNRB`/`SYN-RB` identifier renamed to `SYNST`/`SYN-ST`,
nothing else changed) -- verified by a fresh build from this exact
source (not just copied files): assembles cleanly, packs cleanly, and
a smoke-test render reproduces the same ~632Hz default tone with zero
flat-runs and zero spurious jumps. **The Shepard-tone mechanism itself
is NOT implemented yet** -- this fork is the starting point for that
work, not a finished feature. See `../SYN-RB/DESIGN.md` for the FULL
history of everything this machine inherits (the recursive-oscillator
rewrite, the `BASE` calibration to the geometric centre of human
hearing, every bug found and fixed along the way) -- none of that is
repeated here; this file only tracks what's NEW to `SYN-ST` from this
point forward.

See `BRIEF.md` for the Shepard-tone mechanism's own first-draft plan
(one shadow oscillator 2 octaves away, crossfaded in as the main voice
approaches its fold ceiling) and the cost estimate worked through with
the user before this fork (~545 cycles/block per shadow voice, against
a measured baseline of MKI 1469/3073 -- comfortable headroom for at
least one shadow voice, likely both directions).

## Why a fork, not a reopened old attempt

Shepard tones were tried directly inside `SYN-RB` once (2026-11-12/13)
on the OLD table-based oscillator and reverted after real listening
failures ("robotic death," "grinding noise with bleeps") plus a real
locked-index bug (see `SYN-RB/DESIGN.md` §3a for the full post-mortem
-- worth reading before touching the shadow-oscillator's own state
design here, since at least one of those old bugs is a trap this
fresh attempt could still fall into if an oscillator's phase/index is
ever DERIVED from another's instead of independently advanced). The
user's own read, confirmed directly: that failure mode was tied to the
old oscillator's own real problems, not something fundamental about
Shepard tones on this hardware -- now that the oscillator underneath
is a mathematically exact recursive rotation (no table, no
aliasing, confirmed clean by ear), this is worth a genuinely fresh
attempt rather than continuing to treat the old result as final.

## What's still open (nothing below is implemented yet)

- The shadow oscillator's own persistent state (`OSC2_X`/`OSC2_Y`) and
  coefficient pair (`COS_THETA2`/`SIN_THETA2`) need new Y-memory
  offsets -- `y_workset_words` (currently 20, inherited from SYN-RB)
  will need increasing; check the real packer/certifier accept a
  larger workspace without issue before assuming it's a free change.
- The crossfade weight derivation (how close `CUR_FREQ` is to the
  ceiling, turned into a smooth 0..1 gain pair for main/shadow) is not
  designed in detail yet -- `SYNST_HOP_APPLY`'s existing ceiling check
  (inherited from `SYNRB_HOP_APPLY`) already computes a related
  quantity (the pre-shift half-scale product vs. the ceiling
  threshold) that may be reusable directly, or may need its own
  separate, smoother computation -- not yet decided.
- Whether to cover ONE direction (ceiling only, matching the inherited
  fold-up-only design since the floor-fold was removed from SYN-RB per
  "allow subsonic") or BOTH directions (`+/- 2 octaves`, as originally
  asked) -- the user's own cost question covered both; which to build
  first is still open.
- Real cycle measurement once ANY of this is implemented -- the
  ~2550 MKI estimate in `BRIEF.md` is a back-of-envelope number from
  before any code exists, not a measured one.
