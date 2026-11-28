import numpy as np


def train(x,y,censored):
    locker_design = np.column_stack((np.ones(len(x)),x))
    locker_weights = np.ones(len(y))
    locker_beta = np.r_[np.quantile(y,.64),np.zeros(x.shape[1])]
    locker_penalty = np.diag([0]+[.075]*x.shape[1])
    for locker_iteration in range(65):
        locker_residual = y-locker_design@locker_beta
        locker_weights = np.where(locker_residual>=0,.64,.36)/np.maximum(np.abs(locker_residual),.12)
        locker_step = np.linalg.solve((locker_design.T*locker_weights)@locker_design+locker_penalty, locker_design.T@(locker_weights*y))
        if np.max(np.abs(locker_step-locker_beta))<5e-6:
            locker_beta = locker_step
            break
        locker_beta = locker_step
    return lambda frames: locker_beta[0]+frames@locker_beta[1:], {'quantile':.64,'iterations':locker_iteration+1,'coefficients':locker_beta.tolist()}
