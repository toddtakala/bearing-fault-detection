"""Hours left after the alarm, as quantiles, from models fitted to other bearings.

The health indicator is log RMS over the bearing's own baseline (worst sensor, median of the last five). Failure is the end of the test.
Every forecast uses only recordings up to that moment.
"""
from dataclasses import dataclass

import numpy as np
from scipy.stats import gamma as gamma_dist
from scipy.stats import norm, t as student
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

Q = np.array([0.05, 0.25, 0.5, 0.75, 0.95])
HOURS = np.geomspace(1e-3, 1e4, 160)  # grid on which forecasts are built
STEP = 5                              # recordings between the increments used, since the indicator is smoothed over five


@dataclass
class Path:
    name: str
    rig: str
    t: np.ndarray      # hours since the alarm
    y: np.ndarray      # indicator
    X: np.ndarray      # recordings x features, for the machine learning model

    @property
    def left(self):
        return self.t[-1] - self.t


def quantiles(cdf):
    """Quantiles of each row of a CDF on HOURS, interpolated in log hours."""
    cdf, h = np.maximum.accumulate(cdf, axis=-1), np.log(HOURS)
    row, out = np.arange(len(cdf)), []
    for q in Q:
        j = np.clip((cdf < q).sum(-1), 1, len(h) - 1)
        a, b = cdf[row, j - 1], cdf[row, j]
        out.append(np.exp(h[j - 1] + (h[j] - h[j - 1]) * np.clip((q - a) / np.maximum(b - a, 1e-12), 0, 1)))
    return np.stack(out, -1)


def _spread(v):
    """Mean and scale of the t distribution that predicts one more value."""
    return v.mean(), v.std(ddof=1) * np.sqrt(1 + 1 / len(v)), len(v) - 1


class NoSignal:
    """Log-normal life after the alarm, given the time already survived. Ignores the vibration."""

    def fit(self, paths):
        self.m, self.s, self.df = _spread(np.log([p.t[-1] for p in paths]))
        return self

    def predict(self, p):
        F = lambda h: student.cdf((np.log(np.maximum(h, 1e-9)) - self.m) / self.s, self.df)  # noqa: E731
        a = F(p.t)[:, None]
        return quantiles((F(p.t[:, None] + HOURS) - a) / np.maximum(1 - a, 1e-12))


def _increments(p):
    i = np.arange(0, len(p.y), STEP)
    return np.diff(p.t[i]), np.diff(p.y[i])


def first_passage(d, mu, var, h):
    """P(a Brownian motion with drift mu and variance rate var has risen by d within h): an inverse Gaussian."""
    s = np.sqrt(var * h)
    with np.errstate(over="ignore", invalid="ignore"):
        b = np.exp(np.minimum(2 * mu * d / var + norm.logcdf(-(d + mu * h) / s), 0))
    return np.clip(norm.cdf((mu * h - d) / s) + b, 0, 1)


class Brownian:
    """One drift and one variance for all bearings, and a fixed failure level: the textbook baseline."""

    def fit(self, paths):
        self.level = np.median([p.y[-1] for p in paths])
        self.mu = sum(p.y[-1] - p.y[0] for p in paths) / sum(p.t[-1] for p in paths)
        z = np.concatenate([(dy - self.mu * dt)**2 / dt for dt, dy in map(_increments, paths)])
        self.var = z.mean()
        return self

    def predict(self, p):
        d = np.maximum(self.level - p.y, 0.05)[:, None]
        return quantiles(first_passage(d, self.mu, self.var, HOURS))


class Gamma:
    """Gamma process on the running maximum, because the indicator itself goes down too often for one."""

    def fit(self, paths):
        self.level = np.median([p.y.max() for p in paths])
        dt, dy = (np.concatenate(v) for v in zip(*[_increments(Path(p.name, p.rig, p.t, np.maximum.accumulate(p.y), p.X)) for p in paths]))
        self.mu = dy.sum() / dt.sum()
        self.scale = ((dy - self.mu * dt)**2).sum() / dt.sum() / self.mu  # variance rate = mu x scale
        return self

    def predict(self, p):
        d = np.maximum(self.level - np.maximum.accumulate(p.y), 0.05)[:, None]
        return quantiles(gamma_dist.sf(d, self.mu / self.scale * HOURS, scale=self.scale))


