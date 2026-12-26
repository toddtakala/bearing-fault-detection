"""Phase 3: does a healthy reference on the target rig fix the faults missed across rigs? And what do mixed-damage bearings look like?

Trained on CWRU, tested on Paderborn. Lines are measured as the rise over the median of healthy windows at the same rig and setting. On
Paderborn three healthy bearings give that reference and are never scored, in all 20 ways. "Without" is scored on the same bearings.
Writes reports/tables/healthy_reference.csv, healthy_reference_by_bearing.csv and mixed_damage.csv.
"""
from itertools import combinations

import numpy as np
import pandas as pd

import diagnose_faults as F
from bvib import diagnose as G
from bvib.windows import LINES


def rise(d, ref, keys):
    m = ref.groupby(keys)[LINES].median()
    out = d.copy()
    out[LINES] = d[LINES].to_numpy() - m.loc[pd.MultiIndex.from_frame(d[keys]) if len(keys) > 1 else d[keys[0]]].to_numpy()
    return out


class RiseRule(G.LineRule):
    """The limit is on the rise; the strongest line itself names the fault."""

    def fit(self, X, y, w, raw=None):
        return super().fit(X, y, w)

    def said(self, X, raw):
        sick = self._lines(X).max(1) >= self.limit
        race = np.array(self.faults)[self._lines(raw).argmax(1)]
        return np.where(sick, race, "healthy"), race


def main():
    c, p = F.load()
    c = c[c.fault != "ball"].assign(end=lambda d: d.bearing.str[:2])
    cr = rise(c, c[c.fault == "healthy"], ["end", "setting"])
    y, w = c.fault.to_numpy(), G.weights(c.fault, c.bearing)
    rows, limits = [], []
    healthy = sorted(p[p.fault == "healthy"].bearing.unique())
    kinds = ["Rule, strongest band", "Rule, 2-5.5 kHz", "Logistic, lines", "Boosting, lines"]
    plain = {k: G.MODELS[k]().fit(c, y, w) for k in kinds}
    risen = {k: (RiseRule("b" if "strongest" in k else "f") if "Rule" in k else G.MODELS[k]()).fit(cr, y, w) for k in kinds}
    limits = {k: (plain[k].limit, risen[k].limit) for k in kinds[:2]}
    for r, h in enumerate(combinations(healthy, 3)):
        te = p[~p.bearing.isin(h)]
        tr = rise(te, p[p.bearing.isin(h)], ["setting"])
        for k in kinds:
            for how, m, X in (("without", plain[k], te), ("with", risen[k], tr)):
                if isinstance(m, RiseRule):
                    said, race = m.said(X, te)
                else:
                    s = m.scores(X)
                    i, o = (list(m.classes_).index(f) for f in ("inner", "outer"))
                    said, race = m.classes_[s.argmax(1)], np.where(s[:, i] > s[:, o], "inner", "outer")
                rows.append(te[["bearing", "fault", "origin"]].assign(model=k, how=how, repeat=r, said=said, race=race))
    d = pd.concat(rows, ignore_index=True)
    out = []
    for name, drop in (("machined", "real"), ("real", "machined")):
        g = d[d.origin != drop]
        out.append(F.score(g.assign(experiment=name + "|" + g.how)))
    b = pd.concat(out)
    b.to_csv(F.T / f"healthy_reference_by_bearing{F.TAG}.csv", index=False, float_format="%.4g")
    s = F.summary(b)
    s[["damage", "reference"]] = s.experiment.str.split("|", expand=True).to_numpy()
    s.drop(columns="experiment").to_csv(F.T / f"healthy_reference{F.TAG}.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 250)
    print(s.round(2).to_string(), "\nlimits (plain, rise):", limits)
    per = b.groupby(["experiment", "model", "fault", "bearing"]).right.mean().unstack(0)
    rng = np.random.default_rng(0)
    for dmg in ("machined", "real"):
        for k in kinds:
            e = (per[f"{dmg}|with"] - per[f"{dmg}|without"]).loc[k].dropna()
            B = np.mean([v.to_numpy()[rng.integers(0, len(v), (4000, len(v)))].mean(1) for _, v in e.groupby("fault")], axis=0)
            print("gain", dmg, k, round(e.groupby("fault").mean().mean(), 3), np.percentile(B, [5, 95]).round(3))
    q = per["real|with"].loc["Rule, strongest band"]
    print(q.round(2).to_string())

    # Mixed damage, from models trained on every other Paderborn bearing
    a = pd.read_parquet(F.P / f"windows_paderborn{F.TAG}.parquet")
    kb = a[a.bearing.str.startswith("KB")]
    w = G.weights(p.fault, p.bearing)
    t = []
    for k in ("Rule, strongest band", "Rule, 2-5.5 kHz", "Logistic, lines", "Boosting, lines", "Boosting, lines + shape"):
        m = G.MODELS[k]().fit(p, p.fault.to_numpy(), w)
        said = pd.Series(m.classes_[m.scores(kb).argmax(1)], index=kb.index)
        g = said.groupby(kb.bearing).value_counts(normalize=True).unstack(fill_value=0).reindex(columns=["healthy", "inner", "outer"], fill_value=0).assign(model=k)
        t.append(g.reset_index())
    t = pd.concat(t)
    t.to_csv(F.T / f"mixed_damage{F.TAG}.csv", index=False, float_format="%.3g")
    print(t.round(2).to_string())
    base = p[p.fault == "healthy"][["b_bpfo", "b_bpfi"]].quantile(0.95)
    both = lambda x: ((x[["b_bpfo", "b_bpfi"]] > base).all(axis=1)).groupby(x.bearing).mean()  # noqa: E731
    print("both lines above the healthy 95% level, mixed:", both(kb).round(2).to_dict())
    print("single-race real damage:", both(p[p.origin == "real"]).round(2).to_dict())


if __name__ == "__main__":
    main()
