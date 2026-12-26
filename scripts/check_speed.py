"""Is the fault line on XJTU-SY under-read because the shaft speed is taken as nominal? Two checks.

1. Can the speed be measured from the vibration? An estimate from the shaft's harmonics is tried on Paderborn, where an encoder gives the truth.
2. If the nominal speed were wrong, some other assumed speed would show the fault line better. For each XJTU-SY bearing the line is measured on its
   last 20 recordings at assumed speeds from 2% under to 2% over nominal. The same scan on 20 early, healthy recordings shows how much a best-of-41
   search gains from nothing at all.
Writes reports/tables/speed_estimate.csv and speed_scan.csv.
"""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy.fft import next_fast_len
from scipy.signal.windows import hann

from bvib import geometry as geo
from bvib import io, stream

OFFSETS = np.round(np.arange(-2, 2.01, 0.1), 1)


def shaft_speed(x, fs, nominal_hz, span=0.03, harmonics=8, pad=16):
    """The speed within `span` of nominal whose first harmonics together stand highest over the spectrum around them."""
    n = next_fast_len(pad * x.size, real=True)
    a = np.abs(np.fft.rfft((x - x.mean()) * hann(x.size, sym=False), n))
    step = fs / n
    grid = nominal_hz * (1 + np.linspace(-span, span, 601))
    score = np.zeros(grid.size)
    for k in range(1, harmonics + 1):
        lo, hi = int(k * nominal_hz * (1 - 3 * span) / step), int(k * nominal_hz * (1 + 3 * span) / step) + 2
        score += np.interp(k * grid / step, np.arange(lo, hi), a[lo:hi]) / np.median(a[lo:hi])
    return float(grid[score.argmax()])


def estimate(path):
    x, fs, rpm = io.load_paderborn(path)
    nominal = 25.0 if "N15" in path.stem else 15.0
    return {"file": path.stem, "true_off_nominal_pct": 100 * (rpm / 60 / nominal - 1)} | {f"error_pct_{name}": 100 * (shaft_speed(x[:m], fs, nominal) / (rpm / 60) - 1) for name, m in (("4s", len(x)), ("1.28s", int(1.28 * fs)))}


def scan(job):
    c, b = job
    files, rows = io.xjtu_files(c, b), []
    n = min(20, (len(files) - 10) // 2)
    for state, pick in (("healthy", files[10:10 + n]), ("damaged", files[-n:])):
        for p in pick:
            x = io.load_xjtu(p)
            rows += [{"bearing": f"{c}_{b}", "state": state, "file": p.stem, "offset_pct": e, "line_db": stream.indicators(x, io.FS["xjtu"], io.XJTU_SHAFT_HZ[c] * (1 + e / 100), geo.XJTU)[:, 1].max()} for e in OFFSETS]
    return rows


if __name__ == "__main__":
    with ProcessPoolExecutor(16) as ex:
        e = pd.DataFrame(ex.map(estimate, io.paderborn_files()[::12]))
        s = pd.DataFrame([r for rows in ex.map(scan, [(c, b) for c in (1, 2, 3) for b in range(1, 6)]) for r in rows])
    e.to_csv(io.ROOT / "reports/tables/speed_estimate.csv", index=False, float_format="%.4g")
    print(f"Paderborn, {len(e)} files. True speed off nominal: {e.true_off_nominal_pct.min():.2f}% to {e.true_off_nominal_pct.max():.2f}%")
    for k in ("4s", "1.28s"):
        v = e[f"error_pct_{k}"].abs()
        print(f"  estimate from {k}: within 0.2% on {100 * (v < 0.2).mean():.0f}% of files, median error {v.median():.2f}%, worst {v.max():.1f}%")
    m = s.groupby(["bearing", "state", "offset_pct"]).line_db.mean().unstack("offset_pct")
    out = pd.DataFrame({"best_offset_pct": m.idxmax(axis=1), "gain_db": m.max(axis=1) - m[0.0], "line_at_nominal_db": m[0.0]}).reset_index()
    out.to_csv(io.ROOT / "reports/tables/speed_scan.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 200)
    print(out.pivot(index="bearing", columns="state", values=["best_offset_pct", "gain_db", "line_at_nominal_db"]).round(2).to_string())
    print(out.groupby("state")[["gain_db"]].describe().round(2).to_string())
    print("mean line over bearings by offset, damaged:", m.xs("damaged", level="state").mean().round(2).to_dict())
