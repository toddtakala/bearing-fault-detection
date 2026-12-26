"""Phase 2, second half: the combined rule, the warning-time distribution, and warning against false alarms.

Writes reports/tables/combined_rule.csv, warning_distribution.csv, tradeoff.csv and tradeoff_by_bearing.csv (for Phase 5).
"""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy.stats import beta

import detect_faults as F
from bvib import detect as D

LINE = "Defect line, 2-6 kHz"
TARGETS = np.array([.2, .5, 1, 2, 3, 5, 10, 20, 40]) / 1000


def setup():
    recs = D.load_records()
    return [r for r in recs if r.rig == "XJTU"], [r for r in recs if r.rig == "IMS"]


def limits(name, xj, r):
    """Score of record r and its limit, learned without r."""
    train = [q for q in xj if q is not r]
    s = F.DETECTORS[name](train)
    return s(r), D.choose_limit([s(q) for q in train], train)


def combined():
    xj, ims = setup()
    rows = []
    for r in xj + ims:
        (a, la), (b, lb) = limits("RMS", xj, r), limits(LINE, xj, r)
        rms, both = a > la, (a > la) & (b > lb)
        rms[:r.n0] = both[:r.n0] = False
        e, n = r.onset, len(a)
        first = lambda o: e + np.flatnonzero(o[e:])[0] if o[e:].any() else None  # noqa: E731
        i, j = first(rms), first(both)
        rise = np.stack([D.smooth(r.races[..., k]) for k in (0, 1)])
        name = lambda k: None if k is None else ("outer", "inner")[int(rise[:, k].argmax())]  # noqa: E731
        hours = lambda k: np.nan if k is None else r.hours[-1] - r.hours[k]  # noqa: E731
        starts = D.episodes(rms[:e])
        rows.append({"rig": r.rig, "bearing": r.name, "fault": r.fault, "life_h": r.hours[-1], "healthy_n": max(0, e - r.n0),
                     "rms_warning_h": hours(i) if r.fault else np.nan, "both_warning_h": hours(j) if r.fault else np.nan,
                     "both_left": np.nan if j is None or not r.fault else n - 1 - j,
                     "false_rms": len(starts), "false_both": len(D.episodes(both[:e])),
                     "named_at_rms": name(i) if r.fault else None, "named_at_both": name(j) if r.fault else None, "named_at_end": name(n - 1) if r.fault else None})
    return pd.DataFrame(rows)


def one_target(job):
    det, target = job
    D.TARGET = target
    xj, ims = setup()
    rows = []
    for r in xj:
        s, l = limits(det, xj, r)
        rows.append(F.judge(det, r, s, l))
    make = F.DETECTORS[det](xj)
    l = D.choose_limit([make(q) for q in xj], xj)
    rows += [F.judge(det, r, make(r), l) for r in ims]
    return pd.DataFrame(rows).assign(target_per_1000=1000 * target)


def clopper(k, n, level=0.9):
    a = (1 - level) / 2
    return (0 if k == 0 else beta.ppf(a, k, n - k + 1)), (1 if k == n else beta.ppf(1 - a, k + 1, n - k))


if __name__ == "__main__":
    c = combined()
    c.to_csv("reports/tables/combined_rule.csv", index=False, float_format="%.4g")
    print(c[c.fault != ""].round(2).to_string())
    for rig, g in c.groupby("rig"):
        f = g[g.fault != ""]
        one = f[f.fault.isin(["inner", "outer"])]
        print(rig, "caught by both:", int((f.both_left.fillna(-1) >= 2).sum()), "of", len(f), "| false alarms RMS", g.false_rms.sum(), "both", g.false_both.sum(), "per 1000:",
              round(1000 * g.false_rms.sum() / g.healthy_n.sum(), 2), round(1000 * g.false_both.sum() / g.healthy_n.sum(), 2),
              "| median warning h", round(f.rms_warning_h.fillna(0).median(), 2), round(f.both_warning_h.fillna(0).median(), 2),
              "| race named right (single race):", {k: f"{(one[k] == one.fault).sum()}/{len(one)}" for k in ("named_at_rms", "named_at_both", "named_at_end")})

    x = pd.read_csv("reports/tables/alarms.csv").query("detector == 'RMS' and rig == 'XJTU'")
    w, share = x.warning_h.fillna(0).to_numpy(copy=True), (x.warning_h / x.life_h).fillna(0).to_numpy(copy=True)
    w[x.recordings_left.fillna(0) < 2] = share[x.recordings_left.fillna(0) < 2] = 0
    rng = np.random.default_rng(0)
    pick = rng.integers(0, 15, (10000, 15))
    rows = []
    for label, v in (("hours", w), ("share", share)):
        for q in (0.1, 0.25, 0.5, 0.75, 0.9):
            lo, hi = np.percentile(np.quantile(v[pick], q, axis=1), [5, 95])
            rows.append({"measure": label, "what": f"P{int(100 * q)}", "value": np.quantile(v, q), "lo": lo, "hi": hi})
    for m in (10, 15, 30, 60, 120):
        k = int((w * 60 >= m - 1e-6).sum())
        lo, hi = clopper(k, 15)
        rows.append({"measure": "bearings", "what": f"at least {m} min", "value": k / 15, "lo": lo, "hi": hi})
    t = pd.DataFrame(rows)
    t.to_csv("reports/tables/warning_distribution.csv", index=False, float_format="%.3g")
    print(t.round(2).to_string())
    print("warning h by condition:", {c: np.sort(w[x.bearing.str[0] == c]).round(2).tolist() for c in "123"})

    jobs = [(d, t) for d in ("RMS", LINE, "T2 chart", "Isolation forest") for t in TARGETS]
    with ProcessPoolExecutor(18) as ex:
        a = pd.concat(ex.map(one_target, jobs), ignore_index=True)
    a.to_csv("reports/tables/tradeoff_by_bearing.csv", index=False, float_format="%.4g")
    a["share"] = (a.warning_h / a.life_h).fillna(0)
    a["got"] = a.recordings_left.fillna(0) >= 2
    f = a[a.fault != ""].groupby(["rig", "detector", "target_per_1000"]).agg(caught=("got", "sum"), failures=("got", "size"), median_share=("share", "median"), mean_share=("share", "mean"))
    g = a.groupby(["rig", "detector", "target_per_1000"]).agg(fa=("false_alarms", "sum"), n=("healthy_n", "sum"), alarm=("healthy_in_alarm", "sum"))
    f["false_per_1000"], f["in_alarm_pct"] = 1000 * g.fa / g.n, 100 * g.alarm / g.n
    f.reset_index().to_csv("reports/tables/tradeoff.csv", index=False, float_format="%.4g")
    print(f.round(2).to_string())
