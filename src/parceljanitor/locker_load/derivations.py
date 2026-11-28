from .contracts import locker_Signals

locker_FEATURE_NAMES = ('stay_hours', 'blocked_cells', 'peak_orders', 'notice_age', 'overstay_pressure', 'saturated_cells', 'arrival_overlap', 'notice_decay')


def locker_derive(values):
    locker_stay_hours, locker_blocked_cells, locker_peak_orders, locker_notice_age = locker_scaled_inputs(values)
    locker_overstay_pressure = locker_stay_hours*locker_blocked_cells
    locker_saturated_cells = locker_blocked_cells*locker_peak_orders
    locker_arrival_overlap = max(locker_peak_orders-locker_blocked_cells,0)
    locker_notice_decay = locker_notice_age*(1-locker_stay_hours)
    return (locker_stay_hours, locker_blocked_cells, locker_peak_orders, locker_notice_age,
            locker_overstay_pressure, locker_saturated_cells, locker_arrival_overlap, locker_notice_decay)


def locker_signal_row(ticket):
    locker_derived = locker_derive(ticket.readings)
    return locker_Signals(ticket.reference, ticket.area, locker_derived, ticket.readings, ticket.outcome, ticket.censored)


def locker_scaled_inputs(values):
    locker_stay_hours, locker_blocked_cells, locker_peak_orders, locker_notice_age = values
    locker_stay_hours_fraction = (locker_stay_hours - 2.) / (40. - 2.)
    locker_blocked_cells_fraction = (locker_blocked_cells - 2.) / (36. - 2.)
    locker_peak_orders_fraction = (locker_peak_orders - 3.) / (49. - 3.)
    locker_notice_age_fraction = (locker_notice_age - 1.) / (16. - 1.)
    return locker_stay_hours_fraction, locker_blocked_cells_fraction, locker_peak_orders_fraction, locker_notice_age_fraction


def locker_feature_facts(values):
    locker_normalized = locker_scaled_inputs(values)
    locker_calculated = locker_derive(values)
    return [{'field': name, 'raw': raw, 'position': round(locker_pos, 4), 'derived': round(locker_mix, 5)}
            for name, raw, locker_pos, locker_mix in zip(locker_FEATURE_NAMES[:4], values, locker_normalized, locker_calculated[4:], strict=True)]
