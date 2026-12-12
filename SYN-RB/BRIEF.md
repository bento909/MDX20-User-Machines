# SYN-RB (working name) — Design Brief

## The idea in one sentence

A from-scratch synth voice (not a neighbour-capture effect) whose pitch
doesn't just hold a single note per trig — it bounces through a short
chain of compounding ratio multiplications, each hop gated by chance,
over a tone that scans continuously through a wavetable.

## What it should sound and feel like

Trig it, and the base note sounds first. Then, at a rate set by `ARAT`,
it hops to a new note: not the base note times some fixed interval, but
the *current* note times either `RAT1`'s or `RAT2`'s ratio — which one
is a `PROB`-weighted coin flip every single hop, same bipolar idiom as
`NFX-BO`'s `RVRS`: dial hard left, every hop uses `RAT1`; hard right,
every hop always uses `RAT2`; dead center, it's a fair 50/50 pick each
time, independently, so a two-hop trig could land on `RAT1` twice,
`RAT2` twice, or either order. `ARPG` caps how many hops happen at all
this trig (0, 1, or 2) — that part is NOT probabilistic, every `ARAT`
tick up to that ceiling always produces a hop, `PROB` only decides which
ratio it uses. So the pitch doesn't arpeggiate through a fixed scale —
it *compounds*, each hop built on the last, with `ARPG`/`ARAT` setting
how far and how fast it climbs and `PROB` coloring which flavor of hop
it tends to take — and because both ratio axes are allowed below 1.0 as
well as above (see "The ratio table" below), a hop can genuinely pull
the pitch *down* as easily as push it up: this is a real bounce, not
just a climb at varying speeds. Underneath all of that, `WAVE` continuously
morphs the oscillator's own timbre — a smooth scan through a small set
of waveform shapes, not a stepped bank switch. Amplitude shaping itself
is left to the Machinedrum's own per-track AHD envelope rather than
anything `SYN-RB` computes — this voice outputs a steady, undecayed
tone and lets the track-level envelope do the shaping, same reasoning
`NUW-G8` already settled on.

## Signal flow

