"""An alarm on impacts, on the four life-test rigs: what limit does cost choose, and what does it add to the alarm on overall vibration?

Run extract_impacts.py first. Each bearing's impact level (features.impact_level) is compared with the median of its own first recordings, and the
alarm sounds when the median of the last five passes a limit on the worse sensor, as for overall vibration. The limit is chosen by the rule
that gave the 75% limit (checks.md, section 12): the cheapest at a failure cost of ten planned changes, each rig counting equally, a tie going to
the lower limit. `held out` rows score each bearing with the limit chosen on all the others. Cost is the Phase 5 replay.
Overall vibration keeps its frozen limit of x1.75. "Either" changes the bearing at whichever alarm sounds first.
Writes reports/tables/impact_sweep.csv, impact_summary.csv and impact_alarms.csv.
"""
import numpy as np
import pandas as pd

import detect_faults as F
import detect_femto as FE
import detect_ferrara as FR
import detect_memory as M
from bvib import decision as C
from bvib import detect as D
from bvib import io

LIMITS = (1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.75, 2.0, 2.25, 2.5, 3.0, 4.0)  # the candidates of detect_cost_limits.py
OVERALL, RATIO = 1.75, 10
RIGS = ("XJTU", "IMS", "FEMTO", "FERRARA")
COLS = ["changes", "failures", "hours_run", "failed", "life_h"]


def cost(v, ratio=RATIO):
    return ((v[..., 0] + ratio * v[..., 1]).sum(-1) / v[..., 2].sum(-1)) / ((ratio * v[..., 3]).sum(-1) / v[..., 4].sum(-1))


def attach(recs, column="impact"):
    """{(rig, bearing): score}: the median of five of the log impact level less the bearing's own baseline, worse sensor."""
    out = {}
    for rig in RIGS:
        d = pd.read_parquet(io.ROOT / f"data/processed/impacts_{rig.lower()}.parquet")
        by = dict(list(d.groupby("bearing")))
        for r in (r for r in recs if r.rig == rig):
            x = np.log(by[r.name].pivot(index="n", columns="sensor", values=column).to_numpy())
            assert len(x) == len(r.hours), (rig, r.name, len(x), len(r.hours))
            out[rig, r.name] = D.smooth(x - np.median(x[:r.n0], axis=0))
    return out


def judge(r, name, on):
    on = on.copy()
    on[:r.n0] = False
    failed = bool(r.fault)
    changes, failures, hours, _ = C.outcome(C.Life(r.name, r.hours, on, failed, r.onset), M.LEAD)
    return F.judge(name, r, on.astype(float), 0.5) | {"changes": changes, "failures": failures, "hours_run": hours, "failed": int(failed)}


def summary(g):
    f = g[g.fault != ""]
    return {"failures": len(f), "caught": int((f.recordings_left.fillna(0) >= 2).sum()), "median_warning_h": f.warning_h.fillna(0).median(), "false_alarms": int(g.false_alarms.sum()),
            "false_per_1000": 1000 * g.false_alarms.sum() / g.healthy_n.sum(), "healthy_time_in_alarm_pct": 100 * g.healthy_in_alarm.sum() / g.healthy_n.sum(),
            "failures_left": int(g.failures.sum()), "changed_before_damage": int((g.changes * (g.hours_run < g.onset_h)).sum()), "cost_pct": 100 * cost(g[COLS].to_numpy(float))}


def main():
    recs = D.load_records() + FE.records() + FR.records()
    rms = {(r.rig, r.name): D.smooth(r.dev[..., M.RMS]) > np.log(OVERALL) for r in recs}
    keys, rig_of = [(r.rig, r.name) for r in recs], np.array([r.rig for r in recs])
    alarms, sweep, out = [], [], []
    for column, label in (("impact", "impacts"), ("impact_raw", "impacts, tones left in")):
        s = attach(recs, column)
        rows = pd.DataFrame([judge(r, f"x{x:g}", s[r.rig, r.name] > np.log(x)) for x in LIMITS for r in recs])
        cube = np.stack([rows[rows.detector == f"x{x:g}"][COLS].to_numpy(float) for x in LIMITS], 1)
        total = lambda keep: np.mean([[cost(cube[(rig_of == rig) & keep, k]) for k in range(len(LIMITS))] for rig in RIGS], axis=0)  # noqa: E731, B023
        everyone = total(np.ones(len(recs), bool))
        limit = LIMITS[int(np.argmin(np.round(everyone, 6)))]
        held = [LIMITS[int(np.argmin(np.round(total(np.arange(len(recs)) != i), 6)))] for i in range(len(recs))]
        print(f"{label}: limit chosen on all four rigs x{limit:g}; with one bearing held out {pd.Series(held).value_counts().to_dict()}")
        for k, x in enumerate(LIMITS):
            g = rows[rows.detector == f"x{x:g}"]
            sweep += [{"indicator": label, "limit": x, "rig": rig, "mean_cost_pct_all_rigs": 100 * everyone[k]} | summary(g[g.rig == rig]) for rig in RIGS]
        alarms += [judge(r, f"{label}, held out", s[r.rig, r.name] > np.log(h)) for r, h in zip(recs, held)]
        alarms += [judge(r, f"{label}, x{limit:g}", s[r.rig, r.name] > np.log(limit)) for r in recs]
        alarms += [judge(r, f"either: overall x{OVERALL:g} or {label} held out", rms[r.rig, r.name] | (s[r.rig, r.name] > np.log(h))) for r, h in zip(recs, held)]
    alarms += [judge(r, f"overall x{OVERALL:g}", rms[r.rig, r.name]) for r in recs]
    a, w = pd.DataFrame(alarms), pd.DataFrame(sweep)
    out = pd.DataFrame([{"alarm": d, "rig": rig} | summary(g) for (d, rig), g in a.groupby(["detector", "rig"], sort=False)])
    a.to_csv("reports/tables/impact_alarms.csv", index=False, float_format="%.4g")
    w.to_csv("reports/tables/impact_sweep.csv", index=False, float_format="%.4g")
    out.to_csv("reports/tables/impact_summary.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 260, "display.max_columns", 30)
    print(out.round(2).to_string(index=False))
    print(w[w.indicator == "impacts"].pivot(index="limit", columns="rig", values=["caught", "healthy_time_in_alarm_pct", "cost_pct"]).round(1).to_string())
    print(w.groupby(["indicator", "limit"]).mean_cost_pct_all_rigs.first().unstack(0).round(1).to_string())


if __name__ == "__main__":
    main()
