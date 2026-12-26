"""Would a baseline that follows slow drift give earlier warning? The Phase 2 alarm with a moving baseline, under the same rules.

uncertainty.py found that the alarm limits are wide because healthy bearings drift from their first recordings, not because the measurement is noisy. Here the baseline
moves: it is the median of the last W accepted recordings, ending LAG recordings before the present so the readings being judged are never part of it. It starts as the
Phase 2 baseline (the first N0 recordings). The alarm is still the median of the last five against a limit, worst sensor.

A moving baseline can follow slow damage as easily as slow drift. So each window is tried two ways: always following, and held, where a sensor's recordings taken while
it is over the limit are kept out of its baseline. The held limit is searched on a fixed grid, because the score depends on the limit.

Settings were fixed before any result was seen: W of 20, 50 and 100 recordings, LAG of 10. Everything else is as in detect_memory.py: limits for each XJTU-SY bearing
from the other 14 at 1 false alarm per 1,000 healthy recordings, IMS with limits from XJTU-SY alone, judged by warning time and by the Phase 5 cost replay.

Writes reports/tables/drift_baseline.csv (summary) and drift_baseline_by_bearing.csv; with --alt-onset, as in detect_memory.py.
"""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import detect_faults as F
import detect_memory as M
from bvib import decision as C
from bvib import detect as D

WINDOWS, LAG = (20, 50, 100), 10
GRID = {M.RMS: np.round(np.arange(0.02, 0.4001, 0.01), 3), M.LINE: np.round(np.arange(0.5, 8.01, 0.25), 3)}   # limits tried for the held baseline: log units, dB


def held_scores(job):
    """Scores of one bearing at every limit on the grid (run in a worker)."""
    x, n0, window, grid = job
    return [D.follow(x, n0, window, LAG, limit) for limit in grid]


def held_limit(table, train):
    """Lowest limit on the grid whose false alarms on the training bearings stay within the target. table[bearing] holds one score per grid limit."""
    allowed = D.TARGET * sum(r.onset - r.n0 for r in train)
    for k in range(len(next(iter(table.values())))):
        if sum(D.false_alarms(table[r.name][k], r, GRID_NOW[k], r.onset) for r in train) <= allowed:
            return k
    return k


def main():
    global GRID_NOW
    recs = D.load_records()
    if F.ALT:                                                       # --alt-onset: judge everything by the other rule for when damage began
        for r in recs:
            r.onset = r.onset_alt
    xj, ims = [r for r in recs if r.rig == "XJTU"], [r for r in recs if r.rig == "IMS"]
    over = {}                                                       # (variant, bearing, indicator) -> recordings over the limit
    for i in (M.RMS, M.LINE):
        base = F.single(i)(None)
        for r in xj + ims:
            train = [q for q in xj if q is not r]
            over[M.BASE, r.name, i] = base(r) > D.choose_limit([base(q) for q in train], train)
        for w in WINDOWS:
            free = {r.name: D.follow(r.dev[..., i], r.n0, w, LAG) for r in recs}
            with ProcessPoolExecutor() as pool:
                held = dict(zip([r.name for r in xj], pool.map(held_scores, [(r.dev[..., i], r.n0, w, GRID[i]) for r in xj])))
            GRID_NOW = GRID[i]
            for r in xj + ims:
                train = [q for q in xj if q is not r]
                over[f"Following, {w} recordings", r.name, i] = free[r.name] > D.choose_limit([free[q.name] for q in train], train)
                k = held_limit(held, train)
                over[f"Following and held, {w} recordings", r.name, i] = (held[r.name][k] if r.rig == "XJTU" else D.follow(r.dev[..., i], r.n0, w, LAG, GRID[i][k])) > GRID[i][k]
                over[f"Following and held, {w} recordings", r.name, "limit", i] = GRID[i][k]
    rows = []
    for name in dict.fromkeys(k[0] for k in over):
        for r in xj + ims:
            a, b = over[name, r.name, M.RMS], over[name, r.name, M.LINE]
            for level, on in (("caution", a), ("alarm", a & b)):
                on = on.copy()
                on[:r.n0] = False
                changes, failures, hours, _ = C.outcome(C.Life(r.name, r.hours, on, bool(r.fault), r.onset), M.LEAD)
                rows.append(F.judge(name, r, on.astype(float), 0.5) | {"level": level, "target": 1, "in_alarm_at_onset": bool(on[r.onset - 1]) if r.onset > r.n0 else False,
                                                                       "changes": changes, "failures": failures, "hours_run": hours,
                                                                       "rms_limit": over.get((name, r.name, "limit", M.RMS), np.nan), "line_limit": over.get((name, r.name, "limit", M.LINE), np.nan)})
    a = pd.DataFrame(rows)
    a["caught"] = a.recordings_left.fillna(0) >= 2
    a["warning_h"] = a.warning_h.where(a.caught, 0.0)
    a["share"] = a.warning_h / a.life_h
    s = M.summarize(a).drop(columns="target")
    a.to_csv(f"reports/tables/drift_baseline_by_bearing{M.TAG}.csv", index=False, float_format="%.4g")
    s.to_csv(f"reports/tables/drift_baseline{M.TAG}.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 250)
    print(s[["level", "rig", "detector", "caught", "median_warning_h", "mean_share", "gain_points", "gain_lo", "gain_hi", "bearings_earlier", "bearings_later", "false_per_1000", "healthy_time_in_alarm_pct"]].round(2).to_string(index=False))
    print(s[["level", "rig", "detector", "cost_pct_at_5", "cost_pct_at_10", "cost_pct_at_20", "cost_change_at_10", "cost_change_lo", "cost_change_hi", "changed_before_damage", "failures_left"]].round(1).to_string(index=False))
    print("\nheld limits (median over bearings):", a[a.rig == "XJTU"].groupby("detector")[["rms_limit", "line_limit"]].median().dropna().round(2).to_dict("index"))
    x = a[(a.rig == "XJTU") & (a.level == "caution")]
    print("\nXJTU-SY caution, warning in hours by bearing:")
    print(x.pivot(index="bearing", columns="detector", values="warning_h").round(2).to_string())
    c = M.chosen_without(a)
    for level, g in c.groupby("level"):
        print(f"\n{level}: version with the longest warning on the other 14 bearings:", g.chosen.value_counts().to_dict(), f"| mean share {100 * g.share.mean():.1f}% against {100 * g.base_share.mean():.1f}% for the Phase 2 rule")
    for level, (picks, got, base) in M.cheapest_without(a).items():
        print(f"{level}: cheapest version on the other 14 bearings: {picks} | cost {got:.0f}% against {base:.0f}% for the Phase 2 rule")


if __name__ == "__main__":
    main()
