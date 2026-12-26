"""Phase 5, second half. Writes reports/tables/second_look.csv, two_levels.csv, repair_threshold.csv, threshold_choice.csv, failure_limit.csv and luck.csv.

Rules, set before looking at results. Alarms keep the Phase 2 setting (one false alarm per 1,000 healthy recordings), with limits learned without the bearing.
- Second look: costs 0.1 of a planned change, repeated hourly while the alarm is on (daily on IMS, whose tests last weeks). Tried as a perfect check, and as one that
  finds 80% of real damage and condemns 10% of healthy bearings. The change still takes 15 minutes.
- Two levels: getting ready takes 60 minutes and the change itself 15. RMS starts the preparation (0.05 each time), RMS and fault line together make the call.
- Repair threshold and interval together: change when RMS passes L times its baseline, looked at every T, no reaction time, an inspection costs 0.01.
- Failure limit: at most 10, 20 or 30% of bearings may fail in service.
"""
import numpy as np
import pandas as pd
from scipy.stats import beta

import decide as P
import finish_detection as N
from bvib import decision as C
from bvib import detect as D

T = P.T
LEAD, LOOK, PREP, SLOW = 0.25, 0.1, 0.05, 1.0
R = (2, 3, 5, 10, 20, 50)
LEVELS = np.array([1.2, 1.35, 1.5, 1.75, 2, 2.5, 3, 4, 5, 6, 8])


def cost(o, r, unit):
    o = np.atleast_2d(o)
    return (o[:, 0] + r * o[:, 1] + unit * o[:, 3]).sum() / o[:, 2].sum()


def band(o, base, r, unit, seed=0):
    pick = np.random.default_rng(seed).integers(0, len(o), (4000, len(o)))
    c = lambda v, u: (v[:, 0] + r * v[:, 1] + u * v[:, 3])[pick].sum(1) / v[:, 2][pick].sum(1)  # noqa: E731
    with np.errstate(divide="ignore"):  # a draw of IMS bearings with no failure costs nothing to run to failure
        return np.percentile(c(o, unit) / c(base, 0), [5, 95])


