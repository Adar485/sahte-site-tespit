# Local four-module classifier

The capture worker now calls the installed XGBoost model after URL, DINOv2,
multilingual MiniLM and HTML/DOM inspection. No runtime training or model download
is performed. All 812 features use `app.ml.features`, the same contract as training.

## Installation and operation

From `backend`, install `python -m pip install -r requirements-inference.txt`.
The main requirements file includes this runtime too. Copy the verified bundle
to `models/phishing-xgboost/`: `model.json`, `schema.json`, `evaluation.json`,
and `manifest.json`. This local directory is excluded from Git. Model hashes,
ordered feature names, schema, embedding identities, capture profile and iteration
range are verified before prediction. A missing or incompatible model gives an
unscored result with a user-readable reason, never a fallback or fabricated score.

Settings (defaults, also documented in `.env.example`):

```ini
CLASSIFIER_ENABLED=true
CLASSIFIER_MODEL_DIR=../models/phishing-xgboost
```

Run `python -m scripts.check_classifier` to check readiness. Restart the backend
after replacing the model bundle, because the verified predictor is cached.
Existing results are preserved and are not automatically rescored.

## Capture compatibility

New captures use a 1280 x 960 viewport, scale factor 1. Text is generated from the
stored rendered HTML with the exact static extractor used for Phish360 training
(500,000-character limit), before MiniLM cleaning and encoding. This excludes
script/style/head/template/noscript contents and explicit hidden attributes or
inline display:none. It is an approximation, not a complete CSS visibility engine.
The historical artifact name `visible_text.txt` is retained for compatibility.
UI labels now say extracted text. Captures with other text limits cannot be scored.
The DOM base is the normalized submitted URL, as in training. Redirect destination
and submitted URL remain distinct; no spelling correction changes the submitted
domain. Metadata records capture version 2.0 and the text policy.

Only complete, consistent captures with all four valid modules can be scored.
Errors, CAPTCHA/blank pages, disallowed content review flags, truncated inspection,
failed modules and old geometry/text profiles remain partial and unscored.
Normal declared MiniLM token-window truncation and stored DOM preview truncation
are retained, as they were in training. No missing feature is replaced with zero.

## Decision and persistence

Version: `phish360-xgb-20261208-v1`. The validation-selected threshold is
0.6850664019584656. Model scores at or above this threshold produce `high`;
lower scores produce `low`. This binary model does not invent a third suspicious
threshold. Frontend score bands use the saved threshold. The displayed integer is
100 times the model output, rounded; decisions always use the unrounded output.
This score is not a calibrated probability or a safety guarantee.

In the same DB transaction, `analyses` receives status, risk level, score and model
version; `page_captures.details.classifier` stores exact model score, threshold,
schema hash and eligibility outcome. Existing columns and tables suffice; no SQL
migration is required. Result and history API endpoints read persisted decisions;
opening history does not invoke or retrain the model. Numeric vectors remain
omitted from public module responses.

## Evaluation scope

The historical experiment accepted 7,873 of 8,338 queued records: 4,266 training,
914 validation and 2,693 held-out test records. Test accuracy 91.72%, phishing
recall 81.77%, precision 98.42%, F1 89.33%. There were 208 missed phishing samples
and 15 legitimate samples marked phishing. Training sources, time, locale and
capture conditions can differ from today's sites even after preprocessing is
aligned. Live-site accuracy has not been independently measured. These numbers
must not be presented as a guarantee of live detection performance.
