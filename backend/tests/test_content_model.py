"""Opt-in tests against the actual pinned MiniLM weights; never download a model.

PowerShell: $env:RUN_LOCAL_MODELS='1'; python -m pytest -q tests/test_content_model.py
"""
import math
import os
from pathlib import Path
import pytest

from app.core.config import BACKEND_DIR, get_settings
from app.services.text_inspection import MiniLMExtractor, REVISION, DIMENSIONS

pytestmark=pytest.mark.skipif(os.environ.get('RUN_LOCAL_MODELS')!='1',reason='Set RUN_LOCAL_MODELS=1 for local-weight checks')

@pytest.fixture(scope='module')
def model():
    import torch
    torch.set_num_threads(4)
    folder=Path(get_settings().TEXT_MODEL_DIR)
    return MiniLMExtractor(folder if folder.is_absolute() else BACKEND_DIR/folder)

def cosine(a,b): return sum(x*y for x,y in zip(a,b))

def test_real_turkish_vector_and_repeat(model):
    first=model.extract('Hesabınıza giriş yapmak için şifrenizi girin.')
    second=model.extract('Hesabınıza giriş yapmak için şifrenizi girin.')
    assert len(first['vector'])==DIMENSIONS and first['modelRevision']==REVISION
    assert all(math.isfinite(x) for x in first['vector'])
    assert math.sqrt(sum(x*x for x in first['vector']))==pytest.approx(1,abs=1e-6)
    assert cosine(first['vector'],second['vector'])==pytest.approx(1,abs=1e-6)
    assert first['truncated'] is False and first['chunkCount']==1

def test_multilingual_semantic_ranking(model):
    # Checks this fixed model/pooling fixture, not phishing detection accuracy.
    turkish=model.extract('Hesabınıza giriş yapmak için şifrenizi girin.')['vector']
    english=model.extract('Enter your password to sign in to your account.')['vector']
    unrelated=model.extract('The mountain is covered with snow and trees.')['vector']
    assert cosine(turkish,english)>cosine(turkish,unrelated)

def test_long_document_window_limit(model):
    result=model.extract('hesap '*5000)
    assert result['chunkCount']==16
    assert result['processedTokenCount']==126*16
    assert result['truncated'] is True
    assert len(result['vector'])==384
    assert math.sqrt(sum(x*x for x in result['vector']))==pytest.approx(1,abs=1e-6)
