import numpy as np
import pandas as pd
import pytest

torch = pytest.importorskip("torch")
from bvib import network as N  # noqa: E402


def test_level_and_offset_are_removed():
    x = np.random.default_rng(0).normal(size=(3, 1000))
    assert np.allclose(N.scale(x), N.scale(50 * x + 7), atol=1e-5)


def test_scrambling_keeps_the_spectrum_and_loses_the_impacts():
    x = np.random.default_rng(0).normal(0, 0.05, (1, 8192))
    x[0, ::400] += 5
    y = N.scramble(x, np.random.default_rng(1))
    assert np.allclose(np.abs(np.fft.rfft(x))[0, 1:-1], np.abs(np.fft.rfft(y))[0, 1:-1])
    kurt = lambda v: ((v - v.mean())**4).mean() / v.var()**2  # noqa: E731
    assert kurt(x) > 50 and kurt(y) < 15


def test_it_learns_an_easy_problem_and_accepts_the_faster_rate():
    rng = np.random.default_rng(0)
    t = np.arange(12288) / 12000
    y = np.array(["high", "low"] * 20)
    x = np.stack([np.sin(2 * np.pi * (3000 if c == "high" else 800) * t) + rng.normal(0, 1, t.size) for c in y]).astype(np.float32)
    m, names, _ = N.fit(x, np.arange(30), y[:30], np.ones(30), steps=40)
    assert (names[N.scores(m, x, np.arange(30, 40)).argmax(1)] == y[30:]).all()
    assert N.net(3, 5)(torch.zeros(2, 1, 8192 * 5)).shape == (2, 3)


def test_reference_removes_a_rigs_own_level():
    from bvib.windows import LINES
    from diagnose_reference import rise
    d = pd.DataFrame(np.tile([[1.0], [3.0], [10.0], [30.0]], len(LINES)), columns=LINES).assign(setting=list("aabb"))
    ref = d.iloc[[0, 2]]
    assert rise(d, ref, ["setting"])[LINES[0]].tolist() == [0, 2, 0, 20]
