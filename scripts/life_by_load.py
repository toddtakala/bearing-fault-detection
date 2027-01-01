"""Do bearings wear out with age? One Weibull shape for the XJTU-SY lives, pooled and with each load keeping its own scale, and what changing at a
fixed age costs when the age is set load by load. FEMTO's lives, also run at three loads, are a second look.

Then the same with Bayes, each rig informed by the other two and by published shapes, and a simulation of what a change age could save at best.

Reads the lives in reports/tables/onset_rules.csv, femto_alarms.csv and ferrara_alarms.csv. Writes life_by_load.csv, life_by_load_cost.csv,
life_by_load_bayes.csv, life_by_load_worth.csv and figure 52_weibull_lives.png (BVIB_THEME and BVIB_FIG_DIR as in phase0_figures.py).
"""
import numpy as np
import pandas as pd
from matplotlib.ticker import NullLocator
from scipy.special import gamma

from bvib import bayes as B
from bvib import decision as C
from bvib import intervals as I
from phase0_figures import BLUE, GRID, INK, ORANGE, OUT, plt
from phase2_figures import AQUA

T = "reports/tables/"
LOADS = {"1": "2,100 rpm, 12 kN", "2": "2,250 rpm, 11 kN", "3": "2,400 rpm, 10 kN"}
AGES = [*np.geomspace(0.3, 45, 40), np.inf]                                    # the ages scripts/decide.py chooses from
FINE = np.append(np.geomspace(0.1, 150, 160), 1e9)
# Published: 10/9 for ball and 9/8 for roller bearings, and 1.6 on one large group of roller bearings (ASM Handbook, volume 19, after Lundberg and Palmgren)
PUBLISHED = B.Prior(1.1, 0.35, 0.3)
PRIORS = {"published shapes": PUBLISHED, "published shapes, rigs closer": B.Prior(1.1, 0.35, 0.1), "vague": B.Prior(1.3, 1.0, 1.0)}


def xjtu():
    d = pd.read_csv(T + "onset_rules.csv").query("rig == 'XJTU'")
    return [g.life_h.to_numpy() for _, g in d.groupby(d.bearing.str[0])]


def femto():
    d = pd.read_csv(T + "femto_alarms.csv").drop_duplicates("bearing")
    return [g.life_h.to_numpy() for _, g in d.groupby(d.bearing.str.extract(r"(\d)_")[0])]


def ferrara():
    """E1 to E3 ran at 4 kN, and E4, E5 and E6 at 3, 4.7 and 5 kN (Arpa and others, table 1)."""
    d = pd.read_csv(T + "ferrara_alarms.csv").drop_duplicates("bearing").set_index("bearing").life_h
    return [d[["E1", "E2", "E3"]].to_numpy(), *(d[[b]].to_numpy() for b in ("E4", "E5", "E6"))]


def shapes(rig, groups):
    rows = []
    for name, g in (("pooled", [np.concatenate(groups)]), ("each load its own scale", groups)):
        lo, hi = I.shape_interval(*g)
        rows.append({"rig": rig, "fit": name, "bearings": sum(map(len, g)), "shape": I.weibull_shape(*g), "lo": lo, "hi": hi, "centered": I.shape_centered(*g)})
    k = rows[1]["centered"]
    size = [(v**k).mean()**(1 / k) for v in groups]
    rng = np.random.default_rng(0)
    rows[1]["pooled_would_read"] = np.median(I.weibull_shape(np.concatenate([s * rng.weibull(k, (20000, len(v))) for s, v in zip(size, groups)], -1)))
    rows[1]["chance_same_scale"] = I.groups_differ(groups)[1]
    rows[1]["chance_same_shape"] = I.groups_differ(groups, "shape")[1]
    rows[1]["longest_over_shortest_scale"] = max(size) / min(size)
    return rows


def spend(age, life, r):
    return (1.0, age) if age < life else (r, life)


