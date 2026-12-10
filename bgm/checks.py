"""Signal checks after a render, and a visual check plot. (These measure; they cannot judge musicality.)"""
import csv

import matplotlib
import numpy as np
import pretty_midi as pm
import soundfile as sf
from scipy import signal

from .config import SR
from .media import probe
from .mix import true_peak_db

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def sync_lag_ms(mix, vox_dry, a=10.0, b=20.0):
    seg = slice(int(a * SR), int(b * SR))
    ref = vox_dry[seg]
    cc = signal.correlate(mix[seg, 0], ref, mode="full", method="fft")
    return (np.argmax(cc) - (len(ref) - 1)) / SR * 1000


def clash_scan(perf, events, insts, min_run=0.15):
    """Held vocal frames vs sounding backing notes: report semitone / major-7th intervals lasting >= min_run s."""
    pt, pmidi = perf.t, perf.midi
    ok = (perf.prob > 0.5) & np.isfinite(pmidi) & (np.abs(np.gradient(np.nan_to_num(pmidi))) < 0.04)
    vsemi = pmidi - perf.tuning_cents(pt) / 100  # vocal in the backing's nominal pitch
    sust = [e for e in events if e["inst"] in insts]
    frames = {}
    for i in np.where(ok)[0]:
        t = pt[i]
        for e in sust:
            if e["start"] <= t <= e["start"] + e["dur"]:
                iv = (vsemi[i] - e["note"]) % 12
                if min(abs(iv - 1), abs(iv - 11)) < 0.35:
                    frames.setdefault((e["inst"], pm.note_number_to_name(e["note"])), []).append(t)
    found = []
    for (inst, nn), ts in sorted(frames.items(), key=lambda kv: -len(kv[1])):
        ts = np.array(ts)
        runs = np.split(ts, np.where(np.diff(ts) > 0.05)[0] + 1)
        long_runs = [(r[0], r[-1]) for r in runs if r[-1] - r[0] >= min_run]
        if long_runs:
            found.append((inst, nn, long_runs))
    return found


# Project rule: the voice is the clear, dominant presence. The backing must stay at least this far below it.
VOCAL_LEAD_LU = 13.0          # integrated: vocal stem vs whole backing
VOCAL_PHRASE_MARGIN_DB = 9.0  # inside every sung phrase (RMS): vocal vs whole backing


def vocal_lead_scan(perf, vocal_stem, backing):
    """Vocal-over-backing margin (dB RMS) inside each sung phrase: [(phrase, start, end, margin_db), ...]."""
    def db(x):
        return 10 * np.log10(np.mean(x ** 2) + 1e-12)
    out = []
    for k in sorted(perf.P):
        s, e = perf.P[k]["start"], perf.P[k]["end"]
        seg = slice(int(s * SR), int(e * SR))
        out.append((k, s, e, db(vocal_stem[seg]) - db(backing[seg])))
    return out


def report(meter, mix, backing, vocal_stem, vox_dry, vox_len, master_gain, perf, events, pitched, files):
    print("\nCHECKS")
    print(f"  mix: {len(mix)/SR:.2f}s, integrated {meter.integrated_loudness(mix):.1f} LUFS, true peak {true_peak_db(mix):.2f} dBTP, "
          f"sample peak {20*np.log10(np.abs(mix).max()):.2f} dBFS, master gain {20*np.log10(master_gain):+.1f} dB")
    bl = meter.integrated_loudness(backing)
    vl = meter.integrated_loudness(vocal_stem[: int(vox_len * SR)])
    print(f"  vocal stem {vl:.1f} LUFS vs backing {bl:.1f} LUFS  (vocal ahead by {vl-bl:.1f} LU)")
    if vl - bl < VOCAL_LEAD_LU:
        print(f"  VOICE-FIRST WARNING: vocal leads by only {vl-bl:.1f} LU (rule: >= {VOCAL_LEAD_LU:.0f} LU)")
    lead = vocal_lead_scan(perf, vocal_stem, backing)
    weak = [x for x in lead if x[3] < VOCAL_PHRASE_MARGIN_DB]
    k, s, e, m = min(lead, key=lambda x: x[3])
    print(f"  vocal over backing per phrase: min {m:.1f} dB (P{k}, {s:.1f}-{e:.1f}s), rule >= {VOCAL_PHRASE_MARGIN_DB:.0f} dB")
    for k, s, e, m in weak:
        print(f"  VOICE-FIRST WARNING: P{k} {s:.1f}-{e:.1f}s backing only {m:.1f} dB under the vocal")
    print(f"  vocal sync in mix vs original: lag {sync_lag_ms(mix, vox_dry):.2f} ms")
    print(f"  backing max sample jump {np.abs(np.diff(backing[:, 0])).max():.4f} (peak {np.abs(backing).max():.3f})")
    found = clash_scan(perf, events, pitched)
    for inst, nn, runs in found:
        print(f"  clash (m2/M7 vs {inst} {nn}) at " + ", ".join(f"{a:.2f}-{b:.2f}s" for a, b in runs))
    if not found:
        print("  no sustained (>=150 ms) semitone/major-7th clashes between held vocal notes and backing notes")
    for p in files:
        print(f"  decodes: {p.name} duration {probe(p)[0]:.2f}s")


