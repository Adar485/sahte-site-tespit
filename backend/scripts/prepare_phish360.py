"""Read authenticated label/URL metadata, then extract only a balanced 40-record pilot."""
import sys,getpass,json,hashlib,os
from pathlib import Path
from collections import Counter,defaultdict
from datetime import datetime,timezone
import pyzipper
from app.services.url_inspection import parse_url,InvalidUrl
from scripts.archive_inputs import archive_destination
from scripts.phish360_labels import verified_label
from scripts.audit_dataset import write_json

ROOT=Path(__file__).resolve().parents[2]/'data/phish360_archive'
ARCHIVE=None
PILOT=ROOT/'pilot'

def decode_metadata(data):
    if data.startswith((b'\xff\xfe',b'\xfe\xff')):return data.decode('utf-16').strip()
    return data.decode('utf-8-sig').strip()

def read_bounded(z,member,limit):
    name=member['name'];info=z.getinfo(name)
    if info.file_size!=member['bytes'] or info.file_size>limit:raise ValueError('member_size_limit')
    data=z.read(name)
    if len(data)!=info.file_size:raise ValueError('member_size_mismatch')
    return data

def decode_html(data):
    try:return data.decode('utf-8-sig'),'utf-8'
    except UnicodeDecodeError:
        import re,codecs
        match=re.search(br'charset\s*=\s*["\x27]?\s*([A-Za-z0-9_-]+)',data[:4096],re.I)
        if not match:raise
        encoding=codecs.lookup(match.group(1).decode('ascii')).name
        if encoding not in {'cp1252','iso8859-1','cp1251','gbk','gb18030','big5','shift_jis','euc_kr','utf-16'}:raise
        return data.decode(encoding),encoding

