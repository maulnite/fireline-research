# R0-B — Historical Stored-Model Prediction Replay

Tanggal: 2026-11-10 UTC. Experiment ID **R0-B-20261110-01**. Run result **PASS**. Source baseline: Phase 0 commit `0a56230e3792b9275b2c858b27186fb68afb8ae5`. Runtime report file last-written timestamp (filesystem UTC): `2026-11-10T10:12:51.744145+00:00`.

Owner conditionally accepted Phase 0 only as artifact/data integrity audit and explicitly authorized R0-B inference/evaluation. No training, calibration refit, hyperparameter search, optimization, model saving or GPU job was performed. The 2025 data remain a **frozen historical development benchmark**, not an untouched independent test or evidence of operational/generalization validity.

## Outcome

- Archived **4,691-row fixture passed first** through unmodified historical `FirelineV4Predictor.predict()`. Max score difference from archived champion: **5.96046447753906e-08** at frozen absolute tolerance **1e-6**, relative tolerance **0**; zero missing/extra keys, invalid scores, tolerance violations, or alert mismatches. The separate archived deployment output matches exactly (max difference 0).
- Full replay covers **1,712,215 rows**, **4,691 grids**, **365 target dates**, **12,492 positive grid-days**. Comparisons are joined on `grid_id + target_date`, not row order; duplicate/null keys and label mismatches are rejected.
- All **1,712,215 base raw scores** match archived float32 base scores exactly. All **1,712,215 champion scores after float32 serialization** match archived champion scores exactly. The replay's unrounded float64 score differs from archived float32 by at most **2.98007928334343e-08**. No tolerance violations.
- Alerts match **100%**: **30,980 alerts**, TP **5,869**, FP **25,111**, FN **6,623**. Threshold retained from model: **0.077673099503230578**. No threshold selection/refitting.
- All **2,555 day × K** captured-positive comparisons agree with the stored reference. Four targeted tests passed: key-order invariance/missing-key failure, duplicate rejection, current/future-target exclusion in original context, and tied-score AP/ROC/Brier math.

## Metrics and explicit tolerance

PR-AUC below means **average precision**, not trapezoidal PR area. Scores used for main replay metrics retain original float64 recalibrator output; serialized-float32 metrics/reference are recorded separately in JSON. Precision/recall use the stored threshold, independently of fixed Top-K budgets.

| Metric | R0-B replay | Archived float64 report | Absolute delta | Allowed absolute delta |
|---|---:|---:|---:|---:|
| pr_auc_ap | 0.226861553362262 | 0.226861553362261 | 5.55e-16 | 1e-07 |
| roc_auc | 0.934861569170387 | 0.934861569170387 | 0 | 1e-08 |
| precision | 0.189444803098773 | 0.189444803098773 | 0 | 1e-12 |
| recall | 0.469820685238553 | 0.469820685238553 | 0 | 1e-12 |
| brier | 0.00628334838451012 | 0.00628334838451009 | 3.82e-17 | 1e-10 |

All metrics also pass the declared tolerances versus the archived float32 row-level reference. See [full comparison](full_2025_comparison.json) for both references, base raw ranking metrics, confusion counts, coverage and score deltas. Agreement with the report at floating-point precision is a prediction reproduction result, not a new benchmark improvement.

## Daily Recall@Top-K

For each target date, sort score descending and `grid_id` ascending to resolve ties; select exactly K eligible grids. Micro recall is all captured positives / all yearly positives. Macro recall averages daily recall across **335 positive days**; **30 zero-positive days** are excluded from that mean and retained in daily results with null recall. All 365 days still consume the same K alert budget.

| K per day | Annual alerts | Captured positives | Micro recall | Macro recall on positive days | Days with capture disagreement |
|---|---:|---:|---:|---:|---:|
| 1 | 365 | 109 | 0.872558% | 3.228038% | 0 |
| 5 | 1,825 | 339 | 2.713737% | 9.020792% | 0 |
| 10 | 3,650 | 532 | 4.258726% | 11.797716% | 0 |
| 25 | 9,125 | 977 | 7.821005% | 15.392353% | 0 |
| 50 | 18,250 | 1,619 | 12.960295% | 20.875080% | 0 |
| 100 | 36,500 | 2,629 | 21.045469% | 28.177697% | 0 |
| 235 | 85,775 | 4,591 | 36.751521% | 42.367655% | 0 |

