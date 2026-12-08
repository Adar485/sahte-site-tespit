"""Detached continuation of the verified pilot, using the same local API."""
import json
import os
import time
import httpx
from datetime import datetime,timezone
from pathlib import Path
from scripts import collect_dataset as collector
from scripts.dataset_inventory import export
import msvcrt

root=collector.DEFAULT_ROOT
job_path=root/'collection_job.json'
lock=(root/'collection.lock').open('a+b')
lock.seek(0);lock.write(b'0');lock.flush();lock.seek(0)
try:
    msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
except OSError:
    raise SystemExit('Another collection runner is already active')
status={'pid':os.getpid(),'started_at':datetime.now(timezone.utc).isoformat(),
        'state':'running','api':'http://127.0.0.1:8000','concurrency':1,'target_country_records':2000}
collector.write_json(job_path,status)
try:
    for attempt in range(36):
        try:
            response=httpx.get(status['api']+'/api/health',timeout=3)
            response.raise_for_status();break
        except httpx.HTTPError:
            time.sleep(3)
    else:
        raise RuntimeError('Backend did not become available')
    # Countries first, then finish the previously approved phishing sample.
    for kind in ('country_candidate','phishing'):
        status['active_kind']=kind;collector.write_json(job_path,status)
        while True:
            for attempt in range(3):
                try:
                    collector.collect(root,status['api'],50,1,kind)
                    break
                except httpx.TransportError:
                    if attempt==2:raise
                    time.sleep(5)
            inventory=export(root)
            status['inventory']=inventory;status['updated_at']=collector.now()
            collector.write_json(job_path,status)
            group=inventory['groups'][kind]
            if not any(group.get(key,0) for key in ('unstarted','submitted','pending','archived_cleanup_pending','new')):
                break
    summary=collector.report(root)
    status['state']='finished' if summary['archived']+summary['rejected']==summary['selected'] else 'paused'
except Exception as error:
    status['state']='paused'
    status['error_type']=type(error).__name__
    # Errors may include local identifiers; never log DB connection strings.
    print('Dataset collection paused: '+type(error).__name__,flush=True)
    raise
finally:
    status['updated_at']=datetime.now(timezone.utc).isoformat()
    status['summary']=collector.report(root)
    status['inventory']=export(root)
    collector.write_json(job_path,status)
    lock.close()
