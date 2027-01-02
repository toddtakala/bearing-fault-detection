import pytest

import economics as E

X = 12, 3, 94.1, 153.6, 15


def test_cost_equals_running_to_failure_at_break_even():
    for k in (1, 2):
        assert E.share(*X, E.break_even(*X, k), k) == pytest.approx(1)


def test_a_dearer_change_raises_break_even_in_proportion():
    assert E.break_even(*X, 3) == pytest.approx(3 * E.break_even(*X))


def test_never_acting_costs_the_same_as_running_to_failure():
    assert E.share(0, 15, 153.6, 153.6, 15, 10) == pytest.approx(1)


def test_an_alarm_with_no_skill_still_beats_running_to_failure_when_failures_are_dear():
    """Changed halfway on average, so a planned change each half life against a failure each life: 2 / r."""
    assert E.random_alarm([100.0] * 400, r=10, reps=2000).mean() == pytest.approx(0.2, abs=0.005)
