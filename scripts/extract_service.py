"""Overall vibration and impact level of every in-service recording, for scripts/score_service.py (rules: docs/in-service.md).

    python scripts/extract_service.py turbines
    python scripts/extract_service.py mill          the bearing that was changed, in data/processed/service_mill.parquet; the one at the machine's other end, in service_mill_other.parquet
"""
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy.io import loadmat

from bvib import io
from bvib import service as S

YEAR, TURBINE_FS = 365.25, 12800


def paper_clock(years, turbine):
    """Days on the source paper's clock. For turbine 5 it starts at the first recording after a 116-day gap; the 35 before it come out negative."""
    years = np.asarray(years, float)
    start = years[35] if turbine == 5 else 0.0
    return (years - start) * YEAR


def _row(line):
    v = np.array(line.split(","), float)
    return (v[0], v[1], *S.levels(v[2:], TURBINE_FS))


def turbines():
    out = []
    with ProcessPoolExecutor() as ex:
        for m in range(1, 7):
            with open(io.RAW / f"lulea/DATASET0{m + 1}.csv") as f:
                d = pd.DataFrame(ex.map(_row, f, chunksize=32), columns=["t", "speed", "rms", "impact"])
            out.append(d.assign(t=paper_clock(d.t, m), machine=m))
    return pd.concat(out, ignore_index=True)


def _mill_case(case):
    """Both bearings of one case, recordings with the machine off or no speed dropped, all brought down to the bearing's lowest sampling rate."""
    files = [(after, loadmat(io.RAW / f"sca/{case}/{name}.mat")) for after, name in ((False, "test"), (True, "train"))]
    changed = str(files[0][1]["faultOrigin"].flat[0]).strip()
    out = []
    for place in [k for k, v in files[0][1].items() if not k.startswith("__") and v.dtype.names and "rawData" in v.dtype.names]:
        parts = [(after, m[place][0, 0]) for after, m in files]
        lowest = min(b["samplingRate"].min() for _, b in parts)
        for after, b in parts:
            raw, fs, rpm = b["rawData"], b["samplingRate"].ravel(), b["RPM"].ravel().astype(float)
            signals = [np.ravel(x) for x in (raw.ravel() if raw.dtype == object else raw)]
            time = pd.to_datetime([str(v).strip() for v in b["time"].ravel()], format="ISO8601")
            for i in np.flatnonzero((b["label"].ravel() != -1) & np.isfinite(rpm) & (rpm > 0)):
                out.append((case, place == changed, after, time[i], rpm[i], *S.levels(signals[i], fs[i], lowest)))
    return out


def mill():
    with ProcessPoolExecutor() as ex:
        d = pd.DataFrame([r for c in ex.map(_mill_case, range(1, 12)) for r in c], columns=["machine", "changed", "after", "time", "speed", "rms", "impact"])
    return d.assign(t=(d.time - d.time.min()).dt.total_seconds() / 86400)


if __name__ == "__main__":
    out = io.ROOT / "data/processed"
    if sys.argv[1] == "turbines":
        turbines().to_parquet(out / "service_turbines.parquet")
    else:
        d = mill()
        d[d.changed].to_parquet(out / "service_mill.parquet")
        d[~d.changed].to_parquet(out / "service_mill_other.parquet")
