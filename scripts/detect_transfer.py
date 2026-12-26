"""Where should an alarm limit come from? Borrowed from another rig, pooled over rigs, or learned from the machine's own first hours.

Three rigs with run-to-failure tests: XJTU-SY (15 bearings), IMS (12, of which 4 failed) and FEMTO (17). The alarm is the published one
throughout: each bearing against its own first recordings, median of five, worst sensor, caution on vibration and alarm on vibration with
the fault line. Only the limits change. All versions were fixed before any result was seen.

  Limits from <rigs>     the lowest limits that keep false alarms to 1 per 1,000 healthy recordings on those rigs' bearings, less the scored one.
                         "Lowest" here means every higher limit also meets the target (detect.choose_limit, lasting): on IMS the plain rule accepts a
                         limit that is passed a quarter of the time, because one long alarm counts once.
  Fixed limit            one vibration limit for every bearing on every rig, from a 10% rise to a tripling: what any choice of limit could have cost.
  Own spread, M          borrowed XJTU-SY limits for the first M recordings after the baseline, then the bearing's own: the median of its score
                         over those M recordings plus c robust standard deviations. c is the one number carried between machines, learned on XJTU-SY.
  Own maximum, M         the same, with the limit at the highest score seen in those M recordings plus a margin learned on XJTU-SY.
  Below 6.4 / 3.2 kHz    the published rule on recordings resampled to half and a quarter of their rate, limits from XJTU-SY at that rate.

Run extract_variants.py (all three rigs) and extract_femto.py first. Writes reports/tables/transfer.csv and transfer_by_bearing.csv.
"""
import numpy as np
import pandas as pd

import detect_faults as F
import detect_femto as FE
import detect_memory as M
import detect_variants as V
from bvib import decision as C
from bvib import detect as D
from bvib import io

RIGS = {"XJTU": "XJTU-SY", "IMS": "IMS", "FEMTO": "FEMTO"}
BASE = "Limits from XJTU-SY (published)"
WINDOWS = (50, 100, 200)
GRID = {"spread": np.arange(1, 150.5, 1.0), "max": {M.RMS: np.arange(0, 0.6001, 0.01), M.LINE: np.arange(0, 10.01, 0.25)}}
KINDS = (M.RMS, M.LINE)


def score(r, k):
    return D.smooth(r.dev[..., k])


def borrowed(r, sources, recs, k, cache={}):
    """Limit for bearing r from the bearings of the source rigs, r itself left out."""
    train = tuple(q for q in recs if q.rig in sources and q is not r)
    key = (tuple(id(q) for q in train), k)
    if key not in cache:
        cache[key] = D.choose_limit([score(q, k) for q in train], list(train), lasting=True)
    return cache[key]


def own_stat(s, r, window, kind):
    w = s[r.n0 + D.SMOOTH - 1:r.n0 + window]
    w = w[np.isfinite(w)]
    if len(w) < 10:
        return None
    med = np.median(w)
    return (med, 1.4826 * np.median(np.abs(w - med))) if kind == "spread" else (w.max(), 1.0)


def own_constant(train, k, window, kind):
    """Smallest c on the grid that keeps false alarms after commissioning within the target on the training bearings."""
    grid = GRID[kind] if kind == "spread" else GRID[kind][k]
    stats = [(score(q, k), q, own_stat(score(q, k), q, window, kind)) for q in train]
    stats = [(s, q, st) for s, q, st in stats if st is not None and q.onset > q.n0 + window]
    allowed = D.TARGET * sum(q.onset - q.n0 - window for _, q, _ in stats)
    best = float(grid[-1])
    for c in grid[::-1]:                                             # from the top, so a limit that is passed all the time can't qualify
        if sum(len(D.episodes(s[q.n0 + window:q.onset] > st[0] + c * st[1])) for s, q, st in stats) > allowed:
            break
        best = float(c)
    return best


def versions(recs):
    """{version: {(rig, bearing): [vibration over its limit, line over its limit]}}"""
    xj = [r for r in recs if r.rig == "XJTU"]
    out = {}
    sources = {BASE: ("XJTU",), "Limits from IMS": ("IMS",), "Limits from FEMTO": ("FEMTO",), "Limits from the other two rigs": None, "Limits from all three rigs": ("XJTU", "IMS", "FEMTO")}
    for name, src in sources.items():
        out[name] = {(r.rig, r.name): [score(r, k) > borrowed(r, src or tuple(g for g in RIGS if g != r.rig), recs, k) for k in KINDS] for r in recs}
    for kind, label in (("spread", "Own spread"), ("max", "Own maximum")):
        for window in WINDOWS:
            got = {}
            for r in recs:
                train = [q for q in xj if q is not r]
                over = []
                for k in KINDS:
                    s = score(r, k)
                    on = s > borrowed(r, ("XJTU",), recs, k)
                    st = own_stat(s, r, window, kind)
                    if st is not None:
                        c = own_constant(train, k, window, kind)
                        on[r.n0 + window:] = s[r.n0 + window:] > st[0] + c * st[1]
                    over.append(on)
                got[r.rig, r.name] = over
            out[f"{label}, after {window} recordings"] = got
    return out


