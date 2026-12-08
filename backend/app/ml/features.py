"""Fixed numerical contract shared by offline training and future inference.

Only module JSON is consumed: no file paths, markup, images, network or models.
Source labels, domains, brands and reference similarity never enter the vector.
"""
import hashlib
import json
import math
from dataclasses import dataclass

SCHEMA_VERSION = 'four-module-numeric-v1'
DIMENSIONS = 384
URL_FIELDS = ('normalizedUrlLength', 'hostnameLength', 'registeredDomainLength',
    'subdomainCount', 'hostnameDigitRatio', 'hostnameHyphenCount', 'pathDepth',
    'queryParameterCount', 'hasExplicitPort', 'isIpAddress', 'hasPercentEncoding', 'hasIdn')
TEXT_FIELDS = ('characterCount', 'wordCount', 'exclamationCount', 'digitCount',
    'uppercaseRatio', 'phraseCounts.urgency', 'phraseCounts.credentials',
    'phraseCounts.payment', 'phraseCounts.reward')
HTML_FIELDS = ('nodeCount', 'maxDepth', 'formCount', 'passwordFieldCount',
    'hiddenInputCount', 'externalFormCount', 'unknownFormActionCount',
    'getPasswordFormCount', 'linkCount', 'externalLinkCount', 'externalLinkRatio',
    'emptyLinkCount', 'javascriptLinkCount', 'otherLinkCount', 'iframeCount',
    'externalIframeCount', 'inlineScriptCount', 'externalScriptCount', 'baseChangesSite')
MODEL_CONTRACTS = {
    'visual': {
        'modelId': 'facebook/dinov2-small',
        'modelRevision': 'ed25f3a31f01632728cabb09d1542f84ab7b0056',
        'preprocessingVersion': 'rgb-letterbox224-white-imagenet-cls-l2-v1',
        'weightsSha256': 'ae1e99fcefd534ed978cdeb8326f08030c96e28b7a81ffcbc98a857c84d14be1'},
    'text': {
        'modelId': 'sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2',
        'modelRevision': 'e8f8c211226b894fcb81acc59f3b34ba3efd5f42',
        'preprocessingVersion': 'nfkc-space-128tok-16chunks-tokenweighted-mean-l2-v1',
        'weightsSha256': 'eaa086f0ffee582aeb45b36e34cdd1fe2d6de2bef61f8a559a1bbc9bd955917b'},
}
MODULES = ('url', 'visual', 'text', 'html')

def feature_names():
    return (tuple('url_'+x for x in URL_FIELDS) + tuple('text_'+x.replace('.', '_') for x in TEXT_FIELDS)
        + tuple('html_'+x for x in HTML_FIELDS)
        + tuple(f'{m}_embedding_{i:03d}' for m in ('visual', 'text') for i in range(DIMENSIONS))
        + tuple(m+'_available' for m in MODULES))

def schema_manifest():
    return {'version': SCHEMA_VERSION, 'feature_names': list(feature_names()),
        'model_contracts': MODEL_CONTRACTS, 'missing_value': 'JSON null / XGBoost NaN',
        'transport_features_included': False, 'reference_scores_included': False,
        'partial_policy': 'URL required; strict complete rows by default; explicit partial mode otherwise'}

def schema_hash():
    return hashlib.sha256(json.dumps(schema_manifest(), sort_keys=True, separators=(',', ':')).encode()).hexdigest()

class FeatureError(ValueError):
    pass

@dataclass(frozen=True)
class FeatureVector:
    values: tuple
    unavailable: tuple

    def as_record(self):
        return {'schema_version': SCHEMA_VERSION, 'schema_sha256': schema_hash(),
                'values': list(self.values), 'unavailable_modules': list(self.unavailable)}

def number(value, name):
    if value is None: return None
    if type(value) not in (int, float, bool): raise FeatureError('non_numeric:'+name)
    try:
        finite = math.isfinite(value) and abs(value) <= 3.4028234663852886e38
    except OverflowError:
        finite = False
    if not finite: raise FeatureError('non_finite_or_float32_overflow:'+name)
    return float(value)

def embedding(data, module):
    value = data.get('embedding')
    if value is None: return None
    if not isinstance(value, dict): raise FeatureError('invalid_embedding:'+module)
    if any(value.get(k) != v for k, v in MODEL_CONTRACTS[module].items()):
        raise FeatureError('model_contract_mismatch:'+module)
    vector = value.get('vector')
    if (value.get('dimensions') != DIMENSIONS or value.get('normalized') is not True
            or not isinstance(vector, list) or len(vector) != DIMENSIONS):
        raise FeatureError('embedding_shape:'+module)
    if any(type(v) not in (float, int) or not math.isfinite(v) for v in vector):
        raise FeatureError('embedding_non_finite:'+module)
    if abs(math.sqrt(math.fsum(v*v for v in vector))-1) > 1e-4:
        raise FeatureError('embedding_not_normalized:'+module)
    return tuple(float(v) for v in vector)

def build_features(modules, *, allow_partial=False):
    if not isinstance(modules, dict): raise FeatureError('modules_must_be_object')
    data = {}; vectors = {}; unavailable = []
    for name in MODULES:
        item = modules.get(name)
        if item is not None and not isinstance(item, dict): raise FeatureError('invalid_module:'+name)
        payload = (item or {}).get('data')
        ready = bool(item and item.get('status') == 'completed' and isinstance(payload, dict))
        if ready and name in MODEL_CONTRACTS:
            vectors[name] = embedding(payload, name)
            ready = vectors[name] is not None
        if ready:
            data[name] = payload
        else:
            unavailable.append(name); data[name] = None
    if 'url' in unavailable: raise FeatureError('url_required')
    if unavailable and not allow_partial: raise FeatureError('incomplete_modules:'+','.join(unavailable))
    values = []
    for module, container, fields in (('url', 'features', URL_FIELDS), ('text', 'metrics', TEXT_FIELDS), ('html', 'metrics', HTML_FIELDS)):
        metrics = (data[module] or {}).get(container)
        if data[module] is not None and not isinstance(metrics, dict):
            raise FeatureError('missing_metrics:'+module)
        for field in fields:
            if data[module] is None:
                values.append(None); continue
            value = metrics
            for part in field.split('.'):
                if not isinstance(value, dict) or part not in value:
                    raise FeatureError('missing_field:'+module+'.'+field)
                value = value[part]
            values.append(number(value, module+'.'+field))
    for module in ('visual', 'text'):
        values.extend(vectors[module] if data[module] is not None else [None]*DIMENSIONS)
    values.extend(float(name not in unavailable) for name in MODULES)
    return FeatureVector(tuple(values), tuple(unavailable))
