# R0-C execution attempt — BLOCKED before training

Experiment ID **R0-C-20261110-01**. Owner approved the reviewed plan and explicitly authorized the original pipeline only after all readiness checks pass. The actual staging attempt failed CPU-affinity enforcement; the watchdog killed the owned child. **Training was not launched: zero Optuna trials, zero tree/isotonic/logistic fits.** No training metrics, reproduced models, prediction comparisons, subgroup results, or training runtime are available.

## GitHub integration completed

Reviewed heads and diffs were verified before each merge. [PR #1](https://github.com/maulnite/fireline-research/pull/1), head `0a56230e3792b9275b2c858b27186fb68afb8ae5`, merged with merge commit `a2f9fd7c34d2f58224ff250d85a79ed9f671796d`. PR #2 was then retargeted to main; its diff remained byte-identical and its three reviewed commits unchanged. [PR #2](https://github.com/maulnite/fireline-research/pull/2), head `0efb34fa4ebf2e25e6f933bfaf5f4608f502cea5`, merged with merge commit `9a9c766b2ca953153fa4b1a5a04d2dc911e6f6c9`. All five original audit/R0-B commits remain ancestors of main. No squash, rebase, force-push, or unrelated work was merged.

[PR #3](https://github.com/maulnite/fireline-research/pull/3) remains **OPEN and separate**, retargeted to main, reviewed head `d0824fd8c621fa3e6ed217566beda279fc3eb774`. Its 14-file diff and single plan commit were verified unchanged. The execution-result branch descends from this plan and is proposed separately against the plan branch, keeping result changes separate while #3 is open. [Integration evidence](execution/github_integration.json) records before/after snapshots.

## Readiness outcome

| Check | Outcome | Evidence / limit |
|---|---|---|
| Isolated environment | PASS | Dedicated `.local/r0c/python/` + `.local/r0c/venv/`, Python3.12.12, approved sklearn1.8.0 hash lock; shared environments untouched |
| Import/native compatibility | PASS for tested calls | XGBoost DMatrix C API, LightGBM C API, SHAP compiled-extension import, Numba numeric kernel; no estimator training; no recorded warnings |
| Controlled watchdog tests | 6 PASS | Inherited two-CPU affinity, aggregate RSS including grandchild, wall, scratch, affinity escape, detached-orphan cleanup |
| Server availability | Initial capacity sufficient | 256 logical CPUs, about1.67TiB available RAM and4.55TiB free disk at initial check; load average about79; no writable user cgroup |
| Actual guarded staging | **FAIL** | `CPU_AFFINITY_ESCAPE`; owned child SIGKILL, exit-9; elapsed0.9563s |
| Annual staging | NOT COMPLETED | Workspace was never created; no annual derivatives/copies produced |
| Annual row/value/order/target/hash verification | NOT EXECUTED | Requires successful staging; previous plan preflight is not substituted as proof |
| READY_TO_TRAIN frozen manifest | NOT CREATED | [Blocked-attempt manifest](execution/attempt_manifest.json) freezes what happened; does not certify launch readiness |
| Training / Optuna / comparison | NOT EXECUTED | Critical stop condition reached before any fitting; no retry or workaround |

Full [environment smoke evidence](execution/environment_smoke.json) includes package versions, native libraries, platform, and lock SHA. Approved mixed-version limitation remains: historical temporal metadata indicates sklearn1.8.0 while embedded base LabelEncoder/Isotonic objects indicate1.9.0. Choosing the approved1.8.0 runtime does not certify exact original training provenance.

## Resource-enforcement blocker

The new [process-tree guard](../../scripts/r0c_resource_guard.py) restricts inherited affinity and checks every observed thread, sums process RSS conservatively including monitor/shared pages, checks scratch/wall, and kills only its own descendants on violation. Linux child-subreaper behavior also tracks detached orphans. [Tests](../../tests/test_r0c_resource_guard.py) and [validation summary](execution/resource_guard_validation.json) demonstrate six controlled subprocess cases. There is no writable cgroup; RSS/scratch monitoring is sampled (0.5s in the actual attempt), so this is not a kernel quota or proof of transient maxima between samples.

Actual preparation used the stricter reviewed preparation budget: two CPUs `[0,1]`, RSS8GiB, wall1.800s, scratch40GiB. [Runtime evidence](execution/staging_resources.json) records:

- Violation: `CPU_AFFINITY_ESCAPE`; child returncode-9; elapsed0.9563225158490241s.
- Peak sampled aggregate RSS33.554.432bytes (32MiB); child rusage max RSS96.256KiB (94MiB), illustrating that sampled RSS can miss shorter peaks.
- Peak conservative scratch accounting2.940.563.456bytes (~2.74GiB); includes environment/cache logical sizes and may count hardlinked package files more than once.
- Peak two processes including monitor. No RSS, scratch, or wall limit violation was reported; CPU-affinity compliance failed.

Command submitted to the guard:

```text
.local/r0c/venv/bin/python scripts/r0c_prepare_inputs.py --stage --report reports/r0c/execution/staging_preflight.json
```

Confirmed: the guard observed an affinity outside its permitted CPU set and stopped the staging child before workspace creation. **Unresolved:** exact offending thread ID, observed mask, and root cause; the current summary did not capture those details. Native-startup behavior is a hypothesis, not a verified diagnosis. Import-only checks do not establish every native thread's affinity compliance. Passing unit tests did not establish successful end-to-end enforcement for this workload.

Following the owner's Critical condition, no restaging, limit increase, affinity workaround, training, or search retry was attempted. Resolution requires diagnosing the thread/mask event and demonstrating native-workload compliance with the approved CPU cap before any resumed attempt. The remaining staging equality/order/target verification, server recheck, and frozen READY_TO_TRAIN manifest must then pass; existing conditional training authorization does not bypass these gates.

## Integrity, artifacts, and scientific scope

After the stop, all **39 original input/script/reference hashes** were independently rechecked with stdlib hashing under two-CPU affinity: zero mismatches. Canonical datasets/checkpoints remain unchanged. The reviewed plan and dependency lock are unchanged. Isolated packages, cache, raw logs, and private diagnostic samples stay under `.local/r0c/` outside Git; small authored JSON summaries, scripts, and this report are committed.

The approved training cap remains8 CPU,64GiB aggregate RSS,4h pipeline,40GiB scratch,0GPU. None of the original12 trials,31 tree fits,2 isotonic fits, or1 temporal logistic fit was executed. Historical AP/ROC/precision/recall/Brier/Recall@K values are available in the [plan](execution_plan.md) and R0-B evidence; they are **not R0-C results** and are not copied into a reproduced-results table.

All limitations in the accepted plan remain: processed-input reproduction scope, pooled2021–2023 climatology, 2024 selection/calibration/threshold reuse, random spatial holdout without buffer, missing-history/observation semantics, realized-weather issue-time mismatch, and historical2025 reuse including ablation/explainability. Temporal23-feature and spatial21-feature contracts remain separate. No hyperparameter/feature/preprocessing changes were made, no 2025-based selection occurred, and no B0 or new modeling began.
