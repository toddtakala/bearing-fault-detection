"""Check the IMS tests: file counts, time gaps, dead channels; and settle the sampling rate and geometry from the data.

Writes reports/audit_ims.csv (one row per file and channel).
"""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.signal import butter, hilbert, sosfiltfilt

from bvib.geometry import IMS

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/ims"


def load(path):
    return pd.read_csv(path, sep="\t", header=None, dtype=np.float32).to_numpy()


def stats(job):
    test, path = job
    x = load(path).astype(float)
    c = x - x.mean(0)
    rms = c.std(0)
    kurt = (c**4).mean(0) / np.where(rms > 0, rms, np.nan)**4
    return [{"test": test, "file": path.name, "ch": i + 1, "n": len(x), "mean": x[:, i].mean(), "rms": rms[i],
             "kurtosis": kurt[i], "peak": np.abs(x[:, i]).max()} for i in range(x.shape[1])]


def envelope_spectrum(x, fs, band):
    y = sosfiltfilt(butter(4, band, "bandpass", fs=fs, output="sos"), x - x.mean())
    e = np.abs(hilbert(y))
    return np.fft.rfftfreq(len(x), 1 / fs), np.abs(np.fft.rfft((e - e.mean()) * np.hanning(len(e))))**2


def main():
    tests = {}
    for n in ("1st", "2nd", "3rd"):
        for d in [p for p in (RAW / n).rglob("*") if p.is_dir()]:
            files = sorted(f for f in d.iterdir() if f.is_file() and f.name[:2] == "20")
            if files:
                tests[n if n not in tests else f"{n}:{d.name}"] = files
    jobs = [(t, f) for t, fs in tests.items() for f in fs]
    with ProcessPoolExecutor(16) as ex:
        a = pd.DataFrame([r for rs in ex.map(stats, jobs, chunksize=32) for r in rs])
    (ROOT / "reports").mkdir(exist_ok=True)
    a.to_csv(ROOT / "reports/audit_ims.csv", index=False, float_format="%.5g")

    for t, files in tests.items():
        when = pd.to_datetime([f.name for f in files], format="%Y.%m.%d.%H.%M.%S")
        gap = pd.Series(when).diff().dt.total_seconds() / 60
        g = a[a.test == t]
        print(f"\n{t}: {len(files)} files in {files[0].parent.name}, {when[0]} to {when[-1]}; rows per file {sorted(g.n.unique())}")
        print("  minutes between files:", gap.round().value_counts().head(3).to_dict(), "| gaps over 1 h:", int((gap > 60).sum()),
              "| longest (h):", round(gap.max() / 60, 1))
        print("  files with a near-dead channel (rms < 10% of its median):",
              g[g.rms < 0.1 * g.groupby("ch").rms.transform("median")].groupby("ch").file.nunique().to_dict())
        early, late = files[len(files) // 10], files[-len(files) // 50]
        print("  median rms by channel:", g.groupby("ch").rms.median().round(3).to_dict())
        print("  rms, last 2% / first 20%:", {c: round(v.rms.iloc[-len(v) // 50:].median() / v.rms.iloc[:len(v) // 5].median(), 2)
                                              for c, v in g.groupby("ch")})

    # Sampling rate and geometry: average the envelope spectra of test 2, bearing 1 (outer race fault), late in life.
    print("\nTest 2, bearing 1, files 700-800: strongest envelope lines, in cycles per file")
    files = tests["2nd"][700:800]
    p = np.mean([envelope_spectrum(load(f)[:, 0].astype(float), 1.0, (0.1, 0.24))[1] for f in files], 0)
    p[:20] = 0
    for k in np.argsort(p)[::-1][:8]:
        print(f"  bin {k}: {k * 20000 / 20480:.1f} Hz if fs = 20,000; {k:.1f} Hz if fs = 20,480; power {p[k] / np.median(p):.0f}x median")
    print("  predicted BPFO at 2000 rpm:", round(IMS.frequencies(2000 / 60)["bpfo"], 1), "Hz")
    # Mains pickup gives a clock that doesn't depend on geometry or shaft speed.
    print("Raw spectrum peak nearest 60 Hz multiples (all tests, healthy early files):")
    for t in tests:
        sp = np.mean([np.abs(np.fft.rfft(load(f) * np.hanning(20480)[:, None], axis=0))**2 for f in tests[t][100:160]], 0).mean(1)
        for h in (1, 3, 5, 9, 15):
            lo, hi = int(60 * h * 0.985), int(60 * h * 1.04) + 1
            k = lo + int(sp[lo:hi].argmax())
            print(f"  {t}: {60 * h} Hz -> bin {k}, implied fs {60 * h * 20480 / k:.0f}, {sp[k] / np.median(sp[lo - 20:hi + 20]):.0f}x local median")


if __name__ == "__main__":
    main()
