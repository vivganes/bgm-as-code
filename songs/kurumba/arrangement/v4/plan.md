# Arrangement plan: prototype v1 ("intimate")

Based on `analysis/notes.md`. The prototype covers the **whole 59.5 s recording** (the brief says to use the
whole take when it is shorter than ~60 s), plus a ~5 s instrumental tail.

## Tonal centre and tuning
- **Sa = A** (likely, not certain; see analysis). Drone: **Sa + Pa (A + E)**. That drone also suits the
  alternative reading (Sa = E, which would make the drone Sa + Ma), so it is a low-risk choice.
- The singer's pitch **rises ~60 cents** over the take (Sa ≈ A −30/−40 c early, ≈ A +25/+30 c at the end).
  Every backing layer follows a smooth **tuning curve** fitted per phrase (MIDI pitch bend for the
  FluidSynth layers, direct frequency for the synthesized tanpura). The vocal is **not** retuned.
- Melodic material available to the backing: S R G (m) P n. Dha is avoided, and so is Ma on sustained notes.

## Instruments (4 layers + vocal)
| Layer | Source | Role | Register |
|---|---|---|---|
| Tanpura | Python additive synthesis (moving "jawari" formant), strings P. S S S. | continuous grounding, free 4-pluck cycle ~3.6 s, not tied to a beat | A1–E2–A2 |
| Slow strings pad | GeneralUser GS #49 | open fifths / sparse chords, swelling with the emotional arc | low root + notes above the voice (E4–E5); middle left free |
| Piano (first half) → nylon guitar (second half) | GeneralUser GS #0 / #24 | piano: low root at phrase starts, soft rolled chord when the voice lands on Ga, single high "answer" notes in gaps. Guitar: one soft strum at each phrase start + one at the landing / mid-phrase | piano A1–E5, guitar A2–E4 |
| Flute (bansuri-like) | GeneralUser GS #73, with pitch-bend scoops (meend) | **only** in the one real rest (36.9–38.3 s) and the closing tail | A4–E5 |

No percussion in v1. The timing analysis found **no reliable beat**, only phrase-level regularity, so drums
would either force a grid on the voice or sound random. A phrase-anchored hand-drum is an option for v2.

## Timing: the backing follows the voice
All events are placed relative to **measured phrase starts and "landing" times** (when the voice settles
on its final note), not to a metronome. In the second half the guitar strums sit at each phrase start and
at the landing (question phrases) or midpoint (answer phrases), so they stretch with every phrase. Small
human offsets (±10 ms, ±4 velocity) come from a fixed random seed, so they are reproducible.

