"""Features of 33-turn windows in the common 12 kHz format: data/processed/windows_<rig>.parquet.

    python scripts/extract_windows.py [cwru paderborn xjtu ims]
"""
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from bvib import features, io
from bvib import geometry as geo
from bvib import windows as W
from extract_features import IMS_SHAFT_HZ, OUT


def rows(x, fs, shaft_hz, bearing, meta):
    y = W.common(x, fs)
    return [meta | {"window": i} | W.window_features(w, shaft_hz, bearing) for i, w in enumerate(W.split(y, shaft_hz))]


def cwru(file):
    m = io.cwru_manifest().loc[file]
    out = []
    for end in ("DE", "FE") if m.fault == "healthy" else (m.fault_end,):
        x, fs, rpm = io.load_cwru(file, end)
        meta = {"file": str(file), "bearing": m.bearing if m.fault != "healthy" else f"{end}-healthy", "setting": str(m.load_hp), "fs": fs, "fault": m.fault}
        out += rows(x, fs, rpm / 60, geo.CWRU_DE if end == "DE" else geo.CWRU_FE, meta)
    return out


def paderborn(path):
    x, fs, rpm = io.load_paderborn(path)
    setting, bearing, _ = path.stem.rsplit("_", 2)
    out = rows(x, fs, rpm / 60, geo.PADERBORN, {"file": path.stem, "bearing": bearing, "setting": setting, "fs": fs})
    for r, w in zip(out, W.split(x, rpm / 60, fs)):  # the shortcut: the same shape measures with nothing filtered out
        t = features.time_features(w)
        y, X, n = features.prepare(w)
        z, _ = features.band_signal(X, n, fs, 18000, 20000)
        q = abs(z)**2
        r |= {"raw_kurtosis": t["kurtosis"], "raw_crest": t["crest"], "raw_sk_18_20k": (q**2).mean() / q.mean()**2 - 2}
    return out


def xjtu(path):
    c = int(path.parent.name[7])
    x = io.load_xjtu(path)
    return [r for i, s in enumerate("hv") for r in rows(x[:, i], io.FS["xjtu"], io.XJTU_SHAFT_HZ[c], geo.XJTU,
            {"file": path.stem, "bearing": path.parent.name[7:], "sensor": s, "n": int(path.stem) - 1})]


def ims(job):
    test, i, path = job
    x = io.load_ims(path)
    return [r for (t, b) in io.IMS_FAULTS if t == test for ch in io.IMS_CHANNELS[t][b]
            for r in rows(x[:, ch], io.FS["ims"], IMS_SHAFT_HZ, geo.IMS, {"file": path.name, "bearing": f"{t}-{b}", "sensor": str(ch + 1), "n": i})]


JOBS = {
    "cwru": (cwru, lambda: list(io.cwru_manifest().index)),
    "paderborn": (paderborn, io.paderborn_files),
    "xjtu": (xjtu, lambda: [p for c in (1, 2, 3) for i in range(1, 6) for p in io.xjtu_files(c, i)]),
    "ims": (ims, lambda: [(t, i, p) for t in (1, 2, 3) for i, p in enumerate(io.ims_files(t))]),
}

if __name__ == "__main__":
    for name in sys.argv[1:] or JOBS:
        fn, jobs = JOBS[name]
        t0 = time.time()
        with ProcessPoolExecutor(20) as ex:
            d = pd.DataFrame([r for rr in ex.map(fn, jobs(), chunksize=4) for r in rr])
        d.to_parquet(OUT / f"windows_{name}.parquet", index=False)
        print(f"{name}: {len(d)} windows, {d.bearing.nunique()} bearings, gaps in {[c for c in d if d[c].isna().any()]}, {time.time() - t0:.0f} s", flush=True)
