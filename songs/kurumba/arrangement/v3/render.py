"""One-off arrangement + render for my_song (prototype v1, "intimate").

Run from the project root:
    .venv/Scripts/python.exe analysis/analyze.py      # once (pitch.csv, annotations.json)
    .venv/Scripts/python.exe analysis/phrases.py      # once (phrases.json with tuning offsets)
    .venv/Scripts/python.exe arrangement/render.py

Time origin of every output = time origin of my_song.mp4's audio (t = 0). Outputs run 5 s longer for the tail.
"""
import csv
import json
import os
import subprocess
from pathlib import Path

import numpy as np
import pretty_midi as pm
import pyloudnorm as pyln
import soundfile as sf
from scipy import signal

VERSION = "v3"  # earlier versions are preserved in arrangement/v1, v2 and output/v1, v2
R = Path(__file__).resolve().parents[1]
ARR, OUT = R / "arrangement" / VERSION, R / "output" / VERSION
STEMS = OUT / "stems"
BUILD = ARR / "build"  # intermediate per-instrument MIDI + raw renders
PFX = f"prototype_{VERSION}"
for d in (STEMS, BUILD):
    d.mkdir(parents=True, exist_ok=True)
FS_EXE = str(R / "tools/fluidsynth/fluidsynth-v2.6.3-win10-x64-cpp11/bin/fluidsynth.exe")
SF2 = str(R / "tools/soundfonts/GeneralUser-GS.sf2")
SR = 48000
VOX_LEN = 59.52
TOTAL = 64.5
rng = np.random.default_rng(20261210)  # fixed seed: human variation is reproducible

# --------------------------------------------------------------------------------------------
# 1. Analysis inputs: phrases, tuning curve, landing times
# --------------------------------------------------------------------------------------------
phr = json.load(open(R / "analysis/phrases.json"))
rows = list(csv.DictReader(open(R / "analysis/pitch.csv")))
col = lambda k: np.array([float(r[k]) if r[k] else np.nan for r in rows])
pt, pmidi, pprob = col("time_s"), col("midi"), col("voiced_prob")

mids = np.array([(p["start"] + p["end"]) / 2 for p in phr])
offs = np.array([p["off_smooth"] for p in phr])


def tuning_cents(t):
    """Sa offset from A (cents) at time t; piecewise-linear between phrase centres, flat outside."""
    return np.interp(t, mids, offs)


def landing_time(p):
    """When the voice settles on the phrase's final note (walk back from the end while near final pitch)."""
    sel = (pt >= p["start"]) & (pt <= p["end"]) & (pprob > 0.5) & np.isfinite(pmidi)
    tt, mm = pt[sel], pmidi[sel]
    if len(tt) < 10:
        return p["start"] + 0.6 * (p["end"] - p["start"])
    final = np.median(mm[tt > tt.max() - 0.3])
    k = len(tt) - 1
    while k > 0 and (abs(mm[k - 1] - final) < 0.8 or tt[k] - tt[k - 1] > 0.12 and abs(mm[k - 1] - final) < 1.5):
        k -= 1
    L = tt[k]
    return float(np.clip(L, p["start"] + 0.35 * (p["end"] - p["start"]), p["end"] - 0.15))


P = {i + 1: dict(start=p["start"], end=p["end"], dur=p["end"] - p["start"], land=landing_time(p)) for i, p in enumerate(phr)}
print("phrase landings:", ", ".join(f"P{k}:{v['start']:.2f}->{v['land']:.2f}" for k, v in P.items()))

# --------------------------------------------------------------------------------------------
# 2. Arrangement as explicit note events
#    event = (instrument, start_s, dur_s, midi_note, velocity, articulation)
# --------------------------------------------------------------------------------------------
EV = []


def hum(t, amt=0.010):
    return t + float(rng.uniform(-amt, amt))


