"""Defect lines in every 2 kHz band, for CWRU and Paderborn: data/processed/bands_<rig>.parquet."""
import time
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from bvib import features, io
from bvib import geometry as geo


def cwru(file):
    m = io.cwru_manifest().loc[file]
    rows = []
    for end in ("DE", "FE") if m.fault_end == "normal" else (m.fault_end,):
        x, fs, rpm = io.load_cwru(file, end)
        key = {"file": str(file), "bearing": m.bearing if m.fault != "healthy" else f"{end}-healthy", "fault": m.fault, "setting": str(m.load_hp)}
        rows += [key | r for r in features.band_table(x, fs, rpm / 60, geo.CWRU_DE if end == "DE" else geo.CWRU_FE)]
    return rows


def paderborn(path):
    x, fs, rpm = io.load_paderborn(path)
    setting, bearing, _ = path.stem.rsplit("_", 2)
    return [{"file": path.stem, "bearing": bearing, "setting": setting} | r for r in features.band_table(x, fs, rpm / 60, geo.PADERBORN)]


if __name__ == "__main__":
    for name, fn, jobs in (("cwru", cwru, list(io.cwru_manifest().index)), ("paderborn", paderborn, io.paderborn_files())):
        t = time.time()
        with ProcessPoolExecutor(20) as ex:
            d = pd.DataFrame([r for rows in ex.map(fn, jobs, chunksize=4) for r in rows])
        d.to_parquet(io.ROOT / f"data/processed/bands_{name}.parquet", index=False)
        print(name, len(d), "rows", round(time.time() - t), "s", flush=True)
