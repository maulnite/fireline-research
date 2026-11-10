# Decision log

| ID / tanggal | Keputusan | Dasar / status |
|---|---|---|
| D001 / 2026-11-10 | Repo private milik akun personal maulnite; tanpa open-source license | Instruksi owner; hak data/IP tim belum ditinjau |
| D002 / 2026-11-10 | Legacy immutable; source URLs/checksums dan authored summaries di Git | Bootstrap owner; data/log/export lokal ignored |
| D003 / 2026-11-10 | Phase 0 tanpa training/tuning/GPU; PR tidak auto-merge | Mandatory STOP criteria |
| D004 / 2026-11-10 | 2025 frozen historical development benchmark | Handoff menyebut reuse; bukan independent test |
| D005 / 2026-11-10 | Pisahkan observed anomaly, verified fire, response dan prediction | Target/product semantics owner |
| D006 / 2026-11-10 | Gunakan gh-orie untuk operasi GitHub | Klarifikasi eksplisit owner pada 2026-11-10 |
| D007 / 2026-11-10 | Belum membuat pyproject atau model code | Audit dahulu; environment legacy belum diketahui |
| D008 / 2026-11-10 | Local repo memakai cwd or-fireline | Workspace bersih selain bootstrap; remote fireline-research tidak ada |

Setiap keputusan baru wajib mencatat evidence, ketidakpastian dan implikasi; jangan rewrite klaim historis tanpa provenance.

## Phase 0 decisions — 2026-11-10

- D009: Gunakan subset ZIP target/FIRMS copies untuk crosschecks setelah SHA identik terhadap processed catalog; tidak mengganti data atau mengasumsikan provider-native completeness.
- D010: Audit memakai venv lokal DuckDB 1.4.3/PyArrow 22.0.0, karena project orie tidak menyediakan bin/python; shared packages tidak diubah. Model runtime belum dipilih/resolved.
- D011: Checkpoints dan 25 partisi (~1,8 GB transfer scope) diunduh setelah mengecek disk; weather multi-GB/backup tidak diunduh. Master grid dan small raw FIRMS export ditambahkan untuk bounded provenance checks.
- D012: Full R0 raw reproduction BLOCKED; stored-score verification COMPLETE; model inference deferred untuk staging/environment/review. Temporal dan spatial context contracts wajib dilaporkan terpisah.
- D013: Git HTTPS audit push memakai ephemeral helper `gh-orie auth git-credential`; tidak mengubah global helper atau authentication state.
- D014: Original bootstrap dan seluruh team docs/data/model/log tetap lokal/Drive; Git hanya authored summaries, metadata, source IDs/checksums dan audit scripts. PR terbuka untuk owner/advisor; jangan merge otomatis.

## R0-B authorization and protocol — 2026-11-10

- D015: Owner conditionally accepted Phase 0 as artifact/data audit and authorized **R0-B stored-model prediction replay only**. Generalization remains uncertified; no retraining/refitting/optimization authorized.
- D016: Branch `r0/stored-model-inference-replay` descends from Phase 0 commit `0a56230`; use a stacked PR against `phase0/artifact-and-data-audit` while PR #1 remains unmerged.
- D017: Dedicated local managed Python 3.12.12 / venv and hash-locked dependencies; no shared environment changed. Temporal logistic metadata is sklearn 1.8.0; base bundle also embeds sklearn 1.9.0 objects. Capture warnings and judge prediction parity, without altering weights.
- D018: Fixture runs original deployment predictor. Full replay preserves original float32 learner blending and original temporal `design()`/`add_history_context()` functions. Do not feed archived scores into base predictions or substitute raw scores for baseline probabilities.
- D019: Initial 8 GiB virtual-address cap caused runtime crashes before prediction; imports without it mapped ~9 GiB while using ~235 MiB RSS. Separate the 32 GiB address-space ceiling from an 8 GiB RSS watchdog and two-CPU affinity. Scientific parameters/tolerances unchanged; diagnostics retained.

## R0-B acceptance and R0-C planning — 2026-11-10

