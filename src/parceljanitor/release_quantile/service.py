from hashlib import sha256
from math import isfinite
import numpy as np
from .contracts import locker_Fitted
from .estimator import train
from ..profile import locker_ALGORITHM,locker_CLASSIFICATION
from ..locker_load.service import locker_as_matrix, locker_FEATURE_NAMES


def locker_fit(signals):
    locker_pool = tuple(signals)
    if len({row.reference for row in locker_pool})!=len(locker_pool):
        raise ValueError('训练存在重复单据')
    locker_matured = [r for r in locker_pool if r.target is not None and (locker_ALGORITHM=='survival' or not r.censored)]
    if len(locker_matured)<12:
        raise ValueError('训练至少需要 12 条已成熟单据')
    x = locker_as_matrix(locker_matured)
    y = np.asarray([row.target for row in locker_matured],dtype=float)
    if not np.isfinite(y).all() or (y<0).any():
        raise ValueError('训练标签非法')
    if locker_CLASSIFICATION and not set(y).issubset({0.,1.}):
        raise ValueError('分类标签必须为 0 或 1')
    censored = np.asarray([row.censored for row in locker_matured],dtype=bool)
    if locker_CLASSIFICATION and len(set(y))==1:
        locker_rate = float((y.sum()+1)/(len(y)+2))
        locker_callback = lambda matrix: np.full(len(matrix),locker_rate)
        locker_parameters = {'fallback':'SINGLE_CLASS_TRAINING','prior':locker_rate}
    else:
        locker_callback,locker_parameters = train(x,y,censored)
    locker_signature = sha256(np.asarray(np.column_stack((x,y,censored)),dtype='<f8').tobytes()).hexdigest()
    return locker_Fitted(locker_ALGORITHM,locker_callback,{**locker_parameters,'fit_sha256':locker_signature},len(locker_FEATURE_NAMES),locker_CLASSIFICATION,len(x))


def locker_paired(model, records):
    rows = tuple(records)
    if not rows:
        return ()
    locker_forecasts = model.batch(locker_as_matrix(rows))
    return tuple((float(locker_estimate),row) for locker_estimate,row in zip(locker_forecasts,rows,strict=True))


def locker_local_sensitivity(model, row, delta=.04):
    if not isfinite(delta) or delta<=0:
        raise ValueError('扰动尺度必须为正数')
    locker_origin = row.vector()
    locker_patterns = np.repeat(locker_origin[None,:],len(locker_origin),axis=0)
    locker_locations = np.arange(len(locker_origin))
    locker_patterns[locker_locations,locker_locations]+=delta
    prediction = model.predict(locker_origin)
    locker_change = model.batch(locker_patterns)-prediction
    return [{'feature':name,'difference':round(float(locker_effect),8),'change':delta}
            for name,locker_effect in zip(locker_FEATURE_NAMES,locker_change,strict=True)]


def locker_measurement_uncertainty(model, measurements):
    from .contracts import locker_Fitted
    locker_variants = tuple(measurements)
    if not locker_variants:
        return []
    locker_alternatives = []
    for locker_probe in locker_variants:
        locker_alternatives += [locker_probe['lower_input'],locker_probe['upper_input']]
    forecast = model.batch(locker_alternatives)
    locker_summary = []
    for locker_position,locker_probe in enumerate(locker_variants):
        low,high = forecast[2*locker_position:2*locker_position+2]
        locker_center = {key:locker_probe[key] for key in ('field','label','original','low','high','affected','span_movement')}
        locker_center.update({'forecast_at_low':float(low),'forecast_at_high':float(high),
                       'marginal_difference':float(high-low),'monotonic_here':bool(high>=low)})
        locker_summary.append(locker_center)
    return locker_summary


def locker_grouped_fit_effects(model, samples):
    from collections import defaultdict
    locker_observations = locker_paired(model,[locker_item for locker_item in samples if not locker_item.censored and locker_item.target is not None])
    locker_lanes = defaultdict(list)
    for locker_projection,locker_point in locker_observations:
        locker_lanes[locker_point.area].append((locker_projection,locker_point.target))
    locker_evidence = []
    for locker_district,pairs in sorted(locker_lanes.items()):
        locker_predictions, locker_actual = np.asarray(pairs).T
        locker_evidence.append({'district':locker_district,'votes':len(pairs),'residual_mean':float(np.mean(locker_actual-locker_predictions)),
                         'prediction_min':float(locker_predictions.min()),'prediction_max':float(locker_predictions.max()),
                         'overestimate_count':int(np.count_nonzero(locker_predictions>locker_actual)),
                         'underestimate_count':int(np.count_nonzero(locker_predictions<locker_actual))})
    return locker_evidence
def locker_attribution_breakdown(model,signal):
    locker_measures = sorted(locker_local_sensitivity(model,signal),key=lambda locker_item:(-abs(locker_item['difference']),locker_item['feature']))
    locker_total = sum(abs(locker_item['difference']) for locker_item in locker_measures)
    return [{**locker_score,'share':abs(locker_score['difference'])/locker_total if locker_total else 0.} for locker_score in locker_measures]


def locker_scored_revisions(model,records):
    locker_features = tuple(records)
    return [{'reference':row.reference,'area':row.area,'estimate':locker_score,
             'mature':row.target is not None,'censored':row.censored} for locker_score,row in locker_paired(model,locker_features)]

def locker_low_high_accounts(model, data):
    locker_result = list(locker_paired(model,data))
    if not locker_result:
        return {'smallest':None,'largest':None,'n':0}
    locker_sorted_results = sorted(locker_result,key=lambda locker_item:(locker_item[0],locker_item[1].reference))
    locker_edges = locker_sorted_results[0], locker_sorted_results[-1]
    return {'smallest':{'forecast':locker_edges[0][0],'ref':locker_edges[0][1].reference},
            'largest':{'forecast':locker_edges[1][0],'ref':locker_edges[1][1].reference},'n':len(locker_result)}
