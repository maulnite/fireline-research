# Phase 0 summary — owner/advisor review

Tanggal: **2026-11-10 UTC**. Scope: audit read-only; tidak ada training, tuning, optimasi, deserialization model, atau GPU job. Sumber asli tidak diubah. Input lokal di `.local/phase0/`; raw logs/private exports di `.local/phase0/logs/` (ignored Git). Referensi `ZIP!member` dapat dilacak ke SHA-256 pada [member manifest](../../legacy/manifests/archive_members.json) dan [Drive source register](../../legacy/manifests/drive_source_register.json). Listing, integrity, checksum match, stored-score recomputation, dan model inference adalah tingkatan verifikasi yang berbeda.

## Outcome and review links

Repository: **https://github.com/maulnite/fireline-research — PRIVATE**, owner account `maulnite`. Initial main commit: `0e079d5` (source/documentation skeleton only). Audit branch: `phase0/artifact-and-data-audit`; first audit commit: `f3e5ba9`. PR URL and final audit commit are recorded in the final handoff and GitHub PR, avoiding a self-referential commit hash in this file. **No merge, model fitting/tuning, public release, or GPU job.** No license imposed.

## Verified findings

- Original manifest: **20/20 artifacts SHA-256 match**, including 10 historical checkpoint ZIPs and seven original notebooks. Plus one forecast-parity ZIP integrity-checked, outside original manifest. All 59 embedded Parquets readable.
- **25/25 model-ready partitions SHA-256 match**, 1.410.988.475 bytes, **8.565.766 rows**, **4.691 grids**, 81 model features. No duplicate grid/feature-date keys or t+1/target-year alignment violations.
- Annual target/FIRMS copies match processed catalog SHA. Full-domain eligible labels agree with annual targets and independently aggregated eligible processed FIRMS; 32.837 unavailable target rows excluded by masks. This validates archived consistency, not provider-native observation completeness.
- Stored temporal scores independently reproduce ensemble AP **0.2192936877** and champion AP **0.2268615394**; historical champion report **0.2268615534** differs by ~1.4e-8 after float32 serialization. Precision **18.94448%**, recall **46.98207%**, and 30.980 alerts agree. No model inference rerun.
- Current Tableau sheet header count **59** and grid ID count **4.691 unique** verified. Broader team/PM documents were metadata-checked only; historical 58-column/110-grid/370-grid narratives were not silently promoted to current model truth.

## Priorities

**P0:** none confirmed within accessed scope; no general leakage clearance claimed.

**Confirmed P1:** 2025 benchmark reuse/promotion gates; 2024 early stopping/selection/calibration/threshold reuse; temporal context contract **23 features / binary 7/14/30d** differs from spatial **21 features / count 7/14d**; temporal CV climatology pools later-fold 2021–2023 weather; random grid holdout without buffer and preprocessing over full domain does not establish independent-region transfer. Forecast-parity source/soil/upwind contracts differ from historical ERA5 inputs. See [leakage audit](leakage_audit.md) for status and impact distinctions.

**Confirmed P2:** zero-positive optimized feature-QA report contradicts intact labels; 62 base-feature dtype differences across years; one deployment internal checksum mismatch on QA metadata. No evidence of label corruption from these defects.

**Suspected/not tested:** exact availability of daily weather/satellite inputs at issue time; negative-label physical per-grid observability; static snapshot availability; subgroup contamination by unknown history; scientific effect of fold preprocessing and spatial context. Do not infer causal ignition from no-history labels.

## Access and blockers

Primary Drive root, 10 legacy checkpoints, parity pilot, 25 partitions, early notebooks/utilities, original Markdown documentation and catalogs were accessed; selected raw master grid / 2024-08-01–2026-05-31 FIRMS CSV also downloaded and hashed. Archived target/FIRMS/static data inside ZIPs were inspected. Weather CSVs 2018–2025 and backup ZIPs 2021–2025 were listed with expected counts/sizes; not downloaded or checksum-audited. Do not append overlapping backup data. No Drive/GitHub auth blocker remains. Broader team/PM folders and strategic/responsibility/old-analysis/integration documents were metadata-checked, not content-audited.

**Historical full reproduction: BLOCKED.** Missing from the retrieved canonical archive: target/static generator scripts, national observation-quality table/metadata, full provider-native historical FIRMS export and source rasters. Archived documentation identifies their existence historically but does not supply independent raw rebuild evidence. A faithful model runtime/replay input layout also needs resolution: packaged scripts assume original-workspace paths, and optimized prediction files cannot substitute for baseline `probability` inputs.

**Stored-score audit: COMPLETE. Model inference replay: NOT RUN.** Weights/model-ready inputs are present; compatible environment/staging and reviewer acceptance are next. No claim that absent data exists elsewhere or that full training commands are ready to execute. Recover missing sources or explicitly review/limit reproduction to preserved processed inputs.

## Deliverables and reproducibility

- [Artifact inventory](artifact_inventory.md): checksums, entrypoints, environment and missing inputs.
- [Dataset integrity](dataset_integrity.md): all partitions, dates/labels/missingness and per-province prevalence.
- [Leakage/generalization/serving audit](leakage_audit.md): confirmed/suspected/not tested, P0/P1/P2.
- [Reproduction plan](reproduction_plan.md): stored-score evidence; deferred prediction-only and training order/resource budgets.
- Safe [manifests](../../legacy/manifests/), [read-only audit script](../../scripts/phase0_readonly_audit.py), [cross-check script](../../scripts/phase0_crosschecks.py).

Local raw logs: `.local/phase0/logs/`; immutable downloads: `.local/phase0/archive/`; authoritative per-ZIP member copies: `.local/phase0/sources/`; dedicated audit environment: `.local/phase0/venv/`. Large/private contents, original team documents, bootstrap, data and weights are not committed. Both audit scripts compiled and were exercised against real files; full validation is recorded locally in `validation.json` after the final pass.

Next decision belongs to Orie and the technical advisor: recover source blockers, accept evaluation/observability boundaries, then approve a bounded prediction-only R0. Phase 0 stops here; PR remains unmerged.

Targeted connected-Drive searches for the missing generator filenames and national raw archive found no source file. Broader searches located older target/static folders, whose direct listings contained processed FIRMS/grid/targets/static copies but no missing quality table or generators. Search limits and metadata are in [missing-source searches](../../legacy/manifests/missing_source_searches.json) and source register; this is not proof of absence outside accessible/indexed sources.
