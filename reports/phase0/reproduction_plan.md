# Historical reproduction plan

Tanggal: **2026-11-10 UTC**. Scope: audit read-only; tidak ada training, tuning, optimasi, deserialization model, atau GPU job. Sumber asli tidak diubah. Input lokal di `.local/phase0/`; raw logs/private exports di `.local/phase0/logs/` (ignored Git). Referensi `ZIP!member` dapat dilacak ke SHA-256 pada [member manifest](../../legacy/manifests/archive_members.json) dan [Drive source register](../../legacy/manifests/drive_source_register.json). Listing, integrity, checksum match, stored-score recomputation, dan model inference adalah tingkatan verifikasi yang berbeda.

## Readiness

**Stored-score verification: COMPLETE. Stored-model inference: NOT RUN, environment/staging pending. Full historical raw-to-model reproduction: BLOCKED.** Blockers are missing upstream generation/coverage evidence and an unresolved faithful runtime/workspace contract, not a Google Drive or GitHub authentication failure. Model-ready data and model artifacts are available. No new experiment was trained or tuned.

## Phase 0 metric recomputation already performed

Inputs: champion ZIP stored predictions, SHA `e1af909e2c1a247d9375257bc7429e00aa7bcf706f57951fc79e31ee4ba90192`. `scripts/phase0_crosschecks.py` aggregates equal-score groups for average precision and computes tie-aware ROC-AUC in SQL, with two DuckDB threads / 2 GB limit. Average precision is not trapezoidal PR area. A separate four-row tied-score sanity check produced expected AP=5/6 and ROC-AUC=0.875. No model library or archived script was executed.

| Metric | Archived report | Phase 0 stored-score recomputation |
|---|---:|---:|
| Ensemble AP | 0.21929368770982663 | 0.2192936877098266 |
| Champion AP | 0.22686155336226144 | 0.22686153940543521 |
| Champion ROC-AUC | 0.9348615691703874 | 0.9348615693352257 |
| Champion precision | 0.1894448030987734 | 0.1894448030987734 |
| Champion recall | 0.4698206852385527 | 0.4698206852385527 |
| Champion alerts / TP / FP / FN | 30980 / 5869 / 25111 / 6623 | 30980 / 5869 / 25111 / 6623 |
| Champion daily top-5% recall | 0.3675152097342299 | 0.3675152097342299 |

Rows=1.712.215, positives=12.492, duplicate keys=0, invalid scores=0. Stored champion scores are float32; original script computes report metrics from float64 `predict_proba` and then casts scores to float32 when writing Parquet. AP difference is ~1.40e-8, consistent with serialization/ties, **not bitwise equality** or model-inference reproduction. Top-5% check uses K=ceil(4691×0.05)=235/day with grid_id tie breaker; 85.775 alerts and 4.591 positives captured. Archived ranking used argpartition; tied selections are not assumed identical beyond observed aggregate agreement.

Evidence: [stored metric results](../../legacy/manifests/stored_prediction_metrics.json). This establishes that stored scores support the reported temporal benchmark to numerical tolerance. It does not establish how the weights were trained, exact model prediction parity, or independent generalization.

## Next step: prediction-only verification, before retraining

After reviewer acceptance of scope/environment:

1. Create an isolated R0 replay directory; copy verified source files into it, leaving `.local/phase0/archive/` and `sources/` immutable. Resolve a compatible Python and pinned legacy model dependencies. Actual pickle runtime is not yet established; do not assume the audit environment is compatible.
2. Use champion's base ensemble (SHA `c5ef2ba3…ee6e1f`) and temporal recalibrator (SHA `91053247…caabd8`). Byte identity with the optimized base is verified. Keep the 21-column spatial bundle separate from the 23-column temporal contract.
3. Start with preserved deployment fixture (4.691 rows), validating every required column/order, raw and recalibrated score parity, threshold alerts, unknown provinces and duplicate keys. Use the archived inference script only, without `.fit()`. Example exact command **after staging and environment approval**, not executed here:

```bash
# Run from a fresh replay root containing copies named by the source map below.
"${FIRELINE_PYTHON:?Resolve and review dedicated legacy environment first}"   deployment/scripts/fireline_v4_inference.py   --base-model champion/models/fireline_optimized_v3_base.joblib   --recalibrator champion/models/context_recalibrator_v4.joblib   --input deployment/data/inference_input_2025-08-01.parquet   --output outputs/R0-fixture-predictions.parquet
```

Source map: `deployment/` is the inner directory of deployment ZIP; `champion/` is the inner directory of champion ZIP. Compare output by `grid_id,target_date`, not positional order. Stored fixture score tolerance should be declared (initial proposal max abs <=1e-6, alert agreement exact away from a threshold rounding boundary); investigate discrepancies rather than refit.

