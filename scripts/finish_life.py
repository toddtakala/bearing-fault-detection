"""Phase 4, second half: a second signal, calibrated intervals, and how much local data helps on IMS.

Writes reports/tables/life_finish_by_bearing.csv, life_finish.csv and life_local.csv.
"""
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import predict_life as P
from bvib import life as L

BASE = {"No vibration, survival only": L.NoSignal, "Brownian motion with drift": L.Brownian, "Bayesian, own rate": L.OwnRate,
        "Bayesian, two signals": L.TwoSignals, "Boosting": L.Boosted}
MAKE = BASE | {k + ", calibrated": (lambda v=v: L.Calibrated(v)) for k, v in BASE.items() if k != "Bayesian, two signals"}


def start():
    global DATA
    DATA = {False: P.paths(), True: P.paths(True)}


def run(job):
    k, name, source, run_time = job
    ps = DATA[run_time]
    p = ps[k]
    x = [q for q in ps if q.rig == "XJTU" and q is not p]
    local = [q for q in ps if q.rig == "IMS" and p.rig == "IMS" and q.name[0] != p.name[0]]
    train = {"XJTU-SY": x, "both": x + local, "other IMS tests": local}[source]
    m = MAKE[name]().fit(train)
    return {"rig": p.rig, "bearing": p.name, "model": name, "trained_on": source, "running_time": run_time, "stretch": getattr(m, "stretch", 1.0)} | L.score(p, m.predict(p))


if __name__ == "__main__":
    start()
    ps = DATA[False]
    jobs = [(k, n, "XJTU-SY", False) for n in MAKE for k in range(len(ps))]
    ims = [k for k, p in enumerate(ps) if p.rig == "IMS"]
    jobs += [(k, n, s, rt) for n in BASE for k in ims for s in ("both", "other IMS tests") for rt in (False, True) if not (n == "Boosting" and s != "both")]
    jobs += [(k, n, "XJTU-SY", True) for n in BASE for k in ims]
    jobs.sort(key=lambda j: -("calibrated" in j[1]))
    with ProcessPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 20, initializer=start) as ex:
        b = pd.DataFrame(ex.map(run, jobs))
    b.to_csv(P.T / "life_finish_by_bearing.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 250)
    cols = ["loss", "covered", "above", "below", "within_2x", "log_error", "width", "stretch"]
    s = b[(b.trained_on == "XJTU-SY") & ~b.running_time].groupby(["rig", "model"])[cols].mean()
    s.to_csv(P.T / "life_finish.csv", float_format="%.4g")
    print(s.round(3).to_string())
    l = b[(b.rig == "IMS") & ~b.model.str.contains("calibrated")].groupby(["running_time", "model", "trained_on"])[cols[:-1]].mean()
    l.to_csv(P.T / "life_local.csv", float_format="%.4g")
    print(l.round(3).to_string())
    p = b[(b.rig == "XJTU")].pivot(index="bearing", columns="model", values="loss")
    pick = np.random.default_rng(0).integers(0, len(p), (5000, len(p)))
    for x, y in (("Bayesian, two signals", "Bayesian, own rate"), *((k + ", calibrated", k) for k in BASE if k != "Bayesian, two signals"), ("Bayesian, own rate", "Boosting, calibrated"),
                 ("Bayesian, own rate", "Brownian motion with drift, calibrated")):
        d = (p[y] - p[x]).to_numpy()
        print(f"gain of {x} over {y}: {d.mean():.3f}", np.percentile(d[pick].mean(1), [5, 95]).round(3), f"{(d > 0).sum()} of {len(d)}")
