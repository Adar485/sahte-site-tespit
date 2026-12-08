"""Synthetic numeric fixtures only: no dataset artifacts, captures or real models."""
import copy
import json
import math
import tempfile
import unittest
import subprocess
import sys
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch
from app.ml.features import (build_features, feature_names, schema_hash, MODEL_CONTRACTS,
    URL_FIELDS, TEXT_FIELDS, HTML_FIELDS, FeatureError)
from app.ml.dataset import prepare, validate_prepared, payload_hash
from app.ml.splitting import split_rows, components, assert_no_leakage, SplitError
from app.ml.metrics import report,select_threshold
from app.ml.training import run_training

def modules(index=0):
    text={k:0 for k in TEXT_FIELDS if '.' not in k}
    text['phraseCounts']={k.split('.')[1]:0 for k in TEXT_FIELDS if '.' in k}
    def embed(name):return dict(MODEL_CONTRACTS[name],dimensions=384,normalized=True,vector=[1.]+[0.]*383)
    return {'url':{'status':'completed','data':{'features':dict({k:0 for k in URL_FIELDS},normalizedUrlLength=index+20)}},
        'text':{'status':'completed','data':{'metrics':text,'embedding':embed('text')}},
        'html':{'status':'completed','data':{'metrics':{k:0 for k in HTML_FIELDS}}},
        'visual':{'status':'completed','data':{'embedding':embed('visual')}}}

def samples(count=80):
    return [{'sample_id':f's{i:03d}','label':i%2,'training_approved':True,'content_review':'approved',
        'label_evidence':'synthetic test fixture, not a real site label','capture_profile':'synthetic-1280x960-static-v1',
        'source_partition':'test' if i>=count-12 else 'trainval','technical_issues':[],
        'group':{'registered_domain':f'site{i}.test','normalized_url':f'https://site{i}.test/'},
        'modules':modules(i)} for i in range(count)]

def split_fixture(count=80):
    return [{k:v for k,v in dict(s,values=[float(i)]).items() if k!='modules'} for i,s in enumerate(samples(count))]

class FeatureTests(unittest.TestCase):
    def test_schema_is_stable_and_excludes_source_shortcuts(self):
        original=modules(); changed=copy.deepcopy(original)
        changed['url']['data'].update(brand='Secret',source_label=1,closestMatch={'score':1})
        changed['url']['data']['features']['usesHttps']=True
        changed['html']['data']['metrics']['httpLinkCount']=99
        self.assertEqual(build_features(original),build_features(changed))
        self.assertEqual(len(feature_names()),812);self.assertEqual(len(set(feature_names())),812)
        self.assertEqual(len(schema_hash()),64)
    def test_none_is_not_zero(self):
        value=modules();value['url']['data']['features']['subdomainCount']=None
        vector=build_features(value)
        self.assertIsNone(vector.values[feature_names().index('url_subdomainCount')])
        self.assertEqual(vector.values[feature_names().index('url_pathDepth')],0)
    def test_partial_requires_explicit_policy_and_mask(self):
        value=modules();value['visual']={'status':'failed','data':None}
        with self.assertRaisesRegex(FeatureError,'incomplete_modules'):build_features(value)
        result=build_features(value,allow_partial=True)
        self.assertEqual(result.values[-4:],(1.,0.,1.,1.))
        self.assertTrue(all(result.values[i] is None for i,name in enumerate(feature_names()) if name.startswith('visual_embedding_')))
    def test_url_mandatory_even_for_partial(self):
        value=modules();value.pop('url')
        with self.assertRaisesRegex(FeatureError,'url_required'):build_features(value,allow_partial=True)
    def test_broken_embeddings_are_rejected_not_silently_missing(self):
        for change in ({'modelRevision':'wrong'},{'vector':[0.]*384},{'vector':[float('nan')]+[0.]*383},{'dimensions':768}):
            value=modules();value['visual']['data']['embedding'].update(change)
            with self.subTest(change=list(change)),self.assertRaises(FeatureError):build_features(value,allow_partial=True)
    def test_missing_text_embedding_drops_whole_module(self):
        value=modules();value['text']['data']['embedding']=None
        result=build_features(value,allow_partial=True)
        self.assertEqual(result.values[-4:],(1.,1.,0.,1.))
        self.assertIsNone(result.values[feature_names().index('text_wordCount')])
    def test_non_numeric_and_missing_scalar_rejected(self):
        value=modules();value['url']['data']['features']['pathDepth']='4'
        with self.assertRaises(FeatureError):build_features(value)
    def test_float32_overflow_fails_before_xgboost(self):
        value=modules();value['url']['data']['features']['pathDepth']=10**400
        with self.assertRaisesRegex(FeatureError,'float32_overflow'):build_features(value)
        value=modules();del value['html']['data']['metrics']['formCount']
        with self.assertRaises(FeatureError):build_features(value)

