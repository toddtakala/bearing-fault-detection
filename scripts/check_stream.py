"""Does the streaming detector give the same alarms as the offline analysis? Feeds every life-test recording through bvib.stream and compares each one.

Writes reports/tables/stream_check.csv: one row per machine, with first caution and alarm, disagreements, and recordings the sensor checks refused.
"""
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import finish_detection as N
from bvib import io, stream

CONFIG = json.loads((io.ROOT / "edge/machines.json").read_text())


def recordings(name):
    rig, b = name.split("-", 1)
    if rig == "xjtu":
        yield from (io.load_xjtu(p) for p in io.xjtu_files(*map(int, b.split("_"))))
    else:
        t, k = map(int, b.split("-"))
        yield from (io.load_ims(p)[:, list(io.IMS_CHANNELS[t][k])] for p in io.ims_files(t))




def run(name):
    c = CONFIG[name]
    m, rows = stream.Monitor(c), []
    for i, x in enumerate(recordings(name)):
        _, x = stream.unpack(stream.pack({}, x))  # the same float32 trip as over the network
        r = m.step(i, x)
        rows.append((r["status"], r["rms_times"], r["line_db"], r["problem"], any(e.startswith("drift") for e in r["events"]), r.get("drift_times")))
        if i % 200 == 199:
            m = stream.Monitor(c, json.loads(json.dumps(m.s)))  # a restart must change nothing
    return name, pd.DataFrame(rows, columns=["status", "rms_times", "line_db", "problem", "drift", "drift_times"])


if __name__ == "__main__":
    xj, ims = N.setup()
    off, onset = {}, {f"{r.rig.lower()}-{r.name}": r.onset for r in xj + ims}
    for r in xj + ims:
        (a, la), (b, lb) = N.limits("RMS", xj, r), N.limits(N.LINE, xj, r)
        cau = a > la
        cau[:r.n0] = False
        off[f"{r.rig.lower()}-{r.name}"] = (np.exp(a), b, cau, cau & (b > lb))
    rows = []
    with ProcessPoolExecutor(16) as ex:
        for name, d in ex.map(run, sorted(CONFIG, key=lambda n: -len(off[n][0]))):
            rms, line, cau, alarm = off[name]
            ok = d.rms_times.notna().to_numpy()
            on, act = d.status.isin(["caution", "alarm"]).to_numpy(), (d.status == "alarm").to_numpy()
            first = lambda v: int(np.flatnonzero(v)[0]) if v.any() else -1  # noqa: E731
            rows.append({"machine": name, "recordings": len(d), "refused": int(d.problem.notna().sum()), "why": "; ".join(sorted(set(d.problem.dropna())))[:80], "caution_differs": int((on != cau).sum()), "alarm_differs": int((act != alarm).sum()),
                         "first_caution": first(on), "drift_events": int(d.drift.sum()), "first_drift": first(d.drift.to_numpy()), "damage_began": onset[name], "first_alarm": first(act), "first_alarm_offline": first(alarm), "worst_rms_gap": np.abs(d.rms_times[ok] / rms[ok] - 1).max(), "worst_line_gap_db": np.abs(d.line_db[ok] - line[ok]).max()})
    t = pd.DataFrame(rows).sort_values("machine")
    t.to_csv("reports/tables/stream_check.csv", index=False, float_format="%.3g")
    print(t.to_string())
