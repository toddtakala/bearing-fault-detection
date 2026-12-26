import numpy as np
import pytest

from bvib import life as L


def simulate(rng, rate, k=0.1, level=2.0, n=40):
    """A bearing that follows the Bayesian model: about n recordings to failure whatever its rate."""
    dt = level / rate / n
    y = [0.3]
    while y[-1] < level:
        y.append(y[-1] + rate * dt + np.sqrt(k * rate * dt) * rng.normal())
    y = np.array(y)
    t = np.arange(len(y)) * dt
    return L.Path("s", "XJTU", t, y, np.column_stack([np.log(t + 0.01), y, y - y[0]]))


def fleet(seed, n=14):
    rng = np.random.default_rng(seed)
    return [simulate(rng, np.exp(rng.normal(0, 1))) for _ in range(n)]


def test_first_passage_matches_simulation():
    rng = np.random.default_rng(0)
    dt, n = 0.002, 1000
    y = np.cumsum(0.8 * dt + np.sqrt(0.5 * dt) * rng.normal(size=(4000, n)), axis=1)
    hit = np.maximum.accumulate(y, axis=1) >= 1
    for h in (0.5, 1, 2):
        assert abs(hit[:, int(h / dt) - 1].mean() - L.first_passage(1, 0.8, 0.5, h)) < 0.03


@pytest.mark.parametrize("model", [m for m in L.MODELS if m != "Boosting"])
def test_no_forecast_uses_later_recordings(model):
    p, *rest = fleet(1)
    m = L.MODELS[model]().fit(rest)
    i = len(p.y) // 2
    cut = L.Path("s", "XJTU", p.t[:i], p.y[:i], p.X[:i])
    assert np.allclose(m.predict(cut), m.predict(p)[:i])


def test_bayesian_interval_covers_when_the_model_is_true():
    got = []
    for seed in range(3):
        f = fleet(seed, 18)
        m = L.OwnRate().fit(f[:12])
        got += [L.score(p, m.predict(p))["covered"] for p in f[12:]]
    assert 0.8 < np.mean(got) <= 1


def test_score_is_right_on_a_known_case():
    p = fleet(2)[0]
    q = np.maximum(p.left, 1e-9)[:, None] * np.array([0.5, 0.8, 1, 1.25, 2])
    s = L.score(p, q)
    assert s["covered"] == 1 and s["within_2x"] == 1 and s["log_error"] < 1e-9


def test_two_signals_see_only_the_past_and_use_the_line():
    rng = np.random.default_rng(3)
    f = fleet(3)
    for p in f:  # a line that rises with the wear, 5 dB per unit
        p.X = np.column_stack([np.zeros((len(p.y), 5)), 5 * p.y + rng.normal(0, 0.2, len(p.y))])
    p, *rest = f
    m = L.TwoSignals().fit(rest)
    i = len(p.y) // 2
    assert np.allclose(m.predict(L.Path("s", "XJTU", p.t[:i], p.y[:i], p.X[:i])), m.predict(p)[:i])
    assert not np.allclose(m.predict(p), L.OwnRate().fit(rest).predict(p))


def test_calibration_repairs_an_overconfident_model():
    class Sure(L.NoSignal):
        def predict(self, p):
            q = super().predict(p)
            return q[:, 2:3] * (q / q[:, 2:3])**0.2
    got = {k: [] for k in ("sure", "calibrated")}
    for seed in range(4):
        f = fleet(seed, 24)
        for k, m in (("sure", Sure()), ("calibrated", L.Calibrated(Sure))):
            m.fit(f[:16])
            got[k] += [L.score(p, m.predict(p))["covered"] for p in f[16:]]
    assert np.mean(got["sure"]) < 0.6 and np.mean(got["calibrated"]) > 0.8


def test_risk_is_read_off_the_quantiles():
    q = np.array([[1, 2, 4, 8, 16.0]])
    assert np.allclose([L.risk(q, h)[0] for h in (1, 4, 16)], [0.05, 0.5, 0.95])
    assert L.risk(q, 0.1)[0] == 0.02 and L.risk(q, 100)[0] == 0.98


def test_risk_model_uses_only_the_past():
    t = np.arange(60.0) / 60
    p = L.Path("p", "XJTU", t, t**2, np.zeros((60, 1)))
    cut = L.Path("p", "XJTU", t[:40], p.y[:40], p.X[:40])
    m = L.RiskOnly(0.5).fit([p])
    assert np.allclose(m.predict(p)[:40], m.predict(cut))
