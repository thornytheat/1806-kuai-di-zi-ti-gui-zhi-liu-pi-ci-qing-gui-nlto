from collections import defaultdict
from datetime import timedelta
from .contracts import locker_Window


def locker_visible_versions(records, at):
    locker_active = {}
    for locker_record in records:
        if locker_record.happened > at or locker_record.received > at:
            continue
        current = locker_active.get(locker_record.reference)
        if current is None or (locker_record.revision, locker_record.received) > (current.revision, current.received):
            locker_active[locker_record.reference] = locker_record
    return tuple(sorted(locker_active.values(), key=lambda ticket: (ticket.happened, ticket.reference)))


def locker_classify_interval(records, low, high, gap):
    locker_visible = locker_visible_versions(records, high)
    candidates = [locker_record for locker_record in locker_visible if low <= locker_record.happened < high]
    locker_exclusions = []
    locker_available = []
    for locker_item in candidates:
        locker_resolved = locker_item.resolved
        if locker_item.happened >= high - gap:
            locker_exclusions.append((locker_item.reference, 'EMBARGO'))
        elif locker_resolved is None or locker_resolved >= high:
            locker_exclusions.append((locker_item.reference, 'LABEL_NOT_MATURE'))
        else:
            locker_available.append(locker_item)
    locker_seen = {locker_item.reference for locker_item in candidates}
    locker_delayed = defaultdict(list)
    for locker_record in records:
        if locker_record.reference not in locker_seen and low <= locker_record.happened < high and locker_record.received > high:
            locker_delayed[locker_record.reference].append(locker_record)
    locker_exclusions.extend((key, 'LATE_DELIVERY') for key in sorted(locker_delayed))
    return tuple(locker_available), tuple(locker_exclusions)


def locker_make_window(records, name, low, high, gap):
    locker_staged, locker_exclusions = locker_classify_interval(records, low, high, gap)
    return locker_Window(name, (low, high), locker_staged, locker_exclusions)


def locker_drop_overlaps(window, keys):
    locker_flagged = tuple((locker_record.reference, 'ALREADY_SEEN') for locker_record in window.booked if locker_record.reference in keys)
    locker_remaining = tuple(locker_record for locker_record in window.booked if locker_record.reference not in keys)
    return locker_Window(window.position, window.dates, locker_remaining, window.excluded + locker_flagged)


def locker_outstanding(records, at, trained):
    keys = {locker_record.reference for locker_record in records if locker_record.happened <= at}
    locker_visible = locker_visible_versions(records, at)
    live = tuple(ticket for ticket in locker_visible if ticket.reference not in trained
                 and (ticket.resolved is None or ticket.resolved > at))
    locker_carried = tuple(sorted(keys.difference(ticket.reference for ticket in locker_visible)))
    return live, locker_carried
