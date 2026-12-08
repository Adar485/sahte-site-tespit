"""Resume extraction of vetted Phish360 records without executing archived content.
Run from backend: python -m scripts.unpack_phish360_verified --archive <ZIP>
The archive password is requested through hidden stdin and is never persisted.
Create ROOT/STOP_EXTRACTION to stop between samples; remove it to resume.
"""
import argparse,getpass,json,hashlib,codecs,re
from pathlib import Path
from collections import Counter
import pyzipper
from scripts.archive_inputs import archive_destination
from scripts.audit_dataset import write_json

def decode_html(data):
    try:return data.decode('utf-8-sig'),'utf-8'
    except UnicodeDecodeError:
        match=re.search(br'charset\s*=\s*["\x27]?\s*([A-Za-z0-9_-]+)',data[:4096],re.I)
        if not match:raise
        encoding=codecs.lookup(match.group(1).decode('ascii')).name
        if encoding not in {'cp1252','iso8859-1','cp1251','gbk','gb18030','big5','shift_jis','euc_kr','utf-16'}:raise
        return data.decode(encoding),encoding

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2]/'data/phish360_archive')
    args=parser.parse_args();root=args.root.resolve();destination=root/'full'
    rows=[json.loads(x) for x in (root/'records.jsonl').read_text(encoding='utf-8').splitlines()]
    if len(rows)!=10748 or any(r.get('class_source')!='publisher Parquet Class, matched by source sample ID and URL' for r in rows):
        raise ValueError('Run complete publisher class verification first')
    previous_blocks={}
    for path in (root/'pilot/samples').glob('*/source_record.json'):
        item=json.loads(path.read_text(encoding='utf-8'))
        if any('OSError' in e for e in item['extraction_issues']):previous_blocks[item['record']['sample_id']]=item['extraction_issues']
    password=getpass.getpass('ZIP password (not stored): ').encode('utf-8')
    counts=Counter();issues=Counter();classes=Counter();destination.mkdir(exist_ok=True)
    def progress(state,n):
        v={'state':state,'processed':n,'total':len(rows),'counts':dict(counts),'issues':dict(issues),
           'extracted_by_partition_and_class':dict(classes),'password_stored':False,'scripts_executed':False,'urls_visited':False}
        write_json(root/'full_extraction_progress.json',v)
        print(json.dumps(v),flush=True)
    with pyzipper.AESZipFile(args.archive) as archive:
        archive.setpassword(password)
        archive.read(rows[0]['members']['URL/url.txt']['name']) # authenticate before any output
        for n,row in enumerate(rows,1):
            if (root/'STOP_EXTRACTION').exists():progress('stopped',n-1);return
            folder=destination/'samples'/row['sample_id'];saved=folder/'source_record.json'
            if saved.exists():
                item=json.loads(saved.read_text(encoding='utf-8'))
            else:
                errors=list(row['metadata_issues']);files={};encoding=None
                if row['sample_id'] in previous_blocks:errors.extend('pilot_block_preserved_'+e for e in previous_blocks[row['sample_id']])
                if not errors:
                    art=folder/'artifacts';art.mkdir(parents=True,exist_ok=True)
                    for component,target,limit in [('RAW-HTML/index.html','page.html',16*1024*1024),('SCREEN-SHOT/screen_shoot.png','screenshot.png',8*1024*1024)]:
                        try:
                            member=row['members'][component];info=archive.getinfo(member['name'])
                            if info.file_size!=member['bytes'] or info.file_size>limit:raise ValueError('member_size_limit')
                            raw=archive.read(info.filename)
                            if len(raw)!=info.file_size:raise ValueError('member_size_mismatch')
                            if target=='page.html':
                                text,encoding=decode_html(raw);data=text.encode('utf-8')
                            else:data=raw
                            path=archive_destination(art,target);path.write_bytes(data)
                            if path.read_bytes()!=data:raise ValueError('stored_content_mismatch')
                            files[target]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'archive_member_sha256':hashlib.sha256(raw).hexdigest()}
                        except (OSError,ValueError,UnicodeError,LookupError) as error:
                            errors.append(target+'_'+type(error).__name__)
                item={'record':row,'artifacts':files,'html_source_encoding':encoding,'extraction_issues':errors}
                folder.mkdir(parents=True,exist_ok=True);write_json(saved,item)
            counts['records_indexed']+=1
            if item['extraction_issues']:counts['quarantined']+=1;issues.update(item['extraction_issues'])
            else:
                counts['artifacts_extracted']+=1
                classes[str((row['source_partition'],row['source_label']))]+=1
            if n%100==0:progress('running',n)
    password=b''
    progress('finished',len(rows))

if __name__=='__main__':main()
