"""The Phase 3 windows again, with the signal conditioned before the envelope: data/processed/windows_<rig>_<how>.parquet.

    python scripts/extract_windows_conditioned.py [cwru paderborn]

Two standard steps that Phase 3 left out, each applied to a 33-turn window in the common 12 kHz format:
  white    cepstral pre-whitening: every frequency is set to the same amplitude and keeps its phase. Shaft harmonics and resonances
           stop dominating, and what is left is mostly the timing of impacts.
  noshaft  everything within 0.06 orders of a multiple of shaft speed is removed (two frequency bins either side at this length).
Only the features change. Files, windows and columns are the same as in extract_windows.py, so the same splits can be scored.
"""
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

import extract_windows as E
from bvib import windows as W

HOW = None


STEPS = {"white": W.white, "noshaft": W.noshaft}


def rows(x, fs, shaft_hz, bearing, meta):
    y = W.common(x, fs)
    return [meta | {"window": i} | W.window_features(STEPS[HOW](w, shaft_hz), shaft_hz, bearing) for i, w in enumerate(W.split(y, shaft_hz))]


def start(how):
    global HOW
    HOW, E.rows = how, rows


if __name__ == "__main__":
    for name in sys.argv[1:] or ("cwru", "paderborn"):
        fn, jobs = E.JOBS[name]
        for how in STEPS:
            t0 = time.time()
            with ProcessPoolExecutor(20, initializer=start, initargs=(how,)) as ex:
                d = pd.DataFrame([r for rr in ex.map(fn, jobs(), chunksize=4) for r in rr])
            d.to_parquet(E.OUT / f"windows_{name}_{how}.parquet", index=False)
            print(f"{name}, {how}: {len(d)} windows, {d.bearing.nunique()} bearings, {time.time() - t0:.0f} s", flush=True)
