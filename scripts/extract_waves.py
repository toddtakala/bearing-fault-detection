"""Raw windows for the network, in the same order as windows_<rig>.parquet: data/processed/waves_<rig>.npy.

CWRU and Paderborn in full; XJTU-SY and IMS only for the recordings asked about in the life tests. Paderborn also unfiltered at 64 kHz.
"""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from numpy.lib.format import open_memmap

from bvib import detect as D
from bvib import io
from bvib import windows as W
from extract_features import IMS_SHAFT_HZ, OUT

KEEP = 12288  # samples at 12 kHz, about one second


def cut(x, fs, hz, keep, filtered=True):
    y, f = (W.common(x, fs), W.FS) if filtered else (x, fs)
    return np.stack([w[:keep] for w in W.split(y, hz, f)]).astype(np.float32)


def cwru(file):
    m = io.cwru_manifest().loc[file]
    out = []
    for end in ("DE", "FE") if m.fault == "healthy" else (m.fault_end,):
        x, fs, rpm = io.load_cwru(file, end)
        out.append(cut(x, fs, rpm / 60, KEEP))
    return np.concatenate(out)


def paderborn(path):
    x, fs, rpm = io.load_paderborn(path)
    n = KEEP * 16 // 3
    return cut(x, fs, rpm / 60, KEEP), cut(x - x.mean(), fs, rpm / 60, n, False)


def asked():
    """Recordings behind each life-test answer: five up to the alarm, the confirmed alarm and the end."""
    a = pd.read_csv(io.ROOT / "reports/tables/alarms.csv").query("detector == 'RMS'").set_index(["rig", "bearing"]).recordings_left
    c = pd.read_csv(io.ROOT / "reports/tables/combined_rule.csv").set_index(["rig", "bearing"]).both_left
    rows = []
    for rig, faults in (("XJTU", D.XJTU_FAULTS), ("IMS", {f"{t}-{b}": f for (t, b), f in io.IMS_FAULTS.items()})):
        for b, f in faults.items():
            if f in ("inner", "outer"):
                files = io.xjtu_files(int(b[0]), int(b[2])) if rig == "XJTU" else io.ims_files(int(b[0]))
                for when, left in (("RMS alarm", a[rig, b]), ("confirmed alarm", c[rig, b]), ("end", 0)):
                    if left == left:
                        j = len(files) - 1 - int(left)
                        rows += [(rig, b, f, when, files[i]) for i in range(j - D.SMOOTH + 1, j + 1)]
    return rows


def life(job):
    rig, b, f, when, path = job
    if rig == "XJTU":
        x, fs, hz, chs = io.load_xjtu(path), io.FS["xjtu"], io.XJTU_SHAFT_HZ[int(b[0])], (0, 1)
    else:
        x, fs, hz, chs = io.load_ims(path), io.FS["ims"], IMS_SHAFT_HZ, io.IMS_CHANNELS[int(b[0])][int(b[2])]
    return [((rig, b, f, when), cut(x[:, c], fs, hz, 9800)[0]) for c in chs]


if __name__ == "__main__":
    with ProcessPoolExecutor(20) as ex:
        c = np.concatenate(list(ex.map(cwru, io.cwru_manifest().index, chunksize=4)))
        np.save(OUT / "waves_cwru.npy", c)
        n = len(pd.read_parquet(OUT / "windows_paderborn.parquet", columns=["file"]))
        p = open_memmap(OUT / "waves_paderborn.npy", "w+", np.float32, (n, KEEP))
        r = open_memmap(OUT / "waves_paderborn_raw.npy", "w+", np.float32, (n, KEEP * 16 // 3))
        i = 0
        for a, b in ex.map(paderborn, io.paderborn_files(), chunksize=4):
            p[i:i + len(a)], r[i:i + len(a)] = a, b
            i += len(a)
        assert i == n and len(c) == len(pd.read_parquet(OUT / "windows_cwru.parquet", columns=["file"]))
        q = [z for zz in ex.map(life, asked(), chunksize=4) for z in zz]
    np.save(OUT / "waves_life.npy", np.stack([z[1] for z in q]))
    pd.DataFrame([z[0] for z in q], columns=["rig", "bearing", "fault", "when"]).to_parquet(OUT / "waves_life.parquet")
    print(c.shape, p.shape, r.shape, len(q))