K=235 equals ceil(4691×5%) and reproduces historical top-5% recall. K values were fixed in the run config before replay, not selected for performance. [Daily machine-readable results](daily_top_k.json) preserve every date/K comparison. This verifies captured-positive counts; identical ranking membership among any tied nonpositive grid rows is not separately asserted.

## Faithful temporal reconstruction

The temporal model has **81 ordered base features + a 23-column context design**. The separate spatial-holdout 21-column recalibrator was neither staged nor loaded. The original deployment model-version string containing `spatial-verified` is retained in its fixture output as historical metadata; it is not a new spatial-validation claim.

Fixture: import the original inference-only module under a non-main module name and call its original predictor. Full replay: copy the five canonical 2025 model-ready province partitions unchanged, filter target eligibility, cast the ordered 81 inputs to float32 as the original trainer did, predict each selected stored learner, cast each learner output to float32, and use the original 50:50 blend. Then call the **original temporal `design()` function**, followed by the stored logistic `predict_proba()` without any fitting. The deployment path accumulates float64 learner values, whereas historical training/reporting cast learner outputs first; preserving both paths explains the tiny fixture difference while full historical score serialization matches exactly.

Context uses the **original `add_history_context()`** loaded by AST, not an alternative history/count implementation. Inputs are target-2023 keys/labels and eligible optimized validation/test keys/labels; probability columns are not read for context. Its original same-grid and 3×3-neighborhood **binary detection-day** history for 7/14/30 days excludes the current target date. Rebuilt six context columns match all fixture keys exactly; see [context verification](context_verification.json). Full skinny historical label context fits within the measured memory budget; the 81-feature model matrix is never materialized for the full year at once.

Legacy missing-history zero filling and the global observation-availability proxy are preserved only for faithful reproduction. They do not certify observed negatives or causal new ignitions. No new raw data were substituted. Archived optimized raw scores are used as **comparison references only**, never as learner inputs or as substitutes for a baseline `probability` column. The stored ensemble selects only its XGBoost/LightGBM learners; no baseline-probability reconstruction or spatial model is part of this run.

## Environment and safeguards

Dedicated **Python 3.12.12** under `.local/r0b/python/`, venv `.local/r0b/venv/`, cache `.local/r0b/uv-cache/`. `include-system-site-packages=false`; shared environments were not modified. Hash-locked [requirements](../../configs/r0b/requirements.lock) include NumPy 2.3.5, pandas 2.2.3, PyArrow 21.0.0, sklearn 1.8.0, SciPy 1.16.3, XGBoost 3.0.5, LightGBM 4.6.0, joblib 1.5.3 and DuckDB 1.4.3; all installed packages, transitive pins and binary hash are in [environment evidence](environment.json). `uv pip check` passed.

sklearn 1.8.0 matches the temporal logistic model metadata. Base-bundle deserialization records these mixed-version warnings:

- Trying to unpickle estimator LabelEncoder from version 1.9.0 when using version 1.8.0.
- Trying to unpickle estimator IsotonicRegression from version 1.9.0 when using version 1.8.0.
- Trying to unpickle estimator IsotonicRegression from version 1.9.0 when using version 1.8.0.

No warning was suppressed or repaired by refitting or changing weights. The selected prediction path empirically reproduces both fixture and all 2025 scores. This is **observed compatibility for this path**, not a guarantee of compatibility for every object or future sklearn operation. The LabelEncoder and isotonic objects are retained in the bundle; no isotonic `.predict()` is used by this selected 50:50-base + temporal-logistic path. Original producing-environment provenance remains unresolved.

