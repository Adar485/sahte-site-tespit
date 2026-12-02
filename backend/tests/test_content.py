"""Offline text/DOM unit and capture-persistence integration checks."""
import json
import socket
import pytest
from app.models import Analysis, AnalysisModule
from app.db.base import utcnow
from app.services import analyses, text_inspection as text, html_inspection as html
from app.services.capture.browser import CaptureOutcome
from app.services.capture.manager import CaptureManager, new_capture
from app.services.capture.storage import ArtifactStore

@pytest.fixture(autouse=True)
def enabled(monkeypatch):
    monkeypatch.setattr(text.get_settings(),'TEXT_ENABLED',True)
    monkeypatch.setattr(text.get_settings(),'HTML_ENABLED',True)

def artifact(tmp_path,name,content):
    path=tmp_path/name;path.write_text(content,encoding='utf-8');return path

def fake_embedding():
    return {'modelId':text.MODEL_ID,'modelRevision':text.REVISION,'dimensions':384,'vector':[1.0]+[0.0]*383,
            'normalized':True,'chunkCount':1,'processedTokenCount':10,'truncated':False,'preprocessingVersion':text.PREPROCESSING}

@pytest.fixture
def encoder(monkeypatch):
    class Encoder:
        def extract(self,value):
            assert value == text.clean_text(value)
            return fake_embedding()
    monkeypatch.setattr(text,'_extractor',lambda _:Encoder())

def test_turkish_text_features_and_phrase_boundaries(tmp_path,encoder):
    path=artifact(tmp_path,'text.txt','  ACİL! Şifrenizi değil, ŞİFRE ve ödeme bilgisi.\nHediye! passwordless freezer  ')
    result=text.inspect_text(path,'tr-TR');data=result.data
    assert result.status=='completed'
    assert data['language']=='tr-TR' and data['languageSource']=='html_lang'
    assert data['metrics']['exclamationCount']==2
    phrases={item['phrase'] for item in data['keyPhrases']}
    assert {'acil','sifre','odeme','hediye'} <= phrases
    assert 'password' not in phrases and 'free gift' not in phrases
    assert data['embedding']['dimensions']==384 and data['closestMatch'] is None
    assert data['reference']['reason']=='not_configured' and '\n' not in data['excerpt']

def test_text_statistics_and_unknown_language(tmp_path,encoder):
    data=text.inspect_text(artifact(tmp_path,'t.txt','Merhaba dünya 123!')).data
    assert data['wordCount']==3 and data['metrics']['digitCount']==3
    assert data['languageSource']=='unavailable' and data['language']=='Belirlenemedi'

def test_text_cleaning_preserves_unicode():
    assert text.clean_text('ＡＢＣ\t İstanbul\n你好\u200b !')=='ABC İstanbul 你好 !'
    assert text.fold('ŞİFRE ÖDEME ı')=='sifre odeme i'

@pytest.mark.parametrize('value',['','   \n\t','\u200b'])
def test_blank_text_does_not_load_model(tmp_path,monkeypatch,value):
    monkeypatch.setattr(text,'_extractor',lambda _:pytest.fail('model must not load'))
    assert text.inspect_text(artifact(tmp_path,'t.txt',value)).status=='unavailable'

def test_missing_and_corrupt_artifacts(tmp_path):
    assert text.inspect_text(None).status=='unavailable'
    assert html.inspect_html(None,'https://example.com/').status=='unavailable'
    path=tmp_path/'bad.txt';path.write_bytes(b'\xff')
    assert text.inspect_text(path).status=='failed' and html.inspect_html(path,'https://example.com/').status=='failed'
    assert html.inspect_html(artifact(tmp_path,'p.html','hello'),'https://example.com/').status=='unavailable'

