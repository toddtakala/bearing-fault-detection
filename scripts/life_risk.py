"""Will it fail soon? The Phase 4 forecast read as a risk, and maintenance that acts on that risk.

Writes reports/tables/life_risk.csv, risk_policy.csv, and data/processed/life_risk.parquet (for the figure).

Part 1 scores the chance of failing within 15, 30 and 60 minutes (IMS: 1 and 6 hours) from the first true alarm on, as in Phase 4. The question was asked after the
forecasts of hours left had failed; the horizons and the two risk models were fixed before scoring.

Part 2, rules set before looking: forecasting starts at the first RMS alarm of any kind, false ones included, since nobody knows which it is. A bearing is changed when its
chance of failing within 30 minutes (twice the 15 it takes to react) passes 1/r, where r is the cost of a failure in planned changes. 15 and 60 minutes are shown for
comparison. Nothing is tuned to cost.
"""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

import decide as P
import predict_life as F
from bvib import decision as C
from bvib import detect as D
from bvib import life as L

T, LEAD = P.T, 0.25


def questions():
    f = pd.read_parquet("data/processed/life_forecasts.parquet").query("model == 'Bayesian, own rate'")
    paths, rows, keep = F.paths(), [], []
    rng = np.random.default_rng(0)
    for rig, horizons in (("XJTU", (0.25, 0.5, 1)), ("IMS", (1, 6))):
        S = [p for p in paths if p.rig == rig]
        for h in horizons:
            y, r = [], {k: [] for k in ("Average risk", "Time since the alarm", "Risk model", "Forecast read as a risk")}
            for p in S:
                train = [q for q in paths if q.rig == "XJTU" and q is not p]
                y.append((p.left[:-1] <= h).astype(float))
                r["Average risk"].append(np.full(len(y[-1]), np.mean([(q.left[:-1] <= h).mean() for q in train])))
                r["Time since the alarm"].append(L.RiskOnly(h, False).fit(train).predict(p)[:-1])
                r["Risk model"].append(L.RiskOnly(h).fit(train).predict(p)[:-1])
                q = f[(f.rig == rig) & (f.bearing == p.name)].iloc[:-1]
                r["Forecast read as a risk"].append(L.risk(q[["q5", "q25", "q50", "q75", "q95"]].to_numpy(), h))
                keep.append(pd.DataFrame({"rig": rig, "bearing": p.name, "within": h, "left": p.left[:-1], "risk": r["Forecast read as a risk"][-1]}))
            w = np.concatenate([np.full(len(v), 1 / len(v)) for v in y])
            err = {k: np.array([np.mean((a - b)**2) for a, b in zip(v, y)]) for k, v in r.items()}
            never = np.array([v.mean() for v in y])  # error of always answering no
            pick = rng.integers(0, len(S), (4000, len(S)))
            for k, v in r.items():
                d = (err["Average risk"] - err[k])[pick].mean(1)
                rows.append({"rig": rig, "within_h": h, "model": k, "share_true": never.mean(), "error": err[k].mean(), "gain_lo": np.percentile(d, 5), "gain_hi": np.percentile(d, 95), "error_always_no": never.mean(),
                             "auc": roc_auc_score(np.concatenate(y), np.concatenate(v), sample_weight=w) if k != "Average risk" else 0.5})
    pd.concat(keep).to_parquet("data/processed/life_risk.parquet", index=False)
    return pd.DataFrame(rows)


def from_first_alarm(job):
    """Hours and forecast quantiles for one bearing from its first RMS alarm on, true or false."""
    rig, name, alarm = job
    r = next(x for x in D.load_records() if (x.rig, x.name) == (rig, name))
    if not alarm.any():
        return None
    i = np.flatnonzero(alarm)[0]
    p = L.Path(name, rig, r.hours[i:] - r.hours[i], D.smooth(r.dev[..., 0])[i:], None)
    m = L.OwnRate().fit([q for q in F.paths() if q.rig == "XJTU" and not (q.rig == rig and q.name == name)])
    return i, np.concatenate([m.predict(p, at) for at in np.array_split(np.arange(len(p.y)), max(1, len(p.y) // 500))])


def policies():
    lives = P.alarms(0.001)
    rms = lives["RMS alarm"]
    with ProcessPoolExecutor(12) as ex:
        ahead = list(ex.map(from_first_alarm, [(g, b.name, b.alarm) for g, b in rms]))
    rows, rng = [], np.random.default_rng(0)
    for rig in ("XJTU", "IMS"):
        v = {k: [b for g, b in x if g == rig] for k, x in lives.items()}
        fc = [a for a, (g, _) in zip(ahead, rms) if g == rig]
        n = len(fc)
        base = np.array([[0, int(b.failed), b.hours[-1], 0] for b in v["RMS alarm"]])
        pick = rng.integers(0, n, (4000, n))
        for r in (2, 3, 5, 10, 20, 50):
            o = {k: np.array([C.outcome(b, LEAD) for b in x]) for k, x in v.items()}
            for h in (0.25, 0.5, 1):
                out = []
                for b, a in zip(v["RMS alarm"], fc):
                    on = np.zeros(len(b.hours), bool)
                    if a is not None:
                        on[a[0]:] = L.risk(a[1], h) >= 1 / r
                    out.append(C.outcome(C.Life(b.name, b.hours, on, b.failed, b.onset), LEAD))
                o[f"Risk within {60 * h:.0f} min"] = np.array(out)
            cost = lambda x: (x[:, 0] + r * x[:, 1])[pick].sum(1) / x[:, 2][pick].sum(1)  # noqa: E731
            with np.errstate(divide="ignore", invalid="ignore"):
                b0 = cost(base)
                for k, x in o.items():
                    rel, more = cost(x) / b0, cost(x) / cost(o["RMS alarm"])
                    rows.append({"rig": rig, "policy": k, "ratio": r, "cost_vs_failure": C.rate(x, r) / C.rate(base, r), "lo": np.nanpercentile(rel, 5), "hi": np.nanpercentile(rel, 95), "vs_rms_alarm": C.rate(x, r) / C.rate(o["RMS alarm"], r),
                                 "vs_lo": np.nanpercentile(more, 5), "vs_hi": np.nanpercentile(more, 95), "changes": x[:, 0].sum(), "failures": x[:, 1].sum(), "life_used": x[:, 2].sum() / base[:, 2].sum()})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    pd.set_option("display.width", 220)
    q = questions()
    q.to_csv(T / "life_risk.csv", index=False, float_format="%.4g")
    print(q.round(3).to_string())
    p = policies()
    p.to_csv(T / "risk_policy.csv", index=False, float_format="%.4g")
    print(p.pivot_table(index=["rig", "policy"], columns="ratio", values="cost_vs_failure").round(2).to_string())
    print(p[p.ratio.isin([3, 10, 50])].round(2).to_string())
