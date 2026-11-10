# Data lineage

Tanggal: 2026-11-10. Source register awal dari handoff; akses listing tidak berarti checksum/content terverifikasi.

| Source | URL / ID | Peran dan batasan |
|---|---|---|
| Primary archive | https://drive.google.com/drive/folders/1oXNjvgKcCVTetrIrU5kW1KhMJNQVWdC0 | README, experiments, processed, raw |
| Legacy checkpoints | https://drive.google.com/drive/folders/1QVBIBP--RgYkMdrSUaM9GsiLqbWL_qit | 10 ZIP historis |
| DS team | https://drive.google.com/drive/folders/1Iprc4mySv9Iir4sjewRTmCfs4CIjDfq3 | Kontribusi tim; bukan otomatis model final |
| PM archive | https://drive.google.com/drive/folders/1rtr8hCibXqV-QY-MjWIgf1rcEMVC4Osm | Narrative lintas fungsi |
| Tableau master | https://docs.google.com/spreadsheets/d/1AG6zsHip6RY3udPhKeN42kuEaEaNIAIecBZ0x_erkfM/edit | Grid summary, bukan daily table |
| Strategic concept | https://docs.google.com/document/d/14StJAWbVXqr-TwlzAETMMy0NwEGfxDOE6YePfOsG8bY/edit | Konsep; sebagian hasil 110-grid |
| Responsibilities | https://docs.google.com/document/d/1E2TieN8u6VpAHkuYkkn9iweRQ9MERu4KcwyHhzyxYkA/edit | Pembagian kerja |
| Old Orie analysis | https://docs.google.com/document/d/1DmjnDQjnJn_oLlL5uX6Gi_3_TdmC99tjA-0hcaNJWRQ/edit | 370-grid, bukan final full-domain |
| Team integration | https://drive.google.com/file/d/1qBsLCI3IZmpXBWGtljs1T_8CJjdlmZfj/view | Dapat memakai coverage/metric checkpoint lama |

Alur yang perlu diverifikasi: master grid + FIRMS → filter/aggregation/targets; ERA5-Land + WorldCover/static → historical features; lag/rolling/neighbors → 25 yearly/province model-ready partitions (81 model features, handoff claim) → ensemble → context recalibration → predictions/reports. GFS/IFS fixed-lead parity pilot adalah jalur serving terpisah.

Raw FIRMS 2024–2026 tersedia menurut handoff; processed FIRMS/targets 2018–2025 diarsipkan tetapi seluruh provider-native export lama tidak dipertahankan. Delapan annual ERA5-Land CSV 2018–2025 dan ZIP backup 2021–2025 overlap: tidak boleh di-append sebagai data berbeda. Local storage: `.local/phase0/`, ignored Git; rekam checksum sumber/hasil transfer dan jangan mengubah arsip.

## Verified Phase 0 snapshot — 2026-11-10

Lihat [dataset integrity](../reports/phase0/dataset_integrity.md) dan [source register](../legacy/manifests/drive_source_register.json). Seluruh 25 partitions cocok SHA; 8.565.766 rows / 8.532.929 eligible. Archived targets dan FIRMS copies byte-match processed catalog dan labelnya konsisten. Missing observation masks dipertahankan; coverage fisik per-grid belum diketahui. Master grid dan raw export Agustus 2024–Mei 2026 diunduh untuk lineage checks; tidak dipakai mengganti target. Delapan weather CSV dan lima ZIP backup hanya dilisting. Target/static generation scripts dan national daily quality evidence belum ditemukan dalam scope arsip ini.

Tableau master terkini: 59 header columns, 4.691 unique grid IDs; model-version/scope fields hadir, values seluruh kolom belum diaudit. Broader native docs/PM/team folders: metadata verified, content not audited. Standalone raw provider sources lama dan rasters dinyatakan tidak preserved oleh canonical README; raw-to-target reconstruction tetap blocked.

## R0-B derived artifacts — 2026-11-10

[Staging manifest](../reports/r0b/staging_manifest.json) hashes 21 independent read-only copies: two temporal/base model bundles, original inference/context scripts, canonical grid, fixture/reference files, target-2023 context and optimized 2024/2025 labels, and five 2025 model-ready partitions. [Output manifest](../reports/r0b/output_manifest.json) hashes the derived context and replay predictions, kept outside Git. Original model/data hashes are unchanged. Historical context reads only grid/date/labels; reference raw scores never become model inputs or baseline probabilities.

## R0-C staging-only attempt02 — verified, 2026-11-10

[New attempt](../reports/r0c/affinity_diagnostics/README.md) preserves failed attempt01 and stages14 immutable source copies plus5 annual derivatives in a new ignored workspace. All8.565.766 rows /762.353.174 cells match verified25 partitions, including source dtypes, null masks, column/row/81-feature selection order, eligibility/labels and one-day target alignment. Source2021 has81float32 features;2022–2025 have62float64+19float32, preserved before the legacy trainer's later float32 cast. [19-file manifest](../reports/r0c/affinity_diagnostics/staged_file_manifest.json) and [exhaustive comparison](../reports/r0c/affinity_diagnostics/staging_02_verification.json) record SHA-256/counts. Original inputs and stored-model hashes unchanged; no model was loaded/fitted and no historical training results exist.

## R0-C training03 lineage — 2026-11-10

Latest [execution](../reports/r0c/training_03/README.md) creates19 independent read-only byte-identical copies of verified staging02 in a new workspace; hash equality retains exhaustive annual value/order/dtype/target verification without mutating either source. Original trainers cast features internally and run unchanged. Released baseline inputs retain their original `probability` column. Temporal training consumes newly reproduced base validation/benchmark predictions, with [transfer hashes](../reports/r0c/training_03/new_base_to_temporal_lineage.json), original2023 labels and canonical grid; archived optimized scores are comparison references only. Accepted R0-B context is reused solely for hash-verified evaluation subgroup labels, not training scores.

[Post-run integrity](../reports/r0c/training_03/post_run_integrity.json) verifies60 prior original/staging/model/fixture hashes,19 new independent copies and53 prior evidence files unchanged. [Output manifest](../reports/r0c/training_03/comparison_final/output_manifest.json) and [external freeze](../reports/r0c/training_03/external_artifact_freeze.json) record new models/predictions/reports/log hashes and read-only modes. Weights/data/raw logs remain ignored and local. Archived calibrated-output versus stored-calibrator/runtime consistency is unresolved despite matching knots and raw scores; do not silently replace archival outputs. Earlier no-training statements above describe the prior task boundaries; training03 is now complete and stopped for review.
