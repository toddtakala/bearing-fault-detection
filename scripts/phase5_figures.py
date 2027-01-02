"""Phase 5 figures: cost against the price of a failure, and against the time between inspections.
Then what a check, or a second alarm level, does to the cost. BVIB_THEME and BVIB_FIG_DIR as before."""
import numpy as np
import pandas as pd

from bvib import intervals as I
from phase0_figures import BLUE, DARK, GRID, MUTED, ORANGE, OUT, SURFACE, plt

AQUA = "#00a888" if DARK else "#00b894"
p = pd.read_csv("reports/tables/policy_cost.csv").query("lead_min == 15")
each = pd.read_csv("reports/tables/alarm_variants_by_bearing.csv").query("detector == 'Median of 5 (Phase 2)' and rig == 'XJTU'")


def band(level, ratios):
    """90% interval of the cost at each price of a failure, by the method docs/intervals.md chose, as shares of running to failure."""
    g, w = each[each.level == level], I.weights(15, 20000)
    return np.array([np.array(I.cost_interval(np.stack([g.changes + r * g.failures, g.hours_run, np.ones(len(g)), g.life_h], -1), "misses", w, price=r)) / r for r in ratios]).T


fig, (a, b) = plt.subplots(1, 2, figsize=(8.5, 5.6), sharey=True)
for name, color, mark, label in (("Change at a fixed age", AQUA, "D", "Change at one age for all loads"), ("RMS alarm, Phase 2 setting", BLUE, "o", "RMS alarm"),
                                 ("Confirmed alarm, Phase 2 setting", ORANGE, "s", "RMS and fault line")):
    g = p[p.policy == name].sort_values("ratio")
    if name != "Change at a fixed age":
        lo, hi = band("caution" if name.startswith("RMS") else "alarm", g.ratio)
        a.fill_between(g.ratio, 100 * lo, 100 * hi, color=color, alpha=0.13, lw=0)
        print(name, {float(r): (round(100 * x), round(100 * y)) for r, x, y in zip(g.ratio, lo, hi)})
    a.plot(g.ratio, 100 * g.cost_vs_failure, color=color, lw=1.8, marker=mark, ms=5.5, mec=SURFACE, mew=0.8, label=label)
a.set_xscale("log")
a.set_xticks([1.5, 3, 5, 10, 20, 50, 100], ["1.5", "3", "5", "10", "20", "50", "100"])
a.set_xlabel("cost of a failure, in planned changes")
a.set_title("Which policy, by the price of a failure", fontsize=9.5)
c = pd.read_csv("reports/tables/inspection_interval.csv").query("ratio == 10")
for name, color, mark, label in (("theory, perfect inspection", MUTED, "", "Theory, perfect inspection"), ("simulation, RMS alarm errors", AQUA, "D", "Theory with the RMS alarm's errors"),
                                 ("replay, RMS alarm", BLUE, "o", "Replay on real records")):
    g = c[c.case == name].sort_values("every_min")
    b.plot(g.every_min, 100 * g.cost_vs_failure, color=color, lw=1.8, marker=mark, ms=5.5, mec=SURFACE, mew=0.8, ls="--" if not mark else "-", label=label)
b.set_xscale("log")
b.set_xticks([2, 5, 10, 30, 60, 180, 600], ["2 min", "5", "10", "30", "1 h", "3 h", "10 h"])
b.set_xlabel("time between inspection rounds, failure costs 10")
b.set_title("How often to look", fontsize=9.5)
for ax in (a, b):
    ax.axhline(100, color=MUTED, lw=1)
    ax.minorticks_off()
    ax.set_ylim(0, 300)
    ax.set_yticks([0, 50, 100, 150, 200, 250, 300], ["0", "50%", "100%", "150%", "200%", "250%", "300%"])
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=1)
a.set_ylabel("cost, run to failure = 100%", color=MUTED)
fig.tight_layout()
fig.savefig(OUT / "50_policy_cost.png", dpi=150)

s, t = pd.read_csv("reports/tables/second_look.csv").query("ratio == 10"), pd.read_csv("reports/tables/two_levels.csv").query("ratio == 10")
fig, axes = plt.subplots(1, 2, figsize=(8.5, 4.6), sharey=True, sharex=True)
for ax, rig, title in zip(axes, ("XJTU", "IMS"), ("XJTU-SY, 15 bearings", "IMS, 12 bearings, limits from XJTU-SY")):
    rows = [(f"{k}, {w}", s[(s.rig == rig) & (s.alarm == a) & (s.then == how)].iloc[0], c, m) for a, k, c, m in (("RMS alarm", "RMS", BLUE, "o"), ("Confirmed alarm", "RMS and fault line", ORANGE, "s"))
            for how, w in (("change at once", "change at once"), ("80%/10% check", "imperfect check"), ("perfect check", "perfect check"))]
    rows += [(k, t[(t.rig == rig) & (t.policy == p)].iloc[0], AQUA, "D") for p, k in (("Both, 60 min", "Slow repair: both alarms"), ("Caution on RMS, act on both", "Slow repair: caution, then both"))]
    ys = [9, 8, 7, 5.5, 4.5, 3.5, 2, 1]
    for y, (_, r, c, m) in zip(ys, rows, strict=True):
        ax.plot([100 * r.lo, 100 * r.hi], [y, y], color=c, lw=2, alpha=0.5, solid_capstyle="round")
        ax.plot(100 * r.cost_vs_failure, y, m, color=c, ms=7.5, mec=SURFACE, mew=1)
        ax.text(100 * r.cost_vs_failure, y + 0.27, f"{100 * r.cost_vs_failure:.0f}%", ha="center", va="bottom", fontsize=8, color=MUTED)
    ax.set_yticks(ys, [k for k, *_ in rows])
    ax.axvline(100, color=MUTED, lw=1)
    ax.set_xlim(0, 150)
    ax.set_ylim(0.4, 9.9)
    ax.set_xticks([0, 50, 100, 150], ["0", "50%", "100%", "150%"])
    ax.set_title(title, fontsize=9.5)
    ax.grid(axis="x", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    ax.set_xlabel("cost, run to failure = 100% (bars: plain bootstrap)", fontsize=8.5)
fig.tight_layout()
fig.savefig(OUT / "51_check_before_change.png", dpi=150)
