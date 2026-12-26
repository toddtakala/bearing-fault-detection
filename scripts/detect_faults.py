"""Phase 2: first alarm of every life test, and false alarms on healthy running, for six detectors.

XJTU-SY limits are learned with the scored bearing left out. IMS is scored with the limits from all 15 XJTU-SY bearings.
Writes reports/tables/alarms.csv (one row per bearing and detector) and alarm_summary.csv.
"""
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from bvib import detect as D

ALT = "--alt-onset" in sys.argv  # repeat with the other rule for when damage began


def end(r):
    return r.onset_alt if ALT else r.onset


def healthy_vectors(records):
    return np.concatenate([r.dev[r.n0:end(r)].reshape(-1, len(D.INDICATORS)) for r in records])


def single(i):
    return lambda train: lambda r: D.smooth(r.dev[..., i])


def t2(train):
    """Hotelling T2 around the bearing's own baseline. The covariance pools healthy recordings within and between bearings."""
    inv = np.linalg.inv(np.cov(healthy_vectors(train).T))
    return lambda r: D.smooth(np.einsum("nsi,ij,nsj->ns", r.dev, inv, r.dev))


def forest(train):
    f = IsolationForest(n_estimators=200, random_state=0).fit(healthy_vectors(train))
    return lambda r: D.smooth(-f.score_samples(r.dev.reshape(-1, r.dev.shape[-1])).reshape(r.dev.shape[:2]))


DETECTORS = {"RMS": single(0), "Kurtosis": single(1), "Defect line, 2-6 kHz": single(3), "Defect line, strongest band": single(4),
             "T2 chart": t2, "Isolation forest": forest, "Cage line": lambda train: lambda r: D.smooth(r.cage)}
ISO = {"ISO-style 4.5 mm/s": 4.5, "ISO-style 1.8 mm/s": 1.8}  # ISO 10816-1 class I: upper limits of zones C and B


def judge(name, r, score, limit):
    over = score > limit
    over[:r.n0] = False
    e = end(r)
    after = np.flatnonzero(over[e:])
    first = e + after[0] if len(after) and r.fault else None
    return {"detector": name, "rig": r.rig, "bearing": r.name, "fault": r.fault, "life_h": r.hours[-1], "onset_h": r.hours[e], "limit": limit,
            "alarm_h": r.hours[first] if first is not None else np.nan, "warning_h": r.hours[-1] - r.hours[first] if first is not None else np.nan,
            "recordings_left": len(score) - 1 - first if first is not None else np.nan,
            "false_alarms": len(D.episodes(over[:e])), "healthy_n": max(0, e - r.n0), "healthy_in_alarm": int(over[:e].sum())}


def main():
    recs = D.load_records()
    xj, ims = [r for r in recs if r.rig == "XJTU"], [r for r in recs if r.rig == "IMS"]
    if not ALT:
        print("onset (h), broken stick / lasting 1.25x rise:")
        print("; ".join(f"{r.rig} {r.name} {r.hours[r.onset]:.2f}/{r.hours[r.onset_alt]:.2f} of {r.hours[-1]:.2f}" for r in recs if r.fault))
    rows = []
    for name, make in DETECTORS.items():
        for r in xj:
            train = [q for q in xj if q is not r]
            s = make(train)
            rows.append(judge(name, r, s(r), D.choose_limit([s(q) for q in train], train, ALT)))
        s = make(xj)
        limit = D.choose_limit([s(q) for q in xj], xj, ALT)
        rows += [judge(name, r, s(r), limit) for r in ims]
    for name, limit in ISO.items():
        rows += [judge(name, r, D.smooth(r.vel), limit) for r in recs]
    a = pd.DataFrame(rows)
    a["share"] = a.warning_h / a.life_h
    out = []
    for (det, rig), g in a.groupby(["detector", "rig"], sort=False):
        f = g[g.fault != ""]
        lead = f.recordings_left.fillna(0)
        out.append({"detector": det, "rig": rig, "failures": len(f), "caught": int((lead >= 2).sum()), "median_warning_h": f.warning_h.fillna(0).median(),
                    "median_share": f.share.fillna(0).median(), "false_alarms": g.false_alarms.sum(), "bearings_with_false": int((g.false_alarms > 0).sum()),
                    "healthy_n": g.healthy_n.sum(), "healthy_time_in_alarm_pct": 100 * g.healthy_in_alarm.sum() / g.healthy_n.sum(),
                    "median_bearing_in_alarm_pct": 100 * (g.healthy_in_alarm / g.healthy_n.clip(lower=1)).median(), "false_per_1000": 1000 * g.false_alarms.sum() / g.healthy_n.sum()})
    s = pd.DataFrame(out)
    tag = "_alt_onset" if ALT else ""
    a.to_csv(f"reports/tables/alarms{tag}.csv", index=False, float_format="%.4g")
    s.to_csv(f"reports/tables/alarm_summary{tag}.csv", index=False, float_format="%.4g")
    print(s.round(2).to_string())
    if not ALT:
        x = a[a.rig == "XJTU"]
        print(x.pivot(index="bearing", columns="detector", values="warning_h").round(2).to_string())
        print(x.pivot(index="bearing", columns="detector", values="false_alarms").to_string())
        print(a[(a.rig == "IMS") & (a.fault != "")].pivot(index="bearing", columns="detector", values="warning_h").round(1).to_string())
        print(a[a.rig == "IMS"].pivot(index="bearing", columns="detector", values="false_alarms").to_string())
        print(a[a.rig == "IMS"].groupby("detector").limit.first().round(2).to_dict())


if __name__ == "__main__":
    main()
