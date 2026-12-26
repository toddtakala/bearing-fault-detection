"""Phase 4, first pass: hours left after the RMS alarm. XJTU-SY leave one bearing out; IMS with everything fitted on XJTU-SY.

Writes reports/tables/life_by_bearing.csv and life_summary.csv, and data/processed/life_forecasts.parquet. With --running-time, the same with that ending.
"""
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from bvib import detect as D
from bvib import io
from bvib import life as L

T = io.ROOT / "reports/tables"


def running(hours, longest=0.5, usual=1 / 6):
    """Hours with every gap over half an hour counted as one 10-minute step, as if the rig stood still meanwhile."""
    d = np.diff(hours)
    return np.r_[0, np.cumsum(np.where(d > longest, usual, d))]


def paths(run_time=False):
    a = pd.read_csv(T / "alarms.csv").query("detector == 'RMS'").set_index(["rig", "bearing"]).recordings_left
    out = []
    for r in D.load_records():
        if not r.fault or np.isnan(a[r.rig, r.name]):
            continue
        s = np.stack([D.smooth(r.dev[..., j]) for j in range(r.dev.shape[-1])] + [D.smooth(r.races[..., j]) for j in (0, 1)], -1)
        y, i = s[:, 0], len(r.hours) - 1 - int(a[r.rig, r.name])
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            back = [np.where(np.arange(len(y)) - m >= D.SMOOTH, y - np.roll(y, m), np.nan) for m in (5, 15, 30)]
        h = running(r.hours) if run_time and r.rig == "IMS" else r.hours
        t = h[i:] - h[i]
        out.append(L.Path(r.name, r.rig, t, y[i:], np.column_stack([np.log(t + 1 / 60), y[i:] - y[i], s[i:], *[b[i:] for b in back]])))
    return out


def run(job):
    k, name = job
    p = PATHS[k]
    m = L.MODELS[name]().fit([q for q in PATHS if q.rig == "XJTU" and q is not p])
    q = m.predict(p)
    f = pd.DataFrame(q, columns=[f"q{int(100 * v)}" for v in L.Q]).assign(rig=p.rig, bearing=p.name, model=name, since_alarm=p.t, left=p.left, level=p.y)
    return {"rig": p.rig, "bearing": p.name, "model": name, "alarm_to_end_h": p.t[-1]} | L.score(p, q), f


def start(run_time=False):
    global PATHS
    PATHS = paths(run_time)


if __name__ == "__main__":
    run_time = "--running-time" in sys.argv  # IMS with gaps in the record taken as standstill
    tag = "_running_time" if run_time else ""
    start(run_time)
    with ProcessPoolExecutor(8, initializer=start, initargs=(run_time,)) as ex:
        res = list(ex.map(run, [(k, n) for n in L.MODELS for k in range(len(PATHS))]))
    b = pd.DataFrame([r[0] for r in res])
    b.to_csv(T / f"life_by_bearing{tag}.csv", index=False, float_format="%.4g")
    pd.concat([r[1] for r in res]).to_parquet(io.ROOT / f"data/processed/life_forecasts{tag}.parquet", index=False)
    rng = np.random.default_rng(0)
    rows = []
    for (rig, m), g in b.groupby(["rig", "model"], sort=False):
        base = b[(b.rig == rig) & (b.model == "No vibration, survival only")].loss.to_numpy()
        pick = rng.integers(0, len(g), (4000, len(g)))
        d = (base - g.loss.to_numpy())[pick].mean(1)
        rows.append({"rig": rig, "model": m, "bearings": len(g), **g[["loss", "covered", "above", "below", "within_2x", "log_error", "width"]].mean(),
                     "gain": base.mean() - g.loss.mean(), "gain_lo": np.percentile(d, 5), "gain_hi": np.percentile(d, 95), "better_on": int((g.loss.to_numpy() < base).sum())})
    s = pd.DataFrame(rows)
    s.to_csv(T / f"life_summary{tag}.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 250)
    print(s.round(3).to_string())
    print(b.pivot(index=["rig", "bearing", "alarm_to_end_h"], columns="model", values="loss").round(2).to_string())
    print(b.pivot(index=["rig", "bearing"], columns="model", values="covered").round(2).to_string())
