"""Do the alarm results depend on judging the start of damage from overall vibration? (docs/checks.md, section 13)

Phase 2 judges when damage began from log RMS, which favors RMS as a detector. Three more rules, written down before any result:

  line      the broken stick on the 2-6 kHz fault line (the stronger race, dB over the bearing's baseline, mean of the sensors)
  kurtosis  the broken stick on log kurtosis over the bearing's baseline, mean of the sensors
  latest    the latest of the RMS, line and kurtosis starts: the hardest on any detector, because everything before it counts as healthy

Neither of the first two reads RMS. For each rule every limit is learned again, with the scored bearing left out, on the healthy running
that rule defines. IMS uses the limits from all 15 XJTU-SY bearings. Cost is the Phase 5 replay, which does not use the start of damage
except through those limits. Writes reports/tables/onset_rules.csv, onset_summary.csv and onset_cost.csv.
"""
import numpy as np
import pandas as pd

import detect_faults as F
import finish_detection as G
from bvib import decision as C
from bvib import detect as D

RULES = ("rms", "rms, lasting rise", "line", "kurtosis", "latest")
SHOWN = ("RMS", "Defect line, 2-6 kHz", "T2 chart", "Isolation forest", "Kurtosis")
RATIO, LEAD = 10, 15 / 60


def starts(r):
    """The start of damage on one failed bearing, by each rule (index of the recording)."""
    line = r.dev[..., D.INDICATORS.index("f_line")].mean(1)
    kurt = r.dev[..., D.INDICATORS.index("log_kurt")].mean(1)
    s = {"rms": r.onset, "rms, lasting rise": r.onset_alt, "line": D.broken_stick(line, r.n0), "kurtosis": D.broken_stick(kurt, r.n0)}
    s["latest"] = max(s["rms"], s["line"], s["kurtosis"])
    return s


def apply(recs, table, rule):
    """Sets every record's start of damage by one rule. An IMS bearing with no named fault takes the earliest start on its shaft."""
    for r in recs:
        if r.fault:
            r.onset = table[(r.rig, r.name)][rule]
    for r in recs:
        if r.rig == "IMS" and not r.fault:
            r.onset = min(m.onset for m in recs if m.rig == "IMS" and m.fault and m.name[0] == r.name[0])


def detectors(xj, ims):
    rows = []
    for name in SHOWN:
        make = F.DETECTORS[name]
        for r in xj:
            train = [q for q in xj if q is not r]
            s = make(train)
            rows.append(F.judge(name, r, s(r), D.choose_limit([s(q) for q in train], train)))
        s = make(xj)
        limit = D.choose_limit([s(q) for q in xj], xj)
        rows += [F.judge(name, r, s(r), limit) for r in ims]
    return pd.DataFrame(rows)


def both_levels(xj, ims):
    """The caution (RMS) and the confirmed alarm (RMS and the fault line) on every bearing, with the lives for the cost replay."""
    rows, lives = [], {"Caution": [], "Confirmed alarm": []}
    for r in xj + ims:
        (a, la), (b, lb) = G.limits("RMS", xj, r), G.limits(G.LINE, xj, r)
        for k, on in (("Caution", a > la), ("Confirmed alarm", (a > la) & (b > lb))):
            on = on.copy()
            on[:r.n0] = False
            e = r.onset
            after = np.flatnonzero(on[e:])
            first = e + after[0] if len(after) and r.fault else None
            rows.append({"detector": k, "rig": r.rig, "bearing": r.name, "fault": r.fault, "life_h": r.hours[-1], "limit": la,
                         "warning_h": r.hours[-1] - r.hours[first] if first is not None else np.nan,
                         "recordings_left": len(on) - 1 - first if first is not None else np.nan,
                         "false_alarms": len(D.episodes(on[:e])), "healthy_n": max(0, e - r.n0), "healthy_in_alarm": int(on[:e].sum())})
            lives[k].append((r.rig, C.Life(r.name, r.hours, on, bool(r.fault), e)))
    return pd.DataFrame(rows), lives


