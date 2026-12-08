import unittest
from scripts.phish360_labels import verified_label

class PublisherClassTests(unittest.TestCase):
    def sample(self,tag='',hint='phish'):
        return dict(source_sample_id='P10001_example',url='https://example.test/path',folder_label_hint=hint,raw_label_tag=tag)
    def publisher(self,klass='phish'):
        return dict(folder_name='P10001',URL='https://example.test/path',Class=klass)
    def test_brand_tag_does_not_replace_class(self):
        self.assertEqual(verified_label(self.sample('santander'),self.publisher()),1)
    def test_blank_tag_uses_publisher_class(self):
        self.assertEqual(verified_label(self.sample('',hint='legitimate'),self.publisher('legit')),0)
    def test_id_url_and_folder_must_agree(self):
        for key,value in [('folder_name','P10002'),('URL','https://different.test'),('Class','unknown')]:
            with self.subTest(key=key),self.assertRaises(ValueError):verified_label(self.sample(),dict(self.publisher(),**{key:value}))
        with self.assertRaises(ValueError):verified_label(self.sample(hint='legitimate'),self.publisher())
    def test_explicit_class_tag_conflict_is_rejected(self):
        with self.assertRaises(ValueError):verified_label(self.sample('legitimate'),self.publisher())
    def test_outer_whitespace_only_is_ignored_in_url_match(self):
        self.assertEqual(verified_label(self.sample(),dict(self.publisher(),URL='  https://example.test/path\n')),1)
        with self.assertRaises(ValueError):verified_label(self.sample(),dict(self.publisher(),URL='http://example.test/path'))
