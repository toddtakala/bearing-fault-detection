import pytest

from bvib.geometry import CWRU_DE, CWRU_FE, FERRARA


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


def test_ferrara_orders_match_the_data_paper():
    # Table 3 of the data paper, at a shaft speed of 40 Hz
    f = FERRARA.frequencies(40)
    assert abs(f["bpfo"] - 195.8) < 0.1 and abs(f["bpfi"] - 284.2) < 0.1
    assert abs(f["ftf"] - 16.3) < 0.1 and abs(f["bsf"] - 103.2) < 0.1

