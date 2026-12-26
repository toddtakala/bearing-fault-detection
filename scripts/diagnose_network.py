"""Phase 3: the network on the same splits as scripts/diagnose_faults.py (45 minutes on 20 cores, shared with other work).

Each trained network is also tested on phase-scrambled windows. "unfiltered" sees Paderborn at 64 kHz, interference included.
Writes reports/tables/network_by_bearing.csv, network.csv, network_life_tests.csv and network_mixed.csv.
"""
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
import pandas as pd

import diagnose_faults as F
from bvib import diagnose as G
from bvib import network as N

SEEDS = 3  # where one training set answers everything; the other splits already average over many fits


def start():
    global WAVES, IDS, ALL
    F.start()
    ALL = pd.read_parquet(F.P / "windows_paderborn.parquet", columns=["bearing"])
    IDS = {"CWRU": np.arange(len(F.DATA["CWRU"])), "Paderborn": np.flatnonzero(ALL.bearing.isin(F.DATA["Paderborn"].bearing.unique()))}
    WAVES = {k: np.load(F.P / f"waves_{v}.npy", mmap_mode="r") for k, v in (("CWRU", "cwru"), ("Paderborn", "paderborn"), ("raw", "paderborn_raw"), ("life", "life"))}


def answers(m, names, waves, rows, k, meta, model):
    out = []
    for scrambled in (False, True):
        s = N.scores(m, waves, rows, k, scrambled)
        race = [list(names).index(c) for c in ("inner", "outer")]
        out.append(meta.assign(model=model + (", scrambled" if scrambled else ""), said=names[s.argmax(1)],
                               race=np.where(s[:, race[0]] > s[:, race[1]], "inner", "outer")))
    return out


def run(job):
    kind, i, seed, raw = job
    k, model = (5, "Network, unfiltered") if raw else (1, "Network")
    if kind == "life":
        c, p = F.DATA["CWRU"], F.DATA["Paderborn"]
        d = pd.concat([c.assign(bearing="C" + c.bearing), p], ignore_index=True)
        waves = np.concatenate([WAVES["CWRU"], WAVES["Paderborn"][IDS["Paderborn"]]])
        rows = np.flatnonzero(d.fault.isin(["inner", "outer"]))
        d = d.iloc[rows]
        m, names, loss = N.fit(waves, rows, d.fault.to_numpy(), G.weights(d.fault, d.bearing), seed)
        q = pd.read_parquet(F.P / "waves_life.parquet")
        q["inner"] = N.scores(m, WAVES["life"], np.arange(len(q)))[:, list(names).index("inner")]
        return kind, q.assign(seed=seed), loss
    if kind == "mixed":
        d, waves = F.DATA["Paderborn"], WAVES["raw" if raw else "Paderborn"]
        m, names, loss = N.fit(waves, IDS["Paderborn"], d.fault.to_numpy(), G.weights(d.fault, d.bearing), seed, k)
        rows = np.flatnonzero(ALL.bearing.str.startswith("KB"))
        return kind, pd.concat(answers(m, names, waves, rows, k, pd.DataFrame({"bearing": ALL.bearing.iloc[rows], "seed": seed}), model)), loss
    exps = [F.SPLITS[j] for j in i]  # several test sets can share one training set
    _, _, _, a, tr, _, _ = exps[0]
    wa = WAVES["raw" if raw else a]
    d = F.DATA[a][tr]
    m, names, loss = N.fit(wa, IDS[a][tr], d.fault.to_numpy(), G.weights(d.fault, d.bearing), seed, k)
    out = []
    for exp, rep, _, _, _, b, te in exps:
        t = F.DATA[b][te]
        out += answers(m, names, WAVES["raw" if raw else b], IDS[b][te], k, t[["bearing", "fault"]].assign(experiment=exp, repeat=rep + seed), model)
    return kind, pd.concat(out), loss


if __name__ == "__main__":
    F.start()
    pairs = [i for i, s in enumerate(F.SPLITS) if s[0].startswith("CWRU to")]
    jobs = [("split", [i], 0, False) for i, s in enumerate(F.SPLITS) if " to CWRU" not in s[0] and i not in pairs]
    jobs += [("split", [i], 0, True) for i, s in enumerate(F.SPLITS) if s[0].startswith("Paderborn:")]
    jobs += [("split", q, s, False) for q in (pairs, [i for i, x in enumerate(F.SPLITS) if x[0] == "Paderborn to CWRU"]) for s in range(SEEDS)]
    jobs += [(kind, None, s, False) for kind in ("life", "mixed") for s in range(SEEDS)]
    got, loss, t0 = {"split": [], "life": [], "mixed": []}, [], time.time()
    with ProcessPoolExecutor(20, initializer=start) as ex:
        for n, f in enumerate(as_completed([ex.submit(run, j) for j in jobs]), 1):
            kind, d, l = f.result()
            got[kind].append(d)
            loss.append(l)
            if n % 20 == 0:
                print(f"{n}/{len(jobs)} fits, {time.time() - t0:.0f} s", flush=True)
    print("training loss at the end: median", round(np.median(loss), 3), "highest", round(max(loss), 3))
    b = F.score(pd.concat(got["split"], ignore_index=True))
    b.to_csv(F.T / "network_by_bearing.csv", index=False, float_format="%.4g")
    s = F.summary(b)
    s.to_csv(F.T / "network.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 250)
    print(s.drop(columns="classes").round(2).to_string())
    q = pd.concat(got["life"]).groupby(["seed", "rig", "bearing", "fault", "when"], as_index=False).inner.mean()
    q["said"] = np.where(q.inner > 0.5, "inner", "outer")
    q.to_csv(F.T / "network_life_tests.csv", index=False, float_format="%.3g")
    print(q.assign(ok=q.said == q.fault).groupby(["when", "seed", "fault"]).ok.agg(lambda v: f"{v.sum()}/{len(v)}").unstack().to_string())
    m = pd.concat(got["mixed"]).groupby(["model", "bearing"]).said.value_counts(normalize=True).unstack(fill_value=0)
    m.to_csv(F.T / "network_mixed.csv", float_format="%.3g")
    print(m.round(2).to_string())
