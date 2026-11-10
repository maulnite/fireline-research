#!/usr/bin/env python3
"""Run the authorized original two-stage recipe once, under the external guard."""
import argparse
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time

from r0c_prepare_inputs import ROOT, digest, require


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True)
    args = parser.parse_args()
    manifest_path = ROOT / args.manifest
    manifest = json.loads(manifest_path.read_text())
    require(manifest['status'] == 'READY_TO_TRAIN', 'Launch manifest is not ready')
    require(manifest['training_authorized'] is True, 'Training not authorized')
    parent_command = Path(f'/proc/{os.getppid()}/cmdline').read_bytes().decode().split('\0')
    require(any(part.endswith('scripts/r0c_resource_guard.py') for part in parent_command),
            'Training must be a direct child of the resource guard')
    for option, expected in manifest['required_guard_arguments'].items():
        require(option in parent_command and
                parent_command[parent_command.index(option) + 1] == expected,
                f'External guard limit mismatch: {option}')
    require(sorted(os.sched_getaffinity(0)) == manifest['cpu_affinity'], 'Guard CPU mask mismatch')
    for name, value in manifest['environment_variables'].items():
        require(os.environ.get(name) == value, f'Environment drift: {name}')
    require(sys.executable == manifest['python_executable'], 'Wrong isolated interpreter')
    for record in manifest['immutable_inputs']:
        require(digest(ROOT / record['path']) == record['sha256'], f"Input hash changed: {record['path']}")
    for path, sha in manifest['code_sha256'].items():
        require(digest(ROOT / path) == sha, f'Code/lock hash changed: {path}')
    workspace = ROOT / manifest['workspace']
    # Exclusive marker prevents any duplicate execution, including after failure.
    with (workspace / 'TRAINING_STARTED.json').open('x') as stream:
        stream.write(json.dumps({'experiment_id': manifest['experiment_id'],
                                 'manifest_sha256': digest(manifest_path),
                                 'start_unix_seconds': time.time()}, indent=2) + '\n')
    resource.setrlimit(resource.RLIMIT_AS, (64 * 2**30, 64 * 2**30))
    logs = workspace / 'logs'
    observer = ROOT / 'scripts/r0c_observe_entrypoint.py'
    sources = {r['destination']: r for r in json.loads((ROOT / 'configs/r0c/plan.json').read_text())['copy_inputs']}
    stages = []
    started = time.monotonic()
    for name, relative in [('base', 'base/scripts/train_optimized_challenger.py'),
                           ('temporal', 'temporal/scripts/posthoc_context_recalibration.py')]:
        script = workspace / relative
        command = [sys.executable, str(observer), '--script', str(script),
                   '--sha256', sources[relative]['sha256'],
                   '--events', str(logs / f'{name}_fits.jsonl'),
                   '--summary', str(logs / f'{name}_observation.json')]
        begin = time.monotonic()
        with (logs / f'{name}_training.log').open('x') as log:
            completed = subprocess.run(command, cwd=workspace / name, stdout=log, stderr=subprocess.STDOUT)
        stage = dict(name=name, command=command, returncode=completed.returncode,
                     elapsed_seconds=time.monotonic() - begin)
        stages.append(stage)
        (workspace / 'pipeline_stages.json').write_text(json.dumps(stages, indent=2) + '\n')
        require(completed.returncode == 0, f'Original {name} entrypoint failed; no automatic retry')
        if name == 'base':
            outputs = workspace / 'base/optimization_outputs'
            for path in ('models/fireline_optimized_challenger.joblib', 'models/xgb_tuned_challenger.ubj',
                         'reports/run_metadata.json', 'explainability/shap_global_importance.csv'):
                require((outputs / path).is_file(), f'Original base artifact missing: {path}')
            destination = workspace / 'temporal/data/source_predictions'
            destination.mkdir(parents=True, exist_ok=False)
            transferred = []
            for period in ('validation', 'test'):
                source = outputs / f'predictions/{period}_predictions.parquet'
                target = destination / source.name
                shutil.copyfile(source, target)
                require(digest(source) == digest(target), 'New base prediction transfer changed bytes')
                target.chmod(0o444)
                transferred.append({'source': str(source.relative_to(ROOT)),
                                    'target': str(target.relative_to(ROOT)), 'sha256': digest(target)})
            (workspace / 'new_base_to_temporal_lineage.json').write_text(json.dumps(transferred, indent=2) + '\n')
    require((workspace / 'temporal/models/context_recalibrator_v4.joblib').is_file(), 'Temporal model missing')
    require((workspace / 'temporal/predictions/test_context_recalibrated_predictions.parquet').is_file(), 'Temporal prediction missing')
    result = dict(status='PIPELINE_COMPLETED', experiment_id=manifest['experiment_id'],
                  elapsed_seconds=time.monotonic() - started, stages=stages,
                  manifest_sha256=digest(manifest_path), historical_recipe_modified=False)
    (workspace / 'pipeline_completed.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    main()