class SplitTests(unittest.TestCase):
    def test_deterministic_under_row_reordering(self):
        rows=split_fixture()
        one=split_rows(rows);two=split_rows(list(reversed(rows)))
        self.assertEqual(one,two);assert_no_leakage(rows,one['assignments'])
        for part in one['summary'].values():self.assertGreater(part['classes']['0'],0);self.assertGreater(part['classes']['1'],0)
    def test_transitive_domain_and_content_duplicates_stay_together(self):
        rows=split_fixture();rows[1]['group']={'registered_domain':'site0.test','normalized_url':'https://site0.test/login'}
        rows[1]['group']['screenshot_sha256']='a'*64;rows[2]['group']['screenshot_sha256']='a'*64
        groups=components(rows);self.assertTrue(any({0,1,2}.issubset(set(g)) for g in groups))
        assignment=split_rows(rows)['assignments'];self.assertEqual(len({assignment[rows[i]['sample_id']] for i in (0,1,2)}),1)
    def test_publisher_test_is_never_used_for_training(self):
        rows=split_fixture();rows[0]['group']['text_sha256']='b'*64;rows[-1]['group']['text_sha256']='b'*64
        result=split_rows(rows,mode='publisher')
        self.assertEqual(result['assignments'][rows[0]['sample_id']],'test')
        self.assertEqual(result['publisher_trainval_promoted_to_test'],1)
        for row in rows:
            if row['source_partition']=='test':self.assertEqual(result['assignments'][row['sample_id']],'test')
    def test_deliberate_cross_split_leak_is_detected(self):
        rows=split_fixture();rows[1]['group']['screenshot_sha256']='c'*64;rows[2]['group']['screenshot_sha256']='c'*64
        result=split_rows(rows);result['assignments'][rows[1]['sample_id']]='train';result['assignments'][rows[2]['sample_id']]='test'
        with self.assertRaisesRegex(SplitError,'cross_split_leakage'):assert_no_leakage(rows,result['assignments'])
    def test_conflicting_url_labels_and_unreliable_domain_fail(self):
        rows=split_fixture();rows[1]['group']=dict(rows[0]['group'])
        with self.assertRaisesRegex(SplitError,'conflicting_labels'):split_rows(rows)
        rows=split_fixture();rows[0]['group'].pop('registered_domain')
        with self.assertRaisesRegex(SplitError,'registered_domain_required'):split_rows(rows)
    def test_identical_features_form_one_group_and_insufficient_data_fails(self):
        rows=split_fixture()
        for row in rows:row['values']=[0.]
        with self.assertRaisesRegex(SplitError,'cannot_make'):split_rows(rows)
    def test_url_fragment_and_default_port_do_not_evade_grouping(self):
        rows=split_fixture();rows[2]['group']={'registered_domain':'site0.test','normalized_url':'https://SITE0.TEST:443/#ignored'}
        self.assertTrue(any({0,2}.issubset(set(g)) for g in components(rows)))

class MetricTests(unittest.TestCase):
    def test_hand_calculated_metrics(self):
        result=report([0,0,1,1],[.1,.4,.35,.8])
        self.assertEqual(result['confusion_matrix'],[[2,0],[1,1]])
        self.assertAlmostEqual(result['f1'],2/3);self.assertAlmostEqual(result['roc_auc'],.75)
        self.assertAlmostEqual(result['average_precision'],5/6)
    def test_ties_are_handled_as_groups(self):
        result=report([0,1],[.5,.5]);self.assertEqual(result['roc_auc'],.5);self.assertEqual(result['average_precision'],.5)
        self.assertEqual(report([1,0],[.5,.5]),result)
    def test_threshold_selected_on_validation_f1(self):
        self.assertEqual(select_threshold([0,1,1],[.2,.3,.8]),.3)
    def test_invalid_predictions_and_single_class_auc(self):
        with self.assertRaises(ValueError):report([0,1],[0,float('nan')])
        self.assertIsNone(report([0,0],[.1,.2])['roc_auc'])
        with self.assertRaises(ValueError):select_threshold([1,1],[.1,.2])

