"""An interval for the AUC of 'will it fail within the hour?', with the bearing as the unit. Needs data/processed/life_risk.parquet (scripts/life_risk.py).

    python scripts/risk_auc.py

Recordings of one bearing share one failure, so whole bearings are resampled. As in docs/intervals.md, the method is the narrowest that holds 90% of the
time in simulation, or the closest if none does. The simulation takes the 14 bearings as the whole truth. Writes reports/tables/risk_auc.csv.
"""
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.stats import rankdata, t as student


def pairs(groups):
    """For each bearing i and j, how often a recording of i that fails in time has a higher risk than one of j that doesn't, in weight; and the
    weights. groups: (fails in time, risk) for each bearing. Each bearing's recordings weigh 1 together."""
    n = len(groups)
    wins, p, q = np.zeros((n, n)), np.zeros(n), np.zeros(n)
    for i, (y, _) in enumerate(groups):
        p[i], q[i] = y.mean(), 1 - y.mean()
    for i, (yi, ri) in enumerate(groups):
        for j, (yj, rj) in enumerate(groups):
            a, b = ri[yi == 1], rj[yj == 0]
            if len(a) and len(b):
                u = rankdata(np.concatenate([a, b]))[:len(a)].sum() - len(a) * (len(a) + 1) / 2
                wins[i, j] = u / (len(a) * len(b)) * p[i] * q[j]
    return wins, p, q


def auc(parts, counts=None):
    """counts: how many times each bearing is drawn, one row a sample."""
    wins, p, q = parts
    c = np.ones((1, len(p))) if counts is None else np.atleast_2d(counts)
    with np.errstate(divide="ignore", invalid="ignore"):   # blank for a sample without both outcomes
        return ((c @ wins) * c).sum(1) / (c @ p) / (c @ q)


def jackknife(parts, counts):
    """Estimate and standard error on the log odds scale, leaving out each drawn bearing in turn."""
    c = np.atleast_2d(counts).astype(float)
    n = c.sum(1)
    low = lambda a: logit(np.clip(a, 1e-3, 1 - 1e-3))  # noqa: E731
    left = np.stack([low(auc(parts, np.maximum(c - np.eye(c.shape[1])[k], 0))) for k in range(c.shape[1])], 1)
    mid = (c * left).sum(1) / n
    return low(auc(parts, c)), np.sqrt((n - 1) / n * (c * (left - mid[:, None])**2).sum(1))


def draws(rng, size, counts):
    return np.stack([rng.multinomial(int(k.sum()), k / k.sum(), size) for k in np.atleast_2d(counts)])


def intervals(parts, counts, rng, reps=2000):
    c = np.atleast_2d(counts)
    m, se = jackknife(parts, c)
    k = student.ppf(0.95, c.sum(1) - 1)
    d = draws(rng, reps, c)
    a = np.stack([auc(parts, x) for x in d])
    bt = []
    for x, m0 in zip(d, m):
        b, s = jackknife(parts, x)
        bt.append(np.nanquantile((b - m0) / np.maximum(s, 1e-6), [0.05, 0.95]))
    bt = np.array(bt)
    return {"percentile": np.nanquantile(a, [0.05, 0.95], axis=1).T, "t, log odds": np.stack([expit(m - k * se), expit(m + k * se)], 1),
            "bootstrap-t, log odds": np.stack([expit(m - bt[:, 1] * se), expit(m - bt[:, 0] * se)], 1)}


if __name__ == "__main__":
    d = pd.read_parquet("data/processed/life_risk.parquet").query("rig == 'XJTU' and within == 1")
    parts = pairs([((g.left <= 1).to_numpy(float), g.risk.to_numpy()) for _, g in d.groupby("bearing")])
    n, rng = len(parts[1]), np.random.default_rng(0)
    truth = float(auc(parts)[0])
    sims = draws(rng, 1000, np.ones(n))[0]
    sims = sims[((sims @ parts[1]) > 0) & ((sims @ parts[2]) > 0)]
    held = {k: ((v[:, 0] <= truth) & (truth <= v[:, 1])) for k, v in intervals(parts, sims, rng, 400).items()}
    width = {k: (v[:, 1] - v[:, 0]).mean() for k, v in intervals(parts, sims[:200], rng, 400).items()}
    rows = [{"method": k, "bearings": n, "auc": truth, "lo": v[0, 0], "hi": v[0, 1], "held_in_simulation": held[k].mean(), "mean_width": width[k]}
            for k, v in intervals(parts, np.ones(n), rng, 20000).items()]
    t = pd.DataFrame(rows)
    t.to_csv("reports/tables/risk_auc.csv", index=False, float_format="%.4g")
    print(t.round(3).to_string(index=False))
