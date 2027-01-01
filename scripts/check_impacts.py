"""Could chance, the exact limit or shaft speed explain the impact alarm on the wind turbine? Made after the result (docs/impact-alarm.md).

  Healthy look-alikes  healthy running on the four rigs cut into 50-recording records, each against its own first 10 and judged by the turbine's
                       prediction: how often does a healthy bearing pass it?
  Limit                the day the turbine alarm would have started at other limits.
  Speed                the impact level on days within 1% of the baseline speed.

Run extract_impacts.py and detect_windturbine_impacts.py first. Writes reports/tables/impact_lookalikes.csv.
"""
import numpy as np
import pandas as pd

import detect_faults as F  # noqa: F401  (detect_femto needs it imported first)
import detect_femto as FE
import detect_ferrara as FR
import detect_impacts as I
from bvib import detect as D
from bvib import io

LENGTH, N0, LIMIT = 50, 10, 1.3


def passes(x):
    """The turbine's prediction on one record of LENGTH recordings (x sensors) of the log impact level."""
    on = D.smooth(x - np.median(x[:N0], axis=0)) > np.log(LIMIT)
    on[:N0] = False
    first = np.flatnonzero(on)
    return bool(len(first)) and first[0] + 1 <= 45 and on[first[0]:].mean() >= 0.5


def main():
    rows = []
    for r in D.load_records() + FE.records() + FR.records():
        d = pd.read_parquet(io.ROOT / f"data/processed/impacts_{r.rig.lower()}.parquet")
        x = np.log(d[d.bearing == r.name].pivot(index="n", columns="sensor", values="impact").to_numpy())[:r.onset]
        hits = [passes(x[a:a + LENGTH]) for a in range(0, len(x) - LENGTH + 1, LENGTH)]
        if hits:
            rows.append({"rig": r.rig, "bearing": r.name, "healthy_records": len(hits), "passed": sum(hits), "share": np.mean(hits)})
    d = pd.DataFrame(rows)
    d.to_csv("reports/tables/impact_lookalikes.csv", index=False, float_format="%.4g")
    by = d.groupby("rig").agg(bearings=("share", "size"), records=("healthy_records", "sum"), passed=("passed", "sum"), mean_share=("share", "mean"))
    print(by.round(3).to_string())
    print(f"each rig and bearing counting equally: {100 * by.mean_share.mean():.0f}%")

    t = pd.read_csv("reports/tables/windturbine_impacts.csv")
    m, late = t.impact_median_of_five.to_numpy(), t.recording >= 35
    for x in I.LIMITS:
        on = np.flatnonzero((m > x) & (np.arange(len(t)) >= N0))
        print(f"x{x:g}: first alarm at recording {on[0] + 1 if len(on) else 'never'}")
    same = (t.speed_times_baseline - 1).abs() < 0.01
    print(f"impact level within 1% of the baseline speed: first 10 days {t.impact[same & (t.recording <= N0)].median():.2f}, "
          f"from recording 35 {t.impact[same & late].median():.2f} (lowest {t.impact[same & late].min():.2f}, {int((same & late).sum())} days); "
          f"faster days from 35 {t.impact[~same & late].median():.2f}")


if __name__ == "__main__":
    main()
