import struct
import zlib
import tempfile
import unittest
from pathlib import Path
from scripts.audit_dataset import content_flags,normalized_text,validate_png,check_embedding,EXPECTED,elapsed_hours,read_utf8_artifact,same_site

def png_bytes():
    def chunk(kind,payload):
        return struct.pack('>I',len(payload))+kind+payload+struct.pack('>I',zlib.crc32(kind+payload)&0xffffffff)
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',1,1,8,2,0,0,0))+
            chunk(b'IDAT',zlib.compress(b'\0\xff\xff\xff'))+chunk(b'IEND',b''))

def test_png_rejects_corruption_and_accepts_valid_capture(tmp_path):
    path=tmp_path/'screen.png';path.write_bytes(png_bytes())
    assert validate_png(path)==(1,1)
    broken=bytearray(png_bytes());broken[45]^=1;path.write_bytes(broken)
    with unittest.TestCase().assertRaises(ValueError):validate_png(path)
    path.write_bytes(png_bytes()[:-8])
    with unittest.TestCase().assertRaises(ValueError):validate_png(path)

def test_security_article_and_normal_captcha_widget_are_not_interstitials():
    text='Our news article explains access denied errors and captcha verification. '*20
    assert content_flags(text,'News about online security','<html>captcha widget</html>')==[]
    assert 'challenge_page_text' in content_flags('Verify you are human before continuing','Security check')
    assert 'error_page_text' in content_flags('404 Not Found','404 Not Found')
    assert 'parked_or_suspended_text' in content_flags('This domain is for sale.','Buy this domain')

def test_normalized_exact_duplicates_ignore_whitespace_and_unicode_width():
    assert normalized_text('Ａ &amp; B\n  C')==normalized_text('a & b c')
    assert normalized_text('different content')!=normalized_text('other content')

def test_embedding_validation_checks_provenance_and_rejects_bool_nan():
    keys=('modelId','modelRevision','preprocessingVersion','weightsSha256')
    e=dict(zip(keys,EXPECTED['text']));e.update(vector=[1]+[0]*383,dimensions=384,normalized=True)
    assert check_embedding('text',{'embedding':e})==[]
    e['vector'][0]=True
    assert check_embedding('text',{'embedding':e})==['text_vector_invalid']
    e['vector'][0]=float('nan')
    assert check_embedding('text',{'embedding':e})==['text_vector_invalid']
    e['vector'][0]=1;e['modelRevision']='unknown'
    assert check_embedding('text',{'embedding':e})==['text_model_metadata_mismatch']

def test_verification_age_uses_actual_timezone_and_handles_missing_value():
    assert elapsed_hours('2026-12-02T12:00:00Z','2026-12-03T15:00:00+03:00')==24
    assert elapsed_hours(None,None) is None

def test_artifact_hash_input_preserves_windows_line_endings():
    with tempfile.TemporaryDirectory(prefix='dataset-audit-crlf-') as folder:
        path=Path(folder)/'text.txt';path.write_bytes(b'hello\r\nworld\r\n')
        assert read_utf8_artifact(path)=='hello\r\nworld\r\n'
    assert same_site('login.example.com','example.com')
    assert not same_site('example.com.attacker.test','example.com')
    assert not same_site('fakeexample.com','example.com')


def load_tests(loader,tests,pattern):
    """Allow the same tests to run with stdlib unittest or pytest."""
    suite=unittest.TestSuite()
    def png_test():
        with tempfile.TemporaryDirectory(prefix='dataset-audit-test-') as folder:
            test_png_rejects_corruption_and_accepts_valid_capture(Path(folder))
    suite.addTest(unittest.FunctionTestCase(png_test))
    for case in (test_security_article_and_normal_captcha_widget_are_not_interstitials,
                 test_normalized_exact_duplicates_ignore_whitespace_and_unicode_width,
                 test_embedding_validation_checks_provenance_and_rejects_bool_nan,
                 test_verification_age_uses_actual_timezone_and_handles_missing_value,
                 test_artifact_hash_input_preserves_windows_line_endings):
        suite.addTest(unittest.FunctionTestCase(case))
    return suite
