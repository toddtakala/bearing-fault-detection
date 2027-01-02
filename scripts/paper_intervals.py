"""Every 90% interval in the study's write-up, by the methods docs/intervals.md chose, with the old one beside it. Writes reports/tables/paper_intervals.csv.

Values don't change, only intervals. The phase tables (policy_cost.csv, femto_summary.csv and so on) keep the plain bootstrap they were made with.
Also writes cost_change_by_bearing.csv: for two alarms on the same bearings, which bearings the difference in cost comes from.
"""
import numpy as np
import pandas as pd

import decide as P
import detect_cost_limits as L
import detect_femto as FE
import detect_memory as M
import detect_onset as O
import detect_transfer as T
from bvib import decision as C
from bvib import detect as D
from bvib import intervals as I

TABLES = "reports/tables/"


def lives(v, price=10):
    """Rows for intervals.cost_interval from a list of decision.Life."""
    o = np.array([C.outcome(b, 0.25) for b in v])
    return np.stack([o[:, 0] + price * o[:, 1], o[:, 2], [float(b.failed) for b in v], [b.hours[-1] for b in v]], -1)


def main():
    rows = []

    def add(where, what, value, old, new):
        rows.append({"where": where, "what": what, "value": value, "old_lo": old[0], "old_hi": old[1], "lo": float(new[0]), "hi": float(new[1])})

    def cost(where, what, v, price=10):
        w = I.weights(len(v), 20000)
        add(where, what, np.exp(I.log_cost(v)[0]) / price, *(np.array(I.cost_interval(v, how, w, price=price)) / price for how in ("percentile", "misses")))

    # Table S1: four rules for when damage began
    recs = D.load_records()
    xj, ims = [r for r in recs if r.rig == "XJTU"], [r for r in recs if r.rig == "IMS"]
    table = {(r.rig, r.name): O.starts(r) for r in recs if r.fault}
    for rule in O.RULES:
        O.apply(recs, table, rule)
        for level, v in O.both_levels(xj, ims)[1].items():
            cost("Table S1", f"XJTU-SY {level}, start from {rule}", lives([b for g, b in v if g == "XJTU"]))

    # Table S2: warning times
    x = pd.read_csv(TABLES + "alarms.csv").query("detector == 'RMS' and rig == 'XJTU'")
    missed = (x.recordings_left.fillna(0) < 2).to_numpy()
    old = pd.read_csv(TABLES + "warning_distribution.csv").set_index(["measure", "what"])
    for name, v, top in (("hours", x.warning_h.fillna(0).to_numpy(), np.inf), ("share", (x.warning_h / x.life_h).fillna(0).to_numpy(), 1.0)):
        v = np.where(missed, 0, v)
        for q in (0.1, 0.25, 0.5, 0.75, 0.9):
            o = old.loc[(name, f"P{int(100 * q)}")]
            add("Table S2", f"{name} P{int(100 * q)}", np.quantile(v, q), (o.lo, o.hi), I.percentile_interval(v, q, ceiling=top))

    # Table 4 and Table 6: FEMTO and Ferrara
    f = pd.read_csv(TABLES + "femto_alarms.csv").query("level == 'caution'")
    for k, g in f.groupby("detector", sort=False):
        cost("Table 4", k, np.stack([g.changes + 10 * g.failures, g.hours_run, np.ones(len(g)), g.life_h], -1))
    f = pd.read_csv(TABLES + "ferrara_alarms.csv").query("start == 'rms'")
    for (k, level), g in f.groupby(["detector", "level"], sort=False):
        cost("Table 6", f"{level}, {k}", np.stack([g.changes + 10 * g.failures, g.hours_run, np.ones(len(g)), g.life_h], -1))

    # Table 5: acting on the two alarms
    v = P.alarms(0.001)
    for level, b in v.items():
        for price in (2, 3, 5, 10, 20, 50):
            cost("Table 5", f"XJTU-SY {level}, a failure costs {price}", lives([y for g, y in b if g == "XJTU"], price), price)
    b = np.array([y.hours[-1] for g, y in v["RMS alarm"] if g == "XJTU"])
    pick = np.random.default_rng(0).integers(0, 15, (4000, 15))
    add("Section S8", "Weibull shape of life, all loads on one line", I.weibull_shape(b), np.quantile(I.weibull_shape(b[pick]), [0.05, 0.95]), I.shape_interval(b))

    # Table S3: balanced accuracy. The network has one run for each split; repeats are averaged as in diagnose_faults.summary
    d = pd.concat([pd.read_csv(TABLES + n) for n in ("diagnosis_by_bearing.csv", "network_by_bearing.csv")])
    was = pd.concat([pd.read_csv(TABLES + n) for n in ("diagnosis.csv", "network.csv")]).drop_duplicates(["experiment", "model"]).set_index(["experiment", "model"])
    for (e, m), g in d.groupby(["experiment", "model"], sort=False):
        cls = [c.to_numpy() for _, c in g.groupby(["fault", "bearing"]).right.mean().groupby("fault")]
        if (e, m) in was.index and min(map(len, cls)) > 1:
            o = was.loc[(e, m)]
            add("Table S3", f"{e} | {m}", np.mean([c.mean() for c in cls]), (o.lo, o.hi), I.balanced_interval(cls))
    h = pd.read_csv(TABLES + "healthy_reference_by_bearing.csv").groupby(["experiment", "model", "fault", "bearing"]).right.mean().unstack(0)
    e = (h["real|with"] - h["real|without"]).loc["Rule, strongest band"].dropna()
    cls = [c.to_numpy() for _, c in e.groupby("fault")]
    add("Section S10", "gain from a healthy reference, real damage", np.mean([c.mean() for c in cls]), I.balanced_interval(cls, "percentile"), I.balanced_interval(cls, "t", bounds=(-1, 1)))

    t = pd.DataFrame(rows)
    t.to_csv(TABLES + "paper_intervals.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 250, "display.max_rows", 500, "display.max_colwidth", 90)
    print(t[(t["where"] != "Table S3") | t.what.str.contains("Paderborn")].round(3).to_string(index=False))

    # Differences between two alarms: no method holds, so count the bearings instead
    recs = D.load_records() + FE.records()
    limit = pd.read_csv(TABLES + "cost_limits_by_bearing.csv").query("level == 'caution' and ratio == 10 and scheme == 'All three rigs'").set_index(["rig", "bearing"]).limit
    out = []
    for r in recs:
        s = T.score(r, M.RMS)
        for name, lim in (("first", T.borrowed(r, ("XJTU",), recs, M.RMS)), ("by cost", np.log(limit[r.rig, r.name]))):
            on = s > lim
            on[:r.n0] = False
            c, fl, hrs, _ = C.outcome(C.Life(r.name, r.hours, on, bool(r.fault), r.onset), M.LEAD)
            out.append({"rig": r.rig, "bearing": r.name, "alarm": name, "changed": c, "failed": fl, "hours_run": hrs, "life_h": r.hours[-1], "before_damage": bool(c and hrs < r.hours[r.onset]), "had_failed": bool(r.fault)})
    g = pd.read_csv(TABLES + "ferrara_alarms.csv").query("start == 'rms' and level == 'caution'")
    out += [{"rig": "FERRARA", "bearing": b.bearing, "alarm": "first" if "1.29" in b.detector else "by cost", "changed": b.changes, "failed": b.failures, "hours_run": b.hours_run, "life_h": b.life_h,
             "before_damage": bool(b.changes and b.hours_run < b.onset_h), "had_failed": True} for b in g.itertuples()]
    c = pd.DataFrame(out).pivot(index=["rig", "bearing", "life_h", "had_failed"], columns="alarm")
    c.columns = [f"{a}, {b}" for a, b in c.columns]
    c.reset_index().to_csv(TABLES + "cost_change_by_bearing.csv", index=False, float_format="%.4g")
    n = pd.DataFrame({"missed by both": (c["failed, first"] + c["failed, by cost"] == 2), "missed only by the new limit": c["failed, by cost"] > c["failed, first"], "missed only by the first": c["failed, by cost"] < c["failed, first"],
                      "changed before damage, first": c["before_damage, first"], "changed before damage, by cost": c["before_damage, by cost"],
                      "ran longer under the new limit": c["hours_run, by cost"] > c["hours_run, first"] + 1e-9})
    print(n.groupby("rig").sum().assign(bearings=n.groupby("rig").size()).T.to_string())
    w = c.assign(extra=c["hours_run, by cost"] - c["hours_run, first"]).reset_index()
    print(w.sort_values("extra", ascending=False).groupby("rig").head(3)[["rig", "bearing", "life_h", "extra"]].round(1).to_string(index=False))


if __name__ == "__main__":
    main()
