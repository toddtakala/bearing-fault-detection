"""Vibration features from one recording. Everything is in multiples of shaft speed or is a ratio, so rigs can be compared.

Definitions, because sources differ:
  crest factor  peak / RMS
  kurtosis      ordinary, about 3 for Gaussian noise (not excess kurtosis)
  line strength peak amplitude near a predicted line over the median amplitude around it, in dB, averaged over harmonics

Record length sets what can be told apart: a record of R shaft turns resolves about 2/R orders with a Hann window. On a
6203 bearing BPFO is 3.054 and 2 x BSF is 3.99, next to 3 and 4 times shaft speed, so short records can't separate them.
"""
import numpy as np
from scipy.fft import next_fast_len
from scipy.linalg import solve_toeplitz
from scipy.signal import lfilter, resample
from scipy.signal.windows import hann, tukey

HARMONICS = (1, 2, 3)
TOL = 0.015          # slip and speed error allowed around a predicted line
COMMON_HZ = 6000     # the slowest-sampled rig (CWRU at 12 kHz) sees nothing above this
BLOCK_REVS = 32      # block length that every rig can supply (IMS files hold about 34 turns)


def time_features(x):
    c = x - x.mean()
    rms = np.sqrt((c**2).mean())
    peak = np.abs(c).max()
    return {"rms": rms, "peak": peak, "crest": peak / rms, "kurtosis": (c**4).mean() / rms**4}


# --- choosing a band ---------------------------------------------------------------------------------------------------

def band_signal(X, n, fs, lo, hi):
    """Complex envelope of the band [lo, hi] Hz and its sampling rate, from X = rfft(x), by keeping only that band."""
    a, b = int(np.ceil(lo * n / fs)), int(hi * n / fs)
    b = min(b, X.size - 1)
    m = next_fast_len(b - a)  # a hair wider, for speed
    m = m if a + m <= X.size else b - a
    b = a + m
    return np.fft.ifft(X[a:b] * tukey(m, 0.2)) * (2 * m / n), fs * m / n


def kurtogram(X, n, fs, min_width, top=None):
    """Spectral kurtosis of bands from half of 0-`top` Hz down to `min_width` wide. Rows of (lo, hi, kurtosis); 0 is Gaussian.

    A band wide enough for its narrowest useful width keeps the third harmonic of the fastest defect line.
    """
    rows = []
    for parts in (2, 3, 4, 6, 8, 12, 16, 24, 32):
        w = min(top or fs / 2, fs / 2) / parts
        if w < min_width:
            break
        for i in range(parts):
            z, _ = band_signal(X, n, fs, i * w, (i + 1) * w)
            p = np.abs(z)**2
            rows.append((i * w, (i + 1) * w, (p**2).mean() / p.mean()**2 - 2))
    return np.array(rows)


# --- impact level: how sharp is the sharpest band? ---------------------------------------------------------------------

IMPACT_FS = 25600    # recordings sampled faster are brought down to this, the fastest of the life-test rigs
IMPACT_WIDTH = 1000  # narrowest band, Hz: keeps the separate impacts of a bearing turning 25 to 40 times a second apart
IMPACT_BLOCK = 1.0   # seconds
IMPACT_ORDER = 200   # samples of past signal used to predict the next one
IMPACT_EDGE = 0.05   # share dropped at each end of a band, where filtering rings


def unpredictable(x, order=IMPACT_ORDER):
    """What linear prediction can't foresee: gear and shaft tones go, while noise and impacts stay (Randall, 2021, sections 5.3 and 7.3.2)."""
    x = x - x.mean()
    m = next_fast_len(2 * x.size, real=True)
    r = np.fft.irfft(np.abs(np.fft.rfft(x, m))**2, m)[:order + 1] / x.size
    r[0] *= 1 + 1e-9
    a = solve_toeplitz(r[:-1], r[1:])
    return lfilter(np.r_[1, -a], [1], x)[order:]


