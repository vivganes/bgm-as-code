"""Mixing helpers: shared synthetic reverb, EQ, loudness, true peak."""
import numpy as np
from scipy import signal

from .config import SR


def fit_len(x, n):
    """Stereo array of exactly n samples (mono is duplicated, short input zero-padded)."""
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    if len(x) >= n:
        return x[:n]
    return np.vstack([x, np.zeros((n - len(x), 2))])


def make_ir(rt_low=2.3, rt_mid=1.9, rt_high=1.1, length=3.0, predelay=0.018, seed=7):
    """Stereo impulse response: decorrelated noise in 3 bands, each with its own decay time (RT60)."""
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


class Reverb:
    def __init__(self, ir=None, return_highpass=220):
        self.ir = make_ir() if ir is None else ir
        self.hp = signal.butter(2, return_highpass, "high", fs=SR, output="sos")

    def __call__(self, x, send):
        n = len(x)
        wet = np.stack([signal.fftconvolve(x[:, 0], self.ir[:, 0])[:n], signal.fftconvolve(x[:, 1], self.ir[:, 1])[:n]], 1)
        return signal.sosfilt(self.hp, wet, axis=0) * send


def highpass(x, hz, order=2):
    return signal.sosfilt(signal.butter(order, hz, "high", fs=SR, output="sos"), x, axis=0)


def peaking(x, f0, gain_db, q):
    """RBJ peaking EQ."""
    A = 10 ** (gain_db / 40)
    w = 2 * np.pi * f0 / SR
    al = np.sin(w) / (2 * q)
    b = [1 + al * A, -2 * np.cos(w), 1 - al * A]
    a = [1 + al / A, -2 * np.cos(w), 1 - al / A]
    return signal.lfilter(b, a, x, axis=0)


def true_peak_db(x):
    up = signal.resample_poly(x, 4, 1, axis=0)
    return 20 * np.log10(np.max(np.abs(up)) + 1e-12)
