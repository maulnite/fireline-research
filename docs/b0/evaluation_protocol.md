# B0 Verified Baseline — proposed evaluation protocol

**B0-PROTOCOL-20261110-01 · PROPOSED_NOT_EXECUTED · untuk review Orie/advisor.**

Dokumen ini mengusulkan kontrak evaluasi baru. Tidak mengizinkan training, fitting preprocessing/calibration, acquisition berbiaya, atau deployment. [Machine-readable proposal](../../configs/b0/evaluation_protocol.proposed.json). R0-C diterima sebagai historical procedural reproduction dengan numerical discrepancies tetap terbuka; B0 tidak mewarisi klaim generalisasi atau izin eksekusinya.

## 1. Estimand, issue time, dan observability

- Unit: canonical Kalimantan grid 0,1° × issue day; canonical grid IDs/geometry/version di-hash. Outcome tetap eligible VIIRS NOAA-20 thermal anomaly pada target day, bukan verified fire, ignition, severity, atau dispatch instruction.
- **Usulan issue time: 00:00 UTC pada feature date D**, target calendar UTC D+1, interval `[D+1 00:00, D+2 00:00)`, lead24–48jam. Ini usulan yang memerlukan persetujuan operasional dan verifikasi timezone/acquisition-date target. Jangan mengasumsikan calendar legacy sudah UTC. Perubahan issue/target contract harus diregistrasikan sebelum hasil dilihat.
- Setiap feature record wajib mempunyai event/valid time, publication/availability time, source/version dan checksum. Syarat `available_at <= issue_time`; feature event time juga tidak boleh melewati issue time kecuali **forecast** yang sudah diterbitkan. Provider init time saja tidak membuktikan publication/availability. Download masa kini bukan bukti availability historis.
- Historical full-day weather/hotspot pada hari D tidak tersedia saat issue00:00D. Jangan langsung menganggap81legacy features sebagai B0-valid. Lag/rebuild/exclude hanya melalui manifest B0 terpisah dan review; canonical data tidak ditimpa. Data hari D−1 pun perlu bukti publication latency, bukan asumsi lengkap.
- Label outcome boleh matang setelah issue time, tetapi harus tersedia sebelum dipakai untuk fitting. Missing satellite observation adalah **unknown**, bukan negative. Tetapkan bukti coverage per grid-day, detection processing, maturity lag, censoring dan revision policy. Global observation proxy saja tidak cukup untuk label observability fisik atau klaim new-hotspot. Bila coverage belum bisa diverifikasi, evaluasi diberi status proxy/limited dan scientific gate tetap blocked.

## 2. Temporal validation yang diregistrasikan

Semua rentang berikut berdasarkan **target_date**, inclusive. Jangan random-row split.

| Fold | Estimator/preprocessing training | Reserved calibration diagnostics | Operating-point set | Out-of-time evaluation |
|---|---|---|---|---|
| T1 | 2021-01-01–2021-09-30 | 2021-10-01–2021-11-30 | 2021-12-01–2021-12-31 | 2022-01-01–2022-12-31 |
| T2 | 2021-01-01–2022-09-30 | 2022-10-01–2022-11-30 | 2022-12-01–2022-12-31 | 2023-01-01–2023-12-31 |
| T3 | 2021-01-01–2023-09-30 | 2023-10-01–2023-11-30 | 2023-12-01–2023-12-31 | 2024-01-01–2024-12-31 |

Per boundary, purge rows whose target interval overlaps the next partition or whose label maturity exceeds that partition's model-freeze time. Earliest operating/evaluation dates may move forward by a **predeclared, evidence-based maturity embargo**; record exclusions and hashes before execution. No retroactive choice from metric results. Purging the entire30-day causal lookback is not automatically necessary: genuinely available past observations may be used, while future/held-out labels may not.

No early stopping or HPO in the proposed baseline. Freeze each fold's model and learned preprocessing before its reserved later partitions. Primary baseline uses uncalibrated probabilities; the calibration segment supplies reliability diagnostics only, with no calibrator fit. A future calibration arm would require a separate approved specification using this reserved segment, without refitting/choosing on operating/evaluation data. A secondary threshold, if needed, is selected once on the operating-point set using a reviewed alert-cost criterion; fixed daily Top-K is primary and needs no fitted threshold.

2022–2024 are already-inspected historical development years, even with better split hygiene. **2025 is historical development benchmark only:** one frozen comparative report after protocol/model freeze; never independent-test certification or a new hyperparameter/feature/weight/threshold selector. Report all folds separately; macro/weighted summaries and pooled OOF metrics have different meanings, especially AP across fold score scales.

