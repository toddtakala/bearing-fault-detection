"""Phase 4 figure: forecast hours left against the truth, for every bearing. BVIB_THEME and BVIB_FIG_DIR as before.

Both axes are linear and scaled by the time from alarm to failure, so the truth is the same straight line in every panel.
The linear axis stops at 3 times the true time, which cuts off the top of most intervals.

    python scripts/phase4_figures.py        40_life_forecasts.png, linear
    python scripts/phase4_figures.py log    40_life_forecasts_log.png: a log axis that shows the whole 90% interval
"""
import sys

import numpy as np
import pandas as pd

from phase0_figures import BLUE, GRID, MUTED, ORANGE, OUT, plt

M, TOP = "Bayesian, own rate", 3
LOG = "log" in sys.argv[1:]
LOW, HIGH = 0.01, 300
f = pd.read_parquet("data/processed/life_forecasts.parquet").query("model == @M and left > 0")
fig, axes = plt.subplots(5, 4, figsize=(8.5, 10.2), sharex=True, sharey=True)
panels = [(rig, name, g) for (rig, name), g in f.groupby(["rig", "bearing"])]
panels.sort(key=lambda p: (p[0] == "IMS", p[1]))
slots = list(axes.flat[:14]) + list(axes.flat[16:20])
for ax, (rig, name, g) in zip(slots, panels, strict=True):
    end = (g.since_alarm + g.left).iloc[0]
    x = g.since_alarm / end
    top = HIGH if LOG else 2 * TOP
    ax.fill_between(x, np.maximum(g.q5 / end, LOW / 10), np.minimum(g.q95 / end, top), color=BLUE, alpha=0.18, lw=0, label="90% interval")
    ax.plot(x, np.maximum(g.left / end, LOW / 10), color=ORANGE, lw=1.8, label="what happened")
    ax.plot(x, g.q50 / end, color=BLUE, lw=1.8, label="forecast (median)")
    if not LOG and (g.q50 / end > TOP).mean() > 0.9:
        ax.text(0.5, 1.6, "forecast is above\n3× nearly throughout", ha="center", fontsize=8, color=MUTED)
    off = np.exp(np.abs(np.log(g.q50 / g.left))).median()
    say = f"{60 * end:.0f} min" if end < 2 else f"{end:.1f} h" if end < 48 else f"{end / 24:.1f} days"
    ax.set_title(f"{'IMS' if rig == 'IMS' else 'XJTU'} {name}, {say}\ntypically off {off:.1f}×", fontsize=8.5)
    ax.set_xlim(0, 1)
    ax.set_xticks([0, 0.5, 1], ["alarm", "half", "failure"])
    if LOG:
        ax.set_yscale("log")
        ax.set_ylim(LOW, HIGH)
        ax.set_yticks([0.01, 0.1, 1, 10, 100], ["0.01×", "0.1×", "1×", "10×", "100×"])
        ax.minorticks_off()
    else:
        ax.set_ylim(0, TOP)
        ax.set_yticks(range(TOP + 1), ["0", "1×", "2×", "3×"])
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, labelsize=8)
    ax.tick_params(labelbottom=True)
for ax in axes.flat[14:16]:
    ax.axis("off")
fig.supylabel("hours left, as a multiple of the true time from alarm to failure" + (" (log scale)" if LOG else ""), color=MUTED, fontsize=9)
h, l = slots[0].get_legend_handles_labels()
fig.legend(h, l, loc="upper center", ncol=3, frameon=False, fontsize=9)
fig.tight_layout(rect=(0, 0, 1, 0.97))
fig.savefig(OUT / ("40_life_forecasts_log.png" if LOG else "40_life_forecasts.png"), dpi=150)