class DatasetTests(unittest.TestCase):
    def test_prepare_roundtrip_keeps_metadata_out_of_vector(self):
        source=samples()
        for row in source:row['approval_scope']='unit-test-only'
        payload=prepare(source);validate_prepared(json.loads(json.dumps(payload,allow_nan=False)))
        self.assertNotIn('modules',payload['rows'][0]);self.assertEqual(len(payload['rows'][0]['values']),812)
        self.assertEqual({r['approval_scope'] for r in payload['rows']},{'unit-test-only'})
    def test_unapproved_labels_and_mixed_capture_profiles_block_preparation(self):
        for change in ({'training_approved':False},{'content_review':'pending'},{'label':True},{'label_evidence':''},{'technical_issues':['unreadable']}):
            rows=samples();rows[0].update(change)
            with self.subTest(change=change),self.assertRaises(ValueError):prepare(rows)
        rows=samples();rows[0]['capture_profile']='different-viewport'
        with self.assertRaisesRegex(ValueError,'mixed_capture_profiles'):prepare(rows)
    def test_tampering_and_schema_mismatch_block_training_before_imports(self):
        payload=prepare(samples());payload['rows'][0]['values'][0]+=1
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/'model'
            with self.assertRaisesRegex(ValueError,'prepared_data_changed'):run_training(payload,out)
            self.assertFalse(out.exists())
    def test_recomputed_hash_does_not_hide_split_leakage(self):
        payload=prepare(samples());rows=payload['rows'];rows[0]['group']['screenshot_sha256']='d'*64
        opposite=next(r for r in rows if payload['split']['assignments'][r['sample_id']]!=payload['split']['assignments'][rows[0]['sample_id']])
        opposite['group']['screenshot_sha256']='d'*64;payload['payload_sha256']=payload_hash(payload)
        with self.assertRaisesRegex(SplitError,'cross_split_leakage'):validate_prepared(payload)
    def test_no_overwriting_existing_experiment(self):
        payload=prepare(samples())
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError,'output_already_exists'):run_training(payload,folder)

class TrainingOrchestrationTests(unittest.TestCase):
    def test_holdout_never_reaches_fit_and_artifacts_record_best_iteration(self):
        # Spy backend tests orchestration only. No actual XGBoost fitting takes place.
        payload=prepare(samples());events=[]
        expected={p:[r for r in payload['rows'] if payload['split']['assignments'][r['sample_id']]==p]
                  for p in ('train','validation','test')}
        class Matrix:
            def __init__(self,values,label,feature_names,missing):
                self.values=values;self.labels=label
                self.part=next(p for p,rows in expected.items() if [r['values'] for r in rows]==values)
                events.append(('matrix',self.part));self.names=feature_names
        class Booster:
            best_iteration=2
            def predict(self,data,iteration_range):
                self_range=iteration_range;events.append(('predict',data.part,self_range))
                return [.2 if y==0 else .8 for y in data.labels]
            def save_model(self,path):Path(path).write_text('{"synthetic_spy_only":true}',encoding='utf-8')
        def train(params,data,**kwargs):
            events.append(('fit',data.part))
            self.assertEqual(data.part,'train');self.assertEqual([m.part for m,n in kwargs['evals']],['validation'])
            self.assertEqual(params['scale_pos_weight'],sum(y==0 for y in data.labels)/sum(data.labels))
            kwargs['evals_result'].update(validation={'logloss':[.7,.6,.5]})
            return Booster()
        fake_np=SimpleNamespace(nan=float('nan'),float32='float32',asarray=lambda values,dtype:values,__version__='synthetic-spy')
        fake_xgb=SimpleNamespace(DMatrix=Matrix,train=train,__version__='synthetic-spy')
        with tempfile.TemporaryDirectory() as folder,patch.dict(sys.modules,{'numpy':fake_np,'xgboost':fake_xgb}):
            output=Path(folder)/'new-run';result=run_training(payload,output)
            self.assertEqual(events[:3],[('matrix','train'),('matrix','validation'),('fit','train')])
            self.assertLess(events.index(('predict','validation',(0,3))),events.index(('matrix','test')))
            self.assertEqual(result['prediction_iteration_range'],[0,3])
            self.assertFalse(result['probabilities_calibrated'])
            self.assertEqual({p.name for p in output.iterdir()}, {'model.json','schema.json','split_manifest.json','evaluation.json','learning_curve.json'})
    def test_cli_prepare_uses_only_explicit_synthetic_jsonl(self):
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/'synthetic.jsonl';out=Path(folder)/'prepared'
            source.write_text(''.join(json.dumps(r)+'\n' for r in samples()),encoding='utf-8')
            result=subprocess.run([sys.executable,'-m','scripts.prepare_training','--input',str(source),'--output',str(out)],
                cwd=Path(__file__).resolve().parents[1],capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(json.loads(result.stdout)['state'],'prepared_not_trained')
            validate_prepared(json.loads((out/'dataset.json').read_text(encoding='utf-8')))
            self.assertFalse((out/'model.json').exists())
    def test_cli_cannot_accidentally_start_training_without_opt_in(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/'not-created'
            result=subprocess.run([sys.executable,'-m','scripts.train_xgboost','--input',str(Path(folder)/'absent.json'),'--output',str(out)],
                cwd=Path(__file__).resolve().parents[1],capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,2);self.assertIn('--run-training',result.stderr);self.assertFalse(out.exists())

if __name__=='__main__':unittest.main()
