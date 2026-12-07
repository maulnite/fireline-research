# Research roadmap

Tanggal: 2026-11-10. R0-C historical procedural reproduction diterima, dengan numerical discrepancies retained. B0 dan E01–E06 belum dieksekusi; setiap langkah memerlukan review/otorisasi sesuai scope.

| ID | Rencana |
|---|---|
| R0-historical-reproduction | Recompute stored predictions/models dahulu; eventual exact retraining |
| B0-verified-baseline | Baseline konsisten dengan audit dan evaluation contract |
| E01-strong-tabular-benchmarks | CatBoost/XGBoost/LightGBM dan tabular baselines |
| E02-ignition-aware-learning | Definisi dan validasi subgroup tanpa local history; label tetap anomaly |
| E03-spatial-context-learning | Spatial context dan out-of-region transfer |
| E04-spatiotemporal-models | Kandidat opsional ConvLSTM/GNN/temporal DL |
| E05-forecast-consistent-learning | Forecast parity dan serving compatibility |
| E06-ensemble-calibration | Ensemble dan calibration |

Tidak ada arsitektur diprioritaskan karena GPU. Sebelum optimasi: rolling/OOF development, independent holdout, alert budget, subgroup definitions, environment, dan immutable experiment manifests.

## R0 progress — 2026-11-10

R0-B historical stored-model prediction replay completed under explicit owner authorization; fixture and full-2025 fixed-weight prediction parity passed. See [replay report](../reports/r0b/replay_report.md). Historical retraining, B0 and E01–E06 remain unexecuted and require review; original Phase 0 limitations remain.

R0-B has passed owner technical review; [PASS-gate hardening](../reports/r0b/pass_gate_hardening.json) preserves accepted evidence. R0-C is now [planned for review](../reports/r0c/execution_plan.md), using verified processed 81-feature inputs and preserving original search, calibration and methodological limitations. Input preflight passed; training dependencies have not been installed and no training/HPO has run. Runtime contract, proposed budget/tolerances, staging and effective resource enforcement are prerequisites to execution.

R0-C execution was subsequently approved conditionally. The [actual attempt](../reports/r0c/execution_report.md) installed the isolated approved runtime and passed native smoke/guard unit tests, then stopped on CPU_AFFINITY_ESCAPE during staging. Status BLOCKED_PRETRAINING: no fit/trial, annual derivative, or training metric. PR #1/#2 merged as authorized; PR #3 remains separate. Resolve enforcement and all remaining readiness gates before any resumed execution; do not start B0/new experiments.

Latest diagnostic-only assignment resolved the DuckDB startup-affinity blocker and verified19 read-only staged artifacts in **R0-C-20261110-02-STAGING**. See [RCA/staging report](../reports/r0c/affinity_diagnostics/README.md). Historical attempt01 remains blocked and unchanged; no training/HPO/fitting was performed. The current task stops for technical review and does not advance to B0 or new modeling.

## Current handoff

Training03 completed once under approved limits and owner accepted its procedural reproduction. [Final numerical investigation](../reports/r0c/forensics_04/README.md) is closed with producer-level discrepancies retained; no full numerical parity claim. Earlier progress paragraphs above describe prior task boundaries, not current execution state.

[B0 Verified Baseline evaluation protocol](b0/evaluation_protocol.md), ID B0-PROTOCOL-20261110-01, is proposed only: temporal folds, as-of availability, train-only preprocessing, buffered province transfer, new-hotspot/unknown-coverage groups, fixed Top-K and forecast-vintage gates. Raw lineage, observation opportunity, forecast archive and independent-holdout registration are still prerequisites. No B0 or E01–E06 training, new search or automatic merge is authorized.
