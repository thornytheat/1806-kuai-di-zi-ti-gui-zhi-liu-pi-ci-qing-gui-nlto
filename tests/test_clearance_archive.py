from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from csv import DictReader
from io import StringIO
import pytest
from parceljanitor.clearance_archive.service import locker_ReceiptStore,locker_export_plan,locker_fingerprint
from parceljanitor.clearance_archive.contracts import locker_StalePlan,locker_ReplayConflict


def test_delivery_csv_has_exact_count_and_capacity(session):
    key,plan,_=session.preview()
    locker_result=locker_export_plan(plan,key)
    rows=list(DictReader(StringIO(locker_result.contents.decode('utf-8-sig'))))
    assert len(rows)==locker_result.row_count==len(plan.queue)
    assert sum(int(row['units']) for row in rows)==plan.summary()['used']
    assert sha256(locker_result.contents).hexdigest()==locker_result.sha256


def test_issue_is_idempotent_and_versioned(tmp_path):
    store=locker_ReceiptStore(tmp_path/'book.db')
    locker_first,locker_fresh=store.publish('same-key','测试复核员',0,{'slots':9})
    locker_again,locker_replayed=store.publish('same-key','测试复核员',0,{'slots':9})
    assert locker_first==locker_again and locker_fresh and not locker_replayed
    locker_next_row,_=store.publish('different-key','测试复核员',1,{'slots':10})
    assert locker_next_row.revision==2 and locker_next_row.supersedes==locker_first.fingerprint
    assert store.revision(1)==locker_first


def test_changed_input_rejects_old_preview(session):
    # TRAP-54
    before,_,_=session.preview()
    locker_different,_,_=session.preview(0)
    assert before!=locker_different
    assert before==session.preview()[0]
    assert locker_fingerprint({'b':2,'a':1})==locker_fingerprint({'a':1,'b':2})


def test_changed_replay_payload_reports_conflict(tmp_path):
    store=locker_ReceiptStore(tmp_path/'book.db')
    store.publish('same-key','测试复核员',0,{'slots':9})
    with pytest.raises(locker_ReplayConflict):
        store.publish('same-key','测试复核员',1,{'slots':15})
    assert len(store.timeline())==1


def test_concurrent_version_collision_never_double_signs(tmp_path):
    store=locker_ReceiptStore(tmp_path/'book.db')
    def perform(j):
        try:
            return store.publish(f'key-{j}','测试复核员',0,{'candidate':j})[0].revision
        except locker_StalePlan:
            return None
    with ThreadPoolExecutor(max_workers=3) as locker_workers:
        locker_results=list(locker_workers.map(perform,range(3)))
    assert locker_results.count(1)==1
    assert len(store.timeline())==1


def test_sql_parameters_keep_operator_text(tmp_path):
    store=locker_ReceiptStore(tmp_path/'book.db')
    operator="O'Liu / 晚班"
    locker_result,_=store.publish('safe-idempotency',operator,0,{'sheet':'完整'})
    assert locker_result.operator==operator
    assert store.latest().payload=={'sheet':'完整'}


def test_signoff_verification_detects_changed_payload(tmp_path):
    from parceljanitor.clearance_archive.service import locker_verify_receipt_chain
    store=locker_ReceiptStore(tmp_path/'book.db')
    locker_original,_=store.publish('version-one','测试复核员',0,{'slots':9})
    store.publish('version-two','测试复核员',1,{'slots':10})
    assert locker_verify_receipt_chain(store)['healthy']
    from contextlib import closing
    with closing(store.connect()) as locker_conn:
        locker_conn.execute('UPDATE runbook SET document=? WHERE revision=?',('{"slots":11}',locker_original.revision))
    locker_audit=locker_verify_receipt_chain(store)
    assert not locker_audit['healthy']
    assert locker_audit['violations']==['PAYLOAD_MISMATCH:1']


def test_signed_report_totals_can_be_replayed(session,tmp_path):
    from parceljanitor.clearance_archive.service import locker_signed_batch_totals,locker_signed_review_queue
    store=locker_ReceiptStore(tmp_path/'book.db')
    locker_signed=session.document()
    locker_entry,_=store.publish('docket-check','测试复核员',0,locker_signed)
    report=locker_signed_batch_totals(store,locker_entry.revision)
    assert report['cleared'] and report['total']==locker_signed['summary']['total']
    assert sum(report['by_area'].values())==locker_signed['summary']['used']
    locker_jobs=locker_signed_review_queue(store,locker_entry.revision)
    assert all(row['state']=='manual' for row in locker_jobs)
    assert len(locker_jobs)==locker_signed['summary']['states']['manual']
    assert locker_signed_batch_totals(store,77) is None
    assert locker_signed_review_queue(store,77) is None
