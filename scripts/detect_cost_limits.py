"""If the vibration limit is chosen by cost, on other bearings or other rigs, is it cheaper on the one left out?

detect_transfer.py found, looking back, that a looser limit than the published one costs less on all three rigs. Here the choice is
made without the scored bearing. Candidate limits are a rise of 10% to 300% in the median of five (fixed in advance). For each failure
price, the limit used on a bearing is the cheapest one on:

  Same rig           the other bearings of its rig
  Other two rigs     the two other rigs, each rig's cost counted equally
  All three rigs     every other bearing, each rig counted equally

A tie goes to the lower limit. Cost is the Phase 5 replay (a change 15 minutes after the first alarm, true or false) as a share of
running to failure. The caution uses vibration alone; the confirmed alarm also needs the fault line over its published limit.
Writes reports/tables/cost_limits.csv and cost_limits_by_bearing.csv.
"""
import numpy as np
import pandas as pd

import detect_femto as FE
import detect_memory as M
import detect_transfer as T
from bvib import detect as D

LIMITS = (1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.75, 2.0, 2.25, 2.5, 3.0, 4.0)
RATIOS = (2, 5, 10, 20, 50)
COLS = ["changes", "failures", "hours_run", "failed", "life_h"]


def cost(v, ratio):
    """Relative cost of rows of (changes, failures, hours run, failed, life)."""
    return ((v[..., 0] + ratio * v[..., 1]).sum(-1) / v[..., 2].sum(-1)) / ((ratio * v[..., 3]).sum(-1) / v[..., 4].sum(-1))


def choose(cube, keys, rig_of, me, ratio, scheme):
    """Index of the cheapest limit for bearing `me`. cube: bearings x limits x COLS."""
    others = [i for i in range(len(keys)) if i != me]
    groups = {"Same rig": [[i for i in others if rig_of[i] == rig_of[me]]],
              "Other two rigs": [[i for i in others if rig_of[i] == g] for g in T.RIGS if g != rig_of[me]],
              "All three rigs": [[i for i in others if rig_of[i] == g] for g in T.RIGS]}[scheme]
    total = np.mean([[cost(cube[g, k], ratio) for k in range(len(LIMITS))] for g in groups], axis=0)
    return int(np.argmin(np.round(total, 6)))


def main():
    recs = D.load_records() + FE.records()
    line = {(r.rig, r.name): T.score(r, M.LINE) > T.borrowed(r, ("XJTU",), recs, M.LINE) for r in recs}
    over = {T.BASE: {(r.rig, r.name): [T.score(r, M.RMS) > T.borrowed(r, ("XJTU",), recs, M.RMS), line[r.rig, r.name]] for r in recs}}
    over |= {f"x{x:g}": {(r.rig, r.name): [T.score(r, M.RMS) > np.log(x), line[r.rig, r.name]] for r in recs} for x in LIMITS}
    a = T.table(recs, over).rename(columns={"detector": "version"})
    keys, rig_of = [(r.rig, r.name) for r in recs], [r.rig for r in recs]
    rng, out, picks = np.random.default_rng(0), [], []
    for level, g in a.groupby("level", sort=False):
        g = g.set_index(["rig", "bearing", "version"])
        cube = np.stack([[g.loc[(*k, f"x{x:g}"), COLS].to_numpy(float) for x in LIMITS] for k in keys])
        base = np.stack([g.loc[(*k, T.BASE), COLS].to_numpy(float) for k in keys])
        onset = np.array([g.loc[(*k, T.BASE), "onset_h"] for k in keys])
        for ratio in RATIOS:
            for scheme in ("Same rig", "Other two rigs", "All three rigs"):
                k = np.array([choose(cube, keys, rig_of, i, ratio, scheme) for i in range(len(keys))])
                got = cube[np.arange(len(keys)), k]
                picks += [{"level": level, "ratio": ratio, "scheme": scheme, "rig": keys[i][0], "bearing": keys[i][1], "limit": LIMITS[k[i]]} for i in range(len(keys))]
                for rig in T.RIGS:
                    m = np.flatnonzero(np.array(rig_of) == rig)
                    b = rng.integers(0, len(m), (4000, len(m)))
                    with np.errstate(divide="ignore", invalid="ignore"):
                        diff = 100 * (cost(got[m][b], ratio) - cost(base[m][b], ratio))
                    diff = diff[np.isfinite(diff)]
                    lim = np.array(LIMITS)[k[m]]
                    out.append({"level": level, "ratio": ratio, "scheme": scheme, "rig": T.RIGS[rig], "limit_median": np.median(lim), "limit_min": lim.min(), "limit_max": lim.max(),
                                "cost_pct": 100 * cost(got[m], ratio), "published_cost_pct": 100 * cost(base[m], ratio), "change": 100 * (cost(got[m], ratio) - cost(base[m], ratio)),
                                "change_lo": np.quantile(diff, 0.05), "change_hi": np.quantile(diff, 0.95), "share_of_resamples_cheaper": (diff < 0).mean(),
                                "failures_left": int(got[m, 1].sum()), "published_failures_left": int(base[m, 1].sum()),
                                "changed_before_damage": int((got[m, 0] * (got[m, 2] < onset[m])).sum()), "published_changed_before_damage": int((base[m, 0] * (base[m, 2] < onset[m])).sum())})
    s = pd.DataFrame(out)
    s.to_csv("reports/tables/cost_limits.csv", index=False, float_format="%.4g")
    pd.DataFrame(picks).to_csv("reports/tables/cost_limits_by_bearing.csv", index=False)
    pd.set_option("display.width", 250)
    for level, g in s.groupby("level", sort=False):
        print(f"\n{level}")
        print(g.drop(columns="level").round(2).to_string(index=False))
        print("limits chosen (median), by scheme and failure price:")
        print(g.pivot_table(index=["scheme", "rig"], columns="ratio", values="limit_median").to_string())


if __name__ == "__main__":
    main()
