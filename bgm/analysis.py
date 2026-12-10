"""Monophonic vocal analysis: pitch contour, held notes, phrases, tonic candidates, per-phrase tuning.

`analyze(song)` writes analysis/pitch.csv, annotations.json, pitch.png;
`phrase_summary(song)` writes analysis/phrases.json/.txt (per-phrase Sa offset, drift-corrected degrees);
`tonic_candidates(song)` ranks the 12 possible tonics (evidence only: also look at phrase shapes);
`Performance(song)` loads the results for arrangement code (phrases, landing times, tuning curve).
"""
import csv
import json

import librosa
import matplotlib
import numpy as np
import soundfile as sf

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from .song import PITCH_CLASSES as NAMES  # noqa: E402

ASR = 22050  # analysis rate
HOP = 220  # ~10 ms
DEGREE_GRID = np.array([0, 204, 386, 498, 702, 884, 1000, 1200])  # S R G m P D n S' (cents, just-ish)
DEG = {0: "S", 100: "r", 200: "R", 300: "g", 400: "G", 500: "m", 600: "M", 700: "P", 800: "d", 900: "D", 1000: "n", 1100: "N"}


def note_name(m, **kw):
    return librosa.midi_to_note(m, unicode=False, **kw)


# --------------------------------------------------------------------------------------------
# 1. Pitch contour, held notes, phrases
# --------------------------------------------------------------------------------------------
def analyze(song, fmin=65, fmax=1100, phrase_gap=0.30):
    out = song.analysis
    out.mkdir(parents=True, exist_ok=True)
    y48, sr48 = sf.read(song.work_audio, always_2d=True)
    print("channels identical:", np.allclose(y48[:, 0], y48[:, -1]))
    y = librosa.resample(y48.mean(axis=1), orig_sr=sr48, target_sr=ASR)
    dur = len(y) / ASR

    rms = librosa.feature.rms(y=y, frame_length=1024, hop_length=HOP)[0]
    rms_db = 20 * np.log10(rms + 1e-9)
    print(f"duration {dur:.2f}s  rms dB pct5={np.percentile(rms_db,5):.1f} pct50={np.percentile(rms_db,50):.1f} pct95={np.percentile(rms_db,95):.1f}")

    f0, vflag, vprob = librosa.pyin(y, fmin=fmin, fmax=fmax, sr=ASR, frame_length=2048, hop_length=HOP, resolution=0.05)
    t = librosa.times_like(f0, sr=ASR, hop_length=HOP)
    n = min(len(t), len(rms_db))
    f0, vflag, vprob, t, rms_db = f0[:n], vflag[:n], vprob[:n], t[:n], rms_db[:n]
    midi = librosa.hz_to_midi(f0)
    mid_f = np.where(np.isfinite(midi), midi, np.nan)
    slope = np.abs(np.gradient(mid_f) / (HOP / ASR))  # semitones / s: separates held notes from glides
    conf = vflag & (vprob > 0.5) & (rms_db > np.percentile(rms_db, 20))

    with open(out / "pitch.csv", "w") as fh:
        fh.write("time_s,f0_hz,midi,voiced,voiced_prob,rms_db,slope_st_per_s\n")
        for i in range(n):
            fh.write(
                f"{t[i]:.3f},{'' if not np.isfinite(f0[i]) else f'{f0[i]:.2f}'},"
                f"{'' if not np.isfinite(midi[i]) else f'{midi[i]:.3f}'},{int(vflag[i])},"
                f"{vprob[i]:.3f},{rms_db[i]:.1f},{'' if not np.isfinite(slope[i]) else f'{slope[i]:.1f}'}\n")

    steady = conf & (slope < 3.0)
    sm = midi[steady]
    print(f"voiced frames {conf.sum()} ({conf.mean()*100:.0f}%), steady {steady.sum()}")
    print(f"range (5..95 pct): {note_name(np.percentile(midi[conf],5))} .. {note_name(np.percentile(midi[conf],95))}"
          f"  abs min/max {note_name(np.nanmin(midi[conf]))}/{note_name(np.nanmax(midi[conf]))}")

    dev = ((sm * 100 + 50) % 100) - 50
    tuning_circ = np.angle(np.mean(np.exp(1j * dev / 100 * 2 * np.pi))) / (2 * np.pi) * 100
    print(f"global tuning offset vs A440 equal temperament (circular mean): {tuning_circ:+.0f} c")
    pc = np.round(sm - tuning_circ / 100).astype(int) % 12
    pc_w = np.bincount(pc, minlength=12) / len(pc)
    print("pitch-class weights (steady frames):", ", ".join(f"{NAMES[i]}:{pc_w[i]*100:.1f}%" for i in np.argsort(-pc_w)))

    notes = []
    i = 0
    while i < n:
        if not steady[i]:
            i += 1
            continue
        j = i
        while j + 1 < n and steady[j + 1] and abs(midi[j + 1] - np.median(midi[i:j + 1])) < 0.6:
            j += 1
        d = (j - i + 1) * HOP / ASR
        if d >= 0.12:
            seg = midi[i:j + 1]
            notes.append(dict(start=round(float(t[i]), 3), end=round(float(t[j] + HOP / ASR), 3),
                              dur=round(d, 3), midi=round(float(np.median(seg)), 2),
                              note=note_name(np.median(seg) - tuning_circ / 100, cents=False),
                              vib_std_c=round(float(np.std(seg) * 100), 1),
                              rms_db=round(float(np.mean(rms_db[i:j + 1])), 1)))
        i = j + 1
    print(f"held-note segments >=120ms: {len(notes)}")
    dw = np.zeros(12)
    for nt in notes:
        dw[int(round(nt["midi"] - tuning_circ / 100)) % 12] += nt["dur"]
    dw /= max(dw.sum(), 1e-9)

    voiced_any = vflag & (vprob > 0.3)
    phr, on, last_v = [], None, None
    for i in range(n):
        if voiced_any[i]:
            if on is None:
                on = t[i]
            last_v = t[i]
        elif on is not None and t[i] - last_v > phrase_gap:
            phr.append([on, last_v])
            on = None
    if on is not None:
        phr.append([on, last_v])
    phr = [p for p in phr if p[1] - p[0] > 0.25]
    phrases = []
    for a, b in phr:
        seg = [nt for nt in notes if nt["start"] >= a - 0.01 and nt["end"] <= b + 0.05]
        phrases.append(dict(start=round(float(a), 2), end=round(float(b), 2), dur=round(float(b - a), 2), n_notes=len(seg),
                            last_held=seg[-1]["note"] if seg else None,
                            longest_held=max(seg, key=lambda x: x["dur"])["note"] if seg else None))
    print(f"phrases (gap > {phrase_gap}s): {len(phrases)}")

    onset_env = librosa.onset.onset_strength(y=y, sr=ASR, hop_length=HOP)
    tempo, _ = librosa.beat.beat_track(onset_envelope=onset_env, sr=ASR, hop_length=HOP)
    print(f"librosa beat_track tempo guess: {np.atleast_1d(tempo)[0]:.1f} BPM (low confidence on a cappella; "
          "check phrase-level regularity before adding a beat)")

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
    ax[0].set_yticklabels([note_name(m) for m in range(lo, hi)], fontsize=7)
    ax[0].grid(alpha=0.3)
    ax[0].legend(loc="upper right")
    ax[0].set_title(f"{song.source.name} vocal: pitch (red = held-note segments, green = phrases)")
    ax[1].plot(t, rms_db, lw=0.6, color="k")
    ax[1].set_ylabel("RMS dB")
    ax[1].set_xlabel("time (s)")
    ax[1].set_xticks(np.arange(0, dur + 1, 2))
    ax[1].grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / "pitch.png", dpi=110)
    plt.close(fig)

    json.dump(dict(duration=dur, tuning_offset_cents=float(tuning_circ), pc_weights=dict(zip(NAMES, map(float, pc_w))),
                   held_weights=dict(zip(NAMES, map(float, dw))), notes=notes, phrases=phrases),
              open(out / "annotations.json", "w"), indent=1)
    print(f"wrote {out}/pitch.csv, pitch.png, annotations.json")


