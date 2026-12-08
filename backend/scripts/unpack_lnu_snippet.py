"""Local LNU-Phish snippet pilot. No page scripts or archived URLs are executed.
Keep source licence/attribution and raw data private; see DATA_COLLECTION.md.
"""
def main():
    import argparse
    from pathlib import Path
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2]/'data'/'lnu_archive_pilot')
    args=parser.parse_args()
    import pyzipper,json,hashlib
    from collections import Counter
    from pathlib import Path
    from scripts.archive_inputs import archive_destination
    from scripts.audit_dataset import digest_file
    root=args.root.resolve();raw=root/'raw';raw.mkdir(parents=True,exist_ok=True)
    source=root/'sources/LNU-Phish_snippet.zip'
    expected=(root/'sources/LNU-Phish_snippet-SHA256').read_text().strip().lower()
    if digest_file(source)!=expected:raise ValueError('published_archive_checksum_mismatch')
    files=[];seen=set();total=0
    with pyzipper.AESZipFile(source) as z:
        z.setpassword(b'dsail')
        for item in z.infolist():
            target=archive_destination(raw,item.filename,item.external_attr)
            name=item.filename.casefold().rstrip('/')
            if name in seen:raise ValueError('duplicate_casefolded_archive_path')
            seen.add(name)
            if item.is_dir():target.mkdir(parents=True,exist_ok=True);continue
            if target.suffix.lower() not in {'.json','.png','.jpg','.jpeg','.txt','.md'}:raise ValueError('unexpected_archive_file_type')
            total+=item.file_size
            if item.file_size>25*1024*1024 or total>150*1024*1024:raise ValueError('archive_size_limit')
            target.parent.mkdir(parents=True,exist_ok=True)
            content=z.read(item.filename)
            if len(content)!=item.file_size:raise ValueError('archive_member_size_mismatch')
            target.write_bytes(content)
            files.append({'path':str(target.relative_to(root)).replace('\\','/'),'bytes':len(content),'sha256':hashlib.sha256(content).hexdigest()})
    (root/'extraction_manifest.json').write_text(json.dumps({'archive_sha256':expected,'extracted_files':len(files),'uncompressed_bytes':total,'files':files},indent=2),encoding='utf-8')
    labels=Counter();schemes=Counter();rows=[]
    for path in sorted(raw.rglob('*.json')):
        if '_features' in path.name:continue
        data=json.loads(path.read_text(encoding='utf-8'))
        print('source',str(path.relative_to(raw)),'rows',len(data))
        for item in data:
            labels[item['label']]+=1;schemes[(item['label'],'explicit' if '://' in item['URL'] else 'missing')]+=1
            rows.append({'metadata_file':str(path.relative_to(root)).replace('\\','/'),'record':item})
    (root/'source_records.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    print(json.dumps({'rows':len(rows),'labels':labels,'url_scheme_counts':{str(k):v for k,v in schemes.items()}}))

if __name__=="__main__":main()
