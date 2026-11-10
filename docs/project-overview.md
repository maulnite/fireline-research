# Project overview

Tanggal: 2026-11-10. Sumber awal: bootstrap lokal owner, SHA-256 `5b6e5ba91a0ceb7b77017560c0d6f633f5c9cd22af99f105c1cfebf11f6fb71a`. Isi berikut adalah handoff claims sampai audit sumber mendukungnya.

FIRELINE-SIGAP berasal dari konsep fire intelligence dan dukungan respons BPBD Kalimantan: thermal detections, konteks lingkungan/exposure, explainable ranking, prioritas kasus, verifikasi Satgas, dan closed-loop tracking. Tidak semua teknik konsep sudah terintegrasi dalam model utama.

Kontributor historis: Orie (grid, FIRMS/target t+1, weather, WorldCover, ensemble dan recalibration, evaluasi/serving parity); Nazril (ST-DBSCAN, spatial autocorrelation, fire regime, KFDI dan eksplorasi spread); Dea (recurrence dan Isolation Forest); Dion (priority risk, exposure/vulnerability dan optimasi respons).

Dua kanal operasional terpisah: active-response memakai hotspot yang benar-benar terdeteksi hari ini; predictive/preventive memakai skor risiko besok untuk monitoring. Skor prediktif bukan konfirmasi api atau dispatch otomatis.

Tugas supervised Orie: 4.691 grid Kalimantan resolusi 0,1°, satu baris grid × feature_date. `hotspot_detected_next_day` berarti minimal satu VIIRS NOAA-20 vegetation-fire type 0 dengan nominal/high confidence pada grid yang sama, target_date = feature_date + satu hari. Label tidak membuktikan ignition, burned area, severity, atau confirmed fire.

Pelatihan full-domain historis umumnya 2021–2023, selection 2024, benchmark 2025. Catatan lama 110/370 grid dan usulan 2018–2023 tetap dibedakan dari full-domain 4.691. Tableau grid summary terpisah dari daily modeling table; handoff menyebut 59 kolom versus 58 pada laporan lama.

Misi saat ini hanya GitHub initialization dan Phase 0. Semua eksperimen baru dan reproduction execution menunggu review owner/advisor.

## Evidence update — Phase 0

[Audit summary](../reports/phase0/phase0_summary.md) memisahkan handoff claims dari verified artifact/data/score evidence. Prediksi tersimpan mendukung metrik temporal historis sampai selisih float32; bukan model-inference reproduction. Spatial context contract berbeda dari temporal champion. Tidak ada training atau optimasi.

## Active authorization — R0-B

Owner conditionally accepted Phase 0 as an artifact/data integrity audit and authorized historical stored-model prediction replay, fixture first, followed by full 2025 only on fixture pass. Loading stored weights, inference and evaluation are permitted; training, calibration refitting and optimization remain prohibited. This does not certify scientific generalization.

## Review update — R0-B accepted; R0-C planning

Owner accepted R0-B technical reproduction. The final PASS condition now explicitly requires exact float32 base/champion agreement and zero daily Top-K capture mismatches; accepted evidence remains unchanged. PR #1/#2 are [prepared for sequential merge](../reports/review/sequential_merge.md), with no merge executed. [R0-C execution plan](../reports/r0c/execution_plan.md) covers historical training on verified model-ready 81-feature data. Its runtime, compute and execution approval prerequisites remain open; no training or optimization has started.

## Execution update — R0-C blocked before training

Owner subsequently authorized sequential merges and conditional historical training under the reviewed1.8.0 runtime/budget. PR #1/#2 are now merged with preserved history; PR #3 remains open against main. Isolated install/native smoke and guard tests passed; actual staging failed CPU-affinity enforcement and was stopped before workspace creation or any fitting. [Execution report](../reports/r0c/execution_report.md) records the blocker,39 unchanged source hashes and zero training/trials. B0 and new modeling remain outside scope.

## Diagnostic update — staging verified, training still unexecuted

Owner requested a separate diagnosis/staging-only task after accepting the blocked attempt. [RCA](../reports/r0c/affinity_diagnostics/README.md) traces the real escape to DuckDB1.4.3 default-connection pinning, corrects startup resource controls and separate monitor races, and records successful new attempt02 staging verification.12 guard tests,7 comparison tests and exhaustive8.565.766-row equality pass under unchanged limits. Failed attempt01 remains immutable. Stop for technical review; no training, Optuna, fitting, B0 or new modeling occurred.

## Current update — historical training03 complete, numerical discrepancies open

Owner accepted PR5 and authorized final readiness followed by the original historical pipeline. PR3/4/5 are merged sequentially with merge commits and reviewed history preserved. All readiness checks passed; [R0-C-20261110-03-TRAIN](../reports/r0c/training_03/README.md) executed once:12trials/31tree/2isotonic/1logistic fits,29m49.419s, guard PASS, zero affinity events. Sources, verified staging and prior attempts unchanged. Trial/search/selected blend/native booster hashes match; calibrated base alert differences and ranker-candidate AP discrepancies remain unresolved. Temporal alerts and daily Top-K capture counts match, with five sub-tolerance score differences. Overall reproduction is complete procedurally with numerical discrepancies, not full parity or scientific-generalization certification.2025 remains a reused development benchmark. Stop after dedicated results PR for technical review; no B0/new modeling.

## Latest decision — R0-C accepted procedurally, numerical limits retained

Owner accepted training03 technical review as historical procedural reproduction. [Final bounded forensics](../reports/r0c/forensics_04/README.md) quantifies threshold-boundary alert changes, preserves discrepancies and closes producer-level attribution as unresolved. No fits/HPO or artifact changes occurred. [B0 proposed evaluation protocol](b0/evaluation_protocol.md) addresses as-of temporal validation, train-only preprocessing, buffered spatial transfer, coverage-aware new-hotspot capture and forecast availability. It is not execution permission: data/observability/forecast/holdout/resource gates and owner review remain pending. Stop for review; no B0/new-model training.