1. **Trig happens.** The current note resets to `BASE` (this is "note
   1"). The bounce-chain step counter resets to 0. The arp clock
   (a countdown, measured in RENDER blocks) reloads to `ARAT`'s period.
2. **The bounce clock.** Once per RENDER block, the arp-clock countdown
   decrements. When it hits zero — and only if the step counter hasn't
   already hit `ARPG`'s ceiling — a hop always happens: the machine
   draws its random generator, compares it against a threshold derived
   from `PROB` (`p(RAT1) = (1-PROB)/2`, same bipolar formula as
   `NFX-BO`'s `RVRS`), and picks `RAT1` or `RAT2` accordingly. The
   current note is multiplied by whichever ratio won the draw, the step
   counter advances, and the oscillator's phase step is recomputed from
   the new note. The clock then reloads to `ARAT`'s period for the next
   hop. Each hop's draw is independent — the same ratio can win twice in
   a row.
3. **The ratio table — hand-curated, not mechanically generated.** Early
   drafts of this brief considered mechanically walking a signed power
   series (fifths-axis/thirds-axis) across the dial's full 128 steps, but
   that was dropped: a value being mathematically well-defined (every
   integer power of 3 or 5 reduces to *some* exact rational) isn't the
   same as it being musically worth landing on, and letting raw math fill
   every dial position risks obscure, un-auditioned fractions purely to
   use up resolution. Instead, both tables are short, deliberately
   curated lists — explicitly inspired by how Aleksi Perälä/Grant
   Wilson-Claridge's **Colundi Sequence** is built (128 resonant values
   chosen by ear/experimentation, drawing on a mix of familiar and
   "exotic" higher-prime justly-tuned ratios, not systematic generation).
   Every entry on both tables is still an exact rational fraction (so the
   no-beating guarantee is just as strict for the exotic entries as the
   familiar ones), and both tables are symmetric around unison so hops
   genuinely go down as often as up (see Settled design decisions for
   the actual values).
   - **`RAT1`** (13 values, 6 reciprocal pairs + unison): grounded 3-/5-
     limit intervals with two deliberately different exotic flavors
     mixed in (7-limit and 13-limit) rather than leaning on just one —
     `3/4, 4/5, 5/6, 6/7, 8/9, 12/13, 1/1, 13/12, 9/8, 7/6, 6/5, 5/4, 4/3`.
   - **`RAT2`** (7 values, 3 reciprocal pairs + unison): deliberately the
     more exotic of the two dials, spanning 7-, 11-, and 19-limit —
     `5/7, 8/11, 16/19, 1/1, 19/16, 11/8, 7/5`.
   - The Machinedrum's own display almost certainly can't show a custom
     string like "7/11" per knob position (no per-value label field
     exists anywhere in this project's parameter schema, and the
     hardware display is understood to just show a number) — so a
     human-readable lookup chart in this machine's `README.md`/
     `DESIGN.md` is the real reference, same as any other non-obvious
     `index`-mapped dial in this project.
4. **The tone itself.** A phase accumulator reads a wavetable made of a
   handful of waveform frames. `WAVE` picks a continuous scan position
   across that table: which two adjacent frames to read, and how much to
   cross-fade between them. Within each frame, the oscillator also
   linearly interpolates between neighboring samples at the phase's own
   sub-sample position. So every output sample is built from two levels
   of blending — within a frame (from pitch) and across frames (from
   `WAVE`) — giving a genuinely smooth timbral sweep rather than a
   stepped bank of alternate waveforms.

## The knobs (first draft — 7 of 8 slots used)

| Knob | What it controls |
|---|---|
| **BASE** | Base oscillator frequency — the starting note every trig. |
| **RAT1** | One of 13 curated ratios (grounded JI + two exotic flavors, see "The ratio table") — multiplies the current note whenever a hop's `PROB` draw picks it. |
| **RAT2** | One of 7 curated, deliberately exotic ratios (7-/11-/19-limit) — multiplies the current note whenever a hop's `PROB` draw picks it instead of `RAT1`. |
| **PROB** | Bipolar: which ratio each hop uses. Hard left = always `RAT1`, hard right = always `RAT2`, center = 50/50, independently redrawn every hop (same formula as `NFX-BO`'s `RVRS`). |
| **ARPG** | Ceiling on how many hops happen this trig: 0 (base note only), 1, or 2. Not probabilistic — every `ARAT` tick up to this ceiling always produces a hop. |
| **ARAT** | How often (in RENDER blocks) each hop happens, while the chain hasn't hit `ARPG`'s ceiling. |
| **WAVE** | UPDATED 2026-12-10, see DESIGN.md's own current-state entry — not a wavetable scan (that was never built before the oscillator was replaced). Now a SECOND rotation at a harmonic ratio (2..9) of the main voice, blended in Lissajous-style: progressively more loops/harmonic complexity as the dial increases. |

7 of 8 slots used. The 8th is genuinely open — likely something specific
to the synth voicing itself rather than a generic envelope/mix knob, see
open decisions below.

## Settled design decisions

- **Pure synth voice, not an effect**: no neighbour-track capture, no
  dry/wet blend — closer kin to the shelved `SYN-PX` than to the NUW/NFX
  family. Reuses `SYN-PX`'s own oscillator phase-accumulator and 24-bit
  Galois LFSR (`$c20001` taps) wholesale rather than re-deriving them.
- **Compounding, not classic arpeggiation**: each hop multiplies the
  *current* note, not the base note — a full 2-hop bounce is
  `BASE * {RAT1 or RAT2} * {RAT1 or RAT2}` (either ratio can win either
  hop, independently), not two independent offsets from the root. This
  is the whole point of the "bounce" idea and shouldn't be flattened
  into a simpler fixed-scale arp during implementation.
- **`PROB` picks WHICH ratio, not WHETHER a hop happens**: resolved from
  the original "each ratio's own probability" phrasing. Rather than two
  independent per-ratio probabilities (doesn't fit the slot budget) or a
  single hit/miss gate (loses the "each ratio note's own probability"
  framing), `PROB` is a bipolar RVRS-style dial choosing between `RAT1`
  and `RAT2` on every hop, independently redrawn each time. `ARPG`+
  `ARAT` alone control how many hops happen and how often — that part is
  deterministic, not gated by chance at all.
- **Ratio dials are stepped and hand-curated, not mechanically
  generated**: `RAT1` (13 values) and `RAT2` (7 values) each pick one
  exact entry from their own short, deliberately-chosen table (see "The
  ratio table" in Signal flow) rather than scanning continuously or
  mechanically filling all 128 raw dial positions with systematically-
  generated values. Every entry is still exactly rational (no beating),
  and both tables are symmetric around unison so either dial can
  independently push pitch up or down.
- **Curation philosophy borrows from Colundi, not from raw math**:
  mathematically well-defined isn't the same as musically worth
  including — confirmed directly against Aleksi Perälä/Grant Wilson-
  Claridge's own stated Colundi methodology (curated by ear/
  experimentation, not generated). `RAT1`/`RAT2` deliberately include a
  spread of prime limits (3, 5, 7, 11, 13, 19) rather than leaning on one
  exotic flavor, same reasoning.
- **Wavetable mechanism is real precedent, not invented**: disassembly of
  the stock Elektron `SYN-LA` machine (never previously read in this
  project) confirmed it does exactly this two-level interpolation —
  within-frame by phase, cross-frame by a scan position — at a real,
  presumably in-budget per-sample cost. `SYN-RB`'s `WAVE` reuses that
  mechanism directly rather than inventing a cheaper or more expensive
  alternative from scratch.
- **No onboard amplitude envelope**: unlike `SYN-PX` (which predates
  relying on this), `SYN-RB` does not compute its own decay/envelope at
  all — the Machinedrum's own per-track AHD envelope handles amplitude
  shaping, same reasoning already settled for `NUW-G8`. This also frees
  the 8th parameter slot rather than spending it on something the
  hardware already provides.

## Still open for the design pass (not yet settled)

- **The 8th slot**: genuinely unused for now (not a placeholder knob
  this time). Amplitude/decay is off the table as a candidate — that's
  the hardware AHD envelope's job. Current thinking leans toward
  something specific to the synth voicing itself rather than a generic
  knob, but nothing's settled yet.
- **Final listening-based tweaks to the curated ratio lists**: the 13/7
  values above are a reasoned first pass (prime-limit variety, symmetric
  up/down coverage), not yet validated by ear — swapping individual
  entries once there's real audio is expected, not a sign anything's
  wrong with the current list.
- **Wavetable frame count/content**: how many frames, what waveforms —
  not yet chosen. The read/blend *mechanism* is settled (see above) and
  the follow-up disassembly pass reported back: frame stride in
  `SYN-LA`'s own build is **33 words** (32 samples + 1 wrap word, not 2
  — corrects the earlier guess), and its table region spans roughly 857
  Y-memory words with no declared frame-count constant found, bounding
  it to **~25-26 frames max** by raw space alone (not a confirmed
  musically-used count). That's a useful memory-budget data point — it
  confirms even a generous frame count (16+) costs nothing significant
  — but SYN-LA's own frame-*select* mechanism (an envelope-gated,
  multi-voice computation specific to its 4-voice LA architecture,
  recomputed every RENDER block, not a simple per-trig knob read) is
  NOT something `SYN-RB` should copy: `WAVE` stays a direct, simple
  dial-driven scan position, only the read/interpolate/cross-fade math
  is borrowed. Frame count/content itself is still unchosen.
- **`ARAT`'s actual periods**: needs picking against a real tempo once
  there's something to listen to — likely a small set of power-of-two
  block counts, following the project's own proven cycle-cost precedent
  (discrete, power-of-two rate selection beat continuous derivations by
  ~5% in both `NUW-TS` and `NUW-PT`).
- **Cycle budget**: not yet estimated end-to-end. The wavetable read
  alone costs roughly 13-15 instructions/sample by the real `SYN-LA`
  precedent; the bounce-chain logic adds a once-per-block LFSR draw and
  compare. Every machine actually built in this project so far has
  landed 2-3x over the real certifier ceiling versus stock machines
  staying comfortably inside it — worth measuring early in the DESIGN.md
  pass rather than discovering it late.
- **Machine name**: `SYN-RB` is a placeholder (Ratio-Bounce), not a
  final decision.

## Future sibling idea (not this machine, noted so it isn't lost)

A golden-ratio-bent sibling: same bounce architecture, but built around
φ (≈1.618) instead of rational JI ratios. Deliberately the opposite
design philosophy from `SYN-RB` — φ's continued fraction is `[1;1,1,1,
...]`, the slowest-converging (hardest to approximate by small
integers) of any number, so a φ-based voice would beat *maximally and
irreducibly* on purpose, rather than never. A good contrast piece for
the lineup once `SYN-RB` itself is working.
