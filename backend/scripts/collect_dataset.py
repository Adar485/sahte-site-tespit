"""Collect an auditable local dataset through the running application's API.

No alternative browser, security-setting changes, credential submission or CAPTCHA
solving. Existing capture protections are reused. Only this collector's temporary
API records are removed, after their artifacts and raw features are verified locally.
"""
import argparse
import csv
import gzip
import hashlib
import json
import math
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from app.core.config import BACKEND_DIR
from app.db.session import get_session_factory
from app.models import Analysis
from app.services.capture import artifact_store
from app.services.url_inspection import parse_url,inspect_url,InvalidUrl

SCHEMA='dataset-v1'
DEFAULT_ROOT=BACKEND_DIR.parent/'data'/'turkey_dataset_20261202'

def now(): return datetime.now(timezone.utc).isoformat()
def write_json(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_suffix(path.suffix+'.part')
    temporary.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    temporary.replace(path)
def read_json(path): return json.loads(path.read_text(encoding='utf-8'))
def digest_file(path):
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''): digest.update(block)
    return digest.hexdigest()

def prepare(root,country_limit=2000,phishing_limit=2000):
    source=root/'sources'
    crux=source/'crux_turkey_202610.csv.gz'
    if not crux.is_file(): raise RuntimeError('CrUX source is not downloaded yet')
    candidates={}
    bad_country=0
    with gzip.open(crux,'rt',encoding='utf-8-sig',newline='') as stream:
        reader=csv.DictReader(stream)
        if not {'origin','rank'}<=set(reader.fieldnames or []): raise ValueError('CrUX schema')
        for row in reader:
            rank=int(row['rank'])
            if rank>5000: continue
            try: parsed=parse_url(row['origin'])
            except InvalidUrl: bad_country+=1;continue
            domain=parsed.registered_domain or parsed.hostname
            preference=(rank,0 if parsed.hostname==domain else 1 if parsed.hostname=='www.'+domain else 2,
                        0 if parsed.scheme=='https' else 1,parsed.normalized)
            if domain not in candidates or preference<candidates[domain][0]:
                candidates[domain]=(preference,parsed)
    ordered=sorted(candidates.values(),key=lambda value:(value[0][0],hashlib.sha256(value[1].registered_domain.encode() if value[1].registered_domain else value[1].hostname.encode()).hexdigest()))
    if len(ordered)<country_limit: raise RuntimeError('Not enough distinct domains in CrUX top buckets')
    country=[]
    for index,(preference,parsed) in enumerate(ordered[:country_limit],1):
        country.append({'selection_index':index,'kind':'country_candidate','url':parsed.normalized,
                        'registered_domain':parsed.registered_domain,'source':'CrUX via zakird/crux-top-lists',
                        'source_month':'2026-10','country':'TR','crux_rank_bucket':preference[0],
                        'selection_tiebreak':'sha256_of_domain_within_bucket_not_traffic_rank',
                        'label':None,'label_status':'unreviewed_popular_candidate'})
    with gzip.open(source/'phishtank_online_valid.json.gz','rt',encoding='utf-8') as stream:
        feed=json.load(stream)
    phishing=[];hosts=set();bad_phishing=0
    for row in sorted(feed,key=lambda item:item.get('verification_time',''),reverse=True):
        if row.get('verified')!='yes' or row.get('online')!='yes': continue
        try: parsed=parse_url(row['url'])
        except InvalidUrl: bad_phishing+=1;continue
        if parsed.hostname in hosts: continue
        hosts.add(parsed.hostname)
        phishing.append({'kind':'phishing','url':parsed.normalized,'registered_domain':parsed.registered_domain,
                         'source':'PhishTank','source_id':str(row['phish_id']),
                         'source_verification_time':row['verification_time'],'source_submission_time':row['submission_time'],
                         'source_online_at_feed_time':True,'target':row.get('target'),
                         'label':1,'label_status':'source_verified_at_feed_time'})
        if len(phishing)>=phishing_limit: break
    if len(phishing)<phishing_limit: raise RuntimeError('Not enough valid unique phishing hosts')
    records=[]
    for index in range(max(len(country),len(phishing))):
        for group in (country,phishing):
            if index>=len(group): continue
            item=group[index]
            item['sample_id']=hashlib.sha256((SCHEMA+'|'+item['kind']+'|'+item['url']).encode()).hexdigest()
            records.append(item)
    urls_by_kind={}
    for item in records:
        urls_by_kind.setdefault(item['url'],set()).add(item['kind'])
    for item in records:
        item['cross_source_label_conflict']=len(urls_by_kind[item['url']])>1
    path=root/'samples.jsonl'
    if path.exists():
        previous=[json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line]
        if previous!=records: raise RuntimeError('Existing dataset differs; use another output folder')
    else:
        path.write_text(''.join(json.dumps(item,ensure_ascii=False)+'\n' for item in records),encoding='utf-8')
    # Deterministic URL features are available even if the live page is gone.
    feature_path=root/'url_features.jsonl'
    temporary=feature_path.with_suffix('.jsonl.part')
    with temporary.open('w',encoding='utf-8') as stream:
        for record in records:
            output={'sample_id':record['sample_id'],'source_label':record['label'],
                    'label_status':record['label_status'],'url_module':inspect_url(record['url']).data}
            stream.write(json.dumps(output,ensure_ascii=False)+'\n')
    temporary.replace(feature_path)
    counts={'schema':SCHEMA,'prepared_at':now(),'country_candidates':len(country),'phishing_selected':len(phishing),
            'phishing_feed_rows':len(feed),'rejected_country_urls':bad_country,'rejected_phishing_urls':bad_phishing,
            'exact_traffic_top2000':False,'country_scope':'2000 popular candidates from TR CrUX rank buckets',
            'country_label_policy':'No automatic benign labels; official-domain/content review required',
            'user_approved_scope':'CrUX popular candidate selection, not exact first-2000 visit ranking',
            'country_selection':{'month':'2026-10','max_bucket':5000,'unique_registrable_domains':True,
                                 'within_bucket_order':'deterministic SHA256; no fine traffic rank claimed'}}
    write_json(root/'dataset_manifest.json',counts)
    print(json.dumps(counts,ensure_ascii=True))