def main():
    import argparse
    global ROOT,ARCHIVE,PILOT
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--inspect-labels',action='store_true')
    args=parser.parse_args()
    ROOT=args.root.resolve(); ARCHIVE=args.archive.resolve(); PILOT=ROOT/'pilot'; PILOT.mkdir(exist_ok=True)
    password=getpass.getpass('ZIP password (not stored): ').encode('utf-8')
    inventory=[json.loads(x) for x in (ROOT/'archive_samples.jsonl').read_text(encoding='utf-8').splitlines()]
    publisher_rows=[json.loads(x) for x in (ROOT/'sources/publisher_class_index.jsonl').read_text(encoding='utf-8').splitlines()]
    publisher={r['folder_name']:r for r in publisher_rows}
    if len(publisher)!=len(publisher_rows):raise ValueError('publisher_class_ids_not_unique')
    rows=[];counts=Counter();errors=Counter();scheme=Counter()
    write_json(ROOT/'metadata_job.json',{'state':'running','processed':0,'total':len(inventory)})
    with pyzipper.AESZipFile(ARCHIVE) as z:
        z.setpassword(password)
        # Fail immediately on an incorrect password, without recording the supplied value.
        read_bounded(z,inventory[0]['members']['Label/label.txt'],4096)
        if '--inspect-labels' in sys.argv:
            previous=[json.loads(x) for x in (ROOT/'records.jsonl').read_text(encoding='utf-8').splitlines()]
            examples=[]
            for partition,label in [('test','legitimate'),('trainval','legitimate'),('trainval','phish')]:
                examples += [r for r in previous if r['source_partition']==partition and r['folder_label_hint']==label and r['metadata_issues']][:2]
            for row in examples:
                raw=read_bounded(z,row['members']['Label/label.txt'],4096)
                print(json.dumps({'sample':row['archive_sample'],'label_text':decode_metadata(raw),'label_bytes':len(raw)}),flush=True)
            password=b'';return
        for n,item in enumerate(inventory,1):
            sid=hashlib.sha256(('phish360-v1|'+item['archive_sample']).encode()).hexdigest()
            row={'sample_id':sid,**item,'source':'Phish360 original archive','training_approved':False}
            issues=[]
            try:
                label_bytes=read_bounded(z,item['members']['Label/label.txt'],4096)
                url_bytes=read_bounded(z,item['members']['URL/url.txt'],32768)
                raw_label=decode_metadata(label_bytes)
                key=item['source_sample_id'].split('_',1)[0]
                published=publisher.get(key)
                if not published:raise ValueError('publisher_class_missing')
                label_text=published['Class'].strip().casefold()
                label_text={'legit':'legitimate','phish':'phish'}.get(label_text,label_text)
                if label_text not in ('legitimate','phish'):raise ValueError('unknown_publisher_class')
                row['source_label']=0 if label_text=='legitimate' else 1;row['label_text']=label_text
                row['url']=decode_metadata(url_bytes)
                row['raw_label_tag']=raw_label
                row['raw_label_tag_role']='empty' if not raw_label else 'class' if raw_label.casefold() in ('legitimate','phish') else 'brand_or_other_tag'
                row['class_source']='publisher Parquet Class, matched by source sample ID and URL'
                row['target_brand']=published.get('brand')
                try:
                    verified_label(row,published)
                except ValueError as error:issues.append(str(error))
                if raw_label.casefold() in ('legitimate','phish') and raw_label.casefold()!=label_text:issues.append('raw_class_tag_conflict')
                row['label_sha256']=hashlib.sha256(label_bytes).hexdigest();row['url_sha256']=hashlib.sha256(url_bytes).hexdigest()
                if label_text!=item['folder_label_hint']:issues.append('label_folder_conflict')
                try:
                    parsed=parse_url(row['url']);row.update(normalized_url=parsed.normalized,hostname=parsed.hostname,
                        registered_domain=parsed.registered_domain,scheme_assumed=parsed.scheme_assumed)
                except InvalidUrl as error:issues.append('url_rejected_'+error.code)
                counts[(item['source_partition'],label_text)]+=1
                scheme[(label_text,'explicit' if '://' in row['url'] else 'missing')]+=1
            except (ValueError,UnicodeError,OSError) as error:issues.append('metadata_'+type(error).__name__)
            row['metadata_issues']=issues;errors.update(issues);rows.append(row)
            if n%1000==0:
                write_json(ROOT/'metadata_job.json',{'state':'running','processed':n,'total':len(inventory)})
                print(json.dumps({'metadata_processed':n,'total':len(inventory)}),flush=True)
        (ROOT/'records.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
        buckets=defaultdict(list)
        for row in rows:
            if not row['metadata_issues']:buckets[(row['source_partition'],row['source_label'])].append(row)
        selected=[]
        for key,group in sorted(buckets.items()):
            selected+=sorted(group,key=lambda r:r['sample_id'])[:10]
        assert len(selected)==40
        extraction=[]
        for row in selected:
            directory=PILOT/'samples'/row['sample_id'];art=directory/'artifacts';art.mkdir(parents=True,exist_ok=True)
            issues=[];files={};encoding=None
            for component,target,limit in [('RAW-HTML/index.html','page.html',16*1024*1024),
                                            ('SCREEN-SHOT/screen_shoot.png','screenshot.png',8*1024*1024)]:
                try:
                    raw=read_bounded(z,row['members'][component],limit)
                    if target=='page.html':
                        text,encoding=decode_html(raw);data=text.encode('utf-8')
                    else:data=raw
                    path=archive_destination(art,target);path.write_bytes(data)
                    # Do not retry/rename content if the OS refuses the archived HTML.
                    stored=path.read_bytes()
                    if stored!=data:raise ValueError('extracted_copy_mismatch')
                    files[target]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),
                                   'archive_member_sha256':hashlib.sha256(raw).hexdigest()}
                except (OSError,ValueError,UnicodeError) as error:issues.append(target+'_'+type(error).__name__)
            extracted={'record':row,'artifacts':files,'html_source_encoding':encoding,'extraction_issues':issues}
            write_json(directory/'source_record.json',extracted);extraction.append(extracted)
        (PILOT/'selected_records.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in selected),encoding='utf-8')
        write_json(PILOT/'extraction_summary.json',{'selected':len(selected),'with_extraction_issues':sum(bool(r['extraction_issues']) for r in extraction),
                   'counts':dict(Counter(str((r['source_partition'],r['source_label'])) for r in selected)),
                   'raw_html_scripts_executed':False,'archived_urls_visited':False,'password_stored':False})
    password=b''
    domains=defaultdict(set);urls=defaultdict(list)
    for row in rows:
        if row.get('registered_domain'):domains[row['registered_domain']].add(row['source_partition'])
        if row.get('normalized_url'):urls[row['normalized_url']].append(row)
    summary={'metadata_records':len(rows),'counts':{str(k):v for k,v in counts.items()},
             'metadata_issues':dict(errors),'scheme_format_counts':{str(k):v for k,v in scheme.items()},
             'domains_crossing_publisher_split':sum(len(parts)>1 for parts in domains.values()),
             'duplicate_normalized_url_groups':sum(len(group)>1 for group in urls.values()),
             'cross_label_url_groups':sum(len({r['source_label'] for r in group})>1 for group in urls.values()),
             'raw_label_tag_roles':dict(Counter(r.get('raw_label_tag_role','unread') for r in rows)),
             'pilot_selected':len(selected),'labels_authenticated':True,'training_approved':0}
    write_json(ROOT/'metadata_summary.json',summary)
    write_json(ROOT/'metadata_job.json',{'state':'finished','processed':len(rows),'total':len(inventory)})
    print(json.dumps(summary),flush=True)
if __name__=='__main__':main()
