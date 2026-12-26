"""Phase 3, first pass: the same models and windows, scored under different splits.

Writes reports/tables/diagnosis_by_bearing.csv, diagnosis.csv and diagnosis_life_tests.csv.

With BVIB_WINDOWS=white or noshaft it scores the conditioned windows of extract_windows_conditioned.py instead, and adds that word to the table names.
"""
import os
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations

import numpy as np
import pandas as pd

from bvib import detect as D
from bvib import diagnose as G
from bvib import io

P = io.ROOT / "data/processed"
T = io.ROOT / "reports/tables"
TAG = "_" + os.environ["BVIB_WINDOWS"] if os.environ.get("BVIB_WINDOWS") else ""


def load():
    c = pd.read_parquet(P / f"windows_cwru{TAG}.parquet").assign(origin="machined")
    man = pd.read_csv(io.ROOT / "data/paderborn_manifest.csv", keep_default_na=False)
    p = pd.read_parquet(P / f"windows_paderborn{TAG}.parquet").merge(man[["bearing", "fault", "origin"]], on="bearing")
    return c.reset_index(drop=True), p[p.fault.isin(["healthy", "inner", "outer"])].reset_index(drop=True)


def splits():
    """(experiment, repeat, fold, train rig, train rows, test rig, test rows)"""
    c, p = load()
    rng = np.random.default_rng(0)
    out = []
    for rig, d in (("CWRU", c), ("Paderborn", p)):
        k = rng.permutation(len(d)) % 5
        out += [(f"{rig}: windows shuffled", 0, i, rig, k != i, rig, k == i) for i in range(5)]
        for name, col in (("new load or speed, same bearings", "setting"), ("new bearings", "bearing")):
            out += [(f"{rig}: {name}", 0, i, rig, (d[col] != v).to_numpy(), rig, (d[col] == v).to_numpy()) for i, v in enumerate(sorted(d[col].unique()))]
    healthy = sorted(p[p.fault == "healthy"].bearing.unique())
    for r, h in enumerate(combinations(healthy, 3)):  # all 20 ways to divide the healthy bearings
        tr = ((p.origin == "machined") | p.bearing.isin(h)).to_numpy()
        te = ((p.origin == "real") | (p.bearing.isin(healthy) & ~p.bearing.isin(h))).to_numpy()
        out.append(("Paderborn: machined to real damage", r, 0, "Paderborn", tr, "Paderborn", te))
    three = (c.fault != "ball").to_numpy()
    out.append(("CWRU to Paderborn, machined", 0, 0, "CWRU", three, "Paderborn", (p.origin != "real").to_numpy()))
    out.append(("CWRU to Paderborn, real damage", 0, 0, "CWRU", three, "Paderborn", (p.origin != "machined").to_numpy()))
    out.append(("Paderborn to CWRU", 0, 0, "Paderborn", np.ones(len(p), bool), "CWRU", three))
    return out


DATA = SPLITS = None


def start():
    global DATA, SPLITS
    DATA, SPLITS = dict(zip(("CWRU", "Paderborn"), load())), splits()


def run(job):
    i, model = job
    exp, rep, fold, a, tr, b, te = SPLITS[i]
    tr, te = DATA[a][tr], DATA[b][te]
    m = G.MODELS[model]().fit(tr, tr.fault.to_numpy(), G.weights(tr.fault, tr.bearing))
    s = m.scores(te)
    race = [list(m.classes_).index(k) for k in ("inner", "outer")]
    out = te[["bearing", "fault"]].assign(experiment=exp, repeat=rep, model=model, said=m.classes_[s.argmax(1)], race=np.where(s[:, race[0]] > s[:, race[1]], "inner", "outer"))
    return out


def score(w):
    """Per bearing: share of windows right, and whether the most common answer is right."""
    g = w.assign(right=w.said == w.fault, race_right=w.race == w.fault, called_healthy=w.said == "healthy").groupby(["experiment", "model", "repeat", "fault", "bearing"])
    out = g[["right", "race_right", "called_healthy"]].mean()
    out["named"] = g.said.agg(lambda s: s.value_counts().index[0])
    out = out.reset_index()
    out["bearing_right"] = (out.named == out.fault).astype(float)
    return out


