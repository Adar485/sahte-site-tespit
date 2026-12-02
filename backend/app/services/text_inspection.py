"""Offline multilingual text features and MiniLM embeddings.

No request-time downloads. Limits, pooling policy and model revision are stored
with each embedding. Language is declared HTML metadata, never an invented prediction.
"""
import hashlib
import math
import re
import threading
import time
import unicodedata
from functools import lru_cache
from pathlib import Path

from app.core.config import BACKEND_DIR, get_settings
from app.services.content_result import ContentInspection, read_artifact, reference_unavailable

MODEL_ID='sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'
REVISION='e8f8c211226b894fcb81acc59f3b34ba3efd5f42'
DIMENSIONS=384
PREPROCESSING='nfkc-space-128tok-16chunks-tokenweighted-mean-l2-v1'
FILE_CHECKS={
 'config.json':('git-sha1','c06d5b49495f044e6380e68a60538be17a6bd5d1',645),
 'tokenizer_config.json':('git-sha1','3c1b565ae10a15a1d0c31096f834af2fd9359e91',526),
 'special_tokens_map.json':('git-sha1','2ea7ad0e45a9d1d1591782ba7e29a703d0758831',239),
 'sentence_bert_config.json':('git-sha1','5fd10429389515d3e5cccdeda08cae5fea1ae82e',53),
 '1_Pooling/config.json':('git-sha1','d1514c3162bbe87b343f565fadc62e6c06f04f03',190),
 'tokenizer.json':('sha256','2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8',9081518),
 'model.safetensors':('sha256','eaa086f0ffee582aeb45b36e34cdd1fe2d6de2bef61f8a559a1bbc9bd955917b',470641600),
}
WORDS=re.compile(r"[^\W_]+(?:['’][^\W_]+)*",re.UNICODE)
PHRASES={
 'urgency':('hemen','acil','son sans','hesabiniz kapatilacak','urgent','act now','account suspended'),
 'credentials':('sifre','parola','dogrulama kodu','kimlik numarasi','password','verify your account','verification code'),
 'payment':('kredi karti','kart bilgileri','odeme','credit card','payment','bank account'),
 'reward':('odul','hediye','kazandiniz','ucretsiz','prize','you won','free gift'),
}
ERRORS={
 'dependencies_missing':'Metin modeli paketleri eksik; requirements-content.txt paketlerini yükleyin.',
 'model_unavailable':'Yerel MiniLM model dosyaları eksik veya doğrulanamadı.',
 'inference_failed':'Anlamsal metin vektörü çıkarılamadı. Diğer metin özellikleri korunmuştur.',
}
class TextModelError(Exception):
    def __init__(self,code): self.code=code; super().__init__(code)

def clean_text(value):
    value=unicodedata.normalize('NFKC',value)
    value=''.join(c for c in value if c.isspace() or unicodedata.category(c) not in {'Cc','Cf'})
    return ' '.join(value.split())

def fold(value):
    return ''.join(c for c in unicodedata.normalize('NFKD',value.casefold().replace('ı','i'))
                   if not unicodedata.combining(c))

class MiniLMExtractor:
    def __init__(self,folder):
        self.folder=Path(folder).resolve()
        self.lock=threading.Lock()
        self.model=self.tokenizer=self.torch=None
    def _load(self):
        if self.model is not None: return
        try:
            for name,(kind,expected,size) in FILE_CHECKS.items():
                path=self.folder/name
                if path.stat().st_size!=size: raise TextModelError('model_unavailable')
                digest=hashlib.sha256() if kind=='sha256' else hashlib.sha1(f'blob {size}\0'.encode())
                with path.open('rb') as stream:
                    for chunk in iter(lambda:stream.read(1024*1024),b''): digest.update(chunk)
                if digest.hexdigest()!=expected: raise TextModelError('model_unavailable')
        except OSError as error: raise TextModelError('model_unavailable') from error
        try:
            import torch
            from transformers import AutoModel, AutoTokenizer
        except ImportError as error: raise TextModelError('dependencies_missing') from error
        try:
            tokenizer=AutoTokenizer.from_pretrained(str(self.folder),local_files_only=True,trust_remote_code=False,use_fast=True)
            model=AutoModel.from_pretrained(str(self.folder),local_files_only=True,trust_remote_code=False,use_safetensors=True).to('cpu').eval()
            if model.config.hidden_size!=DIMENSIONS: raise ValueError('dimensions')
        except Exception as error: raise TextModelError('model_unavailable') from error
        self.torch,self.tokenizer,self.model=torch,tokenizer,model
    def extract(self,text):
        with self.lock:
            self._load()
            # Bounded prefix and at most 16 windows; explicitly record partial coverage.
            prefix=text[:50_000]
            tokens=self.tokenizer(prefix,add_special_tokens=False,truncation=False,verbose=False)['input_ids']
            budget=126*16
            selected=tokens[:budget]
            if not selected: raise TextModelError('inference_failed')
            chunks=[selected[i:i+126] for i in range(0,len(selected),126)]
            pooled_sum=None
            total=0
            with self.torch.inference_mode():
                for chunk in chunks:
                    ids=self.tokenizer.build_inputs_with_special_tokens(chunk)
                    values=self.torch.tensor([ids],dtype=self.torch.long)
                    mask=self.torch.ones_like(values)
                    outputs=self.model(input_ids=values,attention_mask=mask).last_hidden_state[0]
                    # Mean pooling includes CLS/SEP, matching the model card per window.
                    summed=outputs.float().sum(dim=0)
                    pooled_sum=summed if pooled_sum is None else pooled_sum+summed
                    total+=len(ids)
                vector=(pooled_sum/total).cpu().tolist()
            norm=math.sqrt(math.fsum(v*v for v in vector))
            if len(vector)!=DIMENSIONS or not math.isfinite(norm) or norm<=1e-12 or not all(math.isfinite(v) for v in vector):
                raise TextModelError('inference_failed')
            return {'schemaVersion':'1.0','modelId':MODEL_ID,'modelRevision':REVISION,
                    'weightsSha256':FILE_CHECKS['model.safetensors'][1],'dimensions':DIMENSIONS,
                    'preprocessingVersion':PREPROCESSING,'normalized':True,'vector':[v/norm for v in vector],
                    'chunkCount':len(chunks),'processedTokenCount':len(selected),
                    'tokenCountInPrefix':len(tokens),'truncated':len(text)>len(prefix) or len(tokens)>budget}

