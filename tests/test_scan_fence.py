from dataclasses import replace
from datetime import timedelta
from parceljanitor.scan_fence.service import locker_for_decision, locker_revision_chain,locker_embargo_audit
from parceljanitor.scan_fence.timeline import locker_visible_versions


def test_future_correction_cannot_reach_training(session):
    # TRAP-42
    locker_original=session.replay.fit.booked[0]
    locker_future=replace(locker_original,revision=99,received=session.clock.scored+timedelta(days=1),outcome=999.)
    locker_second=locker_for_decision(session.source.rows+(locker_future,),session.clock)
    assert locker_second.fit.booked==session.replay.fit.booked
    assert locker_second.calibration.booked==session.replay.calibration.booked
    assert locker_second.audit.booked==session.replay.audit.booked


def test_windows_never_share_an_identity(session):
    locker_groups=[session.replay.fit.row_keys(),session.replay.calibration.row_keys(),session.replay.audit.row_keys()]
    assert all(locker_groups[i].isdisjoint(locker_groups[j]) for i in range(len(locker_groups)) for j in range(i+1,len(locker_groups)))
    assert sum(map(len,locker_groups))==locker_embargo_audit(session.replay)['eligible']


def test_late_delivery_retained_in_report(session):
    locker_delays=[locker_reason for window in (session.replay.fit,session.replay.calibration,session.replay.audit) for _,locker_reason in window.excluded]
    assert 'LATE_DELIVERY' in locker_delays
    assert 'EMBARGO' in locker_delays
    assert 'LABEL_NOT_MATURE' in locker_delays


def test_revision_chain_marks_future_unavailable(session):
    locker_original=next(row for row in session.replay.live if row.revision>1)
    locker_history=locker_revision_chain(session.source.rows,locker_original.reference,session.clock.scored)
    assert [row['state'] for row in locker_history]==['已替代','使用中','未到达']
    assert locker_history[1]['revision']==locker_original.revision


def test_order_of_delivery_does_not_change_replay(session):
    locker_reversed_replay=locker_for_decision(reversed(session.source.rows),session.clock)
    assert locker_reversed_replay.fit.booked==session.replay.fit.booked
    assert locker_reversed_replay.live==session.replay.live


def test_event_and_receipt_must_both_be_visible(session):
    # TRAP-23
    locker_record=session.replay.live[0]
    locker_later=replace(locker_record,received=session.clock.scored+timedelta(minutes=1))
    assert not locker_visible_versions([locker_later],session.clock.scored)
    assert locker_visible_versions([locker_record],session.clock.scored)==(locker_record,)


def test_clock_reconciles_every_stored_revision(session):
    from parceljanitor.scan_fence.service import locker_clock_diagnostics
    locker_total=locker_clock_diagnostics(session.source.rows,session.replay,session.clock)
    assert locker_total['total']==len(session.source.rows)
    assert locker_total['by_status']['FUTURE']>=1
    assert locker_total['by_status']['SUPERSEDED']>=1
    assert locker_total['queued']==len(session.replay.live)
    assert locker_total['changes'][0]['excluded_revision']==3


def test_comparison_replays_selected_document(session):
    from parceljanitor.scan_fence.service import locker_cutoff_comparison
    ticket=next(locker_item for locker_item in session.replay.live if locker_item.revision==2)
    locker_result=locker_cutoff_comparison(session.source.rows,ticket.reference,session.clock.fit_end,session.clock.scored)
    assert locker_result['before'] is None
    assert locker_result['after']['revision']==2
    assert locker_result['changed']
    locker_same=locker_cutoff_comparison(session.source.rows,ticket.reference,session.clock.scored,session.clock.scored)
    assert locker_same['before']==locker_same['after']
    assert not locker_same['changed']


def test_overlapping_identity_removed_even_when_event_is_revised(session):
    from parceljanitor.scan_fence.contracts import locker_Window
    from parceljanitor.scan_fence.timeline import locker_drop_overlaps
    locker_record=session.replay.calibration.booked[0]
    window=locker_Window('later',(session.clock.fit_end,session.clock.calibration_end),(locker_record,),())
    after=locker_drop_overlaps(window,{locker_record.reference})
    assert after.count()==0
    assert after.excluded==((locker_record.reference,'ALREADY_SEEN'),)
