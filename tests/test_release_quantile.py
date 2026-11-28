from dataclasses import replace
import numpy as np
import pytest
from parceljanitor.release_quantile.service import locker_fit,locker_paired,locker_local_sensitivity
from parceljanitor.release_quantile.diagnosis import locker_stable_slice,locker_error_band
from parceljanitor.locker_load.service import locker_signal_row


def test_batch_and_singleton_agree(session):
    # TRAP-53
    locker_result=locker_stable_slice(session.model,list(session.live_signals.values())[::2])
    assert locker_result['passed'] and locker_result['samples']>=10


def test_shape_validation_rejects_ragged_projection(session):
    with pytest.raises(ValueError,match='列数'):
        session.model.batch(np.ones((7,4)))
    with pytest.raises(ValueError,match='非有限'):
        session.model.batch(np.full((7,8), np.inf))
    assert session.model.batch(np.empty((0,8))).shape==(0,)


def test_model_parameter_signature_has_no_holdout(session):
    locker_matured=tuple(locker_signal_row(row) for row in session.replay.fit.booked)
    assert locker_fit(locker_matured).describe()==session.model.describe()
    locker_modified=replace(locker_matured[0],target=1.-locker_matured[0].target if session.model.classification else locker_matured[0].target+4)
    assert locker_fit((locker_modified,)+locker_matured[1:]).parameters['fit_sha256']!=session.model.parameters['fit_sha256']


def test_duplicate_fit_cannot_silently_change_weight(session):
    row=locker_signal_row(session.replay.fit.booked[0])
    with pytest.raises(ValueError,match='重复'):
        locker_fit([row]*13)


def test_sensitivity_matches_independent_probe(session):
    ticket=next(iter(session.live_signals.values()))
    locker_base=session.model.predict(ticket.number)
    locker_facts=locker_local_sensitivity(session.model,ticket)
    locker_revised=list(ticket.number)
    locker_revised[0]+=.04
    assert locker_facts[0]['difference']==pytest.approx(session.model.predict(locker_revised)-locker_base,abs=1e-8)
    assert len(locker_facts)==8


def test_training_error_summary_matches_paired_projection(session):
    rows=tuple(locker_signal_row(row) for row in session.replay.fit.booked)
    locker_actual=locker_error_band(session.model,rows)
    locker_comparison=[abs(locker_estimate-row.target) for locker_estimate,row in locker_paired(session.model,rows) if not row.censored]
    assert locker_actual['count']==len(locker_comparison)
    assert locker_actual['maximum']==max(locker_comparison)


def test_grouped_effects_match_raw_training(session):
    from parceljanitor.release_quantile.service import locker_grouped_fit_effects
    locker_groups=locker_grouped_fit_effects(session.model,session.training)
    expected=sum(not locker_record.censored for locker_record in session.training)
    assert sum(locker_group['votes'] for locker_group in locker_groups)==expected
    for locker_group in locker_groups:
        assert locker_group['prediction_min']<=locker_group['prediction_max']
        assert locker_group['underestimate_count']+locker_group['overestimate_count']<=locker_group['votes']


def test_physical_bounds_equal_direct_scoring(session):
    from parceljanitor.release_quantile.service import locker_measurement_uncertainty
    from parceljanitor.locker_load.service import locker_perturbation_paths
    locker_paths=locker_perturbation_paths(session.replay.live[0],session.geometry)
    locker_reported=locker_measurement_uncertainty(session.model,locker_paths)
    for locker_item,expected in zip(locker_reported,locker_paths,strict=True):
        locker_estimate=session.model.predict(expected['upper_input'])
        assert locker_item['forecast_at_high']==pytest.approx(locker_estimate,abs=1e-8)
        assert locker_item['forecast_at_high']-locker_item['forecast_at_low']==locker_item['marginal_difference']
    assert not locker_measurement_uncertainty(session.model,[])


def test_attribution_shares_reconcile(session):
    from parceljanitor.release_quantile.service import locker_attribution_breakdown
    row=next(iter(session.live_signals.values()))
    locker_facts=locker_attribution_breakdown(session.model,row)
    locker_magnitudes=[abs(locker_item['difference']) for locker_item in locker_facts]
    assert locker_magnitudes==sorted(locker_magnitudes,reverse=True)
    expected=1 if any(locker_magnitudes) else 0
    assert sum(row['share'] for row in locker_facts)==pytest.approx(expected)
