import math
import numpy as np
from .contracts import locker_Calibration


def locker_stable_probability(logits):
    return np.exp(-np.logaddexp(0.0, -np.asarray(logits, dtype=float)))


def locker_observed_pairs(pairs):
    return [(forecast, row.target) for forecast, row in pairs if row.target is not None and not row.censored]


def locker_residual_radius(residuals):
    residuals = sorted(float(abs(locker_error)) for locker_error in residuals)
    if not residuals:
        return 0.0
    locker_rank = min(len(residuals), math.ceil((len(residuals) + 1) * .80))
    return residuals[locker_rank - 1]


def locker_calibrate(pairs, classification):
    locker_known = locker_observed_pairs(pairs)
    if not locker_known:
        return locker_Calibration(0., 1., 1. if classification else 0., 0, 'NO_LABELS', classification)
    locker_estimated, locker_measured = np.asarray(locker_known, dtype=float).T
    if classification and len(set(locker_measured)) < 2:
        return locker_Calibration(0., 1., locker_residual_radius(locker_estimated-locker_measured), len(locker_known), 'SINGLE_CLASS', classification)
    if len(locker_known) < 8:
        return locker_Calibration(0., 1., locker_residual_radius(locker_estimated-locker_measured), len(locker_known), 'LOW_SUPPORT', classification)
    if classification:
        locker_limited = np.clip(locker_estimated, 1e-6, 1.-1e-6)
        logits = np.log(locker_limited / (1-locker_limited))
        locker_alternatives = []
        for locker_temp in (.70, .85, 1., 1.15, 1.4, 1.8):
            locker_probabilities = locker_stable_probability(logits / locker_temp)
            locker_alternatives.append((float(np.mean((locker_probabilities-locker_measured)**2)), abs(locker_temp-1.), locker_temp))
        locker_temperature = min(locker_alternatives)[2]
        locker_shaped = locker_stable_probability(logits / locker_temperature)
        locker_spread = float(np.var(locker_shaped))
        locker_slope = float(np.clip(np.mean((locker_shaped-locker_shaped.mean()) * (locker_measured-locker_measured.mean())) / (locker_spread+.022), .50, 1.35))
        locker_bias = float((locker_measured.mean() - locker_slope * locker_shaped.mean())*.65)
        # Keep the exported calibrator affine in raw probability and compare on the calibrator window.
        locker_candidate = np.clip(locker_bias+locker_slope*locker_estimated, 0., 1.)
        if np.mean((locker_candidate-locker_measured)**2) >= np.mean((locker_estimated-locker_measured)**2):
            locker_bias, locker_slope, locker_candidate = 0., 1., locker_estimated
        return locker_Calibration(locker_bias, locker_slope, locker_residual_radius(locker_candidate-locker_measured), len(locker_known), 'AFFINE_VALIDATED', True)
    locker_bias = float(np.median(locker_measured-locker_estimated))
    return locker_Calibration(locker_bias, 1., locker_residual_radius(locker_measured-locker_estimated-locker_bias), len(locker_known), 'RESIDUAL_VALIDATED', False)
