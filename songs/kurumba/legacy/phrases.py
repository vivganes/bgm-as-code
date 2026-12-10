"""Per-phrase tuning (Sa offset) + drift-corrected degree content. Run after analyze.py."""
import numpy as np, csv, json
from pathlib import Path
R = Path(__file__).resolve().parents[1]
rows = list(csv.DictReader(open(R / "analysis/pitch.csv")))
f = lambda k: np.array([float(r[k]) if r[k] else np.nan for r in rows])
t, m, p, s = f("time_s"), f("midi"), f("voiced_prob"), f("slope_st_per_s")
conf = (p > 0.5) & np.isfinite(m)
ok = conf & (s < 3)
A = json.load(open(R / "analysis/annotations.json"))
grid = np.array([0, 204, 386, 498, 702, 884, 1000, 1200])
DEG = {0: "S", 100: "r", 200: "R", 300: "g", 400: "G", 500: "m", 600: "M", 700: "P", 800: "d", 900: "D", 1000: "n", 1100: "N"}

def fit(sel):
    mm = m[sel]; best = None
    for off in np.arange(-70, 50, 1):
        c = (mm * 100 - 5700 - off) % 1200
        d = np.min(np.abs(c[:, None] - grid[None, :]), axis=1)
        sc = np.mean(np.minimum(d, 60) ** 2)
        if best is None or sc < best[0]: best = (sc, off)
    return best[1]

out = []
for i, ph in enumerate(A["phrases"]):
    sel = ok & (t >= ph["start"]) & (t <= ph["end"])
    off = fit(sel) if sel.sum() > 40 else None
    out.append(dict(i=i + 1, start=ph["start"], end=ph["end"], n=int(sel.sum()), off=None if off is None else int(off)))
# smooth offsets: weighted by window of neighbours (phrase-level estimates are noisy)
offs = np.array([o["off"] if o["off"] is not None else np.nan for o in out], float)
mids = np.array([(o["start"] + o["end"]) / 2 for o in out])
sm = []
for k in range(len(out)):
    w = np.exp(-((mids - mids[k]) / 6.0) ** 2); w[np.isnan(offs)] = 0
    sm.append(float(np.nansum(w * np.nan_to_num(offs)) / w.sum()))
for o, v in zip(out, sm): o["off_smooth"] = round(v, 1)

def degname(c):
    c = c % 1200; k = int(round(c / 100)) * 100 % 1200
    return DEG[k] + f"{c - (round(c/100)*100):+.0f}"

for o in out:
    sel = conf & (t >= o["start"]) & (t <= o["end"])
    c = (m[sel] * 100 - 5700 - o["off_smooth"])
    oct_ = np.floor((c + 50) / 1200).astype(int)
    k = (np.round(c / 100).astype(int)) % 12
    hist = np.bincount(k, minlength=12) * 0.01
    names = ["S", "r", "R", "g", "G", "m", "M", "P", "d", "D", "n", "N"]
    top = [f"{names[j]}:{hist[j]:.2f}s" for j in np.argsort(-hist)[:5] if hist[j] > 0.05]
    # last ~300ms of confident pitch = ending note
    tl = t[sel]; cl = c
    last = cl[tl > tl.max() - 0.3] if len(tl) else []
    first = cl[tl < tl.min() + 0.3] if len(tl) else []
    def lab(x):
        if len(x) == 0: return "-"
        v = np.median(x); octv = "'" if v >= 1150 else ("." if v < -50 else "")
        return degname(v) + octv
    o.update(degrees=top, first=lab(first), last=lab(last),
             lo=lab([np.percentile(c, 3)]) if len(c) else "-", hi=lab([np.percentile(c, 97)]) if len(c) else "-")
    print(f"P{o['i']:2d} {o['start']:5.2f}-{o['end']:5.2f} Sa=A{o['off_smooth']:+5.1f}c (raw {o['off']}) "
          f"first {o['first']:>7} last {o['last']:>7} range {o['lo']}..{o['hi']}  {' '.join(o['degrees'])}")
json.dump(out, open(R / "analysis/phrases.json", "w"), indent=1)
