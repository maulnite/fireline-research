# Dataset integrity

Tanggal: **2026-11-10 UTC**. Scope: audit read-only; tidak ada training, tuning, optimasi, deserialization model, atau GPU job. Sumber asli tidak diubah. Input lokal di `.local/phase0/`; raw logs/private exports di `.local/phase0/logs/` (ignored Git). Referensi `ZIP!member` dapat dilacak ke SHA-256 pada [member manifest](../../legacy/manifests/archive_members.json) dan [Drive source register](../../legacy/manifests/drive_source_register.json). Listing, integrity, checksum match, stored-score recomputation, dan model inference adalah tingkatan verifikasi yang berbeda.

## Inputs, exact checks, evidence

Input: 25 canonical yearly/province Parquet files (Drive folder `1xnlOrVZ1NUh3IrCQMiAZAps025YjoKAz`), fetched original partition manifest; processed annual targets/FIRMS from checksum-matched subset ZIP; selected raw master grid and FIRMS export. Annual weather was **listed only**, not downloaded. Exact re-run of this audit after local sources are present:

```bash
.local/phase0/venv/bin/python scripts/phase0_readonly_audit.py
.local/phase0/venv/bin/python scripts/phase0_crosschecks.py
```

Audit scans one partition / Arrow batch at a time (65.536 rows), DuckDB two threads and 2 GB limit with local spill directory. SHA-256 streams local files. It checks rows/schema/feature contract, per-partition distinct keys and dates, per-year disjoint grid sets, target alignment, target-year/split, eligibility/positive counts, nulls and masks, plus full outer joins to archived targets. It does not load the full 1.4 GB compressed partition set into a single DataFrame.

Evidence: [partition audit](../../legacy/manifests/partition_audit.json) includes all 25 results, per-feature null counts, coverage-mask combinations; [schemas](../../legacy/manifests/partition_schemas.json); [target cross-checks](../../legacy/manifests/target_crosschecks.json).

## Observed coverage

- **25/25** files match recorded SHA-256 and byte sizes; total **1.410.988.475 bytes**, **8.565.766 rows**, **8.532.929 eligible rows**. The smaller modeling-row total in run metadata counts eligible rows, so this difference is not evidence of missing partitions.
- Each year covers the identical **4.691 grids**; province domains are disjoint: Barat 1.301, Selatan 354, Tengah 1.284, Timur 1.096, Utara 656. Each grid has all target dates in that year (365, or 366 for 2024).
- **0 duplicate `grid_id + feature_date`**, 0 null keys, 0 target misalignments, 0 wrong target years, 0 missing model feature columns. Partition grid sets are disjoint within each year and years have disjoint feature-date windows, establishing global uniqueness too.
- All partitions contain 89 columns: eight keys/target/mask columns + 81 model features. Feature names agree with the model manifest; **dtypes are not identical**: 2021 has all 81 float32; 2022–2025 have **62 float64 + 19 float32**. The unchanged base float32 is `precipitation_sum`; 18 added features remain float32. The trainer explicitly casts its feature matrix to float32. Do not treat schema drift alone as label corruption.

| Target year | All rows | Eligible rows | Positives | Eligible prevalence | Ineligible rows |
|---|---:|---:|---:|---:|---:|
| 2021 | 1,712,215 | 1,712,215 | 7,833 | 0.457478% | 0 |
| 2022 | 1,712,215 | 1,712,215 | 7,498 | 0.437912% | 0 |
| 2023 | 1,712,215 | 1,688,760 | 28,717 | 1.700478% | 23,455 |
| 2024 | 1,716,906 | 1,707,524 | 15,393 | 0.901481% | 9,382 |
| 2025 | 1,712,215 | 1,712,215 | 12,492 | 0.729581% | 0 |

## Target alignment, observation masks, labels

Feature-date coverage is `YYYY-1-12-31` through `YYYY-12-30`, target-date coverage `YYYY-01-01` through `YYYY-12-31`. **4.691 rows per year** have 31 December feature date and correctly belong to next year's target split. Stored split values are train 2021–2023 / validation 2024 / test 2025, by **target year**. No boundary label leakage was found by these structural checks.

All five archived annual target copies match the processed catalog SHA. Full outer joins find exactly the expected row counts, zero eligibility mismatches, and zero eligible-label mismatches against all model partitions. Source target labels remain null on 32.837 ineligible rows; model-ready tables carry a zero placeholder with mask=false, and the training code filters the mask. These are **not observed negatives**.

