"""Figure for the later checks: what acting on the vibration caution costs on each rig, against the limit (needs detect_transfer.py first).
BVIB_THEME and BVIB_FIG_DIR as in phase0_figures.py."""
import pandas as pd

from phase0_figures import BLUE, DARK, GRID, INK, MUTED, ORANGE, OUT, SURFACE, plt

AQUA = "#00a888" if DARK else "#00b894"
PUBLISHED, CHOSEN = 1.29, 1.75

s = pd.read_csv("reports/tables/transfer_fixed_limits.csv")
s["limit"] = s.version.str.extract(r"x([\d.]+)").astype(float)
fig, ax = plt.subplots(figsize=(8.5, 4.6))
ax.axhline(100, color=MUTED, lw=1)
ax.text(3.0, 103, "running every bearing to failure", ha="right", va="bottom", fontsize=8, color=MUTED)
for x, label in ((PUBLISHED, "published limit:\na 29% rise"), (CHOSEN, "chosen by cost on\nother bearings: 75%")):
    ax.axvline(x, color=MUTED, lw=1, ls=":")
    ax.text(x + 0.02, 196, label, ha="left", va="top", fontsize=8, color=INK)
for rig, color, mark, name in (("FEMTO", AQUA, "D", "FEMTO, 17 failures"), ("XJTU-SY", BLUE, "o", "XJTU-SY, 15 failures"), ("IMS", ORANGE, "s", "IMS, 4 failures")):
    g = s[s.rig == rig].sort_values("limit")
    ax.plot(g.limit, g.cost_pct_at_10, color=color, lw=2, marker=mark, ms=6, mec=SURFACE, mew=1, label=name)
ax.set_ylim(0, 200)
ax.set_xlim(1.05, 3.05)
ax.set_xticks([1.1, 1.29, 1.5, 1.75, 2, 2.25, 2.5, 3], ["+10%", "+29%", "+50%", "+75%", "+100%", "+125%", "+150%", "+200%"])
ax.set_yticks(range(0, 201, 50), [f"{v}%" for v in range(0, 201, 50)])
ax.grid(axis="y", color=GRID, lw=0.8)
ax.set_xlabel("vibration limit: rise in the median of five recordings over the bearing's own baseline")
ax.set_ylabel("cost against running to failure")
ax.set_title("Cost of acting on the caution, when a failure costs 10 planned changes")
ax.legend(frameon=False, loc="upper right", bbox_to_anchor=(1, 0.84))
fig.tight_layout()
fig.savefig(OUT / "22_cost_against_limit.png", dpi=150)