def note(inst, t, dur, n, vel, art="normal"):
    EV.append(dict(inst=inst, start=max(0.0, t), dur=dur, note=int(n), vel=int(np.clip(vel + rng.integers(-3, 4), 1, 127)), art=art))


def strum(inst, t, notes, vel, dur, spread=0.018, down=True, art="strum"):
    seq = notes if down else notes[::-1]
    for k, n in enumerate(seq):
        note(inst, hum(t, 0.004) + k * spread, dur - k * spread, n, vel - 2 * k, art)


def roll(inst, t, notes, vel, dur, spread=0.06):
    for k, n in enumerate(notes):
        note(inst, t + k * spread, dur - k * spread, n, vel - 3 * k, "rolled")


# ---- pad (slow strings): segments (start, end, voicing). Starts ~0.3 s early: strings swell slowly.
V = dict(
    A5=[45, 64, 69], A=[45, 64, 69, 73], G=[43, 67, 71, 74], Em=[40, 67, 71, 76], E5=[40, 71, 76],
    G5=[43, 67, 74], Afin=[45, 64, 69],  # v2: the top notes of the final chord are the END_TOP line
)
pad_segments = [
    (0.20, P[2]["land"] - 0.4, "A5"),
    (P[2]["land"] - 0.4, P[4]["start"] - 0.3, "A"),
    (P[4]["start"] - 0.3, P[5]["start"] - 0.3, "A5"),
    (P[5]["start"] - 0.3, P[6]["start"] - 0.35, "A"),
    (P[6]["start"] - 0.35, P[7]["start"] - 0.3, "G"),
    (P[7]["start"] - 0.3, P[8]["start"] - 0.3, "Em"),
    (P[8]["start"] - 0.3, P[8]["land"] - 0.3, "A5"),
    (P[8]["land"] - 0.3, P[9]["start"] - 0.25, "E5"),
]
for q, a in [(9, 10), (11, 12), (13, 14), (15, 16)]:
    pad_segments += [
        (P[q]["start"] - 0.25, P[q]["land"] - 0.3, "A5"),
        (P[q]["land"] - 0.3, P[a]["start"] - 0.25, "G5"),
        (P[a]["start"] - 0.25, (P[a + 1]["start"] - 0.25) if a < 16 else VOX_LEN + 0.05, "A" if a in (14,) else "A5"),
    ]
pad_segments.append((VOX_LEN + 0.05, TOTAL - 0.6, "Afin"))
# v2 ending: the strings (not the flute) close the piece. Over the held A chord, the top voice
# sings P -> G (E5 -> C#5) and everything fades together.
END_TOP = [(VOX_LEN + 0.05, 61.35, 76, 44), (61.15, TOTAL - 0.35, 73, 42)]
# Pitches shared by consecutive chords are tied (held through), not re-struck: re-striking the same pitch
# on one MIDI channel would let the old note-off cut the new note. Other notes overlap 0.25 s to crossfade.
active = {}
for k, (s, e, v) in enumerate(pad_segments):
    nxt = set(V[pad_segments[k + 1][2]]) if k + 1 < len(pad_segments) else set()
    for n in V[v]:
        active.setdefault(n, s)
        if n not in nxt:
            start = active.pop(n)
            note("pad", start, e + 0.25 - start, n, 50 if n < 50 else 46, "legato")
for s, e, n, v in END_TOP:
    note("pad", s, e - s, n, v, "legato")

# ---- piano: first half only.
# v2: the phrase-start bass dyads moved up an octave (A1/G1 were hard and boomy) and all piano
# velocities are lower (softer hammer timbre); level is also lowered in the mix.
PIANO_LOW = dict(A=[45, 52], G=[43, 50], E=[40, 47])
note("piano", hum(P[1]["start"]), 3.2, 45, 34); note("piano", hum(P[1]["start"]) + 0.015, 3.2, 52, 29)
note("piano", hum(P[1]["end"] + 0.06), 1.6, 76, 25, "answer")                       # E5 in the gap
roll("piano", hum(P[2]["land"]), [45, 52, 61], 30, 2.6)                             # Ga landing: A E C#
note("piano", hum(P[3]["end"] + 0.08), 1.4, 73, 22, "answer")                       # C#5 in the gap (~11.2 s)
for n, v in zip(PIANO_LOW["A"], (31, 27)):                                          # ~11.8 s
    note("piano", hum(P[4]["start"]) + (0.015 if n == 52 else 0), 3.5, n, v)
