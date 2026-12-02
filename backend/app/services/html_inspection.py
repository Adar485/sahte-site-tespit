"""Bounded, offline inspection of rendered HTML; no scripts or URLs are executed.

The tag-only parent-index tree is for a future structural comparator. A hash is
an exact structural fingerprint, NOT a phishing score or a fuzzy similarity.
"""
import hashlib
import json
import re
import time
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from app.core.config import get_settings
from app.services.content_result import ContentInspection, read_artifact, reference_unavailable
from app.services.url_inspection import parse_url, InvalidUrl

MAX_NODES = 50_000
MAX_TREE_NODES = 5_000
MAX_DEPTH = 128
MAX_FORMS = 50
VOID = frozenset('area base br col embed hr img input link meta param source track wbr'.split())
VERSION = 'htmlparser-tags-parent-index-v1'

class LimitReached(Exception):
    pass

def site(url):
    try:
        parsed = parse_url(url)
        return parsed.registered_domain or parsed.hostname
    except (InvalidUrl, ValueError):
        return None

def target(raw, base):
    raw = raw.strip()
    try:
        resolved = urljoin(base, raw)
        parsed = urlsplit(resolved)
        if parsed.scheme not in {'http', 'https'} or not parsed.hostname or parsed.username is not None:
            return None, None
        return site(resolved), parsed.scheme
    except ValueError:
        return None, None

