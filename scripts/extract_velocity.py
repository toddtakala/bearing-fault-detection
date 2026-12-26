"""Velocity RMS (mm/s, 10-1000 Hz) of the life tests, for the ISO-style limits: data/processed/velocity_<rig>.parquet.

Assumes the signals are in g, as XJTU-SY's authors plot them. The IMS readme gives no unit, so its values are nominal.
"""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from bvib import io


def velocity_rms(x, fs):
    n = len(x)
    f = np.fft.rfftfreq(n, 1 / fs)
    w = np.hanning(n)[:, None]
    A = np.fft.rfft((x - x.mean(0)) * w, axis=0) * 9806.65  # g to mm/s2
    keep = (f >= 10) & (f <= 1000)
    v2 = (np.abs(A[keep] / (2 * np.pi * f[keep, None]))**2).sum(0)
    return np.sqrt(2 * v2 / n / (w**2).sum())


def xjtu(p):
    v = velocity_rms(io.load_xjtu(p), io.FS["xjtu"])
    return [{"bearing": p.parent.name, "minute": int(p.stem), "sensor": s, "vel": v[i]} for i, s in enumerate("hv")]


def ims(job):
    t, p = job
    v = velocity_rms(io.load_ims(p), io.FS["ims"])
    return [{"test": t, "time": io.ims_time(p), "channel": i + 1, "vel": u} for i, u in enumerate(v)]


if __name__ == "__main__":
    t = np.arange(20480) / 20480
    assert abs(velocity_rms(np.sin(2 * np.pi * 100 * t)[:, None], 20480)[0] - 9806.65 / (2 * np.pi * 100) / 2**0.5) < 0.05
    jobs = {"xjtu": (xjtu, [p for c in (1, 2, 3) for i in range(1, 6) for p in io.xjtu_files(c, i)]),
            "ims": (ims, [(t, p) for t in (1, 2, 3) for p in io.ims_files(t)])}
    for name, (fn, js) in jobs.items():
        with ProcessPoolExecutor(20) as ex:
            d = pd.DataFrame([r for rows in ex.map(fn, js, chunksize=16) for r in rows])
        d.to_parquet(io.ROOT / f"data/processed/velocity_{name}.parquet", index=False)
        print(name, len(d), d.vel.describe()[["min", "50%", "max"]].round(2).to_dict())
