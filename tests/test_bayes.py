import numpy as np
import pytest
from scipy.integrate import quad
from scipy.stats import weibull_min

from bvib import bayes as B
from bvib import decision as C
from bvib import intervals as I

LIVES = [np.array([0.9, 2.0, 2.1, 2.6, 2.7]), np.array([1.9, 6.2, 25.2, 41.6, 42.3])]


def test_scale_is_integrated_out():
    x = LIVES[0]
    by_hand = [quad(lambda s: weibull_min(k, scale=np.exp(s)).pdf(x).prod(), -8, 12, limit=400)[0] for k in (0.8, 1.5, 3.0)]
    got = np.exp(np.interp([0.8, 1.5, 3.0], B.K, B.loglik([x]) - np.log(x).sum()))
    assert got == pytest.approx(by_hand, rel=1e-3)


def test_one_bearing_at_a_load_says_nothing_about_shape():
    assert np.ptp(B.loglik([np.array([7.0])])) < 1e-9
    assert B.alone(LIVES + [np.array([300.0])]) == pytest.approx(B.alone(LIVES))


def test_flat_prior_agrees_with_the_exact_interval():
    assert B.quantile(B.alone(LIVES), [0.05, 0.95]) == pytest.approx(I.shape_interval(*LIVES), rel=0.1)


def test_rigs_forced_alike_share_everything():
    two = [LIVES, [4 * LIVES[0]]]
    tight = B.together(two, 0, B.Prior(1.3, 50, 1e-3))
    assert B.quantile(tight, [0.1, 0.5, 0.9]) == pytest.approx(B.quantile(B.alone(two[0] + two[1]), [0.1, 0.5, 0.9]), rel=0.03)


def test_range_holds_the_truth_when_the_prior_is_right():
    rng, held = np.random.default_rng(0), []
    for _ in range(250):
        common = np.exp(np.log(1.1) + 0.35 * rng.standard_normal())
        k = common * np.exp(abs(0.3 * rng.standard_normal()) * rng.standard_normal(3))
        rigs = [[s * rng.weibull(v, 5) for s in (1, 5)] for v in k]
        lo, hi = B.quantile(B.together(rigs, 0, B.Prior(1.1, 0.35, 0.3)), [0.05, 0.95])
        held.append(lo < k[0] < hi)
    assert np.mean(held) == pytest.approx(0.9, abs=0.05)


def test_best_age_with_plenty_of_lives_is_the_textbook_one():
    x = 4 * np.random.default_rng(1).weibull(2.5, 3000)
    ages = np.append(np.geomspace(0.2, 20, 200), 1e9)
    assert B.best_age(x, B.alone([x]), 10, ages) == pytest.approx(C.best_age(2.5, 4, 10), rel=0.1)
    assert B.best_age(x, B.alone([x]), 1.05, ages) > x.max()                   # a failure that costs hardly more than a change is worth waiting for


def test_best_age_matches_brute_force_when_lives_are_few():
    x, rng, ages = LIVES[1], np.random.default_rng(0), np.array([3.0, 8.0, 20.0, 60.0, 1e9])
    p = B.alone(LIVES)
    k = rng.choice(B.K, 1500, p=p)
    scale = ((x[:, None]**k).sum(0) / rng.gamma(len(x), 1, 1500))**(1 / k)
    cost = np.zeros(len(ages))
    for a, b in zip(k, scale):
        t = np.minimum(b * rng.weibull(a, 1500)[:, None], ages)
        cost += (1 + 9 * (t < ages).mean(0)) / t.mean(0)
    assert B.best_age(x, p, 10, ages) == ages[cost.argmin()]
