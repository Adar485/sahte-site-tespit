"""Dataset provenance, labels, deterministic selection and resume behavior."""
import csv,gzip,json
from scripts.collect_dataset import prepare,selected_records,quality,report,collect_one,write_json

def test_prepare_preserves_label_uncertainty_and_selects_unique_sites(tmp_path,capsys):
    source=tmp_path/'sources';source.mkdir()
    with gzip.open(source/'crux_turkey_202610.csv.gz','wt',encoding='utf-8',newline='') as stream:
        writer=csv.writer(stream);writer.writerow(['origin','rank'])
        writer.writerows([['http://a.com',1000],['https://www.a.com',1000],['https://a.com',1000],
                          ['https://b.com',5000],['https://c.com',10000]])
    records=[{'url':'https://phish-a.com/','phish_id':1,'verified':'yes','online':'yes','verification_time':'2026-12-02','submission_time':'2026-12-01'},
             {'url':'https://phish-b.com/','phish_id':2,'verified':'yes','online':'yes','verification_time':'2026-12-02','submission_time':'2026-12-01'}]
    with gzip.open(source/'phishtank_online_valid.json.gz','wt',encoding='utf-8') as stream:json.dump(records,stream)
    prepare(tmp_path,2,2)
    selected=selected_records(tmp_path)
    assert len(selected)==4 and len({item['sample_id'] for item in selected})==4
    country=[item for item in selected if item['kind']=='country_candidate']
    assert {item['url'] for item in country}=={'https://a.com/','https://b.com/'}
    assert all(item['label'] is None and item['label_status']=='unreviewed_popular_candidate' for item in country)
    assert all(item['label']==1 for item in selected if item['kind']=='phishing')
    assert json.loads((tmp_path/'dataset_manifest.json').read_text())['exact_traffic_top2000'] is False
    assert len((tmp_path/'url_features.jsonl').read_text().splitlines())==4
    before=(tmp_path/'samples.jsonl').read_bytes();prepare(tmp_path,2,2)
    assert (tmp_path/'samples.jsonl').read_bytes()==before
    assert report(tmp_path)['unstarted']==4

def test_quality_never_automatically_approves_training_labels():
    feature={key:{'status':'completed','data':{}} for key in ('url','visual','text','html')}
    for key in ('visual','text'):feature[key]['data']['embedding']={'vector':[1]+[0]*383}
    result={'capture':{'consistent':True,'httpStatus':200,'textLength':10,'signals':{}}}
    record={'label_status':'unreviewed_popular_candidate','label':None}
    flags=quality(record,result,feature,dict.fromkeys(('screenshot','html','text'),{}))
    assert flags['capture_complete_for_review'] is True
    assert flags['automatically_approved_training_sample'] is False and flags['label_review_required'] is True
    feature['text']['data']['embedding']['vector']=[0]*384
    flags=quality(record,result,feature,dict.fromkeys(('screenshot','html','text'),{}))
    assert flags['capture_complete_for_review'] is False and 'text_embedding_not_normalized' in flags['review_reasons']

def test_archived_sample_is_resumed_without_api_requests(tmp_path,monkeypatch):
    item={'sample_id':'a'*64,'kind':'phishing'}
    state={'state':'archived','analysis_id':'already-exported'}
    write_json(tmp_path/'samples'/item['sample_id']/'state.json',state)
    monkeypatch.setattr('scripts.collect_dataset.httpx.Client',lambda **_:(_ for _ in ()).throw(AssertionError('No API request expected')))
    assert collect_one(tmp_path,item,'http://127.0.0.1:8000')==state

def test_navigation_error_is_incomplete_even_with_all_artifacts():
    features={key:{'status':'completed','data':{}} for key in ('url','visual','text','html')}
    for key in ('visual','text'):features[key]['data']['embedding']={'vector':[1]+[0]*383}
    result={'capture':{'consistent':True,'httpStatus':200,'textLength':30,'signals':{},'error':{'code':'timeout'}}}
    flags=quality({'label_status':'unreviewed_popular_candidate'},result,features,dict.fromkeys(('screenshot','html','text'),{}))
    assert flags['capture_complete_for_review'] is False
    assert 'capture_error' in flags['review_reasons']
