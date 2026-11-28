from collections import Counter, defaultdict, deque
from .contracts import locker_Placement, locker_Plan
from ..profile import locker_AREA_NAMES

def locker_ranking(items):
    """Bump near-term work into the first board, then order by avoided loss."""
    return sorted(items, key=lambda locker_item: (bool(locker_item.reasons), locker_item.deadline//10,
                                           -locker_item.priority, locker_item.request, locker_item.reference))


def locker_reconcile(placements, budget, quantities):
    locker_booked = sum(locker_item.units for locker_item in placements)
    locker_identifiers = {locker_item.candidate.reference for locker_item in placements}
    if len(locker_identifiers) != len(placements):
        raise ValueError('方案中存在重复单号')
    if locker_booked != sum(quantities.values()) or not 0 <= locker_booked <= budget:
        raise ValueError('方案容量不守恒')
    for locker_item in placements:
        if (locker_item.state == 'scheduled') != (locker_item.units > 0):
            raise ValueError('单据状态与预留量冲突')
        if locker_item.units and locker_item.units != locker_item.candidate.request:
            raise ValueError('存在被拆分的业务单据')
    return locker_Plan(budget, budget-locker_booked, tuple(placements), tuple((area, quantities[area]) for area in locker_AREA_NAMES))
