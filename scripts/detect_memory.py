"""Would a chart with memory give more warning than the Phase 2 alarm? CUSUM and EWMA under the same rules.

The Phase 2 alarm looks at the median of the last five recordings. CUSUM and EWMA charts add up small shifts over many recordings, so they should see slow growth sooner.
Everything else is as in detect_faults.py: each XJTU-SY bearing is judged with a limit learned from the other 14, at the same false-alarm target, and IMS with limits from
XJTU-SY alone. The settings were fixed before any result was seen: CUSUM reference values of 0.5, 1, 2 and 4 standard deviations, EWMA weights of 0.05, 0.1, 0.2 and 0.4.

Warning time alone flatters a chart that false-alarms early and then stays in alarm, because it is still "in alarm" when damage starts. So each chart is also replayed as a
maintenance policy, as in decide.py: the bearing is changed 15 minutes after its first alarm, true or false, and a false alarm throws away the rest of its life.

Writes reports/tables/memory_charts.csv (summary), memory_charts_by_bearing.csv and memory_charts_tradeoff.csv. With --alt-onset the start of damage is judged by the
other rule (a lasting 1.25x rise) and the tables get _alt_onset in their names.
"""
import numpy as np
import pandas as pd

import detect_faults as F
from bvib import decision as C
from bvib import detect as D

RMS, LINE = 0, 3                 # positions in detect.INDICATORS
TARGETS = [0.5, 1, 2, 5]         # false alarms allowed per 1,000 healthy recordings; Phase 2 used 1
BASE = "Median of 5 (Phase 2)"
TAG = "_alt_onset" if F.ALT else ""
LEAD, RATIOS = 0.25, (5, 10, 20)  # hours from alarm to change; cost of a failure in planned changes


def noise(train, i):
    """Standard deviation of one healthy recording around its neighbours, pooled over bearings (robust, from first differences)."""
    d = np.concatenate([np.diff(r.dev[r.n0:r.onset, :, i], axis=0).ravel() for r in train if r.onset - r.n0 > 2])
    d = d[np.isfinite(d)]
    return 1.4826 * np.median(np.abs(d - np.median(d))) / np.sqrt(2)


def chart(i, step):
    """A detector from a recursion c -> step(c, z), run on each sensor from the end of the baseline; the score is the worst sensor."""
    def make(train):
        s = noise(train, i)

        def score(r):
            z = np.nan_to_num(r.dev[..., i] / s)
            out, c = np.zeros(z.shape), np.zeros(z.shape[1])
            for t in range(r.n0, len(z)):
                c = out[t] = step(c, z[t])
            return out.max(1)
        return score
    return make


def variants(i):
    v = {BASE: F.single(i)}
    v |= {f"CUSUM, k = {k:g}": chart(i, lambda c, z, k=k: np.maximum(0, c + z - k)) for k in (0.5, 1, 2, 4)}
    v |= {f"EWMA, weight {w:g}": chart(i, lambda c, z, w=w: w * z + (1 - w) * c) for w in (0.05, 0.1, 0.2, 0.4)}
    return v


def run(target):
    D.TARGET = target / 1000
    recs = D.load_records()
    if F.ALT:                                                       # --alt-onset: judge everything by the other rule for when damage began
        for r in recs:
            r.onset = r.onset_alt
    xj, ims = [r for r in recs if r.rig == "XJTU"], [r for r in recs if r.rig == "IMS"]
    rms, line, rows = variants(RMS), variants(LINE), []
    for name in rms:
        for r in xj + ims:
            train = [q for q in xj if q is not r]
            over = []
            for make in (rms[name], line[name]):
                s = make(train)
                over.append(s(r) > D.choose_limit([s(q) for q in train], train))
            for level, on in (("caution", over[0]), ("alarm", over[0] & over[1])):
                on = on.copy()
                on[:r.n0] = False
                changes, failures, hours, _ = C.outcome(C.Life(r.name, r.hours, on, bool(r.fault), r.onset), LEAD)
                rows.append(F.judge(name, r, on.astype(float), 0.5) | {"level": level, "target": target, "in_alarm_at_onset": bool(on[r.onset - 1]) if r.onset > r.n0 else False,
                                                                       "changes": changes, "failures": failures, "hours_run": hours})
    a = pd.DataFrame(rows)
    a["caught"] = a.recordings_left.fillna(0) >= 2
    a["warning_h"] = a.warning_h.where(a.caught, 0.0)
    a["share"] = a.warning_h / a.life_h
    return a


def cost(g, ratio, rows=slice(None)):
    """Cost per running hour as a share of running the same bearings to failure. `rows` picks bearings (for the bootstrap)."""
    v = g[["changes", "failures", "hours_run", "failed", "life_h"]].to_numpy(float)[rows]
    return ((v[..., 0] + ratio * v[..., 1]).sum(-1) / v[..., 2].sum(-1)) / ((ratio * v[..., 3]).sum(-1) / v[..., 4].sum(-1))


