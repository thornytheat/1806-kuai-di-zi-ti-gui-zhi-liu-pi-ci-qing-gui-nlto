from collections import Counter
from .contracts import locker_ShiftReport
from .buckets import locker_column_shift, locker_fit_breaks, locker_hist_counts, locker_psi
from ..locker_load.service import locker_FEATURE_NAMES, locker_support_check
from ..profile import locker_AREA_NAMES


def locker_watch(reference, present, geometry):
    locker_known = {row.area for row in reference}
    locker_outside = Counter(row.area for row in present if not locker_support_check(row, geometry, locker_known).accepted)
    locker_old_areas = Counter(row.area for row in reference)
    locker_new_areas = Counter(row.area for row in present)
    locker_buckets = [locker_column_shift(name, [r.number[i] for r in reference], [r.number[i] for r in present])
               for i, name in enumerate(locker_FEATURE_NAMES)]
    locker_risk = sum(locker_outside.values())
    locker_areas = tuple({'area': name, 'training': locker_old_areas[name], 'current': locker_new_areas[name], 'outside': locker_outside[name],
                   'share_delta': round(locker_new_areas[name]/max(1,len(present))-locker_old_areas[name]/max(1,len(reference)), 5)}
                  for name in locker_AREA_NAMES)
    locker_maximum = max(locker_entry.divergence for locker_entry in locker_buckets)
    if not present:
        locker_level = 'EMPTY'
    elif locker_risk/len(present) > .25:
        locker_level = 'HIGH_OOD'
    elif locker_maximum >= .25:
        locker_level = 'WATCH_SHIFT'
    else:
        locker_level = 'STABLE'
    return locker_ShiftReport(tuple(sorted(locker_buckets,key=lambda row: (-row.divergence, row.column))), locker_areas, locker_level, len(present), locker_risk)


def locker_largest_contributors(report, take=3):
    if take < 1:
        raise ValueError('至少保留一列漂移证据')
    return tuple(locker_feature.public() for locker_feature in report.features[:take])


def locker_conditional_population(report, reference, present):
    # A global mix change can hide a stable process in each work area.
    locker_evidence = []
    for area in locker_AREA_NAMES:
        locker_previous = tuple(row for row in reference if row.area==area)
        current = tuple(row for row in present if row.area==area)
        if not locker_previous or not current:
            locker_evidence.append({'area':area,'state':'NO_PAIR','source':len(locker_previous),'present':len(current),'variables':[]})
            continue
        locker_components = []
        for locker_column, name in enumerate(locker_FEATURE_NAMES):
            source = [row.number[locker_column] for row in locker_previous]
            locker_delivered = [row.number[locker_column] for row in current]
            locker_candidate = locker_column_shift(name,source,locker_delivered)
            locker_overall = next(locker_item for locker_item in report.features if locker_item.column==locker_candidate.column)
            locker_components.append({'feature':name,'conditional_psi':locker_candidate.divergence,
                               'global_psi':locker_overall.divergence,'excess':locker_candidate.divergence-locker_overall.divergence})
        locker_evidence.append({'area':area,'state':'LOW_COUNTS' if min(len(locker_previous),len(current))<8 else 'COMPARABLE',
                         'source':len(locker_previous),'present':len(current),
                         'variables':sorted(locker_components,key=lambda locker_item:(-locker_item['conditional_psi'],locker_item['feature']))})
    return locker_evidence


def locker_isolate_mix(reference,present):
    locker_source_areas = Counter(locker_item.area for locker_item in reference)
    locker_current_areas = Counter(locker_item.area for locker_item in present)
    if not locker_source_areas or not locker_current_areas:
        return {'balance':0.,'focus':None,'rows':[]}
    locker_n_old,locker_n_new = sum(locker_source_areas.values()),sum(locker_current_areas.values())
    locker_entries = []
    for area in locker_AREA_NAMES:
        locker_previous = locker_source_areas[area]/locker_n_old
        current = locker_current_areas[area]/locker_n_new
        locker_entries.append({'area':area,'before':locker_previous,'now':current,'distance':abs(current-locker_previous)})
    locker_dominant = max(locker_entries,key=lambda locker_item:(locker_item['distance'],locker_item['area']))
    return {'balance':sum(locker_item['distance'] for locker_item in locker_entries)/2,'focus':locker_dominant['area'],'rows':locker_entries}


def locker_window_feedback(area, baseline, current, threshold=.25):
    from math import isfinite
    if threshold<=0 or not isfinite(threshold):
        raise ValueError('漂移报警线须为正有限值')
    baseline = [row for row in baseline if row.area==area]
    current = [row for row in current if row.area==area]
    if not baseline or not current:
        return []
    locker_identified = []
    for locker_column, name in enumerate(locker_FEATURE_NAMES):
        locker_score = locker_column_shift(name,[row.number[locker_column] for row in baseline],[row.number[locker_column] for row in current])
        if locker_score.divergence>=threshold:
            locker_identified.append(locker_score.public())
    return sorted(locker_identified,key=lambda locker_item:(-locker_item['psi'],locker_item['feature']))
def locker_paired_historical_reasons(present,geometry,reference):
    locker_known = {locker_record.area for locker_record in reference}
    locker_suspect = [locker_support_check(locker_record,geometry,locker_known) for locker_record in present]
    counts = Counter(code for locker_finding in locker_suspect for code in locker_finding.reasons)
    return {'items':len(locker_suspect),'review':sum(not locker_finding.accepted for locker_finding in locker_suspect),
            'reasons':dict(counts),'furthest':max((locker_item.novelty for locker_item in locker_suspect),default=0.)}

def locker_observable_shift_alerts(present, reference, geometry):
    current = tuple(present)
    locker_training = tuple(reference)
    locker_changes = locker_watch(locker_training,current,geometry)
    return [{'area':area,'alerts':locker_window_feedback(area,locker_training,current)} for area in locker_AREA_NAMES
            if any(locker_part['area']==area and locker_part['current']>=3 for locker_part in locker_changes.areas)]