note("piano", hum(P[4]["end"] + 0.05), 1.3, 76, 24, "answer")
roll("piano", hum(P[5]["land"]), [45, 52, 61], 28, 2.4)                             # ~19.5 s
for n, v in zip(PIANO_LOW["G"], (31, 27)):                                          # ~20.7 s
    note("piano", hum(P[6]["start"]) + (0.015 if n == 50 else 0), 3.8, n, v)
note("piano", hum(P[6]["end"] + 0.06), 1.4, 74, 24, "answer")                       # D5 (m) in the gap
for n, v in zip(PIANO_LOW["E"], (34, 29)):
    note("piano", hum(P[7]["start"]) + (0.015 if n == 47 else 0), 3.8, n, v)
for n, v in zip(PIANO_LOW["A"], (34, 29)):
    note("piano", hum(P[8]["start"]) + (0.015 if n == 52 else 0), 3.6, n, v)
roll("piano", hum(P[8]["land"]), [40, 47], 28, 2.4)                                 # Pa pedal under hanging Re

# ---- sitar (v3, replaces the v2 flute): only in the one real rest (36.87-38.36 s).
# Three plucked notes descend from the last sung note: Re -> Sa -> komal Ni (B3 A3 G3), in the voice's own
# register. They stop on Ni, the note just below the Sa on which the voice re-enters. The 2nd and 3rd
# notes slide down into pitch (meend). The last note rings and is faded out gradually (CC11) by 38.25 s.
SOLO_PHRASES = [
    [(36.92, 0.36, 59, 60), (37.28, 0.34, 57, 56), (37.62, 0.66, 55, 52)],  # R S n  (last note fades out 37.66-38.25, see EXPR)
]
for ph_ in SOLO_PHRASES:
    for t, d, n, v in ph_:
        note("sitar", t, d, n, v, "pluck+meend")

# ---- guitar: second half, strums at phrase start and landing/midpoint
GV = dict(A5=[45, 52, 57, 64], A=[45, 52, 57, 61, 64], G=[43, 50, 55, 59, 62], Aup=[57, 61, 64], A5up=[57, 64, 69])
for q, a in [(9, 10), (11, 12), (13, 14), (15, 16)]:
    late = q >= 13  # last two pairs: guitar steps back (it was intrusive there when made fuller)
    lift = -13 if late else 0  # keeps velocities < ~40, below the brighter velocity layer
    sp = 0.034 if late else 0.018  # slower, rolled strum = softer attack
    top = slice(None, -1) if late else slice(None)  # late pairs: drop the top string (bright, sits on the voice)
    strum("guitar", P[q]["start"], GV["A5"][top], 52 + lift, P[q]["land"] - P[q]["start"] + 0.2, spread=sp)
    strum("guitar", P[q]["land"], GV["G"][top], 46 + lift, P[a]["start"] - P[q]["land"] + 0.15, spread=sp)
    ach = "A" if a == 14 else "A5"
    mid = P[a]["start"] + 0.5 * P[a]["dur"]
    if late:  # one soft rolled chord per answer phrase, left to ring (no mid-phrase strum)
        strum("guitar", P[a]["start"], GV[ach][top], 50 + lift, P[a]["dur"] + 0.4, spread=sp)
    else:
        strum("guitar", P[a]["start"], GV[ach], 50 + lift, mid - P[a]["start"] + 0.2)
        strum("guitar", mid, GV["Aup"] if ach == "A" else GV["A5up"], 38 + lift, P[a]["end"] - mid + 0.4, spread=0.022)