Ineligible target dates: 2023-07-19/20/21/22 and 2023-09-30 (five dates); 2024-02-04/05 (two dates). Each date excludes the entire 4.691-grid domain. Archived documentation defines these using absence of national detections. A global detection-availability proxy does **not** establish per-grid cloud/overpass/detection opportunity. Provider-native observation coverage remains unverified; retain that limitation when interpreting negatives and no-history subgroups.

Processed FIRMS (453.126 records; SHA matches catalog) has zero mismatch between `is_primary_detection` and `type == 0 AND confidence IN ('n','h')`. Independently aggregating these processed detections by grid/acquisition date and joining all eligible targets finds zero binary-label mismatches. This verifies processed-source consistency; polygon filtering, geolocation, and provider-native completeness cannot be independently reconstructed without upstream evidence.

The filtered FIRMS maximum detection date is 2025-12-30 while target coverage ends 2025-12-31. A bounded check of the standalone raw export found its 2025-12-31 detection outside every canonical grid; this is not evidence of a lost canonical positive. No substitute data were used to change targets.

## Missingness, QA contradictions, limitations

- **272 grids** have weather unavailable each date: 99.280 rows in ordinary years / 99.552 in 2024. Soil/weather null counts and masks agree. These correspond to centroid/coastal-gap limitations in historical documentation; no weather values were filled with zero by this audit.
- WorldCover fractions are null for **three grids** (1.095 ordinary-year rows / 1.098 leap-year rows). Detailed per-feature null counts are preserved.
- Unavailable feature-day observations occur on 23.455 rows in 2023 and 9.382 in 2024; feature-day and target-day missingness refer to adjacent dates and must be handled separately.
- **Confirmed QA contradiction:** optimized ZIP `reports/feature_qa.csv` reports positives 0 for 2022–2025; the actual partitions contain 7.498 / 28.717 / 15.393 / 12.492 eligible positives, matching archived annual target data and other run reports. Root cause of the stale QA is unverified. Do not rewrite source reports or infer data corruption from that file.
- Null and label checks passed for the accessed artifacts; causal availability at issue time, satellite per-grid observation masks, WorldCover publication timing, and full raw feature regeneration are **not tested** by structural data integrity checks.

## Positive counts/rates by year and province

Denominators below exclude mask=false target rows.

| Year | Province | Eligible rows | Positives | Prevalence |
|---|---|---:|---:|---:|
| 2021 | Barat | 474,865 | 4,280 | 0.90131% |
| 2021 | Selatan | 129,210 | 789 | 0.61063% |
| 2021 | Tengah | 468,660 | 1,092 | 0.23300% |
| 2021 | Timur | 400,040 | 1,295 | 0.32372% |
| 2021 | Utara | 239,440 | 377 | 0.15745% |
| 2022 | Barat | 474,865 | 4,028 | 0.84824% |
| 2022 | Selatan | 129,210 | 601 | 0.46513% |
| 2022 | Tengah | 468,660 | 985 | 0.21017% |
| 2022 | Timur | 400,040 | 1,462 | 0.36546% |
| 2022 | Utara | 239,440 | 422 | 0.17624% |
| 2023 | Barat | 468,360 | 9,859 | 2.10500% |
| 2023 | Selatan | 127,440 | 4,838 | 3.79630% |
| 2023 | Tengah | 462,240 | 7,674 | 1.66018% |
| 2023 | Timur | 394,560 | 5,678 | 1.43907% |
| 2023 | Utara | 236,160 | 668 | 0.28286% |
| 2024 | Barat | 473,564 | 6,169 | 1.30268% |
| 2024 | Selatan | 128,856 | 1,304 | 1.01198% |
| 2024 | Tengah | 467,376 | 2,482 | 0.53105% |
| 2024 | Timur | 398,944 | 4,622 | 1.15856% |
| 2024 | Utara | 238,784 | 816 | 0.34173% |
| 2025 | Barat | 474,865 | 6,555 | 1.38039% |
| 2025 | Selatan | 129,210 | 868 | 0.67177% |
| 2025 | Tengah | 468,660 | 2,090 | 0.44595% |
| 2025 | Timur | 400,040 | 2,471 | 0.61769% |
| 2025 | Utara | 239,440 | 508 | 0.21216% |

## Remediation / next steps

Keep all source bytes immutable; attach an authored QA erratum and a schema-casting contract for replay. Recover national observation-quality evidence and target-generation scripts. Review a conservative observability policy for labels/history, freeze issue time and forecast vintages, and approve a separate replay workspace. No dataset mutation is required or authorized in Phase 0.
