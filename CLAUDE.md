# Project rules (apply to every song and every version)

The brief is `instructions.md`; how the code works is in `README.md`. The rules below are standing decisions
from the singer's feedback, and they take priority over defaults.

## 1. The voice is the clear, loud, dominant presence
The singer's voice must always be the clearest and most prominent sound in the mix. The backing supports it
and never competes with it, including at the arrangement's emotional climax.

- **Measured thresholds** (`bgm/checks.py`, printed after every render):
  - the vocal is at least **13 LU** above the whole backing (integrated loudness)
  - the vocal is at least **9 dB** above the whole backing inside **every** sung phrase
  - a `VOICE-FIRST WARNING` line means the version is not finished: fix it before delivering
- **Starting level targets**, in LU relative to the vocal, from kurumba v4: tanpura −22.5, strings/pad −17.5,
  piano −16.5, guitar −14.5, a solo answer played only in a rest −12.5. Go quieter if needed, not louder.
- **Strings/pads**: keep swells gentle, about +2 to 3 dB at most while the voice sings (a +6.5 dB climax swell
  was "too loud"). Hold them down where the voice is low or soft. They may come forward only in rests and after the
  voice ends. Keep a 1–4 kHz presence dip on them, e.g. `eq=[(1200, -2, 0.9), (2800, -4, 0.8)]`.
- Make room **in the backing**: arrangement, gain, EQ, register, sparser parts. Never get there by
  processing the vocal (see rule 2).
- When a new version changes levels, compare the per-phrase margins with the previous version and report them.

## 2. The voice stays exactly as recorded
The singer does not want listeners to think the voice was edited to sound better. In the mix the vocal is the
original recording, unchanged apart from one overall volume change (the master gain to −16 LUFS).
- **No reverb or echo on the voice**: `vocal_send = 0`. Reverb on the backing is fine.
- **No filtering**: `vocal_highpass_hz = 0`. No EQ, compression, de-noising, limiting or pitch/time changes.
- **Keep the recorded channels**: a stereo phone recording stays stereo (`bgm/render.py` no longer folds it to mono).
- These are the defaults in `bgm/render.py` and `bgm/templates/song.toml`. Mention any change that touches the
  vocal, even volume. (Learned on vinmeen-vidhayil v1, where a 0.11 reverb send and the mono fold were audible.)

## 3. No video until the singer approves the audio
`python -m bgm render` makes audio only (wav + mp3). Never run `python -m bgm video <song> [version]` until the
singer has listened to the mp3 and approved it. If they ask for changes, make a new version and render audio again.

## 4. Video: fade in from black, fade out to black (default, not a hard rule)
- The picture fades in from black at the start and is fully visible about 0.3 s before the voice enters.
  `fade_in_dur` sets the length: by default 0.3–1.2 s, taken from the first phrase start.
- The picture fades to black just as the voice ends (`fade_start`, default: vocal end − 0.4 s), then an
  optional title appears on black.
- These are defaults in `bgm/render.py`. Keep them unless the singer asks otherwise, and override per song in
  `song.toml` `[video]` (e.g. `fade_in_dur = 0` when the video's own opening must stay sharp).