An actually independent test requires an owner/advisor-held registration, future labels and predictions logged before outcomes. **Proposed future window: target2027-01-01–2027-12-31**, subject to feasibility and explicit approval. Model/data cutoff, embargo, prospective forecast capture and outcome access quarantine must be fixed beforehand. No claim that this future dataset exists or is currently verified. Monitor ingestion/availability without using held-out outcome metrics to change the model; wait for label maturity before unsealing.

## 3. Leakage-safe preprocessing and fixed baselines

- Build raw as-of feature lineage first. Keys, calendar boundaries, missingness and admissibility are checked before fitting. A fold-specific feature allowlist rejects unavailable/full-day-D weather, post-issue FIRMS detections, future rolling/neighbors, target-derived features and undocumented hindsight products.
- Fit medians, scaling, categorical vocabulary, climatology/anomaly statistics and any learned aggregation **only on the fold training partition**. Freeze parameters for all later partitions. No pooled2021–2023 climatology in a fold evaluating2022. Target encodings require past-only/OOF construction if ever proposed; excluded from this baseline.
- Preserve missing-feature indicators. Unknown history/coverage stays distinguishable from observed zero. Deterministic rolling/neighborhood features use only as-of admissible events; no centered window, forward fill from future, or train/evaluation concatenation that makes unavailable labels visible. Static land cover also requires a documented release/vintage available by issue time.
- Proposed learned baseline: one regularized logistic regression, fixed `C=1`, L2, `solver=lbfgs`, `max_iter=1000`, `tol=1e-4`, `class_weight=None`, seed42; training-only numeric median imputation + missing indicators + standardization, with a reviewed feature allowlist. No estimator/preprocessing implementation or fitting is authorized by this document. Failure to converge is a reported blocker, not permission to tune.
- Comparator references: training-only prevalence and documented as-of recent-observation ranking, with unknown-coverage policy fixed first. Historical stored champion remains a separately labeled legacy reference; it does not become leakage-safe by relabeling it B0. Comparator definitions/fit counts and environment must be frozen before execution.
- Do not use the contaminated81-feature materialization to certify corrected preprocessing. If required raw inputs, fit-time statistics or vintages cannot be recovered, a narrower auditable allowlist requires explicit review; no silent substitute.

## 4. Spatial generalization

Use five leave-one-province-out outer folds, intersected with the temporal windows above. Hold out **all dates** of the evaluation province from estimator, preprocessing, calibration and operating-point fitting. Proposed geodesic buffer50km removes training/calibration/operating grid cells close to the held-out province's grid footprint. Freeze geometry, CRS/geodesic method, assignments and removals before metrics; do not tune buffer width from outcomes. Report retained counts and support after buffering.

Primary **strict transfer** forbids held-out/buffer labels in fit-time aggregation and inference-time local/neighbor history. Mark unavailable context rather than fabricate zero detections. A distinct **operational transfer** evaluation may use held-out past observations only when their publication times prove they were available at issue; label it separately. This distinction prevents an apparent spatial holdout from recovering held-out labels through history.

Full-domain primary alert budget is235/day. For each held-out subdomain, freeze a domain-size-based budget `ceil(235*N_domain/4691)` before outcome inspection; report the actual budget and candidate count. These separately trained spatial folds are not one deployable235-alert policy. Include per-province AP/ROC/Brier and new-hotspot recall; no claim of geographic independence merely from random grid holdout. Temporal23-feature and spatial21-feature legacy recalibration contracts stay outside this new baseline contract.

## 5. New-hotspot and response channels

Predeclare7-day history and20km geodesic neighborhood, strictly ending at issue time. Report positives in: (a) same-grid recent detection, (b) nearby-only recent detection, (c) no known local/nearby detection, and (d) insufficient historical coverage/availability. A no-history claim requires enough verified observation opportunity across the local/neighborhood window; otherwise assign unknown. “New-hotspot” remains a detection-history category, never confirmed ignition.

For each group report support, observed positives, coverage, threshold precision/recall and **capture under the same global daily Top-K selection**. A subgroup-specific Top-K, if shown diagnostically, is a separate policy/budget and cannot be substituted for subgroup recall under the global policy. Report sensitivity at14/30days only if registered before fitting; no best-window selection.

Keep active-response separate: observed recent hotspots support current situational awareness. Predictive/preventive scores refer to future target windows. A preventive-only slice excluding known active local/nearby detections can be reported as a separately frozen policy; do not add its budget to response alerts without operational approval. Features may use past history only under the declared availability contract.

