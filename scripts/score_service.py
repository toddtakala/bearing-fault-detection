"""Score both alarms on machines in service, by the rules and pass marks frozen in docs/in-service.md.

    python scripts/score_service.py turbines      reads data/processed/service_turbines.parquet: machine, t (days), speed (rpm), rms, impact
    python scripts/score_service.py mill          reads data/processed/service_mill.parquet: the same, with machine the case number and after (True: after the repair)

rms and impact are logs, from bvib.service.levels. Writes reports/tables/service_turbines.csv, service_mill.csv and
service_mill_other.csv.
"""
import sys

import numpy as np
import pandas as pd

from bvib import intervals, io
from bvib import service as S

YEAR = 365.25
ALARMS = [("rms", 1.75), ("impact", 1.3), ("rms", 1.29)]  # the last is reported beside them, with no prediction
MIN_RPM, TURBINE_WIDTH, MILL_WIDTH, BASE_DAYS = 1000, 0.01, 0.05, 90
COUNTS = {1: 2982, 2: 3005, 3: 2670, 4: 2667, 5: 2976, 6: 2953}
# turbine, stretch, start, end (years from the start of the record; None: to the last recording), part it plays
STRETCHES = [(1, "healthy", 0, None, "healthy"), (2, "healthy", 0.15, None, "healthy"), (3, "healthy", 0, None, "healthy"), (4, "healthy", 0, None, "healthy"),
             (6, "healthy", 0, None, "healthy"), (5, "first bearing", 0, 1.15, "fault"), (5, "planet bearing", 1.25, 1.98, "reported"),
             (5, "new gearbox", 2.10, None, "reported")]
BEARING_CASES = range(1, 11)


def check_counts(d):
    got = d.groupby("machine").size().to_dict()
    if got != COUNTS:
        raise SystemExit(f"The recordings don't match the paper's Table 1, so nothing is scored.\n  expected {COUNTS}\n  found    {got}")


def turbines(d):
    rows = []
    for m, name, a, b, part in STRETCHES:
        g = d[(d.machine == m) & (d.t >= a * YEAR) & (d.t <= (b * YEAR if b else np.inf))].sort_values("t")
        start = a * YEAR
        for how in ("like with like", "as on the rigs"):
            if how == "like with like":
                k = g[g.speed >= MIN_RPM]
                base = k.t < start + BASE_DAYS
            else:
                k, base = g, pd.Series(np.arange(len(g)) < 10, index=g.index)
            for c, limit in ALARMS:
                if how == "like with like":
                    dev = S.deviation(k.speed[~base], k[c][~base], k.speed[base], k[c][base], TURBINE_WIDTH)
                else:
                    dev = (k[c][~base] - k[c][base].median()).to_numpy()
                t, on = S.alarm(k.t[~base], dev, limit)
                end = b * YEAR if b else np.nan
                rows.append({"turbine": m, "stretch": name, "part": part, "comparison": how, "alarm": c, "limit": limit, "recordings": len(dev),
                             "not_scored": 1 - np.isfinite(dev).mean() if len(dev) else np.nan, "share_on": S.share_on(on),
                             "on_in_last_30_days": S.window_share(t, on, end) if b else np.nan,
                             "healthy_30_day_stretches_that_pass": S.lookalikes(t, on) if part == "healthy" else np.nan})
    return pd.DataFrame(rows)


def mill(d):
    rows = []
    for case, g in d.groupby("machine"):
        g = g.sort_values("t")
        after, before = g[g.after], g[~g.after]
        half = len(after) // 2
        base, healthy = after[:half], after[half:]
        for c, limit in ALARMS:
            r = {"case": case, "alarm": c, "limit": limit}
            for name, k in (("before", before), ("healthy", healthy)):
                dev = S.deviation(k.speed, k[c], base.speed, base[c], MILL_WIDTH)
                t, on = S.alarm(k.t, dev, limit)
                judged = on[np.isfinite(on)]
                r |= {f"{name}_recordings": len(dev), f"{name}_scored": int(np.isfinite(dev).sum()), f"{name}_judged": len(judged), f"{name}_share_on": S.share_on(on),
                      f"{name}_on_at_end": bool(judged[-1]) if len(judged) else None}
                if name == "before":
                    r["days_on_before_repair"] = S.unbroken_since(t, on)
            r["can_be_scored"] = r["before_judged"] > 0 and r["healthy_judged"] > 0
            rows.append(r)
    return pd.DataFrame(rows)


def judge_turbines(r):
    out = []
    for c, limit in ALARMS[:2]:
        q = r[(r.comparison == "like with like") & (r.alarm == c) & (r.limit == limit)]
        quiet = q[q.part == "healthy"].share_on.mean(skipna=False)
        catch = q[q.part == "fault"].on_in_last_30_days.iloc[0]
        out.append({"alarm": c, "limit": limit, "on_before_fault": catch, "healthy_share_on": quiet, "catches": bool(catch >= 0.5), "quiet": bool(quiet <= S.QUIET),
                    "prediction_held": bool(catch >= 0.5 and quiet <= S.QUIET), "chance": q[q.part == "healthy"].healthy_30_day_stretches_that_pass.mean()})
    return pd.DataFrame(out)


def judge_mill(r):
    out = []
    for c, limit in ALARMS[:2]:
        q = r[(r.alarm == c) & (r.limit == limit) & r.case.isin(BEARING_CASES) & r.can_be_scored]
        k, n = int(q.before_on_at_end.astype(bool).sum()), len(q)
        quiet = q.healthy_share_on.mean()
        missed = intervals.miss_limits(n - k, n) if n else (np.nan, np.nan)
        out.append({"alarm": c, "limit": limit, "caught": k, "scored": n, "caught_low": 1 - missed[1], "caught_high": 1 - missed[0], "healthy_share_on": quiet,
                    "catches": k > n / 2, "quiet": bool(quiet <= S.QUIET), "prediction_held": bool(k > n / 2 and quiet <= S.QUIET),
                    "chance": q.healthy_on_at_end.astype(bool).mean()})
    return pd.DataFrame(out)


def main():
    which = sys.argv[1]
    d = pd.read_parquet(io.ROOT / f"data/processed/service_{which}.parquet")
    if which == "turbines":
        check_counts(d)
    r = {"turbines": turbines, "mill": mill}[which](d)
    r.to_csv(io.ROOT / f"reports/tables/service_{which}.csv", index=False, float_format="%.4g")
    print(r.round(3).to_string(index=False), "\n")
    print({"turbines": judge_turbines, "mill": judge_mill}[which](r).round(3).to_string(index=False))
    if which == "mill":   # the bearings at the machines' other ends, which were not changed: no prediction
        o = mill(pd.read_parquet(io.ROOT / "data/processed/service_mill_other.parquet"))
        o.to_csv(io.ROOT / "reports/tables/service_mill_other.csv", index=False, float_format="%.4g")
        print("\nThe bearings at the other end\n", o.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
