"""What the alarms do by failure mode, what false alarms come to in running time, and the life shape when a failure mode is set aside.

    python scripts/failure_modes.py

Made after the results were seen. Reads tables already in reports/tables. Writes detection_by_mode.csv, false_alarm_rates.csv, cost_by_load.csv
and shape_by_mode.csv. FEMTO is left out of the modes because its failures aren't described.
"""
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.stats import chi2

T = "reports/tables/"
LEAD = 0.25
MODES = {"inner+outer": "more than one part", "several": "more than one part"}
STEP = {"XJTU": 1 / 60, "IMS": 1 / 6, "FERRARA": 1 / 12}     # hours between recordings


def at_limits():
    """One row a failed bearing and alarm, on the three rigs whose failures are described."""
    first = pd.read_csv(T + "alarm_variants_by_bearing.csv").query("detector == 'Median of 5 (Phase 2)' and level == 'caution'").assign(alarm="overall x1.29")
    f = pd.read_csv(T + "ferrara_alarms.csv").query("level == 'caution' and start == 'rms' and detector == 'x1.29 (set in advance)'").assign(alarm="overall x1.29")
    i = pd.read_csv(T + "impact_alarms.csv")
    d = pd.concat([first, f, i[i.detector == "overall x1.75"].assign(alarm="overall x1.75"), i[i.detector == "impacts, x1.3"].assign(alarm="impacts x1.3")])
    return d[d.rig.isin(STEP)]


def by_mode(d):
    d = d[d.fault.notna()].assign(mode=lambda x: x.fault.replace(MODES), caught=lambda x: x.recordings_left.fillna(0) >= 2, in_time=lambda x: x.warning_h > LEAD + 1e-6)
    g = d.groupby(["alarm", "mode"]).agg(failures=("bearing", "size"), caught=("caught", "sum"), in_time=("in_time", "sum"))
    return pd.concat([g, pd.concat({k: v.sum().to_frame().T.set_axis(["all"]) for k, v in g.groupby(level=0)}, names=["alarm", "mode"])]).reset_index()


def rates(d):
    """False alarms in running time. lower and upper are each one-sided 95%, together a 90% interval, for alarms that come at a constant rate."""
    g = d.groupby(["alarm", "rig"]).agg(false_alarms=("false_alarms", "sum"), healthy_n=("healthy_n", "sum")).reset_index()
    g["hours"] = g.healthy_n * g.rig.map(STEP)
    g["per_bearing_year"] = g.false_alarms / g.hours * 8766
    g["lower"] = chi2.ppf(0.05, 2 * g.false_alarms.clip(lower=1)) / 2 / g.hours * 8766 * (g.false_alarms > 0)
    g["upper"] = chi2.ppf(0.95, 2 * (g.false_alarms + 1)) / 2 / g.hours * 8766
    return g


def cost_by_load(ratio=10):
    d = pd.read_csv(T + "alarm_variants_by_bearing.csv").query("detector == 'Median of 5 (Phase 2)' and rig == 'XJTU'")
    rows = []
    for (level, load), g in d.groupby(["level", d.bearing.str[0]]):
        rows.append({"level": level, "condition": load, "bearings": len(g), "cost_pct": 100 * (g.changes.sum() + ratio * g.failures.sum()) / g.hours_run.sum() / (ratio * len(g) / g.life_h.sum())})
    return pd.DataFrame(rows)


def shape(groups):
    """Maximum likelihood shape shared by all loads, a scale for each, with suspensions. groups: (lives, 1 for a failure and 0 for a suspension)."""
    def loss(log_k):
        k = np.exp(log_k)
        return -sum(e.sum() * np.log(k) + (k - 1) * (e * np.log(t)).sum() - e.sum() * np.log((t**k).sum() / e.sum()) - e.sum() for t, e in groups if e.sum())
    return float(np.exp(minimize_scalar(loss, bounds=(np.log(.1), np.log(10)), method="bounded", options={"xatol": 1e-8}).x))


def shapes():
    d = pd.read_csv(T + "onset_rules.csv").query("rig == 'XJTU'").drop_duplicates("bearing")
    fault = pd.read_csv(T + "alarm_variants_by_bearing.csv").query("rig == 'XJTU'").drop_duplicates("bearing").set_index("bearing").fault
    d = d.assign(fault=d.bearing.map(fault), load=d.bearing.str[0])
    f = pd.read_csv(T + "femto_alarms.csv").drop_duplicates("bearing")
    f = f.assign(load=f.bearing.str[0])
    fits = {("XJTU", "every failure"): (d, d.fault.notna()), ("XJTU", "cage failures as suspensions"): (d, d.fault != "cage"), ("XJTU", "outer race only"): (d, d.fault == "outer"),
            ("FEMTO", "every failure"): (f, f.bearing.notna()), ("FEMTO", "runs that never reached 20 g as suspensions"): (f, ~f.bearing.isin(["1_5", "2_4", "2_6", "3_3"]))}
    return pd.DataFrame([{"rig": r, "counted": c, "failures": int(e.sum()), "shape": shape([(x.life_h[i].to_numpy(), e[i].to_numpy(float)) for i in x.groupby("load").groups.values()])}
                         for (r, c), (x, e) in fits.items()])


if __name__ == "__main__":
    d = at_limits()
    for name, t in (("detection_by_mode", by_mode(d)), ("false_alarm_rates", rates(d)), ("cost_by_load", cost_by_load()), ("shape_by_mode", shapes())):
        t.to_csv(f"{T}{name}.csv", index=False, float_format="%.4g")
        print(t.round(2).to_string(index=False), "\n")