def main():
    lives = P.alarms(0.001)
    pd.set_option("display.width", 220)
    rows, levels, rng = [], [], np.random.default_rng(1)
    lucky = []
    for rig in ("XJTU", "IMS"):
        v = {k: [b for g, b in x if g == rig] for k, x in lives.items()}
        base = np.array([[0, int(b.failed), b.hours[-1], 0] for b in v["RMS alarm"]])
        again = 1 if rig == "XJTU" else 24
        cases = {}
        for k, x in v.items():
            cases[k, "change at once"] = np.array([C.outcome(b, LEAD) for b in x])
            cases[k, "perfect check"] = np.array([C.second_look(b, LEAD, again) for b in x])
            cases[k, "80%/10% check"] = np.array([C.second_look(b, LEAD, again, 0.8, 0.1) for b in x])
        for (k, how), o in cases.items():
            unit = 0 if how == "change at once" else LOOK
            for r in R:
                b0 = cost(base, r, 0)
                lo, hi = band(o, base, r, unit)
                row = {"rig": rig, "alarm": k, "then": how, "ratio": r, "cost_vs_failure": cost(o, r, unit) / b0, "lo": lo, "hi": hi, "changes": o[:, 0].sum(), "failures": o[:, 1].sum(),
                       "looks": o[:, 3].sum() if unit else 0, "life_used": o[:, 2].sum() / base[:, 2].sum()}
                if unit:  # the price of a look at which it stops paying
                    once = cases[k, "change at once"]
                    row["break_even_look"] = (cost(once, r, 0) * o[:, 2].sum() - (o[:, 0] + r * o[:, 1]).sum()) / o[:, 3].sum()
                rows.append(row)
        two = {"RMS alone, 60 min": np.array([C.outcome(b, SLOW) for b in v["RMS alarm"]]),
               "Both, 60 min": np.array([C.outcome(b, SLOW) for b in v["Confirmed alarm"]]),
               "Caution on RMS, act on both": np.array([C.two_levels(b, a.alarm, SLOW, LEAD) for a, b in zip(v["RMS alarm"], v["Confirmed alarm"])]),
               "Both, 15 min (always ready)": np.array([C.outcome(b, LEAD) for b in v["Confirmed alarm"]])}
        for k, o in two.items():
            for r in R:
                lo, hi = band(o, base, r, PREP)
                levels.append({"rig": rig, "policy": k, "ratio": r, "cost_vs_failure": cost(o, r, PREP) / cost(base, r, 0), "lo": lo, "hi": hi, "changes": o[:, 0].sum(), "failures": o[:, 1].sum(), "preparations": o[:, 3].sum()})
        if rig == "XJTU":
            for k in v:
                for r in (3, 5, 10):
                    for n in (10, 30, 100):
                        lucky.append({"alarm": k, "ratio": r, "bearings": n, "beats_failure": C.luck(cases[k, "change at once"], base, r, n, rng)})
    pd.DataFrame(rows).to_csv(T / "second_look.csv", index=False, float_format="%.4g")
    pd.DataFrame(levels).to_csv(T / "two_levels.csv", index=False, float_format="%.4g")
    pd.DataFrame(lucky).to_csv(T / "luck.csv", index=False, float_format="%.4g")
    s = pd.DataFrame(rows)
    print(s.pivot_table(index=["rig", "alarm", "then"], columns="ratio", values="cost_vs_failure").round(2).to_string())
    print(s[s.ratio == 10].round(2).to_string())
    s = pd.DataFrame(levels)
    print(s.pivot_table(index=["rig", "policy"], columns="ratio", values="cost_vs_failure").round(2).to_string())
    print(s[s.ratio == 10].round(2).to_string())
    print(pd.DataFrame(lucky).pivot(index=["alarm", "ratio"], columns="bearings", values="beats_failure").round(2).to_string())

    # Threshold and interval together, on the XJTU-SY records and in theory
    xj, _ = N.setup()
    ratio = [np.exp(D.smooth(r.dev[..., 0])) for r in xj]
    life = np.array([r.hours[-1] for r in xj])
    grid = np.array([[[C.outcome(C.Life(r.name, r.hours, (y > L) & (np.arange(len(y)) >= r.n0), True, r.onset), 0, e) for r, y in zip(xj, ratio)] for e in P.EVERY] for L in LEVELS])
    d = C.DelayTime(C.fit_weibull(np.array([r.hours[r.onset] for r in xj])), C.fit_weibull(np.array([r.hours[-1] - r.hours[r.onset] for r in xj])))
    top = np.array([np.log(y[-1]) for y in ratio])                      # log growth at failure
    curve, best = [], []
    for r in (3, 10, 50):
        c = (grid[..., 0] + r * grid[..., 1] + P.CI * grid[..., 3]).sum(-1) / grid[..., 2].sum(-1) / (r * len(xj) / life.sum())
        th = np.array([[C.threshold_cost(d, np.log(L) / top, e, P.CI, 1, r) for e in P.EVERY] for L in LEVELS])
        t = th[..., 0] / d.cost(np.inf, P.CI, 1, r)
        settings = {(L, e): grid[i, j] for i, L in enumerate(LEVELS) for j, e in enumerate(P.EVERY)}
        cc, hh, o, chosen, _ = P.held_out(settings, r)
        for name, z in (("replay", c), ("theory", t)):
            i, j = np.unravel_index(z.argmin(), z.shape)
            near = np.argwhere(z <= 1.1 * z.min())
            best.append({"ratio": r, "case": name, "best_level": LEVELS[i], "best_every_min": 60 * P.EVERY[j], "cost_vs_failure": z[i, j], "levels_within_10pct": f"{LEVELS[near[:, 0].min()]:g}-{LEVELS[near[:, 0].max()]:g}",
                         "minutes_within_10pct": f"{60 * P.EVERY[near[:, 1].min()]:.0f}-{60 * P.EVERY[near[:, 1].max()]:.0f}", "held_out_cost": cc.sum() / hh.sum() / (r * len(xj) / life.sum()) if name == "replay" else np.nan,
                         "held_out_choices": "; ".join(sorted({f"{a:g}x/{60 * b:.0f}min" for a, b in chosen})) if name == "replay" else ""})
            curve += [{"ratio": r, "case": name, "level": L, "every_min": 60 * e, "cost_vs_failure": z[a, b], "failures_pct": 100 * (grid[a, b, :, 1].mean() if name == "replay" else th[a, b, 1])}
                      for a, L in enumerate(LEVELS) for b, e in enumerate(P.EVERY)]
    q = pd.DataFrame(curve)
    q.to_csv(T / "repair_threshold.csv", index=False, float_format="%.4g")
    pd.DataFrame(best).to_csv(T / "threshold_choice.csv", index=False, float_format="%.4g")
    print(pd.DataFrame(best).round(3).to_string())
    for name in ("replay", "theory"):
        print(name, q[(q.ratio == 10) & (q.case == name)].pivot(index="level", columns="every_min", values="cost_vs_failure").round(2).to_string(), sep="\n")

    # The longest interval that keeps failures under a limit
    xl = [b for g, b in lives["RMS alarm"] if g == "XJTU"], [b for g, b in lives["Confirmed alarm"] if g == "XJTU"]
    perfect = [C.Life(x.name, x.hours, np.arange(len(x.hours)) >= x.onset, True, x.onset) for x in xl[0]]
    dense = np.arange(2, 601, 2) / 60
    chance = {"theory, perfect inspection": np.array([d.failure(e) for e in dense])}
    for k, w in (("replay, perfect inspection", perfect), ("replay, RMS alarm", xl[0]), ("replay, both", xl[1])):
        chance[k] = np.array([np.mean([C.outcome(b, 0, e)[1] for b in w]) for e in dense])
    out = []
    for k, c in chance.items():
        for lim in (0.1, 0.2, 0.3):
            ok = np.minimum.accumulate(c <= lim)
            out.append({"case": k, "limit": lim, "longest_every_min": 60 * dense[ok][-1] if ok.any() else np.nan, "failures_at_10_min": c[4]})
    pd.DataFrame(out).to_csv(T / "failure_limit.csv", index=False, float_format="%.4g")
    print(pd.DataFrame(out).round(3).to_string())
    print("failures in 15, 90% interval:", {k: (round(beta.ppf(.05, k, 16 - k), 2), round(beta.ppf(.95, k + 1, 15 - k), 2)) for k in (1, 2, 3, 4)}, "| clean bearings needed to show under 10%:", int(np.ceil(np.log(.1) / np.log(.9))))


if __name__ == "__main__":
    main()
