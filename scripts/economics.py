"""The cost replay as savings: planned changes saved for each bearing life, the failure cost at which an alarm breaks even, and what happens if
a change made at short notice costs more than a planned one.

    python scripts/economics.py

Made after the results were seen. Reads tables already in reports/tables and writes economics.csv. Limits are held fixed as the failure cost changes.
"""
import numpy as np
import pandas as pd

T = "reports/tables/"


def policies():
    d = pd.read_csv(T + "alarm_variants_by_bearing.csv").query("detector == 'Median of 5 (Phase 2)'")
    i = pd.read_csv(T + "impact_alarms.csv").query("detector == 'overall x1.75'")
    t = pd.read_csv(T + "transfer_by_bearing.csv").query("detector == 'Limits from XJTU-SY (published)' and rig == 'FEMTO' and level == 'caution'")
    f = pd.read_csv(T + "ferrara_alarms.csv").query("start == 'rms' and level == 'caution'")
    for rig in ("XJTU", "IMS"):
        yield rig, "caution x1.29", d[(d.rig == rig) & (d.level == "caution")]
        yield rig, "confirmed", d[(d.rig == rig) & (d.level == "alarm")]
    yield "FEMTO", "caution x1.29", t
    yield "FERRARA", "caution x1.29", f[f.detector.str.startswith("x1.29")]
    for rig in ("XJTU", "IMS", "FEMTO"):
        yield rig, "caution x1.75", i[i.rig == rig]
    yield "FERRARA", "caution x1.75", f[f.detector.str.startswith("x1.75")]


def share(changes, failures, hours, lives, run_failures, r, change=1):
    """Cost per hour as a share of running to failure. hours and lives are totals; change is the cost of a change in planned changes."""
    return (change * changes + r * failures) / hours / (r * run_failures / lives)


def break_even(changes, failures, hours, lives, run_failures, change=1):
    """The failure cost above which the alarm costs less than running to failure."""
    return change * changes / (hours / lives * run_failures - failures)


def table():
    rows = []
    for rig, alarm, d in policies():
        x = d.changes.sum(), d.failures.sum(), d.hours_run.sum(), d.life_h.sum(), d.fault.notna().sum()
        rows.append({"rig": rig, "alarm": alarm, "changes": x[0], "failures_left": x[1], "life_used": x[2] / x[3], "break_even": break_even(*x)}
                    | {f"saved_per_life_at_{r}": r * (1 - share(*x, r)) for r in (3, 5, 10, 50)}
                    | {f"cost_pct_at_10_if_a_change_costs_{k}": 100 * share(*x, 10, k) for k in (1, 2, 3)})
    return pd.DataFrame(rows)


def random_alarm(lives, r=10, reps=200_000, seed=0):
    """What an alarm with no skill costs: each bearing changed at a random moment of its life, no failure missed. Shares of running to failure."""
    hours = np.random.default_rng(seed).random((reps, len(lives))) @ np.asarray(lives)
    return share(len(lives), 0, hours, np.sum(lives), len(lives), r)


if __name__ == "__main__":
    t = table()
    t.to_csv(T + "economics.csv", index=False, float_format="%.4g")
    print(t.round(2).to_string(index=False))
    for rig, g in t.groupby("rig"):
        a, b = (g[g.alarm == f"caution {x}"].iloc[0] for x in ("x1.29", "x1.75"))
        for r in (1.5, 2, 5, 10, 50, 70, 75, 1000):
            ca, cb = ((x.changes + r * x.failures_left) / x.life_used for x in (a, b))
            print(rig, r, "x1.75 cheaper" if cb < ca else "x1.29 cheaper", end="; ")
        print()
    f = random_alarm(pd.read_csv(T + "ferrara_alarms.csv").drop_duplicates("bearing").life_h)
    print(f"An alarm at a random moment of each Ferrara life costs less than running to failure in {(f < 1).mean():.2%} of draws, typically {np.median(f):.0%}")
