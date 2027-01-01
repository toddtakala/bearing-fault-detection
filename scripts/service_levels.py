"""The medians of five that scripts/score_service.py judges, as multiples of the baseline, for the figure of docs/in-service.md.

Needs data/processed/service_*.parquet from scripts/extract_service.py. Writes reports/tables/service_levels.csv.
"""
import numpy as np
import pandas as pd

import score_service as Q
from bvib import io
from bvib import service as S


def medians(t, dev):
    ok = np.isfinite(dev)
    t, d = np.asarray(t, float)[ok], dev[ok]
    m = pd.Series(d).rolling(S.LAST).median().to_numpy()
    span = t - np.r_[np.full(S.LAST - 1, -np.inf), t[:len(t) - S.LAST + 1]][:len(t)]
    return pd.DataFrame({"t": t, "times_baseline": np.exp(m)})[(span <= S.SPAN) & np.isfinite(m)]


def main():
    out = []
    d = pd.read_parquet(io.ROOT / "data/processed/service_turbines.parquet")
    for m, name, a, b, part in Q.STRETCHES:
        g = d[(d.machine == m) & (d.t >= a * Q.YEAR) & (d.t <= (b * Q.YEAR if b else np.inf)) & (d.speed >= Q.MIN_RPM)].sort_values("t")
        base = g.t < a * Q.YEAR + Q.BASE_DAYS
        for c in ("rms", "impact"):
            dev = S.deviation(g.speed[~base], g[c][~base], g.speed[base], g[c][base], Q.TURBINE_WIDTH)
            out.append(medians(g.t[~base], dev).assign(data="turbines", machine=m, stretch=name, alarm=c))
    d = pd.read_parquet(io.ROOT / "data/processed/service_mill.parquet")
    for case, g in d.groupby("machine"):
        g = g.sort_values("t")
        after, before = g[g.after], g[~g.after]
        base, healthy = after[:len(after) // 2], after[len(after) // 2:]
        for c in ("rms", "impact"):
            for name, k in (("before repair", before), ("healthy", healthy)):
                x = medians(k.t, S.deviation(k.speed, k[c], base.speed, base[c], Q.MILL_WIDTH))
                out.append(x.assign(t=x.t - before.t.max(), data="mill", machine=case, stretch=name, alarm=c))
    r = pd.concat(out, ignore_index=True)[["data", "machine", "stretch", "alarm", "t", "times_baseline"]]
    r.to_csv(io.ROOT / "reports/tables/service_levels.csv", index=False, float_format="%.4g")
    print(r.groupby(["data", "machine", "stretch", "alarm"]).times_baseline.agg(["size", "max", "last"]).round(2).to_string())


if __name__ == "__main__":
    main()
