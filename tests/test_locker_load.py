from dataclasses import replace
import numpy as np
import pytest
from parceljanitor.locker_load.service import locker_signal_row,locker_learn_geometry,locker_as_matrix,locker_support_check,locker_feature_facts,locker_FEATURE_NAMES,locker_to_standard


def test_zero_spread_is_well_defined(session):
    # TRAP-32
    locker_position=locker_signal_row(session.replay.fit.booked[0])
    locker_shape=locker_learn_geometry([locker_position]*15)
    assert tuple(locker_shape.scales)==(1.,)*8
    assert set(locker_shape.constant)==set(locker_FEATURE_NAMES)
    assert np.array_equal(locker_to_standard(locker_position.number,locker_shape), np.zeros(8))


def test_domain_signals_attach_numeric_evidence(session):
    ticket=session.replay.live[0]
    signal=locker_signal_row(ticket)
    locker_facts=locker_feature_facts(ticket.readings)
    assert len(signal.number)==8 and len(locker_facts)==4
    assert [locker_fact['raw'] for locker_fact in locker_facts]==list(ticket.readings)
    assert locker_facts[0]['derived']==round(signal.number[4],5)


def test_ood_can_veto_a_high_point_forecast(session):
    # TRAP-44
    signal=locker_signal_row(replace(session.replay.live[0],readings=(1e3,)*4))
    report=locker_support_check(signal,session.geometry,{signal.area})
    assert 'OUTSIDE_READING_ENVELOPE' in report.reasons
    assert report.novelty>4.2
    assert locker_FEATURE_NAMES[0] in report.contributing


def test_no_training_peek_into_candidates(session):
    locker_fit=[locker_signal_row(row) for row in session.replay.fit.booked]
    assert locker_learn_geometry(locker_fit)==session.geometry
    locker_extended=locker_learn_geometry(locker_fit+[replace(locker_fit[0],number=(9000.,)*8)]*len(locker_fit))
    assert locker_extended.centers!=session.geometry.centers


def test_unknown_area_requires_review(session):
    row=locker_signal_row(session.replay.live[0])
    locker_result=locker_support_check(row,session.geometry,set())
    assert not locker_result.accepted and 'AREA_WITHOUT_HISTORY' in locker_result.reasons


def test_empty_and_nonfinite_matrix_rejected(session):
    with pytest.raises(ValueError,match='非空'):
        locker_as_matrix([])
    row=locker_signal_row(session.replay.fit.booked[0])
    with pytest.raises(ValueError,match='非有限'):
        locker_as_matrix([replace(row,number=(float('nan'),)*8)])


def test_physical_probe_updates_dependent_features(session):
    from parceljanitor.locker_load.service import locker_perturbation_paths
    ticket=session.replay.live[0]
    locker_details=locker_perturbation_paths(ticket,session.geometry)
    assert len(locker_details)==4
    assert tuple(row['original'] for row in locker_details)==ticket.readings
    for locker_index,locker_check in enumerate(locker_details):
        assert locker_check['upper_input'][locker_index]>locker_check['lower_input'][locker_index]
        assert locker_check['field'] in locker_check['affected']
        assert locker_check['span_movement']>0
    assert any(len(row['affected'])>1 for row in locker_details)


def test_perturbation_reads_physical_lower_bound(session):
    from parceljanitor.locker_load.service import locker_perturbation_paths
    locker_original=session.replay.live[0]
    locker_at_zero=replace(locker_original,readings=(0.,*locker_original.readings[1:]))
    locker_first=locker_perturbation_paths(locker_at_zero,session.geometry)[0]
    assert locker_first['low']==0.
    assert locker_first['low']==locker_first['original']<locker_first['high']
    assert locker_first['lower_input']==locker_signal_row(locker_at_zero).number


def test_quality_flags_shift_without_refitting(session):
    from parceljanitor.locker_load.service import locker_feature_quality
    locker_roster=list(session.training)
    locker_standard=locker_feature_quality(locker_roster,session.geometry)
    locker_addition=replace(locker_roster[0],number=(1000.,)*8)
    locker_modified=locker_feature_quality(locker_roster+[locker_addition],session.geometry)
    assert all(locker_new['max_robust_distance']>locker_prior['max_robust_distance'] for locker_new,locker_prior in zip(locker_modified,locker_standard,strict=True))
    assert [row['feature'] for row in locker_standard]==list(locker_FEATURE_NAMES)
