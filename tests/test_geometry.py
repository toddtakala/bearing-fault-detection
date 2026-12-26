import pytest

from bvib.geometry import CWRU_DE, CWRU_FE


# CWRU's own table: inner ring, outer ring, cage train, rolling element (which is 2 x BSF)
@pytest.mark.parametrize("bearing, table", [
    (CWRU_DE, (5.4152, 3.5848, 0.39828, 4.7135)),
    (CWRU_FE, (4.9469, 3.0530, 0.3817, 3.9874)),
])
def test_matches_published_cwru_multiples(bearing, table):
    o = bearing.orders
    assert (o["bpfi"], o["bpfo"], o["ftf"], o["bsf2"]) == pytest.approx(table, rel=2e-3)


def test_race_orders_sum_to_element_count():
    for b in (CWRU_DE, CWRU_FE):
        assert b.orders["bpfo"] + b.orders["bpfi"] == pytest.approx(b.n)


def test_femto_defect_orders():
    from bvib.geometry import FEMTO
    o = FEMTO.orders
    assert abs(o["bpfo"] - 5.611) < 0.002 and abs(o["bpfi"] - 7.389) < 0.002 and abs(o["bpfo"] + o["bpfi"] - 13) < 1e-9
