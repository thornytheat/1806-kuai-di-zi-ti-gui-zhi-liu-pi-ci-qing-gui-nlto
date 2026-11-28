import argparse
import json
from pathlib import Path
from .workflow import Session,locker_DEFAULT_INPUT,locker_DEFAULT_CLOCK
from .profile import locker_BASE_CAPACITY
from .clearance_archive.service import locker_export_plan


def locker_main(arguments=None):
    locker_command = argparse.ArgumentParser(description='业务单据复演')
    locker_command.add_argument('--source',type=Path,default=locker_DEFAULT_INPUT)
    locker_command.add_argument('--clock',type=Path,default=locker_DEFAULT_CLOCK)
    locker_actions = locker_command.add_subparsers(dest='command',required=True)
    for name in ('evidence','rejections'):
        locker_actions.add_parser(name)
    for name in ('plan','compare','export'):
        locker_task = locker_actions.add_parser(name)
        locker_task.add_argument('--capacity',type=int,default=locker_BASE_CAPACITY)
        locker_task.add_argument('--unavailable',action='append',default=[])
        if name=='export':
            locker_task.add_argument('destination',type=Path)
    locker_detail = locker_actions.add_parser('record')
    locker_detail.add_argument('reference')
    locker_config = locker_command.parse_args(arguments)
    try:
        session = Session(locker_config.source,locker_config.clock)
        if locker_config.command=='evidence':
            report=session.evidence()
        elif locker_config.command=='rejections':
            report=session.rejection_manifest()
        elif locker_config.command=='record':
            report=session.explain(locker_config.reference)
        elif locker_config.command=='plan':
            report=session.document(locker_config.capacity,locker_config.unavailable)
        elif locker_config.command=='compare':
            report=session.difference(locker_config.capacity,locker_config.unavailable)
        else:
            key,plan,_=session.preview(locker_config.capacity,locker_config.unavailable)
            locker_export=locker_export_plan(plan,key)
            locker_config.destination.write_bytes(locker_export.contents)
            report={'sha256':locker_export.sha256,'rows':locker_export.row_count,'file':str(locker_config.destination)}
    except (ValueError,KeyError,OSError) as locker_error:
        locker_command.exit(2,f'{locker_error}\n')
    print(json.dumps(report,ensure_ascii=False,allow_nan=False,indent=2))

if __name__=='__main__':
    locker_main()
