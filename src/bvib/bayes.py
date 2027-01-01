"""Weibull lives with few failures, by Bayes: one shape for each rig, drawn around a shape common to all rigs, and a scale for every load.

Exact on a grid, no sampling. With a flat prior on the log of a load's scale, the scale integrates out (gamma integral), which leaves the
likelihood of the shape alone. A load with one bearing then says nothing about the shape, as it should.
"""
from dataclasses import dataclass

import numpy as np
from scipy.special import gamma, gammainc, gammaln
from scipy.stats import gamma as gamma_dist

K = np.exp(np.linspace(np.log(0.2), np.log(8), 700))                          # shapes
MU = np.linspace(np.log(0.3), np.log(6), 121)                                 # log of the common shape
TAU = np.linspace(0.02, 1.5, 60)                                              # how far apart rigs are, on the log of the shape


@dataclass
class Prior:
    """Common shape about `shape` with a log spread of `spread`. Rigs differ from it by a log spread drawn from a half-normal of size `between`."""
    shape: float
    spread: float
    between: float


def loglik(loads):
    """Log likelihood of each shape in K from lives grouped by load, scales integrated out."""
    return sum((len(x) - 1) * np.log(K) + K * np.log(x).sum() + gammaln(len(x)) - len(x) * np.log((np.asarray(x)[:, None]**K).sum(0)) for x in loads)


def _normal(l):
    p = np.exp(l - l.max())
    return p / p.sum()


def alone(loads):
    """Chance of each shape in K from one rig's lives, flat prior on the log of the shape."""
    return _normal(loglik(loads))


def together(rigs, which, prior):
    """Chance of each shape in K for rig `which`, informed by the other rigs and the prior."""
    spread = np.exp(-0.5 * ((np.log(K)[:, None, None] - MU[None, :, None]) / TAU)**2)
    spread /= spread.sum(0)                                                    # chance of a rig's shape given the common one
    w = np.exp(-0.5 * ((MU - np.log(prior.shape)) / prior.spread)**2)[:, None] * np.exp(-0.5 * (TAU / prior.between)**2)
    for i, loads in enumerate(rigs):
        if i != which:
            w = w * np.einsum("k,kmt->mt", np.exp(loglik(loads) - loglik(loads).max()), spread)
    p = np.exp(loglik(rigs[which]) - loglik(rigs[which]).max()) * np.einsum("mt,kmt->k", w / w.sum(), spread)
    return p / p.sum()


def quantile(p, q):
    return np.interp(q, np.cumsum(p), K)


def best_age(x, p, r, ages, nodes=40):
    """The change age with the lowest expected long-run cost at a load with lives x, unsure of both shape (p over K) and scale, when a failure
    costs r planned changes. The last of `ages` should be past any life, which stands for waiting for failure."""
    k, w = K[::7], np.add.reduceat(p, np.arange(0, len(K), 7))
    k, w = k[w > 1e-6][:, None, None], w[w > 1e-6]
    u = gamma_dist(len(x)).ppf((np.arange(nodes) + 0.5) / nodes)[None, :, None] / (np.asarray(x)[:, None, None, None]**k).sum(0)   # 1 / scale^shape
    hazard = u * np.asarray(ages)**k
    hours = u**(-1 / k) * gamma(1 + 1 / k) * gammainc(1 / k, hazard)
    cost = (1 + (r - 1) * -np.expm1(-hazard)) / hours
    return ages[int((w[:, None] * cost.mean(1)).sum(0).argmin())]
