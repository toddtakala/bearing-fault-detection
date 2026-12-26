"""The alarm's two indicators for every FEMTO recording: data/processed/features_femto.parquet, one row per recording and sensor.

Each recording is 2,560 samples (0.1 s, about 3 shaft turns) taken every 10 s. Time is counted in recordings: run 1_1 was paused three times.
"""
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from bvib import geometry as geo
from bvib import io, stream
from extract_features import OUT


def one(job):
    name, i, path = job
    _, x = io.load_femto(path)
    a = stream.indicators(x, io.FS["femto"], io.FEMTO_SHAFT_HZ[int(name[0])], geo.FEMTO)
    return [{"bearing": name, "n": i, "sensor": s, "log_rms": a[k, 0], "f_line": a[k, 1]} for k, s in enumerate("hv")]


if __name__ == "__main__":
    jobs = [(b, i, p) for names in io.FEMTO_SETS.values() for b in names for i, p in enumerate(io.femto_files(b))]
    with ProcessPoolExecutor(16) as ex:
        d = pd.DataFrame([r for rows in ex.map(one, jobs, chunksize=64) for r in rows])
    d.to_parquet(OUT / "features_femto.parquet", index=False)
    print(len(d), "rows,", d.bearing.nunique(), "bearings, gaps:", int(d.isna().sum().sum()))
