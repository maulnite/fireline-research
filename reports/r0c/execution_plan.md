# R0-C — rencana reproduksi training historis

**R0-C-20261110-01 — PLANNED, NOT EXECUTED.** Owner menerima reproduksi inference R0-B, lalu meminta rencana training untuk review. Belum ada izin training, calibration refitting, atau hyperparameter optimization. Seluruh perintah training di bawah adalah perintah masa depan. 2025 merupakan **benchmark development historis yang sudah berulang kali diperiksa**, bukan independent test.

Kontrak machine-readable: [plan.json](../../configs/r0c/plan.json). Bukti persiapan: [preflight.json](preflight.json). Referensi: lima [laporan Phase 0](../phase0/README.md), [R0-B](../r0b/replay_report.md), [hardening PASS](../r0b/pass_gate_hardening.json), dan [urutan merge](../review/sequential_merge.md). R0-C berada di branch terpisah dari PR #1/#2.

## Scope dan input

Reproduksi dimulai dari **25 partisi model-ready 81 fitur yang sudah diverifikasi**, bukan rekonstruksi provider-native/raw. Lima province per target year 2021–2025, 4.691 grid; annual derivative memiliki 89 kolom (81 fitur + delapan key/metadata/target). Model-ready input dan weights historis tidak diubah. Kekurangan raw sources/generator tetap menghalangi raw-to-label reproduction, tetapi tidak menghalangi scope ini.

Preflight hanya membaca source: 39 file SHA-256 cocok (25 partisi + 14 script/manifest/reference/context inputs), schema dan unique keys cocok, horizon satu hari cocok, label/eligible mask cocok. Released baseline `probability` tersedia, finite, dan keyed join terhadap eligible 2024/2025 tidak memiliki mismatch. Tidak ada source diganti. Waktu preflight sekitar 4,6 detik, dua CPU affinity, DuckDB memory limit 1 GB; **bukan benchmark training**.

| Target year | Semua baris | Eligible | Positif eligible | Pemakaian |
|---|---:|---:|---:|---|
| 2021 | 1.712.215 | 1.712.215 | 7.833 | train |
| 2022 | 1.712.215 | 1.712.215 | 7.498 | train |
| 2023 | 1.712.215 | 1.688.760 | 28.717 | train |
| 2024 | 1.716.906 | 1.707.524 | 15.393 | selection/calibration/threshold |
| 2025 | 1.712.215 | 1.712.215 | 12.492 | historical development benchmark |

Future staging menggunakan [r0c_prepare_inputs.py](../../scripts/r0c_prepare_inputs.py) ke workspace baru `.local/r0c/runs/R0-C-20261110-01/`, gagal bila sudah ada. Script disalin byte-identik, mode read-only. Per tahun, lima partisi digabung lalu **diurutkan `grid_id, feature_date`**, sesuai original `prepare_full_domain.py`/`build_challenger_features.py`; bukan concat province arbitrer. Order memengaruhi RNG sampling dan spatial holdout. Fitur dipilih berdasarkan urutan manifest 81 fitur, bukan urutan kolom fisik. `model_eligible_target` difilter oleh trainer asli, target int8, features float32. Sebelum fitting, periksa annual derivative order, keys/mask, dan kesetaraan nilai dengan source serta rekam hash derivative. Staging path belum dibuat; mode `--stage` belum dijalankan.

Layout yang dipersyaratkan script asli:

```text
base/scripts/train_optimized_challenger.py
base/challenger_parquet/modeling_{2021..2025}.parquet
base/reports_challenger/feature_manifest.json
base/data/processed/predictions/{validation,test}_predictions.parquet
temporal/scripts/{posthoc_context_recalibration,analyze_new_vs_recurrent}.py
temporal/data/raw/master_grid/kalimantan_grid_0p1deg.csv
temporal/data/context/target_2023.parquet
reference/{base,temporal}/...   # comparisons only; never training inputs
```

Baseline files harus berasal dari `FIRELINE_Full_Domain_4691_Model_v1.zip!predictions/`: column **`probability`**. File bernama sama pada optimized release berisi `raw_score`/`calibrated_probability` dan tidak boleh menjadi substitusi. Manifest source di `reports/feature_manifest.json` dipetakan ke `reports_challenger/feature_manifest.json`, lokasi yang dibaca trainer. Context target 2023 dan master grid memakai file tepat yang diverifikasi R0-B; nama ZIP subset tidak menyatakan bahwa context hanya berisi 250 grid.

## Perilaku legacy yang dipertahankan