@pytest.mark.parametrize('code',['model_unavailable','dependencies_missing','inference_failed'])
def test_model_failure_keeps_statistics(tmp_path,monkeypatch,code):
    class Broken:
        def extract(self,_): raise text.TextModelError(code)
    monkeypatch.setattr(text,'_extractor',lambda _:Broken())
    result=text.inspect_text(artifact(tmp_path,'t.txt','Lütfen hesabınızın şifresini doğrulayın.'))
    assert result.status=='completed' and result.data['wordCount']>0
    assert result.data['embedding'] is None and result.data['embeddingStatus']=='unavailable'
    assert result.data['embeddingError']

def test_disabled_modules_do_not_read_files(monkeypatch):
    monkeypatch.setattr(text.get_settings(),'TEXT_ENABLED',False)
    monkeypatch.setattr(html.get_settings(),'HTML_ENABLED',False)
    assert text.inspect_text(None).status=='skipped' and html.inspect_html(None,'').status=='skipped'

def test_html_forms_links_language_and_no_attribute_secrets(tmp_path,monkeypatch):
    monkeypatch.setattr(socket,'getaddrinfo',lambda *a,**k:pytest.fail('no DNS permitted'))
    value="""<html lang="tr"><head><title>Test &amp; Başlık</title></head><body>
      <form id="login" action="http://evil.test/submit?token=SECRET" method="get">
      <input type="password" value="SECRET"><input type="hidden" value="SECRET"></form>
      <a href="/about">A</a><a href="https://other.test/">B</a><a href="#x">C</a>
      <a href="javascript:alert(1)">D</a><iframe src="https://other.test/"></iframe>
      <script>const x='<form action="https://hidden.test">';</script></body></html>"""
    result=html.inspect_html(artifact(tmp_path,'p.html',value),'https://example.com/login')
    assert result.status=='completed'
    data=result.data;metrics=data['metrics']
    assert data['title']=='Test & Başlık' and data['declaredLanguage']=='tr'
    assert metrics['formCount']==metrics['passwordFieldCount']==metrics['hiddenInputCount']==1
    assert metrics['externalFormCount']==metrics['httpPasswordFormCount']==metrics['getPasswordFormCount']==1
    assert metrics['httpLinkCount']==2 and metrics['externalLinkRatio']==0.5
    assert metrics['javascriptLinkCount']==metrics['externalIframeCount']==1
    assert 'SECRET' not in json.dumps(data) and 'submit?' not in json.dumps(data)
    assert data['reference']['reason']=='not_configured' and data['closestMatch'] is None
    for index,(tag,parent) in enumerate(data['domTree'][1:],1): assert 0<=parent<index

def test_base_url_and_explicit_form_owner(tmp_path):
    markup='<html><base href="https://cdn.other.test/root/"><form id="f" action="submit"></form><input type="password" form="f"><form action=""><input type="password"></form></html>'
    data=html.inspect_html(artifact(tmp_path,'p.html',markup),'https://example.com/page').data
    assert data['metrics']['baseChangesSite'] is True
    assert data['forms'][0]['actionSite']=='cdn.other.test' and data['forms'][0]['passwordFields']==1
    assert data['forms'][1]['actionSite']=='example.com' and data['forms'][1]['external'] is False

def test_same_registered_domain_is_not_external(tmp_path):
    markup='<form action="https://auth.example.co.uk/login"></form><a href="https://shop.example.co.uk/">x</a>'
    metrics=html.inspect_html(artifact(tmp_path,'p.html',markup),'https://www.example.co.uk/').data['metrics']
    assert metrics['externalFormCount']==metrics['externalLinkCount']==0

def test_structure_ignores_attributes_but_keeps_order(tmp_path):
    first=html.inspect_html(artifact(tmp_path,'a.html','<main id="a"><p>A</p><input value="secret"></main>'),'https://example.com/').data
    second=html.inspect_html(artifact(tmp_path,'b.html','<main id="b"><p>B</p><input value="different"></main>'),'https://example.com/').data
    changed=html.inspect_html(artifact(tmp_path,'c.html','<main><input><p>B</p></main>'),'https://example.com/').data
    assert first['structure']['sha256']==second['structure']['sha256']
    assert first['structure']['sha256']!=changed['structure']['sha256']