## 6. Operational ranking, metrics and uncertainty

- Primary: daily **Recall@235**, micro captured positives / observed positives over evaluation days. Report positive-day macro recall as a separate statistic. Secondary fixed K10/25/50/100; ties resolve score descending, grid_id ascending. Freeze float dtype and comparison semantics.
- Rank **all scoreable grids using issue-time information**; never filter the alert pool using future label observability. Scoreable count below K means `min(K,N)` and an explicit shortfall. Outcome-unknown alerts still consume budget. Report observed-label precision@K, fraction of alerts with unknown outcomes, and known-positive yield per total alerts separately; never score unknown outcomes as negative.
- Zero-positive-day recall is undefined, excluded only from positive-day macro recall. Report these days, selected counts and unknown-label support. One-class ROC-AUC is undefined, not zero. Include AP (explicit definition of PR-AUC), ROC-AUC, Brier, reliability bins, precision/recall, prevalence, alert counts, inference latency and input availability. Separate raw/calibrated probabilities if a calibration arm is later approved.
- Report per fold/year, month/season, province, coverage stratum, history group and forecast lead. Compare paired models on identical days/candidate pools, and report availability-driven exclusions. No outcome-based choice of the better weather arm or subgroup definition.
- Proposed uncertainty: paired7-day moving-block bootstrap,2000replicates,seed42; no model refitting. Report sample counts, effective blocks and rare-positive uncertainty. Spatial summaries account for shared dates/provinces; only five geographic units do not justify treating millions of rows as independent evidence.
- Freeze any adoption/non-inferiority margins with the advisor before execution. Do not require matching historical scores on a different availability/split contract, or invent a promotion threshold after seeing results.

## 7. Weather forecasts: evidence before claims

Maintain separate **retrospective realized-weather reference** and **forecast-available-at-issue** evaluations. The former cannot certify deployment readiness. For the latter, require per forecast: provider/model/version, initialization, publication/availability, ingestion timestamp, issue timestamp, valid start/end, lead, units, grid/interpolation version, archive object ID and SHA. For daily accumulations/means, the valid period must equal the target/feature period specified in the feature manifest; no inadvertent full-day realization or future rolling total.

Join on the latest eligible forecast whose availability is no later than issue, using a **predeclared provider/run/lead policy**, not the best retrospective forecast. Missing runs/variables remain explicit; a fallback must be specified and verified before execution. Do not silently replace missing forecasts with ERA5-Land observations. Audit revised hindcasts versus as-issued forecasts and whether archived publication timestamps really exist.

Existing GFS/IFS parity-pilot lineage is a starting reference, not proof of complete historical forecast availability or equality with champion training features. No provider schedule, lead inventory, access permission or archive completeness is certified by this proposed protocol. If as-issued weather archives cannot be verified, the forecast-consistent arm is **BLOCKED**; a separately approved non-weather baseline may still be proposed, with changed scope clearly stated.

## 8. Blocking prerequisites and stop criteria

| Gate before any B0 fit | Current status / required evidence |
|---|---|
| Owner/advisor approve protocol, issue time, feature/model contract and resources | **Pending**; this proposal grants no execution permission |
| Target timezone, per-grid observation opportunity, maturity/revision policy | **Not verified sufficiently** for new-hotspot or unknown-negative claims |
| Recover/rebuild as-of raw features and training-only climatology/preprocessing | **Blocked for full legacy feature scope** by unresolved raw lineage; reviewed narrower scope is a decision, not automatic fallback |
| As-issued forecast archive, publication/latency and valid-period coverage | **Not certified**; pilot is not full evidence |
| Freeze temporal/spatial assignments,50km buffer, history20km and feature hashes | Proposed only; manifests must be generated and reviewed |
| Register and quarantine genuinely independent future holdout | Proposed2027 window; not yet an acquired/verified test |
| Isolated environment, serialization/float32 tests, no-fit smoke, capacity/resource guard | Requires B0-specific readiness and immutable execution ID; R0-C approval is not inherited |
| Fixed fit count, compute/scratch/time budget and adoption margins | Pending separate execution plan; no HPO or automatic retry |

Every approved future run must record environment/code/config hashes, source/vintage lineage, excluded rows, fits, parameters/seed, resource use, scores and frozen predictions. Preprocessing/availability/split/label failures stop execution. Scientific or model changes require a new reviewed manifest. **Stop here for review; no B0 or new-model training has been performed.**
