from dataclasses import asdict
from datetime import datetime
from pathlib import Path
import json
from .profile import locker_CLASSIFICATION, locker_BASE_CAPACITY
from .parcel_manifest.service import locker_reconcile_delivery
from .scan_fence.contracts import locker_Clock
from .scan_fence.service import locker_for_decision, locker_revision_chain, locker_embargo_audit, locker_clock_diagnostics, locker_cutoff_comparison
from .locker_load.service import locker_learn_geometry, locker_signal_row, locker_support_check, locker_perturbation_paths, locker_feature_quality, locker_summarize_feature_flags
from .release_quantile.service import locker_fit, locker_paired, locker_local_sensitivity, locker_measurement_uncertainty, locker_grouped_fit_effects, locker_attribution_breakdown, locker_scored_revisions, locker_low_high_accounts
from .sweep_replay.service import locker_calibrate, locker_evaluate, locker_benchmark, locker_audit_residuals, locker_reliability_points, locker_choose_operating_threshold
from .station_mix.service import locker_watch, locker_conditional_population, locker_isolate_mix, locker_paired_historical_reasons, locker_observable_shift_alerts
from .spillover_plan.service import locker_build_plan, locker_judge, locker_affected, locker_reserve_sensitivity, locker_availability_impact
from .clearance_archive.service import locker_fingerprint

locker_DATA = Path(__file__).resolve().parents[2]/'sample_data'
locker_DEFAULT_INPUT = locker_DATA/'parceljanitor-business-export.csv'
locker_DEFAULT_CLOCK = locker_DATA/'decision-window.json'


class Session:
    def __init__(self, source=locker_DEFAULT_INPUT, specification=locker_DEFAULT_CLOCK):
        payload = Path(source).read_bytes()
        raw_clock = json.loads(Path(specification).read_text(encoding='utf-8'))
        self.clock = locker_Clock(*(datetime.fromisoformat(raw_clock[key]) for key in
                             ('opened','fit_end','calibration_end','scored')), raw_clock['embargo_hours'])
        self.source = locker_reconcile_delivery(payload)
        self.replay = locker_for_decision(self.source.rows,self.clock)
        locker_training = tuple(locker_signal_row(row) for row in self.replay.fit.booked)
        cal_rows = tuple(locker_signal_row(row) for row in self.replay.calibration.booked)
        audit_rows = tuple(locker_signal_row(row) for row in self.replay.audit.booked)
        self.training = locker_training
        self.audit = audit_rows
        self.calibration_rows = cal_rows
        self.by_reference = {row.reference:row for row in self.replay.live}
        self.live_signals = {row.reference:locker_signal_row(row) for row in self.replay.live}
        self.geometry = locker_learn_geometry(locker_training)
        self.model = locker_fit(locker_training)
        self.calibration = locker_calibrate(locker_paired(self.model,cal_rows),locker_CLASSIFICATION)
        baseline = locker_benchmark([row.target for row in locker_training if not row.censored],locker_CLASSIFICATION)
        self.validation = locker_evaluate(locker_paired(self.model,audit_rows),self.calibration,baseline,locker_CLASSIFICATION)
        self.shift = locker_watch(locker_training,tuple(self.live_signals.values()),self.geometry)
        self.candidates = tuple(locker_judge(ticket,self.live_signals[ticket.reference],self.calibration,
                                      locker_support_check(self.live_signals[ticket.reference],self.geometry,
                                                    {row.area for row in locker_training}),self.model)
                                for ticket in self.replay.live)
        self.data_key = locker_fingerprint({'payload':self.source.digest,'window':raw_clock,
                                     'estimator':self.model.describe(),'policy':'parceljanitor-1'})

    def evidence(self):
        return {'source': {'delivered':self.source.delivery_count,'accepted':len(self.source.rows),
                            'rejected':len(self.source.rejected),'digest':self.source.digest},
                'replay':locker_embargo_audit(self.replay),'validation':self.validation.public(),
                'model':self.model.describe(),'calibration':self.calibration.public(),
                'geometry':self.geometry.inspect(),'shift':self.shift.public(),'as_of':self.clock.scored.isoformat()}

    def diagnostics(self):
        incoming = tuple(self.live_signals.values())
        evaluation = locker_paired(self.model,self.audit)
        return {'timeline':locker_clock_diagnostics(self.source.rows,self.replay,self.clock),
                'training_support':locker_feature_quality(self.training,self.geometry),
                'training_residuals':locker_grouped_fit_effects(self.model,self.training),
                'projection_boundaries':locker_low_high_accounts(self.model,incoming),
                'shift_alerts':locker_observable_shift_alerts(incoming,self.training,self.geometry),
                'flagged_signals':locker_summarize_feature_flags(incoming,self.geometry,{row.area for row in self.training}),
                'residuals':locker_audit_residuals(evaluation,self.calibration),
                'reliability':locker_reliability_points(evaluation,self.calibration),
                'operating_threshold':locker_choose_operating_threshold(locker_paired(self.model,self.calibration_rows),self.calibration),
                'outlier_reasons':locker_paired_historical_reasons(incoming,self.geometry,self.training),
                'audited_records':locker_scored_revisions(self.model,self.audit),
                'conditional_drift':locker_conditional_population(self.shift,self.training,incoming),
                'composition':locker_isolate_mix(self.training,incoming),
                'capacity_sensitivity':locker_reserve_sensitivity(self.candidates,locker_BASE_CAPACITY,()),
                'area_impact':locker_availability_impact(self.candidates,locker_BASE_CAPACITY)}

    def preview(self, capacity=locker_BASE_CAPACITY, unavailable=()):
        scenario = {'capacity':capacity,'unavailable':sorted(set(unavailable))}
        plan = locker_build_plan(self.candidates,capacity,scenario['unavailable'])
        key = locker_fingerprint({'source':self.data_key,'scenario':scenario})
        return key, plan, scenario

    def document(self, capacity=locker_BASE_CAPACITY, unavailable=()):
        key,plan,scenario = self.preview(capacity,unavailable)
        return {'scenario':scenario,'fingerprint':key,'summary':plan.summary(),
                'queue':[locker_item.public() for locker_item in plan.queue], 'evidence':self.evidence()}

    def explain(self, reference):
        source = self.by_reference[reference]
        ticket = next(locker_item for locker_item in self.candidates if locker_item.reference==reference)
        return {**ticket.public(),'record':source.public(),
                'revisions':locker_revision_chain(self.source.rows,reference,self.clock.scored),
                'sensitivity':locker_local_sensitivity(self.model,self.live_signals[reference]),
                'measurement_bounds':locker_measurement_uncertainty(self.model,locker_perturbation_paths(source,self.geometry)),
                'importance':locker_attribution_breakdown(self.model,self.live_signals[reference]),
                'cutoff_transition':locker_cutoff_comparison(self.source.rows,reference,self.clock.calibration_end,self.clock.scored)}

    def rejection_manifest(self):
        return [asdict(locker_item) for locker_item in self.source.rejected]

    def difference(self, capacity, unavailable):
        before = self.preview()[1]
        after = self.preview(capacity,unavailable)[1]
        return {'before':before.summary(),'after':after.summary(),'changed':locker_affected(before,after)}
