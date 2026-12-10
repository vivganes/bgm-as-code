"""Tanpura drone by additive synthesis (no samples): harmonics with a moving "jawari" formant."""
import numpy as np
from scipy import signal

from .config import SR


def pluck(f0, dur, vel, seed, jawari=2.5):
    """One string pluck. `jawari` = strength of the sweeping spectral bump (the buzzy shimmer); 4.0 is
    bright, 2.5 sits further under a voice."""
    g = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    K = int(min(7000 / f0, 120))
    # the bump sweeps up quickly after the pluck, then slowly falls back
    centre = 2.5 + 15 * (1 - np.exp(-t / 0.25)) * np.exp(-t / 2.8) + 2.0 * np.sin(2 * np.pi * 0.7 * t) * np.exp(-t / 2)
    att = np.minimum(1, t / 0.006)
    B = 4e-6  # slight stiffness inharmonicity
    for k in range(1, K + 1):
        fk = k * f0 * np.sqrt(1 + B * k * k)
        if fk > 9000:
            break
        bump = 1 + jawari * np.exp(-((k - centre) / (2.2 + 0.12 * k)) ** 2)
        dec = np.exp(-t * (0.28 + 0.045 * k))
        out += (k ** -0.85) * bump * dec * att * np.sin(2 * np.pi * fk * t + g.uniform(0, 2 * np.pi))
    nz = g.standard_normal(int(0.02 * SR)) * np.exp(-np.arange(int(0.02 * SR)) / (0.004 * SR))  # pluck noise
    nz = signal.lfilter(*signal.butter(2, [800 / (SR / 2), 4000 / (SR / 2)], "band"), nz)
    out[: len(nz)] += 0.6 * nz
    fl = int(0.3 * SR)
    out[-fl:] *= np.linspace(1, 0, fl)
    return out / 8 * (vel / 64)


def render(events, tuning_cents, n_samples, rng, sa_note, string_pan=None, jawari=2.5, fade_in=1.2, fade_out=3.0):
    """Render tanpura events (from Arrangement.tanpura_pattern) to stereo. Each pluck's pitch follows the
    tuning curve at its start; the two Sa strings alternate with a 2-cent difference, like a real instrument."""
    string_pan = string_pan or {}
    total = n_samples / SR
    out = np.zeros((n_samples, 2))
    s_count = 0
    for i, e in enumerate(events):
        alt = e["note"] == sa_note and s_count % 2
        detune = float(rng.uniform(-1.5, 1.5)) + (2.0 if alt else 0.0)
        s_count += e["note"] == sa_note
        alt = e["note"] == sa_note and s_count % 2
        f0 = 440 * 2 ** ((e["note"] - 69 + (tuning_cents(e["start"]) + detune) / 100) / 12)
        x = pluck(f0, e["dur"], e["vel"], seed=1000 + i, jawari=jawari)
        a = int(e["start"] * SR)
        b = min(n_samples, a + len(x))
        pn = string_pan.get(e["note"], 0) + (0.12 if alt else 0)
        out[a:b, 0] += np.cos((pn + 1) * np.pi / 4) * x[: b - a]
        out[a:b, 1] += np.sin((pn + 1) * np.pi / 4) * x[: b - a]
    fi = np.minimum(1, np.arange(n_samples) / (fade_in * SR))
    fo = np.clip((total - 0.3 - np.arange(n_samples) / SR) / fade_out, 0, 1)
    out *= (fi * fo)[:, None]
    return signal.lfilter(*signal.butter(2, 45 / (SR / 2), "high"), out, axis=0)
