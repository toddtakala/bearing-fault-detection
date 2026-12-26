"""Phase 4 figure: the forecast read as a risk of failing within the hour. Needs scripts/life_risk.py. BVIB_THEME and BVIB_FIG_DIR as before."""
import numpy as np
import pandas as pd

from phase0_figures import BLUE, GRID, MUTED, ORANGE, OUT, SURFACE, plt

d = pd.read_parquet("data/processed/life_risk.parquet").query("rig == 'XJTU' and within == 1")
fig, (a, b) = plt.subplots(1, 2, figsize=(8.5, 4.2), sharey=True)
edges = np.arange(0, 5.01, 0.25)
curve = []
for name, g in d.groupby("bearing"):
    a.plot(g.left, 100 * g.risk, color=BLUE, lw=0.9, alpha=0.35, label="each bearing" if name == "1_1" else None)
    curve.append(g.groupby(pd.cut(g.left, edges, labels=False)).risk.mean())
m = pd.concat(curve, axis=1)
m = m[m.notna().sum(axis=1) >= 3]
a.plot(edges[m.index.astype(int)] + 0.125, 100 * m.mean(axis=1), color=ORANGE, lw=2.4, label="average")
a.axvline(1, color=MUTED, lw=1, ls=(0, (2, 3)))
a.text(1.04, 3, "one hour left", color=MUTED, fontsize=8, ha="right")
a.set_xlim(4, 0)
a.set_xticks([4, 3, 2, 1, 0])
a.set_xlabel("hours really left (failure at the right edge)")
a.set_ylabel("chance of failing within the hour", color=MUTED)
a.set_title("The risk rises as failure gets close")
a.legend(frameon=False, loc="upper left", fontsize=8.5)
d = d.assign(w=1 / d.groupby("bearing").risk.transform("size"), true=d.left <= 1, bin=np.minimum((d.risk * 5).astype(int), 4))
s = d.groupby("bin").apply(lambda g: pd.Series({"said": np.average(g.risk, weights=g.w), "was": np.average(g.true, weights=g.w), "bearings": g.bearing.nunique()}), include_groups=False)
b.plot([0, 100], [0, 100], color=MUTED, lw=1, ls=(0, (2, 3)))
b.plot(100 * s.said, 100 * s.was, color=BLUE, lw=1.8, marker="o", ms=7, mec=SURFACE, mew=1)
for r in s.itertuples():
    b.annotate(f"{r.bearings:.0f} bearings", (100 * r.said, 100 * r.was), xytext=(-6, 9) if r.was > r.said else (6, -14), textcoords="offset points",
               ha="right" if r.was > r.said and r.said > 0.2 else "left", fontsize=8, color=MUTED)
b.set_xlim(0, 104)
b.set_xticks([0, 25, 50, 75, 100], ["0", "25%", "50%", "75%", "100%"])
b.set_xlabel("chance given (dotted line: exactly right)")
b.set_title("How often it then failed within the hour")
for ax in (a, b):
    ax.set_ylim(0, 104)
    ax.set_yticks([0, 25, 50, 75, 100], ["0", "25%", "50%", "75%", "100%"])
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
fig.tight_layout()
fig.savefig(OUT / "41_risk_of_failing_soon.png", dpi=150)
print(s.round(2).to_string())
