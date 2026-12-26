"""Phase 5, first pass: what each maintenance policy costs on the real records, and what delay-time theory says.

Alarms use limits learned without the bearing. The policy's own setting (alarm target, inspection interval, change age) is also chosen
without it: the cheapest on the other 14. Writes reports/tables/policy_cost.csv, policy_choice.csv, delay_time.csv and inspection_interval.csv.
"""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

import finish_detection as N
from bvib import decision as C
from bvib import detect as D
from bvib import io

T = io.ROOT / "reports/tables"
RATIOS = np.array([1.5, 2, 3, 5, 7, 10, 15, 20, 30, 50, 100])
LEADS = np.array([0, 15, 60]) / 60
EVERY = np.array([2, 5, 10, 15, 20, 30, 45, 60, 90, 120, 180, 300, 600]) / 60
CI = 0.01  # an inspection round, as a share of a planned change
NEVER = "Run to failure"


def alarms(target):
    """Every bearing with the RMS alarm and the confirmed alarm, at one false-alarm target. IMS uses limits from all of XJTU-SY."""
    D.TARGET = target
    xj, ims = N.setup()
    out = {"RMS alarm": [], "Confirmed alarm": []}
    for r in xj + ims:
        (a, la), (b, lb) = N.limits("RMS", xj, r), N.limits(N.LINE, xj, r)
        for k, on in (("RMS alarm", a > la), ("Confirmed alarm", (a > la) & (b > lb))):
            on = on.copy()
            on[:r.n0] = False
            out[k].append((r.rig, C.Life(r.name, r.hours, on, bool(r.fault), r.onset)))
    return out


def options(lives, lead):
    """{policy: {setting: outcomes, one row per bearing}}"""
    any_ = next(iter(lives.values()))["RMS alarm"]
    opt = {NEVER: {0: np.array([[0, int(b.failed), b.hours[-1], 0] for b in any_])},
           "Change at a fixed age": {a: np.array([C.age_change(b, a) for b in any_]) for a in np.geomspace(0.3, 45, 40)} | {np.inf: np.array([[0, int(b.failed), b.hours[-1], 0] for b in any_])}}
    for k in ("RMS alarm", "Confirmed alarm"):
        opt[k + ", watched all the time"] = {t: np.array([C.outcome(b, lead) for b in v[k]]) for t, v in lives.items()}
        opt[k + ", Phase 2 setting"] = {0.001: opt[k + ", watched all the time"][0.001]}  # one false alarm per 1,000, fixed before any cost was seen
        opt[k + ", inspection rounds"] = {(t, e): np.array([C.outcome(b, lead, e) for b in v[k]]) for t, v in lives.items() for e in EVERY}
    return opt


def held_out(settings, r):
    """Outcomes with each bearing's setting chosen on the others, the settings chosen, and the inspection cost included."""
    keys, cube = list(settings), np.stack(list(settings.values()))  # settings x bearings x 4
    cost, hours = cube[..., 0] + r * cube[..., 1] + CI * cube[..., 3], cube[..., 2]
    rest = (cost.sum(1, keepdims=True) - cost) / (hours.sum(1, keepdims=True) - hours)
    pick = rest.argmin(0)
    b = np.arange(cube.shape[1])
    return cost[pick, b], hours[pick, b], cube[pick, b], [keys[i] for i in pick], keys[(cost.sum(1) / hours.sum(1)).argmin()]


def show(s):
    """A setting in words: false-alarm target per 1,000 recordings and minutes between rounds, or hours of age."""
    return f"{1000 * s[0]:g} per 1,000, every {60 * s[1]:g} min" if isinstance(s, tuple) else f"{s:.3g}"


def split(lives, rig):
    return {t: {k: [b for g, b in v if g == rig] for k, v in x.items()} for t, x in lives.items()}


