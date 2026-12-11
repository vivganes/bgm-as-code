"""Render one arrangement version of a song: events -> MIDI -> audio layers -> mix -> files -> checks -> video.

Instrument spec keys (INSTRUMENTS in songs/<slug>/versions/vN.py), in mix order:
    kind        "soundfont" (default, rendered by FluidSynth) or "tanpura" (bgm.tanpura synthesis)
    program     General MIDI program (also used for the reference track of synthesized layers)
    soundfont   optional .sf2 file name under tools/soundfonts (default GeneralUser-GS.sf2)
    pan         CC10 (0..127, 64 = centre)
    expression  [(t, cc11), ...] keyframes (optional; default constant 110)
    bend_step   pitch-bend update interval in s (default 0.1)
    bend_extra  f(t) -> extra cents on top of the tuning curve (meend, scoops)
    highpass    Hz (default 50)
    eq          [(freq, gain_db, q), ...] peaking EQs
    target      loudness relative to the vocal, in LU (the stem is normalized to it)
    send        reverb send (linear)
    drum        True: General MIDI percussion kit (note = kit piece); no tuning bends, not clash-checked
    tanpura only: sa_note, string_pan {note: -1..1}, jawari, fade_in, fade_out
    drops only: kind="drops" (bgm.drops water-drop synthesis; note = pitch the drop chirps up to), spread
"""
import importlib.util
import subprocess

import numpy as np
import pretty_midi as pm
import pyloudnorm as pyln
import soundfile as sf

from . import checks, drops, media, tanpura
from .analysis import Performance
from .arrangement import Arrangement, build_instrument
from .config import SR, fluidsynth_exe, soundfont
from .mix import Reverb, fit_len, highpass, peaking, true_peak_db


