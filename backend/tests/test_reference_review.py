import json
from pathlib import Path
import tempfile
import unittest
from scripts.audit_dataset import EXPECTED,digest_file
from scripts.reference_review import make_reference

class ReferenceApprovalTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='reference-test-')
        self.root=Path(self.temp.name);self.sid='a'*64
        folder=self.root/'samples'/self.sid;folder.mkdir(parents=True)
        artifacts={}
        for kind in ('screenshot','html','text'):
            path=folder/(kind+'.fixture');path.write_bytes(b'archived fixture bytes')
            artifacts[kind]={'path':path.name,'sha256':digest_file(path),'bytes':path.stat().st_size}
        self.state={'state':'archived','record':{'url':'https://example.com/'},'artifacts':artifacts}
        (folder/'state.json').write_text(json.dumps(self.state))
        features={k:{'status':'completed','data':{}} for k in ('url','visual','text','html')}
        for key in ('visual','text'):
            e=dict(zip(('modelId','modelRevision','preprocessingVersion','weightsSha256'),EXPECTED[key]))
            e.update(vector=[1]+[0]*383,normalized=True,dimensions=384)
            features[key]['data']['embedding']=e
        (folder/'raw_features.json').write_text(json.dumps(features))
        source=self.root/'official.html';source.write_text('independent official directory snapshot')
        self.audit={'sample_id':self.sid,'technical_complete':True,'source_domain':'example.com','final_host':'example.com'}
        self.identity={'sample_id':self.sid,'official_directory_evidence':[{'directory_url':'https://www.tbb.org.tr/directory',
            'listed_url':'https://www.example.com/','source_file':'official.html','source_sha256':digest_file(source)}]}
        self.manual={'sample_id':self.sid,'outcome':'approved_reference_snapshot'}

    def tearDown(self):self.temp.cleanup()
    def make(self):return make_reference(self.audit,self.identity,self.manual,self.root,self.root)

    def test_approved_reference_is_not_a_training_label_or_allowlist(self):
        result=self.make()
        self.assertTrue(result['reference_approved']);self.assertFalse(result['training_approved'])
        self.assertIsNone(result['training_label']);self.assertFalse(result['url_allowlist_entry'])

    def test_foreign_redirect_is_rejected(self):
        self.audit['final_host']='example.com.attacker.test'
        with self.assertRaisesRegex(ValueError,'redirect_identity'):self.make()

    def test_missing_evidence_and_unreviewed_content_are_rejected(self):
        self.manual['outcome']='pending'
        with self.assertRaisesRegex(ValueError,'manual_content'):self.make()
        self.manual['outcome']='approved_reference_snapshot';self.identity['official_directory_evidence']=[]
        with self.assertRaisesRegex(ValueError,'official_evidence'):self.make()

    def test_untrusted_authority_is_rejected(self):
        self.identity['official_directory_evidence'][0]['directory_url']='https://www.tbb.org.tr.attacker.test/list'
        with self.assertRaisesRegex(ValueError,'untrusted_evidence'):self.make()

    def test_changed_artifact_or_evidence_cannot_be_exported(self):
        path=self.root/'samples'/self.sid/'text.fixture';path.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'artifact_changed'):self.make()
        path.write_bytes(b'archived fixture bytes');(self.root/'official.html').write_text('changed')
        with self.assertRaisesRegex(ValueError,'evidence_file_changed'):self.make()

    def test_changed_embedding_revision_is_rejected(self):
        path=self.root/'samples'/self.sid/'raw_features.json';features=json.loads(path.read_text())
        features['text']['data']['embedding']['modelRevision']='another-model'
        path.write_text(json.dumps(features))
        with self.assertRaisesRegex(ValueError,'embedding_incompatible'):self.make()