def costs(rigs, which, hows=None, ratios=(2, 3, 5, 10, 20, 50)):
    """Cost against running to failure, each bearing's age set without it: by load, and over the rig counting hours and counting loads equally."""
    groups, rows = rigs[which], []
    full, count = np.array([g.sum() for g in groups]), np.array([len(g) for g in groups])
    hows = hows or ("any load, cheapest age", "own load, cheapest age", "own load, Weibull age", "own load, Bayes, this rig", "own load, Bayes, all rigs")
    got = {(r, how): np.zeros((len(groups), 2)) for r in ratios for how in hows}
    for j, g in enumerate(groups):
        for i, life in enumerate(g):
            rest = [np.delete(v, i) if k == j else v for k, v in enumerate(groups)]
            for how in hows:
                if "Bayes" in how:
                    p = B.alone(rest) if how.endswith("this rig") else B.together([rest if k == which else v for k, v in enumerate(rigs)], which, PUBLISHED)
                for r in ratios:
                    if "Bayes" in how:
                        age = B.best_age(rest[j], p, r, FINE)
                    elif "Weibull" in how:
                        k = I.weibull_shape(*rest)
                        age = C.best_age(k, (rest[j]**k).mean()**(1 / k), r)
                    else:
                        pool = rest[j] if how.startswith("own") else np.concatenate(rest)
                        age = min(AGES, key=lambda a: np.divide(*np.sum([spend(a, v, r) for v in pool], 0)))
                    got[r, how][j] += spend(age, life, r)
    for (r, how), v in got.items():
        each = (v[:, 0] / v[:, 1]) / (count * r / full)
        rows.append({"ratio": r, "age": how, **{f"load {n + 1}": e for n, e in enumerate(each)}, "all hours": v[:, 0].sum() / v[:, 1].sum() / (count.sum() * r / full.sum()), "loads equal": each.mean()})
    return pd.DataFrame(rows)


def bayes(rigs, names):
    """Chance of each shape, and of wear-out (a shape above 1), on each rig's own lives and informed by the others."""
    rows = []
    for w, name in enumerate(names):
        fits = {("own lives", "flat"): B.alone(rigs[w])}
        fits |= {("all three rigs", k): B.together(rigs, w, v) for k, v in PRIORS.items()}
        if name != "FEMTO":                                                    # some FEMTO runs may have been stopped early
            fits["without FEMTO", "published shapes"] = B.together([v for v, n in zip(rigs, names) if n != "FEMTO"], [n for n in names if n != "FEMTO"].index(name), PUBLISHED)
        for (data, prior), p in fits.items():
            lo, mid, hi = B.quantile(p, [0.05, 0.5, 0.95])
            rows.append({"rig": name, "lives used": data, "prior": prior, "shape": mid, "lo": lo, "hi": hi, "chance_of_wear_out": p[B.K > 1].sum()})
    return pd.DataFrame(rows)


def long_run(age, shape, r):
    """Cost of changing at `age` (scale 1) against running to failure, for bearings whose shape is known."""
    t = np.linspace(0, min(age, 12), 1500)
    S = np.exp(-t**shape)
    return (1 + (r - 1) * (1 - S[-1])) / np.trapezoid(S, t) / (r / gamma(1 + 1 / shape))


def worth(shape, reps=500):
    """If the truth were `shape` at every load: what the right age costs, and what an age fitted to n bearings at each of three loads costs."""
    rng, rows = np.random.default_rng(1), []
    for n in (5, 10, 20, 50):
        g = rng.weibull(shape, (reps, 3, n))
        k = I.weibull_shape(*(g[:, j] for j in range(3)))
        low = k / np.quantile(I.weibull_shape(*(rng.weibull(1, (20000, n)) for _ in range(3))), 0.95)
        scale = (g[:, 0]**k[:, None]).mean(1)**(1 / k)
        for r in (5, 10, 20, 50):
            c = [long_run(C.best_age(a, b, r), shape, r) for a, b in zip(k, scale)]
            rows.append({"true_shape": shape, "bearings_a_load": n, "ratio": r, "right_age": long_run(C.best_age(shape, 1, r), shape, r), "fitted_age": np.mean(c), "fitted_age_worst_tenth": np.quantile(c, 0.9),
                         "studies_showing_wear_out": (low > 1).mean()})
    return pd.DataFrame(rows)