def selected_records(root):
    return [json.loads(line) for line in (root/'samples.jsonl').read_text(encoding='utf-8').splitlines() if line]

def export_analysis(analysis_id,directory,result):
    store=artifact_store()
    with get_session_factory()() as db:
        row=db.get(Analysis,analysis_id)
        if row is None: raise RuntimeError('Analysis row disappeared before export')
        features={m.module:{'status':m.status,'summary':m.summary,'findings':m.findings,
                            'data':m.features,'durationMs':m.duration_ms,'error':m.error_message} for m in row.modules}
        capture=row.capture
        files={}
        if capture:
            for key,name,relative in [('screenshot','screenshot.png',capture.screenshot_path),
                                      ('html','page.html',capture.html_path),('text','visible_text.txt',capture.text_path)]:
                source=store.resolve(relative)
                if source is None: continue
                target=directory/'artifacts'/name;target.parent.mkdir(parents=True,exist_ok=True)
                temporary=target.with_suffix(target.suffix+'.part');shutil.copyfile(source,temporary)
                if digest_file(source)!=digest_file(temporary): raise RuntimeError('Artifact copy verification failed')
                temporary.replace(target)
                files[key]={'path':'artifacts/'+name,'bytes':target.stat().st_size,'sha256':digest_file(target)}
        if capture:
            features['_capture']={'details':capture.details,'captureVersion':capture.capture_version,
                                  'viewportWidth':capture.viewport_width,'viewportHeight':capture.viewport_height}
        write_json(directory/'raw_features.json',features)
    write_json(directory/'api_result.json',result)
    return features,files

