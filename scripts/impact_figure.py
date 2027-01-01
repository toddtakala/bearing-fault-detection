"""Figure for docs/impact-alarm.md: the impact level and overall vibration of the wind turbine bearing, each against its own first 10 days
(needs detect_windturbine.py and detect_windturbine_impacts.py first). BVIB_THEME and BVIB_FIG_DIR as in phase0_figures.py."""
import pandas as pd

from phase0_figures import BLUE, GRID, INK, MUTED, ORANGE, OUT, plt

i, v = pd.read_csv("reports/tables/windturbine_impacts.csv"), pd.read_csv("reports/tables/windturbine.csv")
first = i.recording[i["impact_over_x1.3"]].iloc[0]
fig, ax = plt.subplots(figsize=(8.5, 4.1))
for y in (1.3, 1.75):
    ax.axhline(y, color=INK, lw=0.9, ls=":")
ax.plot(i.recording, i.impact, color=ORANGE, lw=0, marker="o", ms=3, alpha=0.45)
ax.plot(i.recording, i.impact_median_of_five, color=ORANGE, lw=2.2)
ax.plot(v.recording, v.rms_times_baseline, color=BLUE, lw=0, marker="o", ms=3, alpha=0.35)
ax.plot(v.recording, v.median_of_five, color=BLUE, lw=2.2)
ax.plot([first], i.impact_median_of_five[i.recording == first], marker="o", ms=9, mfc="none", mec=INK, mew=1.4)
ax.annotate(f"impact alarm sounds,\nrecording {first}", (first, 1.33), (23.5, 1.5), fontsize=9, color=INK, arrowprops={"arrowstyle": "-", "color": MUTED, "lw": 0.8, "shrinkB": 6})
ax.text(50.7, i.impact_median_of_five.iloc[-1], "impacts", color=INK, fontsize=9, va="center")
ax.text(50.7, 1.13, "overall\nvibration", color=INK, fontsize=9, va="center")
ax.text(1, 1.315, "limit for impacts, 1.3×  (the first limit for overall vibration is 1.29×)", fontsize=8, color=MUTED, va="bottom")
ax.text(1, 1.765, "limit for overall vibration, 1.75×", fontsize=8, color=MUTED, va="bottom")
ax.set_xlim(0, 56)
ax.set_xticks(range(0, 51, 10))
ax.set_ylim(0.8, 2.85)
ax.set_yticks([1, 1.5, 2, 2.5], ["1×", "1.5×", "2×", "2.5×"])
ax.set_xlabel("recording, about one a day (dots: each recording; lines: median of five)")
ax.set_ylabel("times the bearing's own baseline")
ax.grid(axis="y", color=GRID, lw=0.6)
ax.set_axisbelow(True)
fig.tight_layout()
fig.savefig(OUT / "24_impact_alarm.png", dpi=150)
print("wrote", OUT / "24_impact_alarm.png")