strum("guitar", VOX_LEN + 0.03, GV["A"] + [69], 40, 4.6, spread=0.034)  # final slow strum (v2: softer; strings lead the ending)

# ---- tanpura pattern (DSP-rendered; listed here so it is in the event list and MIDI)
tan_t = 0.05
TAN_CYCLE = [(40, 0.80), (45, 0.80), (45, 0.80), (33, 1.20)]  # P. S S S. with longer gap after kharaj
while tan_t < TOTAL - 3.0:
    for n, gap in TAN_CYCLE:
        if tan_t >= TOTAL - 3.0:
            break
        note("tanpura", tan_t + float(rng.uniform(-0.02, 0.02)), 5.0, n, 64 if n != 33 else 70, "pluck")
        tan_t += gap * float(rng.uniform(0.98, 1.02))

# --------------------------------------------------------------------------------------------
# 3. MIDI with tuning bends, expression and pan
# --------------------------------------------------------------------------------------------
GM = dict(pad=(49, 64), piano=(0, 52), guitar=(24, 76), sitar=(104, 56), tanpura=(104, 64))  # program, pan CC10
EXPR_PAD = [(0, 0), (0.2, 0), (1.8, 66), (20.3, 66), (22.5, 84), (27.5, 96), (30.3, 72), (36.4, 66), (37.0, 42),
            (38.1, 64), (43.5, 68), (48.7, 74), (53.7, 82), (59.4, 84), (60.6, 86), (62.0, 66),
            (63.4, 30), (TOTAL - 0.3, 0)]  # v2: strings carry and fade the ending

EXPR = dict(pad=EXPR_PAD,
            # sitar: last pause note fades smoothly (expression curve roughly even in dB) instead of a hard damp
            sitar=[(0, 110), (37.66, 110), (37.80, 92), (37.95, 70), (38.08, 48), (38.18, 26), (38.25, 0), (38.5, 0)])

def bend_value(cents):
    return int(np.clip(round(cents / 200.0 * 8192), -8192, 8191))  # default bend range +-2 semitones


def solo_meend(t):
    """Extra cents for the sitar (v3): notes after the first slide down into pitch from 40 c above over 110 ms."""
    c = 0.0
    for ph_ in SOLO_PHRASES:
        for k, (s_, d, n, v) in enumerate(ph_):
            if k > 0 and s_ <= t < s_ + 0.11:
                c += 40 * (1 - (t - s_) / 0.11)
    return c


def build_instrument(name):
    prog, pan = GM[name]
    ins = pm.Instrument(prog, name=name)
    evs = sorted([e for e in EV if e["inst"] == name], key=lambda e: (e["note"], e["start"]))
    for k, e in enumerate(evs):
        end = e["start"] + e["dur"]
        if k + 1 < len(evs) and evs[k + 1]["note"] == e["note"] and evs[k + 1]["start"] < end + 0.005:
            end = evs[k + 1]["start"] - 0.005  # same pitch re-struck: end the old note first
        ins.notes.append(pm.Note(e["vel"], e["note"], e["start"], end))
    ins.notes.sort(key=lambda n: n.start)
    ins.control_changes.append(pm.ControlChange(10, pan, 0.0))
    ins.control_changes.append(pm.ControlChange(7, 100, 0.0))
    if name in EXPR:
        ts = np.arange(0, TOTAL, 0.02)
        kt, kv = zip(*EXPR[name])
        last = None
        for t in ts:
            v = int(round(np.interp(t, kt, kv)))
            if v != last:
                ins.control_changes.append(pm.ControlChange(11, v, float(t)))
                last = v
    else:
        ins.control_changes.append(pm.ControlChange(11, 110, 0.0))
    step = 0.01 if name == "sitar" else 0.1
    last = None
    for t in np.arange(0, TOTAL, step):
        b = bend_value(tuning_cents(t) + (solo_meend(t) if name == "sitar" else 0))
        if b != last:
            ins.pitch_bends.append(pm.PitchBend(b, float(t)))
            last = b
    ins.control_changes.append(pm.ControlChange(91, 0, TOTAL))  # end marker so renders run to TOTAL
    return ins