- D020: Owner accepted stored-model reproduction. Commit `0efb34f` tightens final PASS to zero base/champion float32 mismatches and zero daily Top-K captured-positive mismatches. Existing four tests, full replay, unchanged output/report hashes and injected-failure checks are recorded in `reports/r0b/pass_gate_hardening.json`; no fitting.
- D021: Prepare PR #1 then #2 for sequential merge, retaining commit history. Keep #2 based on Phase 0 until #1 is actually merged; then retarget to main and inspect scope before a merge commit. Current request is preparation; no merge executed. Readiness snapshot/runbook: `reports/review/`.
- D022: Prepare R0-C on separate branch using verified model-ready 81-feature partitions, not a raw rebuild. Plan ID `R0-C-20261110-01`; hashes, original search/fit scope and limitations are frozen in `configs/r0c/plan.json` and `reports/r0c/execution_plan.md`. No training/HPO permission follows from R0-B acceptance.
- D023: Candidate R0-C dependency lock is metadata-resolved only. Mixed sklearn producer metadata (1.8.0 temporal, 1.9.0 embedded base objects) requires an explicit runtime-contract decision before training. Prediction parity does not establish training-runtime provenance. Proposed 8 CPU / 64 GiB / 4-hour / 40 GiB scratch budget and numerical tolerances require review; aggregate resource enforcement remains a launch prerequisite.

## R0-C authorized execution attempt — 2026-11-10

- D024: Owner accepted the plan and approved Python3.12.12/sklearn1.8.0 plus8CPU/64GiB aggregate RSS/4h/40GiB scratch/0GPU, original12 trials/31tree+2isotonic+1logistic fits only after all preflights. Retain mixed producer-version limitation; no scientific-contract changes or2025-based optimization.
- D025: Executed specifically authorized merge commits PR #1 `a2f9fd7` then PR #2 `9a9c766`, checking reviewed heads/diffs/main between steps and preserving all five original commits. PR #3 retargeted to main, unchanged reviewed diff, remains open. Result PR stacks separately on the plan branch.
- D026: Isolated install/native smoke and6 watchdog tests passed. Actual guarded staging failed CPU_AFFINITY_ESCAPE at0.9563s, before workspace creation. Followed explicit Critical stop: BLOCKED_PRETRAINING, zero fits/trials, no retry/workaround. All39 source hashes rechecked unchanged. Exact thread/mask/root cause unresolved; annual staging/value/order checks and READY_TO_TRAIN freeze uncompleted. See `reports/r0c/execution_report.md`.

## Affinity diagnosis and staging-only retry — 2026-11-10

- D027: Owner accepted failed attempt01 and authorized diagnostics/correction/tests plus staging only; no training, Optuna or fitting during this task. Keep01 immutable and use new attempt R0-C-20261110-02-STAGING.
- D028: Stable PID/TID affinity observations and observational native call trace identify DuckDB1.4.3 default-connection TaskScheduler pinning during package import. Configure bounded default connection through _duckdb before importing duckdb, threads2/memory1GB/pin_threads off; no dependency/scientific contract changes, repinning or limit increase. OpenMP attribution unsupported and rejected for this causal probe.
- D029: Separate stale-snapshot-after-poll false orphan race corrected with fresh descendant snapshot; identity birth times checked around affinity read, vanished/reused tasks classified separately. Real stable escapes remain fatal.12 watchdog tests and7 comparison tests pass; kernel-quota/sampling limitations unchanged.
- D030: Corrected guarded staging and exhaustive verification pass:8.565.766 rows,762.353.174 cells, zero value/null/order/target mismatch, source dtypes and19 read-only file hashes preserved. Initial verifier's all-float32 assumption corrected to exact source dtype without changing any data/tolerance; source2022–2025 contains62float64+19float32 features. Stop for technical review; no training result or READY_TO_TRAIN claim. RCA/evidence in `reports/r0c/affinity_diagnostics/`.

## Final readiness and historical training03 authorization — 2026-11-10

