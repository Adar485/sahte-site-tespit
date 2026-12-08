"""Verify the installed local bundle: python -m scripts.check_classifier."""
import json
from pathlib import Path
from app.core.config import BACKEND_DIR, get_settings
from app.services.classifier import Predictor

def main():
    path=Path(get_settings().CLASSIFIER_MODEL_DIR)
    predictor=Predictor(path if path.is_absolute() else BACKEND_DIR/path)
    print(json.dumps({'state':'ready','modelVersion':predictor.version,
        'threshold':predictor.threshold,'features':predictor.model.num_features(),
        'four_modules_required':True,'probabilities_calibrated':False}))

if __name__=='__main__':main()
