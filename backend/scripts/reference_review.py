"""Export only manually reviewed snapshots with official-directory evidence.

This is an offline reference manifest, not a benign training label or URL allowlist.
"""
import json
import re
from pathlib import Path
from urllib.parse import urlsplit
from scripts.audit_dataset import check_embedding,digest_file,read_json,same_site

def make_reference(audit,identity,manual,archive_root,evidence_root):
    sid=audit['sample_id']
    if not re.fullmatch(r'[0-9a-f]{64}',sid):raise ValueError('invalid_sample_id')
    if identity['sample_id']!=sid or manual['sample_id']!=sid:raise ValueError('sample_id_mismatch')
    if not audit.get('technical_complete') or audit.get('technical_issues'):raise ValueError('technical_review_required')
    if manual.get('outcome')!='approved_reference_snapshot':raise ValueError('manual_content_approval_required')
    evidence=identity.get('official_directory_evidence') or []
    if not evidence:raise ValueError('official_evidence_required')
    authorities={'www.bddk.org.tr','www.bddk.gov.tr','www.tbb.org.tr','www.turkiye.gov.tr'}
    for item in evidence:
        parsed=urlsplit(item.get('directory_url',''))
        if parsed.scheme!='https' or parsed.hostname not in authorities or parsed.username:
            raise ValueError('untrusted_evidence_authority')
        path=(evidence_root/item.get('source_file','')).resolve()
        if not path.is_relative_to(evidence_root.resolve()) or not path.is_file():raise ValueError('evidence_file_missing')
        if digest_file(path)!=item.get('source_sha256'):raise ValueError('evidence_file_changed')
    source=audit['source_domain'];final=audit.get('final_host')
    if not same_site(final,source):raise ValueError('redirect_identity_review_required')
    if not any(same_site((urlsplit(e.get('listed_url','')).hostname or '').removeprefix('www.'),source) for e in evidence):
        raise ValueError('official_evidence_domain_mismatch')
    folder=archive_root/'samples'/sid
    state=read_json(folder/'state.json');features=read_json(folder/'raw_features.json')
    if state.get('state')!='archived':raise ValueError('snapshot_not_archived')
    artifacts=state.get('artifacts',{})
    if set(artifacts)!={'screenshot','html','text'}:raise ValueError('artifacts_incomplete')
    for meta in artifacts.values():
        path=(folder/meta['path']).resolve()
        if not path.is_relative_to(folder.resolve()) or not path.is_file():raise ValueError('artifact_path_invalid')
        if path.stat().st_size!=meta['bytes'] or digest_file(path)!=meta['sha256']:raise ValueError('artifact_changed')
    for key in ('url','visual','text','html'):
        if features.get(key,{}).get('status')!='completed':raise ValueError('module_incomplete')
    for key in ('visual','text'):
        if check_embedding(key,features[key]['data']):raise ValueError('embedding_incompatible')
    return {'reference_id':sid,'canonical_domain':source,'captured_host':final,
        'captured_url':state['record']['url'],'captured_at':state.get('completed_at'),
        'approval':manual,'identity_evidence':evidence,'reference_approved':True,
        'training_approved':False,'training_label':None,'url_allowlist_entry':False,
        'archive_root':str(archive_root),'sample_directory':'samples/'+sid,
        'artifacts':artifacts,'modules':{k:features[k]['data'] for k in ('url','visual','text','html')},
        'coverage_notes':audit.get('coverage_notes',[]),
        'scope':'Comparison to this reviewed snapshot only; similarity is not a phishing verdict'}
