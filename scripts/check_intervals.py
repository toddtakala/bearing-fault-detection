"""How often does a "90%" interval hold the truth, with samples as small as this study's? Writes reports/tables/interval_coverage.csv.

Samples of the study's sizes are drawn from populations whose true value is known, and each method makes its interval.

  observed   the bearings of one rig and alarm stand in for all bearings. The truth is their own value.
  made up    lives spread as on the rigs (log-normal), some failures missed, some bearings changed early by a false alarm, settings in MADE_UP.
             For accuracy: shares right per bearing that pile up near 0 and 1, settings in MADE_UP_ACCURACY. For the shape: Weibull and log-normal lives.

The choice was fixed before any of the study's intervals was recomputed: for each kind, the method with the smallest typical width among those that
hold the truth at least 90% of the time on average over the cases. If none does, the one that comes closest, and docs/intervals.md states how often.
docs/intervals.md says where the choice departed from this, and why.
"""
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from bvib import intervals as I

SIMS, CHUNK, REPS = 2000, 250, 1000
COLS = ["cost", "hours_run", "failed", "life_h"]
MADE_UP = [(s, miss, early) for s in (0.8, 1.5) for miss in (0.03, 0.2) for early in (0.0, 0.3)]  # spread of log life, share missed, share changed early

MADE_UP_ACCURACY = [(means, sizes) for means in ((0.95, 0.9, 0.9), (0.95, 0.5, 0.7), (0.3, 0.4, 0.6)) for sizes in ((6, 5, 6), (6, 12, 12))]


def made_up(rng, size, spread, miss, early):
    """A tight alarm (with `early` false changes) and a loose one (none, but 1.5 times the misses) on the same bearings."""
    life = np.exp(spread * rng.standard_normal(size))
    late = rng.beta(8, 1, size)
    missed, false = rng.random(size) < miss, rng.random(size) < early
    use = np.where(false, rng.beta(1, 2, size), late)
    first = np.stack([np.where(missed & ~false, 10, 1), life * np.where(missed & ~false, 1, use), np.ones(size), life], -1)
    lost = missed | (rng.random(size) < miss / 2)
    second = np.stack([np.where(lost, 10, 1), life * np.where(lost, 1, late), np.ones(size), life], -1)
    return first, second


def populations():
    """{name: (rows, rows of a second alarm or None, sizes)}"""
    T = "reports/tables/"
    frames = {"rigs": pd.read_csv(T + "transfer_by_bearing.csv"), "femto": pd.read_csv(T + "femto_alarms.csv").assign(failed=1), "ferrara": pd.read_csv(T + "ferrara_alarms.csv").query("start == 'rms'").assign(failed=1)}
    out = {}
    for src, d in frames.items():
        d = d.assign(cost=d.changes + 10 * d.failures)
        base = {"rigs": "Limits from XJTU-SY (published)", "femto": "Frozen", "ferrara": "x1.29 (set in advance)"}[src]
        for (rig, level), g in d.groupby(["rig", "level"]):
            names = [n for n in g.detector.unique() if n == base or n in ("Limits from the other two rigs", "Limits from all three rigs", "Learned on FEMTO") or src == "ferrara"]
            ref = [n for n in names if n == base] or names[-1:]
            for n in names:
                a, b = (g[g.detector == k].sort_values("bearing")[COLS].to_numpy(float) for k in (n, ref[0]))
                out[f"{rig} {level}: {n}"] = (a, None if n == ref[0] else b, [len(a)])
    return out