Sumber executable ditentukan hash lengkap di plan; trainer `03fad240…`, temporal script `9861439e…`, helper `8c4a47cf…`. Jangan mengimpor atau menjalankan main trainer saat persiapan. Jangan menjalankan feature builders atau finalization/release scripts yang tidak termasuk kontrak ini.

1. Seed 42; training 2021–2023, selection 2024. Search asli **12 Optuna TPE(seed=42) trials**, dengan dua temporal folds: 2021→2022, 2021+2022→2023. Semua positif + 8% negatif per tahun, RNG `42 + target_year`; fold validation juga di-downsample. CV AP historis ~0,630243 bukan AP full-prevalence.
2. Search space persis: learning_rate [0,025;0,12] log; max_depth integer 3–8; min_child_weight [2;20] log; subsample [0,68;0,95]; colsample_bytree [0,62;0,95]; reg_alpha [0,001;1] log; reg_lambda [0,5;8] log; max_leaves ∈ {0,31,63}. Tidak memperluas space/trial, tidak memakai 2025 untuk memilih ulang. Menjalankan script asli kelak **memerlukan izin HPO historis ini**. Mengisi best_params dari arsip dan melewati search adalah scope berbeda, bukan reproduksi penuh yang setara.
3. XGBoost hist/max_bin128/900 estimators, early stopping 25 pada CV dan 40 final; LightGBM 1.200 estimators/early stopping45; XGBRanker rank:ndcg/ndcg@235/650 estimators/topk32/early stopping35. N_JOBS=min(8, os.cpu_count()). Candidate selection: tiga learner baru + stored released baseline, 18 pair blends (0,25/0,50/0,75), dua triple blends, dipilih AP 2024. Rank isotonic dan final isotonic memakai 2024; threshold F2 juga 2024; raw blend float32 dipertahankan.
4. Trainer yang sama kemudian menjalankan **dua spatial XGB fits** (random 20% grids per province, tanpa buffer, seed42) dan **dua ablation XGB fits**. Dua ablation lain memakai skor yang sudah ada. Label ablation `released_63_features` sebenarnya memakai stored baseline probability (artifact baseline lebih lama 59 fitur); pertahankan defect ini dan jelaskan pada report.
5. Explainability memakai 2025: permutation AP importance (semua positif + 30.000 sampled negatives, capped50.000; dua repeats; n_jobs1) dan SHAP5.000. Model bundle disimpan **setelah** bagian ini; kegagalan SHAP bisa meninggalkan prediksi/report tanpa model final. Catat partial failure, jangan menghapus langkah untuk membuat run terlihat PASS.
6. Sesudah base run sukses, temporal script harus membaca **prediksi base yang baru direproduksi** untuk 2024 dan 2025. Jangan memberi archived base raw scores sebagai keluaran training baru. Helper asli menyusun binary detection-day history 7/14/30, neighborhood, mengabaikan current target day dan zero-fill history yang hilang. Temporal design 23 fitur; LogisticRegression(C=0,1, max_iter=200, solver=lbfgs, random_state=42) fit2024; threshold F2 pada 2024. Tidak menjalankan spatial recalibrator 21 fitur yang berbeda.

Jumlah fit yang diusulkan: **31 tree fits** (24 CV + 3 final + 2 spatial + 2 ablation), **2 isotonic fits**, **1 temporal logistic fit**. Source metadata/best params hanya referensi pembanding; selected blend/params tidak dipaksakan bila hasil berubah. Archived best params lengkap ada dalam staged `reference/base/best_params.json`; blend referensi 50% tuned XGB + 50% LightGBM.

## Dependencies dan isolasi

Dedicated Python **3.12.12**, venv `.local/r0c/venv/`; tidak mengubah shared environment atau R0-B. [requirements.in](../../configs/r0c/requirements.in) dan [proposed hash lock](../../configs/r0c/requirements.proposed.lock) sudah di-resolve melalui metadata, **belum di-install**. Pins utama: NumPy2.3.5, pandas2.2.3, PyArrow21.0.0, sklearn1.8.0, SciPy1.16.3, XGBoost3.0.5, LightGBM4.6.0, Optuna4.5.0, SHAP0.48.0, joblib1.5.3, DuckDB1.4.3, nbformat5.10.4. Transitive dependencies beserta hashes dibekukan pada lock; ini candidate runtime, bukan bukti original environment telah direkonstruksi.

