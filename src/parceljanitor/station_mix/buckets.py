import numpy as np
from .contracts import locker_FeatureShift


def locker_hist_counts(values, cuts):
    locker_assignments = np.searchsorted(cuts, values, side='right')
    return np.bincount(locker_assignments, minlength=len(cuts)+1)


def locker_fit_breaks(values):
    if not len(values):
        raise ValueError('漂移参考窗为空')
    source = np.asarray(values, dtype=float)
    raw = np.quantile(source, [.10,.25,.5,.75,.90])
    if np.ptp(source)<1e-9:
        locker_center = float(source[0])
        return (locker_center-max(1e-8, abs(locker_center)*1e-7), locker_center+max(1e-8, abs(locker_center)*1e-7))
    return tuple(float(locker_bound) for locker_bound in np.unique(raw) if source.min() < locker_bound < source.max())


def locker_stabilized_distribution(counts):
    locker_padded = np.asarray(counts, dtype=float) + .5
    return locker_padded / locker_padded.sum()


def locker_psi(reference_counts, live_counts):
    if not sum(live_counts):
        return 0.0
    locker_ref = locker_stabilized_distribution(reference_counts)
    locker_new = locker_stabilized_distribution(live_counts)
    return float(np.sum((locker_new-locker_ref)*np.log(locker_new/locker_ref)))


def locker_column_shift(name, train, live):
    cuts = locker_fit_breaks(train)
    locker_old = locker_hist_counts(train, cuts)
    locker_new = locker_hist_counts(live, cuts)
    return locker_FeatureShift(name, locker_psi(locker_old,locker_new), len(train), len(live),
                        tuple(int(v) for v in locker_old), tuple(int(v) for v in locker_new), cuts)
