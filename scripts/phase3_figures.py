"""Phase 3 figure: the same models scored under stricter and stricter splits. BVIB_THEME and BVIB_FIG_DIR as before."""
import pandas as pd

from phase0_figures import BLUE, DARK, GRID, MUTED, ORANGE, OUT, SURFACE, plt

AQUA = "#00a888" if DARK else "#00b894"
SHOW = [("Boosting, shape only", ORANGE, "s", "Classifier on signal shape"), ("Boosting, lines + shape", AQUA, "D", "Classifier on fault lines and shape"),
        ("Rule, strongest band", BLUE, "o", "Analyst's rule on fault lines")]
PANELS = [("CWRU", 4, "CWRU: 4 classes, 30 bearings", ["CWRU: windows shuffled", "CWRU: new load or speed, same bearings", "CWRU: new bearings"],
           ["shuffled\nwindows", "new load,\nsame bearings", "new\nbearings"]),
          ("Paderborn", 3, "Paderborn: 3 classes, 28 bearings (17 in the last two)",
           ["Paderborn: windows shuffled", "Paderborn: new load or speed, same bearings", "Paderborn: new bearings", "Paderborn: machined to real damage", "CWRU to Paderborn, real damage"],
           ["shuffled\nwindows", "new setting,\nsame bearings", "new\nbearings", "machined to\nreal damage", "trained on\nCWRU"])]
s = pd.read_csv("reports/tables/diagnosis.csv").set_index(["model", "experiment"])
p = pd.read_csv("reports/tables/paper_intervals.csv").query("where == 'Table 10'")      # the corrected intervals (docs/intervals.md)
p[["experiment", "model"]] = p.what.str.split(" | ", regex=False, expand=True).to_numpy()
p = p.set_index(["model", "experiment"])
s[["lo", "hi"]] = p[["lo", "hi"]].reindex(s.index)
fig, axes = plt.subplots(1, 2, figsize=(8.5, 4.4), sharey=True, width_ratios=[3, 5])
for ax, (rig, k, title, exps, names) in zip(axes, PANELS):
    ax.axhline(100 / k, color=MUTED, lw=1, ls=(0, (4, 3)))
    ax.text(-0.35, 100 / k - 1.5, "guessing", color=MUTED, fontsize=8, va="top")
    for j, (m, color, mark, label) in enumerate(SHOW):
        g = s.loc[m].loc[exps]
        x = [i + (j - 1) * 0.13 for i in range(len(exps))]
        ax.vlines(x, 100 * g.lo, 100 * g.hi, color=color, lw=1.6, alpha=0.55)
        ax.plot(x, 100 * g.balanced, color=color, lw=1.6, marker=mark, ms=7, mec=SURFACE, mew=1, label=label)
    ax.set_xticks(range(len(exps)), names, fontsize=8)
    ax.set_xlim(-0.4, len(exps) - 0.6)
    ax.set_ylim(0, 102)
    ax.set_yticks([0, 25, 50, 75, 100], ["0", "25%", "50%", "75%", "100%"])
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.set_title(title, fontsize=9.5)
    ax.tick_params(length=0)
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="upper center", ncol=3, frameon=False, fontsize=9)
fig.tight_layout(rect=(0, 0, 1, 0.93))
fig.savefig(OUT / "30_diagnosis_by_split.png", dpi=150)
