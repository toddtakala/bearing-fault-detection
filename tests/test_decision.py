import numpy as np
from scipy.stats import weibull_min

from bvib import decision as C


def book(b1, b2):
    return C.DelayTime(weibull_min(b1), weibull_min(b2))


def test_matches_the_books_worked_example():
    # Aven and Jensen, section 5.5.1: Cp 400, Cc 1000, CI 100, discount 0.4. Their formula charges the inspection that finds the fault, but
    # their printed numbers don't, so it is taken off Cp here (docs/decision.md).
    d = book(2, 3)
    T = np.linspace(0.3, 2.5, 441)
    c = np.array([d.cost(t, 100, 300, 1000, 0.4) for t in T])
    assert abs(T[c.argmin()] - 1.1511) < 0.02 and abs(c.min() - 804.04) < 3
    assert abs(d.cost(0.975, 100, 300, 1000, 0.4) - 813.55) < 2
    assert abs(C.failure_within(d, 0.975, 2, np.random.default_rng(0)) - 0.2) < 0.01


def test_matches_the_books_extreme_example():
    d = book(20, 30)
    T = np.linspace(1.6, 2.0, 81)
    c = np.array([d.cost(t, 100, 300, 1000, 0.4) for t in T])
    assert abs(T[c.argmin()] - 1.79) < 0.03 and abs(c.min() - 397.68) < 2


def test_simulation_agrees_with_theory_and_errors_cost_money():
    d, rng = book(2, 3), np.random.default_rng(0)
    exact = d.cost(0.8, 0.02, 1, 10)
    assert abs(C.simulate(d, 0.8, 0.02, 1, 10, rng, 200000) / exact - 1) < 0.02
    assert C.simulate(d, 0.4, 0.02, 1, 10, rng, detect=0.5) > C.simulate(d, 0.4, 0.02, 1, 10, rng)
    assert C.simulate(d, 0.4, 0.02, 1, 10, rng, false=0.1) > C.simulate(d, 0.4, 0.02, 1, 10, rng)


def test_replay_by_hand():
    h = np.arange(11.0)
    b = C.Life("b", h, h >= 6, True, 5)
    assert C.outcome(b, 1).tolist() == [1, 0, 7, 0]          # seen at 6, changed at 7
    assert C.outcome(b, 4).tolist() == [0, 1, 10, 0]         # too late
    assert C.outcome(C.Life("c", h, h > 99, False, 5), 1).tolist() == [0, 0, 10, 0]
    o = C.outcome(b, 0, every=4, phases=2)                   # rounds at 1, 5, 9 and at 3, 7
    assert o.tolist() == [1, 0, 8, 2.5]
    assert C.age_change(b, 4).tolist() == [1, 0, 4, 0]
    assert C.rate([[1, 0, 5, 0], [0, 1, 5, 0]], 9) == 1.0


def test_second_look_by_hand():
    h = np.arange(11.0)
    on = np.isin(h, [1, 2, 3, 6, 7, 8])
    b = C.Life("b", h, on, True, 5)                                             # false alarm at 1-3, real from 5
    assert C.second_look(b, 1, 2).tolist() == [1, 0, 7, 3]                      # looks at 1 and 3 say healthy, 6 finds it
    assert C.second_look(b, 5, 2).tolist() == [0, 1, 10, 3]                     # found, but too late
    o = C.second_look(b, 1, 2, power=0.5)                                       # looks at 6 and 8, each a coin toss
    assert np.allclose(o, [0.75, 0.25, 0.5 * 7 + 0.25 * 9 + 0.25 * 10, 0.5 * 3 + 0.5 * 4])
    assert C.second_look(b, 1, 2, wrong=1).tolist() == [1, 0, 2, 1]
    assert C.second_look(C.Life("c", h, on, False, 5), 1, 2).tolist() == [0, 0, 10, 4]


def test_two_levels_by_hand():
    h = np.arange(41.0)
    caution, both = np.isin(h, [2, 20, 21, 22, 23]), h == 23
    b = C.Life("b", h, both, True, 18)
    assert C.two_levels(b, caution, 5, 1).tolist() == [1, 0, 25, 2]             # ready at 25; the first caution lapsed
    assert C.two_levels(b, caution, 2, 1).tolist() == [1, 0, 24, 2]             # ready already
    assert C.two_levels(b, caution, 30, 1).tolist() == [0, 1, 40, 2]


def test_threshold_model_reduces_to_delay_time_and_failure_chance_agrees():
    d = C.DelayTime(weibull_min(2), weibull_min(3), 100000)
    c, f = C.threshold_cost(d, [0], 0.8, 0.02, 1, 10)
    assert abs(c / d.cost(0.8, 0.02, 1, 10) - 1) < 0.02 and abs(f - d.failure(0.8)) < 0.01
    assert C.threshold_cost(d, [0.5], 0.8, 0.02, 1, 10)[1] > f                  # waiting longer means more failures


def test_luck_is_certain_when_every_bearing_is_the_same():
    good, base = np.array([[1, 0, 9, 0]] * 3), np.array([[0, 1, 10, 0]] * 3)
    assert C.luck(good, base, 5, 10, np.random.default_rng(0), 200) == 1


def test_best_age_is_the_cheapest_and_needs_wear_out():
    assert C.best_age(0.8, 5, 10) == np.inf and C.best_age(1.0, 5, 10) == np.inf
    a, x = C.best_age(2.5, 4, 10), weibull_min(2.5, scale=4).rvs(200000, random_state=0)
    cost = {t: (1 + 9 * (x <= t).mean()) / np.minimum(x, t).mean() for t in (0.7 * a, a, 1.4 * a)}
    assert min(cost, key=cost.get) == a and a < 4
