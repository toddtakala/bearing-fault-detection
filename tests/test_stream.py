import json

import numpy as np

from bvib import features, stream
from bvib import geometry as geo

CONFIG = {"fs": 25600, "samples": 32768, "shaft_hz": 35.0, "baseline": 10, "limits": {"rms": 0.3, "line": 5}, "bearing": {"n": 8, "d": 7.92, "D": 34.55, "angle": 0}}


def recording(seed, fault=0.0, loud=1.0):
    """Noise on two sensors, with outer race impacts ringing at 3.5 kHz."""
    rng, t = np.random.default_rng(seed), np.arange(32768) / 25600
    x = rng.normal(0, loud, (32768, 2))
    for k in np.arange(0, t[-1], 1 / (geo.XJTU.orders["bpfo"] * 35)):
        i = t >= k
        x[i] += (fault * np.exp(-900 * (t[i] - k)) * np.sin(2 * np.pi * 3500 * (t[i] - k)))[:, None]
    return x


def test_message_survives_the_trip_and_a_short_one_is_noticed():
    x = recording(0)
    b = stream.pack({"rec": 3}, x)
    h, y = stream.unpack(b)
    assert h["rec"] == 3 and np.allclose(x, y, atol=1e-6)
    _, z = stream.unpack(b[:-1001])
    assert "samples missing" in stream.sensor_problem(z, 32768)


def test_same_numbers_as_the_offline_features():
    x = recording(1, fault=3)
    v = stream.indicators(x, 25600, 35.0, geo.XJTU)
    f = features.extract(x[:, 0], 25600, 35.0, geo.XJTU)
    assert np.allclose(v[0], [np.log(f["rms"]), max(f["f_bpfo"], f["f_bpfi"])])


def test_caution_then_alarm_and_a_restart_or_repeat_changes_nothing():
    xs = [recording(i) for i in range(20)] + [recording(20 + i, loud=1.6) for i in range(8)] + [recording(40 + i, fault=9, loud=1.6) for i in range(8)]
    a, b, ra, rb = stream.Monitor(CONFIG), stream.Monitor(CONFIG), [], []
    for i, x in enumerate(xs):
        ra.append(a.step(i, x))
        rb.append(b.step(i, x))
        assert b.step(i, x) is None                                   # the broker may send a message twice
        b = stream.Monitor(CONFIG, json.loads(json.dumps(b.s)))
    assert ra == rb
    events = [(r["rec"], e) for r in ra for e in r["events"]]
    assert events == [(22, "caution"), (30, "alarm")]                 # the third of the last five settles it


def test_sensor_problems_are_reported_once_and_not_scored():
    m = stream.Monitor(CONFIG)
    for i in range(12):
        m.step(i, recording(i))
    flat, clipped = recording(12), np.clip(recording(13, loud=2), -1.5, 1.5)
    flat[:, 1] = 0
    r = [m.step(12, flat), m.step(13, clipped), m.step(15, recording(15))]
    assert [x["status"] for x in r] == ["sensor problem", "sensor problem", "normal"]
    assert r[0]["events"] == ["sensor problem: sensor 2 is flat"] and r[1]["events"] == [] and "clipping" in r[1]["problem"]
    assert r[2]["events"] == ["1 recordings never arrived", "sensor back to normal"]


def test_slow_drift_is_noticed_once_without_an_alarm():
    m, events = stream.Monitor(CONFIG), []
    rng = np.random.default_rng(0)
    for i in range(260):
        level = 0.0 if i < 60 else min(0.2, (i - 60) * 0.004)      # settles 0.2 up: over half the limit of 0.3, under the limit
        out = {"events": []}
        v = np.array([[level + rng.normal(0, 0.02), 0.0]])
        if m.s["base"] is None:
            m.s["start"].append(v.tolist())
            m.s["base"] = v.tolist() if len(m.s["start"]) == 10 else None
            continue
        r = m.assess(v, out)
        events += [(i, e) for e in r["events"]]
    assert len(events) == 1 and events[0][1].startswith("drift") and 90 < events[0][0] < 160
    assert m.s["counts"] == {"drift": 1}


def test_indicators_have_not_changed():
    """The release gate scores stored indicators, so a change in how they are computed has to show up here.
    If it is deliberate: run scripts/gate.py --export and the Phase 2 evaluation again, then update these numbers."""
    assert np.allclose(stream.indicators(recording(1, fault=3), 25600, 35.0, geo.XJTU), [[0.113973, 26.983962], [0.112907, 25.948715]], atol=1e-3)
    assert np.allclose(stream.indicators(recording(2), 25600, 35.0, geo.XJTU), [[-0.000300, 6.185015], [-0.005732, 5.806509]], atol=1e-3)