4. Reassemble annual model-ready tables from the five province partitions **sorted by grid_id, feature_date**, choose the ordered 81 manifest features, cast as legacy trainer did, and filter eligibility. This is replay staging, not mutation of canonical partitions. Predict in batches with fixed weights.
5. Temporal context must be reconstructed with the archived binary detection-day 7/14/30d rule, using target 2023 and optimized validation/test history as the source script did; do not replace it with detection-count neighbor features from spatial evaluation. Preserve missing-history behavior for R0 and document it separately for B0.
6. Recompute metrics/subgroups/Recall@K from replay predictions; record environment, commands, model/input/output hashes and tolerance deltas. Then prediction-only spatial verification can use saved spatial models and the separately documented 21-feature contract. Raw spatial row-level scores were not found in the champion ZIP, so archived aggregate PR-AUC cannot yet be independently checked.

Proposed prediction-only resource cap: **2–4 CPUs, 8 GiB RAM, 0 GPU, 30 minutes**, scratch up to 10 GiB. Estimate only; measure actual peak RSS/time in replay. Existing checks use at most two DuckDB threads. Do not terminate other users' jobs.

## Eventual exact historical training replay — plan only

Missing prerequisites must be satisfied first. Dedicated replay environment should resolve archived requirements (optimized sklearn 1.8.0 versus pilot 1.9.0 and other booster versions); candidate Python version must be validated before installation. CPU/RAM budget and any re-execution of historical Optuna trials require owner/advisor review. Never execute release finalizers against archived paths.

Stage a replay `full-domain/` workspace with this explicit input map:

| Path expected by original scripts | Verified or expected source |
|---|---|
| `inputs/target_2021.parquet` … `target_2025.parquet` | Target copies in subset ZIP match processed catalog SHA |
| `inputs/fireline_static_hazard_features.parquet` | Archived static copy; verify catalog SHA when staging |
| `data/raw/master_grid/kalimantan_grid_0p1deg.csv` | Downloaded master grid SHA verified |
| `weather_csv/fireline_era5_land_full_4691_2020.csv` … `2025.csv` | Eight annual CSVs listed in raw archive; only these six needed by optimized script; not downloaded now |
| `data/processed/predictions/{validation,test}_predictions.parquet` | **Full-domain-v1** ZIP prediction files containing `probability`; optimized ZIP's same-named files have a different contract |
| `scripts/prepare_full_domain.py`, `build_challenger_features.py`, `train_optimized_challenger.py` | Copies from optimized ZIP |

Exact historical order after staging, **not run in Phase 0**:

```bash
cd .local/replay/R0-historical-reproduction/full-domain
"${FIRELINE_PYTHON:?Resolve and review dedicated legacy environment first}" scripts/prepare_full_domain.py
"${FIRELINE_PYTHON:?}" scripts/build_challenger_features.py
OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=8 FIRELINE_OPTUNA_TRIALS=12   "${FIRELINE_PYTHON:?}" scripts/train_optimized_challenger.py
```

The first script writes the 63-feature manifest; the second writes the 81-feature contract at `reports_challenger/feature_manifest.json`. A direct model-ready replay may stage canonical 81-feature annual tables and this manifest instead, but must still stage baseline probabilities correctly. Do not append 18 features to the packaged already-81-feature manifest. That direct path reproduces model training inputs, not upstream raw feature engineering.

The original trainer reruns the historical 12-trial search and all candidate learners/blends, ranker calibration and selection; this is a historical replay, **not authorization for any new search**. A fixed-best-parameter replay would be a separately identified deviation, not exact unmodified R0. Posthoc context fit and spatial training have their own input roots and scripts; they may be scheduled only after base replay verification and separate review.

Seeds/settings read from code: random_state=42; Optuna TPE seed=42; negative downsampling keeps all positives + ~8% negatives with seed 42+target_year; folds 2021→2022 and 2021–2022→2023; max eight learner threads; XGB histogram max_bin=128. Validation 2024 reused as described in leakage report. Historical candidate fit timings: XGB ~324 s, LightGBM ~159 s, ranker ~233 s; spatial context run metadata ~273 s. These are **archived timings**, not performance measurements on this server and exclude all preprocessing/search/explainability costs.

Proposed reviewed budget for one full historical replay: **8 CPUs, 32–64 GiB RAM, 0 GPU, up to 4 hours**, 20–40 GiB scratch. Estimate, not a promise; stop for review if exceeding the approved budget. New architecture/tuning is outside R0.

## Independent evaluation before B0/E01

Freeze 2025 as development history. Decide a truly independent newer period with usable target observation coverage and/or independent spatial domain before optimization. The standalone 2026 raw export is partial January–May and detection-only; do not designate it an untouched operational holdout merely because it is newer. Use all-year/season coverage appropriate to the scientific question.

Design rolling development folds with fold-local climatology/transforms, label-availability-aware purging, OOF base predictions for recalibration, independent threshold selection, and a fixed daily alert budget. Define spatial buffers/allowed neighbor context, unknown-history subgroup, K/tie handling, missing-observation exclusions, and uncertainty estimates before selecting models. No such experiment executed here.

Next: advisor review this plan and missing-source list; recover blockers; approve prediction-only R0 first. Phase 0 stops with the PR open and unmerged.
