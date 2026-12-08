"""Verify archived artifacts and export a review index, without visiting sites."""
import csv
import json
from collections import Counter
from scripts import collect_dataset as c

def export(root):
    rows=[]; groups={}; reasons=Counter();module_rows={key:[] for key in ('visual','text','html')}
    for record in c.selected_records(root):
        folder=root/'samples'/record['sample_id']; path=folder/'state.json'
        state=c.read_json(path) if path.exists() else {}
        result=c.read_json(folder/'api_result.json') if (folder/'api_result.json').exists() else {}
        features=c.read_json(folder/'raw_features.json') if (folder/'raw_features.json').exists() else {}
        files=state.get('artifacts',{}); invalid=[]
        for key,meta in files.items():
            target=(folder/meta['path']).resolve()
            if not target.is_relative_to(folder.resolve()) or not target.is_file():
                invalid.append(key+'_missing');continue
            if target.stat().st_size!=meta['bytes'] or c.digest_file(target)!=meta['sha256']:
                invalid.append(key+'_checksum_mismatch')
        if state.get('state') in {'archived','archived_cleanup_pending'}:
            flags=c.quality(record,result,features,files)
            flags['review_reasons']+=invalid
            flags['capture_complete_for_review']=not flags['review_reasons']
            state['quality']=flags;c.write_json(path,state)
        flags=state.get('quality',{})
        row={**record,'state':state.get('state','unstarted'),
             'capture_complete_for_review':flags.get('capture_complete_for_review',False),
             'review_reasons':flags.get('review_reasons',[]),
             'http_status':(result.get('capture') or {}).get('httpStatus'),
             'capture_error':((result.get('capture') or {}).get('error') or {}).get('code'),
             'captured_at':state.get('completed_at'),
             'artifact_bytes':sum(meta['bytes'] for meta in files.values()),
             'sample_directory':'samples/'+record['sample_id'] if state else None,
             'modules':{key:features.get(key,{}).get('status','prepared' if key=='url' else 'unavailable') for key in ('url','visual','text','html')}}
        rows.append(row)
        for key in module_rows:
            if features.get(key,{}).get('status')=='completed':
                module_rows[key].append({'sample_id':record['sample_id'],'label':record['label'],
                    'label_status':record['label_status'],'capture_complete_for_review':row['capture_complete_for_review'],
                    'review_reasons':row['review_reasons'],'features':features[key]['data']})
        group=groups.setdefault(record['kind'],Counter())
        group[row['state']]+=1
        if row['capture_complete_for_review']: group['complete_for_review']+=1
        reasons.update(row['review_reasons'])
    out=root/'exports';out.mkdir(exist_ok=True)
    temporary=out/'dataset_index.jsonl.part'
    with temporary.open('w',encoding='utf-8') as stream:
        for row in rows: stream.write(json.dumps(row,ensure_ascii=False)+'\n')
    temporary.replace(out/'dataset_index.jsonl')
    for key,entries in module_rows.items():
        temporary=out/(key+'_features.jsonl.part')
        with temporary.open('w',encoding='utf-8') as stream:
            for entry in entries:stream.write(json.dumps(entry,ensure_ascii=False)+'\n')
        temporary.replace(out/(key+'_features.jsonl'))
    for kind in ('country_candidate','phishing'):
        target=out/(kind+'_review.csv');tmp=target.with_suffix('.csv.part')
        with tmp.open('w',encoding='utf-8-sig',newline='') as stream:
            fields=['sample_id','url','registered_domain','label','label_status','state','capture_complete_for_review','http_status','capture_error','review_reasons','artifact_bytes','sample_directory']
            writer=csv.DictWriter(stream,fieldnames=fields,extrasaction='ignore');writer.writeheader()
            for row in rows:
                if row['kind']==kind: writer.writerow({**row,'review_reasons':';'.join(row['review_reasons'])})
        tmp.replace(target)
    summary={'updated_at':c.now(),'groups':groups,'review_reasons':reasons,
             'exported_module_rows':{'url':len(rows),**{key:len(entries) for key,entries in module_rows.items()}},
             'artifact_bytes':sum(r['artifact_bytes'] for r in rows),
             'automatic_training_approval':False,'exact_traffic_ranking':False}
    c.write_json(out/'quality_report.json',summary)
    c.report(root)
    return summary

if __name__=='__main__': print(json.dumps(export(c.DEFAULT_ROOT)))
