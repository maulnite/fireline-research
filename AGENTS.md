# FIRELINE Research — agent instructions

Owner: Orie. Komunikasi utama bahasa Indonesia. Baca `docs/project-overview.md`, `docs/methodology.md`, `docs/data-lineage.md`, dan `docs/decisions.md` sebelum mengubah kode.

- Phase 0 tetap immutable sebagai audit. R0-B prediction replay telah accepted. Owner kemudian mengizinkan R0-C historical training secara kondisional setelah seluruh readiness checks lulus, dengan kontrak dan batas yang disepakati di bawah; izin ini tidak mencakup B0/eksperimen baru atau GPU jobs.
- Legacy immutable. Pertahankan nama checkpoint asli dalam provenance; jangan menamai eksperimen baru v3/v4/v5.
- Setiap eksperimen punya ID unik, parameter immutable, seed, input/checksum, environment, command, split, metrics, dan artifact paths. Jangan menjalankan eksperimen saat fase belum disetujui.
- Tidak boleh memakai future data. Split berdasarkan target_date bila relevan; audit issue time, weather publication/lead, lag/rolling, neighbors, climatology, dan observability label.
- 2025 adalah benchmark development historis yang telah dilihat berulang; bukan untouched test baru. Satellite-observed anomaly bukan verified fire. Missing observation bukan observed negative.
- Prioritaskan Recall@Top-K per hari dengan alert budget tetap, subgroup dan transfer, bersama PR-AUC/calibration. Pisahkan active-response dan predictive/preventive channels.
- Minta review sebelum costly training, dataset mutation, atau default-branch merge. Jangan merge PR otomatis.
- Repository harus private sampai owner mengulas hak redistribusi, lisensi pihak ketiga, kontribusi tim, dan sensitivitas. Jangan menambahkan open-source license sendiri.
- Gunakan `gh-orie` untuk semua operasi GitHub, akun `maulnite`; jangan gunakan `gh` default. Jangan tampilkan credentials.
- Jangan commit data, weights, ZIP/Parquet/CSV besar, private exports, bootstrap asli, raw logs, atau .env. Gunakan checksum manifests dan source IDs. Review `git status --short` dan ukuran prospective files sebelum staging eksplisit.
- Bukti dari script/config/run metadata/stored metrics mengungguli PM narrative untuk apa yang benar-benar dijalankan. Tulis confirmed/suspected/not tested dan P0/P1/P2; jangan membuat pass/fail tanpa akses.
- Jangan mengubah pekerjaan/proses pengguna lain. Gunakan CPU/RAM/storage bersama secara terbatas. Periksa environment/dependencies; jangan mengganti paket bersama tanpa persetujuan.

## R0-B execution protocol (completed and accepted)

User authorization: stored-model inference replay only (2026-11-10). Read all five `reports/phase0/` reports and `reports/r0b/replay_report.md` before changes. Use `configs/r0b/replay.json` as the immutable run contract, with model/input hashes and pinned isolated environment. Never execute an archived trainer/main, calibration fitting, or parameter search. Original helper functions may be loaded selectively by AST.

Stage independent read-only copies under `.local/r0b/staged/`; keep outputs/logs private under `.local/r0b/outputs/` and `logs/`. Fixture must pass keyed comparison and frozen tolerance before full 2025 replay. Preserve the 23-feature temporal contract and historical float32 blending; spatial 21-feature model is outside scope. Runtime affinity is two CPUs, RSS watchdog 8 GiB; address-space cap 32 GiB accommodates native mappings and is not a RAM reservation.

R0-B PR is stacked on the still-unmerged Phase 0 branch; do not merge either PR automatically. Stop after replay for owner/advisor review. No permission for historical retraining or new experiments.

## R0-C planning handoff (historical)

