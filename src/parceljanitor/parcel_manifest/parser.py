import csv
import io
import math
import unicodedata
from datetime import datetime, timezone
from .contracts import locker_Record
from ..profile import locker_FIELDS, locker_AREA_NAMES, locker_CLASSIFICATION

locker_BASE_COLUMNS = ('reference', 'area', 'happened', 'received', 'revision', 'resolved', 'outcome', 'censored')
locker_SCHEMA = locker_BASE_COLUMNS + tuple(field[0] for field in locker_FIELDS)

class locker_InvalidRow(ValueError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def locker_timestamp(value, field):
    try:
        locker_result = datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
        if locker_result.utcoffset() is None:
            raise ValueError('offset missing')
    except ValueError as locker_error:
        raise locker_InvalidRow('BAD_TIMESTAMP', field) from locker_error
    return locker_result.astimezone(timezone.utc)


def number(value, field):
    locker_normalized = unicodedata.normalize('NFKC', value).strip()
    if ',' in locker_normalized:
        locker_groups = locker_normalized.partition('.')[0].split(',')
        if not (1 <= len(locker_groups[0].lstrip('-+')) <= 3 and all(len(g) == 3 for g in locker_groups[1:])):
            raise locker_InvalidRow('BAD_NUMBER', field)
    try:
        locker_result = float(locker_normalized.replace(',', ''))
    except ValueError as locker_error:
        raise locker_InvalidRow('BAD_NUMBER', field) from locker_error
    if not math.isfinite(locker_result):
        raise locker_InvalidRow('NONFINITE_READING', field)
    return locker_result


def locker_decode(payload):
    for locker_encoding in ('utf-8-sig', 'gb18030'):
        try:
            return payload.decode(locker_encoding)
        except UnicodeDecodeError:
            pass
    raise ValueError('无法读取交付文件编码')


def locker_parse_rows(payload):
    rows = csv.reader(io.StringIO(locker_decode(payload), newline=''), strict=True)
    try:
        header = tuple(next(rows, ()))
        if len(set(header)) != len(header) or set(header) != set(locker_SCHEMA):
            raise ValueError('交付文件列缺失、重复或未知')
        for row, values in enumerate(rows, 2):
            yield row, header, values
    except csv.Error as locker_error:
        raise ValueError(f'CSV 格式错误，物理行 {rows.line_num}') from locker_error


def locker_parse_ticket(row, header, values):
    if len(values) != len(header):
        raise locker_InvalidRow('COLUMN_COUNT', str(len(values)))
    raw = dict(zip(header, values, strict=True))
    reference = raw['reference'].strip()
    if not reference or len(reference) > 48 or not all(c.isascii() and (c.isalnum() or c in '_-') for c in reference):
        raise locker_InvalidRow('BAD_REFERENCE', reference[:48])
    area = raw['area'].strip()
    if area not in locker_AREA_NAMES:
        raise locker_InvalidRow('UNKNOWN_AREA', area)
    locker_happened = locker_timestamp(raw['happened'], 'happened')
    locker_received = locker_timestamp(raw['received'], 'received')
    if locker_received < locker_happened:
        raise locker_InvalidRow('RECEIVED_BEFORE_EVENT', reference)
    locker_rev = raw['revision'].strip()
    if not locker_rev.isascii() or not locker_rev.isdecimal() or not 1 <= int(locker_rev) <= 9999:
        raise locker_InvalidRow('BAD_REVISION', reference)
    locker_resolved = locker_timestamp(raw['resolved'], 'resolved') if raw['resolved'].strip() else None
    locker_outcome = number(raw['outcome'], 'outcome') if raw['outcome'].strip() else None
    if locker_resolved is not None and locker_resolved < locker_happened:
        raise locker_InvalidRow('OUTCOME_BEFORE_EVENT', reference)
    if (locker_resolved is None) != (locker_outcome is None):
        raise locker_InvalidRow('UNPAIRED_OUTCOME', reference)
    if raw['censored'] not in ('0', '1') or (raw['censored'] == '1' and (locker_CLASSIFICATION or locker_outcome is None)):
        raise locker_InvalidRow('BAD_CENSORING', reference)
    if locker_outcome is not None and (locker_outcome < 0 or (locker_CLASSIFICATION and locker_outcome not in (0., 1.))):
        raise locker_InvalidRow('OUTCOME_RANGE', reference)
    readings = locker_parse_readings(raw)
    return locker_Record(reference, area, locker_happened, locker_received, int(locker_rev), locker_resolved, locker_outcome, readings, row, raw['censored']=='1')


def locker_parse_readings(raw):
    locker_stay_hours = number(raw['stay_hours'], 'stay_hours')
    if not 0 <= locker_stay_hours <= 320:
        raise locker_InvalidRow("READING_RANGE", '格口滞留时长')
    locker_blocked_cells = number(raw['blocked_cells'], 'blocked_cells')
    if not 0 <= locker_blocked_cells <= 288:
        raise locker_InvalidRow("READING_RANGE", '锁闭格口')
    locker_peak_orders = number(raw['peak_orders'], 'peak_orders')
    if not 0 <= locker_peak_orders <= 392:
        raise locker_InvalidRow("READING_RANGE", '晚峰寄存件')
    locker_notice_age = number(raw['notice_age'], 'notice_age')
    if not 0 <= locker_notice_age <= 136:
        raise locker_InvalidRow("READING_RANGE", '末次通知距今')
    return locker_stay_hours, locker_blocked_cells, locker_peak_orders, locker_notice_age