def quality(record,result,features,files):
    capture=result.get('capture') or {}; signals=capture.get('signals') or {}
    reasons=[]
    if capture.get('error'): reasons.append('capture_error')
    if set(files)!={'screenshot','html','text'}: reasons.append('missing_artifacts')
    if capture.get('consistent') is not True: reasons.append('inconsistent_capture')
    code=capture.get('httpStatus')
    if not isinstance(code,int) or not 200<=code<400: reasons.append('http_error_or_no_response')
    if signals.get('blank'): reasons.append('blank_page')
    if signals.get('captcha'): reasons.append('captcha')
    if record.get('cross_source_label_conflict'): reasons.append('cross_source_label_conflict')
    if not capture.get('textLength'): reasons.append('empty_visible_text')
    for key in ('url','visual','text','html'):
        if features.get(key,{}).get('status')!='completed': reasons.append(key+'_not_completed')
    for key in ('visual','text'):
        embedding=(features.get(key,{}).get('data') or {}).get('embedding')
        if not embedding:
            reasons.append(key+'_embedding_missing')
        else:
            vector=embedding.get('vector',[])
            if len(vector)!=384 or not all(isinstance(v,(int,float)) and math.isfinite(v) for v in vector):
                reasons.append(key+'_embedding_invalid')
            elif abs(math.sqrt(sum(v*v for v in vector))-1)>1e-4:
                reasons.append(key+'_embedding_not_normalized')
    if (features.get('html',{}).get('data') or {}).get('inspectionTruncated'): reasons.append('html_inspection_truncated')
    return {'capture_complete_for_review':not reasons,'review_reasons':reasons,
            'label_review_required':True,'automatically_approved_training_sample':False,
            'label_source':record['label_status']}

def collect_one(root,record,api,poll_timeout=300):
    directory=root/'samples'/record['sample_id'];directory.mkdir(parents=True,exist_ok=True)
    state_path=directory/'state.json'
    state=read_json(state_path) if state_path.exists() else {'state':'new'}
    if state.get('state')=='archived': return state
    with httpx.Client(base_url=api,timeout=20) as client:
        if state.get('state')=='archived_cleanup_pending':
            response=client.delete('/api/analyses/'+state['analysis_id'])
            if response.status_code not in (204,404): response.raise_for_status()
            state['state']='archived';write_json(state_path,state);return state
        if not state.get('analysis_id'):
            response=client.post('/api/analyze',json={'url':record['url']})
            if response.status_code==422:
                state={'state':'rejected','error':'api_url_rejected','record':record};write_json(state_path,state);return state
            response.raise_for_status();body=response.json()
            state={'state':'submitted','analysis_id':body['id'],'record':record,'submitted_at':now()}
            write_json(state_path,state)
        deadline=time.monotonic()+poll_timeout
        while time.monotonic()<deadline:
            response=client.get('/api/result/'+state['analysis_id']);response.raise_for_status();body=response.json()
            if body.get('state')=='done': break
            time.sleep(2)
        else:
            state['state']='pending';state['error']='poll_timeout';write_json(state_path,state)
            raise RuntimeError('API analysis is still pending; resume without resubmitting')
        result=body['result']
        features,files=export_analysis(state['analysis_id'],directory,result)
        state.update(state='archived_cleanup_pending',completed_at=now(),artifacts=files,
                     quality=quality(record,result,features,files),capture_request_count=(features.get('_capture',{}).get('details') or {}).get('requestCount'),capture_error=(result.get('capture') or {}).get('error'))
        write_json(state_path,state)
        response=client.delete('/api/analyses/'+state['analysis_id'])
        if response.status_code not in (204,404): response.raise_for_status()
        state['state']='archived';write_json(state_path,state)
        return state

