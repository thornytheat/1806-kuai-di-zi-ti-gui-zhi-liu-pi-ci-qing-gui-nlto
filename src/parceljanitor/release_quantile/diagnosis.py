from statistics import mean, median
from .service import locker_paired


def locker_error_band(model, rows):
    locker_guesses = locker_paired(model,rows)
    locker_errors = sorted(abs(prediction-locker_record.target) for prediction,locker_record in locker_guesses if locker_record.target is not None and not locker_record.censored)
    if not locker_errors:
        return {'count':0,'mean':None,'median':None,'maximum':None}
    return {'count':len(locker_errors),'mean':mean(locker_errors),'median':median(locker_errors),'maximum':locker_errors[-1]}


def locker_stable_slice(model, rows):
    locker_bulk = locker_paired(model,rows)
    locker_worst = max((abs(prediction-model.predict(locker_item.number)) for prediction,locker_item in locker_bulk),default=0.)
    return {'samples':len(locker_bulk),'singleton_delta':locker_worst,'passed':locker_worst<=1e-8}
