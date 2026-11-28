from io import StringIO
import csv
import pytest
from parceljanitor.workflow import locker_DEFAULT_INPUT
from parceljanitor.parcel_manifest.service import locker_reconcile_delivery
from parceljanitor.parcel_manifest.parser import number,locker_timestamp,locker_InvalidRow


def test_delivery_conservation():
    locker_result = locker_reconcile_delivery(locker_DEFAULT_INPUT.read_bytes())
    assert locker_result.reconciles
    assert locker_result.delivery_count > 220
    assert len(locker_result.digest) == 64
    assert len({locker_entry.identity() for locker_entry in locker_result.rows}) == len(locker_result.rows)


def test_revision_collision_quarantines_both():
    # TRAP-14
    locker_batch = locker_reconcile_delivery(locker_DEFAULT_INPUT.read_bytes())
    locker_conflicts = [row for row in locker_batch.rejected if row.reason=='REVISION_CONFLICT']
    assert len(locker_conflicts)==2
    assert locker_conflicts[0].reference==locker_conflicts[1].reference
    assert all(locker_entry.reference!=locker_conflicts[0].reference for locker_entry in locker_batch.rows)


def test_duplicate_is_not_a_conflict():
    locker_batch = locker_reconcile_delivery(locker_DEFAULT_INPUT.read_bytes())
    locker_duplicate = next(row for row in locker_batch.rejected if row.reason=='REDELIVERY')
    locker_winning = [row for row in locker_batch.rows if row.reference==locker_duplicate.reference]
    assert len(locker_winning)==1 and locker_winning[0].row<locker_duplicate.row


def test_flexible_number_with_strict_groups():
    assert number('１,２３０.５','reading')==1230.5
    with pytest.raises(locker_InvalidRow,match='reading'):
        number('1,2','reading')
    with pytest.raises(locker_InvalidRow) as locker_error:
        number('NaN','outcome')
    assert locker_error.value.code=='NONFINITE_READING'


def test_explicit_offset_and_clock_order():
    assert locker_timestamp('2025-04-08T08:00+08:00','received')==locker_timestamp('2025-04-08T00:00Z','received')
    with pytest.raises(locker_InvalidRow) as locker_error:
        locker_timestamp('2025-04-08T08:00','received')
    assert locker_error.value.code=='BAD_TIMESTAMP'


def test_empty_schema_is_a_delivery_error():
    with pytest.raises(ValueError,match='列缺失'):
        locker_reconcile_delivery(b'unknown\n')


def test_reordered_header_preserves_payloads():
    source=list(csv.reader(StringIO(locker_DEFAULT_INPUT.read_text(encoding='utf-8-sig'))))[:9]
    locker_stream=StringIO(newline='')
    csv.writer(locker_stream).writerows([locker_entry[::-1] for locker_entry in source])
    locker_reversed_batch=locker_reconcile_delivery(locker_stream.getvalue().encode())
    locker_compare=StringIO(newline='')
    csv.writer(locker_compare).writerows(source)
    locker_original=locker_reconcile_delivery(locker_compare.getvalue().encode())
    assert [locker_entry.payload() for locker_entry in locker_reversed_batch.rows]==[locker_entry.payload() for locker_entry in locker_original.rows]


def test_utf8_bom_repeated_header_has_own_reason():
    locker_delivery = locker_reconcile_delivery(locker_DEFAULT_INPUT.read_bytes())
    locker_repeated = [locker_entry for locker_entry in locker_delivery.rejected if locker_entry.reason=='REPEATED_HEADER']
    assert len(locker_repeated)==1
    assert locker_repeated[0].row==locker_delivery.delivery_count+1
    assert locker_repeated[0].reference==''


def test_legacy_export_is_readable():
    locker_original = locker_DEFAULT_INPUT.read_text(encoding='utf-8-sig')
    expected = locker_reconcile_delivery(locker_original.encode('utf-8'))
    locker_legacy = locker_reconcile_delivery(locker_original.encode('gb18030'))
    assert locker_legacy.rows==expected.rows
    assert locker_legacy.rejected==expected.rejected
    assert locker_legacy.digest!=expected.digest


def test_event_receipt_protection():
    with locker_DEFAULT_INPUT.open(encoding='utf-8-sig',newline='') as source:
        locker_cols,locker_entry = [next(locker_feed) for locker_feed in [csv.reader(source),csv.reader(source)]]
    locker_entry[3]='2020-04-08T00:00Z'
    locker_output=StringIO(newline='')
    csv.writer(locker_output).writerows([locker_cols,locker_entry])
    locker_result=locker_reconcile_delivery(locker_output.getvalue().encode())
    assert locker_result.rejected[0].reason=='RECEIVED_BEFORE_EVENT'
    assert locker_result.reconciles and not locker_result.rows
