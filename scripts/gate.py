"""May this detector be released? Repeats the Phase 2 held-out evaluation through the streaming code and compares it with fixed targets.

    python scripts/gate.py            # needs only data/gate/indicators.parquet, so it runs without the raw recordings
    python scripts/gate.py --export   # rebuilds that table from data/processed (after a deliberate change to the features)

Every XJTU-SY bearing is judged with limits learned from the other 14, and IMS with limits from XJTU-SY alone. The limits shipped in edge/machines.json must be those same ones,
so a limit that has seen its own bearing can't be released. Exits with an error if any target is missed.
"""
import json
import sys
from dataclasses import dataclass

import numpy as np
import pandas as pd

from bvib import detect as D
from bvib import io, stream

TABLE = io.ROOT / "data/gate/indicators.parquet"
# What Phase 2 achieved (docs/detection.md). A release may do better, not worse.
TARGETS = {"XJTU": {"caution_caught": 14, "alarm_caught": 13, "caution_false_per_1000": 2.36, "alarm_false_per_1000": 0.95}, "IMS": {"caution_caught": 4, "alarm_caught": 4, "alarm_false": 0}}


@dataclass
class Rec:
    name: str
    rig: str
    fault: str
    v: np.ndarray  # recordings x sensors x (log RMS, line dB)
    onset: int = 0

    @property
    def n0(self):
        return D.N0[self.rig]

    def score(self, k):
        return D.smooth(self.v[..., k] - np.median(self.v[:self.n0, :, k], axis=0))


def export():
    rows = []
    for r, name, key in (("xjtu", "minute", ["bearing"]), ("ims", "time", ["test", "bearing"])):
        d = pd.read_parquet(io.ROOT / f"data/processed/features_{r}.parquet")
        sensor = "sensor" if r == "xjtu" else "channel"
        d = d.assign(line_db=d[["f_bpfo", "f_bpfi"]].max(axis=1), log_rms=np.log(d["rms"]))
        for k, g in d.groupby(key):
            b = k[0][7:] if r == "xjtu" else f"{k[0]}-{k[1]}"
            g = g.sort_values([name, sensor])
            rows.append(pd.DataFrame({"machine": f"{r}-{b}", "rec": g[name].rank(method="dense").astype("int32") - 1, "sensor": g[sensor].rank(method="dense").astype("int8") - 1,
                                      "log_rms": g.log_rms.astype("float32"), "line_db": g.line_db.astype("float32")}))
    TABLE.parent.mkdir(exist_ok=True)
    pd.concat(rows).to_parquet(TABLE, index=False, compression="zstd")


def load():
    out = []
    for m, g in pd.read_parquet(TABLE).groupby("machine"):
        rig, b = m.split("-", 1)
        fault = D.XJTU_FAULTS[b] if rig == "xjtu" else io.IMS_FAULTS.get(tuple(map(int, b.split("-"))), "")
        v = np.stack([g.pivot(index="rec", columns="sensor", values=c).to_numpy(float) for c in ("log_rms", "line_db")], -1)
        r = Rec(b, rig.upper(), fault, v)
        r.onset = D.broken_stick((v[..., 0] - np.median(v[:r.n0, :, 0], axis=0)).mean(1), r.n0)
        out.append(r)
    for r in out:
        if not r.fault:
            r.onset = min(q.onset for q in out if q.rig == r.rig and q.fault and q.name[0] == r.name[0])
    return out


def main():
    recs = load()
    xj = [r for r in recs if r.rig == "XJTU"]
    shipped, bad, rows = json.loads((io.ROOT / "edge/machines.json").read_text()), [], []
    for r in recs:
        train = [q for q in xj if q is not r]
        limits = {k: float(D.choose_limit([q.score(i) for q in train], train)) for i, k in enumerate(("rms", "line"))}
        c = shipped[f"{r.rig.lower()}-{r.name}"]
        if not all(np.isclose(limits[k], c["limits"][k], atol=1e-4) for k in limits):
            bad.append(f"{r.name}: shipped limits {c['limits']} are not the held-out ones {limits}")
        m, status = stream.Monitor(c), []
        for v in r.v:
            if m.s["base"] is None:  # the learning phase of Monitor.step
                m.s["start"].append(v.tolist())
                m.s["recent"] = (m.s["recent"] + [v.tolist()])[-stream.SMOOTH:]
                if len(m.s["start"]) == c["baseline"]:
                    m.s["base"] = np.median(m.s["start"], axis=0).tolist()
                status.append("learning")
                continue
            status.append(m.assess(v, {"events": []})["status"])
        s, row = np.array(status), {"rig": r.rig, "bearing": r.name, "fault": r.fault, "healthy": max(0, r.onset - r.n0)}
        for name, on in (("caution", np.isin(s, ["caution", "alarm"])), ("alarm", s == "alarm")):
            after = np.flatnonzero(on[r.onset:])
            row |= {f"{name}_caught": bool(r.fault) and len(after) > 0 and len(s) - 1 - r.onset - after[0] >= 2, f"{name}_false": len(D.episodes(on[:r.onset]))}
        rows.append(row)
    t = pd.DataFrame(rows)
    for rig, want in TARGETS.items():
        g = t[t.rig == rig]
        for k, limit in want.items():
            base = k.removesuffix("_per_1000")
            got = g[base].sum() * (1000 / g.healthy.sum() if k.endswith("1000") else 1)
            ok = got >= limit if k.endswith("caught") else got <= limit
            print(f"{'ok  ' if ok else 'FAIL'} {rig:5s} {k:24s} {got:6.2f}   target {'at least' if k.endswith('caught') else 'at most'} {limit}")
            if not ok:
                bad.append(f"{rig} {k}: {got:.2f}, target {limit}")
    if bad:
        sys.exit("Not releasable:\n  " + "\n  ".join(bad))
    print("Releasable.")


if __name__ == "__main__":
    export() if "--export" in sys.argv else main()