def study(job):
    kind, name, args = job
    rng, rows = np.random.default_rng(sum(map(ord, name))), []
    def add(what, how, n, truth, lo, hi):  # noqa: E306
        lo, hi = np.concatenate(lo), np.concatenate(hi)
        ok = np.isfinite(lo) | np.isfinite(hi)
        rows.append({"what": what, "population": name, "n": n, "method": how, "truth": truth, "coverage": ((lo <= truth + 1e-9) & (hi >= truth - 1e-9))[ok].mean(), "truth_above": (hi < truth - 1e-9)[ok].mean(),
                     "truth_below": (lo > truth + 1e-9)[ok].mean(), "median_width": np.median((hi - lo)[ok]), "same_every_time": np.mean(hi - lo < 1e-9)})
    if kind in ("observed cost", "made-up cost"):
        sizes = args[2] if kind == "observed cost" else (6, 15)
        if kind == "made-up cost":
            big = made_up(np.random.default_rng(9), 2_000_000, *args)
            truth, truth2 = (np.exp(I.log_cost(b)[0]) for b in big)
        else:
            truth, truth2 = np.exp(I.log_cost(args[0])[0]), None if args[1] is None else np.exp(I.log_cost(args[1])[0])
        for n in sizes:
            w, got = I.weights(n, REPS, 1), {}
            for _ in range(SIMS // CHUNK):
                if kind == "observed cost":
                    i = rng.integers(0, len(args[0]), (CHUNK, n))
                    a, b = args[0][i], None if args[1] is None else args[1][i]
                    keep = a[..., 2].sum(1) > 0
                    a, b = a[keep], None if b is None else b[keep]
                else:
                    a, b = made_up(rng, (CHUNK, n), *args)
                for how in ("percentile", "wider", "t", "boot-t", "misses"):
                    got.setdefault(("cost", how), []).append(I.cost_interval(a, how, w))
                if b is not None:
                    for how in ("percentile", "wider", "t", "boot-t"):
                        got.setdefault(("change", how), []).append(I.cost_change_interval(b, a, how, w))
            for (what, how), v in got.items():
                t = truth if what == "cost" else truth2 - truth
                add(what, how, n, float(t), [x[0] for x in v], [x[1] for x in v])
    elif kind in ("accuracy", "gain", "made-up accuracy"):
        what, bounds = ("gain", (-1, 1)) if kind == "gain" else ("accuracy", (0, 1))
        if kind == "made-up accuracy":
            means, sizes = args
            draw, truth = lambda m, n: rng.beta(0.6 * m, 0.6 * (1 - m), (CHUNK, n)), np.mean(means)
        else:
            means, sizes, truth = args, [len(c) for c in args], np.mean([c.mean() for c in args])
            draw = lambda c, n: c[rng.integers(0, n, (CHUNK, n))]  # noqa: E731
        ws, got = [I.weights(n, REPS, i) for i, n in enumerate(sizes)], {}
        for _ in range(SIMS // CHUNK):
            s = [draw(m, n) for m, n in zip(means, sizes)]
            for how in ("percentile", "wider", "t", "plus two"):
                got.setdefault(how, []).append(I.balanced_interval(s, how, ws, bounds=bounds))
        for how, v in got.items():
            add(what, how, sum(sizes), truth, [x[0] for x in v], [x[1] for x in v])
    elif kind == "shape":
        law, got = args, {}
        for _ in range(SIMS // CHUNK):
            x = rng.weibull(0.8, (CHUNK, 15)) if law == "Weibull" else np.exp(1.5 * rng.standard_normal((CHUNK, 15)))
            b = I.weibull_shape(x[:, rng.integers(0, 15, (REPS // 2, 15))])
            got.setdefault("percentile", []).append(np.quantile(b, [0.05, 0.95], axis=-1))
            got.setdefault("exact", []).append(I.shape_interval(x))
        truth = 0.8 if law == "Weibull" else float(I.weibull_shape(np.exp(1.5 * np.random.default_rng(9).standard_normal(1_000_000))))
        for how, v in got.items():
            add("Weibull shape", how, 15, truth, [x[0] for x in v], [x[1] for x in v])
    else:  # percentiles of a warning: none for some bearings, log-normal for the rest
        miss, q = args
        big = np.exp(1.2 * np.random.default_rng(9).standard_normal(2_000_000)) * (np.random.default_rng(8).random(2_000_000) >= miss)
        truth, got = float(np.quantile(big, q)), {}
        for _ in range(SIMS // CHUNK):
            x = np.exp(1.2 * rng.standard_normal((CHUNK, 15))) * (rng.random((CHUNK, 15)) >= miss)
            pick = rng.integers(0, 15, (REPS // 2, 15))
            b = np.quantile(x[:, pick], q, axis=-1)
            got.setdefault("percentile", []).append(np.quantile(b, [0.05, 0.95], axis=-1))
            got.setdefault("exact", []).append(I.percentile_interval(x, q))
        for how, v in got.items():
            add(f"P{100 * q:.0f} of warning", how, 15, truth, [x[0] for x in v], [x[1] for x in v])
    return rows


def main():
    d = pd.read_csv("reports/tables/diagnosis_by_bearing.csv")
    keep = ["Boosting, shape", "Boosting, lines + shape", "Rule, strongest band", "Rule, 2-5.5 kHz"]
    acc = {f"{e} | {m}": [c.to_numpy(float) for _, c in g.groupby(["fault", "bearing"]).right.mean().groupby("fault")] for (e, m), g in d[d.model.isin(keep)].groupby(["experiment", "model"])}
    h = pd.read_csv("reports/tables/healthy_reference_by_bearing.csv").groupby(["experiment", "model", "fault", "bearing"]).right.mean().unstack(0)
    gains = {f"{g}: {m} gains from a healthy reference": [c.to_numpy() for _, c in (h[f"{g}|with"] - h[f"{g}|without"]).loc[m].dropna().groupby("fault")] for g in ("machined", "real") for m in h.index.levels[0]}
    jobs = [("observed cost", k, v) for k, v in populations().items()] + [("made-up cost", f"made up: spread {a}, missed {b}, early {c}", (a, b, c)) for a, b, c in MADE_UP]
    jobs += [("accuracy", k, v) for k, v in acc.items() if min(map(len, v)) > 1] + [("gain", k, v) for k, v in gains.items() if min(map(len, v)) > 1]
    jobs += [("made-up accuracy", f"made up: accuracy {m}, bearings {n}", (m, n)) for m, n in MADE_UP_ACCURACY] + [("shape", f"made up: {k} lives", k) for k in ("Weibull", "log-normal")]
    jobs += [("warning", f"made up: warninging, {m:.0%} missed", (m, q)) for m in (0.0, 0.07) for q in (0.1, 0.25, 0.5, 0.75, 0.9)]
    with ProcessPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 8) as ex:
        t = pd.DataFrame([r for rows in ex.map(study, jobs) for r in rows])
    t.to_csv("reports/tables/interval_coverage.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 250, "display.max_rows", 500, "display.max_colwidth", 70)
    t["kind"] = np.where(t.population.str.startswith("made up"), "made up", "observed")
    print(t.groupby(["what", "kind", "method"]).agg(cases=("coverage", "size"), mean=("coverage", "mean"), lowest=("coverage", "min"), highest=("coverage", "max"), width=("median_width", "median")).round(3).to_string())
    c = t[t.what.isin(["cost", "change"])]
    print(c.pivot_table(index=["what", "population", "n"], columns="method", values="coverage").round(2).to_string())


if __name__ == "__main__":
    main()