# --------------------------------------------------------------------------------------------
# 2. Tonic candidates and per-phrase tuning
# --------------------------------------------------------------------------------------------
def _load_pitch(song):
    rows = list(csv.DictReader(open(song.analysis / "pitch.csv")))
    col = lambda k: np.array([float(r[k]) if r[k] else np.nan for r in rows])  # noqa: E731
    return col("time_s"), col("midi"), col("voiced_prob"), col("slope_st_per_s")


def _fit_offset(mm, base_midi, lo=-70, hi=50):
    """Best Sa offset (cents) of the S R G m P D n grid relative to base_midi's pitch class; returns (offset, rms_dev)."""
    best = None
    for off in np.arange(lo, hi, 1):
        c = (mm * 100 - base_midi * 100 - off) % 1200
        d = np.min(np.abs(c[:, None] - DEGREE_GRID[None, :]), axis=1)
        sc = np.mean(np.minimum(d, 60) ** 2)
        if best is None or sc < best[0]:
            best = (sc, off)
    return best[1], float(np.sqrt(best[0]))


def tonic_candidates(song):
    """Rank tonics by how well a 7-note (S R G m P D n) grid fits the held pitches. Close scores = ambiguous."""
    t, m, p, s = _load_pitch(song)
    ok = (p > 0.5) & (s < 3) & np.isfinite(m)
    fits = {pc: _fit_offset(m[ok], 48 + pc, -60, 40) for pc in range(12)}
    res = sorted((fits[pc][1], NAMES[pc], fits[pc][0]) for pc in range(12))
    print("tonic candidates (lower rms = better fit of the S R G m P D n grid):")
    for sc, nm, off in res[:5]:
        print(f"  Sa={nm:2s} rms {sc:5.1f} c at {off:+d} c")
    return [(nm, off, sc) for sc, nm, off in res]


