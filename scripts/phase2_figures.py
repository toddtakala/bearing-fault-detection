"""Phase 2 figure: when each detector first alarmed, over each bearing's life. BVIB_THEME and BVIB_FIG_DIR as before."""
import numpy as np
import pandas as pd
from scipy.stats import beta

from phase0_figures import BLUE, DARK, GRID, MUTED, ORANGE, OUT, SURFACE, plt

AQUA = "#00a888" if DARK else "#00b894"
SHOW = [("RMS", BLUE, "o", "RMS"), ("Defect line, 2-6 kHz", ORANGE, "s", "Fault line"), ("T2 chart", AQUA, "D", "T² chart")]
a = pd.read_csv("reports/tables/alarms.csv")
a = a[a.fault.notna()]
fig, axes = plt.subplots(2, 1, figsize=(8.5, 7.6), sharex=True, height_ratios=[15, 4.6])
for ax, (rig, title) in zip(axes, (("XJTU", "XJTU-SY: limits learned from the other 14 bearings"), ("IMS", "IMS: the XJTU-SY limits, unchanged"))):
    g = a[a.rig == rig]
    order = g.drop_duplicates("bearing").sort_values("life_h", ascending=False)
    for y, (_, r) in enumerate(order.iterrows()):
        on = 100 * r.onset_h / r.life_h
        ax.barh(y, on, height=0.5, color=GRID)
        ax.barh(y, 100 - on, left=on, height=0.5, color=MUTED, alpha=0.45)
        for j, (det, color, mark, _) in enumerate(SHOW):
            t = g[(g.bearing == r.bearing) & (g.detector == det)].alarm_h.iloc[0]
            if np.isfinite(t):
                ax.plot(100 * t / r.life_h, y + (1 - j) * 0.24, mark, color=color, ms=6.5, mec=SURFACE, mew=1, zorder=3)
    ax.set_yticks(range(len(order)), [f"{b}  ({f}, {h:.1f} h)" if h < 48 else f"{b}  ({f}, {h / 24:.0f} days)"
                                      for b, f, h in zip(order.bearing, order.fault, order.life_h)])
    ax.set_title(title)
    ax.set_xlim(0, 101)
    ax.tick_params(length=0)
    ax.spines["left"].set_visible(False)
axes[1].set_xticks(range(0, 101, 20), [f"{v}%" for v in range(0, 101, 20)])
axes[1].set_xlabel("share of life; the bar changes shade where damage began, judged afterwards")
h = [plt.Line2D([], [], marker=m, color=c, ls="", ms=7, label=n) for _, c, m, n in SHOW]
fig.legend(handles=h, frameon=False, ncols=3, loc="upper center", title=None)
fig.tight_layout(rect=(0, 0, 1, 0.96))
fig.savefig(OUT / "20_first_alarms.png", dpi=150)

# Warning against false alarms, and how many bearings get at least a given warning
t = pd.read_csv("reports/tables/tradeoff.csv").query("rig == 'XJTU'")
fig, (p, q) = plt.subplots(1, 2, figsize=(8.5, 3.9))
for det, color, mark, label in SHOW:
    g = t[t.detector == det].sort_values("target_per_1000")
    p.plot(g.in_alarm_pct, 100 * g.mean_share, color=color, lw=1.6, marker=mark, ms=5.5, mec=SURFACE, mew=0.8, label=label)
p.set_xscale("log")
p.set_xticks([0.5, 1, 2, 5, 10, 20, 50], ["0.5%", "1%", "2%", "5%", "10%", "20%", "50%"])
p.minorticks_off()
p.set_ylim(0, 50)
p.set_yticks([0, 10, 20, 30, 40, 50], ["0", "10%", "20%", "30%", "40%", "50%"])
p.set_xlabel("healthy time spent in alarm (log scale)")
p.set_title("Average warning, share of life")
p.legend(frameon=False, loc="lower right", fontsize=8.5)
r = a[(a.rig == "XJTU") & (a.detector == "RMS")]
w = np.sort(np.where(r.recordings_left.fillna(0) >= 2, r.warning_h.fillna(0) * 60, 0))
grid = np.geomspace(5, 1500, 400)
share = np.array([(w >= m).mean() for m in grid])
n, k = len(w), share * len(w)                                      # 90% limits for a share of 15 bearings, at each warning by itself (Clopper and Pearson)
lo, hi = np.nan_to_num(beta.ppf(0.05, k, n - k + 1)), np.nan_to_num(beta.ppf(0.95, k + 1, n - k), nan=1)
q.fill_between(grid, 100 * lo, 100 * hi, color=BLUE, alpha=0.18, lw=0)
q.plot(grid, 100 * share, color=BLUE, lw=2)
q.set_xscale("log")
q.set_xticks([5, 15, 60, 240, 1200], ["5 min", "15 min", "1 h", "4 h", "20 h"])
q.minorticks_off()
q.set_ylim(0, 102)
q.set_yticks([0, 25, 50, 75, 100], ["0", "25%", "50%", "75%", "100%"])
q.set_title("Bearings given at least this much warning")
q.set_xlabel("warning before failure, RMS alarm (90% band)")
for ax in (p, q):
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
fig.tight_layout()
fig.savefig(OUT / "21_warning_tradeoff.png", dpi=150)
