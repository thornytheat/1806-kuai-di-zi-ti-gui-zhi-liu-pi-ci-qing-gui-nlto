import numpy as np
from .contracts import locker_Scaling, locker_Support
from .derivations import locker_FEATURE_NAMES, locker_feature_facts, locker_signal_row, locker_scaled_inputs
from ..profile import locker_AREA_NAMES


def locker_as_matrix(rows):
    matrix = np.asarray([row.number for row in rows], dtype=np.float64)
    if matrix.ndim != 2 or matrix.shape[1] != len(locker_FEATURE_NAMES):
        raise ValueError('需要非空且列宽一致的特征矩阵')
    if not np.isfinite(matrix).all():
        raise ValueError('报告含非有限特征')
    return matrix


def locker_learn_geometry(rows):
    matrix = locker_as_matrix(rows)
    locker_center = np.median(matrix, axis=0)
    locker_quantiles = np.quantile(matrix, [.15, .85], axis=0)
    locker_width = locker_quantiles[1] - locker_quantiles[0]
    locker_degenerate = locker_width <= 1e-9
    return locker_Scaling(tuple(locker_center), tuple(np.where(locker_degenerate, 1., locker_width)),
                   tuple(name for name, locker_closed in zip(locker_FEATURE_NAMES, locker_degenerate, strict=True) if locker_closed), len(matrix))


def locker_to_standard(matrix, geometry):
    return (np.asarray(matrix, dtype=np.float64) - geometry.centers) / geometry.scales


def locker_support_check(row, geometry, seen_areas):
    locker_standard = locker_to_standard(row.number, geometry)
    locker_raw_positions = locker_scaled_inputs(row.source_values)
    locker_reasons = []
    locker_novel = [locker_FEATURE_NAMES[i] for i, locker_position in enumerate(locker_raw_positions) if not -.18 <= locker_position <= 1.18]
    if locker_novel:
        locker_reasons.append('OUTSIDE_READING_ENVELOPE')
    if row.area not in seen_areas:
        locker_reasons.append('AREA_WITHOUT_HISTORY')
    locker_columns = tuple(locker_FEATURE_NAMES[i] for i in np.argsort(-np.abs(locker_standard), kind='stable')[:3])
    locker_distance = float(np.max(np.abs(locker_standard)))
    if locker_distance > 4.2:
        locker_reasons.append('OUTSIDE_TRAINING_SUPPORT')
    return locker_Support(locker_distance, tuple(locker_reasons), tuple(locker_novel) or locker_columns)


def locker_per_area(rows):
    rows = tuple(rows)
    return {name: sum(row.area == name for row in rows) for name in locker_AREA_NAMES}


def locker_perturbation_paths(ticket, geometry):
    from dataclasses import replace
    from ..profile import locker_FIELDS
    locker_origin = locker_signal_row(ticket)
    raw = locker_origin.source_values
    locker_positive = []
    locker_negative = []
    for locker_position, (field,locker_label,locker_lower,locker_upper) in enumerate(locker_FIELDS):
        locker_span = float(locker_upper)-float(locker_lower)
        locker_step = max(.01, locker_span*.04)
        locker_measure = raw[locker_position]
        locker_upper_perturbation = list(raw)
        locker_lower_perturbation = list(raw)
        locker_upper_perturbation[locker_position] = locker_measure + locker_step
        locker_lower_perturbation[locker_position] = max(0.,locker_measure-locker_step)
        locker_up = locker_signal_row(replace(ticket,readings=tuple(locker_upper_perturbation)))
        locker_down = locker_signal_row(replace(ticket,readings=tuple(locker_lower_perturbation)))
        locker_positive.append((field,locker_label,locker_measure,locker_upper_perturbation[locker_position],locker_up))
        locker_negative.append((field,locker_label,locker_measure,locker_lower_perturbation[locker_position],locker_down))
    locker_findings = []
    baseline = locker_to_standard(locker_origin.number,geometry)
    for locker_up,locker_down in zip(locker_positive,locker_negative,strict=True):
        locker_high_delta = locker_to_standard(locker_up[-1].number,geometry)-baseline
        locker_low_delta = locker_to_standard(locker_down[-1].number,geometry)-baseline
        locker_fields = tuple(locker_FEATURE_NAMES[locker_slot] for locker_slot,value in enumerate(locker_high_delta) if abs(value)>1e-8)
        locker_findings.append({'field':locker_up[0],'label':locker_up[1],'original':locker_up[2],'low':locker_down[3],'high':locker_up[3],
                         'lower_input':locker_down[-1].number,'upper_input':locker_up[-1].number,'affected':locker_fields,
                         'span_movement':float(np.linalg.norm(locker_high_delta-locker_low_delta))})
    return locker_findings


def locker_feature_quality(rows,geometry):
    samples = tuple(rows)
    matrix = locker_to_standard(locker_as_matrix(samples),geometry)
    locker_violations = []
    for locker_slot, name in enumerate(locker_FEATURE_NAMES):
        locker_column = matrix[:,locker_slot]
        locker_center = float(np.median(locker_column))
        locker_deviations = np.abs(locker_column-locker_center)
        locker_violations.append({'feature':name,'max_robust_distance':float(np.max(locker_deviations)),
                           'beyond_training_width':int(np.count_nonzero(locker_deviations>1.)),
                           'same_center':int(np.count_nonzero(locker_deviations<1e-6))})
    return locker_violations
def locker_summarize_feature_flags(rows, geometry, observed_areas):
    items = [locker_support_check(row,geometry,observed_areas) for row in rows]
    locker_counters = {}
    for locker_item in items:
        for locker_column in locker_item.contributing:
            if locker_item.reasons:
                locker_counters[locker_column] = locker_counters.get(locker_column,0) + 1
    return {'review_columns':locker_counters,'observed':len(items),'accepted':sum(locker_item.accepted for locker_item in items),
            'out_of_support':sum(not locker_item.accepted for locker_item in items)}
