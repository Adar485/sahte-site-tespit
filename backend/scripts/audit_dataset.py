"""Offline dataset audit. Preserves raw captures and never approves labels.

Run: python -m scripts.audit_dataset
Only derived audit files are written. No browser, network, model inference or DB.
"""
import argparse
from collections import Counter,defaultdict
from datetime import datetime,timezone
import hashlib
import html
import json
import math
from pathlib import Path
import re
import struct
import unicodedata
from urllib.parse import urlsplit
import zlib

DEFAULT_ROOT=Path(__file__).resolve().parents[2]/'data'/'turkey_dataset_20261202'

def now():return datetime.now(timezone.utc).isoformat()

def read_json(path):return json.loads(path.read_text(encoding='utf-8'))

def read_utf8_artifact(path):
    # Preserve CRLF: the extractor hashes the original bytes, not normalized lines.
    return path.read_bytes().decode('utf-8',errors='strict')

def write_json(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.part')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(path)

def digest_file(path):
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):digest.update(block)
    return digest.hexdigest()

def selected_records(root):
    return [json.loads(line) for line in (root/'samples.jsonl').read_text(encoding='utf-8').splitlines() if line]

RULE_VERSION='offline-quality-audit-v1'
EXPECTED={
 'visual':('facebook/dinov2-small','ed25f3a31f01632728cabb09d1542f84ab7b0056','rgb-letterbox224-white-imagenet-cls-l2-v1','ae1e99fcefd534ed978cdeb8326f08030c96e28b7a81ffcbc98a857c84d14be1'),
 'text':('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2','e8f8c211226b894fcb81acc59f3b34ba3efd5f42','nfkc-space-128tok-16chunks-tokenweighted-mean-l2-v1','eaa086f0ffee582aeb45b36e34cdd1fe2d6de2bef61f8a559a1bbc9bd955917b'),
}

def normalized_text(text):
    return ' '.join(unicodedata.normalize('NFKC',html.unescape(text)).casefold().split())

def content_flags(text,title='',html_source=''):
    """Conservative review triggers, never automatic phishing/benign labels."""
    value=normalized_text(text); heading=normalized_text(title); flags=[]
    intro=value[:1200]
    error_headers=('access denied','403 forbidden','404 not found','page not found','site not found',
                   'internal server error','bad gateway','service unavailable','this site can’t be reached',
                   'this site cannot be reached','sayfa bulunamadı','erişim engellendi')
    if any(term in heading or intro.startswith(term) for term in error_headers):flags.append('error_page_text')
    challenge=('verify you are human','checking your browser','just a moment...',
               'performing security verification','security verification required',
               'enable javascript and cookies to continue','please complete the security check',
               'making sure you’re not a bot','verify that you are not a robot',
               'bestätigen sie, dass sie ein mensch sind','insan olduğunuzu doğrulayın')
    if any(term in intro or term in heading for term in challenge):flags.append('challenge_page_text')
    parking=('this domain is for sale','buy this domain','domain has expired','website is for sale',
             'this account has been suspended','account suspended','domain parked',
             'this website is currently unavailable','site has been suspended',
             'alan adı askıya alındı','url terminated','unpublished / private form')
    if any(term in intro or term in heading for term in parking):flags.append('parked_or_suspended_text')
    if re.search(r'<(?:title|h1)[^>]*>\s*(?:404|403|500|502|503)(?:\s|<|:|-)',html_source,re.I):
        flags.append('error_heading_in_html')
    # A widget on a real page is not itself a CAPTCHA interstitial.
    if len(value)<350 and re.search(r'cf-chl-|challenge-platform|captcha',html_source,re.I):
        flags.append('short_page_with_challenge_markup')
    if len(value)<80:flags.append('very_short_visible_text')
    if text.count('\ufffd')>=3 or (text and text.count('\ufffd')/len(text)>0.005):
        flags.append('replacement_characters_in_text')
    return sorted(set(flags))