def summarize(a):
    rng, out = np.random.default_rng(0), []
    a = a.assign(failed=(a.fault != "").astype(float))
    for (target, level, rig, det), g in a.groupby(["target", "level", "rig", "detector"], sort=False):
        f = g[g.fault != ""].set_index("bearing")
        b = a[(a.target == target) & (a.level == level) & (a.rig == rig) & (a.detector == BASE) & (a.fault != "")].set_index("bearing")
        gain = (f.share - b.share).to_numpy()
        boot = gain[rng.integers(0, len(gain), (4000, len(gain)))].mean(1)
        every = a[(a.target == target) & (a.level == level) & (a.rig == rig) & (a.detector == BASE)].set_index("bearing").loc[g.bearing]
        pick = rng.integers(0, len(g), (4000, len(g)))
        with np.errstate(divide="ignore", invalid="ignore"):      # an IMS draw can hold no failed bearing; those draws are left out
            extra = 100 * (cost(g, 10, pick) - cost(every, 10, pick))
        extra = extra[np.isfinite(extra)]
        money = {f"cost_pct_at_{r}": 100 * cost(g, r) for r in RATIOS} | {"cost_change_at_10": 100 * (cost(g, 10) - cost(every, 10)), "cost_change_lo": np.quantile(extra, 0.05), "cost_change_hi": np.quantile(extra, 0.95),
                                                                         "changed_before_damage": int((g.changes * (g.hours_run < g.onset_h)).sum()), "failures_left": int(g.failures.sum()), "in_alarm_at_onset": int(g.in_alarm_at_onset.sum())}
        out.append(money | {"target": target, "level": level, "rig": rig, "detector": det, "failures": len(f), "caught": int(f.caught.sum()), "median_warning_h": f.warning_h.median(),
                    "mean_share": f.share.mean(), "gain_points": 100 * gain.mean(), "gain_lo": 100 * np.quantile(boot, 0.05), "gain_hi": 100 * np.quantile(boot, 0.95),
                    "bearings_earlier": int((gain > 0).sum()), "bearings_later": int((gain < 0).sum()),
                    "false_per_1000": 1000 * g.false_alarms.sum() / g.healthy_n.sum(), "healthy_time_in_alarm_pct": 100 * g.healthy_in_alarm.sum() / g.healthy_n.sum()})
    return pd.DataFrame(out)


def chosen_without(a):
    """For each XJTU-SY bearing, the chart with the longest average warning on the other 14, then its result on that bearing."""
    rows = []
    for level in ("caution", "alarm"):
        g = a[(a.rig == "XJTU") & (a.level == level) & (a.target == 1)]
        share = g.pivot(index="bearing", columns="detector", values="share")
        for b in share.index:
            pick = share.drop(index=b).mean().idxmax()
            rows.append({"level": level, "bearing": b, "chosen": pick, "share": share.loc[b, pick], "base_share": share.loc[b, BASE]})
    return pd.DataFrame(rows)


def cheapest_without(a):
    """The same choice made on cost at a failure price of 10: cheapest on the other 14, then that chart's outcome on the bearing left out."""
    a, out = a.assign(failed=1.0), {}
    for level in ("caution", "alarm"):
        g = a[(a.rig == "XJTU") & (a.level == level) & (a.target == 1)]
        by = {d: v.set_index("bearing") for d, v in g.groupby("detector")}
        rows = []
        for b in by[BASE].index:
            pick = min(by, key=lambda d: cost(by[d].drop(index=b), 10))
            rows.append(by[pick].loc[[b]].assign(chosen=pick))
        got = pd.concat(rows)
        out[level] = (got.chosen.value_counts().to_dict(), 100 * cost(got, 10), 100 * cost(by[BASE], 10))
    return out


def main():
    a = pd.concat([run(t) for t in TARGETS])
    s = summarize(a)
    a[a.target == 1].to_csv(f"reports/tables/memory_charts_by_bearing{TAG}.csv", index=False, float_format="%.4g")
    s[s.target == 1].drop(columns="target").to_csv(f"reports/tables/memory_charts{TAG}.csv", index=False, float_format="%.4g")
    s.to_csv(f"reports/tables/memory_charts_tradeoff{TAG}.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 250)
    one = s[s.target == 1]
    print(one[["level", "rig", "detector", "caught", "median_warning_h", "mean_share", "gain_points", "gain_lo", "gain_hi", "false_per_1000", "healthy_time_in_alarm_pct", "in_alarm_at_onset"]].round(2).to_string(index=False))
    print(one[["level", "rig", "detector", "cost_pct_at_5", "cost_pct_at_10", "cost_pct_at_20", "cost_change_at_10", "cost_change_lo", "cost_change_hi", "changed_before_damage", "failures_left"]].round(1).to_string(index=False))
    print("\nXJTU-SY caution at other false-alarm targets: mean share of life as warning, and healthy time in alarm (%)")
    x = s[(s.rig == "XJTU") & (s.level == "caution")]
    print((100 * x.pivot(index="detector", columns="target", values="mean_share")).round(1).to_string())
    print(x.pivot(index="detector", columns="target", values="healthy_time_in_alarm_pct").round(1).to_string())
    c = chosen_without(a)
    for level, g in c.groupby("level"):
        print(f"\n{level}: chart with the longest warning on the other 14 bearings:", g.chosen.value_counts().to_dict(), f"| mean share {100 * g.share.mean():.1f}% against {100 * g.base_share.mean():.1f}% for the Phase 2 rule")
    for level, (picks, got, base) in cheapest_without(a).items():
        print(f"{level}: cheapest chart on the other 14 bearings: {picks} | cost {got:.0f}% against {base:.0f}% for the Phase 2 rule")


if __name__ == "__main__":
    main()