- D031: Owner accepted PR #5 and authorized sequential merge commits for PR #3/#4/#5, final readiness and original historical pipeline after every check passes. Reviewed heads/diffs verified; merge commits40476b1 /2faf45c /fe6d3e2 preserve all four original plan/execution/remediation commits. Prior artifacts/evidence remain immutable.
- D032: Eight-CPU native workload readiness PASS (stored learner prediction and SHAP, BLAS/SciPy/DuckDB/XGBoost/LightGBM/Arrow, no fitting), zero affinity events; three low-cost scaled enforcement checks PASS for aggregate RSS, wall and scratch with eight-CPU affinity. Approved mixed sklearn1.8/1.9 provenance warnings recorded. Resource/capacity,39 source hashes,19 staged hashes,81-feature ordering and locked environment revalidated.
- D033: Reserve R0-C-20261110-03-TRAIN with19 independent immutable copies of verified staging02. Freeze a new READY_TO_TRAIN manifest before launch. Execute original12-trial/31-tree/2-isotonic/1-logistic recipe once under8CPU/64GiB RSS/4h whole pipeline/40GiB scratch/0GPU. sys.setprofile only observes outer fit calls; no estimator patches or methodology changes. Stop after comparison/results PR; no2025 optimization or B0/new experiments.

## Historical training03 result — 2026-11-10

- D034: All readiness gates passed; immutable READY SHA1769624d03e91e710f3245bee16aa6e6eb2197600efb491cfaf5fd4a2abd5ce9 frozen before one original pipeline run. Exactly12trials/31tree/2isotonic/1logistic fits complete,1789.419s, peak14.612GiB aggregate RSS/4.519GiB scratch,8CPU, zero affinity events and no resource violations. All60 prior input/model/fixture/staging hashes,19 new independent copies, environment/frozen code and53 previous evidence files match after execution.41 external artifacts/logs/markers frozen read-only; datasets/weights/raw logs remain outside Git.
- D035: Trials/objectives, selected0.5XGB+0.5LightGBM and three native booster hashes match; both isotonic knot arrays and base raw predictions match. Calibrated base values/threshold differ, yielding1205alert disagreements in2025 and1608in2024.12ranker-containing candidate AP values differ; winner unchanged. Current runtime1.8 public prediction from loaded historical calibrator also does not recreate archived calibrated outputs. Fixed-state interpolation probes do not isolate the producer discrepancy; no unsupported sklearn/SciPy or fit-time-knot attribution. Temporal5score-bit mismatches <=4.657e-10, zero alert/daily capture disagreements. Overall PIPELINE_COMPLETED_WITH_UNRESOLVED_NUMERICAL_DISCREPANCIES, not full parity.
- D036: Corrected evaluation-only archive path resolver after a documented failed comparison; retained failed report and incomplete/negative diagnostic evidence. No training retry, extra model fit, tolerance change or methodology adjustment. Temporal legacy baseline CSV retains hardcoded old base threshold and must be distinguished from new base operating point.2025 remains development benchmark, limitations retained. Dedicated results PR and STOP_FOR_TECHNICAL_REVIEW; no B0, further training, new model selection or automatic merge.

## R0-C review acceptance and final forensic closure — 2026-11-10

- D037: Owner accepts historical procedural reproduction03; retain unresolved numerical discrepancies and never claim full numerical parity. Authorizes bounded prediction-only follow-up04, proposed B0 evaluation protocol and README improvement only. PR6 remains open; no merge authorization inferred from technical acceptance. Separate branch/PR stacks on its reviewed head ec57029.
- D038: Forensics04 main68.483s plus one pre-recorded, evidence-driven float32 convex-interpolation addendum20.464s, under2CPU/8GiB/1200s total/40GiB scratch/0GPU. Zero fits,165immutable hashes verified before/after (166including new derived cache), guards PASS.24current candidate AP values exactly reconstructed;2025alert additions1205=1085unchanged-score threshold effects+120score-and-threshold effects. Convex arithmetic partially mimics plateau/tie changes but does not reconstruct all archival scores/AP; no canonical repair or threshold/tolerance change. Four official sklearn1.9 prediction/serialization methods match local1.8 AST. Producer-level cause remains unresolved; close investigation with limitations retained.
- D039: Propose B0-PROTOCOL-20261110-01: as-of24–48h predictive issue contract, expanding temporal evaluation, training-only preprocessing, buffered province transfer, coverage-aware new-hotspot recall and fixed operational Top-K, with forecast-vintage evidence and prospective holdout registration. All choices are proposed and execution/data gates pending; no B0 fit or HPO authorized. Refresh root README to reflect accepted history/current limits with local SVG/navigation; no public-license or visibility change.
