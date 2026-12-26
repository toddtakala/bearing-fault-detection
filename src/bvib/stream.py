"""The Phase 2 alarm, one recording at a time, for a live stream. Needs only NumPy and SciPy.

`Monitor` holds one machine. It learns the machine's own baseline from its first recordings, then compares the median of the last five with fixed limits:
overall vibration alone is a caution, and vibration with the fault line (2-6 kHz) is an alarm. A recording that fails a sensor check is reported and not scored.
Its state is a small dict, so a restarted detector carries on where it stopped.
"""
import json
import struct

import numpy as np

from bvib import features
from bvib.geometry import Bearing

SMOOTH = 5
GAP = 10  # recordings an alarm must stay off before it counts as a new one
SLOW = 50  # normal recordings whose median shows a slow drift


def pack(header, x):
    """One recording as bytes: header length, header, then float32 samples x sensors."""
    x = np.asarray(x, "<f4")
    h = json.dumps(header | {"shape": x.shape}).encode()
    return struct.pack("<I", len(h)) + h + x.tobytes()


def unpack(b):
    """Header and samples. A payload cut short keeps the whole rows that arrived."""
    n, = struct.unpack_from("<I", b)
    h = json.loads(b[4:4 + n])
    k = h["shape"][1]
    body = b[4 + n:]
    x = np.frombuffer(body[:len(body) // (4 * k) * 4 * k], "<f4").reshape(-1, k)
    return h, x.astype(float)


def sensor_problem(x, expected, usual_rms=None):
    """Why a recording shouldn't be scored, or None."""
    if len(x) < expected:
        return f"{expected - len(x)} of {expected} samples missing"
    if not np.isfinite(x).all():
        return "values that aren't numbers"
    for i, c in enumerate((x - x.mean(0)).T):
        rms = np.sqrt((c**2).mean())
        if rms < 1e-9 or (usual_rms is not None and rms < 0.05 * usual_rms[i]):
            return f"sensor {i + 1} is flat"
        # Clipping leaves many samples on the same extreme value. A clean signal touches its peak once or twice.
        if max((x[:, i] == x[:, i].max()).sum(), (x[:, i] == x[:, i].min()).sum()) > max(20, 0.002 * len(x)):
            return f"sensor {i + 1} is clipping"
    return None


def indicators(x, fs, shaft_hz, bearing):
    """log RMS and the stronger race's line (dB) for each sensor: the same numbers as features.extract, without the features the alarm doesn't use."""
    out = []
    for c in x.T:
        c, X, n = features.prepare(c)
        z, fe = features.band_signal(X, n, fs, 2000, min(6000, fs / 2))
        o, a = features.envelope_spectrum(z, fe, shaft_hz, features.BLOCK_REVS)
        out.append([np.log(np.sqrt((c**2).mean())), max(features.line_strength(o, a, bearing.orders[k]) for k in ("bpfo", "bpfi"))])
    return np.array(out)


class Monitor:
    def __init__(self, config, state=None):
        """config: fs, samples, shaft_hz, baseline (recordings), limits {rms, line}, bearing {n, d, D, angle}."""
        self.c, self.bearing = config, Bearing(name="", **config["bearing"])
        self.s = state or {"last": -1, "seen": 0, "start": [], "base": None, "recent": [], "off": {"caution": GAP + 1, "alarm": GAP + 1}, "counts": {}}

    def step(self, rec, x):
        """Result for one recording, or None if it was already handled. `events` lists what is new and worth telling someone."""
        s, c = self.s, self.c
        if rec <= s["last"]:
            return None
        missed, s["last"] = rec - s["last"] - 1, rec
        events = [f"{missed} recordings never arrived"] if missed else []
        out = {"rec": rec, "status": "learning", "rms_times": None, "line_db": None, "problem": None, "events": events}
        usual = np.exp(np.array(s["base"])[:, 0]) if s["base"] else None
        out["problem"] = sensor_problem(x, c["samples"], usual)
        if out["problem"]:
            if not s.get("bad"):
                events.append("sensor problem: " + out["problem"])
            s["bad"] = True
            return out | {"status": "sensor problem"}
        if s.pop("bad", False):
            events.append("sensor back to normal")
        return self.assess(indicators(x, c["fs"], c["shaft_hz"], self.bearing), out)

    def assess(self, v, out):
        """The decision, from one recording's indicators (sensors x [log RMS, line dB])."""
        s, c, events = self.s, self.c, out["events"]
        s["seen"] += 1
        s["recent"] = (s["recent"] + [v.tolist()])[-SMOOTH:]
        if s["base"] is None:
            s["start"].append(v.tolist())
            if len(s["start"]) == c["baseline"]:
                s["base"], s["start"] = np.median(s["start"], axis=0).tolist(), []
            return out
        rms, line = np.median(np.array(s["recent"]) - np.array(s["base"]), axis=0).max(0)
        caution = bool(rms > c["limits"]["rms"])
        alarm = caution and bool(line > c["limits"]["line"])
        for name, on in (("caution", caution), ("alarm", alarm)):
            if on and s["off"][name] >= GAP:
                events.append(name)
                s["counts"][name] = s["counts"].get(name, 0) + 1
            s["off"][name] = 0 if on else s["off"][name] + 1
        if not caution:
            self.drift(v, events)
        out |= {"drift_times": s.get("drift"), "counts": dict(s["counts"]), "scored": s["seen"]}
        return out | {"status": "alarm" if alarm else "caution" if caution else "normal", "rms_times": float(np.exp(rms)), "line_db": float(line)}

    def drift(self, v, events):
        """Has normal running slowly moved away from the baseline? Then the limits mean something else than when they were set.

        True when the median log RMS of the last SLOW normal recordings is over half the caution limit away from the baseline, up or down, on any sensor.
        """
        s = self.s
        s["slow"] = (s.get("slow", []) + [v[:, 0].round(5).tolist()])[-SLOW:]
        if len(s["slow"]) < SLOW:
            return
        move = np.median(s["slow"], axis=0) - np.array(s["base"])[:, 0]
        move = float(move[np.abs(move).argmax()])
        on = abs(move) > self.c["limits"]["rms"] / 2
        if on and not s.get("drifting"):
            events.append(f"drift: normal running is now {np.exp(move):.2f} times the baseline")
            s["counts"]["drift"] = s["counts"].get("drift", 0) + 1
        s["drifting"], s["drift"] = on, float(np.exp(move))
