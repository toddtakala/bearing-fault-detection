"""An uncertainty budget for the alarm's two indicators: how much of each limit is measurement noise, and what is the smallest change the alarm can see?

Follows the usual split (Wheeler and Ganji, Introduction to Engineering Experimentation, ch. 7): random uncertainty, which averaging reduces, and systematic
uncertainty, which it doesn't; then the two combined as the root of the sum of squares. Each indicator is a change from the bearing's own baseline, so a fixed
calibration error of the sensor cancels. What is left:

  random      scatter of one recording, and of the median of five that the alarm uses
  baseline    error in the baseline itself, a median of the first 10 (XJTU-SY) or 144 (IMS) recordings; fixed for the rest of that bearing's life
  drift       slow movement of healthy running away from the baseline
  speed       for the fault line only: an error in the assumed shaft speed moves the place where the line is looked for

Uses healthy running only (from the end of the baseline to the start of damage). Writes reports/tables/uncertainty.csv and speed_sensitivity.csv.
"""
import numpy as np
import pandas as pd

import detect_faults as F
from bvib import detect as D
from bvib import geometry as geo
from bvib import io, stream

NAMES = {0: ("Vibration (log RMS)", "RMS"), 3: ("Fault line, dB", "Defect line, 2-6 kHz")}
Z95 = 1.645


def robust_sd(d):
    d = d[np.isfinite(d)]
    return 1.4826 * np.median(np.abs(d - np.median(d))) if len(d) > 3 else np.nan


def steady(x, r):
    """Healthy running with its slow movement taken out: each value less the median of the 51 around it. Left alone after damage begins."""
    out = x.copy()
    h = pd.DataFrame(x[r.n0:r.onset])
    out[r.n0:r.onset] = (h - h.rolling(51, center=True, min_periods=10).median()).to_numpy()
    return out


def budget(recs, xj):
    rows = []
    for i, (label, det) in NAMES.items():
        s = F.DETECTORS[det](xj)
        limit = D.choose_limit([s(q) for q in xj], xj)
        flat = D.choose_limit([D.smooth(steady(q.dev[..., i], q)) for q in xj], xj)   # the limit the same rule would set if healthy running never drifted
        for rig in ("XJTU", "IMS"):
            one, five, drift, base = [], [], [], []
            for r in (q for q in recs if q.rig == rig):
                h = r.dev[r.n0:r.onset, :, i]
                if len(h) < 30:
                    continue
                sd = robust_sd(np.diff(h, axis=0).ravel()) / np.sqrt(2)
                med = pd.DataFrame(h).rolling(D.SMOOTH).median().to_numpy()[D.SMOOTH - 1::D.SMOOTH]   # medians of five that share no recording
                one.append(sd)
                five.append(robust_sd(np.diff(med, axis=0).ravel()) / np.sqrt(2))
                base.append(1.2533 * sd / np.sqrt(r.n0))                                       # standard error of a median of n0 values
                if len(h) >= 75:
                    e = int(0.8 * len(h))                                                        # stop well short of the start of damage, which was judged by eye of a fitted line
                    drift.append(np.abs(np.median(h[e - 50:e], axis=0)).max())                   # how far normal running had moved from the baseline, worst sensor
            m = lambda v: float(np.median(v))  # noqa: E731
            random, fixed = m(five), np.hypot(m(base), m(drift))
            rows.append({"indicator": label, "rig": rig, "bearings": len(one), "bearings_for_drift": len(drift), "limit": limit, "limit_if_no_drift": flat, "one_recording_sd": m(one), "median_of_5_sd": random, "baseline_error": m(base),
                         "drift_median": m(drift), "drift_p90": float(np.quantile(drift, 0.9)), "combined_sd": float(np.hypot(random, fixed)),
                         "limit_over_random_sd": limit / random, "limit_over_combined_sd": limit / np.hypot(random, fixed),
                         "seen_95pct_of_the_time": limit + Z95 * random})
    return pd.DataFrame(rows)


def speed_sensitivity():
    """Change in the fault line (dB) when the assumed shaft speed is wrong by a given percentage, on healthy and damaged XJTU-SY recordings."""
    rows = []
    for c in (1, 2, 3):
        for b in range(1, 6):
            files = io.xjtu_files(c, b)
            for state, k in (("healthy", 6), ("damaged", len(files) - 3)):
                x = io.load_xjtu(files[k])
                true = stream.indicators(x, io.FS["xjtu"], io.XJTU_SHAFT_HZ[c], geo.XJTU)[:, 1]
                for e in (-2, -1, -0.5, -0.2, 0.2, 0.5, 1, 2):
                    v = stream.indicators(x, io.FS["xjtu"], io.XJTU_SHAFT_HZ[c] * (1 + e / 100), geo.XJTU)[:, 1]
                    rows += [{"bearing": f"{c}_{b}", "state": state, "speed_error_pct": e, "change_db": d} for d in v - true]
    return pd.DataFrame(rows)


def main():
    recs = D.load_records()
    t = budget(recs, [r for r in recs if r.rig == "XJTU"])
    t.to_csv(io.ROOT / "reports/tables/uncertainty.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 250)
    print(t.round(3).to_string(index=False))
    v = t[t.indicator.str.startswith("Vib")]
    print("\nvibration, as ratios to baseline: limit x%.2f; one recording +/-%s%%; median of five +/-%s%%; drift (median, 90th pct) x%s" % (
        np.exp(v.limit.iloc[0]), (100 * (np.exp(v.one_recording_sd) - 1)).round(1).tolist(), (100 * (np.exp(v.median_of_5_sd) - 1)).round(1).tolist(),
        np.exp(v[["drift_median", "drift_p90"]]).round(2).to_numpy().tolist()))
    s = speed_sensitivity()
    s.to_csv(io.ROOT / "reports/tables/speed_sensitivity.csv", index=False, float_format="%.4g")
    print("\nfault line: median and worst change (dB) against speed error (%)")
    q = s.assign(lost=s.change_db < -3).groupby(["state", "speed_error_pct"]).agg(median=("change_db", "median"), worst_drop=("change_db", "min"), share_losing_3db=("lost", "mean"))
    print(q.round(2).unstack(0).to_string())


if __name__ == "__main__":
    main()