class Document(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.nodes = [['document', -1]]
        self.stack = [('document', 0)]
        self.tags = Counter()
        self.node_count = 0
        self.depth = 0
        self.limited = False
        self.tree_limited = False
        self.title_parts = []
        self.title_length = 0
        self.title_open = False
        self.language = None
        self.base_href = None
        self.forms = []
        self.form_ids = {}
        self.inputs = []
        self.links = []
        self.frames = []
        self.inline_scripts = self.external_scripts = self.hidden_inputs = self.passwords = 0
    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)
    def handle_starttag(self, tag, attrs):
        if self.node_count >= MAX_NODES or len(self.stack) >= MAX_DEPTH:
            self.limited = True
            raise LimitReached()
        self.tags[tag] += 1
        self.node_count += 1
        # Bound retained attributes; never store input values, names, tokens or query strings.
        wanted = {'id','form','type','action','method','href','src','lang'}
        attr = {key: (value or '')[:4096] for key,value in attrs if key in wanted}
        index = self.node_count
        if index < MAX_TREE_NODES:
            self.nodes.append([tag,self.stack[-1][1]])
        else:
            self.tree_limited = True
        self.depth = max(self.depth,len(self.stack))
        if tag == 'html' and self.language is None:
            lang=attr.get('lang','')[:35]
            self.language=lang.lower() if re.fullmatch(r'[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*',lang) else None
        if tag == 'title':
            self.title_open = True
        if tag == 'base' and self.base_href is None and attr.get('href'):
            self.base_href = attr['href']
        if tag == 'form':
            self.forms.append({'index':index,'id':attr.get('id'), 'action':attr.get('action',''),
                               'method':attr.get('method','get').lower(), 'passwordFields':0})
            if attr.get('id') and attr['id'] not in self.form_ids:
                self.form_ids[attr['id']]=self.forms[-1]
        if tag == 'input':
            kind=attr.get('type','text').lower()
            self.passwords += kind == 'password'
            self.hidden_inputs += kind == 'hidden'
            if kind == 'password':
                form = next((node for node in reversed(self.stack) if node[0]=='form'),None)
                self.inputs.append((attr.get('form'),form[1] if form else None))
        if tag == 'a': self.links.append(attr.get('href',''))
        if tag == 'iframe': self.frames.append(attr.get('src',''))
        if tag == 'script':
            if attr.get('src'): self.external_scripts += 1
            else: self.inline_scripts += 1
        if tag not in VOID:
            self.stack.append((tag,index))
    def handle_endtag(self, tag):
        if tag == 'title': self.title_open=False
        for index in range(len(self.stack)-1,0,-1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break
    def handle_data(self, data):
        if self.title_open and self.title_length < 300:
            fragment=data[:300-self.title_length]
            self.title_parts.append(fragment)
            self.title_length+=len(fragment)

def inspect_html(path: Path | None, page_url: str) -> ContentInspection:
    started=time.perf_counter()
    def result(status,summary,data=None,error=None,findings=None):
        return ContentInspection(status,summary,findings or [],data,error,int((time.perf_counter()-started)*1000))
    settings=get_settings()
    if not settings.HTML_ENABLED:
        return result('skipped','HTML analizi kapalı.',error='HTML/DOM analizi ayarlardan kapatılmış.')
    if path is None:
        return result('unavailable','HTML alınamadı.',error='Sayfa HTML dosyası alınamadığı için yapısal analiz yapılamadı.')
    try:
        markup=read_artifact(path,settings.CAPTURE_MAX_HTML_MB*1024*1024)
        if not markup.strip():
            return result('unavailable','HTML boş.',error='İncelenecek HTML içeriği bulunamadı.')
        document=Document()
        try: document.feed(markup); document.close()
        except LimitReached: pass
    except (OSError,UnicodeError,ValueError):
        return result('failed','HTML incelenemedi.',error='HTML dosyası okunamadı veya boyut sınırını aşıyor.')
    if not document.tags:
        return result('unavailable','HTML yapısı bulunamadı.',error='Dosyada incelenebilir HTML etiketi yok.')
    original_site=site(page_url)
    effective_base=page_url
    base_changed=False
    if document.base_href:
        base_site,scheme=target(document.base_href,page_url)
        if base_site:
            effective_base=urljoin(page_url,document.base_href)
            base_changed=bool(original_site and base_site != original_site)
    by_index={form['index']:form for form in document.forms}
    for explicit,ancestor in document.inputs:
        form=document.form_ids.get(explicit) if explicit is not None else by_index.get(ancestor)
        if form: form['passwordFields']+=1
    forms=[]
    external_forms=insecure_password_forms=get_password_forms=unknown_actions=0
    for form in document.forms:
        # Empty action submits to the document URL, even in the presence of <base>.
        action=form['action']
        dest,scheme=target(action,effective_base) if action.strip() else (site(page_url),urlsplit(page_url).scheme)
        external=None if not original_site or not dest else dest!=original_site
        external_forms+=external is True
        unknown_actions+=dest is None
        insecure_password_forms+=bool(form['passwordFields'] and scheme=='http')
        method=form['method'] if form['method'] in {'get','post','dialog'} else 'get'
        get_password_forms+=bool(form['passwordFields'] and method=='get')
        if len(forms)<MAX_FORMS:
            forms.append({'method':method,'actionSite':dest,'actionScheme':scheme,
                          'external':external,'passwordFields':form['passwordFields']})
    external_links=http_links=unknown_links=empty_links=script_links=0
    for href in document.links:
        value=href.strip()
        if not value or value.startswith('#'): empty_links+=1; continue
        if value.lower().startswith('javascript:'): script_links+=1; continue
        dest,scheme=target(value,effective_base)
        if not dest: unknown_links+=1; continue
        http_links+=1
        external_links+=bool(original_site and dest!=original_site)
    external_frames=sum(bool(dest and original_site and dest!=original_site)
                        for dest,_ in (target(src,effective_base) for src in document.frames if src.strip()))
    metrics={'nodeCount':sum(document.tags.values()),'maxDepth':document.depth,'formCount':len(document.forms),
             'passwordFieldCount':document.passwords,'hiddenInputCount':document.hidden_inputs,
             'externalFormCount':external_forms,'unknownFormActionCount':unknown_actions,
             'httpPasswordFormCount':insecure_password_forms,'getPasswordFormCount':get_password_forms,
             'linkCount':len(document.links),'httpLinkCount':http_links,'externalLinkCount':external_links,
             'externalLinkRatio':external_links/http_links if http_links and original_site else None,
             'emptyLinkCount':empty_links,'javascriptLinkCount':script_links,'otherLinkCount':unknown_links,
             'iframeCount':len(document.frames),'externalIframeCount':external_frames,
             'inlineScriptCount':document.inline_scripts,'externalScriptCount':document.external_scripts,
             'baseChangesSite':base_changed}
    signal_defs=[('Form sayısı','formCount',False),('Parola alanı','passwordFieldCount',False),
                 ('Başka alan adına gönderilen form','externalFormCount',external_forms>0),
                 ('HTTP ile parola gönderen form','httpPasswordFormCount',insecure_password_forms>0),
                 ('GET kullanan parola formu','getPasswordFormCount',get_password_forms>0),
                 ('Bağlantı sayısı','linkCount',False),('Dış bağlantı','externalLinkCount',False),
                 ('JavaScript bağlantısı','javascriptLinkCount',script_links>0),
                 ('Gizli girdi','hiddenInputCount',False),('Dış iframe','externalIframeCount',False),
                 ('DOM düğümü','nodeCount',False),('En büyük derinlik','maxDepth',False)]
    signals=[{'label':label,'value':str(metrics[key]),'flagged':flagged} for label,key,flagged in signal_defs]
    findings=[{'id':'html-observations','severity':'info','title':'HTML/DOM özellikleri çıkarıldı',
               'description':'Formlar, bağlantılar ve etiket yapısı incelendi. Bu gözlemler tek başına sahtecilik kararı vermez.'}]
    if insecure_password_forms or get_password_forms:
        findings.append({'id':'html-password-submission','severity':'medium','title':'Parola formunun gönderim yöntemi dikkat gerektiriyor',
                         'description':'Parola alanı bulunan en az bir form HTTP adresine veya GET yöntemiyle gönderim tanımlıyor. JavaScript ile değiştirilen gönderimler bu statik incelemede doğrulanmaz.'})
    if document.limited or document.tree_limited:
        findings.append({'id':'html-limits','severity':'info','title':'Yapı incelemesine sınır uygulandı',
                         'description':'Büyük veya çok derin HTML sınırlandırıldı; saklanan DOM ağacı sayfanın tamamını temsil etmeyebilir.'})
    structure={'version':VERSION,'sha256':hashlib.sha256(json.dumps(document.nodes,separators=(',',':')).encode()).hexdigest(),
               'storedNodeCount':len(document.nodes)-1,'truncated':document.tree_limited or document.limited}
    data={'schemaVersion':'1.0','title':' '.join(''.join(document.title_parts).split()) or None,
          'declaredLanguage':document.language,'metrics':metrics,'signals':signals,'forms':forms,
          'formsTruncated':len(document.forms)>MAX_FORMS,'tagCounts':dict(document.tags),
          'structure':structure,'domTree':document.nodes,'inspectionTruncated':document.limited,
          'closestMatch':None,'reference':reference_unavailable()}
    return result('completed','HTML/DOM özellikleri çıkarıldı; referans karşılaştırması yapılmadı.',data,findings=findings)
