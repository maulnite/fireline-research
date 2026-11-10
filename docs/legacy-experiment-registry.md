# Legacy experiment registry

Tanggal: 2026-11-10. Semua angka di bawah berasal dari handoff owner dan **belum direproduksi**. Nama historis dipertahankan untuk provenance, bukan penamaan riset baru.

| Artifact / scope | Archival claims |
|---|---|
| `FIRELINE_Full_Domain_4691_Optimized_v3.zip` | Baseline ensemble PR-AUC 0.219294 sebelum recalibration |
| `FIRELINE_ContextRecalibration_v4_SpatialVerified_Champion.zip` | Temporal 2025 PR-AUC 0.226862; ROC-AUC 0.934862; precision 18.94%; recall 46.98%; lift 31.09× pada prevalence sekitar 0.7296%; spatial PR-AUC 0.208678 |
| `FIRELINE_FixedLead_IFS_GFS_Parity_Pilot_v1.zip` | Operational forecast parity pilot; jangan samakan dengan champion training |
| Early concept / personal writeup | 110-grid / 370-grid; bukan coverage final |

Handoff menyatakan pemakaian berulang benchmark 2025. Ranking metrics bukan konfirmasi kebakaran. Manifest audit akan mencatat seluruh 10 checkpoint, checksums, scripts/configs, dan status verification tanpa mengganti arsip asli.

## Verified audit update — 2026-11-10

[ZIP manifest](../legacy/manifests/archive_verification.json) mempertahankan kesepuluh nama checkpoint asli beserta parity pilot dan hashes. [Stored-score recomputation](../legacy/manifests/stored_prediction_metrics.json) memverifikasi ensemble AP 0.2192936877098266 dan champion AP 0.22686153940543521; precision/recall/alerts cocok report. Spatial AP 0.2086784444078168 tetap **archived aggregate**, belum recomputed; spatial script memiliki 21 context features versus temporal 23. [Reproduction plan](../reports/phase0/reproduction_plan.md) mencatat batasannya.

Angka full-domain-v1 59-feature, optimized preparation 63-base + 18 tambahan, serta subset modeling table 81 total columns adalah kontrak berbeda. Jangan menyamakan total columns dengan model features atau mengganti klaim scope lebih lama.

## R0-B stored-model replay — verified, 2026-11-10

Unique ID `R0-B-20261110-01`; fixed legacy weights and temporal 23-feature contract. [R0-B report](../reports/r0b/replay_report.md) records original deployment fixture pass and full 2025 replay: all 1.712.215 base/champion stored float32 scores match exactly; alert agreement 100%. Replayed unrounded champion AP 0.226861553362262; ROC-AUC 0.9348615691703874; precision 0.1894448030987734; recall 0.4698206852385527; Brier ~0.006283348384510. Threshold retained, no fitting. Daily Recall@235 0.3675152097342299.

This advances evidence from stored-score reading to actual fixed-weight prediction replay. It neither revalidates scientific generalization nor resolves raw-source reconstruction, issue-time observability or the separate spatial contract. Mixed sklearn serialization warnings remain documented; only the selected prediction path was checked.
