import json
import shutil
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.core.config import BACKEND_DIR
from app.ml.features import MODEL_CONTRACTS, URL_FIELDS, TEXT_FIELDS, HTML_FIELDS
from app.models import Analysis, AnalysisModule
from app.db.base import utcnow
from app.services import classifier, analyses
from app.services.capture.manager import new_capture


def modules():
    result = {}
    for key, container, fields in (("url", "features", URL_FIELDS), ("text", "metrics", TEXT_FIELDS), ("html", "metrics", HTML_FIELDS)):
        values = {}
        for field in fields:
            if "." in field:
                parent, name = field.split(".")
                values.setdefault(parent, {})[name] = 0
            else:
                values[field] = 0
        result[key] = {"status": "completed", "data": {container: values}}
    result["visual"] = {"status": "completed", "data": {}}
    for key in ("text", "visual"):
        result[key]["data"]["embedding"] = {**MODEL_CONTRACTS[key], "dimensions": 384,
            "normalized": True, "vector": [1.] + [0.] * 383}
    return result


def record():
    row = Analysis(submitted_url="https://example.com/path", created_at=utcnow(), status="partial")
    row.modules = [AnalysisModule(module=k, status=v["status"], features=v["data"], findings=[]) for k,v in modules().items()]
    capture = new_capture(row.submitted_url)
    capture.status = "completed"
    capture.details = {"consistent": True, "textPolicy": classifier.TEXT_POLICY, "contentReviewFlags": [], "signals": {}}
    row.capture = capture
    return row


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    monkeypatch.setattr(classifier.get_settings(), "CLASSIFIER_ENABLED", True)


@pytest.mark.parametrize("change", ["partial", "old_geometry", "captcha", "truncated", "old_text", "quality"])
def test_ineligible_capture_never_invokes_model(change, monkeypatch):
    row = record()
    if change == "partial": row.capture.status = "partial"
    if change == "old_geometry": row.capture.viewport_width = 1366
    if change == "captcha": row.capture.details["signals"] = {"captcha": True}
    if change == "truncated": row.capture.details["staticTextTruncated"] = True
    if change == "old_text": row.capture.details["textPolicy"] = "innerText"
    if change == "quality": row.capture.details["contentReviewFlags"] = ["error_page_text"]
    monkeypatch.setattr(classifier, "_predictor", lambda _: pytest.fail("Model must not run"))
    classifier.apply_decision(row, row.capture)
    assert (row.risk_level, row.risk_score, row.model_version) == ("high", 95, "Kural-On-Filtre")


@pytest.mark.parametrize(
    ("http_status", "signals"),
    [(403, {"httpError": True}), (429, {"httpError": True}), (200, {"captcha": True})],
)
def test_trusted_domain_waf_block_gets_low_risk_and_warning(http_status, signals):
    row = record()
    row.submitted_url = row.capture.requested_url = "https://www.google.com/"
    row.capture.http_status = http_status
    row.capture.details["signals"] = signals

    classifier.apply_decision(row, row.capture)

    assert (row.risk_level, row.risk_score, row.model_version) == ("low", 0, "WAF-Bot-Korumasi")
    assert row.capture.details["classifier"]["summary"] == (
        "Arka plan tarayıcımız bot olarak algılandığı için hedef sitenin güvenlik duvarını "
        "geçemedik; ancak alan adı bilinen resmi platformlar arasında yer almaktadır."
    )


def test_trusted_dns_failure_is_not_marked_fake():
    row = record()
    row.submitted_url = row.capture.requested_url = "https://google.com/"
    row.capture.status = "failed"
    row.capture.error_code = "dns_error"

    classifier.apply_decision(row, row.capture)

    assert row.risk_level is row.risk_score is row.model_version is None


def test_parked_redirect_gets_high_rule_verdict():
    row = record()
    row.capture.final_url = "https://sedo.com/"

    classifier.apply_decision(row, row.capture)

    assert (row.risk_level, row.risk_score, row.model_version) == ("high", 95, "Kural-On-Filtre")
    assert row.capture.details["classifier"]["summary"] == (
        "Alan adı DNS üzerinde çözümlenemedi, park sayfasına yönlendirildi veya doğrulanamadığı için "
        "kural motoru tarafından doğrudan Sahte olarak işaretlendi."
    )


def test_missing_module_and_wrong_embedding_rejected(monkeypatch):
    for error in ("missing", "model_identity"):
        row = record()
        if error == "missing": row.modules[1].status = "unavailable"
        else: row.modules[1].features["embedding"]["weightsSha256"] = "changed"
        monkeypatch.setattr(classifier, "_predictor", lambda _: pytest.fail("Model must not run"))
        decision = classifier.assess(row, row.capture)
        assert decision["reason"] == "incomplete_or_incompatible_modules"


def test_model_errors_leave_partial_without_exposing_internals(monkeypatch):
    row = record()
    def broken(_): raise RuntimeError("INTERNAL_SECRET")
    monkeypatch.setattr(classifier, "_predictor", broken)
    classifier.apply_decision(row, row.capture)
    assert row.status == "partial" and row.risk_score == 95
    assert row.model_version == "Kural-On-Filtre"
    assert "INTERNAL_SECRET" not in json.dumps(row.capture.details)


