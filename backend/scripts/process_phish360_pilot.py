"""Offline four-module validation of authenticated Phish360 archive samples."""
import sys,os,json,hashlib,time
from pathlib import Path
from collections import Counter
os.environ['HF_HUB_OFFLINE']='1'
os.environ['TRANSFORMERS_OFFLINE']='1'
import torch
torch.set_num_threads(2)
from PIL import Image,ImageOps,ImageDraw
from app.services.url_inspection import inspect_url,parse_url
from app.services.visual_inspection import inspect_screenshot
from app.services.text_inspection import inspect_text
from app.services.html_inspection import inspect_html
from scripts.archive_inputs import static_text
from scripts.audit_dataset import check_embedding,content_flags,digest_file,write_json
from app.core.config import get_settings
ROOT=Path(__file__).resolve().parents[2]/'data/phish360_archive/pilot'

def value(r):
    return {'status':r.status,'summary':r.summary,'findings':r.findings,'data':r.data,'error':r.error_message,'durationMs':r.duration_ms}

def main():
    rows=[]
    sources=sorted((ROOT/'samples').glob('*/source_record.json'))
    if len(sources)!=40:raise ValueError('Expected forty pilot samples')
    for n,source_path in enumerate(sources,1):
        if (ROOT/'STOP').exists():
            write_json(ROOT/'processing_progress.json',{'state':'stopped','processed':len(rows),'total':len(sources)})
            return
        source=json.loads(source_path.read_text(encoding='utf-8'));record=source['record']
        folder=source_path.parent;art=folder/'artifacts'
        if (folder/'metadata.json').exists():
            rows.append(json.loads((folder/'metadata.json').read_text(encoding='utf-8')))
            continue
        issues=list(source['extraction_issues']);flags=[];features={};dimensions=None
        meta={'sample_id':record['sample_id'],'source_partition':record['source_partition'],
              'source_label':record['source_label'],'original_url':record['url'],
              'registered_domain':record['registered_domain'],'class_source':record['class_source'],
              'training_approved':False,'reference_approved':False,'source_http_status':None,
              'text_source':'static HTML approximation, not browser-rendered visible text',
              'raw_html_scripts_executed':False,'archived_urls_visited':False}
        try:
            for name,info in source['artifacts'].items():
                if digest_file(art/name)!=info['sha256']:issues.append('hash_mismatch_'+name)
            if not issues:
                markup=(art/'page.html').read_text(encoding='utf-8')
                with Image.open(art/'screenshot.png') as im: im.verify()
                with Image.open(art/'screenshot.png') as im: dimensions=list(im.size)
                if dimensions!=[1280,960]:issues.append('unexpected_screenshot_dimensions')
                text,truncated=static_text(markup,get_settings().CAPTURE_MAX_TEXT_CHARS)
                (art/'extracted_text.txt').write_text(text,encoding='utf-8')
                url=inspect_url(record['url'])
                html=inspect_html(art/'page.html',record['normalized_url'])
                features={'url':{'status':'completed','summary':url.summary,'findings':url.findings,'data':url.data},
                          'html':value(html),'visual':value(inspect_screenshot(art/'screenshot.png')),
                          'text':value(inspect_text(art/'extracted_text.txt',(html.data or {}).get('declaredLanguage')))}
                for key in ('html','visual','text'):
                    if features[key]['status']!='completed':issues.append(key+'_not_completed')
                for key in ('visual','text'):
                    if (features[key]['data'] or {}).get('embedding'):issues.extend(check_embedding(key,features[key]['data']))
                    else:issues.append(key+'_embedding_missing')
                if not text.strip():issues.append('empty_static_text')
                flags+=content_flags(text,(html.data or {}).get('title') or '',markup)
                if truncated:flags.append('static_text_truncated')
                meta.update(title=(html.data or {}).get('title'),text_characters=len(text))
        except (OSError,ValueError,UnicodeError) as error:
            issues.append('local_processing_'+type(error).__name__)
        meta.update(technical_complete=not issues,technical_issues=sorted(set(issues)),
                    content_review_flags=sorted(set(flags)),screenshot_dimensions=dimensions,
                    artifacts=source['artifacts'])
        if (art/'extracted_text.txt').exists():
            meta['artifacts']['extracted_text.txt']={'sha256':digest_file(art/'extracted_text.txt'),'bytes':(art/'extracted_text.txt').stat().st_size}
        write_json(folder/'raw_features.json',features);write_json(folder/'metadata.json',meta)
        rows.append(meta)
        state={'state':'running','processed':n,'total':len(sources),'complete':sum(r['technical_complete'] for r in rows)}
        write_json(ROOT/'processing_progress.json',state);print(json.dumps(state),flush=True)
    (ROOT/'sample_index.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    summary={'processed':len(rows),'technical_complete':sum(r['technical_complete'] for r in rows),
             'issues':dict(Counter(i for r in rows for i in r['technical_issues'])),
             'review_flags':dict(Counter(i for r in rows for i in r['content_review_flags'])),
             'partitions_and_classes':dict(Counter(str((r['source_partition'],r['source_label'])) for r in rows)),
             'training_approved':0,'reference_approved':0}
    write_json(ROOT/'pilot_summary.json',summary)
    for start in range(0,len(rows),10):
        sheet=Image.new('RGB',(1360,1000),'white');draw=ImageDraw.Draw(sheet)
        for i,r in enumerate(rows[start:start+10]):
            x=(i%4)*340;y=(i//4)*330
            path=ROOT/'samples'/r['sample_id']/'artifacts/screenshot.png'
            if path.exists():
                with Image.open(path) as im:
                    thumb=ImageOps.contain(im.convert('RGB'),(330,265));sheet.paste(thumb,(x,y+42))
            draw.text((x+3,y+3),f"{start+i+1} {r['source_partition']} class={r['source_label']}",fill='black')
            draw.text((x+3,y+19),r['sample_id'][:16],fill='black')
        sheet.save(ROOT/f'contact_sheet_{start//10+1}.jpg')
    write_json(ROOT/'processing_progress.json',{'state':'finished',**summary})
    print(json.dumps(summary),flush=True)

if __name__=='__main__':main()
