"""Check the 17 complete FEMTO (PRONOSTIA) runs: counts, length, gaps in time, dead or clipped signals. Writes reports/audit_femto.csv."""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from bvib import io


def stats(job):
    name, path = job
    t, x = io.load_femto(path)
    c = x - x.mean(0)
    s, peak = c.std(0), np.abs(x).max(0)
    return {"bearing": name, "file": path.stem, "seconds": t, "n": len(x), "columns": x.shape[1], "nan": int(np.isnan(x).sum()), "rms_h": s[0], "rms_v": s[1], "peak_h": peak[0], "peak_v": peak[1],
            "at_peak_h": int((np.abs(x[:, 0]) >= .9999 * peak[0]).sum()), "at_peak_v": int((np.abs(x[:, 1]) >= .9999 * peak[1]).sum())}


if __name__ == "__main__":
    jobs = [(b, p) for names in io.FEMTO_SETS.values() for b in names for p in io.femto_files(b)]
    with ProcessPoolExecutor(16) as ex:
        a = pd.DataFrame(ex.map(stats, jobs, chunksize=64))
    a.to_csv(io.ROOT / "reports/audit_femto.csv", index=False, float_format="%.6g")
    print(len(a), "files; rows per file", a.n.unique(), "NaN", a.nan.sum())
    for b, g in a.groupby("bearing", sort=False):
        step = np.diff(g.seconds.to_numpy()) % 86400
        numbers = g.file.str[4:].astype(int).to_numpy()
        print(f"{b}: {len(g)} files, numbered in order {bool((np.diff(numbers) == 1).all())}, {step.sum() / 3600 + 10 / 3600:.2f} h, step median {np.median(step):.2f} s, steps not 10 s: {(np.abs(step - 10) > 0.5).sum()} (largest {step.max():.0f} s), "
              f"rms_h start {g.rms_h[:10].median():.2f} end {g.rms_h[-3:].median():.2f}, rms_v start {g.rms_v[:10].median():.2f} end {g.rms_v[-3:].median():.2f}, peak {g.peak_h.max():.1f}/{g.peak_v.max():.1f}, "
              f"clipped {(g[['at_peak_h', 'at_peak_v']].max(axis=1) >= 20).sum()}, dead {((g.rms_h < .1 * g.rms_h.median()) | (g.rms_v < .1 * g.rms_v.median())).sum()}")