def phrase_summary(song, smooth_s=6.0):
    """Per-phrase Sa offset (raw + smoothed across neighbouring phrases) and drift-corrected degree content."""
    t, m, p, s = _load_pitch(song)
    conf = (p > 0.5) & np.isfinite(m)
    ok = conf & (s < 3)
    base = 48 + song.tonic_pc
    A = json.load(open(song.analysis / "annotations.json"))
    out = []
    for i, ph in enumerate(A["phrases"]):
        sel = ok & (t >= ph["start"]) & (t <= ph["end"])
        off = int(_fit_offset(m[sel], base)[0]) if sel.sum() > 40 else None
        out.append(dict(i=i + 1, start=ph["start"], end=ph["end"], n=int(sel.sum()), off=off))
    offs = np.array([o["off"] if o["off"] is not None else np.nan for o in out], float)
    mids = np.array([(o["start"] + o["end"]) / 2 for o in out])
    for k, o in enumerate(out):
        w = np.exp(-((mids - mids[k]) / smooth_s) ** 2)
        w[np.isnan(offs)] = 0
        o["off_smooth"] = round(float(np.nansum(w * np.nan_to_num(offs)) / w.sum()), 1)

    def degname(c):
        c = c % 1200
        return DEG[int(round(c / 100)) * 100 % 1200] + f"{c - (round(c/100)*100):+.0f}"

    def lab(x):
        if len(x) == 0:
            return "-"
        v = np.median(x)
        return degname(v) + ("'" if v >= 1150 else ("." if v < -50 else ""))

    degs = ["S", "r", "R", "g", "G", "m", "M", "P", "d", "D", "n", "N"]
    lines = []
    for o in out:
        sel = conf & (t >= o["start"]) & (t <= o["end"])
        c = m[sel] * 100 - base * 100 - o["off_smooth"]
        hist = np.bincount(np.round(c / 100).astype(int) % 12, minlength=12) * 0.01
        tl = t[sel]
        o.update(degrees=[f"{degs[j]}:{hist[j]:.2f}s" for j in np.argsort(-hist)[:5] if hist[j] > 0.05],
                 first=lab(c[tl < tl.min() + 0.3]) if len(tl) else "-", last=lab(c[tl > tl.max() - 0.3]) if len(tl) else "-",
                 lo=lab([np.percentile(c, 3)]) if len(c) else "-", hi=lab([np.percentile(c, 97)]) if len(c) else "-")
        lines.append(f"P{o['i']:2d} {o['start']:5.2f}-{o['end']:5.2f} Sa={NAMES[song.tonic_pc]}{o['off_smooth']:+5.1f}c (raw {o['off']}) "
                     f"first {o['first']:>7} last {o['last']:>7} range {o['lo']}..{o['hi']}  {' '.join(o['degrees'])}")
    json.dump(out, open(song.analysis / "phrases.json", "w"), indent=1)
    (song.analysis / "phrases.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return out


# --------------------------------------------------------------------------------------------
# 3. What arrangement code works with
# --------------------------------------------------------------------------------------------
class Performance:
    """Analysis results in the form an arrangement needs.

    P[i]           phrase i (1-based): start, end, dur, land (when the voice settles on the final note)
    tuning_cents   Sa offset (cents) relative to the tonic in equal temperament at A440, at time t
    vox_len        length of the vocal recording (s)
    """

    def __init__(self, song):
        self.song = song
        self.t, self.midi, self.prob, _ = _load_pitch(song)
        self.phrases = json.load(open(song.analysis / "phrases.json"))
        self._mids = np.array([(p["start"] + p["end"]) / 2 for p in self.phrases])
        self._offs = np.array([p["off_smooth"] for p in self.phrases])
        info = sf.info(str(song.work_audio))
        self.vox_len = round(info.frames / info.samplerate, 2)
        self.P = {i + 1: dict(start=p["start"], end=p["end"], dur=p["end"] - p["start"], land=self.landing_time(p))
                  for i, p in enumerate(self.phrases)}

    def tuning_cents(self, t):
        return np.interp(t, self._mids, self._offs)

    def landing_time(self, p):
        """Walk back from the phrase end while the pitch stays near the final note."""
        pt, pmidi = self.t, self.midi
        sel = (pt >= p["start"]) & (pt <= p["end"]) & (self.prob > 0.5) & np.isfinite(pmidi)
        tt, mm = pt[sel], pmidi[sel]
        if len(tt) < 10:
            return p["start"] + 0.6 * (p["end"] - p["start"])
        final = np.median(mm[tt > tt.max() - 0.3])
        k = len(tt) - 1
        while k > 0 and (abs(mm[k - 1] - final) < 0.8 or tt[k] - tt[k - 1] > 0.12 and abs(mm[k - 1] - final) < 1.5):
            k -= 1
        return float(np.clip(tt[k], p["start"] + 0.35 * (p["end"] - p["start"]), p["end"] - 0.15))

    def describe(self):
        print("phrase landings:", ", ".join(f"P{k}:{v['start']:.2f}->{v['land']:.2f}" for k, v in self.P.items()))
