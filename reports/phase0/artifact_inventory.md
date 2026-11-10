# Artifact inventory dan reproducibility

Tanggal: **2026-11-10 UTC**. Scope: audit read-only; tidak ada training, tuning, optimasi, deserialization model, atau GPU job. Sumber asli tidak diubah. Input lokal di `.local/phase0/`; raw logs/private exports di `.local/phase0/logs/` (ignored Git). Referensi `ZIP!member` dapat dilacak ke SHA-256 pada [member manifest](../../legacy/manifests/archive_members.json) dan [Drive source register](../../legacy/manifests/drive_source_register.json). Listing, integrity, checksum match, stored-score recomputation, dan model inference adalah tingkatan verifikasi yang berbeda.

## Hasil pemeriksaan

`git --version` = 2.25.1; `gh-orie --version` = 2.102.0; `gh-orie api user --jq .login` = `maulnite`. Repository belum ada pada account tersebut (GraphQL/REST 404), kemudian dibuat private dan initial main dipush. Git 2.25.1 tidak mendukung `git init -b`; fallback yang berhasil: `git init` lalu `git symbolic-ref HEAD refs/heads/main`. Direct HTTPS `git push` pertama tidak menemukan credential helper; push audit berhasil memakai helper ephemeral `gh-orie auth git-credential`, tanpa perubahan global Git config atau token di log.

- **20/20 artefak pada original manifest** diverifikasi: 10 ZIP, 7 notebook, 1 downloader Python, 2 dokumen Markdown. SHA-256 semuanya cocok. Tujuh notebook valid JSON, cell counts cocok (67/21/21/25/26/45/22), nol stored error outputs; ini tidak berarti notebook dieksekusi ulang.
- **11/11 ZIP** lolos `ZipFile.testzip()`: sepuluh checkpoint asli plus forecast-parity pilot. Ukuran dan non-directory member counts sepuluh ZIP cocok manifest. Pilot SHA lokal `57cdf7ddf7bc5c9252ddb0bfc7b2dcb435400ec9c5dfe332d485fb5da5e9ff9f`, tanpa reference pada manifest original lama.
- **59 Parquet yang terkemas** berhasil dibaca seluruh batch/pages, termasuk champion predictions. Tidak ada unreadable file pada salinan yang diunduh. Klaim footer champion terpotong dalam pilot adalah laporan tentang salinan historis lain; **tidak terkonfirmasi pada salinan ini**.
- **201 internal checksum entries:** 200 cocok; satu mismatch pada `FIRELINE_v4_Deployment_and_v7_Starter.zip!FIRELINE_v4_Deployment_and_v7_Starter/reports/release_qa.json`. Outer ZIP tetap cocok original manifest; tidak ada dasar menyimpulkan model rusak. Pertahankan kedua bukti; minta asal perubahan metadata.
- Extraction authoritative di `.local/phase0/sources/<ZIP-stem>/<member>` agar root-level filenames antar-ZIP tidak saling menimpa. `.local/phase0/extracted/` adalah working extraction awal; **jangan gunakan untuk cross-release provenance**.

Evidence: [ZIP verification](../../legacy/manifests/archive_verification.json), [individual artifacts](../../legacy/manifests/early_artifact_verification.json), [embedded Parquet reads](../../legacy/manifests/embedded_parquet_checks.json), [internal checksum checks](../../legacy/manifests/internal_checksum_verification.json).

## Actual entrypoints dan alur

| Scope | Entry point / input → output | Status audit |
|---|---|---|
| Early FIRMS EDA | `01_FIRELINE_Full_EDA_NASA_FIRMS.ipynb` | Analisis sumber awal; bukan full-domain trainer |
| Target engineering documentation | `02_FIRELINE_Spatial_Filter_Target_Engineering.ipynb` | Code cells membaca target/quality/metadata yang sudah jadi; bukan generator target lengkap |
| Static features documentation | `03_FIRELINE_Static_Feature_Engineering.ipynb` | Membaca feature store dan QA yang sudah jadi |
| Subset join | `04_FIRELINE_Weather_Target_Integration.executed.ipynb` | Join/engineering + write modeling table; bukan trainer |
| POC / latest subsets | `05_FIRELINE_Modeling_Proof_of_Concept.executed.ipynb`, `06_FIRELINE_Modeling_Latest_Grids_Explainable.executed.ipynb` | Memuat `.fit()` aktual; latest memilih checkpoint weather terbesar yang tersedia, sehingga scope bergantung input |
| Full-grid weather export | `07_FIRELINE_GEE_ERA5Land_Full_4691Grids.ipynb` | GEE export code; perlu EE_PROJECT_ID dan Earth Engine auth, tidak dijalankan saat audit |
| Full-domain v1 | ZIP `scripts/prepare_full_domain.py` → `scripts/train_full_domain.py` | Raw annual weather + annual targets + static → annual tables → model/predictions/reports; notebook report tidak mengganti trainer |
| Optimized ensemble | `FIRELINE_Full_Domain_4691_Optimized_v3.zip!…/scripts/prepare_full_domain.py` → `build_challenger_features.py` → `train_optimized_challenger.py` | 63 base + 18 added features = 81; 12 Optuna trials, temporal folds, learners/blends, isotonic + threshold; **belum dijalankan** |
| Temporal context champion | `…Champion.zip!…/scripts/analyze_new_vs_recurrent.py`, `posthoc_context_recalibration.py` | Grid + target 2023 + optimized validation/test predictions → binary history 7/14/30d → logistic recalibrator/predictions |
| Spatial context evaluation | `…Champion.zip!…/experiments/v6/evaluate_v4_spatial_holdout.py` | Retrains learners on retained grids and fits a different 21-feature context design; reported 938 heldout grids |
| Other archived experiments | v5 `build_v5_long_horizon_and_targets.py` / `train_v5_target_specific.py`; v6 `prepare_v6_meta_features.py` / `train_v6_temporal_stacker.py`; v7 `attach_safe_external_features.py` / `train_v7_safe_external.py` | Source inventoried; detailed scientific reproduction outside Phase 0 |
| Deployment | `…Deployment…zip!…/scripts/fireline_v4_inference.py` and `_portable.py` | Required input validation; 7/14/30d context, fixed feature order, experimental reanalysis-trained status; `.predict()` only but not run now |
| Forecast parity | `…Parity_Pilot…zip!forecast_parity_pilot/forecast_parity_pilot.py`, `bootstrap_skew.py` | Archived no-retraining pilot, preserved forecasts/reports/cache; script may fetch remote weather, so not run |

