"""Local, strict four-module XGBoost inference. No downloads or training."""
import hashlib
import json
import logging
import math
from functools import lru_cache
from pathlib import Path

from app.core.config import BACKEND_DIR, get_settings
from app.ml.features import build_features, feature_names, schema_hash, schema_manifest
from app.services.url_inspection.parsing import InvalidUrl, parse_url

logger = logging.getLogger(__name__)
PROFILE = "phish360-1280x960-archived-static-text-v1"
TEXT_POLICY = "archive-static-text-500000-v1"
TRUSTED_DOMAINS = frozenset({
    "google.com", "x.com", "twitter.com", "youtube.com", "instagram.com", "facebook.com",
    "linkedin.com", "apple.com", "microsoft.com", "github.com", "amazon.com", "netflix.com",
    "trendyol.com", "hepsiburada.com", "sahibinden.com", "turkiye.gov.tr", "ziraatbank.com.tr",
    "garantibbva.com.tr", "isbank.com.tr", "akbank.com", "yapikredi.com.tr", "vakifbank.com.tr",
    "halkbank.com.tr", "enpara.com", "papara.com", "turkcell.com.tr", "vodafone.com.tr",
    "turktelekom.com.tr",
})
PARKING_DOMAINS = frozenset({
    "hugedomains.com", "sedo.com", "dan.com", "afternic.com", "godaddy.com", "namecheap.com",
})
WAF_MESSAGE = (
    "Arka plan tarayıcımız bot olarak algılandığı için hedef sitenin güvenlik duvarını "
    "geçemedik; ancak alan adı bilinen resmi platformlar arasında yer almaktadır."
)
UNVERIFIED_MESSAGE = (
    "Alan adı DNS üzerinde çözümlenemedi, park sayfasına yönlendirildi veya doğrulanamadığı için "
    "kural motoru tarafından doğrudan Sahte olarak işaretlendi."
)


def _json(path):
    return json.loads(path.read_text(encoding="utf-8"))


class Predictor:
    def __init__(self, root: Path):
        manifest = _json(root / "manifest.json")
        if manifest.get("schema_sha256") != schema_hash() or manifest.get("capture_profile") != PROFILE:
            raise ValueError("classifier_contract_mismatch")
        for name in ("model.json", "schema.json", "evaluation.json"):
            if hashlib.sha256((root / name).read_bytes()).hexdigest() != manifest["files"][name]:
                raise ValueError("classifier_file_hash_mismatch")
        if _json(root / "schema.json") != schema_manifest():
            raise ValueError("classifier_schema_mismatch")
        evaluation = _json(root / "evaluation.json")
        self.threshold = evaluation["threshold"]
        self.iterations = tuple(evaluation["prediction_iteration_range"])
        if (type(self.threshold) not in (float, int) or not 0 < self.threshold < 1
                or len(self.iterations) != 2 or self.iterations[0] != 0
                or type(self.iterations[1]) is not int or self.iterations[1] <= 0
                or evaluation.get("capture_profile") != PROFILE or evaluation.get("allow_partial") is not False):
            raise ValueError("classifier_evaluation_invalid")
        self.version = manifest["model_version"]
        if not isinstance(self.version, str) or not 1 <= len(self.version) <= 64:
            raise ValueError("classifier_version_invalid")
        import xgboost as xgb
        self.model = xgb.Booster()
        self.model.load_model(root / "model.json")
        self.model.set_param({"nthread": 2})
        if self.model.feature_names != list(feature_names()) or self.model.num_boosted_rounds() < self.iterations[1]:
            raise ValueError("classifier_feature_order_mismatch")

    def predict(self, modules):
        import numpy as np
        import xgboost as xgb
        built = build_features(modules)  # Strict: missing module is never replaced with zero.
        matrix = xgb.DMatrix(np.asarray([[np.nan if v is None else v for v in built.values]], dtype=np.float32),
                             feature_names=list(feature_names()), missing=np.nan)
        probability = float(self.model.predict(matrix, iteration_range=self.iterations)[0])
        if not math.isfinite(probability) or not 0 <= probability <= 1:
            raise ValueError("classifier_prediction_invalid")
        return {"state": "completed", "level": "high" if probability >= self.threshold else "low",
                "score": round(probability * 100), "modelScore": probability,
                "threshold": self.threshold, "modelVersion": self.version,
                "schemaSha256": schema_hash(), "captureProfile": PROFILE,
                "calibratedProbability": False}


@lru_cache(maxsize=2)
def _predictor(root: str):
    return Predictor(Path(root))


