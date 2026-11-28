from parceljanitor.locker_load.derivations import locker_derive,locker_scaled_inputs
from parceljanitor.spillover_plan.service import locker_demand_and_limits

import pytest

locker_READINGS = (21.0, 19.0, 26.0, 8.5)


def test_overstay_pressure_at_working_midpoint():
    locker_actual = locker_derive(locker_READINGS)[4]
    assert locker_actual == pytest.approx(0.25)
    assert locker_scaled_inputs(locker_READINGS)[0] == pytest.approx(0.5)
    assert locker_derive(locker_READINGS)[0] == pytest.approx(0.5)

def test_saturated_cells_at_working_midpoint():
    locker_actual = locker_derive(locker_READINGS)[5]
    assert locker_actual == pytest.approx(0.25)
    assert locker_scaled_inputs(locker_READINGS)[1] == pytest.approx(0.5)
    assert locker_derive(locker_READINGS)[1] == pytest.approx(0.5)

def test_arrival_overlap_at_working_midpoint():
    locker_actual = locker_derive(locker_READINGS)[6]
    assert locker_actual == pytest.approx(0.0)
    assert locker_scaled_inputs(locker_READINGS)[2] == pytest.approx(0.5)
    assert locker_derive(locker_READINGS)[2] == pytest.approx(0.5)

def test_notice_decay_at_working_midpoint():
    locker_actual = locker_derive(locker_READINGS)[7]
    assert locker_actual == pytest.approx(0.25)
    assert locker_scaled_inputs(locker_READINGS)[3] == pytest.approx(0.5)
    assert locker_derive(locker_READINGS)[3] == pytest.approx(0.5)


def test_spillover_plan_independent_dimension_capacity():
    locker_required, locker_minutes, threshold, locker_rank, locker_flags = locker_demand_and_limits(locker_READINGS,11.,(4.,16.))
    assert locker_required == pytest.approx(11.0)
    assert locker_minutes == 41
    assert locker_required > 0 and locker_minutes > 0
    assert not locker_flags and locker_rank > 0

def test_locker_load_source_boundaries():
    locker_floor, locker_ceiling = (2.0, 2.0, 3.0, 1.0), (40.0, 36.0, 49.0, 16.0)
    assert locker_scaled_inputs(locker_floor) == (0.,0.,0.,0.)
    assert locker_scaled_inputs(locker_ceiling) == (1.,1.,1.,1.)
    assert len(locker_derive(locker_floor)) == len(locker_derive(locker_ceiling)) == 8