def validate_png(path):
    """Validate PNG signature, dimensions, chunk CRCs and compressed stream."""
    data=path.read_bytes()
    if data[:8]!=b'\x89PNG\r\n\x1a\n':raise ValueError('invalid PNG signature')
    offset=8; compressed=bytearray();width=height=None;ended=False;first=True
    while offset<len(data):
        if offset+12>len(data):raise ValueError('truncated PNG chunk')
        size=struct.unpack('>I',data[offset:offset+4])[0]
        kind=data[offset+4:offset+8];end=offset+8+size
        if end+4>len(data):raise ValueError('truncated PNG payload')
        payload=data[offset+8:end]
        if zlib.crc32(kind+payload)&0xffffffff!=struct.unpack('>I',data[end:end+4])[0]:
            raise ValueError('PNG CRC mismatch')
        if first and kind!=b'IHDR':raise ValueError('PNG IHDR missing')
        first=False
        if kind==b'IHDR':
            if size!=13:raise ValueError('invalid IHDR')
            width,height,depth,color,compression,filtering,interlace=struct.unpack('>IIBBBBB',payload)
            if not 0<width<=10000 or not 0<height<=10000 or width*height>20_000_000:
                raise ValueError('PNG dimensions outside audit limit')
            if depth!=8 or color not in (2,6) or compression or filtering or interlace:
                raise ValueError('PNG format unsupported by audit')
        elif kind==b'IDAT':compressed.extend(payload)
        elif kind==b'IEND':ended=True;offset=end+4;break
        offset=end+4
    if not ended or offset!=len(data) or not width or not compressed:raise ValueError('incomplete PNG')
    expected=(width*(3 if color==2 else 4)+1)*height
    stream=zlib.decompressobj();pixels=stream.decompress(compressed,expected+1)
    if len(pixels)!=expected or not stream.eof or stream.unused_data or stream.unconsumed_tail:
        raise ValueError('PNG pixel stream invalid')
    stride=width*(3 if color==2 else 4)+1
    if any(pixels[i]>4 for i in range(0,len(pixels),stride)):raise ValueError('PNG filter invalid')
    return width,height

def check_embedding(module,data):
    e=data.get('embedding') or {}; v=e.get('vector');problems=[]
    if not isinstance(v,list) or len(v)!=384 or not all(type(x) in (int,float) and math.isfinite(x) for x in v):
        return [module+'_vector_invalid']
    if abs(math.sqrt(sum(x*x for x in v))-1)>1e-4:problems.append(module+'_vector_not_normalized')
    expected=EXPECTED[module]
    actual=tuple(e.get(k) for k in ('modelId','modelRevision','preprocessingVersion','weightsSha256'))
    if actual!=expected or e.get('dimensions')!=384 or e.get('normalized') is not True:
        problems.append(module+'_model_metadata_mismatch')
    return problems

def hostname(url):
    if not url:return None
    try:
        return (urlsplit(url).hostname or '').rstrip('.').lower().removeprefix('www.') or None
    except ValueError:return None

def same_site(host,registered_domain):
    return bool(host and registered_domain and (host==registered_domain or host.endswith('.'+registered_domain)))

def capture_issues(record,result,features,files):
    cap=result.get('capture') or {};reasons=[];signals=cap.get('signals') or {}
    if set(files)!={'screenshot','html','text'}:reasons.append('missing_artifacts')
    if cap.get('error'):reasons.append('capture_error')
    if cap.get('consistent') is not True:reasons.append('inconsistent_capture')
    status=cap.get('httpStatus')
    if type(status)!=int or not 200<=status<400:reasons.append('http_error_or_no_response')
    if not cap.get('textLength'):reasons.append('empty_visible_text')
    for key in ('blank','captcha'):
        if signals.get(key):reasons.append(key+'_page')
    for key in ('url','visual','text','html'):
        if features.get(key,{}).get('status')!='completed':reasons.append(key+'_not_completed')
    for key in ('visual','text'):
        if not (features.get(key,{}).get('data') or {}).get('embedding'):reasons.append(key+'_embedding_missing')
    if (features.get('html',{}).get('data') or {}).get('inspectionTruncated'):reasons.append('html_inspection_truncated')
    if record.get('cross_source_label_conflict'):reasons.append('cross_source_label_conflict')
    return reasons

def elapsed_hours(first,last):
    try:return round((datetime.fromisoformat(last.replace('Z','+00:00'))-datetime.fromisoformat(first.replace('Z','+00:00'))).total_seconds()/3600,2)
    except (ValueError,TypeError,AttributeError):return None

def write_lines(path,rows):
    tmp=path.with_suffix(path.suffix+'.part')
    with tmp.open('w',encoding='utf-8') as stream:
        for row in rows:stream.write(json.dumps(row,ensure_ascii=False)+'\n')
    tmp.replace(path)