**Runtime decision masih blocking:** temporal checkpoint menyatakan sklearn1.8.0, sementara LabelEncoder/Isotonic dalam base bundle menyatakan1.9.0. R0-B membuktikan inference parity pada runtime1.8.0, tidak membuktikan training provenance atau bitwise retraining. Owner/advisor harus memilih dan mencatat apakah runtime proposed yang compatible diterima sebagai controlled historical reproduction, atau mensyaratkan producer environment1.9.0 yang belum terbukti. Jangan diam-diam mengubah lock, version, solver, atau estimator. Original requirements juga tidak membekukan seluruh dependency build/OS/thread behavior.

## Perintah persiapan dan training — future only

Berikut urutan eksekusi **setelah review dan izin eksplisit**. Tidak ada blok ini dijalankan saat pembuatan rencana, kecuali default input preflight yang terpisah. Shell diasumsikan bash dari repo root. Verifikasi commit, plan/lock/script hashes serta disk sebelum memulai; log semua command dan approvals. Gagal bila prefix/workspace sudah ada; run gagal berikutnya memakai ID baru yang direview.

```bash
set -euo pipefail
export R0C_PROJECT="$PWD"
export R0C_ROOT="$R0C_PROJECT/.local/r0c/runs/R0-C-20261110-01"
export R0C_PYTHON="$R0C_PROJECT/.local/r0c/venv/bin/python"
export UV_CACHE_DIR="$R0C_PROJECT/.local/r0c/uv-cache"
test ! -e "$R0C_PROJECT/.local/r0c/venv"
test ! -e "$R0C_ROOT"
uv python install 3.12.12 --no-bin --install-dir "$R0C_PROJECT/.local/r0c/python"
R0C_MANAGED_PYTHON=$(UV_PYTHON_INSTALL_DIR="$R0C_PROJECT/.local/r0c/python" uv python find --managed-python 3.12.12)
uv venv --python "$R0C_MANAGED_PYTHON" "$R0C_PROJECT/.local/r0c/venv"
uv pip sync --python "$R0C_PYTHON" --require-hashes configs/r0c/requirements.proposed.lock
.local/r0b/venv/bin/python scripts/r0c_prepare_inputs.py --stage --report .local/r0c/staging_preflight.json
mkdir -p "$R0C_ROOT/logs"
uv pip freeze --python "$R0C_PYTHON" > "$R0C_ROOT/logs/environment.txt"
"$R0C_PYTHON" -VV > "$R0C_ROOT/logs/python.txt"
```

Setelah install, lakukan import-only compatibility smoke check XGBoost/LightGBM/Optuna/SHAP/sklearn (tanpa import archived mains/fit); rekam versions/native libraries, platform, affinity, dan warnings. Periksa logical equality/order annual derivatives sebelum launch. Fresh venv dan stage belum diuji end-to-end; resolver/preflight success tidak menghapus prasyarat ini.

Tulis blok berikut ke **file lokal future** `$R0C_ROOT/run_legacy.sh` setelah approval. Ini menjalankan dua entrypoints asli secara sequential, lalu menyimpan byte-identik keluaran base sebagai input temporal. Setiap failure menghentikan pipeline; tidak ada retry otomatis atau checkpoint historis yang ditimpa.

```bash
#!/usr/bin/env bash
set -euo pipefail
export CUDA_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=8 MKL_NUM_THREADS=8
export NUMEXPR_NUM_THREADS=8 FIRELINE_OPTUNA_TRIALS=12
export PYTHONHASHSEED=42
ulimit -v 67108864  # 64 GiB virtual address space per process, NOT RSS allocation
cd "$R0C_ROOT/base"
/usr/bin/time -v -o "$R0C_ROOT/logs/base_resources.txt" \
  "$R0C_PYTHON" scripts/train_optimized_challenger.py \
  > "$R0C_ROOT/logs/base_training.log" 2>&1
test -s optimization_outputs/models/fireline_optimized_challenger.joblib
test -s optimization_outputs/models/xgb_tuned_challenger.ubj
test -s optimization_outputs/reports/run_metadata.json
mkdir -p "$R0C_ROOT/temporal/data/source_predictions"
for period in validation test; do
  source="optimization_outputs/predictions/${period}_predictions.parquet"
  destination="$R0C_ROOT/temporal/data/source_predictions/${period}_predictions.parquet"
  test -s "$source"
  test ! -e "$destination"
  cp "$source" "$destination"
  cmp "$source" "$destination"
  chmod 444 "$destination"
done
cd "$R0C_ROOT/temporal"
/usr/bin/time -v -o "$R0C_ROOT/logs/temporal_resources.txt" \
  "$R0C_PYTHON" scripts/posthoc_context_recalibration.py \
  > "$R0C_ROOT/logs/temporal_training.log" 2>&1
```

