from math import ceil, isfinite
from .contracts import locker_Candidate
from ..locker_load.service import locker_feature_facts, locker_scaled_inputs


def locker_demand_and_limits(readings, prediction, band):
    locker_stay_hours, locker_blocked_cells, locker_peak_orders, locker_notice_age = locker_scaled_inputs(readings)
    locker_expected_parceljanitor = prediction
    locker_requested_parceljanitor = min(locker_expected_parceljanitor,3+15*locker_blocked_cells+6*locker_peak_orders)
    locker_deadline_parceljanitor = ceil(18+11*locker_stay_hours+35*locker_peak_orders)
    locker_cutoff_parceljanitor = 9.00 + .06 * locker_blocked_cells
    locker_priority_parceljanitor = locker_expected_parceljanitor * (1.4 + locker_peak_orders) + locker_blocked_cells * .6

    locker_reasons = []
    if locker_blocked_cells>.79 and locker_notice_age>.69:
        locker_reasons.append('DISPUTED_LOCKER')
    if locker_peak_orders>.85 and locker_blocked_cells<.18:
        locker_reasons.append('RESERVE_PEAK_LOCKERS')
    if locker_notice_age>.90 and locker_stay_hours<.24:
        locker_reasons.append('NOTICE_CLOCK_CONFLICT')

    return (locker_requested_parceljanitor, locker_deadline_parceljanitor, locker_cutoff_parceljanitor,
            locker_priority_parceljanitor, tuple(locker_reasons))


def locker_judge(ticket, signal, mapping, support, model):
    raw = model.predict(signal.number)
    prediction = mapping.apply(raw)
    band = mapping.band(raw)
    if not isfinite(prediction):
        raise ValueError('预测应为有限值')
    request, locker_deadline, threshold, locker_priority, locker_errors = locker_demand_and_limits(ticket.readings, prediction, band)
    locker_reasons = locker_errors + support.reasons
    if mapping.status in {'NO_LABELS', 'SINGLE_CLASS', 'LOW_SUPPORT'}:
        locker_reasons += ('CALIBRATION_REVIEW',)
    return locker_Candidate(ticket.reference, ticket.area, round(prediction,6), tuple(round(v,6) for v in band),
                     max(1,ceil(request)), round(locker_priority,8), locker_reasons, threshold,
                     tuple(locker_feature_facts(ticket.readings)), locker_deadline, ticket.revision)
