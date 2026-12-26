"""Would other settings make the hours-left forecasts good? Run after the published results, as a check. The published model is not changed by it.

144 settings of the Bayesian model and 28 of gradient boosting, scored on 40 recordings per bearing. "Hindsight" picks the best on the bearings it is scored on, so it is
an upper limit. "Chosen on the others" picks each bearing's setting on the rest of its rig. The last rows give the model facts it could never have: the bearing's true
average rate, and the level at which it failed. Writes reports/tables/life_tuning.csv. Takes about a minute and a half on 16 cores.
"""
import itertools
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.ensemble import HistGradientBoostingRegressor

import predict_life as F
from bvib import life as L

PATHS = F.paths()
USUAL = {"Bayesian": (5, 1, 1, 1, ""), "Boosting": (150, 6, 20)}


class Own(L.OwnRate):
    """The published model with its step, the weight of the evidence, the width of the prior and the noise as settings."""

    def __init__(self, step, weight, prior, noise, told):
        self.step, self.weight, self.prior, self.noise, self.told = step, weight, prior, noise, told

    def fit(self, paths):
        super().fit(paths)
        self.s, self.k = self.s * self.prior, self.k * self.noise
        return self

    def tell(self, p):
        if "level" in self.told:
            self.levels = np.array([p.y[-1]])
        if "rate" in self.told:
            self.m, self.s, self.df, self.weight = np.log(max((p.y[-1] - p.y[0]) / p.t[-1], 1e-3)), 0.05, 100, 0
        return self

    def seen(self, p, r):
        s, out = self.step, np.zeros((len(p.y), len(r)))
        if len(p.y) > s:
            dt, dy = (p.t[s:] - p.t[:-s])[:, None], (p.y[s:] - p.y[:-s])[:, None]
            out[s:] = np.cumsum(norm.logpdf(dy, r * dt, np.sqrt(self.k * r * dt)), axis=0) / s * self.weight
        return out


def boosted(train, p, at, rounds, leaves, smallest):
    X, y = np.concatenate([q.X[:-1] for q in train]), np.log(np.concatenate([q.left[:-1] for q in train]))
    w = np.concatenate([np.full(len(q.y) - 1, 1 / (len(q.y) - 1)) for q in train])
    fit = lambda v: HistGradientBoostingRegressor(loss="quantile", quantile=v, max_iter=rounds, learning_rate=0.05, max_leaf_nodes=leaves, min_samples_leaf=smallest,  # noqa: E731
                                                  early_stopping=False, random_state=0).fit(X, y, w * len(w) / w.sum())
    return np.exp(np.sort(np.stack([fit(v).predict(p.X[at]) for v in L.Q], -1), -1))


def run(job):
    model, setting, i = job
    p = PATHS[i]
    train = [q for q in PATHS if q.rig == "XJTU" and q is not p]
    at = np.unique(np.linspace(0, len(p.y) - 2, 40).astype(int))
    q = Own(*setting).fit(train).tell(p).predict(p, at) if model == "Bayesian" else boosted(train, p, at, *setting)
    e = np.log(p.left[at])[:, None] - np.log(q)
    return {"model": model, "setting": setting, "rig": p.rig, "bearing": p.name, "loss": np.maximum(L.Q * e, (L.Q - 1) * e).mean(), "off_by": np.exp(np.median(np.abs(e[:, 2]))), "within_2x": (np.abs(e[:, 2]) <= np.log(2)).mean()}


if __name__ == "__main__":
    grid = {"Bayesian": [(*c, "") for c in itertools.product((3, 5, 10, 20), (0.25, 0.5, 1, 2), (0.5, 1, 2), (0.3, 1, 3))],
            "Boosting": sorted({USUAL["Boosting"], *itertools.product((50, 150, 400), (3, 6, 15), (10, 40, 100))})}
    told = [(5, 1, 1, 1, w) for w in ("rate", "level", "rate and level")]
    jobs = [(m, s, i) for m, g in grid.items() for s in g for i in range(len(PATHS))] + [("Bayesian", s, i) for s in told for i in range(len(PATHS))]
    with ProcessPoolExecutor(16) as ex:
        d = pd.DataFrame(ex.map(run, jobs, chunksize=4))
    rows = []
    for (rig, model), g in d.groupby(["rig", "model"]):
        cube = {k: v for k, v in g.groupby("setting")}
        tune = {k: cube[k].set_index("bearing") for k in grid[model]}
        loss = pd.DataFrame({i: v.loss for i, v in enumerate(tune.values())})
        keys = list(tune)
        off = pd.Series({i: v.off_by.median() for i, v in enumerate(tune.values())})
        best = pd.DataFrame([tune[keys[loss.drop(index=b).mean().idxmin()]].loc[b] for b in loss.index])
        cases = {"as published": tune[USUAL[model]], "chosen on the others": best, "hindsight, lowest loss": tune[keys[loss.mean().idxmin()]], "hindsight, closest median": tune[keys[off.idxmin()]]}
        cases |= {f"told the true {s[-1]}": cube[s] for s in told if model == "Bayesian"}
        rows += [{"rig": rig, "model": model, "case": k, "loss": v.loss.mean(), "off_by": v.off_by.astype(float).median(), "within_2x": v.within_2x.mean()} for k, v in cases.items()]
    out = pd.DataFrame(rows)
    out.to_csv("reports/tables/life_tuning.csv", index=False, float_format="%.4g")
    print(out.round(3).to_string())
