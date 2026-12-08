"""Deterministic component grouping before train/validation/test assignment."""
import hashlib
import json
import random
import re
from collections import Counter
from urllib.parse import urlsplit, urlunsplit

class SplitError(ValueError):
    pass

def canonical_url(value):
    if not isinstance(value, str): raise SplitError('normalized_url_required')
    try:
        parsed = urlsplit(value.strip())
        if parsed.scheme.lower() not in ('http', 'https') or not parsed.hostname or parsed.username is not None:
            raise ValueError()
        host = parsed.hostname.encode('idna').decode('ascii').lower().rstrip('.')
        port = parsed.port
        authority = '['+host+']' if ':' in host else host
        if port is not None and port != {'http':80, 'https':443}[parsed.scheme.lower()]: authority += ':'+str(port)
        return urlunsplit((parsed.scheme.lower(), authority, parsed.path or '/', parsed.query, '')), host
    except (ValueError, UnicodeError): raise SplitError('invalid_normalized_url') from None

def grouping_keys(row):
    group = row.get('group')
    if not isinstance(group, dict): raise SplitError('group_metadata_required')
    domain = group.get('registered_domain')
    if not isinstance(domain, str) or not domain.strip(): raise SplitError('registered_domain_required')
    domain = domain.strip().lower().rstrip('.')
    if not re.fullmatch(r'[a-z0-9.:-]+', domain): raise SplitError('invalid_registered_domain')
    url, host = canonical_url(group.get('normalized_url'))
    if not (host == domain or host.endswith('.'+domain)): raise SplitError('domain_url_mismatch')
    keys = [('domain',domain), ('url',url)]
    for field in ('screenshot_sha256', 'text_sha256'):
        digest = group.get(field)
        if digest is not None:
            if not isinstance(digest, str) or not re.fullmatch(r'[a-fA-F0-9]{64}', digest): raise SplitError('invalid_'+field)
            keys.append((field,digest.lower()))
    cluster = group.get('content_cluster')
    if cluster is not None:
        if not isinstance(cluster, str) or not cluster.strip(): raise SplitError('invalid_content_cluster')
        keys.append(('content_cluster', cluster))
    # Catch byte-for-byte identical numerical inputs even if source metadata differs.
    keys.append(('feature_vector', hashlib.sha256(json.dumps(row['values'],separators=(',',':'),allow_nan=False).encode()).hexdigest()))
    return keys

def components(rows):
    if not rows: raise SplitError('empty_dataset')
    parent = list(range(len(rows))); owners = {}; ids = set(); labels_by_url = {}
    def find(i):
        while parent[i] != i: parent[i] = parent[parent[i]]; i = parent[i]
        return i
    for i,row in enumerate(rows):
        sid = row.get('sample_id')
        if not isinstance(sid,str) or not sid or sid in ids: raise SplitError('missing_or_duplicate_sample_id')
        ids.add(sid)
        if type(row.get('label')) is not int or row['label'] not in (0,1): raise SplitError('invalid_label')
        for key in grouping_keys(row):
            if key[0]=='url':
                if key in labels_by_url and labels_by_url[key]!=row['label']: raise SplitError('conflicting_labels_for_url')
                labels_by_url[key]=row['label']
            if key in owners: parent[find(i)]=find(owners[key])
            else: owners[key]=i
    groups = {}
    for i in range(len(rows)): groups.setdefault(find(i),[]).append(i)
    return sorted(groups.values(),key=lambda indexes:min(rows[i]['sample_id'] for i in indexes))

def assert_no_leakage(rows, assignments):
    if set(assignments) != {r['sample_id'] for r in rows}: raise SplitError('assignment_ids_mismatch')
    seen = {}
    for row in rows:
        part = assignments[row['sample_id']]
        if part not in ('train','validation','test'): raise SplitError('unknown_split')
        for key in grouping_keys(row):
            if key in seen and seen[key]!=part: raise SplitError('cross_split_leakage:'+key[0])
            seen[key]=part

def split_rows(rows, *, mode='grouped', seed=42):
    if mode not in ('grouped','publisher'): raise SplitError('unknown_split_mode')
    rows = sorted(rows,key=lambda r:r.get('sample_id',''))
    groups = components(rows)
    if mode=='publisher' and any(r.get('source_partition') not in ('test','trainval') for r in rows):
        raise SplitError('publisher_partition_required')
    locked = [g for g in groups if mode=='publisher' and any(rows[i]['source_partition']=='test' for i in g)]
    free = [g for g in groups if g not in locked]
    total = Counter(r['label'] for r in rows)
    if set(total)!={0,1}: raise SplitError('both_classes_required')
    locked_ids = {i for g in locked for i in g}
    if mode=='publisher' and {rows[i]['label'] for i in locked_ids}!={0,1}:
        raise SplitError('publisher_test_needs_both_classes')
    parts = ('train','validation') if mode=='publisher' else ('train','validation','test')
    fractions = (.70/.85,.15/.85) if mode=='publisher' else (.70,.15,.15)
    available = Counter(rows[i]['label'] for g in free for i in g)
    targets = {p:{label:available[label]*fraction for label in (0,1)} for p,fraction in zip(parts,fractions)}
    best = None
    for attempt in range(32):
        rng = random.Random(seed+attempt); order = list(free); rng.shuffle(order); order.sort(key=len,reverse=True)
        counts = {p:Counter() for p in parts}; assignment = {rows[i]['sample_id']:'test' for i in locked_ids}
        for group in order:
            added = Counter(rows[i]['label'] for i in group)
            def delta(part):
                return sum(((counts[part][label]+added[label]-targets[part][label])**2
                    -(counts[part][label]-targets[part][label])**2)/max(targets[part][label],1) for label in (0,1))
            chosen = min(parts,key=lambda p:(delta(p),p))
            counts[chosen].update(added)
            for i in group: assignment[rows[i]['sample_id']]=chosen
        if any({r['label'] for r in rows if assignment[r['sample_id']]==p}!={0,1} for p in ('train','validation','test')): continue
        cost = sum((counts[p][label]-targets[p][label])**2/max(targets[p][label],1) for p in parts for label in (0,1))
        if best is None or cost<best[0]: best=(cost,assignment)
    if best is None: raise SplitError('cannot_make_three_disjoint_splits_with_both_classes; add independent groups')
    assignments = best[1]; assert_no_leakage(rows,assignments)
    summary = {p:{'count':sum(assignments[r['sample_id']]==p for r in rows),
        'classes':{str(label):sum(assignments[r['sample_id']]==p and r['label']==label for r in rows) for label in (0,1)}} for p in ('train','validation','test')}
    return {'mode':mode,'seed':seed,'assignments':assignments,'summary':summary,'connected_components':len(groups),
        'publisher_trainval_promoted_to_test':sum(r.get('source_partition')=='trainval' and assignments[r['sample_id']]=='test' for r in rows) if mode=='publisher' else 0,
        'ratios_are_targets':True,'fuzzy_duplicates_checked':False}
