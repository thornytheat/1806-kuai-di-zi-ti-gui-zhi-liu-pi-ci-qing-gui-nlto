from collections import Counter
from .contracts import locker_Placement
from .rules import locker_judge, locker_demand_and_limits
from .solver import locker_ranking, locker_reconcile
from ..profile import locker_AREA_NAMES


def locker_build_plan(candidates, budget, excluded=()):
    if not isinstance(budget, int) or isinstance(budget,bool) or not 0 <= budget <= 5000:
        raise ValueError('可用容量须为 0 至 5000 的整数')
    scope = set(excluded)
    if scope.difference(locker_AREA_NAMES):
        raise ValueError('不可用分区不存在')
    locker_remaining = budget
    quantities = Counter()
    placements = []
    locker_sequence = 0
    for locker_item in locker_ranking(candidates):
        if locker_item.reasons:
            locker_placement = locker_Placement(locker_item,'manual',0,None,locker_item.reasons)
        elif locker_item.area in scope:
            locker_placement = locker_Placement(locker_item,'held',0,None,('AREA_UNAVAILABLE',))
        elif locker_item.prediction < locker_item.cutoff:
            locker_placement = locker_Placement(locker_item,'monitor',0,None,('BELOW_ACTION_THRESHOLD',))
        elif locker_item.request > locker_remaining:
            locker_placement = locker_Placement(locker_item,'waiting',0,None,('CAPACITY_SHORTFALL',))
        else:
            locker_sequence += 1
            locker_remaining -= locker_item.request
            quantities[locker_item.area] += locker_item.request
            locker_placement = locker_Placement(locker_item,'scheduled',locker_item.request,locker_sequence,('CAPACITY_RESERVED',))
        placements.append(locker_placement)
    return locker_reconcile(placements,budget,quantities)


def locker_affected(before, after):
    locker_previous = {locker_item.candidate.reference: locker_item for locker_item in before.queue}
    if set(locker_previous) != {locker_item.candidate.reference for locker_item in after.queue}:
        raise ValueError('待比较方案不属于同一批单据')
    return [{'reference': locker_item.candidate.reference,'from': locker_previous[locker_item.candidate.reference].state,
             'to': locker_item.state, 'units_delta': locker_item.units-locker_previous[locker_item.candidate.reference].units}
            for locker_item in after.queue if locker_item.state != locker_previous[locker_item.candidate.reference].state or locker_item.units != locker_previous[locker_item.candidate.reference].units]


def locker_reserve_sensitivity(candidates, budget, scope):
    locker_pool = tuple(candidates)
    locker_scenarios = sorted({0, max(0,budget//2), budget, min(5000,budget+max(1,budget//4))})
    locker_previous = None
    locker_output = []
    for locker_tests in locker_scenarios:
        locker_projected = locker_build_plan(locker_pool,locker_tests,scope)
        locker_totals = locker_projected.summary()
        locker_winner = {locker_job.candidate.reference for locker_job in locker_projected.queue if locker_job.state=='scheduled'}
        locker_output.append({'capacity':locker_tests,'used':locker_totals['used'],'remaining':locker_totals['remaining'],
                       'routed':sorted(locker_winner),'gained':sorted(locker_winner-locker_previous) if locker_previous is not None else [],
                       'lost':sorted(locker_previous-locker_winner) if locker_previous is not None else []})
        locker_previous = locker_winner
    return locker_output


def locker_availability_impact(candidates, budget):
    locker_frozen = tuple(candidates)
    locker_actual = locker_build_plan(locker_frozen,budget)
    locker_studies = []
    for area in locker_AREA_NAMES:
        locker_withheld = locker_build_plan(locker_frozen,budget,[area])
        locker_changes = locker_affected(locker_actual,locker_withheld)
        locker_studies.append({'area':area,'released':locker_actual.remaining-locker_withheld.remaining,
                        'affected':len(locker_changes),'released_from_area':dict(locker_actual.area_usage)[area],
                        'newly_scheduled':sum(row['to']=='scheduled' and row['from']!='scheduled' for row in locker_changes)})
    return locker_studies
