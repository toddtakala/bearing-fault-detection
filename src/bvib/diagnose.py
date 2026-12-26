"""Naming the fault: an analyst's rule and two classifiers, with settings fixed before any result was seen.

A bearing is the unit. Training windows are weighted so that every class counts the same, and every bearing the same within its class.
"""
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .windows import LINES, SHAPE

LINE_OF = {"outer": "bpfo", "inner": "bpfi", "ball": "bsf2"}
RAW = ["raw_kurtosis", "raw_crest", "raw_sk_18_20k"]


def weights(y, bearing):
    y, bearing = np.asarray(y), np.asarray(bearing)
    w = np.zeros(len(y))
    for c in np.unique(y):
        names = np.unique(bearing[y == c])
        for b in names:
            m = (y == c) & (bearing == b)
            w[m] = 1 / len(names) / m.sum()
    return w * len(y) / w.sum()


class LineRule:
    """Healthy unless a defect line passes the limit; then the strongest line names the fault. The limit is the only thing learned."""

    def __init__(self, band):
        self.band = band

    def fit(self, X, y, w):
        self.classes_ = np.unique(y)
        self.faults = [c for c in self.classes_ if c != "healthy"]
        s, sick = self._lines(X).max(1), np.asarray(y) != "healthy"
        self.limit = -np.inf
        if (~sick).any():
            grid = np.quantile(s, np.linspace(0, 1, 401))
            a, b = w * sick / w[sick].sum(), w * ~sick / w[~sick].sum()
            self.limit = grid[np.argmax([a[s >= t].sum() + b[s < t].sum() for t in grid])]
        return self

    def _lines(self, X):
        return X[[f"{self.band}_{LINE_OF[c]}" for c in self.faults]].to_numpy()

    def scores(self, X):
        """One column per class; the largest wins. The healthy column is the limit itself."""
        L = self._lines(X)
        return np.stack([L[:, self.faults.index(c)] if c in self.faults else np.full(len(L), self.limit) for c in self.classes_], 1)


class Model:
    def __init__(self, est, cols):
        self.est, self.cols = est, cols

    def fit(self, X, y, w):
        step = {} if not hasattr(self.est, "steps") else {"logisticregression__sample_weight": w}
        self.est.fit(X[self.cols].to_numpy(), y, **(step or {"sample_weight": w}))
        self.classes_ = self.est.classes_
        return self

    def scores(self, X):
        return self.est.predict_proba(X[self.cols].to_numpy())


def _boost():
    return HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_leaf_nodes=8, min_samples_leaf=20, l2_regularization=1, early_stopping=False, random_state=0)


MODELS = {
    "Rule, 2-5.5 kHz": lambda: LineRule("f"),
    "Rule, strongest band": lambda: LineRule("b"),
    "Logistic, lines": lambda: Model(make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)), LINES),
    "Boosting, lines": lambda: Model(_boost(), LINES),
    "Boosting, lines + shape": lambda: Model(_boost(), LINES + SHAPE),
    "Boosting, shape only": lambda: Model(_boost(), SHAPE),
    "Boosting, unfiltered shape": lambda: Model(_boost(), RAW),  # Paderborn only: the interference shortcut
}
