import numpy as np
import pytest

import failure_modes as F
from bvib import intervals as I


def test_shape_without_suspensions_is_the_studys_own():
    rng = np.random.default_rng(0)
    lives = [s * rng.weibull(1.6, 6) for s in (1, 5, 20)]
    assert F.shape([(x, np.ones(6)) for x in lives]) == pytest.approx(float(I.weibull_shape(*lives)), rel=1e-4)


def test_suspensions_are_used():
    """Lives cut off at a fixed time give the shape back when the cut ones count as suspensions, and a wrong one when they count as failures."""
    x = 10 * np.random.default_rng(1).weibull(2, 20000)
    t, e = np.minimum(x, 8), (x < 8).astype(float)
    assert F.shape([(t, e)]) == pytest.approx(2, abs=0.05)
    assert F.shape([(t, np.ones(t.size))]) > 2.3
