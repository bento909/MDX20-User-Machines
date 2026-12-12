# SYN-GP — Technical Design

## Current State (read this first)

**2026-12-10 (later): ARPG removed, WAVE added in its freed slot.**
Ported byte-for-byte from SYN-RB's own WAVE addition (same day) — a
second rotation at a harmonic ratio (2..9), blended in Lissajous-style
— reading WAVE from Y+5 (ARPG's old slot, since Y+7 is already GRP
here). ARPG's own GAIN_RUN compounding decay removed entirely (user:
redundant with the Machinedrum's own per-track AHD envelope).
Assembled+rendered clean (zero flat-runs) at WAVE=0/127. Not yet
confirmed by ear, no cycle budget measured (same caveats as SYN-RB's
own WAVE).

---

**2026-12-10: first implementation, forked from SYN-RB wholesale.**
Oscillator (recursive coupled-form rotation), BASE calibration (centre
632.46Hz at the real 44.1kHz rate), PROB's bipolar pick, ARPG's gain
decay, ARAT's hop-period table, ENVC's envelope — all inherited
unchanged. The only new mechanism is the hop-apply step itself: see
`SYNGP.asm56k`'s own header and `SYNGP_STEP_COMMON`'s comments for the
full derivation (GRP's curated-EDO table, STP1/STP2's direct bipolar
integer step, the per-step ceiling-fold loop, the no-floor down loop).

**Verified by direct render + measurement** (not yet by ear):
- `BASE=64, GRP=88 (N=12), STP1=127 (k=+15), PROB=0 (forces STP1),
  ARAT=127 (fastest hop)`: period measured via zero-crossings dropped
  70→~29→~12.5 samples over 2 hops — ratio ≈2.41-2.38×/hop, matching
  `2^(15/12) ≈ 2.378` almost exactly.
- Same but `STP1=0` (k=-16): period climbed 70→82→175→176→230→473+ over
  several hops, confirming the DOWN direction works and has no floor —
  consistent with SYN-RB's own already-accepted "allow subsonic,
  shrink indefinitely" decision. At very low frequency this render
  showed small runs (4 identical consecutive samples) — a known
  consequence of the recursive oscillator's own Q23 resolution at very
  low rotation angles, not something new introduced here; SYN-RB's own
  design already accepted unbounded downward shrinkage knowing this
  mechanism exists.
- `STP1=127` on `SYN-GC` (the curated-list sibling, same GRP=N=12):
  period dropped 70→~35→~17.5 — exactly halving twice, matching the
  curated `k=+12` entry (one full octave, `2^(12/12)=2.0` exactly).

**Not yet determined**: the exact raw-dial-value-to-GRP-index mapping
was estimated (not derived from the packer's own source), then
confirmed empirically by the N=12 measurement above landing cleanly on
clean semitone/octave math at `GRP=88`. Worth a more systematic sweep
across all 8 GRP positions before trusting the exact boundaries, if the
`GRP_IDX`-free `>>20` shortcut's assumed linear raw-to-Q23 mapping ever
seems off for a specific dial position.

## Why no GRP_IDX_TABLE

GRP has exactly 8 entries, a power of two — same shortcut `ARAT_TABLE`
already uses (`>>20` lands directly on index 0-7 from the unipolar_q23
stored value, no need to spread 128 raw values across a non-power-of-
two count the way RAT1 (13) / RAT2 (7) / STP_TABLE (13, on SYN-GC) all
need their own 128-entry `IDX_TABLE`).

## Why the UP loop is software, not a hardware `do`

The UP-direction step loop needs a conditional branch (the ceiling-fold
check) inside its body. This project has a hard, previously-learned
rule: never put `Jcc`/`JMP`/`JSET`/`JCLR`/`JSR` inside a hardware `do`
loop — it caused a real Machinedrum unit freeze on `NFX-B2`. The DOWN
loop has no such branch (no fold needed at all going down) and could
safely have used a hardware `do`, but was kept as the same software-loop
shape anyway, for one proven pattern rather than mixing styles.

## Cycle budget

**Not measured.** Built with `--draft` (no `--certify`) per explicit
user request — this is exploratory, auditioned in `mds-harness` only.
Expect it to be somewhat more expensive than SYN-RB per *hop* (up to 16
extra multiply+fold iterations instead of SYN-RB's single multiply),
but hops are rare (once per `ARAT` period, not per-sample) so the
*per-sample* RENDER cost — what the real cycle ceiling actually
measures — should be close to SYN-RB's own 1738/1421/1426
(MKI/MKII/MKI-SRAM). Needs a real `build.py SYN-GP` (full `--certify`)
before this is more than a guess.

## Still open

- Not confirmed by ear yet.
- The GRP raw→index boundary mapping (see above).
- Whether 16 is the right `STP1`/`STP2` max-step magnitude, or whether
  it should scale with `GRP`'s chosen N (currently fixed regardless of
  N, so a small N like 4 can reach a full 4 octaves in one hop while a
  large N like 31 only reaches about half an octave).
- No cycle budget measured at all.
- Machine name/short_label (`GP`) not finalised.