Launch future pipeline di delapan CPU pertama yang memang diizinkan scheduler, dengan **satu** timeout empat jam untuk kedua entrypoints, bukan empat jam per model:

```bash
R0C_CPU_LIST=$("$R0C_PYTHON" -c 'import os; cpus=sorted(os.sched_getaffinity(0)); assert len(cpus)>=8; print(",".join(map(str,cpus[:8])))')
/usr/bin/time -v -o "$R0C_ROOT/logs/pipeline_resources.txt" \
  timeout --signal=TERM --kill-after=60s 4h \
  taskset --cpu-list "$R0C_CPU_LIST" bash "$R0C_ROOT/run_legacy.sh"
```

Shell preparation must run with `set -euo pipefail`; only submit launch after all preconditions pass. Exit124/137, OOM/MemoryError, warnings affecting predictions, or partial artifacts are failures/qualified outcomes, not permission to enlarge budget or alter legacy behavior. Capture exit status and partial outputs; do not tune against 2025 or retry for a preferable score.

## Compute budget yang diajukan

**8 CPU, maksimum 64 GiB RSS budget, 4 jam wall untuk training pipeline, 40 GiB scratch, 0 GPU.** Preparation/evaluation terpisah: dua CPU, DuckDB1GB; batasi masing-masing 30 menit, evaluasi RSS8GiB dengan watchdog seperti R0-B. Ini ceiling usulan, bukan hasil pengukuran atau alokasi resource yang sudah disetujui. Historical three-final-candidate fit times 324/159/233 detik tidak mencakup search, spatial/ablations, atau explainability dan bukan estimasi terverifikasi server ini.

Command di atas membatasi virtual address space per process ke64GiB sehingga RSS single trainer lebih rendah; tidak menyebutnya reservasi RSS. Trainer asli menggunakan threads dan permutation n_jobs1. Sebelum launch, pastikan tidak ada process pool tak terduga dan monitor aggregate process-tree RSS/CPU, scratch, dan wall setiap5detik; hentikan process group run ini bila RSS64GiB/scratch40GiB terlampaui. Monitor/enforcement aggregate masih harus disiapkan/diverifikasi sebagai launch prerequisite. R0-B32GiB virtual ceiling tidak otomatis dipakai ulang untuk training. `systemd-run` tersedia tetapi user service manager dilaporkan offline pada inspeksi; jangan mengasumsikan cgroup limiter aktif. Tidak mengubah shared services atau proses pengguna lain.

## Expected artifacts dan pembandingan

Semua artifacts besar/raw logs tetap private lokal di workspace ID baru. Hash setiap source, staging derivative, model dan prediction output; catat Git SHA, lock hash, exact commands, seed, dtype/order, split/mask, fit count, selected params, warnings, timing/CPU/RSS/scratch. Jangan mempublikasikan data/weights ke GitHub. Git menerima authored report, small JSON comparisons/manifests dan resource summaries.

| Lokasi relatif workspace | Expected artifacts |
|---|---|
| `base/optimization_outputs/models/` | `fireline_optimized_challenger.joblib`, `xgb_tuned_challenger.ubj` |
| `base/optimization_outputs/predictions/` | `validation_predictions.parquet`, `test_predictions.parquet` (raw_score, calibrated_probability, alerts) |
| `base/optimization_outputs/reports/` | `optuna_trials.csv`, `best_params.json`, `validation_candidate_comparison.csv`, `test_metrics.csv`, `test_metrics_by_province.csv`, `test_alert_budget.csv`, `spatial_holdout_comparison.csv`, `ablation_test.csv`, `qa_report.json`, `run_metadata.json` |
| `base/optimization_outputs/explainability/` | `permutation_importance.csv`, `shap_global_importance.csv` |
| `temporal/models/` | `context_recalibrator_v4.joblib` (23-feature temporal contract) |
| `temporal/predictions/` | `test_context_recalibrated_predictions.parquet` |
| `temporal/reports/` | `posthoc_context_recalibration_test.csv`, `posthoc_context_recalibration_metadata.json`, `v3_v4_recall_by_subtype.csv` |
| `logs/`, workspace root | stdout/stderr, exit statuses, per-stage/pipeline resources, environment/build details, staging/output hashes |

Historical reference base AP0,21929368770982663; ROC0,9312766963021881; raw Brier0,006318292114883661; calibrated Brier0,006320097949355841; threshold0,07392777502536774; precision0,17389890629618682; recall0,47094140249759847. Champion AP0,22686155336226144; ROC0,9348615691703874; Brier0,0062833483845100855; threshold0,07767309950323058; precision0,1894448030987734; recall0,4698206852385527; TP5869/FP25111/FN6623. Nilai ini adalah comparison targets, bukan selection objectives baru.