def main():
    with ProcessPoolExecutor(6) as ex:
        lives = dict(zip(N.TARGETS, ex.map(alarms, N.TARGETS)))
    xj, im = split(lives, "XJTU"), split(lives, "IMS")
    rng = np.random.default_rng(0)
    n = len(xj[N.TARGETS[0]]["RMS alarm"])
    pick = rng.integers(0, n, (4000, n))
    rows, choice = [], []
    for lead in LEADS:
        opt, opt_ims = options(xj, lead), options(im, lead)
        for r in RATIOS:
            base = opt[NEVER][0]
            bc, bh = r * base[:, 1], base[:, 2]
            ibase = C.rate(opt_ims[NEVER][0], r)
            for k, s in opt.items():
                c, h, o, chosen, final = held_out(s, r)
                rel = (c[pick].sum(1) / h[pick].sum(1)) / (bc[pick].sum(1) / bh[pick].sum(1))
                rows.append({"lead_min": round(60 * lead), "ratio": r, "policy": k, "cost_vs_failure": c.sum() / h.sum() / (bc.sum() / bh.sum()), "lo": np.percentile(rel, 5), "hi": np.percentile(rel, 95),
                             "failures": o[:, 1].sum(), "changes": o[:, 0].sum(), "life_used": h.sum() / bh.sum(), "ims_cost": C.rate(opt_ims[k][final], r, CI) / ibase,
                             "ims_failures": opt_ims[k][final][:, 1].sum(), "ims_changes": opt_ims[k][final][:, 0].sum()})
                choice.append({"lead_min": round(60 * lead), "ratio": r, "policy": k, "on_all": show(final), "held_out": "; ".join(sorted({show(x) for x in chosen}))})
    p = pd.DataFrame(rows)
    p.to_csv(T / "policy_cost.csv", index=False, float_format="%.4g")
    pd.DataFrame(choice).to_csv(T / "policy_choice.csv", index=False)
    pd.set_option("display.width", 250)
    q = p[p.lead_min == 15]
    print(q.pivot(index="policy", columns="ratio", values="cost_vs_failure").round(2).to_string())
    print(q[q.ratio.isin([3, 10, 50])].round(2).to_string())
    print(p[p.ratio == 10].pivot(index="policy", columns="lead_min", values="cost_vs_failure").round(2).to_string())
    ch = pd.DataFrame(choice)
    print(ch[(ch.lead_min == 15) & ch.ratio.isin([3, 10, 50]) & (ch.policy != NEVER)].to_string())

    # Delay-time theory on the same bearings: time to the start of damage, and from there to failure
    b = xj[0.001]["RMS alarm"]
    X, Y = np.array([v.hours[v.onset] for v in b]), np.array([v.hours[-1] - v.hours[v.onset] for v in b])
    life = X + Y
    fx, fy, fl = map(C.fit_weibull, (X, Y, life))
    d = C.DelayTime(fx, fy)
    print("Weibull shape, scale: X", np.round([fx.args[0], fx.kwds["scale"]], 2), "Y", np.round([fy.args[0], fy.kwds["scale"]], 2), "life", np.round([fl.args[0], fl.kwds["scale"]], 2),
          "| rank correlation of X and Y", spearmanr(X, Y))
    boot = [C.fit_weibull(life[i]).args[0] for i in pick[:400]]
    print("life shape 90%", np.percentile(boot, [5, 95]).round(2))
    out, errs = [], {}
    for k in ("RMS alarm", "Confirmed alarm"):
        v = xj[0.001][k]
        det = np.mean([x.alarm[x.onset:].mean() for x in v])
        w = [(x.alarm[10:x.onset].sum(), max(0, x.onset - 10)) for x in v]
        errs[k] = (det, sum(a for a, _ in w) / sum(m for _, m in w))
    print("measured chance of finding a fault per look, and of a false call per look:", errs)
    curve = []
    for r in (3, 10, 50):
        exact = np.array([d.cost(e, CI, 1, r) for e in EVERY])
        sims = {"theory, perfect inspection": exact,
                "simulation, perfect inspection": np.array([C.simulate(d, e, CI, 1, r, np.random.default_rng(1), 60000) for e in EVERY])}
        for k, (det, fa) in errs.items():
            sims[f"simulation, {k} errors"] = np.array([C.simulate(d, e, CI, 1, r, np.random.default_rng(1), 60000, det, fa) for e in EVERY])
            sims[f"replay, {k}"] = np.array([C.rate([C.outcome(x, 0, e) for x in xj[0.001][k]], r, CI) for e in EVERY])
        perfect = [C.Life(x.name, x.hours, np.arange(len(x.hours)) >= x.onset, True, x.onset) for x in b]
        sims["replay, perfect inspection"] = np.array([C.rate([C.outcome(x, 0, e) for x in perfect], r, CI) for e in EVERY])
        for k, c in sims.items():
            j = c.argmin()
            ref = d.cost(np.inf, CI, 1, r) if "replay" not in k else r * len(b) / life.sum()
            out.append({"ratio": r, "case": k, "best_every_min": 60 * EVERY[j], "cost_vs_failure": c[j] / ref, "within_5pct": f"{60 * EVERY[c <= 1.05 * c[j]].min():.0f}-{60 * EVERY[c <= 1.05 * c[j]].max():.0f}"})
            curve += [{"ratio": r, "case": k, "every_min": 60 * e, "cost_vs_failure": v / ref} for e, v in zip(EVERY, c)]
    pd.DataFrame(out).to_csv(T / "delay_time.csv", index=False, float_format="%.4g")
    pd.DataFrame(curve).to_csv(T / "inspection_interval.csv", index=False, float_format="%.4g")
    print(pd.DataFrame(out).round(3).to_string())


if __name__ == "__main__":
    main()
