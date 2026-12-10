"""One-off analysis of my_song vocal: pitch contour, tonic candidates, stable notes, phrases.

Run:  .venv/Scripts/python.exe analysis/analyze.py
Reads input/vocal_48k_stereo.wav (a copy of my_song.mp4's audio); writes into analysis/.
"""
import json
from pathlib import Path

import librosa
import matplotlib
import numpy as np
import soundfile as sf

matplotlib.use("Agg")
import matplotlib.pyplot as plt

_m2n = librosa.midi_to_note
librosa.midi_to_note = lambda m, **k: _m2n(m, **{**k, "unicode": False})  # ASCII note names for Windows console

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "analysis"
SR = 22050
HOP = 220  # ~10 ms

y48, sr48 = sf.read(ROOT / "input" / "vocal_48k_stereo.wav", always_2d=True)
print("channels identical:", np.allclose(y48[:, 0], y48[:, 1]))
mono48 = y48.mean(axis=1)
y = librosa.resample(mono48, orig_sr=sr48, target_sr=SR)
dur = len(y) / SR

# ---------- noise floor / level ----------
rms = librosa.feature.rms(y=y, frame_length=1024, hop_length=HOP)[0]
rms_db = 20 * np.log10(rms + 1e-9)
print(f"duration {dur:.2f}s  rms dB pct5={np.percentile(rms_db,5):.1f} pct50={np.percentile(rms_db,50):.1f} pct95={np.percentile(rms_db,95):.1f}")

# ---------- pitch (pYIN) ----------
f0, vflag, vprob = librosa.pyin(
    y, fmin=65, fmax=1100, sr=SR, frame_length=2048, hop_length=HOP, resolution=0.05
)
t = librosa.times_like(f0, sr=SR, hop_length=HOP)
n = min(len(t), len(rms_db))
f0, vflag, vprob, t, rms_db = f0[:n], vflag[:n], vprob[:n], t[:n], rms_db[:n]
midi = librosa.hz_to_midi(f0)

# pitch slope (semitones / s) to separate steady notes from glides
mid_f = np.where(np.isfinite(midi), midi, np.nan)
slope = np.abs(np.gradient(mid_f) / (HOP / SR))
conf = vflag & (vprob > 0.5) & (rms_db > np.percentile(rms_db, 20))

with open(OUT / "pitch.csv", "w") as fh:
    fh.write("time_s,f0_hz,midi,voiced,voiced_prob,rms_db,slope_st_per_s\n")
    for i in range(n):
        fh.write(
            f"{t[i]:.3f},{'' if not np.isfinite(f0[i]) else f'{f0[i]:.2f}'},"
            f"{'' if not np.isfinite(midi[i]) else f'{midi[i]:.3f}'},{int(vflag[i])},"
            f"{vprob[i]:.3f},{rms_db[i]:.1f},{'' if not np.isfinite(slope[i]) else f'{slope[i]:.1f}'}\n"
        )

# ---------- tuning offset and pitch-class histogram (steady frames) ----------
steady = conf & (slope < 3.0)  # < 3 semitones/s counts as "held"
sm = midi[steady]
print(f"voiced frames {conf.sum()} ({conf.mean()*100:.0f}%), steady {steady.sum()}")
print(f"range (5..95 pct): {librosa.midi_to_note(np.percentile(midi[conf],5))} .. {librosa.midi_to_note(np.percentile(midi[conf],95))}"
      f"  abs min/max {librosa.midi_to_note(np.nanmin(midi[conf]))}/{librosa.midi_to_note(np.nanmax(midi[conf]))}")

cents = (sm * 100) % 1200
hist, edges = np.histogram(cents, bins=240, range=(0, 1200))  # 5 cent bins
# global tuning offset: fold to within-semitone deviation
dev = ((sm * 100 + 50) % 100) - 50
dh, de = np.histogram(dev, bins=40, range=(-50, 50))
k = np.argmax(np.convolve(dh, np.ones(5) / 5, mode="same"))
tuning_offset = (de[k] + de[k + 1]) / 2
# circular mean is more robust
ang = dev / 100 * 2 * np.pi
tuning_circ = np.angle(np.mean(np.exp(1j * ang))) / (2 * np.pi) * 100
print(f"tuning offset vs A440 equal temperament: hist peak {tuning_offset:+.0f} c, circular mean {tuning_circ:+.0f} c")

# pitch-class weights after tuning correction
pc = np.round(sm - tuning_circ / 100).astype(int) % 12
pc_w = np.bincount(pc, minlength=12) / len(pc)
names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
order = np.argsort(-pc_w)
print("pitch-class weights (steady frames):", ", ".join(f"{names[i]}:{pc_w[i]*100:.1f}%" for i in order))

# ---------- note segmentation (held notes) ----------
notes = []
i = 0
while i < n:
    if not steady[i]:
        i += 1
        continue
    j = i
    ref = midi[i]
    while j + 1 < n and steady[j + 1] and abs(midi[j + 1] - np.median(midi[i:j + 1])) < 0.6:
        j += 1
    d = (j - i + 1) * HOP / SR
    if d >= 0.12:
        seg = midi[i:j + 1]
        notes.append(dict(start=round(float(t[i]), 3), end=round(float(t[j] + HOP / SR), 3),
                          dur=round(d, 3), midi=round(float(np.median(seg)), 2),
                          note=librosa.midi_to_note(np.median(seg) - tuning_circ / 100, cents=False),
                          vib_std_c=round(float(np.std(seg) * 100), 1),
                          rms_db=round(float(np.mean(rms_db[i:j + 1])), 1)))
    i = j + 1
