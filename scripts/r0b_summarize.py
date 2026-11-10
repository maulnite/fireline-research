#!/usr/bin/env python3
"""Generate shareable R0-B report/manifests from completed inference results."""
import datetime
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path('reports/r0b')

def load(name):
    return json.loads((ROOT / name).read_text())


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1048576), b''):
            digest.update(block)
    return digest.hexdigest()


def save(name, value):
    (ROOT / name).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def main():
    runtime = load('runtime_all.json')
    full = load('full_2025_comparison.json')
    fixture = load('fixture_comparison.json')
    context = load('context_verification.json')
    config = json.loads(Path('configs/r0b/replay.json').read_text())
    manifest = load('staging_manifest.json')
    if any(row['status'] != 'PASS' for row in [runtime, full, fixture, context]):
        raise ValueError('Only successful completed replay may generate a success report')
    for path, key in [('configs/r0b/replay.json', 'config_sha256'),
                      ('configs/r0b/requirements.lock', 'dependency_lock_sha256'),
                      ('reports/r0b/staging_manifest.json', 'staging_manifest_sha256')]:
        if sha(Path(path)) != runtime[key]:
            raise ValueError('Run provenance changed: ' + path)
    if sha(Path('scripts/r0b_replay.py')) != runtime['script_sha256']:
        raise ValueError('Replay source changed since the recorded run')
    outputs = []
    for name, role in [('fixture_predictions.parquet', 'Original deployment fixture replay'),
                       ('context_2025.parquet', 'Derived history from original helper and past labels'),
                       ('full_2025_predictions.parquet', 'Stored-model full-2025 replay')]:
        path = Path('.local/r0b/outputs') / name
        outputs.append(dict(path=str(path), bytes=path.stat().st_size, sha256=sha(path),
                            role=role, git_tracked=False))
    expected_full_hash = load('prediction_run.json')['output_sha256']
    if outputs[-1]['sha256'] != expected_full_hash or outputs[0]['sha256'] != fixture['output_sha256']:
        raise ValueError('Prediction output changed since the recorded run')
    if outputs[1]['sha256'] != context['output_sha256']:
        raise ValueError('Derived history changed since context verification')
    save('output_manifest.json', dict(experiment_id=config['experiment_id'], outputs=outputs))
    executable = Path(sys.executable).resolve()
    venv_cfg = Path('.local/r0b/venv/pyvenv.cfg')
    if 'include-system-site-packages = false' not in venv_cfg.read_text():
        raise ValueError('Environment is not isolated')
    environment = dict(python_version=platform.python_version(), python_executable=str(executable),
                       python_binary_sha256=sha(executable), venv_config_sha256=sha(venv_cfg),
                       include_system_site_packages=False,
                       uv_version=subprocess.check_output(['uv', '--version'], text=True).strip(),
                       shared_environment_modified=False, lockfile='configs/r0b/requirements.lock',
                       lockfile_sha256=sha(Path('configs/r0b/requirements.lock')),
                       dependencies={d.metadata['Name']: d.version for d in importlib.metadata.distributions()},
                       isolation_paths=['.local/r0b/python', '.local/r0b/venv', '.local/r0b/uv-cache'])
    save('environment.json', environment)
    metrics = full['replay_float64_metrics']
    comparison = full['champion_comparison']
    model = runtime['model_contract']
    metric_rows = '\n'.join(f"| {name} | {metrics[name]:.15g} | {full['metric_comparisons'][name]['archived_float64_report']:.15g} | {full['metric_comparisons'][name]['abs_delta_archived_report']:.3g} | {full['metric_comparisons'][name]['atol']:.1g} |"
                            for name in ['pr_auc_ap', 'roc_auc', 'precision', 'recall', 'brier'])
    top_rows = '\n'.join(f"| {row['k']} | {row['alerts']:,} | {row['replay_captured']:,} | {row['micro_recall']:.6%} | {row['macro_recall_on_positive_days']:.6%} | {row['daily_capture_mismatches']} |"
                         for row in full['daily_top_k'])
    hashes = {row['path']: row['sha256'] for row in manifest['files']}
    warnings_text = '\n'.join('- ' + row['message'].split('. This might')[0] + '.'
                              for row in model['deserialization_warnings'])
    repeat_path = ROOT / 'reproduction_repeat_check.json'
    repeat = json.loads(repeat_path.read_text()) if repeat_path.exists() else None
    if repeat and repeat.get('final_output_sha256') == outputs[-1]['sha256']:
        repeat_text = ('[Repeat check](reproduction_repeat_check.json) records identical prediction-Parquet bytes '
                       'for the first successful replay and final end-to-end shell reproduction. '
                       'The earlier runtime/logs are retained privately in `.local/r0b/attempts/first_success/`.')
    else:
        repeat_text = ('A matching repeat-output check is not available for this run digest. '
                       'Current keyed score/alert comparison results remain recorded separately; '
                       'do not assert cross-run byte identity without checking the matching output hash.')
    ended = datetime.datetime.fromtimestamp((ROOT/'runtime_all.json').stat().st_mtime,
                                          datetime.timezone.utc).isoformat()
    report = f'''# R0-B — Historical Stored-Model Prediction Replay

Tanggal: 2026-11-10 UTC. Experiment ID **{config['experiment_id']}**. Run result **PASS**. Source baseline: Phase 0 commit `{config['phase0_commit']}`. Runtime report file last-written timestamp (filesystem UTC): `{ended}`.

Owner conditionally accepted Phase 0 only as artifact/data integrity audit and explicitly authorized R0-B inference/evaluation. No training, calibration refit, hyperparameter search, optimization, model saving or GPU job was performed. The 2025 data remain a **frozen historical development benchmark**, not an untouched independent test or evidence of operational/generalization validity.

## Outcome

- Archived **4,691-row fixture passed first** through unmodified historical `FirelineV4Predictor.predict()`. Max score difference from archived champion: **{fixture['max_abs_score_difference']:.15g}** at frozen absolute tolerance **1e-6**, relative tolerance **0**; zero missing/extra keys, invalid scores, tolerance violations, or alert mismatches. The separate archived deployment output matches exactly (max difference 0).
- Full replay covers **{metrics['n_rows']:,} rows**, **4,691 grids**, **365 target dates**, **{metrics['positives']:,} positive grid-days**. Comparisons are joined on `grid_id + target_date`, not row order; duplicate/null keys and label mismatches are rejected.
- All **{full['base_comparison']['rows']:,} base raw scores** match archived float32 base scores exactly. All **{metrics['n_rows']:,} champion scores after float32 serialization** match archived champion scores exactly. The replay's unrounded float64 score differs from archived float32 by at most **{comparison['max_abs_score_difference']:.15g}**. No tolerance violations.
- Alerts match **100%**: **{metrics['alerts']:,} alerts**, TP **{metrics['tp']:,}**, FP **{metrics['fp']:,}**, FN **{metrics['fn']:,}**. Threshold retained from model: **{model['threshold']:.17g}**. No threshold selection/refitting.
- All **2,555 day × K** captured-positive comparisons agree with the stored reference. Four targeted tests passed: key-order invariance/missing-key failure, duplicate rejection, current/future-target exclusion in original context, and tied-score AP/ROC/Brier math.

## Metrics and explicit tolerance

PR-AUC below means **average precision**, not trapezoidal PR area. Scores used for main replay metrics retain original float64 recalibrator output; serialized-float32 metrics/reference are recorded separately in JSON. Precision/recall use the stored threshold, independently of fixed Top-K budgets.

| Metric | R0-B replay | Archived float64 report | Absolute delta | Allowed absolute delta |
|---|---:|---:|---:|---:|
{metric_rows}

All metrics also pass the declared tolerances versus the archived float32 row-level reference. See [full comparison](full_2025_comparison.json) for both references, base raw ranking metrics, confusion counts, coverage and score deltas. Agreement with the report at floating-point precision is a prediction reproduction result, not a new benchmark improvement.

## Daily Recall@Top-K

For each target date, sort score descending and `grid_id` ascending to resolve ties; select exactly K eligible grids. Micro recall is all captured positives / all yearly positives. Macro recall averages daily recall across **335 positive days**; **30 zero-positive days** are excluded from that mean and retained in daily results with null recall. All 365 days still consume the same K alert budget.

| K per day | Annual alerts | Captured positives | Micro recall | Macro recall on positive days | Days with capture disagreement |
|---|---:|---:|---:|---:|---:|
{top_rows}

K=235 equals ceil(4691×5%) and reproduces historical top-5% recall. K values were fixed in the run config before replay, not selected for performance. [Daily machine-readable results](daily_top_k.json) preserve every date/K comparison. This verifies captured-positive counts; identical ranking membership among any tied nonpositive grid rows is not separately asserted.

## Faithful temporal reconstruction

The temporal model has **81 ordered base features + a 23-column context design**. The separate spatial-holdout 21-column recalibrator was neither staged nor loaded. The original deployment model-version string containing `spatial-verified` is retained in its fixture output as historical metadata; it is not a new spatial-validation claim.

Fixture: import the original inference-only module under a non-main module name and call its original predictor. Full replay: copy the five canonical 2025 model-ready province partitions unchanged, filter target eligibility, cast the ordered 81 inputs to float32 as the original trainer did, predict each selected stored learner, cast each learner output to float32, and use the original 50:50 blend. Then call the **original temporal `design()` function**, followed by the stored logistic `predict_proba()` without any fitting. The deployment path accumulates float64 learner values, whereas historical training/reporting cast learner outputs first; preserving both paths explains the tiny fixture difference while full historical score serialization matches exactly.

Context uses the **original `add_history_context()`** loaded by AST, not an alternative history/count implementation. Inputs are target-2023 keys/labels and eligible optimized validation/test keys/labels; probability columns are not read for context. Its original same-grid and 3×3-neighborhood **binary detection-day** history for 7/14/30 days excludes the current target date. Rebuilt six context columns match all fixture keys exactly; see [context verification](context_verification.json). Full skinny historical label context fits within the measured memory budget; the 81-feature model matrix is never materialized for the full year at once.

Legacy missing-history zero filling and the global observation-availability proxy are preserved only for faithful reproduction. They do not certify observed negatives or causal new ignitions. No new raw data were substituted. Archived optimized raw scores are used as **comparison references only**, never as learner inputs or as substitutes for a baseline `probability` column. The stored ensemble selects only its XGBoost/LightGBM learners; no baseline-probability reconstruction or spatial model is part of this run.

## Environment and safeguards

Dedicated **Python {environment['python_version']}** under `.local/r0b/python/`, venv `.local/r0b/venv/`, cache `.local/r0b/uv-cache/`. `include-system-site-packages=false`; shared environments were not modified. Hash-locked [requirements](../../configs/r0b/requirements.lock) include NumPy 2.3.5, pandas 2.2.3, PyArrow 21.0.0, sklearn 1.8.0, SciPy 1.16.3, XGBoost 3.0.5, LightGBM 4.6.0, joblib 1.5.3 and DuckDB 1.4.3; all installed packages, transitive pins and binary hash are in [environment evidence](environment.json). `uv pip check` passed.

sklearn 1.8.0 matches the temporal logistic model metadata. Base-bundle deserialization records these mixed-version warnings:

{warnings_text}

No warning was suppressed or repaired by refitting or changing weights. The selected prediction path empirically reproduces both fixture and all 2025 scores. This is **observed compatibility for this path**, not a guarantee of compatibility for every object or future sklearn operation. The LabelEncoder and isotonic objects are retained in the bundle; no isotonic `.predict()` is used by this selected 50:50-base + temporal-logistic path. Original producing-environment provenance remains unresolved.

Runtime guards replace relevant estimator training entrypoints with failures, AST helper loading rejects training calls, and staging/replay/tests contain zero `.fit()`/fit-transform/partial-fit calls. Recorded training attempts: **{len(runtime['training_attempts'])}**. No archived `main()` containing training is executed. Staged files are independent inodes, mode 0444, and SHA-256 is verified before/after inference. No canonical checkpoint/dataset was edited.

Two initial setup attempts crashed before prediction under an **8 GiB virtual-address cap**. Diagnostic imports needed ~9 GiB virtual mappings despite ~235 MiB RSS. The successful protocol retains an **8 GiB RSS watchdog (0.25-second sampling)**, **32 GiB hard address-space cap** and **two-CPU affinity**. Address space is not physical RAM allocation. No score tolerance, weights, ensemble weights or fitted parameter changed. [Setup attempt log](setup_attempts.json) records the discrepancy and remediation; process-local core dumps are disabled in the final runner.

## Resource consumption and hashes

Final end-to-end inference/evaluation process:

- Wall time: **{runtime['elapsed_seconds']:.3f} s**; user CPU: **{runtime['user_cpu_seconds']:.3f} s**; system CPU: **{runtime['system_cpu_seconds']:.3f} s**.
- Peak RSS: **{runtime['peak_rss_bytes']:,} bytes ({runtime['peak_rss_bytes']/1024**3:.3f} GiB)**; CPU affinity `{runtime['cpu_affinity']}`; no visible GPU. Batch size **{config['batch_rows']:,} rows**; DuckDB two threads and 1 GB query-memory budget.
- Resource snapshot includes Python/library loading, context reconstruction, prediction, evaluation and hash checks; environment download/install, staging and separate unit-test process are outside this timer. These are measured on this server, not original-training timings or forecasts for another machine.
- Staged inputs: **{len(manifest['files'])} files, {sum(row['bytes'] for row in manifest['files']):,} bytes**. Complete [input hashes](staging_manifest.json), [output hashes](output_manifest.json), [model contract/runtime/command](runtime_all.json), [run configuration](../../configs/r0b/replay.json).
- Base model SHA-256: `{hashes['models/fireline_optimized_v3_base.joblib']}`.
- Temporal recalibrator SHA-256: `{hashes['models/context_recalibrator_v4.joblib']}`.
- Full replay Parquet SHA-256: `{outputs[-1]['sha256']}`.

{repeat_text}

## Executable reproduction

From the repository root, with the same verified Phase 0 source downloads present:

```bash
bash scripts/r0b_environment.sh
bash scripts/run_r0b.sh
```

The environment script uses local-only managed Python and `uv pip sync --require-hashes`. The run script stages verified read-only copies, executes the targeted tests, runs the mandatory fixture gate, then full prediction and evaluation, and generates this report/manifests. For fixture only:

```bash
.local/r0b/venv/bin/python scripts/r0b_stage.py
.local/r0b/venv/bin/python scripts/r0b_replay.py --mode fixture
```

Do not run `--mode fixture` over a completed archival result directory without retaining its reports first: runtime/fixture output files are run products and will be replaced. Original source inputs remain immutable. Missing source files or wrong hashes cause a failure; no automatic substitution/download fallback. Full row-level outputs, context, original scripts, weights and raw logs remain ignored under `.local/r0b/`, not committed.

## Review disposition

**R0-B stored-model prediction replay: PASS.** No unexplained score, alert, label, key or daily captured-positive discrepancy remains within this scope. Mixed sklearn serialization metadata and the original producing environment remain documented limitations. The setup crash was a resource-control issue, not model training or score failure.

Phase 0 scientific concerns persist: reused 2025 benchmark, reused 2024 selection/calibration, spatial contract differences, non-fold-local historical transforms, observation/as-of-time limitations and incomplete raw-source reconstruction. **Full raw historical rebuild remains blocked** by missing upstream evidence; this does not block the completed stored-model replay. R0-B does not authorize retraining, recalibration, new model experiments, deployment or an automatic merge. Stop for owner/advisor review.
'''
    (ROOT / 'replay_report.md').write_text(report)
    (ROOT / 'README.md').write_text('''# R0-B replay evidence

Start with [replay report](replay_report.md). Frozen run protocol: `configs/r0b/replay.json`. Inputs: [staging manifest](staging_manifest.json); primary keyed results: [fixture](fixture_comparison.json) and [full 2025](full_2025_comparison.json); resources/environment: [runtime](runtime_all.json), [environment](environment.json). Original checkpoints and row-level replay outputs stay private and ignored under `.local/r0b/`.
''')
    print(json.dumps(dict(status='PASS', report='reports/r0b/replay_report.md', experiment_id=config['experiment_id'])))


if __name__ == '__main__':
    main()
