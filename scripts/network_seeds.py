"""How much do the network's scores move from one training run to the next? (docs/checks.md, section 14)

Phase 3 trained the network once for most splits, with seed 0. Here every split of scripts/diagnose_network.py is trained three times
(seeds 0, 1 and 2, fixed in advance), and each seed is scored by itself. Seed 0 repeats the published runs. The unfiltered
network, the life tests and the mixed-damage bearings are left out: the first is a side check and the other two already had three runs.
About two hours on 22 cores. Writes reports/tables/network_seeds.csv (one row per experiment, model and seed) and
network_seeds_summary.csv.
"""
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import pandas as pd

import diagnose_faults as F
import diagnose_network as W

SEEDS = (0, 1, 2)
CORES = int(sys.argv[1]) if len(sys.argv) > 1 else 22


def jobs(seed):
    pairs = [i for i, s in enumerate(F.SPLITS) if s[0].startswith("CWRU to")]
    back = [i for i, s in enumerate(F.SPLITS) if s[0] == "Paderborn to CWRU"]
    single = [("split", [i], seed, False) for i, s in enumerate(F.SPLITS) if " to CWRU" not in s[0] and i not in pairs]
    return single + [("split", pairs, seed, False), ("split", back, seed, False)]


def main():
    F.start()
    rows, t0 = [], time.time()
    with ProcessPoolExecutor(CORES, initializer=W.start) as ex:
        for seed in SEEDS:
            got = [f.result()[1] for f in as_completed([ex.submit(W.run, j) for j in jobs(seed)])]
            s = F.summary(F.score(pd.concat(got, ignore_index=True)))
            rows.append(s[["experiment", "model", "bearings", "balanced", "lo", "hi"]].assign(seed=seed))
            pd.concat(rows, ignore_index=True).to_csv(F.T / "network_seeds.csv", index=False, float_format="%.4g")
            print(f"seed {seed} done, {time.time() - t0:.0f} s", flush=True)
    a = pd.concat(rows, ignore_index=True)
    g = a.groupby(["experiment", "model"], sort=False).balanced
    out = pd.DataFrame({"mean": g.mean(), "lowest": g.min(), "highest": g.max(), "spread": g.max() - g.min()}).reset_index()
    old = pd.read_csv(F.T / "network.csv").set_index(["experiment", "model"]).balanced
    out["published"] = [old.get((e, m)) for e, m in zip(out.experiment, out.model)]
    out.to_csv(F.T / "network_seeds_summary.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 250)
    print(out.round(3).to_string())


if __name__ == "__main__":
    main()
