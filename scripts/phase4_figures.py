"""Phase 4 figure: forecast hours left against the truth, for every bearing. BVIB_THEME and BVIB_FIG_DIR as before.

Both axes are linear and scaled by the time from alarm to failure, so the truth is the same straight line in every panel.
"""
import numpy as np
import pandas as pd

from phase0_figures import BLUE, GRID, MUTED, ORANGE, OUT, plt

M, TOP = "Bayesian, own rate", 3
f = pd.read_parquet("data/processed/life_forecasts.parquet").query("model == @M and left > 0")
fig, axes = plt.subplots(5, 4, figsize=(8.5, 10.2), sharex=True, sharey=True)
panels = [(rig, name, g) for (rig, name), g in f.groupby(["rig", "bearing"])]
panels.sort(key=lambda p: (p[0] == "IMS", p[1]))
slots = list(axes.flat[:14]) + list(axes.flat[16:20])
for ax, (rig, name, g) in zip(slots, panels, strict=True):
    end = (g.since_alarm + g.left).iloc[0]
    x = g.since_alarm / end
    ax.fill_between(x, g.q5 / end, np.minimum(g.q95 / end, 2 * TOP), color=BLUE, alpha=0.18, lw=0, label="90% interval")
    ax.plot(x, g.left / end, color=ORANGE, lw=1.8, label="what happened")
    ax.plot(x, g.q50 / end, color=BLUE, lw=1.8, label="forecast (median)")
    if (g.q50 / end > TOP).mean() > 0.9:
        ax.text(0.5, 1.6, "forecast is above\n3× nearly throughout", ha="center", fontsize=8, color=MUTED)
    off = np.exp(np.abs(np.log(g.q50 / g.left))).median()
    say = f"{60 * end:.0f} min" if end < 2 else f"{end:.1f} h" if end < 48 else f"{end / 24:.1f} days"
    ax.set_title(f"{'IMS' if rig == 'IMS' else 'XJTU'} {name}, {say}\ntypically off {off:.1f}×", fontsize=8.5)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, TOP)
    ax.set_xticks([0, 0.5, 1], ["alarm", "half", "failure"])
    ax.set_yticks(range(TOP + 1), ["0", "1×", "2×", "3×"])
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, labelsize=8)
    ax.tick_params(labelbottom=True)
for ax in axes.flat[14:16]:
    ax.axis("off")
fig.supylabel("hours left, as a multiple of the true time from alarm to failure", color=MUTED, fontsize=9)
h, l = slots[0].get_legend_handles_labels()
fig.legend(h, l, loc="upper center", ncol=3, frameon=False, fontsize=9)
fig.tight_layout(rect=(0, 0, 1, 0.97))
fig.savefig(OUT / "40_life_forecasts.png", dpi=150)
