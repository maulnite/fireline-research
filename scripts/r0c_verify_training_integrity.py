#!/usr/bin/env python3
"""Post-run immutable-source/evidence check, with no ML imports or fitting."""
import argparse
import datetime
import hashlib
import importlib.metadata
import json
from pathlib import Path
import subprocess

from r0c_prepare_inputs import ROOT, digest, require


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', default='configs/r0c/training_03_ready.json')
    parser.add_argument('--report', default='reports/r0c/training_03/post_run_integrity.json')
    args = parser.parse_args()
    output = ROOT / args.report
    require(not output.exists(), 'Refusing to overwrite integrity evidence')
    manifest_path = ROOT / args.manifest
    manifest = json.loads(manifest_path.read_text())
    workspace = ROOT / manifest['workspace']
    started = json.loads((workspace / 'TRAINING_STARTED.json').read_text())
    completed = json.loads((workspace / 'pipeline_completed.json').read_text())
    require(started['manifest_sha256'] == completed['manifest_sha256'] == digest(manifest_path),
            'Frozen READY_TO_TRAIN manifest changed')
    require(manifest_path.stat().st_mode & 0o777 == 0o444, 'Launch manifest lost read-only mode')
    readiness = json.loads((ROOT / 'reports/r0c/training_03/readiness_checks.json').read_text())
    checks = []
    for record in readiness['checked_hashes']:
        require(digest(ROOT / record['path']) == record['sha256'], f"Original/source hash drift: {record['path']}")
        checks.append(record)
    for record in manifest['immutable_inputs']:
        target, source = ROOT / record['path'], ROOT / record['verified_staging_source']
        require(digest(target) == digest(source) == record['sha256'], f'Independent input drift: {target}')
        require(target.stat().st_mode & 0o777 == source.stat().st_mode & 0o777 == 0o444,
                f'Read-only mode drift: {target}')
        require((target.stat().st_dev, target.stat().st_ino) !=
                (source.stat().st_dev, source.stat().st_ino), f'Staging alias: {target}')
    for mapping in ['code_sha256', 'readiness_evidence_sha256']:
        for path, sha in manifest[mapping].items():
            require(digest(ROOT / path) == sha, f'Frozen implementation/evidence drift: {path}')
    versions = {name: importlib.metadata.version(name) for name in readiness['versions']}
    require(versions == readiness['versions'], 'Isolated dependency versions changed')
    prefixes = ['reports/phase0', 'reports/r0b', 'reports/review',
                'reports/r0c/execution', 'reports/r0c/execution_report.md',
                'reports/r0c/affinity_diagnostics', 'configs/r0c/staging_attempt_02.json']
    raw = subprocess.check_output(['git', 'ls-tree', '-r', '-z', manifest['integrated_main_commit'],
                                   '--', *prefixes], cwd=ROOT)
    preserved = []
    for entry in raw.split(b'\0'):
        if not entry:
            continue
        metadata, name = entry.split(b'\t', 1)
        blob = metadata.split()[2].decode()
        path = name.decode()
        expected = hashlib.sha256(subprocess.check_output(['git', 'cat-file', 'blob', blob], cwd=ROOT)).hexdigest()
        require(digest(ROOT / path) == expected, f'Prior accepted evidence changed: {path}')
        preserved.append(dict(path=path, sha256=expected))
    result = dict(status='PASS', experiment_id=manifest['experiment_id'],
        timestamp_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        manifest_sha256=digest(manifest_path), original_and_staging_checks=checks,
        independent_readonly_copies_verified=len(manifest['immutable_inputs']),
        all_frozen_code_and_readiness_hashes_match=True, dependency_versions=versions,
        preserved_prior_evidence=preserved, fitting_executed=False)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'status': 'PASS', 'checked_sources': len(checks),
                      'preserved_evidence_files': len(preserved)}), flush=True)


if __name__ == '__main__':
    main()
