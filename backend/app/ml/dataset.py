"""Prepare numerical, reviewed records only; never follow artifact file paths."""
import hashlib
import json
import math
from .features import build_features, feature_names, schema_hash, schema_manifest
from .splitting import split_rows, assert_no_leakage, components

def approved_metadata(sample):
    if sample.get('training_approved') is not True: raise ValueError('training_approval_required')
    if sample.get('content_review')!='approved': raise ValueError('content_review_required')
    if not isinstance(sample.get('label_evidence'),str) or not sample['label_evidence'].strip():
        raise ValueError('label_evidence_required')
    if type(sample.get('label')) is not int or sample['label'] not in (0,1): raise ValueError('binary_label_required')
    if sample.get('technical_issues'): raise ValueError('unresolved_technical_issues')
    if not isinstance(sample.get('capture_profile'),str) or not sample['capture_profile'].strip():
        raise ValueError('capture_profile_required')

def validate_rows(rows, allow_partial):
    if not rows: raise ValueError('empty_dataset')
    expected=len(feature_names());names=feature_names()
    if len({r.get('capture_profile') for r in rows})!=1: raise ValueError('mixed_capture_profiles')
    for row in rows:
        approved_metadata(row)
        values=row.get('values')
        if not isinstance(values,list) or len(values)!=expected: raise ValueError('wrong_feature_width')
        if any(v is not None and (type(v) not in (int,float) or abs(v)>3.4028234663852886e38 or not math.isfinite(v)) for v in values):
            raise ValueError('non_finite_or_non_numeric_vector')
        if values[-4]!=1 or any(v not in (0.,1.) for v in values[-4:]): raise ValueError('invalid_availability_mask')
        if not allow_partial and values[-4:]!=[1.,1.,1.,1.]: raise ValueError('partial_row_not_allowed')
        for module,available in zip(('url','visual','text','html'),values[-4:]):
            block=[v for name,v in zip(names[:-4],values[:-4]) if name.startswith(module+'_')]
            if not available and any(v is not None for v in block): raise ValueError('missing_module_has_values')
            if available and module in ('visual','text'):
                vector=[v for name,v in zip(names,values) if name.startswith(module+'_embedding_')]
                if any(v is None for v in vector) or abs(math.sqrt(math.fsum(v*v for v in vector))-1)>1e-4:
                    raise ValueError('invalid_prepared_embedding')
    components(rows)

def payload_hash(payload):
    body={k:v for k,v in payload.items() if k!='payload_sha256'}
    return hashlib.sha256(json.dumps(body,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def prepare(samples, *, allow_partial=False, split_mode='publisher', seed=42):
    rows=[]
    for sample in samples:
        approved_metadata(sample)
        built=build_features(sample.get('modules'),allow_partial=allow_partial)
        rows.append({k:sample.get(k) for k in ('sample_id','label','training_approved','content_review','label_evidence',
                    'capture_profile','source_partition','group','approval_scope')})
        rows[-1].update(values=list(built.values))
    rows.sort(key=lambda r:r.get('sample_id',''))
    validate_rows(rows,allow_partial)
    payload={'schema':schema_manifest(),'schema_sha256':schema_hash(),'allow_partial':allow_partial,
             'rows':rows,'split':split_rows(rows,mode=split_mode,seed=seed),
             'approval_note':'Caller-reviewed labels and content required; schema checks are not malware certification.'}
    payload['payload_sha256']=payload_hash(payload)
    return payload

def validate_prepared(payload):
    if payload.get('schema')!=schema_manifest() or payload.get('schema_sha256')!=schema_hash():
        raise ValueError('feature_schema_mismatch')
    if payload.get('payload_sha256')!=payload_hash(payload): raise ValueError('prepared_data_changed')
    if type(payload.get('allow_partial')) is not bool: raise ValueError('missing_partial_policy')
    validate_rows(payload['rows'],payload['allow_partial'])
    assignments=payload['split']['assignments'];assert_no_leakage(payload['rows'],assignments)
    if payload['split'].get('mode') not in ('publisher','grouped'): raise ValueError('unknown_split_mode')
    for part in ('train','validation','test'):
        if {r['label'] for r in payload['rows'] if assignments[r['sample_id']]==part}!={0,1}:
            raise ValueError('split_needs_both_classes:'+part)
    if payload['split']['mode']=='publisher' and any(r.get('source_partition')=='test' and assignments[r['sample_id']]!='test' for r in payload['rows']):
        raise ValueError('publisher_test_used_for_training')