def audit(root,out):
    out.mkdir(parents=True,exist_ok=True)
    records=selected_records(root);rows=[];metadata=defaultdict(Counter)
    duplicates={key:defaultdict(list) for key in ('normalized_text','screenshot','dom_structure','final_domain')}
    problems=Counter();warnings=Counter();groups=defaultdict(Counter);artifacts=Counter();source_checks=[]
    manifests=[(root/'sources'/'manifest.json',None),(root/'sources'/'crux_manifest.json','crux_turkey_202610.csv.gz')]
    for path,name in manifests:
        manifest=read_json(path)
        entries=[dict(manifest,name=name)] if name else manifest['sources']
        for entry in entries:
            target=root/'sources'/entry['name']
            valid=target.is_file() and target.stat().st_size==entry['bytes'] and digest_file(target)==entry['sha256']
            source_checks.append({'file':entry['name'],'integrity_verified':valid})
    url_rows={};url_duplicate_ids=[]
    for line in (root/'url_features.jsonl').read_text(encoding='utf-8').splitlines():
        item=json.loads(line);sid=item['sample_id']
        if sid in url_rows:url_duplicate_ids.append(sid)
        url_rows[sid]=item
    for index,record in enumerate(records,1):
        sid=record['sample_id'];folder=root/'samples'/sid;critical=[];flags=[];notes=[]
        state=read_json(folder/'state.json');result=read_json(folder/'api_result.json')
        features=read_json(folder/'raw_features.json');files=state.get('artifacts',{})
        cap=result.get('capture') or {};kind=record['kind'];group=groups[kind];group['selected']+=1
        if state.get('state')!='archived':critical.append('not_archived')
        if state.get('record')!=record:critical.append('record_metadata_mismatch')
        if sid not in url_rows:critical.append('url_features_missing')
        elif url_rows[sid].get('source_label')!=record['label']:critical.append('url_source_label_mismatch')
        original=state.get('quality',{}).get('capture_complete_for_review',False)
        group['original_complete']+=bool(original)
        original_reasons=capture_issues(record,result,features,files)
        critical+=original_reasons
        text='';html_source='';dimensions=None
        for key,meta in files.items():
            target=(folder/meta['path']).resolve()
            if not target.is_relative_to(folder.resolve()) or not target.is_file():
                critical.append(key+'_artifact_missing');continue
            digest=digest_file(target)
            if digest!=meta['sha256'] or target.stat().st_size!=meta['bytes']:
                critical.append(key+'_artifact_integrity_mismatch')
            artifacts[key+'_verified']+=1
            if key=='screenshot':
                try:dimensions=validate_png(target)
                except (ValueError,zlib.error,struct.error):critical.append('screenshot_png_invalid')
            else:
                try:content=read_utf8_artifact(target)
                except UnicodeDecodeError:critical.append(key+'_utf8_invalid');continue
                if key=='text':text=content
                elif key=='html':html_source=content
        for module in ('visual','text'):
            d=features.get(module,{}).get('data') or {};e=d.get('embedding')
            if e:
                critical+=check_embedding(module,d)
                fingerprint=tuple(e.get(k) for k in ('modelId','modelRevision','preprocessingVersion','weightsSha256'))
                metadata[module][fingerprint]+=1
                if module=='visual' and dimensions and (e.get('imageWidth'),e.get('imageHeight'))!=dimensions:
                    critical.append('visual_input_dimensions_mismatch')
                if module=='text' and e.get('truncated'):notes.append('text_embedding_truncated_by_configured_limit')
        h=features.get('html',{}).get('data') or {};t=features.get('text',{}).get('data') or {}
        if text and t.get('sourceSha256')!=hashlib.sha256(text.encode('utf-8')).hexdigest():
            critical.append('text_feature_source_hash_mismatch')
        if dimensions and dimensions!=(cap.get('viewportWidth'),cap.get('viewportHeight')):
            critical.append('capture_dimensions_mismatch')
        structure=h.get('structure') or {}
        if structure.get('truncated'):notes.append('stored_dom_tree_truncated')
        if h.get('formsTruncated'):notes.append('stored_forms_truncated')
        if '\ufffd' in (h.get('title') or ''):flags.append('replacement_characters_in_html_title')
        if original:flags+=content_flags(text,h.get('title') or '',html_source)
        final_domain=hostname(cap.get('finalUrl'));start_domain=record.get('registered_domain') or hostname(record['url'])
        if final_domain and not same_site(final_domain,start_domain):flags.append('redirect_outside_source_registered_domain')
        age=elapsed_hours(record.get('source_verification_time'),cap.get('requestedAt')) if kind=='phishing' else None
        if age is not None and age>24:notes.append('phishing_capture_over_24h_after_source_verification')
        row={'sample_id':sid,'kind':kind,'source_domain':start_domain,'final_host':final_domain,
             'source_label':record['label'],'label_status':record['label_status'],
             'original_complete_for_review':bool(original),'technical_issues':sorted(set(critical)),
             'content_review_flags':sorted(set(flags)),'coverage_notes':sorted(set(notes)),
             'http_status':cap.get('httpStatus'),'capture_error':(cap.get('error') or {}).get('code'),
             'title':h.get('title'),'text_characters':len(text),'text_words':len(text.split()),
             'verification_to_capture_hours':age,'capture_requested_at':cap.get('requestedAt'),
             'source_verified_at':record.get('source_verification_time'),
             'sample_directory':'samples/'+sid,'training_approved':False,'reference_approved':False}
        row['technical_complete']=not row['technical_issues']
        row['review_priority']='quarantine_technical' if critical else 'review_content_flags' if flags else 'review_identity_and_label'
        if row['technical_complete']:
            group['technical_complete']+=1
            group['content_flagged']+=bool(flags)
            group['no_automatic_content_flag']+=not bool(flags)
            norm=normalized_text(text)
            if norm:duplicates['normalized_text'][hashlib.sha256(norm.encode()).hexdigest()].append(sid)
            if files.get('screenshot'):duplicates['screenshot'][files['screenshot']['sha256']].append(sid)
            if structure.get('sha256'):duplicates['dom_structure'][structure['sha256']].append(sid)
            if final_domain:duplicates['final_domain'][final_domain].append(sid)
        group[row['review_priority']]+=1
        problems.update(row['technical_issues']);warnings.update(row['content_review_flags']);rows.append(row)
        if index%100==0:
            print(json.dumps({'audited':index,'total':len(records)}),flush=True)
            write_json(out/'progress.json',{'state':'running','audited':index,'total':len(records),'updated_at':now()})
    by_id={row['sample_id']:row for row in rows};duplicate_groups=[]
    for category,buckets in duplicates.items():
        for fingerprint,ids in buckets.items():
            if len(ids)<2:continue
            kinds=sorted({by_id[sid]['kind'] for sid in ids})
            duplicate_groups.append({'category':category,'fingerprint':fingerprint,'sample_ids':ids,
                                     'kinds':kinds,'cross_source_group':len(kinds)>1})
            for sid in ids:
                by_id[sid].setdefault('duplicate_categories',[]).append(category)
    write_lines(out/'sample_audit.jsonl',rows)
    write_lines(out/'duplicate_groups.jsonl',duplicate_groups)
    write_lines(out/'technical_quarantine.jsonl',[r for r in rows if not r['technical_complete']])
    write_lines(out/'country_review_queue.jsonl',[r for r in rows if r['kind']=='country_candidate' and r['technical_complete']])
    write_lines(out/'phishing_review_queue.jsonl',[r for r in rows if r['kind']=='phishing' and r['technical_complete']])
    summary={'rule_version':RULE_VERSION,'audited_at':now(),'selected':len(records),
        'unique_sample_ids':len(by_id),'unique_selected_urls':len({r['url'] for r in records}),
        'source_integrity':source_checks,'url_feature_rows':len(url_rows),'duplicate_url_feature_ids':url_duplicate_ids,
        'groups':groups,'technical_issues':problems,'content_flags':warnings,
        'artifacts_checked':artifacts,'model_fingerprints':{key:[{'fingerprint':list(fp),'count':n} for fp,n in values.items()] for key,values in metadata.items()},
        'duplicate_group_counts':dict(Counter(r['category'] for r in duplicate_groups)),
        'cross_source_duplicate_groups':sum(r['cross_source_group'] for r in duplicate_groups),
        'coverage_notes':dict(Counter(note for r in rows for note in r['coverage_notes'])),
        'training_approved':0,'reference_approved':0,
        'limitations':['Offline heuristics are review triggers, not label verification.',
                      'Exact duplicates only; perceptual and semantic near-duplicates not exhaustively checked.',
                      'Final destinations grouped by hostname; no additional public-suffix inference performed.',
                      'Current official ownership and phishing status not verified online.',
                      'PNG integrity, vector metadata and hashes do not prove correct page semantics.']}
    write_json(out/'audit_summary.json',summary)
    write_json(out/'progress.json',{'state':'finished','audited':len(rows),'total':len(records),'updated_at':now()})
    print(json.dumps(summary),flush=True)
    return summary

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=DEFAULT_ROOT)
    args=parser.parse_args();root=args.root.resolve()
    audit(root,root/'audit')

if __name__=='__main__':main()