def low_rate(recs):
    sub = V.substituted([r for r in recs if r.rig != "FEMTO"])
    f = pd.read_parquet(io.ROOT / "data/processed/variants_femto.parquet")
    out = {}
    for v, name in (("rate 1/2", "Below 6.4 kHz"), ("rate 1/4", "Below 3.2 kHz")):
        fem = []
        for r in (q for q in recs if q.rig == "FEMTO"):
            g = f[(f.variant == v) & (f.bearing == r.name)]
            x = np.stack([g.pivot(index="n", columns="sensor", values=c).to_numpy() for c in ("log_rms", "f_line")], -1)
            q = D.Record(r.name, "FEMTO", r.fault, r.hours, np.full(r.dev.shape, np.nan), None, None, None, r.onset, r.onset_alt)
            q.dev[..., [M.RMS, M.LINE]] = x - np.median(x[:r.n0], axis=0)
            fem.append(q)
        rs = sub[v] + fem
        out[f"{name}, limits from XJTU-SY"] = {(r.rig, r.name): [score(r, k) > borrowed(r, ("XJTU",), rs, k) for k in KINDS] for r in rs}
    return out


def table(recs, over):
    rows = []
    for name, got in over.items():
        for r in recs:
            a, b = got[r.rig, r.name]
            for level, on in (("caution", a), ("alarm", a & b)):
                on = on.copy()
                on[:r.n0] = False
                changes, failures, hours, _ = C.outcome(C.Life(r.name, r.hours, on, bool(r.fault), r.onset), M.LEAD)
                rows.append(F.judge(name, r, on.astype(float), 0.5) | {"level": level, "changes": changes, "failures": failures, "hours_run": hours, "failed": float(bool(r.fault))})
    a = pd.DataFrame(rows)
    a["warning_min"] = 60 * a.warning_h.fillna(0)
    return a


def summary(a):
    rng, out = np.random.default_rng(0), []
    for (rig, level), part in a.groupby(["rig", "level"], sort=False):
        base = part[part.detector == BASE].set_index("bearing")
        pick = rng.integers(0, len(base), (4000, len(base)))
        for det, g in part.groupby("detector", sort=False):
            g = g.set_index("bearing").loc[base.index]
            f = g[g.fault != ""]
            with np.errstate(divide="ignore", invalid="ignore"):
                diff = 100 * (M.cost(g, 10, pick) - M.cost(base, 10, pick))
            diff = diff[np.isfinite(diff)]
            out.append({"rig": RIGS[rig], "level": level, "version": det, "failures": len(f), "alarmed_first": int((f.recordings_left.fillna(0) >= 2).sum()), "warned_15_min": int((f.warning_min >= 15).sum()),
                        "median_warning_min": f.warning_min.median(), "false_per_1000": 1000 * g.false_alarms.sum() / max(1, g.healthy_n.sum()), "healthy_time_in_alarm_pct": 100 * g.healthy_in_alarm.sum() / max(1, g.healthy_n.sum()),
                        "changed_before_damage": int((g.changes * (g.hours_run < g.onset_h)).sum()), "failures_left": int(g.failures.sum()), "cost_pct_at_10": 100 * M.cost(g, 10),
                        "cost_change": 100 * (M.cost(g, 10) - M.cost(base, 10)), "cost_change_lo": np.quantile(diff, 0.05), "cost_change_hi": np.quantile(diff, 0.95)})
    return pd.DataFrame(out)


def main():
    recs = D.load_records() + FE.records()
    over = versions(recs) | low_rate(recs)
    a = table(recs, over)
    s = summary(a)
    ratios = (1.1, 1.2, 1.3, 1.4, 1.5, 1.75, 2.0, 2.25, 2.5, 3.0)
    sweep = summary(table(recs, {BASE: over[BASE]} | {f"Fixed limit x{x:g}": {(r.rig, r.name): [score(r, M.RMS) > np.log(x)] * 2 for r in recs} for x in ratios}))
    sweep = sweep[(sweep.level == "caution") & (sweep.version != BASE)]
    sweep.to_csv("reports/tables/transfer_fixed_limits.csv", index=False, float_format="%.4g")
    a.to_csv("reports/tables/transfer_by_bearing.csv", index=False, float_format="%.4g")
    s.to_csv("reports/tables/transfer.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 250)
    for (rig, level), g in s.groupby(["rig", "level"], sort=False):
        print(f"\n{rig} {level}")
        print(g.drop(columns=["rig", "level"]).round(2).to_string(index=False))
    print("\nfixed vibration limits, caution level:")
    for c in ("cost_pct_at_10", "failures_left", "changed_before_damage", "false_per_1000"):
        print(c)
        print(sweep.pivot(index="rig", columns="version", values=c)[[f"Fixed limit x{x:g}" for x in ratios]].round(1).to_string())
    xj = [r for r in recs if r.rig == "XJTU"]
    print("\nlimits by source (vibration as a ratio, line in dB):")
    for src in (("XJTU",), ("IMS",), ("FEMTO",), ("XJTU", "IMS"), ("XJTU", "FEMTO"), ("IMS", "FEMTO"), ("XJTU", "IMS", "FEMTO")):
        train = [r for r in recs if r.rig in src]
        print(" ", "+".join(RIGS[g] for g in src), round(float(np.exp(D.choose_limit([score(q, M.RMS) for q in train], train, lasting=True))), 2), round(D.choose_limit([score(q, M.LINE) for q in train], train, lasting=True), 2),
              "| plain rule:", round(float(np.exp(D.choose_limit([score(q, M.RMS) for q in train], train))), 2), round(D.choose_limit([score(q, M.LINE) for q in train], train), 2))
    print("own-limit constants learned on all 15 XJTU-SY bearings:", {f"{kind} {w}": [own_constant(xj, k, w, kind) for k in KINDS] for kind in ("spread", "max") for w in WINDOWS})


if __name__ == "__main__":
    main()
