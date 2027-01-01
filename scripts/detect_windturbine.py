"""The caution on one bearing of a wind turbine in service, by the rule frozen in docs/fourth-rig.md.

50 recordings, one a day, of the high-speed shaft bearing of a 2 MW turbine that failed at the inner race (Bechhoefer and others, 2013;
CC BY-NC-SA 4.0). Baseline: the first 10 days. Caution: the median of the last five days over the limit. One bearing, so there is no
false-alarm rate and no cost. Writes reports/tables/windturbine.csv.
"""
import numpy as np
import pandas as pd
from scipy.io import loadmat

from bvib import detect as D
from bvib import features, io

LIMITS = {"x1.29 (set in advance)": 1.29, "x1.75 (chosen by cost)": 1.75}
N0 = 10


def main():
    files = sorted(next((io.RAW / "windturbine").glob("*/")).glob("data-*.mat"))
    when = pd.to_datetime([f.stem[5:] for f in files], format="%Y%m%dT%H%M%SZ")
    log_rms = np.array([np.log(np.sqrt((features.prepare(loadmat(f)["vibration"][:, 0])[0]**2).mean())) for f in files])
    dev = log_rms - np.median(log_rms[:N0])
    m5 = D.smooth(dev[:, None])
    t = pd.DataFrame({"recording": np.arange(1, len(files) + 1), "time": when, "rms_times_baseline": np.exp(dev), "median_of_five": np.where(np.isfinite(m5), np.exp(m5), np.nan)})
    for name, limit in LIMITS.items():
        on = m5 > np.log(limit)
        on[:N0] = False
        t[name] = on
        first = int(np.flatnonzero(on)[0]) + 1 if on.any() else None
        stays = bool(on[first - 1:].all()) if first else False
        print(f"{name}: first caution at recording {first} of {len(files)}"
              + (f" ({when[first - 1]:%B %d}), {len(files) - first} recordings before the last; on for {int(on.sum())} recordings, "
                 f"{'every one after the first' if stays else 'not every one after the first'}" if first else ""))
    t.to_csv(io.ROOT / "reports/tables/windturbine.csv", index=False, float_format="%.4g")
    print(t.to_string(index=False, float_format="%.2f"))


if __name__ == "__main__":
    main()
