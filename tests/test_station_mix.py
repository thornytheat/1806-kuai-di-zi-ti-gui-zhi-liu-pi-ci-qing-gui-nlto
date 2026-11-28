import math
from parceljanitor.station_mix.service import locker_fit_breaks,locker_hist_counts,locker_psi,locker_watch,locker_largest_contributors
from parceljanitor.locker_load.service import locker_signal_row


def test_constant_baseline_keeps_off_center_buckets():
    reference=[12.]*20
    cuts=locker_fit_breaks(reference)
    assert len(cuts)==2
    assert locker_hist_counts(reference,cuts).tolist()==[0,20,0]
    assert locker_hist_counts([11.,12.,15.],cuts).tolist()==[1,1,1]


def test_psi_empty_live_is_defined():
    assert locker_psi([0,15,5],[0,0,0])==0
    assert locker_psi([0,15,5],[0,15,5])==0


def test_psi_compares_known_distribution():
    expected=(8.5/10-1.5/10)*math.log(8.5/1.5)+(1.5/10-8.5/10)*math.log(1.5/8.5)
    assert math.isclose(locker_psi([1,8],[8,1]),expected)


def test_area_totals_are_reconciled(session):
    report=session.shift.public()
    assert sum(row['current'] for row in report['areas'])==report['live_count']
    assert sum(row['outside'] for row in report['areas'])==report['outside']
    assert all(sum(locker_entry['current_buckets'])==report['live_count'] for locker_entry in report['features'])


def test_missing_live_batch_does_not_raise_alarm(session):
    reference=[locker_signal_row(row) for row in session.replay.fit.booked]
    locker_empty=locker_watch(reference,(),session.geometry)
    assert locker_empty.level=='EMPTY' and locker_empty.reviewed==0
    assert all(value.divergence==0 for value in locker_empty.features)


def test_report_preserves_training_fences(session):
    reference=[locker_signal_row(row) for row in session.replay.fit.booked]
    locker_empty=locker_watch(reference,(),session.geometry)
    locker_full=locker_largest_contributors(session.shift,take=8)
    locker_limits={locker_entry.column:locker_entry.cuts for locker_entry in locker_empty.features}
    assert all(tuple(locker_entry['cuts'])==locker_limits[locker_entry['feature']] for locker_entry in locker_full)


def test_area_drill_down_preserves_only_same_work_area(session):
    from parceljanitor.station_mix.service import locker_conditional_population
    reference=session.training
    live=tuple(session.live_signals.values())
    report=locker_conditional_population(session.shift,reference,live)
    assert sum(row['source'] for row in report)==len(reference)
    assert sum(row['present'] for row in report)==len(live)
    for locker_subset in report:
        assert len(locker_subset['variables'])==8
        for locker_variable in locker_subset['variables']:
            assert locker_variable['excess']==locker_variable['conditional_psi']-locker_variable['global_psi']


def test_composition_variation_has_exact_limit(session):
    from parceljanitor.station_mix.service import locker_isolate_mix
    locker_full=session.training
    locker_left=locker_full[0].area
    locker_first=[locker_part for locker_part in locker_full if locker_part.area==locker_left]
    locker_rest=[locker_part for locker_part in locker_full if locker_part.area!=locker_left]
    assert locker_isolate_mix(locker_first,locker_rest)['balance']>0.999
    assert locker_isolate_mix(locker_first,locker_first)['balance']==0.
    assert locker_isolate_mix(locker_first,[])['focus'] is None


def test_reason_counters_match_ood_gate(session):
    from parceljanitor.station_mix.service import locker_paired_historical_reasons
    live=tuple(session.live_signals.values())
    values=locker_paired_historical_reasons(live,session.geometry,session.training)
    expected=session.shift.abnormal
    assert values['items']==len(live) and values['review']==expected
    assert values['furthest']>1
    assert sum(values['reasons'].values())>=expected