print(f"held-note segments >=120ms: {len(notes)}")

# duration-weighted pitch classes of held notes, and the longest notes
dw = np.zeros(12)
for nt in notes:
    dw[int(round(nt["midi"] - tuning_circ / 100)) % 12] += nt["dur"]
dw /= dw.sum()
print("held-note duration weights:", ", ".join(f"{names[i]}:{dw[i]*100:.1f}%" for i in np.argsort(-dw)))

# ---------- phrases (voiced activity with gaps) ----------
active = conf | (rms_db > np.percentile(rms_db, 40))
voiced_any = vflag & (vprob > 0.3)
phr = []
gap_min = 0.30
i = 0
on = None
last_v = None
for i in range(n):
    if voiced_any[i]:
        if on is None:
            on = t[i]
        last_v = t[i]
    elif on is not None and t[i] - last_v > gap_min:
        phr.append([on, last_v])
        on = None
if on is not None:
    phr.append([on, last_v])
phr = [p for p in phr if p[1] - p[0] > 0.25]
phrases = []
for a, b in phr:
    seg = [nt for nt in notes if nt["start"] >= a - 0.01 and nt["end"] <= b + 0.05]
    last = seg[-1]["note"] if seg else None
    longest = max(seg, key=lambda x: x["dur"])["note"] if seg else None
    phrases.append(dict(start=round(float(a), 2), end=round(float(b), 2), dur=round(float(b - a), 2),
                        n_notes=len(seg), last_held=last, longest_held=longest))
print(f"phrases (gap > {gap_min}s): {len(phrases)}")
for p in phrases:
    print("  ", p)

# phrase-final note statistics (traditionally strong tonic evidence)
fin = np.zeros(12)
for p in phrases:
    seg = [nt for nt in notes if nt["start"] >= p["start"] - 0.01 and nt["end"] <= p["end"] + 0.05]
    if seg:
        fin[int(round(seg[-1]["midi"] - tuning_circ / 100)) % 12] += 1 + seg[-1]["dur"]
print("phrase-final weights:", ", ".join(f"{names[i]}:{fin[i]:.1f}" for i in np.argsort(-fin) if fin[i] > 0))

# ---------- rhythm hints ----------
onset_env = librosa.onset.onset_strength(y=y, sr=SR, hop_length=HOP)
tempo, beats = librosa.beat.beat_track(onset_envelope=onset_env, sr=SR, hop_length=HOP)
ac = librosa.autocorrelate(onset_env, max_size=int(4 * SR / HOP))
lags = np.arange(len(ac)) * HOP / SR
valid = (lags > 0.25) & (lags < 2.5)
top = np.argsort(-ac[valid])[:6]
print(f"librosa beat_track tempo guess: {np.atleast_1d(tempo)[0]:.1f} BPM (low confidence on a cappella)")
print("onset autocorr top lags (s):", ", ".join(f"{lags[valid][k]:.2f}" for k in top))
note_onsets = np.array([nt["start"] for nt in notes])
ioi = np.diff(note_onsets)
print("held-note IOI median %.2fs" % np.median(ioi))

# ---------- plot ----------
fig, ax = plt.subplots(2, 1, figsize=(22, 9), sharex=True, gridspec_kw=dict(height_ratios=[3, 1]))
ax[0].plot(t, np.where(conf, midi, np.nan), lw=0.8, color="tab:blue", label="pYIN f0 (confident)")
ax[0].plot(t, np.where(vflag & ~conf, midi, np.nan), lw=0.6, color="0.7", label="low-confidence")
for nt in notes:
    ax[0].hlines(nt["midi"], nt["start"], nt["end"], color="tab:red", lw=2.5, alpha=0.7)
for p in phrases:
    ax[0].axvspan(p["start"], p["end"], color="tab:green", alpha=0.06)
lo, hi = int(np.nanpercentile(midi[conf], 1)) - 2, int(np.nanpercentile(midi[conf], 99)) + 3
ax[0].set_ylim(lo, hi)
ax[0].set_yticks(range(lo, hi))
ax[0].set_yticklabels([librosa.midi_to_note(m) for m in range(lo, hi)], fontsize=7)
ax[0].grid(alpha=0.3)
ax[0].legend(loc="upper right")
ax[0].set_title("my_song.mp4 vocal: pitch (red = held-note segments, green = phrases)")
ax[1].plot(t, rms_db, lw=0.6, color="k")
ax[1].set_ylabel("RMS dB")
ax[1].set_xlabel("time (s)")
ax[1].set_xticks(np.arange(0, dur + 1, 2))
ax[1].grid(alpha=0.3)
fig.tight_layout()
fig.savefig(OUT / "pitch.png", dpi=110)

json.dump(dict(duration=dur, tuning_offset_cents=float(tuning_circ), pc_weights=dict(zip(names, map(float, pc_w))),
               held_weights=dict(zip(names, map(float, dw))), notes=notes, phrases=phrases),
          open(OUT / "annotations.json", "w"), indent=1)
print("wrote analysis/pitch.csv, pitch.png, annotations.json")
