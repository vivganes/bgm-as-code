# bgm-for-vocals

Arrange an original, restrained backing track around an **a cappella recording**: the backing follows the
singer's own timing and pitch drift instead of forcing the voice onto a click or retuning it. Built for Indian
film-song style singing (tanpura drone, sparse strings, piano or guitar, a few melodic answers in the rests),
but the parts are general.

Everything runs locally: Python + FFmpeg + FluidSynth + a free General MIDI soundfont. Nothing is uploaded.

## How it works
1. **Analyze** the vocal: pYIN pitch contour with confidence, held notes vs glides, phrases and rests,
   tonic candidates, and a **per-phrase tuning curve** (unaccompanied singers drift; one recording here
   rose ~60 cents in a minute).
2. **Arrange** by hand, per song: a small Python file places notes relative to the measured **phrase
   starts and landing times** (when the voice settles on its final note), so the backing stretches with
   the singing. All randomness is seeded, so renders are reproducible.
3. **Render**: instruments via FluidSynth, with pitch bends that follow the tuning curve; a synthesized
   tanpura; shared synthetic reverb on the backing (the vocal stays exactly as recorded); per-layer loudness targets relative to the vocal; master to −16 LUFS
   with true-peak headroom; stems that sum to the mix; optionally the mix back on the original video with a
   title-card ending.
4. **Check**: the **voice-first rule** (the vocal must lead the whole backing by at least 13 LU overall and by
   9 dB in every sung phrase; see `CLAUDE.md`), loudness, true peak, sample-accurate vocal sync, clashes between held vocal notes and backing
   notes, decodability, and a plot of levels and notes against the voice. These are measurements. Listening
   is still the real test.

## Layout
```
bgm/                       reusable package
  analysis.py              pitch / held notes / phrases / tonic candidates / tuning curve; Performance
  arrangement.py           Arrangement (note, strum, roll, held_chords, tanpura_pattern) and MIDI building
  tanpura.py               additive tanpura synthesis ("jawari" formant)
  render.py                version -> MIDI -> FluidSynth/synth -> mix -> files -> checks -> video
  mix.py, checks.py, media.py, config.py, song.py
  templates/               song.toml and a starter arrangement for new songs
songs/<slug>/              one folder per song
  song.toml                tonic, seed, tail, loudness, video ending, ...
  versions/vN.py           the bespoke arrangement of each version
  analysis/                pitch.csv, pitch.png, phrases.txt, notes.md, ...
  arrangement/vN/          plan.md, arrangement.mid, events.csv
  input/, output/          recording and renders (git-ignored)
instructions.md            the original project brief
```

## Setup
Uses Python 3.12 (3.11+ for `tomllib`; the pinned packages were tested on 3.12). [uv](https://docs.astral.sh/uv/)
fetches that Python for you if the system has a different one.

**Windows**
```bash
uv venv --python 3.12 .venv              # or: python -m venv .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
.venv/Scripts/python.exe -m bgm setup    # FluidSynth + GeneralUser GS soundfont into tools/
```
FFmpeg must be on PATH.

**Linux (Ubuntu/Debian)**
```bash
sudo apt install ffmpeg fluidsynth fontconfig fonts-liberation
curl -LsSf https://astral.sh/uv/install.sh | sh      # if uv is not installed yet
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
source .venv/bin/activate                            # then `python` below is the venv's
python -m bgm setup                                  # GeneralUser GS soundfont into tools/, checks the tools
```
On macOS use `brew install fluid-synth ffmpeg` instead of apt. Everywhere, you can point to your own tools with
`BGM_FLUIDSYNTH` and `BGM_SOUNDFONT`. The video title font defaults to Georgia Italic on Windows and to a serif
italic found by fontconfig elsewhere. Set `font` in `song.toml` `[video]` to choose a specific file.

## A new song
```bash
python -m bgm new my-song path/to/recording.mp4   # copies it, extracts audio, analyzes, picks the best-fit tonic
# read songs/my-song/analysis/phrases.txt + pitch.png, check the tonic (python -m bgm analyze my-song --tonic E)
# edit songs/my-song/versions/v1.py   (starts as a generic tanpura + strings draft)
python -m bgm render my-song v1                    # audio only: writes songs/my-song/output/v1/ (no video)
python -m bgm video my-song v1                     # only after the singer approves the mp3
python -m bgm inspect my-song v1                   # levels-over-time + notes-vs-voice plot
```
For each round of feedback, copy `versions/v1.py` to `v2.py`, edit it, and set `current_version` in
`song.toml`. Earlier versions stay renderable. `songs/kurumba/versions/v3.py` is a complete worked
example, covering chords from phrase landings, gap answers, rolled strums, meend via pitch bend, and fades
via expression.

### Arrangement file contract
```python
INSTRUMENTS = {            # mix order; keys documented in bgm/render.py
    "tanpura": dict(kind="tanpura", program=104, sa_note=45, target=-21.0, send=0.18),
    "pad":     dict(program=49, expression=[(0, 0), (2, 66), ...], eq=[(2500, -2, 1)], target=-14.0, send=0.30),
}
def arrange(a, perf, song):   # a: bgm.arrangement.Arrangement, perf: bgm.analysis.Performance
    P = perf.P                # P[i] = dict(start, end, dur, land) for phrase i (1-based)
    a.held_chords("pad", [(0.2, P[2]["land"] - 0.4, "A5"), ...], {"A5": [45, 64, 69]})
    a.strum("guitar", P[9]["start"], [45, 52, 57, 64], vel=50, dur=2.0)
```
All times are seconds on the original recording's timeline (t = 0 is the start of the source file).

## Sound sources and licenses
- [GeneralUser GS](https://github.com/mrbumpy409/GeneralUser-GS) by S. Christian Collins: free for any
  music production. It is downloaded by `setup`, not redistributed here.
- [FluidSynth](https://github.com/FluidSynth/fluidsynth) (LGPL-2.1), downloaded by `setup` on Windows.
- The tanpura, the water-drop plops (`bgm/drops.py`) and the reverb are synthesized in code: no samples.

## Limitations
- General MIDI instruments set the quality ceiling. A better SoundFont can be swapped in per instrument
  (`soundfont=` in the instrument spec).
- Tonic, raga-like character and meter can only be estimated. The tools print the evidence, and the
  decisions are yours.
- Arrangements are deliberately hand-written per song. The package automates analysis, rendering and
  mixing, not taste.

## License
The code is under the [MIT License](LICENSE). The GeneralUser GS soundfont and FluidSynth keep their own licenses (see above).