def test_html_depth_and_tree_limits(tmp_path):
    deep=html.inspect_html(artifact(tmp_path,'deep.html','<div>'*150+'x'+'</div>'*150),'https://example.com/').data
    assert deep['inspectionTruncated'] is True
    large=html.inspect_html(artifact(tmp_path,'large.html','<p>x</p>'*6000),'https://example.com/').data
    assert large['structure']['truncated'] is True and len(large['domTree'])==html.MAX_TREE_NODES
    assert large['metrics']['nodeCount']==6000

def prepare(sessions,store):
    with sessions() as db:
        row=Analysis(submitted_url='https://example.com/',status='running',created_at=utcnow(),analysis_mode='url_only')
        row.modules=[AnalysisModule(module=name,status='completed' if name=='url' else 'skipped',findings=[]) for name in ('url','visual','text','html')]
        row.capture=new_capture('https://example.com/');row.capture.status='running';row.capture.started_at=utcnow()
        db.add(row);db.commit();ids=(row.id,row.capture.id)
    directory=store.staging(ids[1])
    (directory/'page.html').write_text('<html lang="tr"><title>Test</title><form><input type="password"></form></html>',encoding='utf-8')
    (directory/'visible_text.txt').write_text('Acil ödeme ve şifre doğrulama.',encoding='utf-8')
    return ids

def test_capture_content_database_api_history(client,session_factory,tmp_path,monkeypatch,encoder):
    store=ArtifactStore(tmp_path,10_000_000);monkeypatch.setattr(analyses,'artifact_store',lambda:store)
    ids=prepare(session_factory,store)
    manager=CaptureManager(session_factory,store,html_inspector=html.inspect_html,text_inspector=text.inspect_text)
    manager._record(ids[1],ids[0],CaptureOutcome(status='partial',files={'page.html','visible_text.txt'},final_url='https://example.com/'),10)
    with session_factory() as db:
        saved=db.get(Analysis,ids[0]);modules={m.module:m for m in saved.modules}
        assert modules['text'].status==modules['html'].status=='completed'
        assert len(modules['text'].features['embedding']['vector'])==384 and modules['html'].features['domTree']
        assert saved.status=='partial' and saved.risk_level is saved.risk_score is saved.model_version is None
    result=client.get(f'/api/result/{ids[0]}').json()['result']
    assert result['modules']['text']['data']['language']=='tr'
    assert 'vector' not in result['modules']['text']['data']['embedding'] and 'domTree' not in result['modules']['html']['data']
    assert result['risk'] is None and client.get('/api/history').json()['items'][0]['id']==ids[0]
    assert client.delete(f'/api/analyses/{ids[0]}').status_code==204 and not (store.root/ids[0]).exists()

def test_worker_failure_isolated_from_other_module(session_factory,tmp_path,encoder):
    store=ArtifactStore(tmp_path,10_000_000);ids=prepare(session_factory,store)
    def broken(*args): raise RuntimeError('INTERNAL_SECRET')
    manager=CaptureManager(session_factory,store,html_inspector=broken,text_inspector=text.inspect_text)
    manager._record(ids[1],ids[0],CaptureOutcome(status='completed',files={'page.html','visible_text.txt'}),10)
    with session_factory() as db:
        saved=db.get(Analysis,ids[0]);modules={m.module:m for m in saved.modules}
        assert modules['html'].status=='failed' and modules['text'].status=='completed'
        assert 'INTERNAL_SECRET' not in modules['html'].error_message and saved.capture.has_html

def test_missing_artifacts_close_modules(session_factory,tmp_path):
    store=ArtifactStore(tmp_path,10_000_000);ids=prepare(session_factory,store)
    manager=CaptureManager(session_factory,store,html_inspector=html.inspect_html,text_inspector=text.inspect_text)
    manager._record(ids[1],ids[0],CaptureOutcome(error_code='timeout'),10)
    with session_factory() as db:
        statuses={m.module:m.status for m in db.get(Analysis,ids[0]).modules}
        assert statuses['html']==statuses['text']=='unavailable'
