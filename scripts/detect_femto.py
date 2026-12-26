"""The frozen alarm on a third rig: the 17 FEMTO (PRONOSTIA) run-to-failure bearings, with nothing retuned.

Run audit_femto.py, extract_femto.py and extract_variants.py first. The versions were written down before any FEMTO result was seen:

  Frozen                 the published rule exactly: each bearing against its first 10 recordings, median of five, limits from all 15 XJTU-SY bearings.
  Limits for the length  the same, with limits learned from XJTU-SY recordings cut to a sixteenth, the nearest to FEMTO's 0.1 s recordings.
  One value a minute     FEMTO records every 10 s and XJTU-SY every minute. Here six recordings become one value (their median), then the frozen rule.
  Learned on FEMTO       limits for each FEMTO bearing from the other 16: what the rig's own healthy running asks for. A reference, not a transfer.

Every run counts as a failure, and its end is the end of the test. The start of damage is judged as on the other rigs. Time is counted in recordings.
Writes reports/tables/femto_alarms.csv (one row per bearing, version and level) and femto_summary.csv.
"""
import numpy as np
import pandas as pd

import detect_faults as F
import detect_memory as M
import detect_variants as V
from bvib import decision as C
from bvib import detect as D
from bvib import io

STEP_H = 10 / 3600


def records(group=1):
    d = pd.read_parquet(io.ROOT / "data/processed/features_femto.parquet")
    out = []
    for b, g in d.groupby("bearing", sort=False):
        x = np.stack([g.pivot(index="n", columns="sensor", values=c).to_numpy() for c in ("log_rms", "f_line")], -1)
        if group > 1:
            x = np.median(x[:len(x) // group * group].reshape(-1, group, *x.shape[1:]), axis=1)
        dev = np.full((*x.shape[:2], len(D.INDICATORS)), np.nan)
        dev[..., [M.RMS, M.LINE]] = x - np.median(x[:D.N0["FEMTO"]], axis=0)
        y = dev[..., M.RMS].mean(1)
        out.append(D.Record(b, "FEMTO", "unknown", np.arange(len(x)) * STEP_H * group, dev, None, None, None, D.broken_stick(y, 10), D.lasting_rise(y, 10)))
    return out


def judge(name, recs, limits):
    """limits: {bearing: (vibration, line)} or one pair for all."""
    rows = []
    for r in recs:
        lim = limits[r.name] if isinstance(limits, dict) else limits
        over = [F.single(k)(None)(r) > lim[i] for i, k in enumerate((M.RMS, M.LINE))]
        for level, on in (("caution", over[0]), ("alarm", over[0] & over[1])):
            on = on.copy()
            on[:r.n0] = False
            changes, failures, hours, _ = C.outcome(C.Life(r.name, r.hours, on, True, r.onset), M.LEAD)
            rows.append(F.judge(name, r, on.astype(float), 0.5) | {"level": level, "changes": changes, "failures": failures, "hours_run": hours, "rms_limit": float(np.exp(lim[0])), "line_limit_db": lim[1]})
    return rows


def learned(recs, train_of):
    out = {}
    for r in recs:
        train = train_of(r)
        out[r.name] = tuple(D.choose_limit([F.single(k)(None)(q) for q in train], train) for k in (M.RMS, M.LINE))
    return out


def main():
    base = D.load_records()
    xj = [r for r in base if r.rig == "XJTU"]
    short = [r for r in V.substituted(base)["length 1/16"] if r.rig == "XJTU"]
    frozen, cut = (tuple(D.choose_limit([F.single(k)(None)(q) for q in t], t) for k in (M.RMS, M.LINE)) for t in (xj, short))
    recs, minute = records(), records(6)
    rows = judge("Frozen", recs, frozen) + judge("Limits for the length", recs, cut) + judge("One value a minute", minute, frozen)
    rows += judge("Learned on FEMTO", recs, learned(recs, lambda r: [q for q in recs if q is not r]))
    a = pd.DataFrame(rows)
    a["warning_min"] = 60 * a.warning_h.fillna(0)
    a["share"] = a.warning_h.fillna(0) / a.life_h
    a.to_csv("reports/tables/femto_alarms.csv", index=False, float_format="%.4g")
    rng, out = np.random.default_rng(0), []
    for (det, level), g in a.groupby(["detector", "level"], sort=False):
        v = g[["changes", "failures", "hours_run", "life_h"]].to_numpy(float)
        cost = lambda u: (u[..., 0] + 10 * u[..., 1]).sum(-1) / u[..., 2].sum(-1) / (10 * len(g) / u[..., 3].sum(-1))  # noqa: E731
        boot = 100 * cost(v[rng.integers(0, len(g), (4000, len(g)))])
        out.append({"version": det, "level": level, "rms_limit": g.rms_limit.median(), "line_limit_db": g.line_limit_db.median(), "bearings": len(g), "alarmed_before_end": int((g.warning_min > 0).sum()),
                    "warned_15_min": int((g.warning_min >= 15).sum()), "median_warning_min": g.warning_min.median(), "mean_share_of_life": g.share.mean(),
                    "false_alarms": int(g.false_alarms.sum()), "bearings_with_false": int((g.false_alarms > 0).sum()), "false_per_1000": 1000 * g.false_alarms.sum() / g.healthy_n.sum(),
                    "healthy_time_in_alarm_pct": 100 * g.healthy_in_alarm.sum() / g.healthy_n.sum(), "failures_left": int(g.failures.sum()), "changed_before_damage": int((g.changes * (g.hours_run < g.onset_h)).sum()),
                    "cost_pct_at_10": 100 * cost(v), "cost_lo": np.quantile(boot, 0.05), "cost_hi": np.quantile(boot, 0.95)})
    s = pd.DataFrame(out)
    s.to_csv("reports/tables/femto_summary.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 250)
    print(s.round(2).to_string(index=False))
    g = a[a.detector == "Frozen"]
    t = g.pivot(index="bearing", columns="level", values=["warning_min", "false_alarms", "healthy_in_alarm"]).round(0)
    print(pd.concat([g[g.level == "caution"].set_index("bearing")[["life_h", "onset_h", "healthy_n"]].round(2), t], axis=1).to_string())


if __name__ == "__main__":
    main()