def load_version(song, version):
    path = song.version_file(version)
    spec = importlib.util.spec_from_file_location(f"{song.slug}_{version}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def render_fluidsynth(ins, total, build_dir, name, sf2):
    m = pm.PrettyMIDI(initial_tempo=60)  # tempo is irrelevant: events are in absolute seconds
    m.instruments.append(ins)
    mid, wav = build_dir / f"{name}.mid", build_dir / f"{name}_raw.wav"
    m.write(str(mid))
    subprocess.run([fluidsynth_exe(), "-ni", "-q", "-R", "0", "-C", "0", "-r", str(SR), "-g", "0.6", "-o", "synth.polyphony=256",
                    "-F", str(wav), sf2, str(mid)], check=True)
    y, sr = sf.read(wav)
    assert sr == SR, f"FluidSynth rendered at {sr} Hz"
    return y


def render(song, version):
    mod = load_version(song, version)
    INSTR = mod.INSTRUMENTS
    arr_dir, out = song.arrangement_dir(version), song.output_dir(version)
    build, stems_dir = arr_dir / "build", out / "stems"
    for d in (build, stems_dir):
        d.mkdir(parents=True, exist_ok=True)
    pfx = f"{song.get('output_prefix', song.slug)}_{version}"

    perf = Performance(song)
    perf.describe()
    vox_len = perf.vox_len
    total = song.get("total_s", round(vox_len + song.get("tail_s", 5.0), 2))
    N = int(total * SR)
    rng = np.random.default_rng(song.get("seed", 0))

    # 1. events
    a = Arrangement(rng, total, vox_len)
    mod.arrange(a, perf, song)
    full = pm.PrettyMIDI(initial_tempo=60)
    for name, spec in INSTR.items():
        ins = build_instrument(name, spec, a.events, perf.tuning_cents, total)
        if spec.get("kind", "soundfont") != "soundfont":
            ins.name = f"{name} (reference only - audio is synthesized by bgm.{spec['kind']})"
        full.instruments.append(ins)
    full.write(str(arr_dir / "arrangement.mid"))
    a.write_csv(arr_dir / "events.csv")
    print(f"events: {len(a.events)}  -> {arr_dir}")

    # 2. audio layers: soundfont instruments first, then synthesized ones
    raw = {}
    for name, spec in INSTR.items():
        if spec.get("kind", "soundfont") == "soundfont":
            ins = build_instrument(name, spec, a.events, perf.tuning_cents, total)
            raw[name] = fit_len(render_fluidsynth(ins, total, build, name, soundfont(spec.get("soundfont", "GeneralUser-GS.sf2"))), N)
    for name, spec in INSTR.items():
        if spec.get("kind") == "tanpura":
            raw[name] = tanpura.render(a.of(name), perf.tuning_cents, N, rng, sa_note=spec["sa_note"],
                                       string_pan=spec.get("string_pan"), jawari=spec.get("jawari", 2.5),
                                       fade_in=spec.get("fade_in", 1.2), fade_out=spec.get("fade_out", 3.0))
        elif spec.get("kind") == "drops":
            raw[name] = drops.render(a.of(name), perf.tuning_cents, N, rng, spread=spec.get("spread", 0.7))

    # 3. vocal: the original channels, untouched by default (CLAUDE.md rule 2); optional high-pass / reverb send exist
    #    only for older songs that set them
    vin, vsr = sf.read(song.work_audio, always_2d=True)
    assert vsr == SR
    vox_dry = vin.mean(1)  # mono copy: only for measurements (sync check), never for the mix
    vox_orig = vin[:, :2] if vin.shape[1] >= 2 else np.repeat(vin, 2, 1)  # the channels as recorded (phone stereo stays stereo)
    hp = song.get("vocal_highpass_hz", 0)
    vox2 = fit_len(highpass(vox_orig, hp) if hp else vox_orig, N)

    # 4. levels relative to the vocal, shared reverb, master gain (no limiter)
    meter = pyln.Meter(SR)
    rev = Reverb()
    L_vox = meter.integrated_loudness(vox2[: int(vox_len * SR)])
    stems = {}
    for name, x in raw.items():
        spec = INSTR[name]
        x = highpass(x, spec.get("highpass", 50))
        for f0, g_db, q in spec.get("eq", []):
            x = peaking(x, f0, g_db, q)
        Lx = meter.integrated_loudness(x)
        x = x * 10 ** ((L_vox + spec["target"] - Lx) / 20)
        stems[name] = x + rev(x, spec["send"])
        print(f"  {name:8s} loudness {Lx:6.1f} LUFS raw -> target {L_vox + spec['target']:6.1f}")
    send = song.get("vocal_send", 0)
    stems["vocal"] = vox2 + rev(vox2, send) if send else vox2.copy()  # vocal_send = 0: no reverb on the voice

    master = song.get("master", {})
    mix = sum(stems.values())
    g = 10 ** ((master.get("lufs", -16.0) - meter.integrated_loudness(mix)) / 20)
    tp = true_peak_db(mix * g)
    if tp > master.get("true_peak_db", -1.0):
        g *= 10 ** ((master.get("true_peak_db", -1.0) - tp) / 20)
    for k in stems:
        stems[k] = stems[k] * g
    mix = sum(stems.values())
    backing = sum(v for k, v in stems.items() if k != "vocal")

    # 5. files
    def w(p, x):
        sf.write(p, x.astype(np.float32), SR, subtype="PCM_24")

    w(out / f"{pfx}_mix.wav", mix)
    w(out / f"{pfx}_backing.wav", backing)
    for k, v in stems.items():
        w(stems_dir / f"{k}.wav", v)
    w(stems_dir / "vocal_dry_original.wav", fit_len(vox_orig, N) * 1.0)
    media.mp3(out / f"{pfx}_mix.wav", out / f"{pfx}_mix.mp3")
    files = [out / f"{pfx}_mix.wav", out / f"{pfx}_mix.mp3", out / f"{pfx}_backing.wav"]

    pitched = [k for k, s in INSTR.items() if s.get("kind", "soundfont") == "soundfont" and not s.get("drum")]
    checks.report(meter, mix, backing, stems["vocal"], vox_dry, vox_len, g, perf, a.events, pitched, files)
    print("\nAUDIO ONLY: no video rendered. Get the singer's approval of the mp3, then run: "
          f"python -m bgm video {song.slug} {version}")


def render_video(song, version):
    """Build the video from the already rendered (and approved) mix wav. Run only after the singer approves the mp3."""
    out = song.output_dir(version)
    pfx = f"{song.get('output_prefix', song.slug)}_{version}"
    mix_wav = out / f"{pfx}_mix.wav"
    if not mix_wav.exists():
        raise SystemExit(f"{mix_wav} not found: render the audio first (python -m bgm render {song.slug} {version})")
    vcfg = song.get("video", {})
    if not (vcfg.get("enabled", True) and "video" in media.probe(song.source)[1]):
        raise SystemExit("this song has no video (source has no picture, or [video] enabled = false)")
    perf = Performance(song)
    vox_len = perf.vox_len
    total = song.get("total_s", round(vox_len + song.get("tail_s", 5.0), 2))
    # default: fade in from black, finished ~0.3 s before the voice enters (0.3-1.2 s long);
    # fade to black just before the voice ends
    fade_in = round(min(1.2, max(0.3, perf.P[min(perf.P)]["start"] - 0.3)), 2)
    vcfg = {"video_end": vox_len, "fade_start": round(vox_len - 0.4, 2), "fade_dur": 0.9, "fade_in_dur": fade_in, **vcfg}
    dst = out / f"{pfx}_with_video.mp4"
    media.video_with_mix(song.source, mix_wav, dst, total, vcfg)
    print("video:", dst)
