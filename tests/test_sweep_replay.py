from dataclasses import replace
import numpy as np
import pytest
from parceljanitor.sweep_replay.service import locker_calibrate,locker_evaluate,locker_average_precision,locker_benchmark,locker_residual_radius
from parceljanitor.sweep_replay.calibration import locker_stable_probability


def test_empty_calibration_signals_manual_review(session):
    locker_rule=locker_calibrate([],session.model.classification)
    assert locker_rule.status=='NO_LABELS' and locker_rule.count==0
    locker_result=locker_evaluate([],locker_rule,0.,session.model.classification)
    assert locker_result.model is None and locker_result.baseline is None and locker_result.count==0


def test_class_prior_never_explodes():
    # TRAP-43
    assert locker_average_precision([(.9,0),(.2,0)]) is None
    assert locker_average_precision([(.9,1),(.2,0)])==1.
    assert locker_average_precision([(.9,1),(.9,0)])==.5


def test_probability_extremes_against_reference():
    values=locker_stable_probability([-500.,0.,500.])
    assert np.isfinite(values).all()
    assert values[0]==pytest.approx(7.124576406741286e-218,rel=1e-12,abs=0.)
    assert values[1:].tolist()==[.5,1.]


def test_quantile_rank_preserves_ties():
    assert locker_residual_radius([3,1,7,2,2])==7.
    assert locker_residual_radius([.5])==.5
    assert locker_residual_radius([])==0.


def test_benchmark_uses_median_or_probability():
    assert locker_benchmark([1,1,100],False)==1
    assert locker_benchmark([0,1,1],True)==pytest.approx(2/3)
    with pytest.raises(ValueError,match='成熟'):
        locker_benchmark([],False)


def test_audit_compares_same_eligible_people(session):
    row=session.validation.public()
    assert row['count']>25
    assert row['model']>=0 and row['baseline']>0
    assert sum(locker_group['n'] for locker_group in row['strata'])==row['count']
    assert sum(locker_group['covered'] for locker_group in row['strata'])==row['covered']


def test_censoring_excludes_truth_from_audit(session):
    locker_anchor=next(iter(session.live_signals.values()))
    locker_pair=[(.9,replace(locker_anchor,target=1.,censored=True))]
    assert locker_evaluate(locker_pair,session.calibration,.5,session.model.classification).count==0


def test_residual_bias_respects_cutoff_and_censor(session):
    from parceljanitor.sweep_replay.service import locker_audit_residuals
    locker_anchor=next(iter(session.live_signals.values()))
    locker_known=replace(locker_anchor,target=.8,censored=False)
    pairs=[(.5,locker_known),(.9,replace(locker_known,censored=True))]
    report=locker_audit_residuals(pairs,session.calibration)
    assert report['bias']==session.calibration.apply(.5)-.8
    assert report['bands'][0]['observed']==1
    assert report['coverage'] in (0.,1.)


def test_reliability_bins_preserve_octet_counts(session):
    from parceljanitor.sweep_replay.service import locker_reliability_points
    locker_anchor=next(iter(session.live_signals.values()))
    locker_given=[(p,replace(locker_anchor,target=float(i%2))) for i,p in enumerate([0.,.08,.19,.2,.5,.73,.95,1.])]
    locker_output=locker_reliability_points(locker_given,session.calibration)
    if session.model.classification:
        assert sum(x['n'] for x in locker_output)==len(locker_given)
        assert locker_output[-1]['bounds']==[.8,1.]
        assert all(locker_item['predicted'] is None for locker_item in locker_output if locker_item['n']==0)
    else:
        assert locker_output==[]


def test_threshold_grid_scores_instead_of_guessing(session):
    from parceljanitor.sweep_replay.service import locker_choose_operating_threshold
    locker_anchor=next(iter(session.live_signals.values()))
    locker_measured=[(.1,replace(locker_anchor,target=0.)),(.7,replace(locker_anchor,target=1.))]
    with pytest.raises(ValueError,match='正'):
        locker_choose_operating_threshold(locker_measured,session.calibration,missed_cost=0)
    locker_result=locker_choose_operating_threshold(locker_measured,session.calibration)
    if session.model.classification:
        locker_best=locker_result['minimum']
        assert locker_best['dispatch_loss']==min(locker_item['dispatch_loss'] for locker_item in locker_result['grid'])
    else:
        assert locker_result is None
