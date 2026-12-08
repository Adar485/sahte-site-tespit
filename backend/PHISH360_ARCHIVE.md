# Phish360 local archive preparation

Data lives in `data/phish360_archive/` and is ignored by Git. Read its `KONTROL_RAPORU.txt` for source provenance, labels, pilot results and limitations. The original desktop ZIP is preserved.

Existing prerequisites: `archive_samples.jsonl` (safe central-directory inventory) and `sources/publisher_class_index.jsonl` (publisher Class joined by source ID and exact URL) in the data directory. These contain local dataset metadata and are not committed. Archive helpers require `requirements-archive.txt`; visual/text processing uses the existing content/visual dependencies and pinned local models.

From `backend`, authenticate the archive and rebuild metadata plus a balanced 40-sample pilot:

    python -m scripts.prepare_phish360 --archive "C:/path/to/phish360.zip"

The password is prompted without echo. Do not put it in command arguments, environment files or repository files.

Process the pilot without contacting archived URLs or loading remote models:

    python -m scripts.process_phish360_pilot

The pilot processor is resumable and accepts a `pilot/STOP` sentinel. Completed metadata is reused. Do not delete quarantine records just to retry inaccessible content.

Extract the whole verified archive, preserving metadata exceptions and previously blocked pilot samples:

    python -m scripts.unpack_phish360_verified --archive "C:/path/to/phish360.zip"

Progress is `full_extraction_progress.json`; `state=finished` concerns artifact extraction only. Put a `STOP_EXTRACTION` file in the data root for a cooperative stop. Remove it before an intentional resume. A stopped run keeps saved sample records. No scripts inside archived pages are executed and no archived URLs are visited.

Extraction does not populate application analysis/history tables and does not train XGBoost. Keep labels and source partitions separate from numerical inputs. Require content review, duplicate grouping, split-leakage checks and source-bias checks before training. Preserve Phish360's 1280x960 screenshot geometry and validate compatibility with the project's 1366x768 live captures.

Publisher: https://web.cs.hacettepe.edu.tr/~selman/phish360-dataset/ ; paper DOI: 10.3390/app16020751.
