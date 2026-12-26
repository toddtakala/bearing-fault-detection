"""Phase 2 checks: do the detectors really differ, and do the fixed choices matter?

1. Paired bootstrap over the 15 XJTU-SY bearings of each detector's warning less RMS's, as a share of life.
2. The same scoring with other baseline lengths and false-alarm targets. Writes reports/tables/detection_sensitivity.csv.
"""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import detect_faults as F
from bvib import detect as D

NAMES = ["RMS", "Defect line, 2-6 kHz", "T2 chart", "Isolation forest"]


def score(job):
    n_xj, n_ims, target = job
    D.N0.update(XJTU=n_xj, IMS=n_ims)
    D.TARGET = target
    recs = D.load_records()
    xj, ims = [r for r in recs if r.rig == "XJTU"], [r for r in recs if r.rig == "IMS"]
    rows = []
    for name in NAMES:
        make = F.DETECTORS[name]
        a = []
        for r in xj:
            train = [q for q in xj if q is not r]
            s = make(train)
            a.append(F.judge(name, r, s(r), D.choose_limit([s(q) for q in train], train)))
        s = make(xj)
        limit = D.choose_limit([s(q) for q in xj], xj)
        b = [F.judge(name, r, s(r), limit) for r in ims]
        for rig, g in (("XJTU", pd.DataFrame(a)), ("IMS", pd.DataFrame(b))):
            f = g[g.fault != ""]
            rows.append({"baseline_xjtu": n_xj, "baseline_ims": n_ims, "target_per_1000": 1000 * target, "detector": name, "rig": rig,
                         "caught": int((f.recordings_left.fillna(0) >= 2).sum()), "failures": len(f),
                         "median_share": (f.warning_h / f.life_h).fillna(0).median(), "false_per_1000": 1000 * g.false_alarms.sum() / g.healthy_n.sum()})
    return rows


if __name__ == "__main__":
    a = pd.read_csv("reports/tables/alarms.csv").query("rig == 'XJTU'")
    w = a.assign(s=(a.warning_h / a.life_h).fillna(0)).pivot(index="bearing", columns="detector", values="s")
    rng = np.random.default_rng(0)
    pick = rng.integers(0, 15, (5000, 15))
    for c in w.columns.drop("RMS"):
        d = (w[c] - w["RMS"]).to_numpy()
        lo, hi = np.percentile(d[pick].mean(1), [5, 95])
        print(f"{c:32s} mean difference from RMS {100 * d.mean():+5.1f} points of life (90% {100 * lo:+.1f} to {100 * hi:+.1f})")
    jobs = [(10, 144, .001), (5, 144, .001), (20, 144, .001), (10, 72, .001), (10, 288, .001), (10, 144, .0005), (10, 144, .003), (10, 144, .01)]
    with ProcessPoolExecutor(8) as ex:
        t = pd.DataFrame([r for rows in ex.map(score, jobs) for r in rows])
    t.to_csv("reports/tables/detection_sensitivity.csv", index=False, float_format="%.3g")
    t["cell"] = t.caught.astype(str) + "/" + t.failures.astype(str) + "  " + (100 * t.median_share).round().astype(int).astype(str) + "%  " + t.false_per_1000.round(1).astype(str)
    print("\ncaught, median share of life, false alarms per 1000 healthy recordings")
    print(t.pivot(index=["rig", "baseline_xjtu", "baseline_ims", "target_per_1000"], columns="detector", values="cell").to_string())