def summarize(a):
    out = []
    for (det, rig), g in a.groupby(["detector", "rig"], sort=False):
        f = g[g.fault != ""]
        share = (f.warning_h / f.life_h).fillna(0)
        out.append({"detector": det, "rig": rig, "failures": len(f), "caught": int((f.recordings_left.fillna(0) >= 2).sum()),
                    "median_warning_h": f.warning_h.fillna(0).median(), "median_share": share.median(),
                    "false_alarms": int(g.false_alarms.sum()), "bearings_with_false": int((g.false_alarms > 0).sum()), "healthy_n": int(g.healthy_n.sum()),
                    "false_per_1000": 1000 * g.false_alarms.sum() / g.healthy_n.sum(),
                    "healthy_time_in_alarm_pct": 100 * g.healthy_in_alarm.sum() / g.healthy_n.sum(), "median_limit": g.limit.median()})
    return pd.DataFrame(out)


def cost(lives, rng):
    """Cost of acting on each alarm as a share of running to failure, with a 90% interval from resampling bearings."""
    rows = []
    for k, v in lives.items():
        for rig in ("XJTU", "IMS"):
            b = [x for g, x in v if g == rig]
            o = np.array([C.outcome(x, LEAD) for x in b])
            base = np.array([[0, int(x.failed), x.hours[-1], 0] for x in b])
            pick = rng.integers(0, len(b), (5000, len(b)))
            boot = [C.rate(o[p], RATIO) / C.rate(base[p], RATIO) for p in pick if base[p][:, 1].sum()]
            lo, hi = np.percentile(boot, [5, 95])
            rows.append({"detector": k, "rig": rig, "cost": C.rate(o, RATIO) / C.rate(base, RATIO), "lo": lo, "hi": hi,
                         "changes": o[:, 0].sum(), "failures_left": o[:, 1].sum()})
    return pd.DataFrame(rows)


def main():
    recs = D.load_records()
    xj, ims = [r for r in recs if r.rig == "XJTU"], [r for r in recs if r.rig == "IMS"]
    table = {(r.rig, r.name): starts(r) for r in recs if r.fault}
    t = pd.DataFrame([{"rig": r.rig, "bearing": r.name, "fault": r.fault, "life_h": r.hours[-1], "recordings": len(r.hours)}
                      | {f"{k}_h": r.hours[i] for k, i in table[(r.rig, r.name)].items()}
                      | {f"{k}_share": i / (len(r.hours) - 1) for k, i in table[(r.rig, r.name)].items()} for r in recs if r.fault])
    t.to_csv("reports/tables/onset_rules.csv", index=False, float_format="%.4g")
    print(t.round(2).to_string())
    summaries, costs = [], []
    for rule in RULES:
        apply(recs, table, rule)
        levels, lives = both_levels(xj, ims)
        summaries.append(summarize(pd.concat([detectors(xj, ims), levels], ignore_index=True)).assign(onset=rule))
        costs.append(cost(lives, np.random.default_rng(0)).assign(onset=rule))
    s, c = pd.concat(summaries, ignore_index=True), pd.concat(costs, ignore_index=True)
    s.to_csv("reports/tables/onset_summary.csv", index=False, float_format="%.4g")
    c.to_csv("reports/tables/onset_cost.csv", index=False, float_format="%.4g")
    for rig in ("XJTU", "IMS"):
        g = s[s.rig == rig]
        for col in ("caught", "median_share", "false_per_1000", "healthy_time_in_alarm_pct", "median_limit"):
            print(f"\n{rig}: {col}")
            print(g.pivot(index="detector", columns="onset", values=col)[list(RULES)].round(3).to_string())
    print("\ncost at a failure price of 10, share of run to failure")
    print(c.assign(v=c.cost.map("{:.0%}".format) + " (" + c.lo.map("{:.0%}".format) + " to " + c.hi.map("{:.0%}".format) + ")")
          .pivot(index=["rig", "detector"], columns="onset", values="v")[list(RULES)].to_string())


if __name__ == "__main__":
    main()
