"""The alarm's two indicators from shorter and slower recordings of the life tests: data/processed/variants_<rig>.parquet.

    python scripts/extract_variants.py [xjtu ims femto]

Each recording is measured again from its first half, quarter, eighth and sixteenth, and at half and a quarter of its sampling rate
(filtered first, as a recorder with an anti-aliasing filter would). At a lower rate the fault-line band is 2 kHz up to 6 kHz or to
half the new rate, whichever is lower. One row per recording, sensor and variant, with the same keys as features_<rig>.parquet.
"""
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import pandas as pd
from scipy.signal import resample_poly

from bvib import geometry as geo
from bvib import io, stream
from extract_features import IMS_SHAFT_HZ, OUT

LENGTHS, RATES = (1, 2, 4, 8, 16), (2, 4)


def variants(x, fs, shaft_hz, bearing):
    """{variant: array of sensors x (log RMS, line dB)}"""
    out = {f"length 1/{k}" if k > 1 else "full": stream.indicators(x[:len(x) // k], fs, shaft_hz, bearing) for k in LENGTHS}
    return out | {f"rate 1/{k}": stream.indicators(resample_poly(x, 1, k, axis=0), fs / k, shaft_hz, bearing) for k in RATES}


def xjtu(path):
    c = int(path.parent.name[7])
    v = variants(io.load_xjtu(path), io.FS["xjtu"], io.XJTU_SHAFT_HZ[c], geo.XJTU)
    return [{"bearing": path.parent.name, "minute": int(path.stem), "sensor": s, "variant": k, "log_rms": a[i, 0], "f_line": a[i, 1]} for k, a in v.items() for i, s in enumerate("hv")]


def ims(job):
    test, path = job
    v = variants(io.load_ims(path), io.FS["ims"], IMS_SHAFT_HZ, geo.IMS)
    return [{"test": test, "bearing": b, "time": io.ims_time(path), "channel": ch + 1, "variant": k, "log_rms": a[ch, 0], "f_line": a[ch, 1]}
            for k, a in v.items() for b, chs in io.IMS_CHANNELS[test].items() for ch in chs]


def femto(job):
    name, i, path = job
    v = variants(io.load_femto(path)[1], io.FS["femto"], io.FEMTO_SHAFT_HZ[int(name[0])], geo.FEMTO)
    return [{"bearing": name, "n": i, "sensor": s, "variant": k, "log_rms": a[j, 0], "f_line": a[j, 1]} for k, a in v.items() if not k.startswith("length") for j, s in enumerate("hv")]


def femto_temperature():
    """Mean of each one-minute temperature file, for the 13 runs that have them: data/processed/temperature_femto.parquet."""
    rows = []
    for names in io.FEMTO_SETS.values():
        for b in names:
            for i, p in enumerate(sorted(io.femto_files(b)[0].parent.glob("temp_*.csv"))):
                with open(p) as f:
                    sep = ";" if ";" in f.readline() else ","
                rows.append({"bearing": b, "minute": i, "temperature": pd.read_csv(p, header=None, sep=sep)[4].mean()})
    pd.DataFrame(rows).to_parquet(OUT / "temperature_femto.parquet", index=False)
    print("temperature:", len(rows), "minutes on", len({r["bearing"] for r in rows}), "runs")


JOBS = {"xjtu": (xjtu, lambda: [p for c in (1, 2, 3) for i in range(1, 6) for p in io.xjtu_files(c, i)]),
        "ims": (ims, lambda: [(t, p) for t in (1, 2, 3) for p in io.ims_files(t)]),
        "femto": (femto, lambda: [(b, i, p) for names in io.FEMTO_SETS.values() for b in names for i, p in enumerate(io.femto_files(b))])}

if __name__ == "__main__":
    for name in sys.argv[1:] or JOBS:
        fn, jobs = JOBS[name]
        t0 = time.time()
        with ProcessPoolExecutor(20) as ex:
            d = pd.DataFrame([r for rows in ex.map(fn, jobs(), chunksize=4) for r in rows])
        d.to_parquet(OUT / f"variants_{name}.parquet", index=False)
        print(f"{name}: {len(d)} rows, {d.variant.nunique()} variants, {time.time() - t0:.0f} s", flush=True)
        if name == "femto":
            femto_temperature()
