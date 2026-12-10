"""Visual/numeric check of a render: per-stem short-term loudness over time + backing notes vs vocal pitch."""
import csv, json, sys
from pathlib import Path
import numpy as np, soundfile as sf, pyloudnorm as pyln, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
R = Path(__file__).resolve().parents[1]; SR = 48000
VER = sys.argv[1] if len(sys.argv) > 1 else "v3"; OUT = R / "output" / VER; tag = "_" + VER
import os
names = [n for n in ["vocal", "tanpura", "pad", "piano", "guitar", "flute", "sitar"] if os.path.exists(OUT / "stems" / f"{n}.wav")]
st = {n: sf.read(OUT / "stems" / f"{n}.wav")[0] for n in names}
meter = pyln.Meter(SR, block_size=0.4)
def st_loud(x, win=1.0, hop=0.25):
    ts, ls = [], []
    for a in np.arange(0, len(x) / SR - win, hop):
        seg = x[int(a * SR): int((a + win) * SR)]
        ms = np.mean(seg ** 2) * 2
        ls.append(10 * np.log10(ms + 1e-12) - 0.691); ts.append(a + win / 2)
    return np.array(ts), np.array(ls)
fig, ax = plt.subplots(2, 1, figsize=(22, 10), sharex=True)
print("stem   peak dBFS   max 1s-loudness   (vocal max 1s-loudness for reference)")
for n in names:
    t, l = st_loud(st[n]); ax[0].plot(t, l, label=n, lw=1.4 if n == "vocal" else 1)
    print(f"{n:8s} {20*np.log10(np.abs(st[n]).max()):6.1f}     {l.max():6.1f}")
ax[0].set_ylim(-60, -5); ax[0].legend(ncol=6); ax[0].grid(alpha=.3); ax[0].set_ylabel("1 s RMS loudness (approx LUFS)")
# notes vs pitch
rows = list(csv.DictReader(open(R / "analysis/pitch.csv")))
pt = np.array([float(r["time_s"]) for r in rows]); pmidi = np.array([float(r["midi"]) if r["midi"] else np.nan for r in rows])
pp = np.array([float(r["voiced_prob"]) for r in rows])
ph = json.load(open(R / "analysis/phrases.json")); mids = [(p["start"] + p["end"]) / 2 for p in ph]; offs = [p["off_smooth"] for p in ph]
ax[1].plot(pt, np.where(pp > .5, pmidi - np.interp(pt, mids, offs) / 100, np.nan), color="k", lw=1, label="vocal (tuning-corrected)")
cols = dict(pad="tab:green", piano="tab:blue", guitar="tab:orange", flute="tab:purple", sitar="tab:red", tanpura="0.6")
for e in csv.DictReader(open(R / "arrangement" / VER / "events.csv")):
    s, d, n = float(e["start_s"]), float(e["dur_s"]), int(e["midi_note"])
    ax[1].hlines(n, s, s + d, color=cols[e["instrument"]], lw=3 if e["instrument"] != "tanpura" else 1, alpha=.55)
lo, hi = 28, 80
ax[1].set_ylim(lo, hi); ax[1].set_yticks(range(lo, hi, 2))
import pretty_midi as pm
ax[1].set_yticklabels([pm.note_number_to_name(m) for m in range(lo, hi, 2)], fontsize=7)
ax[1].set_xticks(np.arange(0, 65, 2)); ax[1].grid(alpha=.3); ax[1].set_xlabel("time (s)")
for k, c in cols.items(): ax[1].plot([], [], color=c, lw=3, label=k)
ax[1].legend(ncol=6, loc="upper left")
fig.tight_layout(); fig.savefig(OUT / f"render_check{tag}.png", dpi=95)
