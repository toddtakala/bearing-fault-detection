"""One signal format for every rig, so that a model can't tell rigs or recorders apart by sampling rate or bandwidth.

Each recording is resampled to 12 kHz, cut at 5.5 kHz and divided into windows of 33 shaft turns. This matters on CWRU, where every
healthy file was recorded at 48 kHz and most faulty ones at 12 kHz, and on Paderborn, which has interference above about 10 kHz.
Features are ratios only. RMS is left out: sensors, units and mounting differ between rigs.
"""
from fractions import Fraction

import numpy as np
from scipy.signal import resample_poly

from . import features as F

FS = 12000
TOP = 5500
REVS = 33

LINES = [f"{b}_{k}" for b in "fb" for k in ("bpfo", "bpfi", "bsf2")] + ["f_bpfi_side", "f_bsf2_side", "f_ftf"]
SHAPE = ["kurtosis", "crest", "f_sk", "b_sk", "shaft1", "shaft2", "shaft3", "share_0_1000", "share_1000_2500", "share_2500_5500"]


def common(x, fs):
    """The recording at 12 kHz with nothing above 5.5 kHz."""
    r = Fraction(FS, int(fs))
    x = np.asarray(x, float) - np.mean(x)
    if r != 1:
        x = resample_poly(x, r.numerator, r.denominator)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(x.size, 1 / FS)
    X *= np.clip((TOP - f) / 200 + 1, 0, 1) * (f <= TOP)
    return np.fft.irfft(X, x.size)


def split(x, shaft_hz, fs=FS):
    """Windows of 33 turns that don't overlap."""
    m = int(REVS * fs / shaft_hz)
    return [x[i * m:(i + 1) * m] for i in range(x.size // m)]


def white(w, shaft_hz=None):
    """Cepstral pre-whitening: every frequency up to TOP at the same amplitude, with its phase kept."""
    X = np.fft.rfft(w - w.mean())
    f = np.fft.rfftfreq(w.size, 1 / FS)
    keep = (f > 0) & (f <= TOP) & (np.abs(X) > 0)
    return np.fft.irfft(np.where(keep, X / np.where(keep, np.abs(X), 1), 0), w.size)


def noshaft(w, shaft_hz):
    """The window without what lies within 0.06 orders of a multiple of shaft speed."""
    X = np.fft.rfft(w - w.mean())
    o = np.fft.rfftfreq(w.size, 1 / FS) / shaft_hz
    X[np.abs(o - np.round(o)) < 0.06] = 0
    return np.fft.irfft(X, w.size)


def window_features(w, shaft_hz, bearing):
    x, X, n = F.prepare(w)
    t = F.time_features(x)
    out = {"kurtosis": t["kurtosis"], "crest": t["crest"]}
    p = np.abs(X)**2
    f = np.fft.rfftfreq(n, 1 / FS)
    total = p[1:].sum()
    out |= {f"shaft{h}": np.sqrt(p[np.abs(f / shaft_hz - h) < 0.05].sum() / total) for h in (1, 2, 3)}
    out |= {f"share_{a}_{b}": p[(f > a) & (f <= b)].sum() / total for a, b in ((0, 1000), (1000, 2500), (2500, 5500))}
    z, fe = F.band_signal(X, n, FS, 2000, TOP)
    q = np.abs(z)**2
    out |= {"f_sk": (q**2).mean() / q.mean()**2 - 2} | {f"f_{k}": v for k, v in F.defect_lines(z, fe, shaft_hz, bearing, F.BLOCK_REVS).items()}
    best = max(F._bands(X, n, FS, shaft_hz, bearing, top=TOP), key=lambda r: max(r["bpfo"], r["bpfi"]))
    return out | {f"b_{k}": v for k, v in best.items()}