def impact_level(x, fs, clean=True):
    """How sharp the sharpest frequency band is: fourth moment over squared second, 2 for noise. Returns the level and the band (lo, hi).

    It needs no bearing geometry and no shaft speed. A recording of two seconds or more is read in one-second blocks, and each band takes the
    median of its blocks, so that one knock from elsewhere doesn't set the value. `clean` takes out steady tones first.
    """
    x = np.asarray(x, float)
    if fs > IMPACT_FS:
        x, fs = resample(x - x.mean(), round(x.size * IMPACT_FS / fs)), IMPACT_FS
    k = max(1, int(x.size / fs / IMPACT_BLOCK))
    bands = [(i * w, (i + 1) * w) for parts in (2, 3, 4, 6, 8, 12) if (w := fs / 2 / parts) >= IMPACT_WIDTH for i in range(parts)]
    levels = []
    for block in np.split(x[:x.size // k * k], k):
        _, X, n = prepare(unpredictable(block) if clean else block)
        row = []
        for lo, hi in bands:
            z, _ = band_signal(X, n, fs, lo, hi)
            d = int(IMPACT_EDGE * z.size)
            p = np.abs(z[d:z.size - d])**2
            row.append((p**2).mean() / p.mean()**2)
        levels.append(row)
    level = np.median(levels, axis=0)
    i = int(level.argmax())
    return float(level[i]), *bands[i]


# --- envelope spectrum and defect lines --------------------------------------------------------------------------------

def envelope_spectrum(z, fs_env, shaft_hz, revs=None):
    """Squared envelope spectrum against shaft orders. `revs` averages half-overlapping blocks that long; None uses it all."""
    e = np.abs(z)**2
    e = e / e.mean() - 1
    m = e.size if revs is None else min(e.size, int(revs * fs_env / shaft_hz))
    w = hann(m, sym=False)
    nfft = next_fast_len(4 * m, real=True)
    starts = range(0, e.size - m + 1, max(1, m // 2))
    p = np.mean([np.abs(np.fft.rfft(e[s:s + m] * w, nfft))**2 for s in starts], axis=0)
    return np.fft.rfftfreq(nfft, 1 / fs_env) / shaft_hz, 2 * np.sqrt(p) / w.sum()


def line_strength(orders, amp, line, harmonics=HARMONICS, tol=TOL):
    step = orders[1]
    out = []
    for h in harmonics:
        c = h * line
        if c + 1 > orders[-1]:
            break
        a, b = int(c * (1 - tol) / step), int(np.ceil(c * (1 + tol) / step)) + 1
        l, r = max(0, int((c - 1) / step)), int((c + 1) / step)
        out.append(20 * np.log10(amp[a:b].max() / np.median(amp[l:r])))
    return float(np.mean(out)) if out else np.nan


def defect_lines(z, fs_env, shaft_hz, bearing, revs=None):
    o, a = envelope_spectrum(z, fs_env, shaft_hz, revs)
    f = bearing.orders
    out = {k: line_strength(o, a, f[k]) for k in ("bpfo", "bpfi", "bsf", "bsf2", "ftf")}
    out["bpfi_side"] = np.mean([line_strength(o, a, f["bpfi"] + s, (1,)) for s in (-1, 1)])        # damage turning with the shaft
    out["bsf2_side"] = np.mean([line_strength(o, a, f["bsf2"] + s * f["ftf"], (1,)) for s in (-1, 1)])  # ... with the cage
    return out


# --- other frequency and wavelet features ------------------------------------------------------------------------------

def spectrum_features(X, n, fs, shaft_hz):
    p = np.abs(X)**2
    f = np.fft.rfftfreq(n, 1 / fs)
    total = p[1:].sum()
    out = {f"shaft{h}": np.sqrt(p[np.abs(f / shaft_hz - h) < 0.05].sum() / total) for h in (1, 2, 3)}
    for lo, hi in ((0, 1000), (1000, 2500), (2500, 6000)):  # every rig samples past 12 kHz, so all have these
        out[f"share_{lo}_{hi}"] = p[(f > lo) & (f <= hi)].sum() / total
    return out


def wavelet_features(x, levels=4):
    import pywt  # here, because the edge detector needs nothing else from it

    c = pywt.wavedec(x - x.mean(), "db8", level=levels)
    energy = np.array([(k**2).sum() for k in c])
    out = {f"wav_share{levels - i + 1 if i else 'A'}": e for i, e in enumerate(energy / energy.sum())}
    out["wav_kurtosis"] = max((k**4).mean() / (k**2).mean()**2 for k in c[1:])
    return out


def prepare(x):
    """Signal without its mean, its spectrum and its length, less a few samples so the FFTs are fast."""
    x = np.asarray(x, float)
    n = x.size - x.size % 2
    while next_fast_len(n, real=True) != n:
        n -= 2
    x = x[:n] - x[:n].mean()
    return x, np.fft.rfft(x), n


def extract(x, fs, shaft_hz, bearing, fixed=(2000, 6000)):
    """All features of one recording. Defect lines are measured five ways, to compare them:
    b_ the 2 kHz band where BPFO or BPFI stands out most (the one to use, see docs/features.md); f_ fixed band; k_ kurtogram band below COMMON_HZ; ku_ kurtogram band over the full spectrum (all in 32-turn blocks);
    fl_ fixed band over the whole record."""
    x, X, n = prepare(x)
    out = time_features(x) | spectrum_features(X, n, fs, shaft_hz) | wavelet_features(x) | {"revs": n / fs * shaft_hz}
    width = 3.5 * bearing.orders["bpfi"] * shaft_hz
    for pre, top in (("k_", COMMON_HZ), ("ku_", None)):
        kg = kurtogram(X, n, fs, width, top)
        lo, hi, sk = kg[kg[:, 2].argmax()]
        z, fe = band_signal(X, n, fs, lo, hi)
        out |= {pre + "lo": lo, pre + "hi": hi, pre + "sk": sk}
        out |= {pre + k: v for k, v in defect_lines(z, fe, shaft_hz, bearing, BLOCK_REVS).items()}
    z, fe = band_signal(X, n, fs, fixed[0], min(fixed[1], fs / 2))
    out |= {f"f_{k}": v for k, v in defect_lines(z, fe, shaft_hz, bearing, BLOCK_REVS).items()}
    out |= {f"fl_{k}": v for k, v in defect_lines(z, fe, shaft_hz, bearing).items()}
    best = max(_bands(X, n, fs, shaft_hz, bearing), key=lambda r: max(r["bpfo"], r["bpfi"]))
    out |= {f"b_{k}": v for k, v in best.items()}
    return out


# --- the same lines in every band, to compare ways of choosing one ------------------------------------------------------

def band_table(x, fs, shaft_hz, bearing, width=2000, step=1000, top=24000):
    """Spectral kurtosis and defect lines in overlapping 2 kHz bands. One dict per band."""
    x, X, n = prepare(x)
    return _bands(X, n, fs, shaft_hz, bearing, width, step, top)


def _bands(X, n, fs, shaft_hz, bearing, width=2000, step=1000, top=24000):
    rows = []
    for lo in range(0, int(min(top, fs / 2)) - width + 1, step):
        z, fe = band_signal(X, n, fs, lo, lo + width)
        p = np.abs(z)**2
        o, a = envelope_spectrum(z, fe, shaft_hz, BLOCK_REVS)
        rows.append({"lo": lo, "sk": (p**2).mean() / p.mean()**2 - 2}
                    | {k: line_strength(o, a, bearing.orders[k]) for k in ("bpfo", "bpfi", "bsf2")})
    return rows