Runtime guards replace relevant estimator training entrypoints with failures, AST helper loading rejects training calls, and staging/replay/tests contain zero `.fit()`/fit-transform/partial-fit calls. Recorded training attempts: **0**. No archived `main()` containing training is executed. Staged files are independent inodes, mode 0444, and SHA-256 is verified before/after inference. No canonical checkpoint/dataset was edited.

Two initial setup attempts crashed before prediction under an **8 GiB virtual-address cap**. Diagnostic imports needed ~9 GiB virtual mappings despite ~235 MiB RSS. The successful protocol retains an **8 GiB RSS watchdog (0.25-second sampling)**, **32 GiB hard address-space cap** and **two-CPU affinity**. Address space is not physical RAM allocation. No score tolerance, weights, ensemble weights or fitted parameter changed. [Setup attempt log](setup_attempts.json) records the discrepancy and remediation; process-local core dumps are disabled in the final runner.

## Resource consumption and hashes

Final end-to-end inference/evaluation process:

- Wall time: **65.346 s**; user CPU: **102.792 s**; system CPU: **7.018 s**.
- Peak RSS: **1,642,463,232 bytes (1.530 GiB)**; CPU affinity `[0, 1]`; no visible GPU. Batch size **65,536 rows**; DuckDB two threads and 1 GB query-memory budget.
- Resource snapshot includes Python/library loading, context reconstruction, prediction, evaluation and hash checks; environment download/install, staging and separate unit-test process are outside this timer. These are measured on this server, not original-training timings or forecasts for another machine.
- Staged inputs: **21 files, 330,985,304 bytes**. Complete [input hashes](staging_manifest.json), [output hashes](output_manifest.json), [model contract/runtime/command](runtime_all.json), [run configuration](../../configs/r0b/replay.json).
- Base model SHA-256: `c5ef2ba3cb8d3f04848d9263b1a94042b230ceaad502f654cfcdbdcf81ee6e1f`.
- Temporal recalibrator SHA-256: `91053247eb8b860f73b0cd0c89d380b9a07500b51281ac0b6ab1ecf0a6caabd8`.
- Full replay Parquet SHA-256: `66d9f4f9d797531fb225b4ddbaaf83160a93eda14899b242991a475ad6f896c7`.

[Repeat check](reproduction_repeat_check.json) records identical prediction-Parquet bytes for the first successful replay and final end-to-end shell reproduction. The earlier runtime/logs are retained privately in `.local/r0b/attempts/first_success/`.

## Executable reproduction

From the repository root, with the same verified Phase 0 source downloads present:

```bash
bash scripts/r0b_environment.sh
bash scripts/run_r0b.sh
```

The environment script uses local-only managed Python and `uv pip sync --require-hashes`. The run script stages verified read-only copies, executes the targeted tests, runs the mandatory fixture gate, then full prediction and evaluation, and generates this report/manifests. For fixture only:

```bash
.local/r0b/venv/bin/python scripts/r0b_stage.py
.local/r0b/venv/bin/python scripts/r0b_replay.py --mode fixture
```

Do not run `--mode fixture` over a completed archival result directory without retaining its reports first: runtime/fixture output files are run products and will be replaced. Original source inputs remain immutable. Missing source files or wrong hashes cause a failure; no automatic substitution/download fallback. Full row-level outputs, context, original scripts, weights and raw logs remain ignored under `.local/r0b/`, not committed.

## Review disposition

**R0-B stored-model prediction replay: PASS.** No unexplained score, alert, label, key or daily captured-positive discrepancy remains within this scope. Mixed sklearn serialization metadata and the original producing environment remain documented limitations. The setup crash was a resource-control issue, not model training or score failure.

Phase 0 scientific concerns persist: reused 2025 benchmark, reused 2024 selection/calibration, spatial contract differences, non-fold-local historical transforms, observation/as-of-time limitations and incomplete raw-source reconstruction. **Full raw historical rebuild remains blocked** by missing upstream evidence; this does not block the completed stored-model replay. R0-B does not authorize retraining, recalibration, new model experiments, deployment or an automatic merge. Stop for owner/advisor review.
