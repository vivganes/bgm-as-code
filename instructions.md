# Project brief: Arrange music around my singing

## Goal

Act as my one-song music arranger, audio engineer and coding collaborator. I will provide a phone recording of myself singing an Indian film song without instrumental accompaniment. Produce a musically pleasing, original accompanying arrangement that follows my actual performance and preserves my voice.

This is a creative experiment, not a product or a multi-agent system. Write whatever one-off code is useful for this recording. Do not build a generic pipeline, web app, agent framework or elaborate infrastructure. Prioritize the sound of the finished track over the elegance of the code.

## Getting started

I will place my original vocal recording (WAV, M4A, MP3 or similar) alongside this brief. I may also provide the song title, language, desired mood, instrument preferences or a reference recording I have permission to use. Treat these as helpful context, not mandatory inputs.

- Inspect the input audio and the available software, packages, instruments and sample libraries.
- Ask for only essential missing information. Otherwise choose sensible defaults and proceed.
- Work locally where practical; never send my voice to external services without permission.
- Keep the original audio untouched. Work on copies.
- Before installing large libraries, downloading large sample collections, using paid services or accessing external audio, explain the need and obtain approval.

## 1. Understand this performance

Use appropriate audio tools rather than guessing the notes from the song title.

- Inspect recording duration, sample rate, clipping, noise, room sound and silence.
- Extract a voiced pitch contour with confidence information (e.g., pYIN, CREPE, or another available monophonic pitch tracker).
- Estimate tonic (Sa), likely scale or raga-like characteristics, tuning offset, pitch range and stable melodic notes. Do not assume Western major/minor or claim a raga identification from pitch classes alone.
- Distinguish sustained notes from slides, gamakas, vibrato, breaths and pitch-tracking errors.
- Find phrase boundaries, rests, repeated sections, and potential downbeats. A cappella beat detection is uncertain; infer timing from phrasing and use manual annotations where necessary.
- Determine whether a steady beat, variable tempo map or freer accompaniment is appropriate.
- Save a concise analysis report, note/phrase annotations and a pitch-versus-time plot if useful. Mark uncertainty instead of inventing precise results.

If tonic, meter or alignment remains genuinely ambiguous, ask me for a short clarification or render two small alternatives rather than blocking the entire project.

## 2. Design an arrangement for this recording

Choose a restrained musical direction suited to the singing. Unless I specify otherwise, start with an intimate Indian film-inspired arrangement.

Possible palette:
- A quiet drone or warm pad for tonal grounding.
- Soft piano, acoustic guitar, or sparse strings for harmonic support.
- Subtle bass where appropriate.
- Light tabla, hand percussion or understated drums if the phrasing supports a pulse.
- Bansuri-like flute, plucked strings or another melodic instrument for occasional responses in vocal gaps.

These are options, not a requirement to use every instrument. Start with 2–4 layers. Avoid continuous chord changes, busy drums, generic MIDI arpeggios and countermelodies competing with the voice.

Write a brief arrangement plan explaining the instruments, tonic, rhythm, harmony, phrase-level changes and emotional arc. Use the actual vocal contour and stable notes to guide harmony. Favor pedals, drones, open intervals and sparse voicings when conventional triads clash with ornamentation or modal character. Leave deliberate silence.

Create original accompaniment rather than transcribing or replicating the original film soundtrack's instrumental parts.

## 3. Implement and render a short prototype

Select a representative 30–60 second section, ideally containing a complete phrase, a pause and a dynamic change. If the recording is shorter, use the whole recording.

Use one-off Python scripts and any suitable existing tools. Possible choices (not mandatory):
- FFmpeg or soundfile for decoding and audio I/O.
- NumPy, SciPy, librosa or CREPE for analysis.
- pretty_midi, mido or music21 for symbolic notes.
- FluidSynth with a licensed SoundFont, an SFZ-compatible sampler, or available DAW/virtual instruments for actual instrument sounds.
- FFmpeg, Python DSP or a DAW for mixing.

Check what is really installed and available before committing to a toolchain. MIDI is performance data, not audio. Use good licensed samples where possible; a basic General MIDI soundfont is acceptable for a proof of concept but not a quality ceiling. Avoid replacing everything with bare sine waves without explaining the limitation.

Represent note events using explicit timing (seconds or a tempo map), duration, pitch, velocity, articulation and dynamics. Keep intentional swing or human variation subtle and reproducible. Use realistic note ranges and playable phrasing.

The accompaniment must follow my voice, not force my voice to follow a metronome. Avoid quantizing, autotuning, time-stretching or resinging my original vocal unless I request it.

## 4. Mix and check

- Align every rendered layer to the original audio timeline; account for any crop offset, sampler latency or leading silence.
- Apply only gentle, optional vocal cleanup and keep a dry vocal version.
- Keep vocals clearly in front. Use arrangement, gain, EQ, panning and light reverb to make room; avoid overprocessing.
- Check duration, sync, clipping/true-peak headroom where measurable, excessive loudness, obvious discontinuities, timing conflicts and sustained harmonic clashes.
- Listen to the render if the environment genuinely supports audio perception. Otherwise say explicitly that you can analyze signals but cannot judge the subjective musical result directly. Do not pretend to have listened.
- Export playable audio and verify it decodes successfully. A MIDI file alone does not count as a finished prototype.

## 5. Deliverables

Use a simple project layout, adapting to the existing folder if needed:

    input/                       # original vocal (or leave original where supplied)
    analysis/
        notes.md
        pitch.csv
        pitch.png                # if useful
    arrangement/
        plan.md
        arrangement.mid          # if MIDI is used
        render.py                # and any necessary one-off scripts
    output/
        prototype_mix.wav        # combined voice + backing
        prototype_mix.mp3        # convenient listening copy
        prototype_backing.wav    # instrumental only
        stems/                   # separate instrument audio, if feasible
    README.md                    # how to reproduce, dependencies, sources, limitations

Keep WAVs at a consistent sample rate and time origin. Record sample/instrument provenance and licenses; do not bundle proprietary libraries. Include exact commands or a small reproducible script and any dependencies actually used. Do not deliver empty placeholders as completed work.

## 6. Refine with me, then complete the song

Bring me a playable short prototype in the first pass, unless there is a concrete blocker. Explain key choices briefly and ask me to listen for:
- Whether the backing feels in tune with my singing.
- Whether it follows my timing naturally.
- Whether it suits the emotion and Indian musical character.
- Whether the instruments sound natural and leave room for the voice.

If helpful provide two contrasting short mixes (e.g., sparse/semi-classical versus cinematic), but prioritize quality over quantity.

Use my feedback to edit the arrangement and render a new version. Preserve earlier promising versions. Once I approve the musical direction, arrange the entire recording with phrase-level variation and export the full mix, backing and stems. Do not extend a short loop mechanically over the entire song.

## Working principles

- One coding assistant, one recording at a time.
- Creativity and musicality first; automation only when it helps.
- Keep uncertainty visible, especially for tonic, raga and tempo.
- Make reversible changes and preserve my original vocal.
- Do not claim professional sound quality or successful listening without evidence.
- Reuse tools and samples across future songs if helpful, but keep each arrangement bespoke.
- If something fails, diagnose it and try a simpler alternative within scope; report any remaining limitation.
- Stop before full-song rendering to get my feedback on the prototype, not before producing the first audible draft.

Begin by inspecting the supplied recording and environment, then make the prototype.
