from functools import lru_cache
from pathlib import Path
import os
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .workflow import Session,locker_DEFAULT_INPUT,locker_DEFAULT_CLOCK
from .profile import locker_TITLE,locker_ROLE,locker_DOCUMENT,locker_OUTCOME,locker_UNIT,locker_ACTION,locker_HOLD,locker_BASE_CAPACITY,locker_CAPACITY_LABEL,locker_AREA_NAMES,locker_BRIEF
from .clearance_archive.service import locker_ReceiptStore, locker_export_plan, locker_verify_receipt_chain, locker_signed_batch_totals, locker_signed_review_queue
from .clearance_archive.contracts import locker_ReplayConflict, locker_StalePlan

app = FastAPI(title=locker_TITLE,description=locker_BRIEF,version='1.0.0')
locker_WEB = Path(__file__).with_name('web')
app.mount('/assets',StaticFiles(directory=locker_WEB),name='assets')

class locker_Scenario(BaseModel):
    capacity: int = Field(default=locker_BASE_CAPACITY, strict=True, ge=0, le=5000)
    unavailable: list[str] = Field(default_factory=list, max_length=3)

class locker_Issue(locker_Scenario):
    fingerprint: str = Field(min_length=64,max_length=64)
    key: str = Field(min_length=4,max_length=96)
    operator: str = Field(min_length=1,max_length=64)
    expected_revision: int = Field(ge=0)

@lru_cache(maxsize=3)
def locker_from_disk(source,clock,source_mtime,clock_mtime):
    return Session(source,clock)


def current():
    try:
        source = Path(os.environ.get('BATCH_SOURCE',locker_DEFAULT_INPUT))
        clock = Path(os.environ.get('BATCH_CLOCK',locker_DEFAULT_CLOCK))
        return locker_from_disk(source,clock,source.stat().st_mtime_ns,clock.stat().st_mtime_ns)
    except (OSError,ValueError) as locker_error:
        raise HTTPException(status_code=422,detail=str(locker_error)) from locker_error


def locker_storage():
    locker_destination = Path(os.environ.get('DECISION_LOG','state/receipts.db'))
    locker_destination.parent.mkdir(parents=True,exist_ok=True)
    return locker_ReceiptStore(locker_destination)


def locker_preview(session,scenario):
    try:
        return session.document(scenario.capacity,scenario.unavailable)
    except ValueError as locker_error:
        raise HTTPException(status_code=422,detail=str(locker_error)) from locker_error

@app.get('/',response_class=HTMLResponse,include_in_schema=False)
def locker_workbench():
    return (locker_WEB/'index.html').read_text(encoding='utf-8')

@app.get('/health')
def locker_health():
    return {'status':'ok','project':'parceljanitor'}

@app.get('/api/catalog')
def locker_catalog():
    return {'title':locker_TITLE,'role':locker_ROLE,'document':locker_DOCUMENT,'outcome':locker_OUTCOME,'unit':locker_UNIT,'action':locker_ACTION,
            'hold':locker_HOLD,'capacity':locker_BASE_CAPACITY,'capacity_label':locker_CAPACITY_LABEL,'areas':locker_AREA_NAMES,'brief':locker_BRIEF}

@app.get('/api/plan')
def locker_active_plan():
    report = current().document()
    locker_latest = locker_storage().latest()
    return {'report':report,'revision':locker_latest.revision if locker_latest else 0}

@app.post('/api/preview')
def scenario(request:locker_Scenario):
    session = current()
    return {'report':locker_preview(session,request),'comparison':session.difference(request.capacity,request.unavailable)}

@app.get('/api/records/{reference}')
def locker_record(reference:str):
    try:
        return current().explain(reference)
    except KeyError as locker_error:
        raise HTTPException(status_code=404,detail='本批没有该单据') from locker_error

@app.get('/api/evidence')
def locker_evidence():
    return current().evidence()

@app.get('/api/diagnostics')
def locker_diagnostics():
    return current().diagnostics()

@app.get('/api/rejections')
def locker_rejections():
    return {'rows':current().rejection_manifest()}

@app.get('/api/export')
def locker_file_export(capacity:Annotated[int,Query(ge=0,le=5000)]=locker_BASE_CAPACITY,
                unavailable:Annotated[list[str] | None,Query()]=None):
    try:
        key,plan,_ = current().preview(capacity,unavailable or ())
    except ValueError as locker_error:
        raise HTTPException(status_code=422,detail=str(locker_error)) from locker_error
    locker_file = locker_export_plan(plan,key)
    return Response(locker_file.contents,media_type='text/csv; charset=utf-8',headers={
        'Content-Disposition':f'attachment; filename="{locker_file.filename}"','X-Content-SHA256':locker_file.sha256})

@app.post('/api/issue')
def locker_issue(request:locker_Issue):
    report = locker_preview(current(),request)
    if report['fingerprint']!=request.fingerprint:
        raise HTTPException(status_code=409,detail='预览已变更，请重算后签发')
    try:
        locker_entry,locker_created = locker_storage().publish(request.key,request.operator,request.expected_revision,report)
    except (locker_StalePlan,locker_ReplayConflict) as locker_error:
        raise HTTPException(status_code=409,detail=str(locker_error)) from locker_error
    except ValueError as locker_error:
        raise HTTPException(status_code=422,detail=str(locker_error)) from locker_error
    return JSONResponse(locker_entry.public(),status_code=201 if locker_created else 200)

@app.get('/api/issued')
def locker_signed_index():
    locker_book = locker_storage()
    return {'history':locker_book.timeline(),'integrity':locker_verify_receipt_chain(locker_book)}

@app.get('/api/issued/{revision}/review')
def locker_signed_review(revision:int):
    locker_tasks=locker_signed_review_queue(locker_storage(),revision)
    if locker_tasks is None:
        raise HTTPException(status_code=404,detail='签发版本不存在')
    return {'review':locker_tasks}

@app.get('/api/issued/{revision}/totals')
def locker_signed_totals(revision:int):
    locker_result=locker_signed_batch_totals(locker_storage(),revision)
    if locker_result is None:
        raise HTTPException(status_code=404,detail='签发版本不存在')
    return locker_result

@app.get('/api/issued/{revision}')
def locker_signed_revision(revision:int):
    locker_result=locker_storage().revision(revision)
    if locker_result is None:
        raise HTTPException(status_code=404,detail='签发版本不存在')
    return locker_result.public()
