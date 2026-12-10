"""Single water-drop "plops" by synthesis (no samples).

A drop falling into water rings a small air bubble whose pitch rises quickly as it settles (after van den Doel,
"Physically based models for liquid sounds", 2005). Here: a short sine that chirps up to a target pitch, a
weaker upper partial, a tiny impact click, and a ~30 ms decay. The target is the event's MIDI note (plus the
tuning curve), so the drops can land on scale notes instead of random pitches.
"""
import numpy as np
from scipy import signal

from .config import SR


def plop(f_end, vel, seed, decay=0.032):
    g = np.random.default_rng(seed)
    n = int(0.28 * SR)
    t = np.arange(n) / SR
    decay *= g.uniform(0.8, 1.25)
    r0 = g.uniform(0.55, 0.7)  # start pitch as a fraction of the end pitch
    f = f_end * (r0 + (1 - r0) * (1 - np.exp(-t / g.uniform(0.009, 0.016))))
    ph = 2 * np.pi * np.cumsum(f) / SR
    env = np.minimum(1, t / 0.0012) * np.exp(-t / decay)
    x = np.sin(ph) * env
    x += 0.12 * np.sin(2.08 * ph + 1.0) * np.minimum(1, t / 0.0012) * np.exp(-t / (decay * 0.45))
    k = int(0.003 * SR)  # impact click
    nz = g.standard_normal(k) * np.exp(-np.arange(k) / (0.0006 * SR))
    nz = signal.lfilter(*signal.butter(2, [1500 / (SR / 2), 7000 / (SR / 2)], "band"), nz)
    x[:k] += 0.25 * nz
    return 0.5 * x * (vel / 100)


def render(events, tuning_cents, n_samples, rng, spread=0.7):
    """Stereo drops: each event's pitch follows the tuning curve; pan is random within +-spread (reproducible)."""
    out = np.zeros((n_samples, 2))
    for i, e in enumerate(events):
        f_end = 440 * 2 ** ((e["note"] - 69 + tuning_cents(e["start"]) / 100) / 12)
        x = plop(f_end, e["vel"], seed=5000 + i)
        a = int(e["start"] * SR)
        b = min(n_samples, a + len(x))
        if b <= a:
            continue
        pn = float(rng.uniform(-spread, spread))
        out[a:b, 0] += np.cos((pn + 1) * np.pi / 4) * x[: b - a]
        out[a:b, 1] += np.sin((pn + 1) * np.pi / 4) * x[: b - a]
    return signal.lfilter(*signal.butter(2, 250 / (SR / 2), "high"), out, axis=0)