full = pm.PrettyMIDI(initial_tempo=60)  # tempo is irrelevant: all events are in absolute seconds
for name in ["tanpura", "pad", "piano", "guitar", "sitar"]:
    ins = build_instrument(name)
    if name == "tanpura":
        ins.name = "tanpura (reference only - audio is rendered by DSP in render.py)"
    full.instruments.append(ins)
full.write(str(ARR / "arrangement.mid"))

with open(ARR / "events.csv", "w") as fh:
    fh.write("instrument,start_s,dur_s,midi_note,note_name,velocity,articulation\n")
    for e in sorted(EV, key=lambda e: (e["start"], e["inst"])):
        fh.write(f"{e['inst']},{e['start']:.3f},{e['dur']:.3f},{e['note']},{pm.note_number_to_name(e['note'])},{e['vel']},{e['art']}\n")
print(f"events: {len(EV)}  -> {ARR}")

# --------------------------------------------------------------------------------------------
# 4. Render FluidSynth layers (dry; reverb is applied in the mix)
# --------------------------------------------------------------------------------------------
N = int(TOTAL * SR)


def fit_len(x):
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    if len(x) >= N:
        return x[:N]
    return np.vstack([x, np.zeros((N - len(x), 2))])


raw = {}
for name in ["pad", "piano", "guitar", "sitar"]:
    m = pm.PrettyMIDI(initial_tempo=60)
    m.instruments.append(build_instrument(name))
    mid = BUILD / f"{name}.mid"
    wav = BUILD / f"{name}_raw.wav"
    m.write(str(mid))
    subprocess.run([FS_EXE, "-ni", "-q", "-R", "0", "-C", "0", "-r", str(SR), "-g", "0.6", "-o", "synth.polyphony=256",
                    "-F", str(wav), SF2, str(mid)], check=True)
    y, sr = sf.read(wav)
    assert sr == SR
    raw[name] = fit_len(y)

# --------------------------------------------------------------------------------------------
# 5. Tanpura: additive synthesis with a moving "jawari" formant
# --------------------------------------------------------------------------------------------


def tanpura_pluck(f0, dur, vel, seed):
    g = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    K = int(min(7000 / f0, 120))
    # jawari: a spectral bump that sweeps up quickly after the pluck, then slowly falls back
    centre = 2.5 + 15 * (1 - np.exp(-t / 0.25)) * np.exp(-t / 2.8) + 2.0 * np.sin(2 * np.pi * 0.7 * t) * np.exp(-t / 2)
    att = np.minimum(1, t / 0.006)
    B = 4e-6  # slight stiffness inharmonicity
    for k in range(1, K + 1):
        fk = k * f0 * np.sqrt(1 + B * k * k)
        if fk > 9000:
            break
        bump = 1 + 2.5 * np.exp(  # v3: less jawari buzz (was 4.0) so it sits under the voice
            -((k - centre) / (2.2 + 0.12 * k)) ** 2)
        dec = np.exp(-t * (0.28 + 0.045 * k))
        amp = (k ** -0.85) * bump * dec * att
        out += amp * np.sin(2 * np.pi * fk * t + g.uniform(0, 2 * np.pi))
    # pluck noise transient
    nz = g.standard_normal(int(0.02 * SR)) * np.exp(-np.arange(int(0.02 * SR)) / (0.004 * SR))
    nz = signal.lfilter(*signal.butter(2, [800 / (SR / 2), 4000 / (SR / 2)], "band"), nz)
    out[: len(nz)] += 0.6 * nz
    # fade end
    fl = int(0.3 * SR)
    out[-fl:] *= np.linspace(1, 0, fl)
    return out / 8 * (vel / 64)


