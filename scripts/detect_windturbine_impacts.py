"""The impact alarm on the wind turbine bearing, by the rule frozen in docs/impact-alarm.md. Run `extract_impacts.py windturbine` first.

50 recordings, one a day, of a bearing that failed at the inner race. Baseline: the first 10. Alarm: the median of the last five over the limit.
One bearing, so there is no false-alarm rate and no cost. Shaft speed comes from the tachometer. Writes reports/tables/windturbine_impacts.csv.
"""
import numpy as np
import pandas as pd
from scipy.io import loadmat

from bvib import detect as D
from bvib import io

N0 = 10
LIMITS = {"impact": 1.3, "impact_raw": 2.0}  # the first is the rule under test; the second is for description only


def main():
    d = pd.read_parquet(io.ROOT / "data/processed/impacts_windturbine.parquet").sort_values("n")
    files = sorted((io.RAW / "windturbine").glob("*/data-*.mat"))
    speed = np.array([1 / np.median(np.diff(loadmat(f, variable_names=["tach"])["tach"].ravel())) for f in files])
    t = pd.DataFrame({"recording": d.n + 1, "time": d.time, "speed_times_baseline": speed / np.median(speed[:N0]), "band_lo_hz": d.lo, "band_hi_hz": d.hi})
    n = len(t)
    for c, limit in LIMITS.items():
        dev = np.log(d[c].to_numpy())
        dev = dev - np.median(dev[:N0])
        m5 = D.smooth(dev[:, None])
        on = m5 > np.log(limit)
        on[:N0] = False
        t[c], t[f"{c}_median_of_five"], t[f"{c}_over_x{limit:g}"] = np.exp(dev), np.where(np.isfinite(m5), np.exp(m5), np.nan), on
        if on.any():
            first = int(np.flatnonzero(on)[0]) + 1
            share = on[first - 1:].mean()
            print(f"{c}, x{limit:g}: first alarm at recording {first} of {n} ({t.time.iloc[first - 1]:%B %d}), {n - first} before the last; on for {int(on.sum())}, {100 * share:.0f}% of those from the first")
            print("  prediction", "held" if first <= 45 and share >= 0.5 else "failed")
        else:
            print(f"{c}, x{limit:g}: never sounded; highest median of five x{np.exp(m5[N0:].max()):.2f}\n  prediction failed")
    t.to_csv(io.ROOT / "reports/tables/windturbine_impacts.csv", index=False, float_format="%.4g")
    print("speed against the impact level, rank correlation after the baseline:", round(t[["speed_times_baseline", "impact"]][N0:].corr("spearman").iloc[0, 1], 2))
    print(t.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
