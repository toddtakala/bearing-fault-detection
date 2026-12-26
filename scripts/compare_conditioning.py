"""Does conditioning the signal before the envelope help name the fault? Phase 3 scored again on conditioned windows.

Run first: extract_windows_conditioned.py, then diagnose_faults.py and diagnose_reference.py with BVIB_WINDOWS=white and =noshaft.
Scores are balanced accuracy over classes, with a bearing as the unit. The gain is paired by bearing, with a 90% bootstrap interval.
Writes reports/tables/conditioning.csv.
"""
import numpy as np
import pandas as pd

from bvib import io

T = io.ROOT / "reports/tables"
HOW = {"": "plain", "_white": "whitened", "_noshaft": "shaft_removed"}
KEEP = ["CWRU: new bearings", "Paderborn: new bearings", "Paderborn: machined to real damage", "CWRU to Paderborn, machined", "CWRU to Paderborn, real damage", "Paderborn to CWRU"]


def per_bearing(name, split):
    d = pd.concat([pd.read_csv(T / f"{name}{t}.csv").assign(how=h) for t, h in HOW.items()])
    d["experiment"] = split(d)
    return d.groupby(["experiment", "model", "how", "fault", "bearing"]).right.mean().unstack("how").reset_index()   # averaged over repeats


def main():
    a = per_bearing("diagnosis_by_bearing", lambda d: d.experiment)
    a = a[a.experiment.isin(KEEP)]
    b = per_bearing("healthy_reference_by_bearing", lambda d: "CWRU to Paderborn, " + d.experiment.str.replace("|", ", ", regex=False).str.replace("with", "with healthy reference").str.replace("with healthy referenceout", "no reference, same bearings"))
    rng, rows = np.random.default_rng(0), []
    for (e, m), g in pd.concat([a, b]).groupby(["experiment", "model"], sort=False):
        row = {"experiment": e, "model": m, "bearings": len(g)} | {h: g.groupby("fault")[h].mean().mean() for h in HOW.values()}
        for h in ("whitened", "shaft_removed"):
            gain = {f: (v[h] - v.plain).to_numpy() for f, v in g.groupby("fault")}
            boot = np.mean([v[rng.integers(0, len(v), (4000, len(v)))].mean(1) for v in gain.values()], axis=0)
            row |= {f"{h}_gain": np.mean([v.mean() for v in gain.values()]), f"{h}_lo": np.quantile(boot, 0.05), f"{h}_hi": np.quantile(boot, 0.95)}
        for f, v in g.groupby("fault"):
            row |= {f"{f}_{h}": v[h].mean() for h in HOW.values()}
        rows.append(row)
    s = pd.DataFrame(rows)
    s.to_csv(T / "conditioning.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 250)
    print(s[["experiment", "model", "bearings", "plain", "whitened", "whitened_lo", "whitened_hi", "shaft_removed", "shaft_removed_lo", "shaft_removed_hi"]].assign(
        whitened_lo=s.whitened_lo * 100, whitened_hi=s.whitened_hi * 100, shaft_removed_lo=s.shaft_removed_lo * 100, shaft_removed_hi=s.shaft_removed_hi * 100).round(2).to_string(index=False))
    c = s[s.experiment.isin(["CWRU: new bearings", "Paderborn: machined to real damage", "CWRU to Paderborn, real, with healthy reference"]) & s.model.str.startswith("Rule")]
    print(c[["experiment", "model"] + [k for k in s if k.split("_")[0] in ("healthy", "inner", "outer", "ball")]].round(2).T.to_string())


if __name__ == "__main__":
    main()