tan = np.zeros((N, 2))
string_pan = {40: -0.35, 45: 0.1, 33: 0.3}
s45 = 0
for i, e in enumerate([e for e in EV if e["inst"] == "tanpura"]):
    detune = float(rng.uniform(-1.5, 1.5)) + (2.0 if (e["note"] == 45 and s45 % 2) else 0.0)  # two Sa strings differ slightly
    s45 += e["note"] == 45
    f0 = 440 * 2 ** ((e["note"] - 69 + (tuning_cents(e["start"]) + detune) / 100) / 12)
    x = tanpura_pluck(f0, e["dur"], e["vel"], seed=1000 + i)
    a = int(e["start"] * SR)
    b = min(N, a + len(x))
    pn = string_pan.get(e["note"], 0) + (0.12 if (e["note"] == 45 and s45 % 2) else 0)
    gl, gr = np.cos((pn + 1) * np.pi / 4), np.sin((pn + 1) * np.pi / 4)
    tan[a:b, 0] += gl * x[: b - a]
    tan[a:b, 1] += gr * x[: b - a]
# fade in at the very start and out at the end
fi = np.minimum(1, np.arange(N) / (1.2 * SR))
fo = np.clip((TOTAL - 0.3 - np.arange(N) / SR) / 3.0, 0, 1)
tan *= (fi * fo)[:, None]
tan = signal.lfilter(*signal.butter(2, 45 / (SR / 2), "high"), tan, axis=0)
raw["tanpura"] = tan

# --------------------------------------------------------------------------------------------
# 6. Vocal (copy of the original; only an optional 75 Hz high-pass)
# --------------------------------------------------------------------------------------------
vin, vsr = sf.read(R / "input/vocal_48k_stereo.wav", always_2d=True)
assert vsr == SR
vox_dry = vin.mean(1)  # channels are identical (dual mono)
vox = signal.sosfilt(signal.butter(2, 75, "high", fs=SR, output="sos"), vox_dry)
vox2 = fit_len(np.stack([vox, vox], 1))

# --------------------------------------------------------------------------------------------
# 7. Shared reverb (synthetic stereo IR), EQ, levels
# --------------------------------------------------------------------------------------------


def make_ir(rt_low=2.3, rt_mid=1.9, rt_high=1.1, length=3.0, predelay=0.018, seed=7):
    g = np.random.default_rng(seed)
    n = int(length * SR)
    t = np.arange(n) / SR
    ir = np.zeros((n, 2))
    bands = [(None, 400, rt_low), (400, 3000, rt_mid), (3000, None, rt_high)]
    for ch in range(2):
        nz = g.standard_normal(n)
        acc = np.zeros(n)
        for lo, hi, rt in bands:
            if lo is None:
                sos = signal.butter(4, hi, "low", fs=SR, output="sos")
            elif hi is None:
                sos = signal.butter(4, lo, "high", fs=SR, output="sos")
            else:
                sos = signal.butter(4, [lo, hi], "band", fs=SR, output="sos")
            acc += signal.sosfilt(sos, nz) * np.exp(-6.91 * t / rt)
        acc *= np.minimum(1, t / 0.03)  # soft onset of the diffuse tail
        ir[:, ch] = acc
    pd = int(predelay * SR)
    ir = np.vstack([np.zeros((pd, 2)), ir])[:n]
    return ir / np.sqrt(np.sum(ir ** 2) / 2)


IR = make_ir()
rev_hp = signal.butter(2, 220, "high", fs=SR, output="sos")


def reverb(x, send):
    wet = np.stack([signal.fftconvolve(x[:, 0], IR[:, 0])[:N], signal.fftconvolve(x[:, 1], IR[:, 1])[:N]], 1)
    return signal.sosfilt(rev_hp, wet, axis=0) * send