def luck(shape, reps=200):
    """Middle 90% of the held-out cost of a fitted age on 15 made-up bearings, five at each of three loads."""
    rng = np.random.default_rng(2)
    c = [costs([[s * rng.weibull(shape, 5) for s in (2.3, 5.8, 24.4)]], 0, ("own load, Weibull age",), (10, 20))["all hours"] for _ in range(reps)]
    return np.quantile(c, [0.05, 0.5, 0.95], axis=0)


def line(f):
    return np.log(-np.log(1 - np.asarray(f)))


def figure(groups):
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 4.4), sharey=True)
    t, style = np.geomspace(0.4, 160, 50), list(zip((BLUE, ORANGE, AQUA), "osD", LOADS.values()))
    rank = lambda n: (np.arange(1, n + 1) - 0.3) / (n + 0.4)  # noqa: E731
    x, load = np.concatenate(groups), np.repeat(range(3), 5)
    o = np.argsort(x)
    k = I.weibull_shape(x)
    ax[0].plot(t, k * np.log(t / (x**k).mean()**(1 / k)), color=INK, lw=1.6)
    for j, (c, m, name) in enumerate(style):
        on = load[o] == j
        ax[0].plot(x[o][on], line(rank(15))[on], m, color=c, ms=7, label=name)
    ax[0].legend(frameon=False, loc="upper left")
    ax[0].set_title(f"All 15 on one line: shape {k:.1f}", fontsize=10.5, color=INK)
    k = I.weibull_shape(*groups)
    for (c, m, _), v in zip(style, groups):
        ax[1].plot(t, k * np.log(t / (v**k).mean()**(1 / k)), color=c, lw=1.6)
        ax[1].plot(np.sort(v), line(rank(5)), m, color=c, ms=7)
    ax[1].set_title(f"A line for each load, one shape: {k:.1f}", fontsize=10.5, color=INK)
    for a in ax:
        a.set(xscale="log", xlim=(0.5, 120), ylim=line([0.03, 0.985]), xlabel="hours to failure")
        a.set_xticks([1, 3, 10, 30, 100], ["1", "3", "10", "30", "100"])
        a.xaxis.set_minor_locator(NullLocator())
        a.grid(color=GRID, lw=0.6)
        a.set_axisbelow(True)
    f = [0.05, 0.1, 0.25, 0.5, 0.75, 0.95]
    ax[0].set_yticks(line(f), [f"{v:.0%}" for v in f])
    ax[0].set_ylabel("share failed (Weibull scale)")
    fig.tight_layout(w_pad=2)
    fig.savefig(OUT / "52_weibull_lives.png", dpi=170)


if __name__ == "__main__":
    pd.set_option("display.width", 250, "display.max_columns", 20)
    rigs, names = [xjtu(), femto(), ferrara()], ["XJTU", "FEMTO", "Ferrara"]
    b = bayes(rigs, names)
    typical = round(float(b[(b.rig == "XJTU") & (b.prior == "published shapes") & (b["lives used"] == "all three rigs")]["shape"].iloc[0]), 2)
    for name, t in (("", pd.DataFrame(shapes("XJTU", rigs[0]) + shapes("FEMTO", rigs[1]))), ("_bayes", b),
                    ("_cost", pd.concat([costs(rigs, w).assign(rig=names[w]) for w in (0, 1)])), ("_worth", worth(typical))):
        t.to_csv(f"{T}life_by_load{name}.csv", index=False, float_format="%.4g")
        print(t.round(3).to_string(), "\n")
    print("held-out cost on 15 bearings, 5%, 50% and 95% by luck, at 10 and 20:\n", luck(typical).round(2))
    figure(rigs[0])
