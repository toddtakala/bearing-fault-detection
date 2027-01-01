"""The rule frozen in docs/fourth-rig.md, on the six University of Ferrara run-to-failure tests. Run extract_ferrara.py first.

Each bearing against its own first 10 recordings, median of five. Two limits on overall vibration, both fixed before the data was
downloaded: a rise of 75% (chosen by cost on the three earlier rigs) and a rise of 29% (set in advance from a false-alarm target). The
confirmed alarm adds the 2-6 kHz fault line over 5.3 dB. Every test counts as a failure. Cost is the Phase 5 replay: a failure at ten
planned changes, a change 15 minutes after the alarm. The start of damage is judged by the published rule (log RMS) and, beside it, by
the fault-line rule of checks.md, section 13. A sweep of fixed limits is for description only.
Writes reports/tables/ferrara_alarms.csv, ferrara_summary.csv and ferrara_sweep.csv.
"""
import numpy as np
import pandas as pd

import detect_faults as F
import detect_memory as M
from bvib import decision as C
from bvib import detect as D
from bvib import io

LIMITS = {"x1.75 (chosen by cost)": 1.75, "x1.29 (set in advance)": 1.29}
LINE_DB = 5.3
SWEEP = (1.1, 1.2, 1.29, 1.4, 1.5, 1.75, 2, 2.5, 3, 4)
RATIO = 10
STARTS = ("rms", "line")


def records():
    d = pd.read_parquet(io.ROOT / "data/processed/features_ferrara.parquet")
    out = []
    for b, g in d.groupby("bearing", sort=True):
        g = g.sort_values("n")
        x = g[["log_rms", "f_line"]].to_numpy()[:, None, :]
        dev = np.full((len(g), 1, len(D.INDICATORS)), np.nan)
        dev[..., [M.RMS, M.LINE]] = x - np.median(x[:D.N0["FERRARA"]], axis=0)
        y = dev[..., M.RMS].mean(1)
        r = D.Record(b, "FERRARA", "outer", g.hours.to_numpy(), dev, None, None, None, D.broken_stick(y, 10), D.lasting_rise(y, 10))
        r.starts = {"rms": r.onset, "line": D.broken_stick(dev[..., M.LINE].mean(1), 10)}
        out.append(r)
    return out


def judge(recs, name, limit, start):
    rows = []
    for r in recs:
        r.onset = r.starts[start]
        over = [F.single(M.RMS)(None)(r) > np.log(limit), F.single(M.LINE)(None)(r) > LINE_DB]
        for level, on in (("caution", over[0]), ("confirmed alarm", over[0] & over[1])):
            on = on.copy()
            on[:r.n0] = False
            changes, failures, hours, _ = C.outcome(C.Life(r.name, r.hours, on, True, r.onset), M.LEAD)
            rows.append(F.judge(name, r, on.astype(float), 0.5) | {"level": level, "start": start, "changes": changes, "failures": failures, "hours_run": hours})
    return rows


def cost(v):
    """Cost per running hour as a share of running the same bearings to failure. v: ... x bearings x (changes, failures, hours run, life)."""
    return (v[..., 0] + RATIO * v[..., 1]).sum(-1) / v[..., 2].sum(-1) / (RATIO * v.shape[-2] / v[..., 3].sum(-1))


def main():
    recs = records()
    a = pd.DataFrame([row for start in STARTS for name, limit in LIMITS.items() for row in judge(recs, name, limit, start)])
    a["share"] = a.warning_h.fillna(0) / a.life_h
    a.to_csv("reports/tables/ferrara_alarms.csv", index=False, float_format="%.4g")
    rng = np.random.default_rng(0)
    pick = rng.integers(0, len(recs), (5000, len(recs)))
    out, kept = [], {}
    for (start, det, level), g in a.groupby(["start", "detector", "level"], sort=False):
        v = g[["changes", "failures", "hours_run", "life_h"]].to_numpy(float)
        kept[start, det, level] = v
        boot = cost(v[pick])
        out.append({"start": start, "limit": det, "level": level, "bearings": len(g), "caught": int((g.recordings_left.fillna(0) >= 2).sum()),
                    "median_warning_h": g.warning_h.fillna(0).median(), "median_share_of_life": g.share.median(),
                    "false_alarms": int(g.false_alarms.sum()), "bearings_with_false": int((g.false_alarms > 0).sum()), "healthy_n": int(g.healthy_n.sum()),
                    "false_per_1000": 1000 * g.false_alarms.sum() / g.healthy_n.sum(), "healthy_time_in_alarm_pct": 100 * g.healthy_in_alarm.sum() / g.healthy_n.sum(),
                    "failures_left": g.failures.sum(), "changed_before_damage": int((g.changes * (g.hours_run < g.onset_h)).sum()),
                    "cost_pct": 100 * cost(v), "cost_lo": 100 * np.quantile(boot, 0.05), "cost_hi": 100 * np.quantile(boot, 0.95)})
    s = pd.DataFrame(out)
    s.to_csv("reports/tables/ferrara_summary.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 250)
    print(s.round(2).to_string(index=False))

    names = list(LIMITS)
    for level in ("caution", "confirmed alarm"):
        hi, lo = kept["rms", names[0], level], kept["rms", names[1], level]
        diff = 100 * (cost(hi[pick]) - cost(lo[pick]))
        print(f"\n{level}: cost at x1.75 less cost at x1.29: {100 * (cost(hi) - cost(lo)):+.0f} points, 90% interval {np.quantile(diff, .05):+.0f} to {np.quantile(diff, .95):+.0f};"
              f" x1.75 cheaper in {100 * (diff < 0).mean():.0f}% of resamples; x1.75 under 100% in {100 * (cost(hi[pick]) < 1).mean():.0f}%")

    g = a[(a.start == "rms") & (a.level == "caution")]
    t = g.pivot(index="bearing", columns="detector", values=["warning_h", "false_alarms", "healthy_in_alarm", "failures"]).round(2)
    first = g[g.detector == names[0]].set_index("bearing")
    print(pd.concat([first[["life_h", "onset_h", "healthy_n"]].round(2), t], axis=1).to_string())
    print("start of damage, share of life (rms / line):", {r.name: (round(r.starts["rms"] / (len(r.hours) - 1), 2), round(r.starts["line"] / (len(r.hours) - 1), 2)) for r in recs})

    rows = []
    for limit in SWEEP:
        g = pd.DataFrame(judge(recs, f"x{limit}", limit, "rms"))
        for level, h in g.groupby("level", sort=False):
            v = h[["changes", "failures", "hours_run", "life_h"]].to_numpy(float)
            rows.append({"limit": limit, "level": level, "caught": int((h.recordings_left.fillna(0) >= 2).sum()), "failures_left": h.failures.sum(),
                         "false_per_1000": 1000 * h.false_alarms.sum() / h.healthy_n.sum(), "healthy_time_in_alarm_pct": 100 * h.healthy_in_alarm.sum() / h.healthy_n.sum(),
                         "cost_pct": 100 * cost(v)})
    w = pd.DataFrame(rows)
    w.to_csv("reports/tables/ferrara_sweep.csv", index=False, float_format="%.4g")
    print("\nfixed limits, for description only")
    print(w.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