def peaking(x, f0, gain_db, q):
    A = 10 ** (gain_db / 40)
    w = 2 * np.pi * f0 / SR
    al = np.sin(w) / (2 * q)
    b = [1 + al * A, -2 * np.cos(w), 1 - al * A]
    a = [1 + al / A, -2 * np.cos(w), 1 - al / A]
    return signal.lfilter(b, a, x, axis=0)


meter = pyln.Meter(SR)
L_vox = meter.integrated_loudness(vox2[: int(VOX_LEN * SR)])
TARGET_REL = dict(tanpura=-21.0, pad=-14.0, piano=-15.0, guitar=-12.9, sitar=-12.0)  # v3: tanpura -5 dB; guitar -1.9 keeps pairs 1-2 at their level after the softer last pairs
SENDS = dict(vocal=0.11, tanpura=0.18, pad=0.30, piano=0.26, guitar=0.20, sitar=0.26)
stems = {}
for name, x in raw.items():
    x = signal.sosfilt(signal.butter(2, 50 if name != "sitar" else 90, "high", fs=SR, output="sos"), x, axis=0)
    if name in ("pad", "guitar", "piano"):
        x = peaking(x, 2500, -2.0, 1.0)  # leave the vocal's presence range open
    if name == "piano":
        x = peaking(x, 4500, -3.0, 0.7)  # v2: take the edge off the hammer attack
    Lx = meter.integrated_loudness(x)
    x = x * 10 ** ((L_vox + TARGET_REL[name] - Lx) / 20)
    stems[name] = x + reverb(x, SENDS[name])
    print(f"  {name:8s} loudness {Lx:6.1f} LUFS raw -> target {L_vox + TARGET_REL[name]:6.1f}")
stems["vocal"] = vox2 + reverb(vox2, SENDS["vocal"])

# master gain: mix to about -16 LUFS integrated, true peak <= -1 dBTP (gain only, no limiter)
mix = sum(stems.values())
g = 10 ** ((-16.0 - meter.integrated_loudness(mix)) / 20)


def true_peak_db(x):
    up = signal.resample_poly(x, 4, 1, axis=0)
    return 20 * np.log10(np.max(np.abs(up)) + 1e-12)


tp = true_peak_db(mix * g)
if tp > -1.0:
    g *= 10 ** ((-1.0 - tp) / 20)
for k in stems:
    stems[k] = stems[k] * g
mix = sum(stems.values())
backing = sum(v for k, v in stems.items() if k != "vocal")

# --------------------------------------------------------------------------------------------
# 8. Write outputs
# --------------------------------------------------------------------------------------------
w = lambda p, x: sf.write(p, x.astype(np.float32), SR, subtype="PCM_24")
w(OUT / f"{PFX}_mix.wav", mix)
w(OUT / f"{PFX}_backing.wav", backing)
for k, v in stems.items():
    w(STEMS / f"{k}.wav", v)
w(STEMS / "vocal_dry_original.wav", fit_len(vox_dry) * 1.0)  # unprocessed reference, unity gain
subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(OUT / f"{PFX}_mix.wav"),
                "-c:a", "libmp3lame", "-b:a", "256k", str(OUT / f"{PFX}_mix.mp3")], check=True)

# --------------------------------------------------------------------------------------------
# 9. Checks
# --------------------------------------------------------------------------------------------
print("\nCHECKS")
print(f"  mix: {len(mix)/SR:.2f}s, integrated {meter.integrated_loudness(mix):.1f} LUFS, true peak {true_peak_db(mix):.2f} dBTP, "
      f"sample peak {20*np.log10(np.abs(mix).max()):.2f} dBFS, master gain {20*np.log10(g):+.1f} dB")