def assess(analysis, capture):
    """Return a safe persisted decision or a fixed unscored reason; never expose internals."""
    settings = get_settings()
    if not settings.CLASSIFIER_ENABLED:
        return {"state": "unavailable", "reason": "disabled"}
    details = capture.details or {}
    signals = details.get("signals") or {}
    if (capture.status != "completed" or (capture.viewport_width, capture.viewport_height) != (1280, 960)
            or details.get("consistent") is not True or details.get("textPolicy") != TEXT_POLICY
            or details.get("truncated") or details.get("skipped")
            or any(signals.get(k) for k in ("httpError", "blank", "captcha"))):
        return {"state": "unavailable", "reason": "capture_not_eligible"}
    modules = {row.module: {"status": row.status, "data": row.features} for row in analysis.modules}
    try:
        build_features(modules)
        # Training excluded malformed/truncated content, but retained normal tokenizer windowing.
        html = (modules["html"]["data"] or {})
        if html.get("inspectionTruncated") or details.get("staticTextTruncated"):
            return {"state": "unavailable", "reason": "content_truncated"}
        if details.get("contentReviewFlags"):
            return {"state": "unavailable", "reason": "content_not_eligible"}
    except (ValueError, TypeError, KeyError):
        return {"state": "unavailable", "reason": "incomplete_or_incompatible_modules"}
    try:
        configured = Path(settings.CLASSIFIER_MODEL_DIR)
        root = (configured if configured.is_absolute() else BACKEND_DIR / configured).resolve()
        return _predictor(str(root)).predict(modules)
    except Exception as error:
        logger.warning("Classifier unavailable (%s).", type(error).__name__)
        return {"state": "unavailable", "reason": "model_unavailable"}


def _domain(url):
    if not url:
        return None
    try:
        parsed = parse_url(url)
    except InvalidUrl:
        return None
    if parsed.host_type != "domain":
        return None
    return parsed.unicode_registered_domain or parsed.unicode_hostname


def _capture_domains(analysis, capture):
    requested = _domain(analysis.submitted_url)
    final_url = capture.final_url
    if not final_url:
        redirects = (capture.details or {}).get("redirectChain") or []
        final_url = redirects[-1] if redirects else None
    return requested, _domain(final_url), final_url


def _is_waf_blocked(analysis, capture):
    details = capture.details or {}
    signals = details.get("signals") or {}
    flags = set(details.get("contentReviewFlags") or [])
    if capture.http_status in (403, 429) or signals.get("captcha") or flags.intersection({
        "challenge_page_text", "short_page_with_challenge_markup",
    }):
        return True

    text = " ".join(
        str(value)
        for value in [details.get("title", "")]
        + [
            (row.features or {}).get(key, "")
            for row in analysis.modules
            for key in ("excerpt", "title")
        ]
    ).casefold()
    markers = ("just a moment", "bir dakika lütfen", "checking your browser", "captcha")
    if any(marker in text for marker in markers):
        return True
    return "cloudflare" in text and capture.status != "completed"


def _rule_decision(analysis, capture):
    details = capture.details or {}
    requested, final, _ = _capture_domains(analysis, capture)
    trusted = {requested, final} - {None}
    trusted_site = bool(trusted) and trusted.issubset(TRUSTED_DOMAINS)
    error_message = (capture.error_message or "").casefold()
    dns_failure = capture.error_code == "dns_error" or any(
        marker in error_message for marker in ("alan adı çözümlenemedi", "err_name_not_resolved", "getaddrinfo failed")
    )
    if dns_failure and not trusted_site:
        return "high", 95, "Kural-On-Filtre", UNVERIFIED_MESSAGE

    parked_redirect = final in PARKING_DOMAINS and final != requested
    parked_content = "parked_or_suspended_text" in (details.get("contentReviewFlags") or [])
    if not trusted_site and (parked_redirect or parked_content):
        return "high", 95, "Kural-On-Filtre", UNVERIFIED_MESSAGE

    if trusted_site and _is_waf_blocked(analysis, capture):
        return "low", 0, "WAF-Bot-Korumasi", WAF_MESSAGE
    return None


def apply_decision(analysis, capture):
    rule = _rule_decision(analysis, capture)
    decision = (
        {"state": "rule_based", "level": rule[0], "score": rule[1],
         "modelVersion": rule[2], "summary": rule[3]}
        if rule else assess(analysis, capture)
    )
    if decision["state"] != "completed" and rule is None:
        requested, final, _ = _capture_domains(analysis, capture)
        trusted = {requested, final} - {None}
        submitted = _domain(analysis.submitted_url)
        if submitted and not trusted.issubset(TRUSTED_DOMAINS):
            decision = {
                "state": "rule_based", "level": "high", "score": 95,
                "modelVersion": "Kural-On-Filtre", "summary": UNVERIFIED_MESSAGE,
            }
    # One transaction persists module data, decision provenance and parent result.
    capture.details = {**(capture.details or {}), "classifier": decision}
    analysis.risk_level = analysis.risk_score = analysis.model_version = None
    if decision["state"] == "completed":
        analysis.status = "completed"
        analysis.analysis_mode = "full"
        analysis.risk_level, analysis.risk_score = decision["level"], decision["score"]
        analysis.model_version = decision["modelVersion"]
    elif decision["state"] == "rule_based":
        analysis.risk_level, analysis.risk_score = decision["level"], decision["score"]
        analysis.model_version = decision["modelVersion"]
