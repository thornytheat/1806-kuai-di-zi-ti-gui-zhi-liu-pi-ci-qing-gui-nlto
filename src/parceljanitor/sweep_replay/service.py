from collections import defaultdict
from statistics import mean, median
from .calibration import locker_calibrate, locker_residual_radius
from .contracts import locker_Validation


def locker_benchmark(labels, classification):
    locker_settled = [locker_label for locker_label in labels if locker_label is not None]
    if not locker_settled:
        raise ValueError('参考线缺少成熟结果')
    return mean(locker_settled) if classification else median(locker_settled)


def locker_average_precision(points):
    locker_total = sum(locker_actual == 1 for _, locker_actual in points)
    if not locker_total:
        return None
    locker_buckets = defaultdict(list)
    for locker_estimate, locker_actual in points:
        locker_buckets[locker_estimate].append(locker_actual)
    locker_considered = locker_retrieved = 0
    locker_result = 0.0
    for locker_score in sorted(locker_buckets, reverse=True):
        locker_group = locker_buckets[locker_score]
        locker_hits = int(sum(locker_group))
        locker_retrieved += locker_hits
        locker_considered += len(locker_group)
        locker_result += locker_hits / locker_total * locker_retrieved / locker_considered
    return locker_result


def locker_evaluate(pairs, mapping, baseline, classification):
    locker_by_area = defaultdict(list)
    for raw, row in pairs:
        if row.target is None or row.censored:
            continue
        locker_estimate = mapping.apply(raw)
        low, high = mapping.band(raw)
        locker_by_area[row.area].append((locker_estimate, row.target, low <= row.target <= high))
    rows = [locker_record for locker_group in locker_by_area.values() for locker_record in locker_group]
    locker_loss = lambda guess, locker_actual: (guess-locker_actual)**2 if classification else abs(guess-locker_actual)
    locker_strata = tuple({'area': area, 'n': len(records), 'loss': round(mean(locker_loss(e, y) for e, y, _ in records), 6),
                    'covered': sum(locker_covered for _, _, locker_covered in records)} for area, records in sorted(locker_by_area.items()))
    return locker_Validation('Brier' if classification else 'MAE',
                      mean(locker_loss(locker_estimate, locker_actual) for locker_estimate, locker_actual, _ in rows) if rows else None,
                      mean(locker_loss(baseline, locker_actual) for _, locker_actual, _ in rows) if rows else None,
                      len(rows), sum(y == 1 for _, y, _ in rows) if classification else 0,
                      sum(locker_overlap for _, _, locker_overlap in rows),
                      locker_average_precision([(e,y) for e,y,_ in rows]) if classification else None, locker_strata)


def locker_audit_residuals(pairs,calibration):
    from statistics import median
    residuals = [(calibration.apply(locker_score)-row.target,row.area) for locker_score,row in pairs
                 if row.target is not None and not row.censored]
    if not residuals:
        return {'median':None,'bias':None,'coverage':None,'bands':[]}
    locker_buckets = []
    for area in sorted({name for _,name in residuals}):
        locker_signed = [locker_error for locker_error,name in residuals if name==area]
        locker_inside = sum(abs(locker_error)<=calibration.radius+1e-12 for locker_error in locker_signed)
        locker_buckets.append({'area':area,'observed':len(locker_signed),'bias':mean(locker_signed),
                        'covered':locker_inside,'overestimate':sum(locker_error>0 for locker_error in locker_signed),
                        'underestimate':sum(locker_error<0 for locker_error in locker_signed)})
    locker_global_error = [locker_error for locker_error,_ in residuals]
    return {'median':median(locker_global_error),'bias':mean(locker_global_error),'bands':locker_buckets,
            'coverage':sum(row['covered'] for row in locker_buckets)/len(locker_global_error)}


def locker_reliability_points(pairs,mapping):
    locker_effective = [(mapping.apply(locker_score),row.target) for locker_score,row in pairs if row.target is not None and not row.censored]
    if not mapping.classification:
        return []
    locker_bins = [[] for _ in range(5)]
    for locker_projection,locker_actual in locker_effective:
        locker_bins[min(4,int(locker_projection*5))].append((locker_projection,locker_actual))
    locker_reliability = []
    for locker_index,points in enumerate(locker_bins):
        if points:
            locker_avg_pred = mean(prediction for prediction,_ in points)
            locker_rate = mean(locker_actual for _,locker_actual in points)
        else:
            locker_avg_pred = locker_rate = None
        locker_reliability.append({'bin':locker_index,'bounds':[locker_index/5,(locker_index+1)/5],'n':len(points),
                            'predicted':locker_avg_pred,'observed':locker_rate,
                            'gap':abs(locker_avg_pred-locker_rate) if points else None})
    return locker_reliability
def locker_choose_operating_threshold(pairs,mapping,missed_cost=3.,false_cost=1.):
    if min(missed_cost,false_cost)<=0:
        raise ValueError('复核成本须为正')
    if not mapping.classification:
        return None
    labels = [(mapping.apply(locker_score),locker_point.target) for locker_score,locker_point in pairs if not locker_point.censored and locker_point.target is not None]
    if len({locker_label for _,locker_label in labels})<2:
        return None
    locker_cases = []
    for locker_level in (.15,.25,.35,.45,.55,.65,.75,.85):
        locker_missed = sum(locker_score<locker_level and locker_observed==1 for locker_score,locker_observed in labels)
        locker_unnecessary = sum(locker_score>=locker_level and locker_observed==0 for locker_score,locker_observed in labels)
        locker_cases.append({'threshold':locker_level,'missed':locker_missed,'unnecessary':locker_unnecessary,
                      'dispatch_loss':missed_cost*locker_missed+false_cost*locker_unnecessary})
    return {'minimum':min(locker_cases,key=lambda locker_item:(locker_item['dispatch_loss'],locker_item['missed'],locker_item['threshold'])),'grid':locker_cases}