class OwnRate:
    """Bayesian: every bearing degrades at its own rate r, learned as its record grows.

    dY = r dt + sqrt(k r) dW, so a bearing that runs twice as fast is the same path in half the time. The other bearings give the prior
    on log r (Student t, allowing for their small number), k, and the spread of the failure level.
    """
    R = np.linspace(np.log(1e-4), np.log(1e2), 120)

    def fit(self, paths):
        rate = np.array([max((p.y[-1] - p.y[0]) / p.t[-1], 1e-3) for p in paths])
        self.m, self.s, self.df = _spread(np.log(rate))
        self.k = np.mean([np.mean((dy - r * dt)**2 / (r * dt)) for p, r in zip(paths, rate) for dt, dy in [_increments(p)] if len(dt)])
        end = np.array([p.y[-1] for p in paths])
        self.levels = end.mean() + student.ppf((np.arange(12) + 0.5) / 12, len(end) - 1) * end.std(ddof=1) * np.sqrt(1 + 1 / len(end))
        return self

    def seen(self, p, r):
        """Log-likelihood of each rate, given the growth up to each recording."""
        # Every overlapping five-recording increment counts one fifth, so the answer doesn't hang on where counting starts.
        dt, dy = (p.t[STEP:] - p.t[:-STEP])[:, None], (p.y[STEP:] - p.y[:-STEP])[:, None]
        out = np.zeros((len(p.y), len(r)))
        out[STEP:] = np.cumsum(norm.logpdf(dy, r * dt, np.sqrt(self.k * r * dt)), axis=0) / STEP
        return out

    def predict(self, p, at=None):
        r = np.exp(self.R)
        prior = student.logpdf((self.R - self.m) / self.s, self.df)
        seen, out = self.seen(p, r), []
        for i in range(len(p.y)) if at is None else at:
            post = prior + seen[i]
            w = np.exp(post - post.max())
            keep = w > 1e-4
            d = self.levels[self.levels > p.y[i] + 0.02] - p.y[i]
            d = d if len(d) else np.array([0.05])
            c = first_passage(d[:, None, None], r[keep][:, None], self.k * r[keep][:, None], HOURS).mean(0)
            out.append((w[keep] / w[keep].sum()) @ c)
        return quantiles(np.array(out))


class TwoSignals(OwnRate):
    """The same, with the fault line (dB) as a second witness to the rate: dL = c r dt + sqrt(v r) dW. Failure is still judged on RMS."""
    LINE = 5  # column of Path.X: the 2-6 kHz defect line over baseline

    def fit(self, paths):
        super().fit(paths)
        rate = [max((p.y[-1] - p.y[0]) / p.t[-1], 1e-3) for p in paths]
        rise = [(p.X[-1, self.LINE] - p.X[0, self.LINE]) / (r * p.t[-1]) for p, r in zip(paths, rate)]
        self.c = np.mean(rise)
        self.v = np.mean([np.mean((dl - self.c * r * dt)**2 / (r * dt)) for p, r in zip(paths, rate)
                          for dt, dl in [_increments(Path(p.name, p.rig, p.t, p.X[:, self.LINE], p.X))] if len(dt)])
        return self

    def seen(self, p, r):
        l = p.X[:, self.LINE]
        dt, dl = (p.t[STEP:] - p.t[:-STEP])[:, None], (l[STEP:] - l[:-STEP])[:, None]
        out = super().seen(p, r)
        out[STEP:] += np.cumsum(norm.logpdf(dl, self.c * r * dt, np.sqrt(self.v * r * dt)), axis=0) / STEP
        return out