def summary(b):
    rng = np.random.default_rng(0)
    rows = []
    for (e, m), g in b.groupby(["experiment", "model"], sort=False):
        per = g.groupby(["fault", "bearing"])[["right", "race_right", "bearing_right"]].mean().reset_index()  # average over repeats
        cls = {f: d.right.to_numpy() for f, d in per.groupby("fault")}
        boot = np.mean([v[rng.integers(0, len(v), (4000, len(v)))].mean(1) for v in cls.values()], axis=0)
        sick = per[per.fault.isin(["inner", "outer"])]
        rows.append({"experiment": e, "model": m, "classes": len(cls), "bearings": len(per), "balanced": np.mean([v.mean() for v in cls.values()]),
                     "lo": np.percentile(boot, 5), "hi": np.percentile(boot, 95), **{f: v.mean() for f, v in cls.items()},
                     "bearings_right": per.bearing_right.sum(), "race_right": sick.groupby("fault").race_right.mean().mean()})
    return pd.DataFrame(rows)


def life_tests():
    """Inner or outer? Trained on every CWRU and Paderborn bearing with one of the two, then asked at the alarm on XJTU-SY and IMS."""
    c, p = load()
    tr = pd.concat([c.assign(bearing="C" + c.bearing), p], ignore_index=True)
    tr = tr[tr.fault.isin(["inner", "outer"])]
    w = G.weights(tr.fault, tr.bearing)
    models = {k: G.MODELS[k]().fit(tr, tr.fault.to_numpy(), w) for k in list(G.MODELS)[:5]}
    a = pd.read_csv(T / "alarms.csv").query("detector == 'RMS'").set_index(["rig", "bearing"]).recordings_left
    both = pd.read_csv(T / "combined_rule.csv").set_index(["rig", "bearing"])
    rows = []
    for rig in ("XJTU", "IMS"):
        d = pd.read_parquet(P / f"windows_{rig.lower()}.parquet")
        for b, g in d.groupby("bearing"):
            fault = D.XJTU_FAULTS[b] if rig == "XJTU" else io.IMS_FAULTS[int(b[0]), int(b[2])]
            if fault not in ("inner", "outer"):
                continue
            last = g.n.max()
            for when, left in (("RMS alarm", a[rig, b]), ("confirmed alarm", both.both_left[rig, b]), ("end", 0)):
                if np.isnan(left):
                    continue
                q = g[(g.n <= last - left) & (g.n > last - left - D.SMOOTH)]
                for k, m in models.items():
                    s = m.scores(q).mean(0)
                    rows.append({"rig": rig, "bearing": b, "fault": fault, "when": when, "model": k, "said": m.classes_[s.argmax()]})
                col = {"RMS alarm": "named_at_rms", "confirmed alarm": "named_at_both", "end": "named_at_end"}[when]
                rows.append({"rig": rig, "bearing": b, "fault": fault, "when": when, "model": "Rise above own baseline (Phase 2)", "said": both[col][rig, b]})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    start()
    jobs = [(i, m) for i, s in enumerate(SPLITS) for m in G.MODELS if m != "Boosting, unfiltered shape" or "CWRU" not in s[0]]
    with ProcessPoolExecutor(20, initializer=start) as ex:
        w = pd.concat(ex.map(run, jobs, chunksize=4), ignore_index=True)
    b = score(w)
    b.to_csv(T / f"diagnosis_by_bearing{TAG}.csv", index=False, float_format="%.4g")
    s = summary(b)
    s.to_csv(T / f"diagnosis{TAG}.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 250)
    print(s.pivot(index="experiment", columns="model", values="balanced").round(2).to_string())
    print(s.pivot(index="experiment", columns="model", values="race_right").round(2).to_string())
    if TAG:
        raise SystemExit
    f = life_tests()
    f.to_csv(T / "diagnosis_life_tests.csv", index=False)
    f["ok"] = f.said == f.fault
    print(f.groupby(["when", "model", "fault"]).ok.agg(lambda v: f"{v.sum()}/{len(v)}").unstack().to_string())
