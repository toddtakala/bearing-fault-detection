"""Check the 15 XJTU-SY tests: file counts, length, dead or clipped signals, and rms growth. Writes reports/audit_xjtu.csv."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/xjtu/XJTU-SY_Bearing_Datasets"
FILES = dict(zip([f"Bearing{c}_{i}" for c in (1, 2, 3) for i in range(1, 6)],
                 [123, 161, 158, 122, 52, 491, 161, 533, 42, 339, 2538, 2496, 371, 1515, 114]))  # from the authors' table


def stats(path):
    x = pd.read_csv(path).to_numpy(float)
    c = x - x.mean(0)
    s = c.std(0)
    peak = np.abs(x).max(0)
    return {"bearing": path.parent.name, "minute": int(path.stem), "n": len(x), "nan": int(np.isnan(x).sum()),
            "rms_h": s[0], "rms_v": s[1], "kurt_h": (c[:, 0]**4).mean() / s[0]**4, "kurt_v": (c[:, 1]**4).mean() / s[1]**4,
            "peak_h": peak[0], "peak_v": peak[1], "at_peak_h": int((np.abs(x[:, 0]) >= .9999 * peak[0]).sum()),
            "at_peak_v": int((np.abs(x[:, 1]) >= .9999 * peak[1]).sum())}


if __name__ == "__main__":
    with ProcessPoolExecutor(12) as ex:
        a = pd.DataFrame(ex.map(stats, sorted(RAW.rglob("*.csv")), chunksize=32)).sort_values(["bearing", "minute"])
    a.to_csv(ROOT / "reports/audit_xjtu.csv", index=False, float_format="%.5g")
    print("rows per file", a.n.unique(), "NaN", a.nan.sum())
    for b, g in a.groupby("bearing"):
        k = max(3, len(g) // 10)
        print(f"{b}: {len(g)} files (table {FILES[b]}), consecutive {g.minute.tolist() == list(range(1, len(g) + 1))}, "
              f"rms_h start {g.rms_h[:k].median():.2f} end {g.rms_h[-3:].median():.2f}, max kurt {g.kurt_h.max():.0f}, "
              f"peak {g.peak_h.max():.1f}/{g.peak_v.max():.1f}, clipped files {(g[['at_peak_h', 'at_peak_v']].max(axis=1) >= 20).sum()}, "
              f"dead {((g.rms_h < .1 * g.rms_h.median()) | (g.rms_v < .1 * g.rms_v.median())).sum()}")
