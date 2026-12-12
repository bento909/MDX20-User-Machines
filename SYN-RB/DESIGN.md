# SYN-RB — Technical Design

**STATUS: BETA, frozen at 2026-11-14.** This machine stays as the
stable, non-Shepard bounce-arp voice from this point forward.
Shepard-tone development has moved to a fresh fork, `../SYN-ST/`
(forked from this exact checkpoint) -- see `SYN-ST/DESIGN.md` for why
a fork rather than reopening SYN-RB's own old, reverted Shepard
attempt (§3a below). Bug fixes affecting the shared, inherited
mechanics (the bounce-chain, the oscillator core, `BASE`'s
calibration) should still be considered for backport to `SYN-ST` if
found later -- check there too, don't assume a fix here is automatically
mirrored.

## Current State (read this first; everything below is history/rationale)

**2026-12-10: WAVE un-shelved -- a second rotation, Lissajous-style
loops, blended in via the dial.** Per direct user request ("can we
introduce progressive ellipticalness / loops to the circle, as WAVE
values increase"): a circle traced at constant angular rate and read
out as one coordinate is always a pure sine regardless of how it's
squashed into an ellipse (amplitude-only, no new harmonics) -- the
mathematically correct way to get genuine loops is a Lissajous figure,
a SECOND rotation at a harmonic ratio of the main frequency, blended
into the output. WAVE now does two things from one dial value: its top
3 bits (`>>20`, same power-of-two shortcut `ARAT_TABLE` uses) pick a
harmonic ratio 2..9 from a new 8-entry `WAVE_TABLE`; the full raw value
(`>>1`, capped at ~0.5) sets how strongly that second voice is blended
in. Reuses SYN-ST's already-proven dual-oscillator architecture
wholesale (generic `COMPUTE_THETA`, a second `OSC2_X/OSC2_Y` rotation,
both voices' coefficients reloaded every SAMPLE inside the per-sample
loop since this chip's 4 data registers can't hold both voices' state
AND coefficients at once) -- not re-derived from scratch. The one truly
new piece: deriving the shadow's own frequency needs a fold-RECOVERY
cascade (up to 4 conditional doublings, stopping early the moment
further doubling would breach the same ceiling `SYNRB_HOP_APPLY`
already respects), since a ratio up to 9x can push well past what a
single fold-check (sufficient for RAT1/RAT2's <2x ratios) could handle.

**Debugged and verified by direct measurement, 2026-12-10**: an initial
listen at `WAVE=127` produced what LOOKED like chaotic noise in a raw
sample dump -- turned out to be a genuine Lissajous waveform (632Hz
fundamental blended 50/50 with a real ~5675Hz shadow voice), not a bug
at all; confirmed by hand-computing the rotation matrix step-by-step
and matching it exactly against the dumped samples, and separately by
directly dumping `THETA_IN`/`COS_THETA2` and confirming both held the
mathematically correct values (0.129 cycles/sample and cos(0.808rad)
respectively -- exactly the intended "ratio=9, no folding needed at
this CUR_FREQ" result). The earlier read was a visual misjudgement of
a legitimate complex waveform, not a corruption -- worth remembering
before assuming "looks chaotic" means "is broken" on future multi-
oscillator work. Both oscillators individually confirmed smooth via
temporary debug taps (since removed); `WAVE=0/40/127` all render with
zero flat-runs across a 400-block sweep.

**Not yet confirmed by ear.** **Cycle budget NOT measured** -- built
with `--draft`, no `--certify` run yet. SYN-ST's own real measurement
for an architecturally identical addition (one extra per-sample
rotation + per-sample coefficient reload) raised ITS OWN MKI by ~1395
cycles, enough to push it over the 3073 ceiling -- the same order-of-
magnitude increase should be expected here. SYN-RB's own pre-WAVE
budget (1738/1421/1426) has roughly 1335 cycles of MKI headroom before
3073 -- close enough to SYN-ST's own overage that this could land
either side of the budget; needs a real `--certify` run to know, not
a guess.

---

**2026-12-10: `BASE`'s calibration RECALIBRATED for the real 44.1kHz
hardware rate.** `GOTCHAS.md` ("Pitch calibration — the real formula,
and the real sample rate") confirmed this project's long-standing
~32kHz assumption was wrong — the real MDS spec states the hardware's
actual rate is 44.1kHz. `BASE_SCALE_M` (`SYNRB.asm56k`) was scaled by
32000/44100 to hit the exact same absolute Hz targets (raw=0 → ~34Hz,
raw=64 → 632.46Hz, the geometric centre of human hearing, raw=127 →
~11.25kHz) on the real, faster clock — `CUR_FREQ` is cycles/sample, so
a faster real clock needs a smaller cycles/sample value for the same
real-world Hz. `ARAT_TABLE`'s own comments were also corrected to the
real ms-per-block figures (~11.6ms–~1486ms, not the ~16ms–~2048ms that
assumed 32kHz) — the table's block counts themselves are unchanged,
only the real-world ms each one corresponds to. Same recalibration
applied to `SYN-ST` (inherits this constant). Not yet re-confirmed by
ear at the new calibration — verified only by the same direct-
calculation method used throughout this machine's history.

---

**2026-11-14, THE SAME DAY AGAIN: the oscillator itself was REPLACED
entirely** -- a user question ("can't the waves be represented with
maths rather than samples?") turned out to have a genuinely better
answer than "no." The 32-entry wavetable + linear interpolation
oscillator is GONE, replaced by a recursive (coupled-form) rotation --
see this file's own header comment in `SYNRB.asm56k` ("The oscillator:
recursive rotation, not a wavetable") for the full technical derivation.
Short version: each sample, a quadrature state pair (`OSC_X`,`OSC_Y`)
rotates by a fixed angle (`COS_THETA`,`SIN_THETA`, recomputed once per
hop, not per sample) -- a mathematically exact sine, no table, no
aliasing ceiling. This directly let `BASE` be recalibrated properly:
centre (raw=64) now lands on 632.46Hz, the geometric centre of human
hearing (20Hz-20kHz, by direct user request), with raw=0/127 following
that same curve out to ~34Hz/~11.25kHz (70% of Nyquist at this
project's assumed 32kHz rate) -- the old table's aliasing ceiling had
capped this machine's usable top end at a few kHz at best; that
constraint is gone now.

Two real bugs were found and fixed BEFORE any of this reached real
asm, by simulating the exact planned fixed-point instruction sequence
in Python first (this session's own established practice, applied here
to a bigger change than usual):
1. **Naive linear interpolation between cos/sin table entries cuts the
   chord of the unit circle** -- the interpolated (cos,sin) pair has
   magnitude slightly under 1, and since it's then used as a rotation
   matrix applied 32000 times/second, the tiny error compounds
   exponentially: simulated, this cut amplitude in HALF within 100ms at
   some frequencies, decaying to near-silence within a second. Fixed
   by using the EXACT trig angle-addition identity instead of
   interpolation (the residual angle's own cos/sin via a 2-term Taylor
   series, cheap and accurate enough since it's always tiny) -- keeps
   amplitude stable to within <1% drift over a full second at every
   frequency tested.
2. **Q23 can't represent +1.0 exactly** -- `cos(0)=1.0`, stored via
   plain round-to-nearest, overflows the sign bit and silently becomes
   $800000 = exactly -1.0 on readback. Caught by a test rendering
   34Hz and measuring ~16kHz output -- the oscillator was rotating by
   theta=pi instead of theta=0. Fixed by clamping the table generation
   to $7fffff.

A THIRD real bug was found AFTER the design was implemented in real
asm and render-tested -- the above two were caught by simulation alone,
this one needed an actual render: **seeding the oscillator at literal
full scale ($7fffff) left zero headroom for the rotation's own
arithmetic.** The rotation identity preserves magnitude only in real
numbers; in Q23 fixed point, ordinary per-sample rounding can push the
computed magnitude a few parts-per-million over 1.0 on an unlucky
sample. With zero headroom, that microscopic overshoot wraps the sign
(two's-complement overflow) into a massive, single-sample spike --
found via a direct average-frequency measurement across a `BASE` sweep
that disagreed with target by a few percent at ONE point (`BASE=96`)
while every other point matched to within 0.1Hz; a crude first
measurement technique (reporting just the first zero-crossing period)
made EVERY point in the sweep look slightly off, which was itself a
red herring from the measurement method, not the oscillator -- the
real bug only became visible once that was replaced with an
averaged-frequency measurement and the one genuine remaining outlier
was probed directly (dumping raw `OSC_X`/`OSC_Y` before gain, isolating
the fault to `OSC_Y`'s own `add` step specifically). Fixed by seeding
at $600000 (0.75) instead of $7fffff -- costs nothing audible (GAIN/
ENVELOPE already scale the output downstream regardless) and verified
via a 15-second stress render (far longer than any realistic drum-
voice note) to keep comfortable headroom throughout. Not a hard
guarantee for an arbitrarily long sustained note -- this is headroom,
not true periodic renormalization (which would need a sqrt/reciprocal
this DSP has no cheap way to do) -- fine for any realistic use, flagged
rather than silently assumed bulletproof.

Verified end to end on the real build (not simulation): frequency
accuracy within 0.1Hz of target across the full `BASE` sweep (0 to
127), zero near-clipping samples anywhere in that sweep, zero flat-runs
or spurious jumps, and the ratio-direction behavior (a hop's `RAT1`/
`RAT2` choice genuinely lengthening or shortening the period as
expected) re-confirmed working with the new oscillator, not just the
old one.

**CONFIRMED BY EAR, 2026-11-14** (same day): direct user listening
report after this whole rewrite -- "That's way better!" The recursive
oscillator, the new `BASE` calibration (true audible top end reachable
for the first time), and the ratio-direction/hop-fold behavior are all
now confirmed working by ear, on top of the raw-sample/frequency-sweep
verification above. This oscillator core can be treated as a solid,
listening-confirmed foundation going forward -- the plain-sine voice
itself is done; `WAVE`/wavetable-morphing remains the one still-shelved
feature (see BRIEF.md's own "future sibling idea" and this file's
history for why, and this header's closing note on additive synthesis
as a possible path back in via the SAME recursive-oscillator mechanism,
not a revival of the old table-frame approach).

---

**2026-11-14, LATER THE SAME DAY: a real regression, introduced by bug
#2's own fix below, found via the user listening in Audacity and
measuring the actual frequency (~40Hz, 4 cycles/0.1s) -- "explains why
I can't hear it on laptop speakers!"** Bug #2's fix (giving `TRIG`'s
`CUR_STEP` floor headroom, $0A0000) was verified at the time against
the ratio-DIRECTION bug it was fixing, but never against "does `BASE`
still produce a varying, audible pitch at all" -- a real gap in that
verification pass, not caught until this direct listening report.
Confirmed by calculation: `BASE`'s own natural range (straight
`PITCH_raw * CUR_STEP_MAX`, no floor involved) only ever spans ~1421 to
~470960 across `BASE`'s ENTIRE raw 0-127 -- i.e. EVERY possible `BASE`
setting already sits below the $0A0000 floor introduced for bug #2.
Clamping to that floor didn't just protect the low end as intended, it
flattened `BASE`'s whole range to one single fixed frequency (~39Hz --
exactly what $0A0000 corresponds to): the knob stopped doing anything
at all. (Separately, and not fixed in this pass: the file's own older
comment claiming "chosen so the top of BASE's range lands around
440Hz" was ALREADY untrue even before any of this session's changes --
`BASE`'s natural top, unclamped, is ~28Hz, not 440Hz -- a real,
pre-existing calibration gap, flagged here rather than left unmentioned,
but a separate issue from this regression.)

**Fix**: removed the floor/clamp from `TRIG`'s `CUR_STEP` derivation
entirely, per explicit user direction ("should allow subsonic
frequencies") -- `BASE`'s full natural range, including its very low,
sub-audible bottom end, now comes through unclamped. The floor check
that remains is back to a trivial, structurally-unreachable $000010
guard (kept as cheap defensive insurance, not because it ever actually
fires -- `PITCH_raw`'s own minimum, 1625, times `CUR_STEP_MAX` can
never land below it). **Accepted, explicit trade-off**: bug #2's
ratio-direction issue can still resurface, but only where `BASE`'s own
natural value already sits close to the hop-fold's half-floor
threshold -- which, given this range, means low-to-mid `BASE` settings
specifically, not "every setting" (the original bug) and not "no
setting" (the regression this entry describes). Re-verified with a
longer render (400 blocks, `BASE=78`, `RAT1=20`/ratio 5/6): the
trajectory genuinely descends for the first couple of hops (458920 ->
382433, 27.4Hz -> 22.8Hz) before the fold-up safety net wraps it back
an octave and the descent resumes -- a real sawtooth, not a stuck
one-way climb, and exactly the "bounce forever, never gets stuck"
behavior `BRIEF.md` originally asked for. Do not "fix" this by raising
the floor again -- that is precisely what caused this regression.

**2026-11-14 (same day, before the regression above): THREE real bugs
found and fixed, from a direct user report** ("still crunchy" +
"RAT1/RAT2 were both below 12 o'clock -- pitch should have gone DOWN,
not up") after exporting and listening to a real render. All three
confirmed by direct raw-sample inspection (the
project's own established debugging discipline), not by ear alone --
bug #3 specifically was found only because, after shipping the fix for
bug #1 below, the user reported it was STILL crunchy; a ground-truth
probe (temporarily patching the real code to dump the raw phase index
and the raw table read to the output buffer, bypassing interpolation
and gain entirely) proved both of those were already correct, isolating
the remaining fault to the interpolation math itself:

1. **Within-frame interpolation was completely disabled, project-wide
   root cause: this toolchain's assembler silently drops an unsupported
   parallel register move.** The 5-instruction interpolation idiom's
   4th line, `tfr x0,a a1,x1` (an ALU transfer combined with a parallel
   register-to-register move, meant to stash the just-computed delta
   into `x1` while restoring `a`), is not one of the patterns
   `vendor/assembler/assembly.py`'s own `special()` function patches --
   that function's own comment documents that the underlying `asm56.exe`
   encoder "accepts [simultaneous memory/register moves] while silently
   dropping the second move" for anything it isn't explicitly taught.
   Confirmed directly: a raw 16-bit sample dump at BOTH a low and a high
   `BASE` setting showed long FLAT runs at EXACTLY the wavetable's own
   quantized entry values, jumping straight to the next entry with zero
   intermediate values -- a true zero-order-hold reconstruction of a
   32-entry table, not the smooth interpolated sine the code intended.
   That is textbook harmonic aliasing/distortion -- i.e. "crunchy" --
   and explains the symptom at every pitch tested, not just low ones.
   **Fixed** by splitting the combined line into two explicit sequential
   instructions (`move a1,x1` / `tfr x0,a`) so the delta actually lands
   in `x1` before `a` is overwritten. Verified by re-rendering: samples
   now ramp smoothly between table entries (confirmed constant per-
   sample deltas within each entry-to-entry span) instead of holding
   flat. **If any other machine in this project uses this same "sub/
   tfr/mac" idiom with a combined parallel-move `tfr` line, it has this
   exact bug too and is worth auditing** -- this generalizes beyond
   SYN-RB, same class of finding as this file's own Sec 0 (branches
   needing relocations).
2. **`TRIG`'s `CUR_STEP` floor was so low it let the fold-up safety net
   override the hop's own ratio direction.** The floor check (added
   2026-11-12 as bug #10a) used `$000010` -- a value only large enough
   to guard against literal zero, not against landing below the range
   `SYNRB_HOP_APPLY`'s fold logic actually assumes (`$050000`, see that
   code's own "half of the $050000 floor" comment). Confirmed by
   calculation against `MdsTransform.cpp`'s real `pitch` transform
   (case 4: an exponential 1625..538240 range, NOT a plain 0..`$7fffff`
   Q23 fraction as this file's own Sec 3 already flagged as unconfirmed):
   at `BASE`'s default raw=38, `CUR_STEP` landed around `$019E00` --
   comfortably past the old tiny floor, but well under the `$028000`
   half-scale threshold the first hop's fold check compares against. So
   the very FIRST hop folded UP (quadrupled) regardless of whether the
   chosen ratio was meant to go up or down, for most of `BASE`'s
   practical range -- exactly the reported symptom. **First fix attempt
   (raising the floor to exactly `$050000`, matching the hard floor)
   turned out to only move the bug, not remove it**: starting CUR_STEP
   EXACTLY at the floor means even a hop using the smallest down-ratio
   in either table (`RAT1`'s 3/4, `RAT2`'s 5/7) still lands below
   `$028000` pre-shift, so the first hop folds up regardless of ratio --
   confirmed directly with a before/after-hop table-entry-spacing
   measurement showing pitch rising for BOTH a sub-unison and a
   super-unison `RAT1` setting. **Real fix**: floor raised to `$0A0000`
   (2x the hard floor) instead, giving enough headroom that even the
   worst-case down-ratio in either table clears the half-floor check on
   a single hop and takes the normal (non-folded) path. Verified by the
   same before/after measurement: a sub-unison `RAT1` (raw=20, ratio
   5/6) now measurably LENGTHENS the table-entry spacing after its hop
   (pitch down), while a super-unison `RAT1` (raw=108) measurably
   SHORTENS it (pitch up) -- the dial's direction finally matches the
   sound.

3. **The interpolation fraction was read as a SIGNED Q23 value, but it's
   naturally an UNSIGNED 24-bit accumulator (`b0`) -- past the halfway
   point of every table-entry span, its bit23 (the Q23 sign bit) turns
   on and the fraction reads as strongly NEGATIVE instead of a normal
   0.5-0.98ish positive value.** This produced correct output for the
   first half of every table-entry span and corrupted output for the
   second half, repeating every ~12-13 samples at the pitches tested --
   confirmed by hand-calculation matching an observed sample exactly
   (`b0=0x820000` at a real measured sample -> read as signed Q23 =
   -0.984 -> predicted output -5664, actual observed -5663). This is
   what a real export was STILL exposing as "crunchy" even after bug #1
   above shipped -- bug #1 made interpolation happen at all; this bug
   made the second half of every interpolated span wrong. **Fixed** by
   reading the fraction through `lsr a` (a LOGICAL shift -- confirmed
   against this emulator's own `lsr` unit test, which shifts the raw
   bit pattern with no sign extension) instead of a plain `move`, which
   lands it in `[0,0x7FFFFF]` -- always non-negative as a signed Q23
   value -- before the `mac`. The halving this introduces is exactly
   cancelled by `mpy`'s own internal x2 (confirmed against this
   emulator's own `mpy` unit test: `0x20*0x20 -> 0x800`, i.e. double the
   plain integer product), so no further compensating shift is needed;
   an in-progress draft of this exact fix added one anyway on the
   mistaken assumption the halving still needed undoing, which doubled
   the whole result -- caught by the same before/after sample
   comparison used throughout this pass, before it ever got checked in.
   Verified with a full 600-block render at the user's own exported
   parameters: zero flat runs, zero large single-sample jumps, and a
   genuinely smooth, continuously-varying waveform end to end -- not
   just "better," actually clean.

All three fixes are in `SYNRB.asm56k`; `SYNRB.mds`/`.lod`/`.symbols.json`
in this folder have been rebuilt (draft, uncertified) to match. **`SYN-
RB.syx` and `SYNRB_cert.json` in this folder are now STALE** -- they
reflect the pre-fix certified build from 2026-11-12/13, not the code
above. A fresh `--certify` + export is needed before either should be
trusted as the real, installable, up-to-date machine (not run yet this
pass -- it's the slow, ~10-30 minute certifier step, see this file's own
cycle-budget history and `CLAUDE.md`'s "Exporting a real, installable
.syx" section).

**CONFIRMED BY EAR, 2026-11-14**: after the regression above was also
fixed, direct user listening report -- "it now sounds sinusoidal and
not just glitchy." All four fixes together (dropped-parallel-move
interpolation, the `y1` sign-bit bug, the `TRIG` floor regression and
its removal) are now confirmed working both by raw-sample measurement
AND by ear, not just the former. The oscillator itself (plain sine,
`WAVE` still shelved) can be treated as a solid foundation going
forward -- any future "still sounds off" report should be assumed to be
about a DIFFERENT mechanism (`ENVC`, the bounce-chain, `WAVE` itself)
rather than this oscillator/interpolation path again.

**2026-11-14, SAME DAY AGAIN: `BASE`'s top-end calibration gap (already
flagged above as pre-existing and unfixed) turned out to be the actual
reason the user reported "it seems quite difficult to get sound out of
it."** Measured directly, not guessed: a batch of six renders across
`BASE`/`RAT1`/`RAT2`/`ARAT`/`ARPG`/`ENVC` combinations all had strong,
full-scale amplitude (RMS ~19000-22500 out of 32767 -- volume was never
the problem) but topped out at 8-52Hz regardless of settings --
exactly the inaudible-on-small-speakers range the earlier ~40Hz report
already pointed at, just confirmed now as true across the WHOLE
parameter space, not one render.

**Fixed**: `TRIG`'s `CUR_STEP` derivation now left-shifts the
already-multiplied result by 4 bits (`asl a` x4) before the (unchanged,
trivial) floor guard. This raises the whole curve while preserving
every relative ratio along it -- confirmed safe across the ENTIRE
raw 0-127 range by direct calculation, not assumption: even at `BASE`'s
natural maximum (470960), x16 lands at 7535360, comfortably under both
`SYNRB_HOP_APPLY`'s own $780000 ceiling and the $7fffff signed-Q23
limit a later hop's `mpy` needs -- so unlike the floor saga above, this
needed no clamp/fold logic at all, just the shift. Re-ran the same
six-setting batch: `BASE=127` now measures ~450Hz (matching the file's
very first, never-until-now-true "~440Hz" comment), `BASE=100` ~131Hz,
`BASE=64` (center) still ~25Hz (expected, not a bug -- `BASE`'s own
pitch transform spans ~8.3 octaves exponentially, so its physical
center necessarily sits several octaves below its top, the same as any
wide-range exponential/log pitch sweep), `BASE=0` still subsonic (no
rising zero-crossings in a 300-block render) per the explicit "allow
subsonic" direction from earlier the same day. The top quarter or so
of the dial is now where to expect a clearly audible tone; the bottom
half-to-two-thirds stays intentionally low/bassy-to-subsonic by the
transform's own exponential shape, not a remaining bug.

**2026-11-14, defaults changed per direct user request**: `BASE`,
`RAT1`, and `RAT2` now all default to raw 64 (dial noon) in
`SYNRB.json` -- was 38/62/66. `BASE`'s own behavior/transform is
UNCHANGED (user: "Base can stay as it is") -- only its default dial
position moved to noon, same as the other two. `RAT1`/`RAT2` at raw=64
land EXACTLY on their tables' unison (1:1) entry -- confirmed directly
against `RAT1_IDX_TABLE`/`RAT2_IDX_TABLE`'s own real content (index 6
of 13 for `RAT1`, index 3 of 7 for `RAT2`, both resolving to the
`1/1` table entry), not assumed -- matching the user's own stated
semantics exactly ("0 maps to 1, -ve < 1, +ve > 1"). No code change
needed for this, the bipolar recentering already did the right thing
(see §5's 2026-11-12 history) -- this was purely a default-VALUE
change. `PROB` was already defaulting to 64 (centre/50-50), unchanged.

---

**2026-11-13: real "buzzy, not siney" bug found and fixed — `ENVC`'s
once-per-block envelope update, not the oscillator.** User listening
test on the regression below: "sounds very buzzy and not siney" despite
measuring zero large-magnitude anomalies. Root cause, confirmed by
direct raw-sample inspection (not inference): `GAIN`/`ENVELOPE` (n6,
`ENV_DONE`) is computed once per 32-sample RENDER block, which is fine
for `GAIN_RUN` (only changes on an actual hop, rare) but `ENVC`'s own
envelope continuously ramps every block via `ENV_PHASE` — holding that
ramping value FLAT across all 32 samples of each block, then jumping to
a new flat value for the next block, is a real audible ~1kHz "staircase"
artifact (32 samples @ 32kHz = exactly 1000Hz) riding on top of the
tone. Confirmed directly: with `ENVC=30`, consecutive raw samples
showed exact repeats and small backward steps every 32 samples,
breaking an otherwise-smooth ramp; with `ENVC=0` (flat envelope, no
per-block variation at all), 50+ consecutive samples showed a perfectly
constant delta. **Fix applied**: `ENVC`'s default changed to 0. This is
a real, previously-undocumented limitation of this file's "compute once
per block" discipline (used everywhere else in this project too) — it
only holds up silently when the thing being held constant barely
changes between blocks; `ENVC`'s own envelope was the one block-rate
value here that changes meaningfully every single block by design, and
that's exactly what exposed the limitation. Not yet fixed in the code
itself (e.g. by interpolating the envelope sample-by-sample within a
block) — currently worked around by defaulting `ENVC` to 0 (no envelope
shaping) rather than changing the update granularity. Revisit if `ENVC`
shaping is wanted again.

Separately, a much smaller residual click (~3000-magnitude single-
sample jump, vs. 20,000-50,000+ for the old Shepard-era bugs) was found
at one out of three checked hop boundaries in a 6-second test render —
a real but minor hop-transition tick, not the buzz described above;
likely inherent to any oscillator hard-switching frequency without
phase-matching at the switch instant. Not yet investigated further.

**2026-11-13: Shepard-tone mechanism REMOVED, regressed to single-voice
plain sine** — per the pause below, the two-voice crossfade was stripped
out entirely (not just bypassed): `OCT_BASE_STEP`/`OCT_PHASE`/
`PHASE2_HI`/`POW2_TABLE`/`RAT1_LOG_TABLE`/`RAT2_LOG_TABLE` are all gone
from the live code path (tables left in place unused, for whenever
Shepard tones get rebuilt as their own machine). `CUR_STEP` (Y+11, back
from `OCT_BASE_STEP`) is a single phase step again, multiplied by the
hop's chosen ratio directly, kept bounded by an overflow-safe fold
(halve on overflow / double on underflow, checked on the pre-shift
multiply result so it can never hit the sign-wraparound bug class
`ENV_PHASE` already taught this file about — see `SYNRB_HOP_APPLY`'s
own comment).

**Verified glitch-free across a real parameter sweep**, using a
local-smoothness anomaly detector (does each sample match a quadratic
prediction from its 4 neighbors? a genuine click fails this even at
high pitch; legitimate fast oscillation doesn't) rather than a raw
sample-delta threshold (which produced false positives on
fast-but-clean content): the two-voice build showed 317 real anomaly
clusters on one test render; the single-voice regression shows **0**
large-magnitude anomalies across every tested combination. **This
large-anomaly detector did NOT catch the real `ENVC` staircase buzz
documented above** (its per-block steps are too small in isolation to
trip an anomaly threshold, even though they're clearly audible and
clearly visible in raw consecutive-sample inspection) — a reminder that
"no large single-sample jumps" and "sounds clean" are different claims;
the second one needs either a human ear or a check built around the
actual suspected mechanism (here, per-block value repeats/stepping),
not just a generic outlier threshold.

Current recommended clean starting point: `BASE=38, RAT1=62, RAT2=66,
PROB=64, ARPG=127, ARAT=40, ENVC=0, WAVE=0` (now also the machine's own
declared defaults, `SYNRB.json`) — ratios barely off unison, a slow hop
rate, near-sustained volume, no envelope-driven buzz. **Partially
confirmed by ear**: the `ENVC` buzz fix was driven by a direct user
listening report ("buzzy, not siney") and the fix verified by raw-
sample inspection, not yet by a fresh listen back from the user as of
this writing.

**2026-11-13: Shepard-tone work PAUSED by explicit user direction** —
after repeated listening tests described as "robotic death," "grinding
noise with bleeps," and still bad even after fixing one confirmed logic
bug (a locked voice-index derivation) and restoring interpolation, the
decision was made to STOP debugging the two-voice Shepard oscillator in
SYN-RB specifically. Plan going forward (user's own words): regress to
the cleanest possible plain sine first (no Shepard tones) to isolate
whatever glitches remain, and later build Shepard tones as their OWN
dedicated machine, without the hop/bounce/ARP mechanism entangled in it.
**Do not resume the Shepard-tone code in this file's `SYNRB.asm56k`
without the user asking for it again** — §3a documents that whole
attempt for whoever picks it up later, including the bugs found.

**What SYN-RB actually does right now, parameter by parameter** (as
coded, not as originally briefed — see history sections for every
course-correction that got here):

- **`BASE`** (`pitch` transform): sets the starting pitch every trig.
  Floor-clamped to a tiny nonzero minimum so it can never silence the
  voice outright; otherwise unclamped.
- **`RAT1`** (13-entry curated ratio table, `bipolar_q23`, recentered so
  raw=64/12-o'clock = unison): one of two candidate hop ratios.
- **`RAT2`** (7-entry curated ratio table, `bipolar_q23`, same
  recentering): the other candidate hop ratio, deliberately more exotic
  (7-/11-/19-limit).
- **`PROB`** (`bipolar_q23`): every hop, a fresh coin-flip weighted by
  this picks `RAT1` or `RAT2` — hard left = always `RAT1`, hard right =
  always `RAT2`, center = 50/50, independently redrawn each hop (same
  ratio can win twice running).
- **`ARPG`** (`unipolar_q23`): no longer a hop ceiling at all (see §4a for
  the full redesign history) — sets a compounding per-hop VOLUME decay
  rate instead. Low = loses ~99% of volume per hop (dies almost
  immediately); high = loses ~1% per hop (very long-lived); linear in
  between, lands ~50% at the midpoint. Floors and latches at exact
  silence once decayed low enough, until the next TRIG resets it.
- **`ARAT`** (`unipolar_q23`, 8-entry power-of-two block-period table,
  REVERSED so turning it up = faster): how often (in RENDER blocks) the
  chain attempts its next hop. The chain always hops, forever, at this
  cadence — never gated by chance or by `ARPG`.
- **`WAVE`** (`unipolar_q23`): declared but **not read by the code at
  all** — wavetable scanning is shelved (§6). Always reads a plain sine
  wherever the code currently reads a waveform at all.
- **`ENVC`** (`unipolar_q23`): per-hop attack/decay envelope shape, reset
  every hop and every TRIG. 0 = flat/no envelope; 0-63 = progressively
  more decay-only; 64-127 = progressively more attack blended with decay,
  peaking mid-hop. First draft, not independently confirmed by ear beyond
  "no longer causes the major click it used to" (§4a's `ENV_PHASE` fix).

**The oscillator itself, right now**: `CUR_STEP`/`OCT_BASE_STEP` compounds
via `RAT1`/`RAT2` each hop exactly as above. The Shepard-tone two-voice
mechanism is PRESENT in the code (§3a) but under active, unresolved
listening-test failure as of the pause above — treat its actual audio
output as unverified/likely still broken, not as a working feature, until
the planned regression-to-plain-sine work (next up) has happened and
Shepard tones get rebuilt separately.

---

Status: **implemented, certified, and real-listening-tested across
several rounds** (`SYNRB.asm56k`/`.json`, built via `build.py SYN-RB`).
2026-11-11 saw three real bugs found and fixed in sequence (pitch
calibration, an overcorrection into a frozen phase, and a wavetable
frame-offset multiply bug) — see §3 and §6 for the full story. After
the third `WAVE` fix still sounded broken ("robots dying"), **wavetable
scanning was shelved by explicit user request** rather than keep
debugging it blind — `SYN-RB` currently outputs a plain sine tone;
`WAVE` is declared in `SYNRB.json` but not read by the code at all.
The bounce-chain (`RAT1`/`RAT2`/`PROB`/`ARPG`/`ARAT`) is confirmed
partially working by ear (one hop fires correctly). `ARPG` has since
been REDESIGNED per direct user correction — the original "0/1/2 hop
ceiling" reading of the brief was a misunderstanding: `ARPG` now tracks
the raw knob value near-1:1 as the hop ceiling (0=none, 1=one hop, 2=two
hops, ... ), with the true maximum (127) meaning literally unlimited —
the chain keeps hopping forever at `ARAT`'s steady cadence for as long
as the note is held, with no ceiling check at all. See §4.

**2026-11-12 (a second day of real-listening fixes)**: four more real
issues found and fixed in one session —
1. `CUR_STEP` had no clamp, so unlimited hops could drift it past what
   a single 24-bit register safely holds (overflow into garbage) — this
   explained "not a sine wave" and "ARAT doesn't feel moderate" as ONE
   bug, not two. Clamped to `$050000`-`$780000` (SUPERSEDED later the
   same day — see the "third day" entry below: clamping is what made
   the pitch audibly freeze at a ceiling, so it was changed to an
   octave-fold instead). See §3/§8.
2. `ARAT`'s table was reversed (turning it up now means faster, the
   usual rate-knob convention) — see §7.
3. **`RAT1`/`RAT2` recentered** so unison sits at the knob's physical
   middle (12 o'clock), via two new 128-entry index tables, replacing
   the old shift+clamp scheme that landed unison at an arbitrary point.
   See §5.
4. **A per-hop envelope, `ENVC`, finally fills the long-open 8th slot**
   — 0=flat, 0-63=progressively more decay, 64-127=progressively more
   attack+decay, retriggered every hop via a new `ENV_PHASE` tracker.
   See §4a. First draft, not yet confirmed by ear.
5. **Mute-at-ceiling**: once a finite `ARPG` ceiling is reached, the
   voice now goes silent rather than holding the last pitch forever.
   See §4 (SUPERSEDED later the same day — see below).

**2026-11-12, continued (same day, a third round of fixes from the
`bipolar_q23` build onward)**:
6. `RAT1`/`RAT2` were still declared `unipolar_q23` in the JSON despite
   being recentered into bidirectional knobs — switched to `bipolar_q23`
   with matching raw-recovery math (`>>17`+64 instead of `>>16`). See §5.
7. **`PROB`'s LFSR was only advancing ONE `lsl`/`eor` step per draw**,
   not the proven 8-step unroll — consecutive draws stayed correlated
   instead of well-mixed ("the probability sounds a bit broken"). Fixed
   to the real 8-step form. See §3 (pseudocode) and the LFSR bug note
   there.
8. **`ENV_PHASE`'s overflow clamp used a SIGNED compare**
   (`cmp #>$7fffff,a`/`jle`), which can never catch a value that has
   already wrapped negative — exactly the overflow it was meant to
   catch, firing on almost every hop boundary ("major click... when env
   is far to the right"). Fixed to a sign-bit check (`cmp #>0,a`/`jge`).
   See §4a.
9. **`ARPG` redesigned a third time**: no longer a hop ceiling at all —
   the chain always hops forever, and `ARPG` instead sets a compounding
   per-hop volume decay rate (`GAIN_RUN`, Y+16), floored and latched
   silent until the next TRIG. Replaces both the ceiling (#originally
   above) and mute-at-ceiling (#5 above). See §4a.
10a. **`TRIG`'s own `CUR_STEP` derivation was missing the same floor
    check** (bug found 2026-11-12, user report: pitch correctly goes
    down on later hops, but "just never on the FIRST hop"). RENDER's
    hop-apply fold logic (item 10 below) assumes `CUR_STEP` already
    lives in `[$050000,$780000]` -- but `TRIG` computes the INITIAL
    `CUR_STEP` from `BASE` with no clamp at all, so a low `BASE`
    setting could legitimately start below `$050000`. That meant the
    very first hop's fold-UP safety net fired almost unconditionally
    (any further decrease immediately tripped the floor), making only
    the first hop look like it could only go up, while later hops --
    now sitting above the floor with headroom -- behaved correctly.
    Fixed with the same floor check (`CUR_STEP_MAX`, $700000, is
    already comfortably under the $780000 ceiling, so only the floor
    ever needed checking here). See §3.
10. **`CUR_STEP`'s hard clamp (#1 above) changed to an octave-fold**:
    user report, "it gets to a certain pitch and doesn't go any higher
    -- let it go infinitely high or low." A literal unbounded range is
    impossible in a 24-bit Q23 register, but clamping flat was the
    audible problem (a frozen ceiling), not the representational limit
    itself — folding (halve on overflow, double on underflow) keeps the
    register safe forever while the pitch never stops moving, just
    wraps an octave and continues. See §3.

Current real measured cycles: see the latest `SYNRB_cert.json` in this
folder — comfortably under every ceiling despite all of the above (the
ARPG/GAIN_RUN rewrite actually REDUCED the cycle count slightly, since
removing the ceiling-check branches cost more than the new decay math
added). See `BRIEF.md` for how the concept got here, including the
full discussion trail behind each decision.

## 0. Toolchain finding from implementing this (project-wide, not just
## SYN-RB — worth promoting into `Machines/README.md` or a shared note)

**Every branch-to-a-label needs its own relocation entry, not just
`move #>LABEL,rX` address loads.** This was not documented anywhere in
this project before implementing `SYN-RB` and is the root cause behind
a long "control flow left the program" certifier failure this session
— confirmed by direct bisection, not inferred:

- `bne`/`ble`/`bge`/`bra`/`bcc` to a label are 2-word instructions that
  embed an **absolute** target address (same shape as `move #>LABEL,
  rX`), not position-independent short relative branches. Using one
  without a relocation entry leaves that embedded address wrong for any
  install placement other than the one it happened to assemble at,
  with no assembly-time error — it looks completely fine until actually
  certified/run.
- Switched to the `j??` forms (`jne`/`jle`/`jge`/`jcc`/`jmp`) throughout
  `SYN-RB` once this was confirmed, each with its own `_REF` label
  placed immediately before it and listed in the JSON manifest's
  `relocations`, exactly like a table-address load.
- A second, related trap also confirmed this session: **dead code still
  needs its relocations**, even if unreachable. Bypassing a block with
  an unconditional jump and removing its now-"unused" relocation
  entries still fails certification — the checker (or the packaging
  step) validates embedded addresses across the whole program, not
  just the reachable paths. Either give dead code its relocations too,
  or delete it outright; "bypass and forget the relocation" is not
  safe.

If any other machine in this project used a short branch mnemonic to a
label without a matching relocation and happened not to get caught
(e.g. only ever tested at a placement where it worked by coincidence),
it's worth auditing — this generalizes well beyond `SYN-RB`.

## 1. What's reused vs. genuinely new

Reused wholesale from `Shelved/SYN-PX`:
- The 24.24-bit phase accumulator (`PHASE_HI`/`PHASE_LO`) and its
  masked-table-read idiom.
- The 24-bit Galois LFSR (`$c20001` taps, nonzero-guarded seed), reused
  here for the `PROB` draw instead of `SYN-PX`'s noise oscillator.
- The "compute once per block, hold constant for 32 samples" discipline
  for anything that doesn't need per-sample precision.

Genuinely new, needing real design work (this document):
1. A **mutable current pitch** that a trig can multiply mid-flight,
   rather than `SYN-PX`'s fixed-per-trig `PTCH`. §3.
2. A **once-per-block state machine** (countdown + step counter + LFSR
   draw) driving the bounce chain. §4.
3. Two **short, curated ratio tables** feeding that state machine. §5.
4. A **two-frame wavetable read with cross-fade**, adapted from the
   stock `SYN-LA` machine's confirmed mechanism, but with a simple
   direct-from-knob frame-select instead of `SYN-LA`'s own envelope-
   gated multi-voice version. §6.

## 2. Y-memory parameter layout

| Offset | Name | Transform | Role |
|---|---|---|---|
| Y+1 | BASE | pitch | starting frequency every trig |
| Y+2 | RAT1 | index (13 values) | one of two candidate bounce ratios |
| Y+3 | RAT2 | index (7 values) | the other candidate bounce ratio |
| Y+4 | PROB | bipolar_q23 | which ratio each hop uses (RVRS-style) |
| Y+5 | ARPG | index (3 values: 0/1/2) | hop ceiling this trig |
| Y+6 | ARAT | index (8 values) | hop period, in RENDER blocks |
| Y+7 | WAVE | unipolar_q23 | wavetable scan position |
| Y+8 | — | — | **unused**, reserved — see `BRIEF.md`'s 8th-slot decision, deliberately deferred until this machine can be heard |

Internal state (offsets TBD at implementation, listed for the set of
values needed):

- `PHASE_HI`/`PHASE_LO` — phase accumulator, direct reuse of `SYN-PX`'s
  pair and offsets.
- `CUR_STEP` — the phase accumulator's own per-sample increment, stored
  directly in the same fixed-point form `SYN-PX`'s `PTCH`-derived step
  uses (see §3). This IS "the current note" — there is no separate
  frequency value to keep in sync with it.
- `HOP_COUNT` — 0, 1, or 2 so far this trig, compared against `ARPG`.
- `HOP_REMAIN` — countdown, in RENDER blocks, reloaded to `ARAT`'s
  period; same countdown-to-zero idiom as `NUW-G8`'s `CAP_DELAY_REMAIN`.
- `RNG_STATE` — the reused Galois LFSR, nonzero-seeded at INIT.
- `FRAME_IDX`, `FRAME_BLEND` — this block's wavetable frame-pair index
  and cross-fade weight, derived from `WAVE` once per block (§6).

## 3. The oscillator: mutable `CUR_STEP` instead of a fixed per-trig step

`SYN-PX` computes its phase step once per block from `PTCH + SWEEP`,
`asr #6` — fine when the step never changes except by a smooth sweep.
Here, a hop needs to multiply the EXISTING step by a ratio mid-trig, so
`CUR_STEP` has to be a value that survives and gets rewritten between
blocks, not recomputed from `BASE` every time.

- **At TRIG**: `CUR_STEP = PITCH_raw * CUR_STEP_MAX` (a single Q23
  multiply against a chosen constant, `$700000` — see the "second fix"
  below for why).
- **At a hop** (§4): `CUR_STEP = Q23_mul(CUR_STEP, ratio)`, a plain
  Q23×Q23→Q23 multiply (`mpy CUR_STEP, ratio, a` / take `a1`), the same
  idiom used everywhere else in this project for a Q23 rescale (e.g.
  `NFX-EN`'s own parameter-squaring).
- **Per sample, in RENDER**: `CUR_STEP` drives the phase accumulator's
  LOW word (x0), with the high word (x1) forced to 0 — see below for
  why this (not the high word) is the right placement.

**First real bug, found via direct user listening test (2026-11-11:
"base does nothing, RAT1 and RAT2 do nothing, PROB does nothing, the
two arps do nothing and the wave table changes the pitch")**: the
first implementation copied `BASE` into `CUR_STEP` with no shift at
all. That made the phase step enormous, aliasing the oscillator into
noise that swamped the subtle multiplicative effect of every
pitch-related knob, while `WAVE`'s different frame content aliased
differently enough to sound like a pitch change even though it
architecturally never touches pitch at all.

**First fix attempt — introduced a SECOND, worse bug.** Reasoning (at
the time) that the firmware's own `MDS/machines/examples/sine/
sine.asm56k` drives its table index from the accumulator's HIGH word
(confirmed: `PARAM_PITCH` is "a pitch increment supplied by the host,"
calibrated for `asr #6` + its 32768-entry table + that high-word
convention, which `SYN-PX`'s own `PTCH` reuses unchanged), the step was
moved to `x1` (high word, `x0` forced to 0) with an added `asr #16`
(the extra 10 bits accounting for `SYN-RB`'s table being `2^10` times
smaller). **This was wrong**, confirmed by a second listening test
the same day ("no sound at all," then "turning WAVE from 100 to 101 I
hear something but not when it's actually on either value" — a click
only on parameter transition, then silence, is the exact signature of
a FROZEN phase index, not an aliased one). With `CUR_STEP` in the high
word and no fractional accumulation in `x0`, the index can only
advance in whole-integer jumps per sample — the smallest possible
*nonzero* step already yields roughly `sample_rate/32` (≈1kHz at a
plausible ~32kHz rate), so anything slower rounds all the way down to
`CUR_STEP=0`: true, frozen silence for most of `BASE`'s practical
range. The original LOW-word placement was architecturally right all
along; only its scale was ever wrong.

**Second, actual fix**: reverted to the low-word placement (`x0` holds
`CUR_STEP`, carries into `b1` via overflow — restoring genuine
fractional accumulation and, with it, §6.3's within-frame
interpolation). For the scale, rather than keep guessing at a shift on
`BASE`'s own "pitch" transform (whose exact numeric semantics this
project doesn't have documented anywhere), `CUR_STEP` is derived with
one self-contained Q23 multiply: `CUR_STEP = PITCH_raw * $700000`.
This assumes `PITCH_raw` shares its raw numeric range with a plain
`unipolar_q23` value (0..~`$7fffff`) — not separately confirmed, but
strongly implied by both `sine.asm56k` and `SYN-PX` directly ADDING
their own pitch parameter to a genuine `unipolar_q23` sweep value,
which only makes sense if the two share a comparable scale. (`BASE`
itself had to stay on the `pitch` transform, not switch to
`unipolar_q23` outright — confirmed via a real build error, "a tonal
MDS machine requires a pitch parameter," when that swap was briefly
tried.) `$700000` (~0.875 in Q23) is chosen so the top of `BASE`'s
range lands around 440Hz assuming a ~32kHz sample rate — this
project's exact DSP sample rate isn't confirmed, so treat the absolute
Hz number as approximate; the knob's smooth, monotonic tracking across
its whole range is what actually matters here, final tuning is by ear.

## 3a. The Shepard-tone rewrite (2026-11-12) — supersedes `CUR_STEP`'s clamp/fold entirely

**User request, in two parts**: "it gets to a certain pitch and doesn't go
any higher — let it go infinitely high or low" (which got a clamp→fold fix
earlier the same day, §3/§8's "fold" history), followed by "No fold-up
safety steps — let them go infinitely high or low... Or implement shepard
tones" once a *second* latent bug turned up in the fold's own ceiling check
(it used a signed magnitude compare that could itself be fooled by the exact
overflow it was meant to catch, the same class of bug as §4a's `ENV_PHASE`
fix — found while trying to widen the fold's bounds safely). Rather than
keep patching clamp bugs, the user chose to build real Shepard tones
instead — a genuinely new signal path, not a tweak.

**The mechanism**: `CUR_STEP` (Y+11) is renamed `OCT_BASE_STEP` and no
longer holds "the" pitch directly. Each hop now *adds* the selected ratio's
precomputed `log2(ratio)` (new `RAT1_LOG_TABLE`/`RAT2_LOG_TABLE`, same index
as the old `RAT1_TABLE`/`RAT2_TABLE`, which are left in place unused — same
discipline as the shelved `WAVETABLE`) to a new `OCT_PHASE` (Y+17), which
wraps via plain 24-bit overflow — no clamp needed on the phase itself, since
the largest single ratio (`7/5`, ~0.485 octaves) can never wrap more than
once per hop. Two voices, 2 octaves apart (user's exact spec): `VOICE_LOW`
step = `OCT_BASE_STEP * 2^OCT_PHASE` (via a new `POW2_TABLE`, 32-entry,
half-scaled like the ratio tables since `2^x` ranges 1..~2 and overflows
Q23 directly), `VOICE_HIGH` step = `VOICE_LOW * 4`. Crossfaded directly by
`OCT_PHASE` itself: `amplitude_LOW = OCT_PHASE` (free — no computation
needed), `amplitude_HIGH = 1-OCT_PHASE` — "as you go up, the lower one gets
louder, the higher one gets quieter," per the user's own framing.

**Continuity at the wrap**: `OCT_BASE_STEP` halves on an up-wrap, doubles on
a down-wrap, timed so the voice at FULL volume right at the wrap instant
keeps sounding the exact same absolute pitch on both sides of it (worked
through by hand: at phase→1⁻, `VOICE_LOW` is full-volume at
`OCT_BASE_STEP_old*2`; after an up-wrap, `OCT_BASE_STEP_new =
OCT_BASE_STEP_old/2`, so `VOICE_HIGH` — now full-volume at phase=0⁺ — reads
`OCT_BASE_STEP_new*4 = OCT_BASE_STEP_old*2`, an exact match, no audible
jump). `OCT_BASE_STEP` itself stays bounded forever this way (each full lap
rebases it by one octave in whichever direction), which is the actual
reason this never needs a clamp: the Shepard construction's own nature
(octave ambiguity) means the "true" absolute pitch never has to leave a
bounded register — it only has to *feel* endless.

**Per the user's explicit instruction** ("let's not put in any safety
ceilings until later on in the design process — they slip us up," saved to
memory), `OCT_PHASE` carries NO clamp at all, and `OCT_BASE_STEP` keeps only
the one structurally-unavoidable guard: a tiny floor (`$000010`) in `TRIG`
preventing literal zero (silence), not a shaped ceiling.

**Cycle cost — the real fight in this rewrite**: a first pass (both voices
fully interpolated, a 12-instruction amplitude-blend, each voice tracking
its own independent double-precision phase) overshot badly — MK1=4276,
MK2=3833 against 3073/3000 ceilings on the quick check, and WORSE on the
real exhaustive certifier (MK1=3329 even after the first round of trims
below). Closed in stages:
1. Dropped within-frame interpolation on BOTH voices (nearest-sample read
   instead — first-draft quality tradeoff, not a correctness issue, worth
   revisiting by ear).
2. Replaced the two-multiply amplitude blend with the SAME sub/tfr/mac lerp
   idiom already used for frame interpolation elsewhere in this file
   (`result = HIGH + ampLOW*(LOW-HIGH)`, algebraically identical to
   `LOW*ampLOW + HIGH*(1-ampLOW)` but roughly half the instructions).
3. Pre-combined `GAIN` and `ENVELOPE` into one value once per block instead
   of two separate per-sample multiplies (both were already block-
   granularity, so this cost nothing).
4. **Dropped voice HIGH's independent phase tracking ENTIRELY, replacing it
   with a "locked index" derived from voice LOW's own** (`voice_HIGH_index =
   voice_LOW_index*4 mod 32`, recomputed every sample) — reasoned at the
   time that since `VOICE_HIGH_STEP` is always exactly `4*VOICE_LOW_STEP` by
   construction, this should be not just cheaper but MORE correct (no drift
   between the two voices possible). **This was a REAL BUG, not just a
   quality tradeoff — caught by user listening test: "hairy pile of robotic
   death... grinding noise with occasional high pitched bleeps."** The flaw:
   voice LOW's own index only changes once every K samples (K = samples per
   carry, same cadence as always) — for that ENTIRE K-sample stretch, the
   derived voice HIGH index is ALSO frozen, cycling through only 8 of the 32
   table entries at voice LOW's OWN slow rate (the "grinding") with a
   discontinuous jump every time voice LOW's index finally changed (the
   "bleeps") — never actually sounding 2 octaves higher at all. "Exactly
   4x by construction" was true of the STEP SIZE, but deriving the INDEX
   from another voice's already-quantized, slow-changing index doesn't
   inherit that same rate relationship — a genuinely wrong inference, not
   just an approximation. **Reverted** to a real, independently-advancing
   phase for voice HIGH, kept SINGLE-precision (not double) to stay within
   budget — see `PHASE2_HI`, Y+18, and its own header comment for the
   `>>5` rescale derivation.
5. Gave voice HIGH its OWN address register (`r5`, set to the same
   `WAVETABLE` frame as `r4`, once per block) instead of sharing `r4`/`n4`
   with voice LOW — this chip requires `rK` to pair with `nK`, so without a
   second address register the two voices' indices had to fight over the
   same register every sample. This part of step 4's optimization WAS
   valid and was kept through the revert above. Caught a real bug
   introducing it: the new `move #>WAVETABLE,r5` is ALSO an absolute
   address load and needs its own relocation entry (`WAVETABLE_REF2`) —
   missing it sent `r5` somewhere invalid, caught immediately by the
   certifier as an out-of-bounds P-memory read, not silently.

Final (after reverting step 4's bug but keeping step 5's valid register
split): see this file's own `SYNRB_cert.json` for the current certified
numbers. The REMAINING first-draft quality tradeoffs (nearest-sample reads
on both voices, a 32-entry non-interpolated `POW2_TABLE`, voice HIGH's
single- rather than double-precision phase) are genuine quality tradeoffs,
not correctness bugs — worth revisiting by ear now that there's real cycle
headroom again, but not urgent the way the locked-index bug was.

**First draft, unconfirmed by ear**: the starting `OCT_PHASE` (0 at TRIG)
means the very first note after a trig is dominated by `VOICE_HIGH` (2
octaves above `OCT_BASE_STEP`'s own nominal value), not `BASE`'s dialed
pitch directly — flagged as a tunable starting-point choice in the code,
not a load-bearing one. The nearest-sample (non-interpolated) voice reads
and the un-interpolated `POW2_TABLE` lookup (32 discrete steps/octave) are
both first-draft quality tradeoffs made to fit the cycle budget; revisit
once this has had a real listen.

## 4. The bounce-chain state machine

**TRIG:**
```
CUR_STEP   = BASE (converted)
HOP_COUNT  = 0
HOP_REMAIN = ARAT's period (table lookup, §7)
```

**RENDER, once per block, before the per-sample loop:**
```
HOP_REMAIN = HOP_REMAIN - 1
if HOP_REMAIN == 0:
    HOP_REMAIN = ARAT's period    ; reload unconditionally, every time
    if ARPG == 127 or HOP_COUNT < ARPG:   ; see ARPG redesign below
        draw RNG_STATE (reuse NFX-BO's exact 8-unrolled lsl/bcc/eor advance)
        p_RAT1 = (ONE_Q23 - PROB) >> 1          ; same formula as RVRS
        ratio  = (draw < p_RAT1) ? RAT1_table[RAT1] : RAT2_table[RAT2]
        CUR_STEP = Q23_mul(CUR_STEP, ratio)
        HOP_COUNT = HOP_COUNT + 1
```

**LFSR advance BUG, found 2026-11-12 (user report: "the probability
sounds a bit broken")**: the pseudocode above always said "8-unrolled,"
but the actual `.asm56k` implementation only ever did ONE `lsl`/`eor`
step per draw — a leftover from the single-step noise-oscillator advance
it was copy-adapted from (SYN-PX's noise osc only needs one bit per
*sample*, since it's drawn 32x/block anyway; a one-shot per-hop PROB
pick needs the full 8-step mix NFX-BO actually uses, or consecutive
draws stay strongly correlated — exactly "a bit broken" rather than
obviously random). Fixed to the real 8-step unroll, using NFX-BO's own
`bcc <label` short-relative branch form (confirmed in `NFXBO.asm56k`) so
none of the 8 new branches need a JSON relocation entry.

**`ARPG` redesign (2026-11-11, direct user correction, SUPERSEDED
2026-11-12 — see Sec 4a)**: the original brief read "0/1/2 hop
ceiling" — a misunderstanding. `ARPG` was changed to track the raw knob
value near-1:1 as a hop *ceiling* (`>>16` on its `unipolar_q23` value
recovers ~raw directly, same trick as `BASE`'s own `CUR_STEP_MAX`
derivation), with hopping UNLIMITED only at the true maximum (127).
This ceiling concept (and the mute-at-ceiling behavior layered on top
of it in the next revision) was itself replaced one revision later —
see Sec 4a — by a continuous per-hop volume decay. The one piece that
DID carry forward unchanged: the chain always hops at exactly `ARAT`'s
steady cadence regardless of what happens to each hop's volume, so the
equal-spacing property survives intact through every `ARPG` revision.

## 4a. ARPG as a per-hop volume decay, and the ENVC envelope (both NEW, 2026-11-12)

**`ARPG` redesigned a THIRD time (2026-11-12, user request: "ARPG
should progressively reduce the volume of each hop instead")** —
superseding both the hop-ceiling AND the mute-at-ceiling behaviors
above. `ARPG` no longer gates whether a hop happens at all: the chain
now always hops, forever, at `ARAT`'s cadence (the old "`ARPG`=127=
unlimited" case is simply the only case now). Instead `ARPG` sets a
per-hop **compounding volume decay rate** on a new persistent state
word, `GAIN_RUN` (Y+16):

```
RETAIN   = 0.01 + ARPG_raw_q23 * 0.98   ; linear, in Q23: $0147AE + ARPG*$7D70A4
GAIN_RUN = GAIN_RUN * RETAIN             ; on every ACTUAL hop
if GAIN_RUN < $000100: GAIN_RUN = 0      ; floor + latch (see below)
```

`RETAIN` is the fraction of `GAIN_RUN` kept after each hop: 0.01 at
`ARPG`=0 (loses ~99%/hop — dies out almost immediately, matching the
user's "VERY QUICKLY"), 0.99 at `ARPG`=127 (loses ~1%/hop — stays
audible for a very long time), and this single linear map already
lands almost exactly on 0.5 at the midpoint, matching all three of the
user's stated anchor points (99%/50%/1%) without needing a separate
lookup table or an exponentiation this DSP can't do in hardware.
`GAIN_RUN` resets to full (`$7fffff`) at every TRIG and at INIT, so a
fresh note always starts audible regardless of how decayed the
previous note's chain was.

**Floor + latch (user request: "once it reaches 0 ... it should never
be able to come back up until the next trig")**: true exponential
decay asymptotically approaches but never mathematically reaches zero,
so once `GAIN_RUN` drops below a small floor (`$000100`, ≈ -90dB), it's
snapped to EXACTLY `$000000` rather than left to keep shrinking by tiny
fractions forever. Once it's exactly `0`, every subsequent hop's
`0 * RETAIN` is still exactly `0` — it latches silent on its own, with
no extra state needed, until the next TRIG resets it.

`GAIN_RUN` is read once per block (it only ever changes on an actual
hop, never mid-block) and applied as the same single extra Q23 multiply
at the very end of the per-sample loop that the old mute-at-ceiling
`GAIN` used — same cost, simpler logic (no more ceiling branches at
all), and the certified cycle count actually went down slightly as a
result.

**`ENVC`** (Y+8, finally filling the long-open 8th slot) is a per-hop
attack/decay envelope, retriggered every hop (and at TRIG, for the
first segment) via a new `ENV_PHASE` tracker (Y+15) that accumulates
from 0 toward ~1.0 over one `ARAT` period, using a precomputed
reciprocal table (`ARAT_RECIP_TABLE` — no runtime division, this DSP
has none). Two regions, split at `ENVC`'s Q23 midpoint (raw~63.5):
- **`ENVC` <= midpoint**: pure decay. `depth = ENVC*2` (0 at raw=0,
  ~1.0 at raw=63). `envelope = 1 - ENV_PHASE*depth`.
- **`ENVC` > midpoint**: attack+decay (triangle) blended in.
  `depth = (ENVC-midpoint)*2` (0 at raw=64, ~1.0 at raw=127). The
  triangle peaks at a FIXED point (`ENV_PHASE=0.5`), not a
  knob-dependent one — avoiding a per-knob-value reciprocal (again, no
  divide hardware) was a deliberate simplification, not an oversight.
  `envelope = (1-depth)*(1-phase) + depth*triangle` — continuous with
  the decay-only case at `depth=0`.

**First draft, not yet confirmed by ear** — the math is carefully
derived (and builds/certifies cleanly) but the exact *feel* of the
curve is unverified. If it doesn't feel right, the likely adjustment
points are: the fixed triangle peak (currently always mid-segment,
could be made to shift with `ENVC` at the cost of needing a small
reciprocal lookup table keyed by `ENVC`'s own raw value, same idiom as
`ARAT_RECIP_TABLE`), or the `*2` depth-scaling approximation (slightly
off from an exact raw=63 boundary due to 127 vs. 128 rounding, likely
imperceptible but worth knowing about).

**`ENV_PHASE` CLAMP BUG, found and fixed 2026-11-12 (user report: "major
click at the beginning of each HOP when env is far to the right")**:
the once-per-block `ENV_PHASE` increment was clamped with
`cmp #>$7fffff,a` / `jle` — a SIGNED compare. Both operands feeding the
add are always non-negative fractions in `[0,~1)`, so the *only* way
the sum exceeds `$7fffff` is by overflowing past the 24-bit sign
boundary into a large NEGATIVE two's-complement value — and a signed
compare always judges a negative number `<= $7fffff`, so the clamp
never fired on exactly the case its own comment said it was guarding
against (the same overflow class `CUR_STEP`'s clamp already handles
correctly, because that one checks BOTH an upper and a lower bound,
which incidentally catches a wrapped-negative value on the lower-bound
check even though that wasn't the original intent). Since `ENV_PHASE`
is designed to reach ~1.0 near the end of nearly every real hop period,
this fired on almost every hop boundary: a hugely negative `ENV_PHASE`
fed straight into the SAME-block `ENVELOPE` recompute. The decay-only
region's single multiply/subtract barely showed the corruption; the
attack+decay blend region (`ENVC` far right — several phase-dependent
terms chained together) amplified it into a wild swing, which is the
"major click," and why it correlated specifically with `ENVC` far
right even though the root cause isn't region-specific. Fixed by
checking the sign bit directly (`cmp #>0,a` / `jge`) instead of the
magnitude — any negative result after adding two known-nonnegative
values IS the overflow, no magnitude check needed.

## 5. The ratio tables

Both baked as `.dc` Q23 constants at assembly time — the DSP itself
never computes a fraction, log, or power. Values as settled in
`BRIEF.md`:

**RAT1 (13 entries)**: `3/4, 4/5, 5/6, 6/7, 8/9, 12/13, 1/1, 13/12, 9/8,
7/6, 6/5, 5/4, 4/3`

**RAT2 (7 entries)**: `5/7, 8/11, 16/19, 1/1, 19/16, 11/8, 7/5`

**As actually implemented**: there is no confirmed `"index"` transform
string in this project's real JSON usage (only `pitch`/`unipolar_q23`/
`bipolar_q23` are confirmed real, from `NFXBO.json`) — rather than guess
at an unverified name, `RAT1`/`RAT2`/`ARPG`/`ARAT` all extract an
integer index themselves from one of those three. `ARPG`/`ARAT` use
`unipolar_q23` (they're not centered knobs); `RAT1`/`RAT2` use
`bipolar_q23` — see the recentering fix below for why.

**`RAT1`/`RAT2` RECENTERED (2026-11-12, user request: "0 is at 12
o'clock")**: the original scheme (`asr #19`/`#20` then clamp) landed
unison at an arbitrary point determined by the shift math, not the
knob's physical middle. Replaced with a two-step lookup: raw (`>>16`,
same trick as `BASE`'s `CUR_STEP_MAX`) indexes a new 128-entry
`RAT1_IDX_TABLE`/`RAT2_IDX_TABLE` (precomputed offline so raw=64 lands
EXACTLY on the unison entry — index 6 of 13 for `RAT1`, index 3 of 7
for `RAT2`), which gives the real table index, which then indexes the
actual ratio table (values unchanged). `ARPG` shifts by 21 (0-3, clamp
2) and `ARAT` needs no clamp at all (its table is exactly 8 entries) —
same kind of knob-range restriction `NUW-G8`'s `SHFT` already needed
relative to `GRAN`, see that machine's own DESIGN.md §6.2.

**`RAT1`/`RAT2` TRANSFORM FIXED TO `bipolar_q23` (2026-11-12, user catch:
"RAT1 and RAT2 are still not unipolar")**: the JSON above still declared
`RAT1`/`RAT2` as `unipolar_q23` even after the recentering fix just
above made them behave as centered/bidirectional knobs — a leftover
from before the recentering work, not updated when the behavior
changed. Fixed by switching both to `bipolar_q23` in `SYNRB.json`. The
raw-recovery math in the assembly changed to match: `bipolar_q23`
represents its value around the fixed point's zero rather than
`unipolar_q23`'s representation around its own range's bottom, so one
extra shift step and a re-centering add were needed — `asr #17,a,a`
(one bit coarser than the old `asr #16`) followed by `move #>64,x0` /
`add x0,a` to shift the recovered value back up into the same 0-127
raw range the `RAT1_IDX_TABLE`/`RAT2_IDX_TABLE` lookups already expect.
Verified by hand at the three boundary cases (raw=0, raw=64, raw=127)
that this reproduces the exact same recovered index as the old
`unipolar_q23`-based `>>16` extraction, so `RAT1_IDX_TABLE`/
`RAT2_IDX_TABLE` themselves needed no changes. Certified: MK1=2375,
MK2=2018, MK1 SRAM=2028 (all comfortably under the 3073/3000/3073
ceilings).

## 6. The wavetable: frame content, count, and the scan read

**SHELVED (2026-11-11), by explicit user request.** The data below
(frame layout, content, `FRAME_OFFSET_TABLE`) is still physically
present in `SYNRB.asm56k`, unused, kept for whenever this gets
revisited. The code path currently just reads frame 0 (pure sine)
unconditionally, ignoring `WAVE` entirely. History, for whoever picks
this back up: the frame-select math went through two real bugs (a
5-instruction `asl` shift-chain computing `frame_idx*33` that was never
independently verified beyond assembling cleanly, replaced with a
direct `FRAME_OFFSET_TABLE` lookup — fixed a "fully left OK, anything
past 10 sounds like shizbits" symptom) before STILL sounding broken
("robots dying") on a third listening pass. Whatever's still wrong at
that point was not found before the decision was made to shelve rather
than keep debugging blind — worth a fresh look (possibly a cross-frame
blend formula issue, or something in the two-frame addressing not yet
isolated) rather than assuming the two already-fixed bugs were the
whole story.

### 6.1 Frame count and content (first concrete proposal)

**8 frames**, each 33 Y-memory words (32 samples + 1 wrap word — the
real stride confirmed in `SYN-LA`'s own build, corrected from an
earlier 34-word guess). The real `SYN-LA` table region comfortably fits
~25 frames in its own memory budget, so 8 frames is cheap, not a
cycle/memory-driven compromise.

Content, forming the "sine → brighter/noisier" sweep `BRIEF.md`
describes, generated by an offline script (same "compute once, bake
into `.dc`" philosophy as the ratio tables — never computed live):

| Frame | Content |
|---|---|
| 0 | Pure sine |
| 1 | Sine + weak 2nd harmonic |
| 2 | Triangle (odd harmonics, 1/n²) |
| 3 | Triangle + weak 3rd/5th boost |
| 4 | Sawtooth (odd+even harmonics, 1/n) |
| 5 | Sawtooth, brighter (fewer harmonics rolled off) |
| 6 | Pulse/square-ish |
| 7 | Additive cluster with randomized partial phases — the "noisiest" end |

**Honest caveat, not yet solved**: at only 32 samples/frame with no
band-limiting or mip-mapping, the brighter frames (5-7 especially) WILL
alias at higher `BASE` pitches — a real wavetable synth normally solves
this with multiple band-limited copies per octave, which is real extra
memory/complexity this first draft doesn't attempt. Given this whole
project already has an established lo-fi aesthetic elsewhere (12-bit
capture, decimation), leaning into that rather than fighting it is the
proposed default — but this should be an informed choice once it's
actually heard, not a silently-accepted compromise.

### 6.2 Frame-select and blend, from `WAVE` directly

Unlike `SYN-LA`'s own envelope-gated, multi-voice frame-select (§ found
in disassembly, explicitly NOT being copied — see `BRIEF.md`), this is
deliberately simple:

```
once per block:
    scaled      = WAVE * 7          ; WAVE is Q23 unipolar [0, 1)
    FRAME_IDX   = floor(scaled)     ; 0..6 (frame pair: FRAME_IDX, FRAME_IDX+1)
    FRAME_BLEND = scaled - FRAME_IDX ; Q23 fractional remainder, the cross-fade weight
```

(`*7` because 8 frames gives 7 adjacent pairs to scan across — `WAVE=1.0`
would want `FRAME_IDX=7`, but Q23 unipolar's actual max is just under
1.0, so `FRAME_IDX` never reaches 7 in practice, leaving frame 7
reachable only as the "B" side of the last pair — fine, matches how
every other unipolar-scanned parameter in this project already behaves
at its top end.)

### 6.3 Per-sample read (back to the original design, after §3's second fix)

**History**: the first pitch fix (§3) briefly forced `x0` to always be
0, making the within-frame interpolation below a no-op and simplifying
it away. The second, actual fix restored real fractional accumulation
in `x0`, so the original two-reads-plus-interpolation design is back
and genuinely does something again (direct reuse of `SYN-LA`'s
confirmed idiom, as originally specified):

```
per sample:
    advance PHASE by CUR_STEP; split into integer i, fraction frac
    interpA = frameA[i] + frac*(frameA[i+1] - frameA[i])   ; 5-instr idiom
    interpB = frameB[i] + frac*(frameB[i+1] - frameB[i])   ; same idiom
    sample  = interpA + FRAME_BLEND*(interpB - interpA)
    write sample to Y:(R7)+
```

No amplitude multiply here — per `BRIEF.md`'s settled decision, the
Machinedrum's own AHD envelope handles amplitude, not this machine.

## 7. `ARAT`: discrete power-of-two block periods

8 values (index transform), following the project's own proven
cycle-cost precedent (discrete power-of-two periods beat continuous
derivations in both `NUW-TS` and `NUW-PT`):

```
1, 2, 4, 8, 16, 32, 64, 128   (RENDER blocks, 32 samples each)
```

At a typical real-time block rate for this hardware, that spans
roughly "near-instant re-hop" (1 block) up to a clearly-spaced,
rhythmically perceptible gap (128 blocks). Exact real-time mapping
(ms per block) needs this project's actual sample-rate constant, not
assumed here — doesn't change the table itself, only how it's described
in user-facing docs.

## 8. Cycle budget — REAL, measured, re-certified after §3's second fix

Full `mds-certifier.exe` exhaustive certification (`build.py SYN-RB`,
no `--draft`/`--quick`), current state (low-word `CUR_STEP`, real
within-frame interpolation restored):

**MKI = 3427, MKII = 2677, MKI SRAM = 2683**

Against the real per-track-for-16-tracks ceilings this project has
established (`refs/GOLD_STANDARD.md` §6: 3,000 MKII / 3,073 MKI):

- **MKII (2677) and MKI SRAM (2683)**: comfortably under.
- **MKI (3427): exceeds the 3,073 ceiling by 354 cycles.** Back to
  roughly the same situation as the very first certified build (that
  one was 3363/290-over) — the brief "high-word, no interpolation"
  experiment had pushed this down to 2482 by accident (dropping real
  work, not by being more efficient at the same job), and restoring
  the interpolation that's actually needed for correct pitch tracking
  brought the cost back with it. This is the honest, current state:
  not safe to assume on all 16 tracks on real MKI hardware, fine for
  lighter use. See the original §8 analysis (same likely cause: two
  independent `lua`-addressed table reads plus three applications of
  the 5-instruction interpolation idiom, every sample) if this needs
  trimming later.

## 9. What's still open

- **Needs re-testing by ear.** §3's fix addresses exactly the symptoms
  reported (every pitch-knob inaudible, `WAVE` appearing to change
  pitch) but hasn't been confirmed fixed by listening yet — this is the
  immediate next step, not a resolved item until it comes back from a
  real test.
- §6.1's wavetable content is a first proposal, not validated by ear —
  and the aliasing caveat there is a real, informed tradeoff, not
  something to silently discover later.
- §7's exact `ARAT` real-time feel (which of the 8 periods actually
  sound "near-instant" vs. "rhythmic") needs real listening, same as
  `NUW-G8`'s own `GRAN`/`GATE` ranges did — now that pitch tracking
  itself should actually work, this can finally be judged meaningfully.
- §3's `>>16` shift is a principled first estimate (derived from the
  firmware's own `sine.asm56k` convention + the table-size ratio), not
  a perfectly derived constant — this project doesn't have the "pitch"
  transform's exact numeric spec. If `BASE`'s usable range feels too
  coarse once re-tested, see §3's own note on why a bigger wavetable,
  not a smaller shift, is the right lever.
- The 8th parameter slot (Y+8) stays unused, by explicit instruction —
  revisit only after this machine has been heard working correctly.
- Not yet hardware-tested — certified and assembled (`SYN-RB.syx`
  exists, slot 1), but never flashed to a real Machinedrum this
  session.
- `BRIEF.md`'s own still-open items not restated here (final
  listening-based ratio-table tweaks, exact machine name) carry
  forward unchanged.
- §0's toolchain finding (branches need relocations too) -- DONE,
  2026-11-14: promoted to `USR-Machines/_authoring/Machines/GOTCHAS.md`
  (the "Relocations" section), along with every other cross-machine
  finding from this same day's sessions (DSP56300 instruction
  semantics, the real pitch formula, the recursive-oscillator
  technique and its three pitfalls, and the simulate-the-exact-
  instruction-sequence verification practice that caught them). Check
  that file before writing any new `.asm56k` machine.

## 10. Future: a dedicated Shepard-tone machine — a just-intonation group as its mathematical foundation

**Filed 2026-11-13, not current work.** This section is the starting
theory for the standalone Shepard-tone machine planned in the Current
State note at the top of this document (§3a has the full history of
why Shepard tones were tried *inside* SYN-RB and then pulled back out —
read that first). None of the math below is implemented; it's the
design foundation for whenever that separate machine actually gets
built.

### 10.1 The core idea

Rather than picking bounce-chain ratios from a hand-curated list (as
SYN-RB's own `RAT1_TABLE`/`RAT2_TABLE` do — §5), generate them from a
proper **multiplicative group** of just-intonation frequency ratios, so
every reachable pitch is provably a member of one well-defined,
mathematically closed set, no matter how long a random walk runs.

Starting from a frequency `f_A`, each step multiplies by a ratio drawn
from the group:

```
f_B = f_A * r1
f_C = f_A * r1 * r2
f_D = f_A * r1 * r2 * r3
```

Ratios can be chosen randomly, walking the pitch up or down through a
potentially infinite set — but because every ratio comes from the same
closed group, every resulting frequency is still a well-formed member
of it. This is the same shape as SYN-RB's own bounce chain (§4), just
with the *ratio set itself* given a rigorous algebraic foundation
instead of an ad-hoc curated list.

### 10.2 Constructing the group (5-limit)

The 5-limit just-intonation group:

```
G = { 2^a * 3^b * 5^c  :  a, b, c in Z }
```

closed under multiplication, contains the identity (1/1), and every
element has a multiplicative inverse. Familiar just-intonation
intervals are all members:

| Interval | Ratio |
|---|---|
| Unison | 1/1 |
| Minor third | 6/5 |
| Major third | 5/4 |
| Perfect fourth | 4/3 |
| Perfect fifth | 3/2 |
| Minor sixth | 8/5 |
| Major sixth | 5/3 |
| Major seventh | 15/8 |
| Octave | 2/1 |

Example: `3/2 * 5/4 = 15/8` (a fifth stacked with a major third lands
exactly on a major seventh); `(3/2)^-1 = 2/3`. Any sequence of such
multiplications/divisions stays inside the group, by construction.

### 10.3 Octave equivalence — why this matters specifically for Shepard tones

Notes an octave apart (or several octaves apart) are treated as the
same pitch class:

```
f1 ~ f2   iff   f1/f2 = 2^n, for some integer n
```

so `f ~ 2f ~ 4f ~ f/2`, and so on. This is exactly the property a
Shepard tone needs — octave-ambiguous perception is the whole effect
(compare SYN-RB's own abandoned Shepard mechanism, §3a, which built
octave-wrapping procedurally via `OCT_PHASE` and a `POW2_TABLE`; this
section proposes grounding the *same idea* in an actual algebraic
quotient instead).

Quotienting the group by the subgroup generated by 2 (`<2>`) collapses
every octave-equivalent class into one:

```
G / <2>  ≅  Z^2
```

i.e. every pitch class is identified by exactly two integers — the
powers of 3 and 5 — once octave information is thrown away. That `Z^2`
lattice is the actual pitch-class space a random walk would move
through.

### 10.4 A random walk, worked example

Choosing successive ratios from `{3/2, 2/3, 5/4, 4/5}`, one possible
walk:

```
f_A
f_B = f_A * 3/2
f_C = f_B * 5/4
f_D = f_C * 2/3
f_E = f_D * 4/5
```

This particular sequence happens to return exactly to `f_A` (the four
ratios' product is 1) — other sequences drawn from the same set walk
indefinitely through new pitch classes without ever repeating.

### 10.5 Extending beyond 5-limit

The same construction generalizes by adding more primes to the group:

| Limit | Primes included | Pitch-class lattice |
|---|---|---|
| 3-limit | 2, 3 | Z |
| 5-limit | 2, 3, 5 | Z^2 |
| 7-limit | 2, 3, 5, 7 | Z^3 |
| 11-limit | 2, 3, 5, 7, 11 | Z^4 |

Each added prime is an extra lattice dimension — a direct lever for
"how exotic/how rich" the reachable harmonic world is, analogous to
how SYN-RB's own `RAT2` table was deliberately chosen more exotic
(7-/11-/19-limit) than `RAT1`'s simpler one (§5) — except here the
*whole* ratio set for a given limit is generated from the group
structure itself, not hand-picked note by note.

### 10.6 The musical objective for that future machine

A Shepard-tone instrument built on this foundation would have: a
starting frequency; a defined set of permissible multiplicative ratios
(drawn from a chosen prime-limit group); random upward/downward walks
through it; an infinite, mathematically consistent pitch-class space;
octave equivalence so the space wraps around cleanly (no arbitrary
procedural fold/clamp needed — see SYN-RB's own §3/§3a history of bugs
in exactly that kind of procedural wrapping); and the prime-limit
itself as a tunable "how exotic" parameter.

**Suggested first concrete experiment**, not yet built: a small
standalone test that generates a random walk through the 5-limit
lattice (§10.2-10.4) and renders the resulting notes as Shepard tones
— i.e. prove the math sounds right in isolation before building it
into a full Machinedrum machine with its own bounce-chain/envelope/gain
mechanics layered on top.
