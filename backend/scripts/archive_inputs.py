"""Bounded archive and static-text helpers. Never execute archived page scripts."""
from html.parser import HTMLParser
import math
import re
import stat
from pathlib import Path,PurePosixPath

def archive_member_parts(name,external_attr=0):
    if '\\' in name or ':' in name or '\0' in name:raise ValueError('unsafe_archive_path')
    parts=PurePosixPath(name).parts
    if not parts or name.startswith('/') or any(x in ('..','.') or x.rstrip(' .')!=x for x in parts):
        raise ValueError('unsafe_archive_path')
    if stat.S_ISLNK(external_attr>>16):raise ValueError('archive_symlink')
    for part in parts:
        if re.fullmatch(r'(?i:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])',part.split('.')[0]):
            raise ValueError('reserved_archive_path')
    return parts

def archive_destination(root,name,external_attr=0):
    parts=archive_member_parts(name,external_attr)
    target=(root/Path(*parts)).resolve()
    if not target.is_relative_to(root.resolve()):raise ValueError('archive_path_escape')
    return target

class StaticText(HTMLParser):
    """An approximation: no CSS cascade, layout engine or JavaScript execution."""
    def __init__(self,max_characters=200000):
        super().__init__(convert_charrefs=True);self.frames=[];self.parts=[];self.size=0
        self.max_characters=max_characters;self.truncated=False
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs);style=attrs.get('style','').replace(' ','').lower()
        hidden=(tag in {'script','style','head','template','noscript'} or 'hidden' in attrs or
                attrs.get('aria-hidden','').lower()=='true' or 'display:none' in style or 'visibility:hidden' in style)
        if tag not in {'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}:
            self.frames.append((tag,hidden))
        if tag in {'br','p','div','li','section','h1','h2','h3','td'}:self.add(' ')
    def handle_endtag(self,tag):
        for i in range(len(self.frames)-1,-1,-1):
            if self.frames[i][0]==tag:
                del self.frames[i:];break
        if tag in {'p','div','li','section','h1','h2','h3','td'}:self.add(' ')
    def add(self,value):
        available=self.max_characters-self.size
        if len(value)>available:self.truncated=True;value=value[:available]
        if value:self.parts.append(value);self.size+=len(value)
    def handle_data(self,value):
        if not any(hidden for _,hidden in self.frames):self.add(value)
    def text(self):return ' '.join(''.join(self.parts).split())

def static_text(markup,max_characters=200000):
    parser=StaticText(max_characters);parser.feed(markup);parser.close()
    return parser.text(),parser.truncated

def scheme_neutral_input(original_url):
    """Remove the archive's label-correlated scheme formatting for both classes.

    The current URL parser supplies HTTPS uniformly; it is not an observed TLS fact.
    Keep the original URL separately and exclude transport-derived training features.
    """
    value=original_url.strip()
    return re.sub(r'^https?://','',value,flags=re.I).removeprefix('//')

def archive_candidate_inputs(features):
    """Explicit numerical export: transport assumptions and source metadata excluded.

    An input export does not approve a source label or fix visual selection bias.
    """
    values={}
    def add(prefix,data):
        for key,value in data.items():
            if key.lower().startswith(('http','tls','ssl')) or key in {'usesHttps','schemeAssumed'}:continue
            if isinstance(value,dict):add(prefix+key+'_',value)
            elif value is None or type(value) in (bool,int,float):
                if isinstance(value,float) and not math.isfinite(value):raise ValueError('nonfinite_scalar')
                values[prefix+key]=int(value) if type(value)==bool else value
    add('url_',features['url']['data']['features'])
    add('text_',features['text']['data']['metrics'])
    add('html_',features['html']['data']['metrics'])
    embeddings={}
    for key in ('visual','text'):
        vector=features[key]['data']['embedding']['vector']
        if len(vector)!=384 or not all(type(x) in (int,float) and math.isfinite(x) for x in vector):
            raise ValueError('invalid_embedding')
        embeddings[key]=vector
    return {'scalar_features':values,'embeddings':embeddings,'transport_features_included':False}
