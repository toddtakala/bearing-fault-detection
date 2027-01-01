"""The impact level of every recording on the four life-test rigs, or of the wind turbine: data/processed/impacts_<rig>.parquet.

One row per recording and sensor: `impact` with steady tones taken out first (the alarm's indicator) and `impact_raw` without that step, for
comparison. features.impact_level says how it is measured.

    python scripts/extract_impacts.py xjtu ims femto ferrara
    python scripts/extract_impacts.py windturbine      # only after docs/impact-alarm.md is committed
"""
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy.io import loadmat

from bvib import features, io
from extract_features import OUT


def measure(x, fs):
    (a, lo, hi), (raw, _, _) = features.impact_level(x, fs), features.impact_level(x, fs, clean=False)
    return {"impact": a, "lo": lo, "hi": hi, "impact_raw": raw}


def xjtu(p):
    x = io.load_xjtu(p)
    return [{"bearing": p.parent.name[7:], "n": int(p.stem), "sensor": i} | measure(x[:, i], io.FS["xjtu"]) for i in range(2)]


def ims(job):
    test, p = job
    x = io.load_ims(p)
    return [{"bearing": f"{test}-{b}", "n": io.ims_time(p), "sensor": c + 1} | measure(x[:, c], io.FS["ims"]) for b, cs in io.IMS_CHANNELS[test].items() for c in cs]


def femto(job):
    name, n, p = job
    _, x = io.load_femto(p)
    return [{"bearing": name, "n": n, "sensor": i} | measure(x[:, i], io.FS["femto"]) for i in range(2)]


def ferrara(p):
    m = loadmat(p)
    return [{"bearing": p.parent.name, "n": int(re.search(r"_(\d+)\.mat$", p.name).group(1)) - 1, "sensor": 0} | measure(m["y"].astype(float).ravel(), float(m["Fs"].squeeze()))]


def windturbine(job):
    n, p = job
    return [{"bearing": "turbine", "n": n, "sensor": 0, "time": pd.to_datetime(p.stem[5:], format="%Y%m%dT%H%M%SZ")} | measure(loadmat(p)["vibration"][:, 0], 97656)]


JOBS = {"xjtu": (xjtu, lambda: [p for c in (1, 2, 3) for i in range(1, 6) for p in io.xjtu_files(c, i)]),
        "ims": (ims, lambda: [(t, p) for t in (1, 2, 3) for p in io.ims_files(t)]),
        "femto": (femto, lambda: [(b, i, p) for names in io.FEMTO_SETS.values() for b in names for i, p in enumerate(io.femto_files(b))]),
        "ferrara": (ferrara, lambda: sorted((io.RAW / "ferrara").glob("E[1-6]/*.mat"))),
        "windturbine": (windturbine, lambda: list(enumerate(sorted((io.RAW / "windturbine").glob("*/data-*.mat")))))}

if __name__ == "__main__":
    for name in sys.argv[1:]:
        fn, jobs = JOBS[name]
        t0 = time.time()
        with ProcessPoolExecutor(20) as ex:
            d = pd.DataFrame([r for rows in ex.map(fn, jobs(), chunksize=16) for r in rows])
        d.to_parquet(OUT / f"impacts_{name}.parquet", index=False)
        print(f"{name}: {len(d)} rows, {d.bearing.nunique()} bearings, gaps {int(d.isna().sum().sum())}, {time.time() - t0:.0f} s", flush=True)