Owner accepted R0-B technical reproduction and requested stricter PASS predicates, unchanged-evidence verification, sequential merge preparation for PR #1/#2, and an R0-C execution plan. See `reports/r0b/pass_gate_hardening.json`, `reports/review/sequential_merge.md`, and `reports/r0c/execution_plan.md`. PRs remain open; preparation is not merge authorization. Preserve original commits using merge commits when later authorized; retarget PR #2 to main only after PR #1 actually merges.

Read the R0-C plan and `configs/r0c/plan.json` before further work. R0-C is **PLANNED_NOT_EXECUTED**. Read-only input preflight is permitted; isolated training dependency install, annual staging, all fitting and the legacy 12-trial search remain deferred to reviewed execution. Proposed runtime/version contract and compute/tolerances require review. Do not execute archived trainers, `.fit()`, optimization, or calibration refitting now. The verified processed-input 81-feature scope differs from raw-data reconstruction; keep historical limitations and temporal/spatial contracts explicit.

## R0-C execution attempt BLOCKED_PRETRAINING (historical)

Owner explicitly approved the reviewed plan, Python3.12.12/sklearn1.8.0, original12-trial/31-tree/2-isotonic/1-logistic pipeline conditional on ALL preflights, and sequential merge commits for PR #1/#2. These merges are complete, history preserved; PR #3 remains open and retargeted to main. No further merge is authorized by this result-delivery step.

Read `reports/r0c/execution_report.md` and `reports/r0c/execution/attempt_manifest.json`. Environment/native smoke and six guard tests passed, but actual staging triggered CPU_AFFINITY_ESCAPE before workspace creation. Following the owner's explicit Critical stop, no training, retry, scientific-contract workaround, or limit increase was attempted. Exact offending thread/mask/root cause remains unresolved. Do not treat this attempt as READY_TO_TRAIN or substitute old input preflight for missing annual staging verification. Resume only after resolving the blocker and passing all remaining gates; stop current work after the separate execution-result PR. Limits remain8CPU/64GiB aggregate RSS/4h training/40GiB scratch/0GPU. Keep2025 a historical development benchmark; no B0/new modeling.

## Affinity diagnostics/staging only (completed and accepted)

Owner accepted PR #4's blocked status and explicitly authorized diagnosis, the smallest justified resource correction, tests and guarded staging retry, **without training, Optuna or fitting**. This latest restriction governs the current task regardless of earlier conditional training authorization. No merges authorized in this diagnostic task.

Read `reports/r0c/affinity_diagnostics/README.md`. Actual stable escapes were traced to DuckDB1.4.3 default-connection TaskScheduler pinning during package import, not an assumed OpenMP cause. Use `scripts/r0c_duckdb.py` before package import for bounded preparation: threads2/memory1GB/pin_threads off, inherited CPU mask remains enforced. Guard logs exact PID/TID/masks/identities/timestamps and rechecks descendants after poll; real escapes remain fatal. Sampled RSS/scratch limitations persist.

Failed attempt R0-C-20261110-01 and its reports remain immutable. New attempt R0-C-20261110-02-STAGING has verified19 read-only staged files and exhaustive annual equality, with zero affinity events.12 guard and7 comparison tests pass. Stop after separate PR for technical review; no training command or READY_TO_TRAIN claim. Keep datasets/weights/raw diagnostic logs outside Git,2025 a development benchmark, and source feature dtypes intact (2022–2025 contain mixed float64/float32; original trainer casts later).

## Historical training03 (completed; stop for review)

Owner accepted PR #5 and explicitly authorized sequential merge commits for PR #3/#4/#5, final eight-CPU readiness, a new immutable READY_TO_TRAIN manifest, and the previously approved original historical pipeline if every readiness check passes. Those merges are complete and original reviewed heads/diffs/history verified. Prior attempt01 and verified staging02 evidence/artifacts remain immutable.