Future comparison wajib keyed `grid_id,target_date`, one-to-one, dengan input masks/order persis. Bandingkan trial sequence/params/CV, selected blend, tree counts, calibration/threshold, raw dan calibrated scores secara terpisah; laporkan max/mean/p99 score deltas, float32 equality, alert disagreement counts, AP(PR-AUC average precision), ROC-AUC, precision, recall, Brier, province/subtype, dan daily captured positives/Recall@K untuk K=1,5,10,25,50,100,235. Pertahankan archived daily sort/tie behavior; untuk matched R0-B comparison gunakan tie policy identik. Laporkan micro pooled dan mean positive-day daily recall; 30 zero-positive days terpisah, jangan membagi nol.

Protocol usulan yang harus disetujui sebelum launch: exact input/feature/order/mask/hash contracts wajib zero mismatch; **numerical reproduction claim** mensyaratkan per-score `atol=1e-6, rtol=0` dan zero alert/daily-capture disagreement. Tetap laporkan bitwise float32 mismatches dan semua metric deltas, meskipun toleransi lulus. Model binary hashes dapat berbeda karena metadata/serialization dan tidak sendirian menentukan numerical reproduction. Bila params/blend/trials berbeda, atau score/alert agreement gagal, klasifikasikan sebagai **procedural replay with unresolved numerical discrepancy**, jangan mengklaim exact historical training reproduction. Toleransi bukan license untuk mengabaikan method drift; jangan mencari parameter baru agar lolos. Brier/metrics arithmetic dtype differences dicatat terpisah seperti R0-B. Tidak ada toleransi yang sudah diklaim lulus oleh rencana ini.

## Keterbatasan metodologis yang sengaja dipertahankan

Climatology/features sudah dimaterialisasi memakai pooled2021–2023, tidak fold-local, sehingga temporal CV tidak memperbaiki preprocessing leakage. 2024 digunakan berulang untuk early stopping, candidate/blend selection, isotonic, temporal logistic, dan threshold. Random spatial holdout tanpa buffer memakai full-panel preprocessing; bukan bukti spatial independence. History zero-fill dan observation proxy tetap memiliki keterbatasan missing-observation semantics. Target adalah satellite-observed anomaly, bukan verified fire. ERA5 realized weather dan issue-time/forecast mismatch belum terselesaikan. 2025 dipakai berulang secara historis dan untuk ablation/explainability. Tidak ada klaim independent test/generalization baru.

Temporal script asli meng-hard-code baseline display threshold0,07392777502536774 walaupun menghitung threshold baru yang kemudian tidak dipakai pada baris perbandingan itu. Bila threshold reproduced berubah, tandai stale baseline alert comparison dan hitung diagnostic tambahan terpisah; jangan edit script asli. Source metadata juga memuat klaim test/QA PASS yang lebih kuat daripada bukti audit; pertahankan file sebagai artifact historis, dan jelaskan batasannya pada authored report. Spatial21-feature recalibrator tetap di luar temporal23-feature scope. Perbaikan ilmiah, independent validation, atau forecast redesign masuk B0/fase baru dengan ID dan izin berbeda.

## Blocking prerequisites dan STOP

1. Review/izin owner/advisor terhadap rencana ini, proposed tolerances, budget dan **seluruh** 31 tree + 2 isotonic + 1 logistic fits, termasuk12-trial historical search. Acceptance R0-B maupun merge dokumentasi tidak memberikan izin tersebut.
2. Putuskan runtime/version contract (mixed sklearn1.8/1.9 producer evidence). Candidate lock sudah resolved, tetapi install/native import/SHAP compatibility belum diuji; tidak ada bukti bitwise training reproducibility.
3. Setelah izin persiapan eksekusi: fresh staging + annual logical-value/order audit, isolated install/import-only smoke check, effective resource monitor/enforcement dan free resource check. Stage mode belum dijalankan; tidak mengklaim staging/launch readiness penuh.
4. Sebelum launch, frozen run manifest memuat approved commits/hashes/commands/limits. Setelah run, stop untuk review discrepancy/report; jangan melanjutkan modeling, extra search, calibration changes, atau retraining tambahan.

**Data readiness untuk scope processed-input ini PASS; execution readiness masih BLOCKED oleh prerequisites di atas. Training/HPO belum diluncurkan.**
