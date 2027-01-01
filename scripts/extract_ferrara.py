"""The alarm's two indicators for every University of Ferrara recording: data/processed/features_ferrara.parquet.

Six run-to-failure tests of an SKF 1205 ETN9 bearing at a shaft speed of 40 Hz (Arpa and others, Data in Brief 55, 2024, 110620).
Each file holds 5 s at 25.6 kHz from one accelerometer (`y`, in g) and the sampling rate (`Fs`). Files are numbered in order and carry no
time. The data paper gives the schedule: one recording every 5 minutes, except that the first 453 files of E4 were taken one an hour.

    python scripts/extract_ferrara.py          # the alarm's two indicators
    python scripts/extract_ferrara.py full     # every feature of extract_features.py, for the forecasts: features_ferrara_full.parquet
"""
import sys
import re
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy.io import loadmat

from bvib import geometry as geo
from bvib import features, io, stream
from extract_features import OUT

SHAFT_HZ = 40.0
STEP_H = 5 / 60
HOURLY = {"E4": 453}  # leading files taken an hour apart


def hours(name, n):
    """Running time of each of a test's n recordings, in hours from the first."""
    gap = np.full(n - 1, STEP_H)
    gap[:max(0, HOURLY.get(name, 0) - 1)] = 1.0
    return np.r_[0, np.cumsum(gap)]


FULL = "full" in sys.argv[1:]


def one(job):
    name, i, path = job
    m = loadmat(path)
    if FULL:
        return {"bearing": name, "n": i} | features.extract(m["y"].astype(float).ravel(), float(m["Fs"].squeeze()), SHAFT_HZ, geo.FERRARA)
    a = stream.indicators(m["y"].astype(float).reshape(-1, 1), float(m["Fs"].squeeze()), SHAFT_HZ, geo.FERRARA)
    return {"bearing": name, "n": i, "file": path.name, "samples": int(m["y"].size), "fs": float(m["Fs"].squeeze()), "log_rms": a[0, 0], "f_line": a[0, 1]}


def main():
    jobs = []
    for folder in sorted((io.RAW / "ferrara").glob("E[1-6]")):
        files = sorted(folder.glob("*.mat"), key=lambda p: int(re.search(r"_(\d+)\.mat$", p.name).group(1)))
        number = [int(re.search(r"_(\d+)\.mat$", p.name).group(1)) for p in files]
        assert number == list(range(1, len(files) + 1)), f"{folder.name}: files are not numbered 1 to {len(files)} without gaps"
        jobs += [(folder.name, i, p) for i, p in enumerate(files)]
    with ProcessPoolExecutor(20) as ex:
        d = pd.DataFrame(ex.map(one, jobs, chunksize=32))
    d["hours"] = np.concatenate([hours(b, len(g)) for b, g in d.groupby("bearing", sort=False)])
    if FULL:
        d.to_parquet(OUT / "features_ferrara_full.parquet", index=False)
        print(len(d), "rows,", d.shape[1], "columns, missing values:", int(d.isna().sum().sum()))
        return
    d.to_parquet(OUT / "features_ferrara.parquet", index=False)
    print(d.groupby("bearing").agg(recordings=("n", "size"), life_h=("hours", "max"), samples=("samples", "nunique"), fs=("fs", "first"),
                                   missing=("log_rms", lambda v: int(v.isna().sum()))).to_string())


if __name__ == "__main__":
    main()
