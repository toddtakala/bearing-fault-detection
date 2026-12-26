import numpy as np
import pytest
import pandas as pd

from bvib import diagnose as G
from bvib import geometry as geo
from bvib import windows as W


def bearing_signal(fs, shaft, line, seconds=6, seed=0):
    """Impacts at a defect line ringing at 3 kHz, in noise."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(fs * seconds)) / fs
    x = rng.normal(0, 0.3 * np.sqrt(fs / 12000), t.size)  # the same noise per hertz at every rate
    for t0 in np.arange(0, seconds - 0.01, 1 / (line * shaft)):
        i = int(t0 * fs)
        s = t[i:i + int(0.006 * fs)] - t0
        x[i:i + s.size] += np.exp(-900 * np.clip(s, 0, None)) * np.sin(2 * np.pi * 3000 * s)
    return x


def test_common_format_removes_what_the_recorder_adds():
    fs = 48000
    t = np.arange(fs * 2) / fs
    low, high = np.sin(2 * np.pi * 1000 * t), np.sin(2 * np.pi * 15000 * t)
    a, b = W.common(low + high, fs), W.common(low, fs)
    assert a.size == 24000
    assert np.abs(a - b)[500:-500].max() < 0.01
    assert W.common(np.sin(2 * np.pi * 5700 * t), fs)[500:-500].std() < 0.01


def test_same_fault_gives_the_same_lines_at_any_sampling_rate():
    got = []
    for fs in (12000, 48000, 64000):
        w = W.split(W.common(bearing_signal(fs, 25, geo.PADERBORN.orders["bpfi"]), fs), 25)[0]
        f = W.window_features(w, 25, geo.PADERBORN)
        assert f["f_bpfi"] > f["f_bpfo"] + 6
        got.append(f["f_bpfi"])
    assert np.ptp(got) < 4


def test_every_class_and_bearing_weighs_the_same():
    y = np.array(["a"] * 10 + ["b"] * 4)
    b = np.array(["1"] * 9 + ["2"] + ["3"] * 4)
    w = G.weights(y, b)
    assert np.isclose(w[y == "a"].sum(), w[y == "b"].sum())
    assert np.isclose(w[b == "1"].sum(), w[b == "2"].sum())


def test_rule_names_the_stronger_line_and_keeps_quiet_below_the_limit():
    X = pd.DataFrame({"f_bpfo": [2, 3, 12, 11, 3, 4.], "f_bpfi": [3, 2, 4, 3, 12, 13.]})
    y = np.array(["healthy"] * 2 + ["outer"] * 2 + ["inner"] * 2)
    r = G.LineRule("f").fit(X, y, np.ones(6))
    assert (r.classes_[r.scores(X).argmax(1)] == y).all()


def test_splits_never_share_a_bearing_unless_they_say_so():
    from diagnose_faults import P, load, splits
    if not (P / "windows_cwru.parquet").exists():
        pytest.skip("needs data/processed")
    d = dict(zip(("CWRU", "Paderborn"), load()))
    for exp, _, _, a, tr, b, te in splits():
        shared = a == b and set(d[a].bearing[tr]) & set(d[b].bearing[te])
        assert bool(shared) == ("shuffled" in exp or "same bearings" in exp), exp
