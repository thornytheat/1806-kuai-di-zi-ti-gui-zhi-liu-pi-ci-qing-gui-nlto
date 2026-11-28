from collections import defaultdict
from hashlib import sha256
from .contracts import locker_ImportBatch, locker_Rejection
from .parser import locker_InvalidRow, locker_parse_rows, locker_parse_ticket


def locker_reconcile_delivery(payload):
    locker_indexed = defaultdict(list)
    locker_quarantine = []
    locker_delivery_count = 0
    for row, header, values in locker_parse_rows(payload):
        locker_delivery_count += 1
        if tuple(values) == header:
            locker_quarantine.append(locker_Rejection(row, '', 'REPEATED_HEADER', '交付文件分段表头'))
            continue
        locker_candidate = values[header.index('reference')] if len(values) == len(header) else ''
        try:
            locker_record = locker_parse_ticket(row, header, values)
        except locker_InvalidRow as locker_error:
            locker_quarantine.append(locker_Rejection(row, locker_candidate[:48], locker_error.code, str(locker_error)))
        else:
            locker_indexed[locker_record.identity()].append(locker_record)
    locker_accepted = []
    for key, locker_versions in sorted(locker_indexed.items()):
        locker_branches = {locker_item.payload() for locker_item in locker_versions}
        if len(locker_branches) == 1:
            locker_accepted.append(locker_versions[0])
            locker_rejected = locker_versions[1:]
            code = 'REDELIVERY'
        else:
            locker_rejected = locker_versions
            code = 'REVISION_CONFLICT'
        for locker_record in locker_rejected:
            locker_quarantine.append(locker_Rejection(locker_record.row, key[0], code, f'修订 {key[1]}'))
    locker_result = locker_ImportBatch(tuple(locker_accepted), tuple(sorted(locker_quarantine, key=lambda locker_item: locker_item.row)),
                         locker_delivery_count, sha256(payload).hexdigest())
    if not locker_result.reconciles:
        raise ValueError('导入笔数未对平')
    return locker_result
