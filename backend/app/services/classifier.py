"""Local, strict four-module XGBoost inference. No downloads or training."""
import hashlib
import json
import logging
import math
from functools import lru_cache
from pathlib import Path

from app.core.config import BACKEND_DIR, get_settings
from app.ml.features import build_features, feature_names, schema_hash, schema_manifest

logger = logging.getLogger(__name__)
PROFILE = "phish360-1280x960-archived-static-text-v1"
TEXT_POLICY = "archive-static-text-500000-v1"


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


def apply_decision(analysis, capture):
    decision = assess(analysis, capture)
    # One transaction persists module data, decision provenance and parent result.
    capture.details = {**(capture.details or {}), "classifier": decision}
    analysis.risk_level = analysis.risk_score = analysis.model_version = None
    if decision["state"] == "completed":
        analysis.status = "completed"
        analysis.analysis_mode = "full"
        analysis.risk_level, analysis.risk_score = decision["level"], decision["score"]
        analysis.model_version = decision["modelVersion"]
