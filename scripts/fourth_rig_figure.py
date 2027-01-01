"""Figure for docs/fourth-rig.md: overall vibration against each bearing's own baseline on the six Ferrara tests and on the wind turbine,
with the two frozen limits (needs extract_ferrara.py and detect_windturbine.py first). BVIB_THEME and BVIB_FIG_DIR as in phase0_figures.py."""
import numpy as np
import pandas as pd

import detect_ferrara as R
import detect_memory as M
from bvib import detect as D
from phase0_figures import BLUE, GRID, INK, MUTED, ORANGE, OUT, plt

LIMITS = ((1.29, "29% rise, set in advance"), (1.75, "75% rise, chosen by cost"))

fig, (a, b) = plt.subplots(1, 2, figsize=(10.5, 4.3), gridspec_kw={"width_ratios": [1.25, 1]})
for r in R.records():
    y = np.exp(D.smooth(r.dev[..., M.RMS]))
    ok = np.isfinite(y) & (y > 0)
    a.plot(100 * np.arange(len(y))[ok] / (len(y) - 1), y[ok], color=BLUE, lw=1.1, alpha=0.8)
a.set_yscale("log")
a.set_ylim(0.8, 9)
a.set_yticks([1, 1.29, 1.75, 3, 5], ["1×", "1.29×, set in advance", "1.75×, chosen by cost", "3×", "5×"])
a.minorticks_off()
a.set_xlabel("share of each test's recordings")
a.set_ylabel("median of five, against own baseline")
a.set_title("Ferrara: six run-to-failure tests", loc="left", fontsize=10)

t = pd.read_csv("reports/tables/windturbine.csv")
b.plot(t.recording, t.rms_times_baseline, color=MUTED, lw=0.9, marker="o", ms=2.5, label="each day")
b.plot(t.recording, t.median_of_five, color=ORANGE, lw=2, label="median of five")
b.set_ylim(0.8, 1.9)
b.set_yticks([1, 1.29, 1.75], ["1×", "1.29×", "1.75×"])
b.set_xlabel("day of the record")
b.set_title("Wind turbine in service: one bearing, 50 days", loc="left", fontsize=10)
b.legend(frameon=False, loc="upper left", fontsize=8)
for ax in (a, b):
    for v, label in LIMITS:
        ax.axhline(v, color=INK, lw=0.9, ls=":")
    ax.grid(axis="y", color=GRID, lw=0.6)
fig.tight_layout()
fig.savefig(OUT / "23_fourth_rig.png", dpi=150)
print("wrote", OUT / "23_fourth_rig.png")