def plot_render(song, version):
    """Per-stem short-term level over time + every backing note against the tuning-corrected vocal pitch."""
    from .analysis import Performance

    out = song.output_dir(version)
    stems = {p.stem: sf.read(p)[0] for p in sorted((out / "stems").glob("*.wav")) if p.stem != "vocal_dry_original"}
    order = ["vocal"] + [k for k in stems if k != "vocal"]
    fig, ax = plt.subplots(2, 1, figsize=(22, 10), sharex=True)
    print("stem      peak dBFS   max 1s-loudness")
    for name in order:
        x = stems[name]
        ts = np.arange(0, len(x) / SR - 1.0, 0.25)
        ls = np.array([10 * np.log10(np.mean(x[int(a * SR): int((a + 1) * SR)] ** 2) * 2 + 1e-12) - 0.691 for a in ts])
        ax[0].plot(ts + 0.5, ls, label=name, lw=1.4 if name == "vocal" else 1)
        print(f"{name:9s} {20*np.log10(np.abs(x).max()):6.1f}     {ls.max():6.1f}")
    ax[0].set_ylim(-60, -5)
    ax[0].legend(ncol=8)
    ax[0].grid(alpha=0.3)
    ax[0].set_ylabel("1 s RMS loudness (approx LUFS)")
    perf = Performance(song)
    ax[1].plot(perf.t, np.where(perf.prob > 0.5, perf.midi - perf.tuning_cents(perf.t) / 100, np.nan), color="k", lw=1,
               label="vocal (tuning-corrected)")
    from .render import load_version  # local import: render imports this module

    spec = load_version(song, version).INSTRUMENTS
    unpitched = {k for k, v in spec.items() if v.get("drum") or v.get("kind") == "drops"}  # kit pieces, drops
    colors = {}
    for e in csv.DictReader(open(song.arrangement_dir(version) / "events.csv")):
        if e["instrument"] in unpitched:
            continue
        c = colors.setdefault(e["instrument"], f"C{len(colors) + 1}")
        s, d = float(e["start_s"]), float(e["dur_s"])
        ax[1].hlines(int(e["midi_note"]), s, s + d, color=c, lw=3, alpha=0.55)
    for k, c in colors.items():
        ax[1].plot([], [], color=c, lw=3, label=k)
    lo, hi = 28, 80
    ax[1].set_ylim(lo, hi)
    ax[1].set_yticks(range(lo, hi, 2))
    ax[1].set_yticklabels([pm.note_number_to_name(m) for m in range(lo, hi, 2)], fontsize=7)
    ax[1].set_xticks(np.arange(0, len(stems["vocal"]) / SR + 1, 2))
    ax[1].grid(alpha=0.3)
    ax[1].set_xlabel("time (s)")
    ax[1].legend(ncol=8, loc="upper left")
    fig.tight_layout()
    fig.savefig(out / f"render_check_{version}.png", dpi=95)
    plt.close(fig)
    print(f"wrote {out / f'render_check_{version}.png'}")