class Calibrated:
    """Another model with its intervals stretched about the median by what it needed on bearings left out of its own training."""

    def __init__(self, make, points=30):
        self.make, self.points = make, points

    def fit(self, paths):
        need, w = [], []
        for p in paths:
            m = self.make().fit([q for q in paths if q is not p])
            at = np.unique(np.linspace(0, len(p.y) - 2, self.points).astype(int))
            q = np.log(m.predict(p, at) if isinstance(m, OwnRate) else m.predict(p)[at])
            y = np.log(p.left[at])
            need.append(np.maximum((y - q[:, 2]) / np.maximum(q[:, 4] - q[:, 2], 1e-3), (q[:, 2] - y) / np.maximum(q[:, 2] - q[:, 0], 1e-3)))
            w.append(np.full(len(at), 1 / len(at)))
        need, w = np.concatenate(need), np.concatenate(w)
        o = need.argsort()
        # 90% of the weight, with one unseen bearing's worth added on top, as in conformal prediction
        c = np.cumsum(w[o]) / (len(paths) + 1)
        self.stretch = need[o][min(np.searchsorted(c, 0.9), len(o) - 1)]
        self.m = self.make().fit(paths)
        return self

    def predict(self, p):
        q = np.log(self.m.predict(p))
        return np.exp(q[:, 2:3] + (q - q[:, 2:3]) * self.stretch)


class Boosted:
    """Gradient boosting for each quantile of log hours left. Settings fixed in advance."""

    def fit(self, paths):
        X = np.concatenate([p.X[:-1] for p in paths])
        y = np.log(np.concatenate([p.left[:-1] for p in paths]))
        w = np.concatenate([np.full(len(p.y) - 1, 1 / (len(p.y) - 1)) for p in paths])
        self.m = [HistGradientBoostingRegressor(loss="quantile", quantile=q, max_iter=150, learning_rate=0.05, max_leaf_nodes=6, min_samples_leaf=20,
                                                early_stopping=False, random_state=0).fit(X, y, w * len(w) / w.sum()) for q in Q]
        return self

    def predict(self, p):
        return np.exp(np.sort(np.stack([m.predict(p.X) for m in self.m], -1), -1))


MODELS = {"No vibration, survival only": NoSignal, "Brownian motion with drift": Brownian, "Gamma process": Gamma, "Bayesian, own rate": OwnRate, "Boosting": Boosted}


def score(p, q):
    """Per bearing, averaged over its recordings from the alarm to the one before last."""
    left, q = np.log(p.left[:-1]), np.log(q[:-1])
    e = left[:, None] - q
    return {"loss": np.maximum(Q * e, (Q - 1) * e).mean(), "covered": ((e[:, 0] >= 0) & (e[:, -1] <= 0)).mean(), "above": (e[:, -1] > 0).mean(), "below": (e[:, 0] < 0).mean(),
            "within_2x": (np.abs(e[:, 2]) <= np.log(2)).mean(), "log_error": np.abs(e[:, 2]).mean(), "width": (q[:, -1] - q[:, 0]).mean()}


def risk(q, within):
    """Chance of failing within so many hours, read off forecast quantiles (interpolated in log hours; beyond the outer ones it is held at 2 or 98%)."""
    return np.array([np.interp(np.log(within), a, Q, left=0.02, right=0.98) for a in np.log(np.maximum(q, 1e-9))])


class RiskOnly:
    """Logistic regression for failing within so many hours: level, growth since the alarm, growth over the last 15 recordings, and time since the alarm."""

    def __init__(self, within, vibration=True):
        self.within, self.vibration = within, vibration

    def inputs(self, p):
        t = np.log(p.t + 1 / 60)
        last = p.y - p.y[np.maximum(0, np.arange(len(p.y)) - 15)]
        return np.column_stack([t, p.y, p.y - p.y[0], last]) if self.vibration else t[:, None]

    def fit(self, paths):
        X = np.concatenate([self.inputs(p)[:-1] for p in paths])
        y = np.concatenate([p.left[:-1] <= self.within for p in paths])
        w = np.concatenate([np.full(len(p.y) - 1, 1 / (len(p.y) - 1)) for p in paths])
        self.m = make_pipeline(StandardScaler(), LogisticRegression()).fit(X, y, logisticregression__sample_weight=w * len(w) / w.sum())
        return self

    def predict(self, p):
        return self.m.predict_proba(self.inputs(p))[:, 1]
