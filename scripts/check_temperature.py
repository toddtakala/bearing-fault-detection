"""Does temperature explain why healthy vibration wanders on FEMTO, and does correcting for it rescue the alarm?

FEMTO is the only rig here with a temperature record: one reading a minute on 13 of its 17 runs (its unit is not stated). Two runs have
readings that can't be temperatures and are left out. On the other 11:

1. In healthy running, how much of the movement in vibration goes with temperature, and how much with running time alone?
2. A corrected alarm: vibration less a slope times the rise in temperature since the baseline. The slope is one number per sensor,
   fitted on the other runs' healthy data, so nothing about the scored run is used. Scored with the frozen XJTU-SY limit and with
   limits learned on the other FEMTO runs, against the same alarm without the correction on the same 11 runs.
Writes reports/tables/temperature.csv (per run) and temperature_alarm.csv.
"""
import copy

import numpy as np
import pandas as pd

import detect_faults as F
import detect_femto as FE
import detect_memory as M
import detect_transfer as T
from bvib import detect as D
from bvib import io


def with_temperature(recs):
    t = pd.read_parquet(io.ROOT / "data/processed/temperature_femto.parquet")
    out, dropped = [], []
    for r in recs:
        g = t[t.bearing == r.name].sort_values("minute").temperature.to_numpy()
        if not len(g):
            continue
        if ((g < 0) | (g > 200)).mean() > 0.02 or g[0] > 150:
            dropped.append(r.name)
            continue
        q = copy.copy(r)
        q.temp = g[np.minimum(np.arange(len(r.hours)) // 6, len(g) - 1)]   # one temperature file for every six recordings
        q.rise = q.temp - np.median(q.temp[:r.n0])
        out.append(q)
    return out, dropped


def r2(y, *xs):
    A = np.column_stack([np.ones(len(y)), *xs])
    res = y - A @ np.linalg.lstsq(A, y, rcond=None)[0]
    return 1 - res.var() / y.var()


def slope(train):
    """Vibration (log) per unit of temperature rise, for each sensor, through the origin, over the training runs' healthy recordings."""
    x = np.concatenate([q.rise[q.n0:q.onset] for q in train])
    y = np.concatenate([q.dev[q.n0:q.onset, :, M.RMS] for q in train])
    return (x[:, None] * y).sum(0) / (x**2).sum()


def corrected(r, beta):
    q = copy.copy(r)
    q.dev = r.dev.copy()
    q.dev[..., M.RMS] = r.dev[..., M.RMS] - beta * r.rise[:, None]
    return q


def main():
    xj = [r for r in D.load_records() if r.rig == "XJTU"]
    frozen = tuple(D.choose_limit([T.score(q, k) for q in xj], xj) for k in T.KINDS)
    recs, dropped = with_temperature(FE.records())
    print(len(recs), "runs with a usable temperature record; left out for impossible readings:", dropped)
    rows = []
    for r in recs:
        h = slice(r.n0, r.onset)
        if r.onset - r.n0 < 60:
            continue
        y, temp, time = r.dev[h, :, M.RMS].mean(1), r.rise[h], np.arange(r.onset - r.n0, dtype=float)
        rows.append({"bearing": r.name, "healthy_recordings": len(y), "temperature_rise": float(np.percentile(temp, 95)), "vibration_wander": float(np.exp(np.percentile(np.abs(y), 95))),
                     "r2_temperature": r2(y, temp), "r2_time": r2(y, time), "r2_both": r2(y, temp, time), "slope_pct_per_10": 100 * (np.exp(10 * (temp * y).sum() / (temp**2).sum()) - 1)})
    d = pd.DataFrame(rows)
    d.to_csv("reports/tables/temperature.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 220)
    print(d.round(2).to_string(index=False))
    print("medians:", d[["temperature_rise", "vibration_wander", "r2_temperature", "r2_time", "r2_both", "slope_pct_per_10"]].median().round(2).to_dict())

    fixed = [corrected(r, slope([q for q in recs if q is not r])) for r in recs]
    print("slope on all runs, % per 10 units, by sensor:", (100 * (np.exp(10 * slope(recs)) - 1)).round(1))
    versions = {}
    for name, rs in (("No correction", recs), ("Corrected for temperature", fixed)):
        versions[f"{name}, frozen limits"] = FE.judge(name + ", frozen limits", rs, frozen)
        own = {r.name: tuple(D.choose_limit([T.score(q, k) for q in rs if q is not r], [q for q in rs if q is not r], lasting=True) for k in T.KINDS) for r in rs}
        versions[f"{name}, limits from the other runs"] = FE.judge(name + ", limits from the other runs", rs, own)
    a = pd.DataFrame([row for v in versions.values() for row in v])
    a = a[a.level == "caution"].assign(warning_min=lambda x: 60 * x.warning_h.fillna(0), failed=1.0)
    rng, out = np.random.default_rng(0), []
    pick = rng.integers(0, len(recs), (4000, len(recs)))
    base = {k: a[a.detector == f"No correction, {k}"].set_index("bearing") for k in ("frozen limits", "limits from the other runs")}
    for det, g in a.groupby("detector", sort=False):
        g = g.set_index("bearing")
        b = base[det.split(", ", 1)[1]].loc[g.index]
        diff = 100 * (M.cost(g, 10, pick) - M.cost(b, 10, pick))
        out.append({"version": det, "runs": len(g), "vibration_limit": g.rms_limit.median(), "warned_15_min": int((g.warning_min >= 15).sum()), "median_warning_min": g.warning_min.median(),
                    "false_per_1000": 1000 * g.false_alarms.sum() / g.healthy_n.sum(), "healthy_time_in_alarm_pct": 100 * g.healthy_in_alarm.sum() / g.healthy_n.sum(),
                    "changed_before_damage": int((g.changes * (g.hours_run < g.onset_h)).sum()), "failures_left": int(g.failures.sum()), "cost_pct_at_10": 100 * M.cost(g, 10),
                    "cost_change": 100 * (M.cost(g, 10) - M.cost(b, 10)), "cost_change_lo": np.quantile(diff, 0.05), "cost_change_hi": np.quantile(diff, 0.95)})
    s = pd.DataFrame(out)
    s.to_csv("reports/tables/temperature_alarm.csv", index=False, float_format="%.4g")
    print(s.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
