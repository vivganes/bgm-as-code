# Analysis: `my_song.mp4` (a cappella vocal)

Produced by `analysis/analyze.py` (pYIN pitch, held notes, phrases, plot) and `analysis/phrases.py`
(per-phrase tuning and scale degrees). Data: `pitch.csv` (10 ms frames: f0, voicing probability, RMS,
pitch slope), `annotations.json` (held-note segments and phrases), `phrases.json` / `phrases.txt`
(per-phrase Sa offset and degree summary), `pitch.png`.

## Recording
- Phone video, AAC 48 kHz stereo, **59.52 s**. Both channels are identical (mono source).
- Peak −2.5 dBFS (true peak −2.5 dBTP), **no clipping**. The level is already heavy and even: RMS −14 dB,
  loudness range only 4.6 LU, consistent with the phone's automatic gain and compression.
- Very quiet background (≈ −65 to −70 dB in the rests) with little audible room sound in the
  measurements. Digital silence 0–0.5 s, low noise 0.5–1.6 s, voice enters at **1.79 s**.
- The voice continues to the last 50 ms of the file (ends on a held Pa at 59.47 s).

## Pitch range and tuning
- Range ≈ **A2–C#4** (5th–95th percentile C3–B3): a low-to-mid male range.
- **Tonic (Sa): A, likely but not certain.** A scale grid (S R G m P D n) fits best with Sa = A at
  ±36 cents RMS. The alternatives are close: G 38.5, E 39.4, D 39.7. Musical evidence for A: phrases begin on
  upper Sa (A3) and descend to Ga (C#3) or lower Sa (A2), and A is the most-held pitch class. Alternative
  reading: **Sa = E** (the second half dwells on E). The A + E drone used in the arrangement fits both readings.
- **Pitch drift: the singer rises ~60 cents over the take.** Fitted Sa offset relative to A440 equal temperament:
  0–20 s ≈ −29 c, 20–37 s ≈ −40 c, 38–49 s ≈ −10 c, 49–60 s ≈ +25 c. This is normal for unaccompanied
  singing. The backing follows a smoothed per-phrase tuning curve instead of fixed A440.
- Degree usage (drift-corrected): **S, n (komal Ni), R, G, P** dominate. m (Ma) mostly appears inside
  glides, and D (Dha) is almost absent. Characteristic descent **S' n (D) P m G** suggests a Khamaj-like
  or Mixolydian colour. This is **not** a raga identification: pitch classes alone cannot establish one.
- The komal-Ni region is wide (~950–1050 c) and moves with ornamentation. Treat it as an inflected note
  and do not double it with long sustained backing notes.

## Ornamentation vs held notes
Only ~60% of confident voiced frames are "steady" (pitch slope < 3 semitones/s), and only 31 segments are
held ≥ 120 ms. The singing is mostly **glides, gamaka-like oscillations and slides between notes**. Longest
held notes: Ga (C#3) at 9.7 s (0.47 s), Re' (B3) at 22.4 s, Pa (E3) at 58.4 s. Vibrato on held notes is
small (2–10 c standard deviation). Pitch-tracking errors appear as isolated jumps at phrase ends and breathy
onsets (grey, low-confidence points in `pitch.png`); they were excluded from tuning estimates.

## Phrases (gap > 0.3 s; times in seconds, degrees relative to Sa = A, drift-corrected)
| # | start–end | content | lands on |
|---|---|---|---|
| P1 | 1.79–5.45 | S' n P m G … | low S |
| P2 | 5.94–8.80 | S' n N g G | Ga (C#3) |
| P3 | 9.18–11.08 | held Ga | Ga → R |
| P4 | 11.77–16.12 | S' n G P m, descends | low g/R |
| P5 | 16.47–20.12 | S' G n | Ga |
| P6 | 20.68–25.16 | **climb** to R', circles n | n |
| P7 | 25.59–30.22 | **peak** (G' ≈ C#4 at 27.4 s), n R S | n |
| P8 | 30.59–36.87 | long descent | **low Re (B2), left hanging** |
| — | 36.87–38.36 | **only real rest** (1.5 s) | |
| P9–P16 | 38.36–59.47 | **question/answer pairs**: odd phrases S n → land on n (G3); even phrases P G m → land on P, G or m | |

Structure: lines 1–8 form a slower, descending first section with its climax at P6–P7. The second section
(P9–P16) is more regular and repetitive, possibly a different line of the song or a refrain.

## Rhythm
- Syllable onsets were taken from level dips (consonants). Beat-grid fitting over 0.45–0.8 s periods
  scored **no better than shuffled onsets** in either half: **no reliable steady beat**.
- Phrase-level regularity exists in the second half: phrase starts alternate ~2.8 s / ~2.3 s, so each
  question+answer pair lasts **5.0–5.2 s**. librosa's tempo guess (95 BPM, 8 beats ≈ 5.1 s) is
  consistent with this, but unconfirmed.
- Conclusion: **phrase-anchored, free accompaniment** (events placed at measured phrase starts and landing
  times), no metronomic percussion in v1. If you can tell me the song's taal or tempo feel, a light
  pulse could be added in the second half.