## Harmony and emotional arc (A = Sa)
| Time | Phrases | Voice | Backing |
|---|---|---|---|
| 0–1.8 | intro | – | tanpura alone, pad A5 fades in (gives Sa before the voice enters) |
| 1.8–20 | P1–P5 | descents from Sa' to Ga/Sa | pad **A5 / A** (adds C# only where the voice lands on Ga); piano low A at phrase starts, rolled A–E–C# on Ga landings, one soft high note in some gaps |
| 20.7–25 | P6 | climbs to Re', circles n | pad + piano move to **G** (komal Ni as root, the "♭VII" colour), strings swell |
| 25.6–30 | P7 | peak (Ga'), circles n R | **Em** (no D, to avoid clashing with the C#4 peak), strongest strings |
| 30.6–37 | P8 | long descent, hangs on low Re | back to **A5**, then **E5 (Pa pedal)** under the hanging Re |
| 36.9–38.3 | rest | – | strings dip; **flute answer R G R S** resolving into the voice's next Sa |
| 38.4–59.5 | P9–P16 | question (S n → ends n) / answer (P G m → ends P/G) pairs | guitar enters; question: A5 → **G** at the landing; answer: A5 or A; strings slowly open up over P13–P16 |
| 59.5–64.5 | tail | – | final A strum, flute closing phrase P G R S, pad and tanpura fade |

Deliberate silence: piano and guitar never play under held notes in the middle register. There are no
continuous arpeggios and no countermelody while the voice sings.

## Mix
Vocal untouched except an optional 75 Hz high-pass. Shared synthetic stereo reverb (~2 s) on all layers,
light on the vocal. Backing sits well below the vocal: level targets relative to the vocal's loudness are
tanpura −17 LU, pad −14 LU, piano/guitar −11 LU, flute −9 LU. Gentle 2.5 kHz dip on the backing bus.
Master to about −16 LUFS, true peak ≤ −1 dBTP, by gain only (no limiter).

## v2 changes (from your feedback on v1)
- **Flute** appears only in the 36.9–38.4 s rest. It now plays a soft, unhurried descent **R → S → n** (B4 A4 G4),
  starting on the last sung note (Re) and stopping on komal Ni, the note just before the Sa on which the voice
  re-enters. The dry note ends at 37.85 s, leaving a small near-silence (only a faint reverb tail, about −37 dBFS)
  before 38.36 s. It is 6 dB quieter, with gentler meend: a 20 c glide down into each note instead of a 45 c scoop up.
- **Ending**: the flute is removed. The strings hold A–E–A, and their top voice moves **E5 → C#5 (P → G)**
  while everything fades by 64.2 s. The guitar's last strum is softer.
- **Piano**: overall −3.5 dB, lower velocities (softer hammer timbre), −3 dB around 4.5 kHz, and the
  phrase-start bass dyads (1.8, 11.8, 20.7, 25.6, 30.6 s) moved from A1/G1 up to A2–E3 / G2–D3.
- **Video**: the picture fades to black at 59.1–60.0 s, "kurumba" (Georgia Italic) fades in at 59.9 s,
  holds, fades out by 63.7 s, and the screen stays blank to the end.

## v3 changes (from your feedback on v2)
- **Tanpura** 5 dB quieter (target −21 LU relative to the vocal, was −16) and less bright: the jawari
  formant boost was lowered from 4.0 to 2.5, so fewer buzzy upper harmonics compete with the voice in the
  opening. It now sits ~21 dB below the vocal at 1.8–11 s (v2: ~16 dB).
- **Pause figure** is played by a **plucked sitar** (GeneralUser GS #104) instead of the flute: R → S → n as
  B3 A3 G3 (36.92 / 37.28 / 37.62 s), in the voice's own register. The 2nd and 3rd notes slide down into pitch
  (40 c meend over 110 ms). The last note is damped at 37.90 s, and the tail is ~18 dB down by 38.3 s, before the
  voice re-enters at 38.36 s. It is still the only solo instrument, and only in that rest.

### v3 revision (in place, same version)
- **Sitar's last note** is no longer damped. It rings and fades out smoothly with an expression (CC11) curve
  from 37.66 s to 38.25 s: −9 dB at 37.9 s, −18 dB at 38.1 s, about −26 dB at 38.3 s. The voice re-enters at 38.36 s.
- **Guitar in the last two question/answer pairs (48.7–59.5 s)** steps back instead of getting fuller:
  - velocities 13 lower, which stays below the soundfont's brighter velocity layer
  - slower rolled strums (34 ms between strings) for a softer attack
  - no mid-phrase strum in the answer phrases
  - the top string dropped from each chord, because its sharp attack sat in the voice's presence range
  - guitar level target −1.9 dB, so the first two pairs stay where they were
  - result: about 5.8 dB lower on average and 4.8 dB lower at peaks in that section

## v4 changes (from your feedback on v3)
- **Strings quieter, especially in the middle (21–36 s).** In v3 the pad swelled about 6.5 dB into the P6–P7
  climax. Now it rises only about 2.5 dB, and the long P8 descent (33–36 s), where the voice is low and soft,
  is held down. The pad's level target dropped from −14 to −17.5 LU, and its EQ dip at 1–4 kHz is wider and
  deeper (−2 dB at 1.2 kHz, −4 dB at 2.8 kHz), which leaves room for the voice's presence range.
  Measured pad level relative to the voice: 21–30 s went from −10…−13 dB to −15…−17 dB, and 33–36 s went
  from −8 to −13 dB.
- **The voice leads the whole track.** The other layers moved back too: tanpura −1.5 dB, piano −1.5 dB,
  guitar −1.6 dB (plus 1 dB more cut at 2.5 kHz). The vocal is now 13.1 LU above the backing.
  The vocal itself is not processed beyond the existing 75 Hz high-pass.
- **Rest figure on violin** (GeneralUser GS #40) instead of sitar. It keeps the same notes, R → S → n (B3 A3 G3)
  at 36.90 / 37.26 / 37.62 s. The notes are now bowed legato: each one overlaps the next by 40 ms, a light
  30 c slide leads into the 2nd and 3rd notes, the bow swells in over 150 ms, and the last note fades out by
  38.25 s, before the voice re-enters at 38.36 s.
