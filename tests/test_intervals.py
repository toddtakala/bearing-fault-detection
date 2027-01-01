"""The interval methods, against known answers and against resampling done the slow way."""
import numpy as np
import pytest
from scipy.stats import weibull_min

from bvib import intervals as I


def rows(n=15, seed=0, missed=2):
    rng = np.random.default_rng(seed)
    life, use = np.exp(rng.standard_normal(n)), rng.beta(8, 1, n)
    lost = np.arange(n) < missed
    return np.stack([np.where(lost, 10, 1), life * np.where(lost, 1, use), np.ones(n), life], -1)


def ratio(v):
    return v[:, 0].sum() * v[:, 3].sum() / (v[:, 1].sum() * v[:, 2].sum())


def test_percentile_method_is_the_bootstrap_the_study_used_before():
    v, rng = rows(), np.random.default_rng(1)
    slow = [ratio(v[rng.integers(0, 15, 15)]) for _ in range(20000)]
    assert np.allclose(I.cost_interval(v, "percentile", I.weights(15, 20000)), np.quantile(slow, [0.05, 0.95]), rtol=0.02)


def test_standard_errors_on_a_resample_match_the_direct_calculation():
    v, w = rows(), I.weights(15, 5, 3)
    r, g = I._resampled(v, w)
    s = I._resampled_se(v, g / r[:, None], w)
    for i in range(5):
        x = np.repeat(v, w[i].astype(int), axis=0)
        assert s[i] == pytest.approx(I.se(I.log_cost(x)[1]))


def test_no_missed_failure_in_the_sample_does_not_mean_none_ever():
    v = rows(6, missed=0)
    v[:, 1] = 0.95 * v[:, 3]                                                   # every failure caught, at a tenth of its price
    assert I.miss_limits(0, 6)[1] == pytest.approx(1 - 0.05**(1 / 6))          # 39%
    assert I.cost_interval(v, "percentile")[1] / 10 < 0.11
    assert I.cost_interval(v, "misses")[1] / 10 > 0.4
    assert I.cost_interval(v, "misses")[0] / 10 >= 0.1                         # a planned change each is the least it can cost


def test_misses_are_counted_at_the_price_of_a_failure():
    v = rows(15, missed=3)
    v[:3, 0] = 50
    share, k, n = I._with_misses(v, np.array(3 / 15), 50)
    assert (k, n) == (3, 15) and share == pytest.approx(ratio(v))              # the sample's own share gives the sample's own cost


def test_an_alarm_compared_with_itself_shows_no_change():
    for how in ("percentile", "t", "boot-t"):
        assert np.allclose(I.cost_change_interval(rows(), rows(), how), 0)


def test_percentile_intervals_are_the_textbook_order_statistics():
    x = np.arange(1, 16.0)
    assert I.percentile_interval(x, 0.5) == (4, 12)                            # n = 15, at least 90%
    assert I.percentile_interval(x, 0.9)[1] == np.inf                          # 15 bearings can't bound the 90th percentile
    assert I.percentile_interval(x, 0.1)[0] == 0


def test_a_class_that_was_all_right_still_has_an_interval():
    ones = [np.ones(6), np.ones(5), np.ones(6)]
    assert I.balanced_interval(ones, "t")[0] == 1
    assert I.balanced_interval(ones, "plus two")[0] < 0.9


def test_weibull_shape_matches_scipy():
    x = weibull_min(0.8).rvs(200, random_state=0)
    assert I.weibull_shape(x) == pytest.approx(weibull_min.fit(x, floc=0)[0], rel=1e-3)
    lo, hi = I.shape_interval(x)
    assert lo < 0.8 < hi


def test_one_shape_for_groups_with_their_own_scales():
    rng = np.random.default_rng(1)
    g = [s * rng.weibull(1.6, 400) for s in (2, 6, 30)]
    assert I.weibull_shape(g[0]) == pytest.approx(weibull_min.fit(g[0], floc=0)[0], rel=1e-3)
    assert I.weibull_shape(*g) == pytest.approx(1.6, rel=0.06)
    assert I.weibull_shape(*g) == pytest.approx(I.weibull_shape(g[0], 7 * g[1], g[2] / 9), rel=1e-9)     # units don't matter
    assert I.weibull_shape(np.concatenate(g)) < 1                                                       # pooled, wear-out is hidden


def test_grouped_shape_interval_holds_the_truth():
    rng = np.random.default_rng(2)
    g = [s * rng.weibull(1.6, (1500, 5)) for s in (2, 6, 30)]
    lo, hi = I.shape_interval(*g, reps=6000)
    assert np.mean((lo < 1.6) & (1.6 < hi)) == pytest.approx(0.9, abs=0.025)
    assert np.mean(I.shape_centered(*g, reps=6000) > 1.6) == pytest.approx(0.5, abs=0.04)


def test_groups_differ_only_when_they_do():
    rng = np.random.default_rng(3)
    u = [rng.weibull(1.6, 5) for _ in range(3)]
    assert I.groups_differ([s * v for s, v in zip((2, 12, 90), u)], reps=3000)[1] < 0.01
    false = [I.groups_differ(list(rng.weibull(0.8, (3, 5))), w, reps=400, seed=i)[1] < 0.1 for i in range(150) for w in ("scale", "shape")]
    assert np.mean(false[::2]) == pytest.approx(0.1, abs=0.07) and np.mean(false[1::2]) == pytest.approx(0.1, abs=0.07)
