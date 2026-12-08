import stat
from pathlib import Path
import tempfile
import unittest
from scripts.archive_inputs import archive_destination,static_text,scheme_neutral_input,archive_candidate_inputs

class ArchiveInputTests(unittest.TestCase):
    def test_zip_paths_cannot_escape_or_use_windows_devices(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            for name in ('../outside.html','/absolute','C:/outside','a\\b','file:stream','CON.txt','a/name.','a/name '):
                with self.subTest(name=name),self.assertRaises(ValueError):archive_destination(root,name)
            self.assertEqual(archive_destination(root,'a/page.json'),(root/'a/page.json').resolve())

    def test_archive_symlink_is_rejected(self):
        with self.assertRaises(ValueError):archive_destination(Path('.'),'link',stat.S_IFLNK<<16)

    def test_static_text_never_includes_scripts_or_explicit_hidden_content(self):
        markup='<head><title>Head</title></head><body>Hello<script>steal()</script><style>.x{}</style><div hidden>secret</div><div style="display:none">hidden</div><p>World &amp; friends</p></body>'
        text,truncated=static_text(markup)
        self.assertEqual(text,'Hello World & friends');self.assertFalse(truncated)

    def test_static_text_limit_is_observable(self):
        text,truncated=static_text('<p>'+'a'*100+'</p>',10)
        self.assertLessEqual(len(text),10);self.assertTrue(truncated)

    def test_both_classes_receive_identical_scheme_normalization(self):
        self.assertEqual(scheme_neutral_input('http://example.com/path'),scheme_neutral_input('https://example.com/path'))
        self.assertEqual(scheme_neutral_input('https://example.com/path'),scheme_neutral_input('example.com/path'))
        self.assertEqual(scheme_neutral_input('HTTPS://example.com/path'),'example.com/path')

    def test_candidate_export_excludes_source_and_transport_shortcuts(self):
        features={'url':{'data':{'features':{'usesHttps':True,'pathDepth':2,'rawUrl':'secret'}}},
                  'text':{'data':{'metrics':{'wordCount':10,'phraseCounts':{'urgency':1}},'embedding':{'vector':[1]+[0]*383}}},
                  'visual':{'data':{'embedding':{'vector':[1]+[0]*383}}},
                  'html':{'data':{'metrics':{'httpLinkCount':8,'httpPasswordFormCount':1,'formCount':2}}}}
        values=archive_candidate_inputs(features)
        self.assertEqual(set(values['scalar_features']),{'url_pathDepth','text_wordCount','text_phraseCounts_urgency','html_formCount'})
        self.assertFalse(values['transport_features_included'])
        features['visual']['data']['embedding']['vector'][0]=float('nan')
        with self.assertRaises(ValueError):archive_candidate_inputs(features)