bl = meter.integrated_loudness(backing)
vl = meter.integrated_loudness(stems["vocal"][: int(VOX_LEN * SR)])
print(f"  vocal stem {vl:.1f} LUFS vs backing {bl:.1f} LUFS  (vocal ahead by {vl-bl:.1f} LU)")
# sync: cross-correlate the mix against the original vocal around +-50 ms
seg = slice(int(10 * SR), int(20 * SR))
ref = vox_dry[seg]
cc = signal.correlate(mix[seg, 0], ref, mode="full", method="fft")
lag = (np.argmax(cc) - (len(ref) - 1)) / SR
print(f"  vocal sync in mix vs original: lag {lag*1000:.2f} ms")
# discontinuities: largest sample-to-sample jump relative to local RMS
d = np.abs(np.diff(backing[:, 0]))
print(f"  backing max sample jump {d.max():.4f} (peak {np.abs(backing).max():.3f})")
# harmonic clash scan: sustained vocal (steady frames) vs sounding backing notes (tuning shared)
ok = (pprob > 0.5) & np.isfinite(pmidi) & (np.abs(np.gradient(np.nan_to_num(pmidi))) < 0.04)
vsemi = pmidi - tuning_cents(pt) / 100  # vocal in the backing's nominal pitch
sust = [e for e in EV if e["inst"] in ("pad", "piano", "guitar", "sitar")]
clash_frames = {}
for i in np.where(ok)[0]:
    t = pt[i]
    for e in sust:
        if e["start"] <= t <= e["start"] + e["dur"]:
            iv = (vsemi[i] - e["note"]) % 12
            if min(abs(iv - 1), abs(iv - 11)) < 0.35:
                key = (e["inst"], pm.note_number_to_name(e["note"]))
                clash_frames.setdefault(key, []).append(t)
found = False
for (inst, nn), ts in sorted(clash_frames.items(), key=lambda kv: -len(kv[1])):
    ts = np.array(ts)
    runs = np.split(ts, np.where(np.diff(ts) > 0.05)[0] + 1)
    long_runs = [(r[0], r[-1]) for r in runs if r[-1] - r[0] >= 0.15]
    if long_runs:
        found = True
        print(f"  clash (m2/M7 vs {inst} {nn}) at " + ", ".join(f"{a:.2f}-{b:.2f}s" for a, b in long_runs))
if not found:
    print("  no sustained (>=150 ms) semitone/major-7th clashes between held vocal notes and backing notes")
for p in [OUT / f"{PFX}_mix.wav", OUT / f"{PFX}_mix.mp3", OUT / f"{PFX}_backing.wav"]:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True)
    print(f"  decodes: {p.name} duration {float(r.stdout.strip()):.2f}s")

# --------------------------------------------------------------------------------------------
# 10. Mix on the original video. v2 ending: the picture fades to black as the voice ends,
#     "kurumba" fades in on black, then fades out to a blank (black) screen while the strings fade.
# --------------------------------------------------------------------------------------------
alpha = "if(lt(t,59.9),0,if(lt(t,61.0),(t-59.9)/1.1,if(lt(t,62.5),1,if(lt(t,63.7),(63.7-t)/1.2,0))))"
vf = (f"tpad=stop_mode=clone:stop_duration={TOTAL - 59.5:.1f},"
      "fade=t=out:st=59.1:d=0.9:color=black,"
      "drawtext=fontfile='C\\:/Windows/Fonts/georgiai.ttf':text='kurumba':fontsize=84:fontcolor=0xF3EEE6:"
      f"x=(w-text_w)/2:y=(h-text_h)/2:alpha='{alpha}'")
vid = OUT / f"{PFX}_with_video.mp4"
subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(R / "my_song.mp4"), "-i", str(OUT / f"{PFX}_mix.wav"),
                "-map", "0:v:0", "-map", "1:a:0", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-t", f"{TOTAL}", "-movflags", "+faststart", str(vid)], check=True)
r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(vid)], capture_output=True, text=True)
print(f"  decodes: {vid.name} duration {float(r.stdout.strip()):.2f}s")
