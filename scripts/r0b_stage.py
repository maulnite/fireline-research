#!/usr/bin/env python3
"""Create independent read-only copies of hash-verified R0-B inputs; stdlib only."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import stat


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def stage(workspace, destination, output_manifest):
    workspace, destination = workspace.resolve(), destination.resolve()
    if workspace == destination or workspace in destination.parents:
        raise ValueError('Staging must be separate from Phase 0 source storage')
    source_root = workspace / 'sources'
    members = json.loads(Path('legacy/manifests/archive_members.json').read_text())
    expected = {(r['archive'], r['member']): r['sha256'] for r in members}
    champion = 'FIRELINE_ContextRecalibration_v4_SpatialVerified_Champion'
    deployment = 'FIRELINE_v4_Deployment_and_v7_Starter'
    optimized = 'FIRELINE_Full_Domain_4691_Optimized_v3'
    subset = 'FIRELINE_Explainable_Modeling_250Grids_v1'
    jobs = []

    def archived(archive, member, target, role):
        jobs.append((source_root / archive / member, target,
                     expected[(archive + '.zip', member)], role,
                     archive + '.zip!' + member))

    for name in ['fireline_optimized_v3_base.joblib', 'context_recalibrator_v4.joblib']:
        archived(champion, f'{champion}/models/{name}', f'models/{name}', 'stored model')
    archived(champion, f'{champion}/scripts/analyze_new_vs_recurrent.py',
             'scripts/analyze_new_vs_recurrent.py', 'original history helper; AST function only')
    archived(champion, f'{champion}/scripts/posthoc_context_recalibration.py',
             'scripts/posthoc_context_recalibration.py', 'original design helper; AST function only')
    archived(champion, f'{champion}/predictions/test_context_recalibrated_predictions.parquet',
             'references/champion_2025.parquet', 'reference only, never model input')
    archived(deployment, f'{deployment}/scripts/fireline_v4_inference.py',
             'scripts/fireline_v4_inference.py', 'unmodified original inference class')
    for prefix in ['inference_input', 'expected_output', 'reproduced_output']:
        name = prefix + '_2025-08-01.parquet'
        archived(deployment, f'{deployment}/data/{name}', f'fixture/{name}', 'archived fixture')
    archived(optimized, f'{optimized}/reports/feature_manifest.json',
             'metadata/feature_manifest.json', 'base ordered feature contract')
    archived(champion, f'{champion}/reports/posthoc_context_recalibration_metadata.json',
             'metadata/temporal_metadata.json', 'temporal ordered feature contract')
    archived(champion, f'{champion}/reports/posthoc_context_recalibration_test.csv',
             'metadata/archived_metrics.csv', 'archived metrics reference only')
    for period in ['validation', 'test']:
        archived(optimized, f'{optimized}/data/processed/predictions/{period}_predictions.parquet',
                 f'history/{period}_predictions.parquet',
                 'history reads keys/labels only; test also raw-score reference, not input scores')
    archived(subset, 'data/processed/fireline_target_v1/grid_day_target/split=train/target_year=2023/part-000.parquet',
             'history/target_2023.parquet', 'historical target labels, no model fitting')
    grid_check = json.loads(Path('legacy/manifests/grid_and_raw_lineage_checks.json').read_text())
    jobs.append((workspace / 'raw_selected/kalimantan_grid_0p1deg.csv',
                 'grid/kalimantan_grid_0p1deg.csv', grid_check['grid']['sha256'],
                 'canonical spatial coordinates', 'Phase 0 selected canonical master grid'))
    partitions = json.loads(Path('legacy/manifests/partition_audit.json').read_text())['partitions']
    for row in partitions:
        if row['file'].startswith('2025/'):
            jobs.append((workspace / 'model_partitions' / row['file'],
                         'model_ready/' + row['file'], row['sha256'],
                         'canonical 2025 model-ready input; copied unchanged', row['file']))
    records = []
    for source, relative, expected_hash, role, provenance in jobs:
        observed = sha(source)
        if observed != expected_hash:
            raise ValueError(f'Source SHA mismatch: {source}')
        target = destination / relative
        if target.exists():
            if sha(target) != expected_hash:
                raise ValueError(f'Existing staged input differs: {target}')
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)  # independent inode, never hard-link originals
        if sha(target) != expected_hash or target.stat().st_ino == source.stat().st_ino:
            raise ValueError(f'Copy verification failed: {target}')
        target.chmod(stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
        records.append(dict(path=relative, source_path=str(source.relative_to(Path.cwd())),
                            provenance=provenance, sha256=expected_hash,
                            bytes=target.stat().st_size, role=role, mode='0444'))
    result = dict(experiment_id='R0-B-20261110-01', stage_root=str(destination.relative_to(Path.cwd())),
                  independent_copies=True, files=records)
    output_manifest.parent.mkdir(parents=True, exist_ok=True)
    output_manifest.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(dict(status='PASS', files=len(records), bytes=sum(r['bytes'] for r in records))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase0', type=Path, default=Path('.local/phase0'))
    parser.add_argument('--destination', type=Path, default=Path('.local/r0b/staged'))
    parser.add_argument('--manifest', type=Path, default=Path('reports/r0b/staging_manifest.json'))
    args = parser.parse_args()
    stage(args.phase0, args.destination, args.manifest)