def report(root):
    records=selected_records(root)
    summary={'updated_at':now(),'selected':len(records),'country_candidates':0,'phishing':0,
             'archived':0,'capture_complete_for_review':0,'incomplete_captures':0,'pending':0,'unstarted':0,'rejected':0,
             'country_labels_verified':0,'phishing_labels_source_verified':0,'errors':{}}
    for record in records:
        summary[record['kind']+'s' if record['kind']=='country_candidate' else 'phishing']+=1
        state_path=root/'samples'/record['sample_id']/'state.json'
        if not state_path.exists(): summary['unstarted']+=1;continue
        state=read_json(state_path)
        if state.get('state')=='archived':
            summary['archived']+=1
            complete=state.get('quality',{}).get('capture_complete_for_review',False)
            summary['capture_complete_for_review' if complete else 'incomplete_captures']+=1
            if record['kind']=='phishing':summary['phishing_labels_source_verified']+=1
            code=(state.get('capture_error') or {}).get('code')
            if code:summary['errors'][code]=summary['errors'].get(code,0)+1
        elif state.get('state')=='rejected': summary['rejected']+=1
        else: summary['pending']+=1
    write_json(root/'collection_report.json',summary)
    return summary

def collect(root,api,limit,concurrency,kind=None):
    parsed=urlsplit(api)
    if parsed.scheme!='http' or parsed.hostname not in {'127.0.0.1','localhost'}:
        raise ValueError('Collector only supports the local backend')
    with httpx.Client(base_url=api,timeout=10) as client:
        for path in ('/api/health','/api/health/db'):
            response=client.get(path);response.raise_for_status()
    records=selected_records(root)
    todo=[]
    for record in records:
        if kind and record['kind']!=kind: continue
        state=root/'samples'/record['sample_id']/'state.json'
        if not state.exists() or read_json(state).get('state') not in {'archived','rejected'}:todo.append(record)
    if limit is not None: todo=todo[:limit]
    def worker(record):
        if shutil.disk_usage(root).free<5*1024**3: raise RuntimeError('Less than 5 GB free disk space')
        state=collect_one(root,record,api)
        return {'sample_id':record['sample_id'][:12],'kind':record['kind'],'state':state['state'],
                'complete':state.get('quality',{}).get('capture_complete_for_review',False),
                'request_count':state.get('capture_request_count'),'capture_error':(state.get('capture_error') or {}).get('code')}
    try:
        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            # Keep only one batch in flight: an infrastructure failure must not
            # leave thousands of queued jobs submitting in the background.
            for start in range(0,len(todo),concurrency):
                outcomes=list(pool.map(worker,todo[start:start+concurrency]))
                for outcome in outcomes: print(json.dumps(outcome),flush=True)
                report(root)
                if any(item['capture_error'] in {'browser_unavailable','storage_full'} for item in outcomes):
                    raise RuntimeError('Capture infrastructure unavailable; collection paused safely')
                if len(outcomes)>1 and all(item['capture_error']=='timeout' and item.get('request_count')==0 for item in outcomes):
                    raise RuntimeError('Browser made no requests; collection paused for infrastructure review')
    finally:
        print(json.dumps(report(root)),flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['prepare','collect','status'])
    parser.add_argument('--root',type=Path,default=DEFAULT_ROOT)
    parser.add_argument('--country-limit',type=int,default=2000)
    parser.add_argument('--phishing-limit',type=int,default=2000)
    parser.add_argument('--limit',type=int)
    parser.add_argument('--concurrency',type=int,default=2,choices=[1,2])
    parser.add_argument('--api',default='http://127.0.0.1:8000')
    parser.add_argument('--kind',choices=['country_candidate','phishing'])
    args=parser.parse_args();root=args.root.resolve();root.mkdir(parents=True,exist_ok=True)
    if args.action=='prepare':prepare(root,args.country_limit,args.phishing_limit)
    elif args.action=='collect':collect(root,args.api,args.limit,args.concurrency,args.kind)
    else:print(json.dumps(report(root)))

if __name__=='__main__':main()
