"""Local LNU-Phish snippet pilot. No page scripts or archived URLs are executed.
Keep source licence/attribution and raw data private; see DATA_COLLECTION.md.
"""
def main():
    import argparse
    from pathlib import Path
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2]/'data'/'lnu_archive_pilot')
    args=parser.parse_args()
    import os,sys
    os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1'
    import json,hashlib,shutil,math
    from pathlib import Path
    from datetime import datetime,timezone
    from collections import Counter,defaultdict
    from PIL import Image
    import torch
    torch.set_num_threads(2)
    from app.services.url_inspection import inspect_url,parse_url,InvalidUrl
    from app.services.visual_inspection import inspect_screenshot
    from app.services.text_inspection import inspect_text
    from app.services.html_inspection import inspect_html
    from scripts.archive_inputs import static_text,scheme_neutral_input,archive_destination
    from scripts.audit_dataset import check_embedding,content_flags,digest_file,normalized_text,write_json
    from app.core.config import get_settings

    ROOT=args.root.resolve()
    quarantine_path=ROOT/'quarantine_overrides.json'
    quarantine_overrides=json.loads(quarantine_path.read_text(encoding='utf-8')) if quarantine_path.exists() else {}
    source_rows=[json.loads(line) for line in (ROOT/'source_records.jsonl').read_text(encoding='utf-8').splitlines()]
    rows=[];groups=defaultdict(Counter);fingerprints=defaultdict(list);all_screens=set()
    def module_value(value):return {'status':value.status,'summary':value.summary,'findings':value.findings,'data':value.data,'error':value.error_message,'durationMs':value.duration_ms}
    def register_cached(metadata,folder):
        rows.append(metadata);label=str(metadata['source_label']);groups[label]['total']+=1
        groups[label]['technical_complete']+=metadata['technical_complete']
        groups[label]['content_flagged']+=bool(metadata.get('content_review_flags'))
        path=folder/'artifacts/extracted_text.txt'
        try:text=path.read_bytes().decode('utf-8') if path.exists() else ''
        except OSError:text=''
        for key,value in [('text',hashlib.sha256(normalized_text(text).encode()).hexdigest() if text else None),
                          ('image',metadata.get('artifacts',{}).get('screenshot.png',{}).get('sha256')),
                          ('domain',metadata.get('registered_domain'))]:
            if value:fingerprints[(key,value)].append(metadata['sample_id'])
    for index,item in enumerate(source_rows,1):
        source=item['record'];label={'ben':0,'mal':1}[source['label']]
        sid=hashlib.sha256(('lnu-snippet-v1|'+item['metadata_file']+'|'+str(index)+'|'+source['URL']).encode()).hexdigest()
        folder=ROOT/'samples'/sid;art=folder/'artifacts';art.mkdir(parents=True,exist_ok=True)
        screenshot_candidate=ROOT/item['metadata_file']
        all_screens.add((screenshot_candidate.parent/'screenshots'/source['screenshot']).resolve())
        if (folder/'metadata.json').exists():
            cached=json.loads((folder/'metadata.json').read_text(encoding='utf-8'))
            register_cached(cached,folder)
            print(json.dumps({'processed':index,'total':len(source_rows),'resumed':True}),flush=True)
            continue
        # Preserve explicit quarantine decisions and do not retry,
        # rename, encode or recreate that HTML to work around a possible security block.
        if sid in quarantine_overrides:
            metadata={'sample_id':sid,'source_label':label,'original_url':source['URL'],
                'technical_issues':[quarantine_overrides[sid]['code']],'technical_complete':False,
                'training_approved':False,'reference_approved':False,'content_review_flags':[],
                'source_metadata_file':item['metadata_file'],'quarantine_reason':'OS denied/failed HTML read; original archive retained; no bypass attempted'}
            write_json(folder/'metadata.json',metadata);register_cached(metadata,folder);continue
        errors=[];warnings=[];original=source['URL'];candidate=scheme_neutral_input(original)
        try:parsed=parse_url(candidate)
        except InvalidUrl as error:
            metadata={'sample_id':sid,'source_label':label,'original_url':original,'technical_issues':['url_rejected_'+error.code],
                      'technical_complete':False,'training_approved':False,'content_review_flags':[]}
            write_json(folder/'metadata.json',metadata);register_cached(metadata,folder)
            continue
        source_meta=ROOT/item['metadata_file'];screenshot_name=source['screenshot']
        if Path(screenshot_name).name!=screenshot_name:raise ValueError('unexpected_screenshot_path')
        screenshot=archive_destination(source_meta.parent,'screenshots/'+screenshot_name)
        all_screens.add(screenshot.resolve())
        if not screenshot.is_file():errors.append('screenshot_missing')
        dimensions=None
        if screenshot.is_file():
            try:
                with Image.open(screenshot) as image:
                    image.verify()
                with Image.open(screenshot) as image:dimensions=image.size
                shutil.copyfile(screenshot,art/'screenshot.png')
            except (OSError,ValueError):errors.append('screenshot_invalid')
        markup=source.get('HTML') or ''
        (art/'page.html').write_bytes(markup.encode('utf-8'))
        text,truncated=static_text(markup,get_settings().CAPTURE_MAX_TEXT_CHARS)
        (art/'extracted_text.txt').write_bytes(text.encode('utf-8'))
        html_result=inspect_html(art/'page.html',parsed.normalized)
        visual_result=inspect_screenshot(art/'screenshot.png' if (art/'screenshot.png').exists() else None)
        text_result=inspect_text(art/'extracted_text.txt',(html_result.data or {}).get('declaredLanguage'))
        url_result=inspect_url(candidate)
        features={'url':{'status':'completed','summary':url_result.summary,'findings':url_result.findings,'data':url_result.data},
                  'visual':module_value(visual_result),'text':module_value(text_result),'html':module_value(html_result)}
        for key in ('visual','text','html'):
            if features[key]['status']!='completed':errors.append(key+'_not_completed')
        for key in ('visual','text'):
            if (features[key].get('data') or {}).get('embedding'):errors+=check_embedding(key,features[key]['data'])
            else:errors.append(key+'_embedding_missing')
        if source.get('status_code')!=200:errors.append('source_http_status_not_200')
        if not markup.strip():errors.append('empty_html')
        if not text.strip():errors.append('empty_static_text')
        title=(html_result.data or {}).get('title') or ''
        warnings+=content_flags(text,title,markup)
        if truncated:warnings.append('static_text_extraction_truncated')
        if ((text_result.data or {}).get('embedding') or {}).get('truncated'):warnings.append('text_embedding_truncated')
        if ((html_result.data or {}).get('structure') or {}).get('truncated'):warnings.append('dom_tree_truncated')
        artifact_metadata={}
        for p in art.iterdir():
            if not p.is_file():continue
            try:artifact_metadata[p.name]={'bytes':p.stat().st_size,'sha256':digest_file(p)}
            except OSError:errors.append('artifact_unreadable_'+p.name)
        metadata={'sample_id':sid,'dataset':'LNU-Phish full-snippet','source_metadata_file':item['metadata_file'],
            'source_label':label,'source_label_name':source['label'],'label_status':'historical_dataset_label_not_live_verified',
            'original_url':original,'feature_input_url':candidate,'normalized_feature_url':parsed.normalized,
            'registered_domain':parsed.registered_domain,'hostname':parsed.hostname,
            'original_scheme_present':'://' in original,'feature_scheme_policy':'scheme stripped for all rows, parser default HTTPS is synthetic',
            'transport_features_training_eligible':False,'source_http_status':source.get('status_code'),
            'source_capture_date':datetime.fromtimestamp(source['date'],timezone.utc).isoformat(),
            'source_group':source.get('websource'),'screenshot_dimensions':dimensions,
            'text_source':'static HTML approximation, not browser-visible text','dom_source':'archived HTML, not recaptured DOM',
            'title':title,'text_characters':len(text),'technical_issues':sorted(set(errors)),
            'content_review_flags':sorted(set(warnings)),'technical_complete':not errors,
            'training_approved':False,'reference_approved':False,
            'artifacts':artifact_metadata}
        write_json(folder/'metadata.json',metadata);write_json(folder/'raw_features.json',features)
        rows.append(metadata);groups[str(label)]['total']+=1
        groups[str(label)]['technical_complete']+=not bool(errors)
        groups[str(label)]['content_flagged']+=bool(warnings)
        for key,value in [('text',hashlib.sha256(normalized_text(text).encode()).hexdigest() if text else None),
                          ('image',metadata['artifacts'].get('screenshot.png',{}).get('sha256')),
                          ('domain',parsed.registered_domain)]:
            if value:fingerprints[(key,value)].append(sid)
        print(json.dumps({'processed':index,'total':len(source_rows),'source_label':label,'technical_complete':not errors,'issues':errors}),flush=True)
        write_json(ROOT/'processing_progress.json',{'state':'running','processed':index,'total':len(source_rows)})
    write_json(ROOT/'pilot_summary.json',{'selected_rows':len(source_rows),'groups':groups,
        'technical_issues':dict(Counter(x for r in rows for x in r['technical_issues'])),
        'content_flags':dict(Counter(x for r in rows for x in r.get('content_review_flags',[]))),
        'screenshot_dimensions':dict(Counter(str(r.get('screenshot_dimensions')) for r in rows)),
        'orphan_screenshots':[str(p.relative_to(ROOT)) for p in (ROOT/'raw').rglob('*.png') if p.resolve() not in all_screens],
        'training_approved':0,'reference_approved':0,'source_year':2019,
        'text_source':'static HTML approximation','scheme_formatting_confound_removed':True,
        'transport_features_training_eligible':False,'source_license':'CC BY-NC-ND 4.0; local noncommercial pilot only'})
    (ROOT/'sample_index.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    duplicates=[{'category':key,'fingerprint':value,'sample_ids':ids} for (key,value),ids in fingerprints.items() if len(ids)>1]
    (ROOT/'duplicate_groups.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in duplicates),encoding='utf-8')
    write_json(ROOT/'processing_progress.json',{'state':'finished','processed':len(rows),'total':len(source_rows)})
    print('Pilot feature extraction finished',flush=True)

if __name__=="__main__":main()
