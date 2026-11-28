import csv
from io import StringIO
from fastapi.testclient import TestClient
from parceljanitor.api import app
from parceljanitor.profile import locker_BASE_CAPACITY


def test_api_runs_full_business_document(monkeypatch,tmp_path):
    monkeypatch.setenv('DECISION_LOG',str(tmp_path/'decisions.db'))
    locker_client=TestClient(app)
    assert locker_client.get('/health').json()['status']=='ok'
    before=locker_client.get('/api/plan').json()['report']
    assert before['summary']['used']>0
    assert before['evidence']['validation']['count']>25
    locker_response=locker_client.post('/api/preview',json={'capacity':0})
    assert locker_response.status_code==200
    after=locker_response.json()['report']
    assert after['summary']['used']==0
    assert locker_response.json()['comparison']['changed']
    locker_first=before['queue'][0]['reference']
    assert locker_client.get('/api/records/'+locker_first).json()['reference']==locker_first
    assert locker_client.get('/api/records/not-found').status_code==404
    locker_rejected=locker_client.get('/api/rejections').json()['rows']
    assert len(locker_rejected)==before['evidence']['source']['rejected']
    locker_csv_result=locker_client.get('/api/export?capacity=0')
    rows=list(csv.DictReader(StringIO(locker_csv_result.content.decode('utf-8-sig'))))
    assert len(rows)==after['summary']['total'] and sum(int(row['units']) for row in rows)==0
    payload={'capacity':0,'unavailable':[],'fingerprint':after['fingerprint'],'operator':'验收复核员',
             'key':'check-end-to-end','expected_revision':0}
    locker_issue=locker_client.post('/api/issue',json=payload)
    assert locker_issue.status_code==201 and locker_issue.json()['revision']==1
    assert locker_client.post('/api/issue',json=payload).status_code==200
    assert locker_client.post('/api/issue',json={**payload,'capacity':locker_BASE_CAPACITY}).status_code==409
    assert locker_client.get('/api/issued/1').json()==locker_issue.json()


def test_diagnostics_and_records_cite_same_training_window(monkeypatch,tmp_path):
    monkeypatch.setenv('DECISION_LOG',str(tmp_path/'decisions.db'))
    locker_client=TestClient(app)
    reference=locker_client.get('/api/plan').json()['report']['queue'][0]['reference']
    locker_detail=locker_client.get('/api/records/'+reference).json()
    assert {row['field'] for row in locker_detail['measurement_bounds']}=={row['field'] for row in locker_detail['signals']}
    locker_horizon=locker_client.get('/api/diagnostics').json()
    assert sum(row['observed'] for row in locker_horizon['residuals']['bands'])>25
    assert len(locker_horizon['area_impact'])==3
    assert locker_horizon['capacity_sensitivity'][0]['capacity']==0
    assert locker_horizon['timeline']['queued']==locker_horizon['outlier_reasons']['items']
