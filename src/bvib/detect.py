"""Alarms on run-to-failure records, using only what would be known at the time.

Each bearing is compared with its own first recordings (N0: 10 for XJTU-SY, 144 for IMS). A score is alarmed when the
median of the last 5 values passes its limit, which is 3 of the last 5. Limits come from other bearings' healthy running.
The onset of damage, which separates false alarms from true ones, is judged afterwards from the whole record.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from bvib import io

N0 = {"XJTU": 10, "IMS": 144, "FEMTO": 10, "FERRARA": 10}
SMOOTH = 5
TARGET = 1 / 1000  # false alarms per healthy recording allowed on the training bearings
INDICATORS = ["log_rms", "log_kurt", "log_crest", "f_line", "b_line"]
XJTU_FAULTS = {"1_1": "outer", "1_2": "outer", "1_3": "outer", "1_4": "cage", "1_5": "inner+outer", "2_1": "inner", "2_2": "outer",
               "2_3": "cage", "2_4": "outer", "2_5": "outer", "3_1": "outer", "3_2": "several", "3_3": "inner", "3_4": "inner", "3_5": "outer"}


@dataclass
class Record:
    name: str
    rig: str
    fault: str       # "" for an IMS bearing with no fault named
    hours: np.ndarray
    dev: np.ndarray  # recordings x sensors x indicators, less the bearing's own baseline
    vel: np.ndarray  # recordings x sensors, mm/s
    cage: np.ndarray  # recordings x sensors, cage line in dB less baseline
    races: np.ndarray  # recordings x sensors x (BPFO, BPFI), 2-6 kHz band, dB less baseline
    onset: int = 0
    onset_alt: int = 0

    @property
    def n0(self):
        return N0[self.rig]


def broken_stick(y, start):
    """Index where a flat line best turns into a rising one (least squares)."""
    i, n = np.arange(len(y)), len(y)
    best = (np.inf, n - 1)
    for k in range(start, n - 1, max(1, n // 1000)):
        r = np.maximum(0, i - k)
        b = ((r - r.mean()) * (y - y.mean())).sum() / ((r - r.mean())**2).sum()
        if b > 0:
            best = min(best, (((y - y.mean() - b * (r - r.mean()))**2).sum(), k))
    return best[1]


def lasting_rise(y, start, ratio=1.25):
    """First index from which at least 90% of the remaining values stay above `ratio` times the baseline."""
    up = y > np.log(ratio)
    share = np.cumsum(up[::-1])[::-1] / np.arange(len(y), 0, -1)
    ok = np.flatnonzero(up & (share >= 0.9) & (np.arange(len(y)) >= start))
    return int(ok[0]) if len(ok) else len(y) - 1


def _record(name, rig, fault, g, sensor, time, hours):
    cube = {c: g.pivot(index=time, columns=sensor, values=c).to_numpy() for c in [*INDICATORS, "vel", "ku_ftf", "f_bpfo", "f_bpfi"]}
    x = np.stack([cube[c] for c in INDICATORS], -1)
    n0 = N0[rig]
    dev = x - np.median(x[:n0], axis=0)
    y = dev[..., 0].mean(1)
    races = np.stack([cube[c] - np.median(cube[c][:n0], axis=0) for c in ("f_bpfo", "f_bpfi")], -1)
    return Record(name, rig, fault, hours, dev, cube["vel"], cube["ku_ftf"] - np.median(cube["ku_ftf"][:n0], axis=0), races,
                  broken_stick(y, n0), lasting_rise(y, n0))


def load_records():
    P = io.ROOT / "data/processed"

    def prep(rig, keys):
        d = pd.read_parquet(P / f"features_{rig}.parquet").merge(pd.read_parquet(P / f"velocity_{rig}.parquet"), on=keys)
        return d.assign(log_rms=np.log(d["rms"]), log_kurt=np.log(d["kurtosis"]), log_crest=np.log(d["crest"]),
                        f_line=d[["f_bpfo", "f_bpfi"]].max(axis=1), b_line=d[["b_bpfo", "b_bpfi"]].max(axis=1))

    out = []
    for b, g in prep("xjtu", ["bearing", "minute", "sensor"]).groupby("bearing"):
        out.append(_record(b[7:], "XJTU", XJTU_FAULTS[b[7:]], g, "sensor", "minute", np.sort(g.minute.unique()) / 60))
    for (t, b), g in prep("ims", ["test", "time", "channel"]).groupby(["test", "bearing"]):
        when = np.sort(g.time.unique())
        out.append(_record(f"{t}-{b}", "IMS", io.IMS_FAULTS.get((t, b), ""), g, "channel", "time", (when - when[0]) / np.timedelta64(1, "h")))
    # An IMS bearing with no named fault counts as healthy until the first failing bearing on its shaft turns.
    for r in out:
        if r.rig == "IMS" and not r.fault:
            mates = [m for m in out if m.rig == "IMS" and m.fault and m.name[0] == r.name[0]]
            r.onset, r.onset_alt = min(m.onset for m in mates), min(m.onset_alt for m in mates)
    return out


def smooth(s):
    """Median of the last 5 values, taking the worst sensor."""
    return pd.DataFrame(s).rolling(SMOOTH, min_periods=SMOOTH).median().max(axis=1).fillna(-np.inf).to_numpy()


def episodes(over, gap=10):
    """Starts of separate alarms: runs over the limit, joined when less than `gap` recordings apart."""
    i = np.flatnonzero(over)
    return i[np.r_[True, np.diff(i) > gap]] if len(i) else i


def false_alarms(score, r, limit, onset):
    return len(episodes(score[r.n0:onset] > limit))


def choose_limit(scores, records, alt=False, lasting=False):
    """Lowest limit whose false alarms on these bearings' healthy running stay within TARGET.

    False alarms are counted as separate episodes, so a limit low enough to be passed nearly all the time can count as few alarms and
    be accepted. With `lasting`, the limit is the lowest one from which every higher limit also meets the target, which closes that hole.
    """
    ends = [r.onset_alt if alt else r.onset for r in records]
    healthy = np.concatenate([s[r.n0:e] for s, r, e in zip(scores, records, ends)])
    allowed = TARGET * len(healthy)
    grid = np.unique(np.quantile(healthy[np.isfinite(healthy)], np.r_[np.linspace(0.5, 0.99, 50), np.linspace(0.99, 1, 200)]))
    ok = [sum(false_alarms(s, r, limit, e) for s, r, e in zip(scores, records, ends)) <= allowed for limit in (grid[::-1] if lasting else grid)]
    if lasting:
        bad = ok.index(False) if False in ok else len(ok)
        return float(grid[::-1][max(bad - 1, 0)])
    return float(grid[ok.index(True)]) if True in ok else float(grid[-1])


def follow(x, n0, window, lag, hold=np.inf):
    """Median of five less a baseline that moves, worst sensor. x is recordings x sensors, already less the first-recordings baseline.

    The baseline is the median of the last `window` accepted recordings, none newer than `lag` recordings ago. A recording taken
    while its sensor's score was over `hold` is not accepted, so the baseline stands still during an alarm.
    """
    m5 = pd.DataFrame(x).rolling(SMOOTH, min_periods=SMOOTH).median().to_numpy()
    out = np.full(x.shape, -np.inf)
    for s in range(x.shape[1]):
        kept, base, ok = list(x[:n0, s][np.isfinite(x[:n0, s])]), 0.0, np.ones(len(x), bool)
        for t in range(n0, len(x)):
            u = t - lag
            if u >= n0 and ok[u] and np.isfinite(x[u, s]):
                kept.append(x[u, s])
                base = float(np.median(kept[-window:]))
            if np.isfinite(m5[t, s]):
                out[t, s] = m5[t, s] - base
                ok[t] = out[t, s] <= hold
    return out.max(1)
