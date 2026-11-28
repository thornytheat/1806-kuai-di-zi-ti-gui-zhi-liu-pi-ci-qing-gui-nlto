from datetime import timedelta
from .contracts import locker_Replay
from .timeline import locker_make_window, locker_drop_overlaps, locker_outstanding, locker_visible_versions


def locker_for_decision(records, clock):
    records = tuple(records)
    gap = timedelta(hours=clock.embargo_hours)
    locker_fit = locker_make_window(records, '训练', clock.opened, clock.fit_end, gap)
    if locker_fit.count() < 12:
        raise ValueError('已成熟的训练单据少于 12 条')
    locker_cal = locker_make_window(records, '校准', clock.fit_end, clock.calibration_end, gap)
    locker_cal = locker_drop_overlaps(locker_cal, locker_fit.row_keys())
    locker_audit = locker_make_window(records, '留出', clock.calibration_end, clock.scored, gap)
    locker_observed = locker_fit.row_keys() | locker_cal.row_keys()
    locker_audit = locker_drop_overlaps(locker_audit, locker_observed)
    live, locker_carried = locker_outstanding(records, clock.scored, locker_observed | locker_audit.row_keys())
    return locker_Replay(locker_fit, locker_cal, locker_audit, live, locker_carried)


def locker_revision_chain(records, reference, at):
    locker_relevant = tuple(sorted((row for row in records if row.reference == reference), key=lambda row: row.revision))
    locker_visible = locker_visible_versions(locker_relevant, at)
    locker_winner = locker_visible[0].revision if locker_visible else None
    return tuple({**row.public(), 'state': '未到达' if row.received > at else
                  '使用中' if row.revision == locker_winner else '已替代'}
                 for row in locker_relevant)


def locker_embargo_audit(replay):
    locker_groups = [replay.fit, replay.calibration, replay.audit]
    return {'windows': replay.sections(), 'eligible': sum(locker_group.count() for locker_group in locker_groups),
            'pending_delivery': list(replay.carried),
            'label_not_mature': sum(locker_reason == 'LABEL_NOT_MATURE' for locker_group in locker_groups for _, locker_reason in locker_group.excluded)}


def locker_clock_diagnostics(records, replay, clock):
    from collections import Counter
    from .timeline import locker_visible_versions
    locker_active = locker_visible_versions(records, clock.scored)
    locker_by_key = {ticket.reference: ticket for ticket in locker_active}
    locker_transitions = Counter()
    locker_changes = []
    for locker_record in sorted(records, key=lambda locker_item:(locker_item.reference,locker_item.revision)):
        if locker_record.received > clock.scored or locker_record.happened > clock.scored:
            locker_transitions['FUTURE'] += 1
            locker_visible = locker_by_key.get(locker_record.reference)
            if locker_visible:
                locker_changes.append({'reference':locker_visible.reference,'active_version':locker_visible.revision,
                                'excluded_revision':locker_record.revision,'received':locker_record.received.isoformat()})
        elif locker_by_key[locker_record.reference].revision != locker_record.revision:
            locker_transitions['SUPERSEDED'] += 1
        elif locker_record.resolved and locker_record.resolved <= clock.scored:
            locker_transitions['CLOSED'] += 1
        else:
            locker_transitions['OPEN'] += 1
    return {'by_status':dict(locker_transitions),'changes':locker_changes,'total':sum(locker_transitions.values()),
            'queued':len(replay.live),'oldest_live':min((r.happened.isoformat() for r in replay.live),default=None)}
def locker_cutoff_comparison(records,reference,at,other):
    locker_earlier = locker_revision_chain(records,reference,min(at,other))
    locker_later = locker_revision_chain(records,reference,max(at,other))
    locker_selected = lambda values: next((row for row in values if row['state']=='使用中'),None)
    return {'before':locker_selected(locker_earlier),'after':locker_selected(locker_later),'changed':locker_selected(locker_earlier)!=locker_selected(locker_later)}