def test_real_bundle_prediction_and_sqlite_api_roundtrip(client, session_factory):
    root = BACKEND_DIR.parent / "models/phishing-xgboost"
    if not (root / "manifest.json").exists(): pytest.skip("Local trained bundle not installed")
    expected = classifier.Predictor(root).predict(modules())
    assert expected["level"] == ("high" if expected["modelScore"] >= expected["threshold"] else "low")
    row = record()
    classifier.apply_decision(row, row.capture)
    with session_factory() as db:
        db.add(row);db.commit();sid = row.id
    result = client.get(f"/api/result/{sid}").json()["result"]
    assert result["status"] == "completed" and result["analysisMode"] == "full"
    assert result["risk"]["modelScore"] == expected["modelScore"]
    assert result["risk"]["threshold"] == expected["threshold"]
    assert result["risk"]["score"] == expected["score"]
    assert result["submittedUrl"] == "https://example.com/path"
    assert result["modelVersion"] == expected["modelVersion"]
    assert client.get("/api/history").json()["items"][0]["riskLevel"] == expected["level"]


def test_bundle_tampering_rejected(tmp_path):
    source = BACKEND_DIR.parent / "models/phishing-xgboost"
    if not (source / "manifest.json").exists(): pytest.skip("Local trained bundle not installed")
    for name in ("manifest.json", "model.json", "schema.json", "evaluation.json"):
        shutil.copyfile(source / name, tmp_path / name)
    with (tmp_path / "model.json").open("ab") as file: file.write(b" ")
    with pytest.raises(ValueError, match="hash_mismatch"):
        classifier.Predictor(tmp_path)


@pytest.mark.skipif(os.environ.get("RUN_CLASSIFIER_MODELS") != "1", reason="Explicit real DINOv2/MiniLM integration")
def test_real_four_module_capture_worker_result_and_history(client, session_factory, tmp_path, monkeypatch):
    from PIL import Image
    from app.services.capture.manager import CaptureManager
    from app.services.capture.browser import CaptureOutcome
    from app.services.capture.storage import ArtifactStore
    from app.services.url_inspection import inspect_url
    from app.services.visual_inspection import inspect_screenshot
    from app.services.text_inspection import inspect_text
    from app.services.html_inspection import inspect_html
    from scripts.archive_inputs import static_text
    from scripts.audit_dataset import content_flags
    import torch
    torch.set_num_threads(2)
    store = ArtifactStore(tmp_path, 10_000_000)
    monkeypatch.setattr(analyses, "artifact_store", lambda: store)
    address = "https://example.com/project"
    row = Analysis(submitted_url=address, created_at=utcnow(), status="running")
    row.modules = [AnalysisModule(module=k, status="skipped", findings=[]) for k in ("url", "visual", "text", "html")]
    row.modules[0].status = "completed"
    row.modules[0].features = inspect_url(address).data
    row.capture = new_capture(address)
    row.capture.status = "running"
    with session_factory() as db:
        db.add(row);db.commit();sid,cid = row.id,row.capture.id
    directory = store.staging(cid)
    markup = '<html lang="tr"><title>Proje sayfası</title><body><h1>Yerel çalışma örneği</h1><p>Bu sayfa yalnızca yerel özellik çıkarma ve sınıflandırma akışını kontrol etmek için oluşturulmuş bir deneme sayfasıdır.</p></body></html>'
    text, _ = static_text(markup, 500_000)
    (directory / "page.html").write_text(markup, encoding="utf-8")
    (directory / "visible_text.txt").write_text(text, encoding="utf-8")
    image = Image.new("RGB", (1280, 960), "white")
    image.paste((20, 80, 130), (10, 10, 1000, 100));image.save(directory / "screenshot.png")
    outcome = CaptureOutcome(status="completed", files={"page.html", "visible_text.txt", "screenshot.png"},
        final_url="https://example.org/redirect-target", http_status=200, text_length=len(text),
        details={"consistent": True, "textPolicy": classifier.TEXT_POLICY, "contentReviewFlags": content_flags(text, "Proje sayfası", markup), "signals": {}})
    manager = CaptureManager(session_factory, store, visual_inspector=inspect_screenshot, html_inspector=inspect_html, text_inspector=inspect_text)
    manager._record(cid, sid, outcome, 10)
    result = client.get(f"/api/result/{sid}").json()["result"]
    assert all(m["status"] == "completed" for m in result["modules"].values())
    assert result["risk"] is not None, result.get("assessmentMessage")
    assert result["status"] == "completed" and result["modelVersion"] == "phish360-xgb-20261208-v1"
    assert result["submittedUrl"] == address and result["finalUrl"] == outcome.final_url
    assert client.get(f"/api/result/{sid}").json()["result"]["risk"] == result["risk"]
    assert client.get("/api/history").json()["items"][0]["riskLevel"] == result["risk"]["level"]