@lru_cache(maxsize=1)
def _extractor(folder): return MiniLMExtractor(folder)

def inspect_text(path: Path | None, declared_language: str | None=None) -> ContentInspection:
    start=time.perf_counter()
    def result(status,summary,data=None,error=None,findings=None):
        return ContentInspection(status,summary,findings or [],data,error,int((time.perf_counter()-start)*1000))
    settings=get_settings()
    if not settings.TEXT_ENABLED:
        return result('skipped','Metin analizi kapalı.',error='Metin analizi ayarlardan kapatılmış.')
    if path is None:
        return result('unavailable','Metin alınamadı.',error='Sayfanın görünür metin dosyası alınamadı.')
    try:
        raw=read_artifact(path,settings.CAPTURE_MAX_TEXT_CHARS*4)
        if len(raw)>settings.CAPTURE_MAX_TEXT_CHARS: raise ValueError("text_size_limit")
        text=clean_text(raw)
    except (OSError,UnicodeError,ValueError):
        return result('failed','Metin okunamadı.',error='Metin dosyası okunamadı veya boyut sınırını aşıyor.')
    if not text:
        return result('unavailable','Görünür metin boş.',error='İncelenebilecek görünür metin bulunamadı.')
    phrases=[]
    folded=fold(text)
    counts={}
    for category,terms in PHRASES.items():
        counts[category]=0
        for term in terms:
            hits=len(re.findall(r'(?<!\w)'+re.escape(term)+r'(?!\w)',folded))
            if hits:
                phrases.append({'phrase':term,'category':category,'count':hits})
                counts[category]+=hits
    letters=[c for c in text if c.isalpha()]
    metrics={'characterCount':len(text),'wordCount':len(WORDS.findall(text)),
             'exclamationCount':text.count('!'),'digitCount':sum(c.isdigit() for c in text),
             'uppercaseRatio':sum(c.isupper() for c in letters)/len(letters) if letters else None,
             'phraseCounts':counts}
    embedding=None
    embedding_error=None
    folder=Path(settings.TEXT_MODEL_DIR)
    folder=folder if folder.is_absolute() else BACKEND_DIR/folder
    try: embedding=_extractor(str(folder.resolve())).extract(text)
    except TextModelError as error: embedding_error=ERRORS[error.code]
    except Exception: embedding_error=ERRORS['inference_failed']
    findings=[{'id':'text-features','severity':'info','title':'Metin özellikleri çıkarıldı',
               'description':'Görünür metin temizlendi ve sayısal özellikleri çıkarıldı. Sözcükler veya ifadeler tek başına sahtecilik göstergesi değildir.'}]
    if any(counts.values()):
        findings.append({'id':'text-phrases','severity':'info','title':'İncelenmesi gereken ifadeler bulundu',
                         'description':'Aciliyet, giriş bilgisi, ödeme veya ödül ifadeleri işaretlendi. Güvenilir sitelerde de bu ifadeler bulunabilir.'})
    if embedding_error:
        findings.append({'id':'text-embedding-unavailable','severity':'info','title':'Anlamsal vektör çıkarılamadı','description':embedding_error})
    if embedding and embedding['truncated']:
        findings.append({'id':'text-truncated','severity':'info','title':'Uzun metnin bir bölümü modellendi',
                         'description':'Kaynak sınırı nedeniyle ilk 16 token penceresi kullanıldı; istatistikler kaydedilen metnin tamamına aittir.'})
    data={'schemaVersion':'1.0','language':declared_language or 'Belirlenemedi','languageSource':'html_lang' if declared_language else 'unavailable',
          'wordCount':metrics['wordCount'],'excerpt':text[:1500],'keyPhrases':phrases,'metrics':metrics,
          'cleaningVersion':'nfkc-controls-whitespace-v1','sourceSha256':hashlib.sha256(raw.encode()).hexdigest(),
          'embedding':embedding,'embeddingStatus':'completed' if embedding else 'unavailable','embeddingError':embedding_error,
          'closestMatch':None,'reference':reference_unavailable()}
    return result('completed','Metin özellikleri ve anlamsal vektör çıkarıldı; referans karşılaştırması yapılmadı.' if embedding else
                  'Metin özellikleri çıkarıldı; anlamsal vektör kullanılamıyor.',data,findings=findings)
