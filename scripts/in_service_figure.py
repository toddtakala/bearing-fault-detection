"""Figure for docs/in-service.md and the paper: overall vibration on the wind turbines and at the pulp mill against the frozen limit
(needs service_levels.py first). BVIB_THEME and BVIB_FIG_DIR as in phase0_figures.py."""
import pandas as pd
from matplotlib.ticker import NullLocator

from phase0_figures import BLUE, GRID, INK, MUTED, OUT, SURFACE, plt

d = pd.read_csv("reports/tables/service_levels.csv")
d = d[d.alarm == "rms"]
fig, (a, b) = plt.subplots(1, 2, figsize=(10.5, 4.3), width_ratios=[1.15, 1])

t = d[d.data == "turbines"]
for m, g in t[t.stretch == "healthy"].groupby("machine"):
    a.plot(g.t / 365.25, g.times_baseline, color=MUTED, lw=0.8, alpha=0.55)
g = t[t.stretch == "first bearing"]
a.plot(g.t / 365.25, g.times_baseline, color=BLUE, lw=2.2)
a.axvline(1.15, color=INK, lw=0.9, ls="--")
a.text(1.19, 2.35, "fault reported\non turbine 5", color=INK, fontsize=9, va="center")
a.annotate("turbine 5,\nfirst bearing", (0.62, g.times_baseline.iloc[(g.t / 365.25 - 0.62).abs().argmin()]), (0.3, 1.38), fontsize=9, color=INK, arrowprops={"arrowstyle": "-", "color": MUTED, "lw": 0.8})
a.text(2.55, 1.3, "five healthy turbines", color=INK, fontsize=9, va="center")
a.set_xlim(0, 3.9)
a.set_xlabel("years of recording")
a.set_title("Wind turbines", loc="left", fontsize=10.5, color=INK)

m = d[d.data == "mill"]
order = list(range(1, 11))
for y, c in enumerate(order):
    g = m[m.machine == c]
    end, top = g[g.stretch == "before repair"].times_baseline.iloc[-1], g[g.stretch == "healthy"].times_baseline.max()
    b.plot([top, end], [y, y], color=GRID, lw=2, zorder=1)
    b.plot(top, y, marker="o", ms=7, mfc=SURFACE, mec=MUTED, mew=1.5, lw=0, zorder=2, label="highest when healthy" if y == 0 else None)
    b.plot(end, y, marker="o", ms=8, color=BLUE, lw=0, zorder=3, label="at the repair" if y == 0 else None)
b.set_yticks(range(10), [f"case {c}" for c in order])
b.invert_yaxis()
b.set_title("Pulp mill, ten bearing faults", loc="left", fontsize=10.5, color=INK)
b.legend(loc="lower right", fontsize=8.5, frameon=False, bbox_to_anchor=(1.02, -0.01))

a.set_yscale("log")
b.set_xscale("log")
a.set_ylim(0.6, 3)
b.set_xlim(0.33, 9)
a.axhline(1.75, color=INK, lw=0.9, ls=":")
b.axvline(1.75, color=INK, lw=0.9, ls=":")
a.text(0.05, 1.79, "limit, 1.75×", fontsize=8, color=MUTED, va="bottom")
b.text(1.81, 0, "limit, 1.75×", fontsize=8, color=MUTED, va="center")
a.set_yticks([0.75, 1, 1.5, 2, 3], ["0.75×", "1×", "1.5×", "2×", "3×"])
b.set_xticks([0.5, 1, 2, 4, 8], ["0.5×", "1×", "2×", "4×", "8×"])
a.yaxis.set_minor_locator(NullLocator())
b.xaxis.set_minor_locator(NullLocator())
a.set_ylabel("overall vibration, times its baseline\nat the same speed (median of five)")
b.set_xlabel("overall vibration, times its baseline (median of five)")
a.grid(axis="y", color=GRID, lw=0.6)
b.grid(axis="x", color=GRID, lw=0.6)
for x in (a, b):
    x.set_axisbelow(True)
fig.tight_layout(w_pad=2.5)
fig.savefig(OUT / "25_in_service.png", dpi=150)
print("wrote", OUT / "25_in_service.png")
