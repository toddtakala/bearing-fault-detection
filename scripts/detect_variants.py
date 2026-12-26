"""The Phase 2 alarm on less: one sensor in place of two, shorter recordings, and lower sampling rates.

Run extract_variants.py first. For every version the rule is the same: each bearing against its own first recordings, median of
five, limits for each XJTU-SY bearing learned from the other 14 on the same version of the data (as a new installation would do),
IMS with limits from all 15, caution on vibration and alarm on vibration with the fault line. The start of damage is the one judged
from the full recordings, so every version is scored against the same truth. Cost is the Phase 5 replay at a failure price of 10.

Writes reports/tables/alarm_variants.csv and alarm_variants_by_bearing.csv.
"""
import copy

import numpy as np
import pandas as pd

import detect_faults as F
import detect_memory as M
from bvib import decision as C
from bvib import detect as D
from bvib import io

P = io.ROOT / "data/processed"


def substituted(recs):
    """{variant: records with vibration and fault line taken from that variant}"""
    x = pd.read_parquet(P / "variants_xjtu.parquet").assign(name=lambda d: d.bearing.str[7:], when=lambda d: d.minute, col=lambda d: d.sensor)
    i = pd.read_parquet(P / "variants_ims.parquet").assign(name=lambda d: d.test.astype(str) + "-" + d.bearing.astype(str), when=lambda d: d.time, col=lambda d: d.channel)
    out = {}
    for v, g in pd.concat([x, i]).groupby("variant", sort=False):
        by, new = dict(tuple(g.groupby("name"))), []
        for r in recs:
            q = copy.copy(r)
            q.dev = r.dev.copy()
            for k, c in ((M.RMS, "log_rms"), (M.LINE, "f_line")):
                a = by[r.name].pivot(index="when", columns="col", values=c).to_numpy()
                q.dev[..., k] = a - np.median(a[:r.n0], axis=0)
            new.append(q)
        out[v] = new
    return out


def one_sensor(recs, s):
    out = []
    for r in recs:
        q = copy.copy(r)
        q.dev = r.dev[:, [min(s, r.dev.shape[1] - 1)]]
        out.append(q)
    return out


def score(name, recs):
    xj, rows = [r for r in recs if r.rig == "XJTU"], []
    for r in recs:
        train = [q for q in xj if q is not r]
        over = []
        for k in (M.RMS, M.LINE):
            s = F.single(k)(train)
            over.append(s(r) > D.choose_limit([s(q) for q in train], train))
        for level, on in (("caution", over[0]), ("alarm", over[0] & over[1])):
            on = on.copy()
            on[:r.n0] = False
            changes, failures, hours, _ = C.outcome(C.Life(r.name, r.hours, on, bool(r.fault), r.onset), M.LEAD)
            rows.append(F.judge(name, r, on.astype(float), 0.5) | {"level": level, "target": 1, "in_alarm_at_onset": False, "changes": changes, "failures": failures, "hours_run": hours})
    limits = {k: D.choose_limit([F.single(k)(xj)(q) for q in xj], xj) for k in (M.RMS, M.LINE)}
    return rows, {"detector": name, "rms_limit": float(np.exp(limits[M.RMS])), "line_limit_db": limits[M.LINE]}


def main():
    recs = D.load_records()
    sub = substituted(recs)
    full = sub.pop("full")
    same = max(np.abs(a.dev[..., [M.RMS, M.LINE]] - b.dev[..., [M.RMS, M.LINE]]).max() for a, b in zip(recs, full))
    print(f"largest difference between the full variant and the published features: {same:.2g}")
    versions = {M.BASE: recs, "First sensor only": one_sensor(recs, 0), "Second sensor only": one_sensor(recs, 1)} | {v.capitalize(): q for v, q in sub.items()}
    rows, limits = [], []
    for name, q in versions.items():
        r, lim = score(name, q)
        rows += r
        limits.append(lim)
    a = pd.DataFrame(rows)
    a["caught"] = a.recordings_left.fillna(0) >= 2
    a["warning_h"] = a.warning_h.where(a.caught, 0.0)
    a["share"] = a.warning_h / a.life_h
    s = M.summarize(a).drop(columns=["target", "in_alarm_at_onset"]).merge(pd.DataFrame(limits), on="detector")
    a.to_csv("reports/tables/alarm_variants_by_bearing.csv", index=False, float_format="%.4g")
    s.to_csv("reports/tables/alarm_variants.csv", index=False, float_format="%.4g")
    pd.set_option("display.width", 250)
    cols = ["detector", "rms_limit", "line_limit_db", "caught", "median_warning_h", "mean_share", "gain_points", "gain_lo", "gain_hi", "bearings_earlier", "bearings_later", "false_per_1000", "healthy_time_in_alarm_pct", "cost_pct_at_10", "cost_change_lo", "cost_change_hi", "failures_left"]
    for (level, rig), g in s.groupby(["level", "rig"], sort=False):
        print(f"\n{rig} {level}")
        print(g[cols].round(2).to_string(index=False))
    noise = {v: np.median([1.4826 * np.median(np.abs(np.diff(r.dev[r.n0:r.onset, :, k], axis=0))) / np.sqrt(2) for r in q if r.rig == "XJTU" and r.onset - r.n0 > 20]) for v, q in sub.items() for k in (M.LINE,)}
    print("\nXJTU-SY fault line, standard deviation of one healthy recording (dB):", {k: round(float(v), 2) for k, v in noise.items()})


if __name__ == "__main__":
    main()