`create_*notebook.py`, `build_result_notebook.py`, and release/finalize scripts construct reports/packages. Some release scripts contain `shutil.rmtree(RELEASE)`; do not run them against immutable evidence. Rebuild only in a separate replay workspace after review.

## Input-to-output mapping dan missing prerequisites

Canonical grid SHA `5e2b159bfcfd13ef9366cec1bc0add3238af42d5014f117c289fd4ba4dd4f747`. Processed FIRMS and five annual targets in subset ZIP are byte-identical to processed dataset catalog entries. Full-domain partitions join exactly to these target copies. Weather and WorldCover-derived static features feed base tables; extra weather anomalies and neighbors feed 81-feature tables. Optimized bundle SHA `c5ef2ba3cb8d3f04848d9263b1a94042b230ceaad502f654cfcdbdcf81ee6e1f` matches the champion ZIP's `fireline_optimized_v3_base.joblib`. Temporal recalibrator SHA `91053247eb8b860f73b0cd0c89d380b9a07500b51281ac0b6ab1ecf0a6caabd8`.

Packaged trainer expects `challenger_parquet/modeling_YYYY.parquet`, `reports_challenger/feature_manifest.json`, and **released baseline predictions with `probability`** at `data/processed/predictions/`. The optimized ZIP ships its own predictions with `raw_score`/`calibrated_probability`, not `probability`; original baseline predictions are available in full-domain-v1 ZIP. Release directory is not an executable reconstruction of its original workspace: stage paths and use the correct baseline deliberately. Do not rename champion raw scores as baseline probability.

README names `build_fireline_grid_day_target.py`, `build_fireline_static_features.py`, national daily observation-quality CSV, and GRID_DAY_METADATA JSON; none found in downloaded canonical experiment members or early-source listing. Original national FIRMS export / provider-native land-cover rasters are not preserved in the canonical raw archive according to the archive README/catalog. This blocks a fully independent raw-to-label/static rebuild; it does not block stored-target/model-ready inspection. Scope of missingness is this retrieved archive, not all owner storage.

Evidence: [reproducibility gaps](../../legacy/manifests/reproducibility_gaps.json). Reconstruction commands and resource estimates: [reproduction plan](reproduction_plan.md).

## Environment, limitations, remediation

Audit used `/opt/conda/bin/python` 3.10.4 to create a fresh **isolated** `.local/phase0/venv`, containing only DuckDB 1.4.3 / PyArrow 22.0.0 plus packaging tools. No shared dependency replaced. Micromamba `orie` exists but its `bin/python` was absent; do not claim it is the model runtime.

Legacy optimized requirements pin pandas 2.2.3, NumPy 2.3.5, PyArrow 21.0.0, sklearn 1.8.0, XGBoost 3.0.5, LightGBM 4.6.0, Optuna 4.5.0, SHAP 0.48.0, joblib 1.5.3; SciPy is only lower-bounded. Pilot pins sklearn 1.9.0; deployment/v7 list newer booster versions. No cross-check of actual pickled class runtime versions or model loading was done. A compatible dedicated environment and dependency resolution must precede model inference. Never silently install a different version to make a pickle load.

Observed server snapshot: ~4.6 TiB free storage, 256 logical CPUs, ~2 TiB RAM, A100-SXM4-80GB detected read-only. This is availability information, not reservation or permission to consume shared resources. Raw logs: `environment.json`, `downloads.jsonl`, `audit_dependency_install.log`, `readonly_audit.log`, `crosschecks.log`. Check scripts and log contents locally before sharing.

Next: recover upstream generation scripts/national quality evidence, explain stale QA/internal hash, approve environment and replay staging, then prediction-only verification before any retraining.

Targeted connected-Drive searches for the missing generator filenames and national raw archive found no source file. Broader searches located older target/static folders, whose direct listings contained processed FIRMS/grid/targets/static copies but no missing quality table or generators. Search limits and metadata are in [missing-source searches](../../legacy/manifests/missing_source_searches.json) and source register; this is not proof of absence outside accessible/indexed sources.
