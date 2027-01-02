import numpy as np
import pytest
from sklearn.metrics import roc_auc_score

import risk_auc as R


def made_up(n=6, seed=0):
    rng = np.random.default_rng(seed)
    out = []
    for k in rng.integers(5, 40, n):
        y = (np.arange(k) > k / 2).astype(float)
        out.append((y, np.round(rng.normal(y, 1), 1)))
    return out


def test_auc_matches_scikit_learn_with_each_bearing_weighing_one():
    g = made_up()
    y, r, w = np.concatenate([a for a, _ in g]), np.concatenate([b for _, b in g]), np.concatenate([np.full(len(a), 1 / len(a)) for a, _ in g])
    assert R.auc(R.pairs(g))[0] == pytest.approx(roc_auc_score(y, r, sample_weight=w))


def test_counts_are_the_same_as_repeating_bearings():
    g, c = made_up(), np.array([2, 0, 1, 3, 0, 1])
    assert R.auc(R.pairs(g), c)[0] == pytest.approx(R.auc(R.pairs([x for x, k in zip(g, c) for _ in range(k)]))[0])
