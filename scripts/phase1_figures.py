"""Phase 1 figure: which features separate faults from healthy bearings on both rigs. Needs scripts/validate_features.py.

BVIB_THEME=dark and BVIB_FIG_DIR work as in scripts/phase0_figures.py.
"""
import pandas as pd

from bvib import io
from phase0_figures import BLUE, DARK, GRID, INK, MUTED, OUT, SURFACE, plt

AQUA = "#00a888" if DARK else "#00b894"
ORANGE = "#e76624" if DARK else "#f47230"
ROWS = [("rms", "RMS"), ("kurtosis", "Kurtosis"), ("kurtogram, full spectrum", "Defect line, kurtogram band"),
        ("fixed 2-6 kHz", "Defect line, 2–6 kHz band"), ("band with the strongest line", "Defect line, strongest band")]
SERIES = [("CWRU", "machined", BLUE, "o", "CWRU, machined"), ("Paderborn", "machined", ORANGE, "s", "Paderborn, machined"),
          ("Paderborn", "real", AQUA, "D", "Paderborn, real damage")]

t = pd.read_csv(io.ROOT / "reports/tables/feature_check.csv")
fig, axes = plt.subplots(1, 2, figsize=(8.5, 4.1), sharey=True)
for ax, fault in zip(axes, ("inner", "outer")):
    for j, (rig, origin, color, mark, label) in enumerate(SERIES):
        g = t[(t.rig == rig) & (t.origin == origin) & (t.fault == fault)].set_index("way").auc
        ax.plot([g[k] for k, _ in ROWS], [len(ROWS) - 1 - i + (1 - j) * 0.2 for i in range(len(ROWS))], mark, color=color, ms=8,
                mec=SURFACE, mew=1.2, label=label, zorder=3)
    ax.axvline(0.5, color=MUTED, lw=0.9, ls=(0, (2, 3)))
    ax.set_xlim(0, 1.04)
    ax.set_ylim(-0.5, len(ROWS) - 0.4)
    ax.set_yticks(range(len(ROWS)), [n for _, n in ROWS][::-1])
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1], ["0", "0.25", "0.5", "0.75", "1"])
    ax.set_title(f"{fault.capitalize()} race faults", color=INK)
    ax.set_xlabel("AUC against healthy: 0.5 is chance, below is backwards", fontsize=8)
    ax.grid(axis="x", color=GRID, lw=0.6)
    ax.tick_params(length=0)
    ax.spines["left"].set_visible(False)
fig.legend(*axes[0].get_legend_handles_labels(), frameon=False, ncols=3, loc="upper center", fontsize=8.5)
fig.tight_layout(rect=(0, 0, 1, 0.93))
fig.savefig(OUT / "10_features_across_rigs.png", dpi=150)
