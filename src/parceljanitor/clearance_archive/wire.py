import csv
import io
import json
from hashlib import sha256
from .contracts import locker_Export


def locker_canonical_json(payload):
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',',':'), allow_nan=False)


def locker_fingerprint(payload):
    return sha256(locker_canonical_json(payload).encode()).hexdigest()


def locker_cell(value):
    if isinstance(value, str) and value.startswith(('=', '+', '-', '@', '\t', '\r')):
        return "'"+value
    return value


def locker_export_plan(plan, reference):
    locker_buffer = io.StringIO(newline='')
    locker_writer = csv.writer(locker_buffer,lineterminator='\r\n')
    locker_writer.writerow(['reference','area','prediction','lower','upper','revision','state','units','resolution'])
    for locker_entry in plan.queue:
        locker_item = locker_entry.candidate
        locker_writer.writerow([locker_cell(locker_item.reference),locker_cell(locker_item.area),locker_item.prediction,*locker_item.band,locker_item.source_revision,
                         locker_entry.state,locker_entry.units,'|'.join(locker_entry.resolution)])
    locker_contents = locker_buffer.getvalue().encode('utf-8-sig')
    return locker_Export(locker_contents,'parceljanitor-'+reference[:12]+'.csv',sha256(locker_contents).hexdigest(),len(plan.queue))
