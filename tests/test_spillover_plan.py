from dataclasses import replace
import pytest
from parceljanitor.spillover_plan.service import locker_build_plan,locker_affected,locker_demand_and_limits
from parceljanitor.profile import locker_BASE_CAPACITY,locker_AREA_NAMES


def test_default_reservation_reconciles(session):
    # TRAP-24
    plan=locker_build_plan(session.candidates,locker_BASE_CAPACITY)
    locker_used=sum(locker_entry.units for locker_entry in plan.queue)
    assert locker_used>0
    assert locker_used+plan.remaining==locker_BASE_CAPACITY
    assert locker_used==sum(value for _,value in plan.area_usage)
    assert all(locker_entry.units in (0,locker_entry.candidate.request) for locker_entry in plan.queue)


def test_zero_capacity_has_no_phantom_reservations(session):
    locker_result=locker_build_plan(session.candidates,0)
    assert locker_result.remaining==0 and locker_result.summary()['used']==0
    assert 'scheduled' not in locker_result.summary()['states']
    assert locker_result.summary()['total']==len(session.candidates)


def test_rule_order_is_explicit_when_failures_overlap(session):
    # TRAP-19
    locker_force=replace(session.candidates[0],reasons=('HARD_REVIEW','SECOND_REASON'),prediction=0.)
    locker_item=locker_build_plan([locker_force],0,[locker_force.area]).queue[0]
    assert locker_item.state=='manual'
    assert locker_item.resolution==('HARD_REVIEW','SECOND_REASON')


def test_scope_changes_preserve_other_singletons(session):
    area=locker_AREA_NAMES[0]
    locker_narrow=locker_build_plan(session.candidates,locker_BASE_CAPACITY,[area])
    assert 'held' in locker_narrow.summary()['states']
    assert all(locker_entry.candidate.area!=area for locker_entry in locker_narrow.queue if locker_entry.state=='scheduled')


def test_reordering_does_not_reassign_capacity(session):
    locker_standard=locker_build_plan(session.candidates,locker_BASE_CAPACITY)
    locker_reversed_result=locker_build_plan(reversed(session.candidates),locker_BASE_CAPACITY)
    assert locker_standard==locker_reversed_result
    assert locker_affected(locker_standard,locker_reversed_result)==[]


def test_invalid_capacity_or_zone_fails_closed(session):
    for locker_bad in (-1,True,5001,3.5):
        with pytest.raises(ValueError,match='容量'):
            locker_build_plan(session.candidates,locker_bad)
    with pytest.raises(ValueError,match='分区'):
        locker_build_plan(session.candidates,0,['不存在'])


def test_domain_fixture_crosses_hold_rule(session):
    locker_checked=[locker_demand_and_limits(locker_item.readings,10.,(3.,18.)) for locker_item in session.replay.live]
    assert all(request>0 and locker_deadline>0 for request,locker_deadline,_,_,_ in locker_checked)
    assert any(locker_reasons for _,_,_,_,locker_reasons in locker_checked)


def test_capacity_sensitivity_matches_exact_counterfactual(session):
    from parceljanitor.spillover_plan.service import locker_reserve_sensitivity
    locker_checkpoints=locker_reserve_sensitivity(session.candidates,locker_BASE_CAPACITY,())
    assert locker_checkpoints[0]['capacity']==0 and locker_checkpoints[0]['routed']==[]
    for before,after in zip(locker_checkpoints,locker_checkpoints[1:]):
        assert before['capacity']<after['capacity']
        assert after['used']+after['remaining']==after['capacity']
        assert len(set(after['routed']))==len(after['routed'])
        assert set(after['gained'])==set(after['routed'])-set(before['routed'])
        assert set(after['lost'])==set(before['routed'])-set(after['routed'])


def test_area_impact_accounts_for_reallocation(session):
    from parceljanitor.spillover_plan.service import locker_availability_impact
    locker_default=locker_build_plan(session.candidates,locker_BASE_CAPACITY)
    for locker_result in locker_availability_impact(session.candidates,locker_BASE_CAPACITY):
        assert locker_result['released_from_area']==dict(locker_default.area_usage)[locker_result['area']]
        after=locker_build_plan(session.candidates,locker_BASE_CAPACITY,[locker_result['area']])
        assert locker_result['released']==locker_default.remaining-after.remaining
        assert locker_result['affected']==len(locker_affected(locker_default,after))
