"""Features of every recording on all four rigs: data/processed/features_<rig>.parquet, one row per file and sensor.

    python scripts/extract_features.py [cwru paderborn xjtu ims]
"""
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from bvib import features, io
from bvib import geometry as geo

IMS_SHAFT_HZ = 33.67  # cycles per 20,480-sample file, taken at 20,480 Hz (docs/data.md); only the ratio matters
OUT = io.ROOT / "data" / "processed"


def cwru(file):
    m = io.cwru_manifest().loc[file]
    ends = ("DE", "FE") if m.fault_end == "normal" else (m.fault_end,)
    rows = []
    for end in ends:
        x, fs, rpm = io.load_cwru(file, end)
        f = features.extract(x, fs, rpm / 60, geo.CWRU_DE if end == "DE" else geo.CWRU_FE)
        rows.append({"file": file, "bearing": m.bearing if m.fault != "healthy" else f"{end}-healthy", "end": end, "fault": m.fault,
                     "mils": m.mils, "clock": m.clock, "load": m.load_hp, "fs": fs, "rpm": rpm} | f)
    return rows


def paderborn(path):
    x, fs, rpm = io.load_paderborn(path)
    setting, bearing, rep = path.stem.rsplit("_", 2)
    return [{"file": path.name, "bearing": bearing, "setting": setting, "rep": int(rep), "rpm": rpm}
            | features.extract(x, fs, rpm / 60, geo.PADERBORN)]


def xjtu(path):
    c = int(path.parent.name[7])
    x = io.load_xjtu(path)
    return [{"bearing": path.parent.name, "condition": c, "minute": int(path.stem), "sensor": s}
            | features.extract(x[:, i], io.FS["xjtu"], io.XJTU_SHAFT_HZ[c], geo.XJTU) for i, s in enumerate("hv")]


def ims(job):
    test, path = job
    x = io.load_ims(path)
    return [{"test": test, "bearing": b, "time": io.ims_time(path), "channel": ch + 1}
            | features.extract(x[:, ch], io.FS["ims"], IMS_SHAFT_HZ, geo.IMS)
            for b, chs in io.IMS_CHANNELS[test].items() for ch in chs]


JOBS = {
    "cwru": (cwru, lambda: list(io.cwru_manifest().index)),
    "paderborn": (paderborn, io.paderborn_files),
    "xjtu": (xjtu, lambda: [p for c in (1, 2, 3) for i in range(1, 6) for p in io.xjtu_files(c, i)]),
    "ims": (ims, lambda: [(t, p) for t in (1, 2, 3) for p in io.ims_files(t)]),
}

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:] or JOBS:
        fn, jobs = JOBS[name]
        t0 = time.time()
        with ProcessPoolExecutor(20) as ex:
            d = pd.DataFrame([r for rows in ex.map(fn, jobs(), chunksize=4) for r in rows])
        d.to_parquet(OUT / f"features_{name}.parquet", index=False)
        print(f"{name}: {len(d)} rows, {d.shape[1]} columns, {d.isna().any().sum()} columns with gaps, {time.time() - t0:.0f} s", flush=True)