Experiment R0-C-20261110-03-TRAIN uses independent byte-identical read-only copies in a new workspace, dedicated Python3.12.12/sklearn1.8.0, original12 Optuna trials /31 tree fits /2 isotonic fits /1 temporal logistic fit. Maximum8CPU/64GiB aggregate process-tree RSS/4h whole pipeline/40GiB scratch/0GPU. Preserve original scripts, hyperparameters, feature/order/casts,2024 selection/calibration reuse and historical limitations;2025 remains a reused development benchmark. Observational fit-call profiling must not patch estimators or arguments. No scientific change or retry to force score parity.

Read `configs/r0c/training_03_ready.json` once frozen and `reports/r0c/training_03/`. Native eight-CPU readiness, hash/environment/capacity checks and scaled enforcement checks must all PASS before launch. Stop and report any failed readiness gate. After the run, compare all available artifacts/metrics with historical outputs, create a dedicated results PR, and stop for technical review. No B0/new modeling, automatic result-PR merge, budget increase, extra search, or historical artifact overwrite is authorized.

## Active state: execution03 complete with discrepancies — STOP_FOR_TECHNICAL_REVIEW

Read `reports/r0c/training_03/README.md` and `execution_manifest.json`. All readiness/integrity gates passed; exactly12trials/31tree/2isotonic/1logistic fits completed once in1789.419s, guard PASS, zero affinity events. Native booster hashes, isotonic knot values, trial parameters/objectives and selected blend match. Full base raw scores match; calibrated scores/threshold differ and yield1205benchmark alert mismatches.12ranker-containing candidate AP values differ, origin unresolved. Loaded archived calibrator under runtime1.8 also fails to reconstruct archival calibrated outputs; fixed interpolation probes did not explain origin. Do not claim a proven sklearn/SciPy cause or fit-time knot difference.

Temporal5float32 score differences <=4.657e-10 are within tolerance, with zero alert or daily Top-K captured-positive mismatches. Overall status remains PIPELINE_COMPLETED_WITH_UNRESOLVED_NUMERICAL_DISCREPANCIES. Previous01/02 and immutable READY snapshot are unchanged;41new external output/log/marker files frozen read-only. Initial evaluation harness path error and all diagnostic outcomes retained. No training retry, new selection, tolerance adjustment, B0, additional experiments or automatic merge authorized. Stop for owner/advisor review.

## Current state: R0-C procedural reproduction accepted; forensic closure/B0 proposal for review

Owner accepted historical procedural reproduction03 while retaining numerical discrepancies, and authorized one bounded prediction-only investigation plus a proposed B0 evaluation protocol and README refresh. No merge, retraining, fitting, Optuna, model repair or B0 execution authorized. Read `reports/r0c/forensics_04/README.md`, `closure.json`, and `docs/b0/evaluation_protocol.md`.

Investigation R0-C-20261110-04-FORENSICS: main68.483s plus evidence-driven convex arithmetic addendum20.464s,2CPU/8GiB RSS/1200s total budget/40GiB scratch/0GPU; both guards PASS, zero fit calls,165prior hashes unchanged (166including new cached inference components). Reconstructed all24current candidate AP values exactly.2025alert additions1205 decompose into1085unchanged-score threshold reclassifications plus120score-and-threshold changes. Flat-interval discrepancy and tie sensitivity support arithmetic/provenance hypotheses; tested convex formula is incomplete and was never applied as a repair. Four official sklearn1.9 prediction/serialization methods match local1.8 AST; do not assert a version/library root cause. R0-C is accepted procedurally and closed with producer-level discrepancies retained, not full numerical parity.

B0-PROTOCOL-20261110-01 is PROPOSED_NOT_EXECUTED with training_authorized=false. Issue00:00UTC D /targetD+1 lead24–48h, temporal windows,50km spatial buffer,20km history neighborhood, future2027holdout and fixed baseline parameters are proposals requiring owner/advisor approval and verified data availability, not approved execution settings. Do not run B0/new models, overwrite original evidence, or merge PRs. Current work stacks on still-open PR6; preserve its reviewed head/history. Stop for review.
