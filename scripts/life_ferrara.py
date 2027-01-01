"""Phase 4's forecasts of hours left, unchanged, on the six Ferrara tests (docs/fourth-rig.md). Run `extract_ferrara.py full` and
detect_ferrara.py first.

The models are fitted as they were for IMS: on the 14 XJTU-SY bearings, from the first caution after the start of damage at the published
limit. Then, as on IMS, on XJTU-SY with the other five Ferrara tests, and on the other five alone.
Writes reports/tables/life_ferrara_by_bearing.csv and life_ferrara.csv.
"""
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import predict_life as P
from bvib import detect as D
from bvib import io
from bvib import life as L

MODELS = L.MODELS | {"Bayesian, two signals": L.TwoSignals}
SOURCES = ("XJTU-SY", "both", "other Ferrara tests")
PUBLISHED = "x1.29 (set in advance)"


def ferrara_paths():
    """The same construction as predict_life.paths, from the Ferrara features."""
    d = pd.read_parquet(io.ROOT / "data/processed/features_ferrara_full.parquet")
    d = d.assign(log_rms=np.log(d["rms"]), log_kurt=np.log(d["kurtosis"]), log_crest=np.log(d["crest"]),
                 f_line=d[["f_bpfo", "f_bpfi"]].max(axis=1), b_line=d[["b_bpfo", "b_bpfi"]].max(axis=1))
    a = pd.read_csv(P.T / "ferrara_alarms.csv").query("start == 'rms' and level == 'caution' and detector == @PUBLISHED").set_index("bearing").recordings_left
    out = []
    for b, g in d.groupby("bearing", sort=True):
        g = g.sort_values("n")
        x = g[[*D.INDICATORS, "f_bpfo", "f_bpfi"]].to_numpy()
        dev = x - np.median(x[:D.N0["FERRARA"]], axis=0)
        s = np.stack([D.smooth(dev[:, [j]]) for j in range(dev.shape[1])], -1)
        y, hours, i = s[:, 0], g.hours.to_numpy(), len(g) - 1 - int(a[b])
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            back = [np.where(np.arange(len(y)) - m >= D.SMOOTH, y - np.roll(y, m), np.nan) for m in (5, 15, 30)]
        t = hours[i:] - hours[i]
        out.append(L.Path(b, "FERRARA", t, y[i:], np.column_stack([np.log(t + 1 / 60), y[i:] - y[i], s[i:], *[v[i:] for v in back]])))
    return out


def start():
    global XJ, FE
    XJ, FE = [p for p in P.paths() if p.rig == "XJTU"], ferrara_paths()


def run(job):
    k, name, source = job
    p = FE[k]
    local = [q for q in FE if q is not p]
    m = MODELS[name]().fit({"XJTU-SY": XJ, "both": XJ + local, "other Ferrara tests": local}[source])
    return {"bearing": p.name, "model": name, "trained_on": source, "alarm_to_end_h": p.t[-1], "recordings": len(p.t)} | L.score(p, m.predict(p))


def main():
    start()
    print("XJTU-SY columns", XJ[0].X.shape[1], "Ferrara columns", FE[0].X.shape[1], "| hours from alarm to end:", {p.name: round(p.t[-1], 1) for p in FE})
    jobs = [(k, n, s) for n in MODELS for s in SOURCES for k in range(len(FE)) if not (n in ("Boosting", "Gamma process") and s == "other Ferrara tests")]
    with ProcessPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 12, initializer=start) as ex:
        b = pd.DataFrame(ex.map(run, jobs))
    b.to_csv(P.T / "life_ferrara_by_bearing.csv", index=False, float_format="%.4g")
    rng = np.random.default_rng(0)
    pick = rng.integers(0, len(FE), (5000, len(FE)))
    rows = []
    for (m, src), g in b.groupby(["model", "trained_on"], sort=False):
        g = g.set_index("bearing")
        base = b[(b.model == "No vibration, survival only") & (b.trained_on == src)].set_index("bearing").loss.reindex(g.index).to_numpy()
        d = base - g.loss.to_numpy()
        rows.append({"model": m, "trained_on": src, "bearings": len(g), **g[["loss", "covered", "within_2x", "log_error", "width"]].mean(),
                     "median_off_by": float(np.exp(g.log_error.median())), "gain_over_no_vibration": d.mean(),
                     "gain_lo": np.percentile(d[pick].mean(1), 5), "gain_hi": np.percentile(d[pick].mean(1), 95), "better_on": int((d > 0).sum())})
    s = pd.DataFrame(rows)
    s.to_csv(P.T / "life_ferrara.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 250)
    print(s.round(3).to_string(index=False))
    print(b[b.trained_on == "XJTU-SY"].pivot(index=["bearing", "alarm_to_end_h"], columns="model", values="loss").round(2).to_string())


if __name__ == "__main__":
    main()
