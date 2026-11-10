#!/usr/bin/env python3
"""Revalidate immutable inputs/runtime; exercise eight-CPU native calls, NO FIT."""
import argparse
import datetime
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import re
import resource
import shutil
import sys
import time
import traceback
import warnings

from r0c_prepare_inputs import ROOT, digest, require
from r0c_duckdb import import_bounded_duckdb


def cpu_counters():
    return {int(parts[0][3:]): list(map(int, parts[1:]))
            for line in Path('/proc/stat').read_text().splitlines()
            if (parts := line.split()) and re.fullmatch(r'cpu\d+', parts[0])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True)
    args = parser.parse_args()
    report = ROOT / args.report
    require(not report.exists(), 'Refusing to overwrite readiness evidence')
    started = time.monotonic()
    result = dict(status='FAIL', fitting_executed=False,
                  experiment_id='R0-C-20261110-03-TRAIN',
                  timestamp_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    try:
        cpus = sorted(os.sched_getaffinity(0))
        require(len(cpus) == 8, 'Native readiness must run under exactly eight permitted CPUs')
        require(os.environ.get('CUDA_VISIBLE_DEVICES') == '', 'GPU visibility must be disabled')
        for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
            require(os.environ.get(name) == '8', f'Wrong native-thread contract: {name}')
        resource.setrlimit(resource.RLIMIT_AS, (64 * 2**30, 64 * 2**30))
        require(sys.version_info[:3] == (3, 12, 12), 'Python version drift')
        expected_versions = {}
        for line in (ROOT / 'configs/r0c/requirements.proposed.lock').read_text().splitlines():
            match = re.match(r'^([\w.-]+)==([^\s\\]+)', line)
            if match:
                expected_versions[match[1]] = match[2]
        versions = {name: importlib.metadata.version(name) for name in expected_versions}
        require(versions == expected_versions, 'Installed versions differ from reviewed hash lock')
        require(versions['scikit-learn'] == '1.8.0', 'Approved sklearn runtime changed')
        plan_path = ROOT / 'configs/r0c/plan.json'
        plan = json.loads(plan_path.read_text())
        prior = json.loads((ROOT / 'reports/r0c/affinity_diagnostics/staged_file_manifest.json').read_text())
        prior_verification = json.loads((ROOT / 'reports/r0c/affinity_diagnostics/staging_02_verification.json').read_text())
        require(prior_verification['status'] == 'STAGING_VERIFIED', 'Prior exhaustive verification missing')
        require(prior_verification['original_plan_sha256'] == digest(plan_path), 'Original plan changed')
        checked = []
        for record in plan['model_ready_partitions'] + plan['copy_inputs']:
            require(digest(ROOT / record['source']) == record['sha256'], f"Source hash changed: {record['source']}")
            checked.append({'path': record['source'], 'sha256': record['sha256']})
        for record in prior['files']:
            path = ROOT / record['path']
            require(digest(path) == record['sha256'], f'Staged hash changed: {path}')
            require(path.stat().st_mode & 0o777 == 0o444, f'Staged input not read-only: {path}')
            checked.append({'path': record['path'], 'sha256': record['sha256']})
        original = json.loads((ROOT / 'reports/r0b/staging_manifest.json').read_text())
        models = [r for r in original['files'] if r['role'] == 'stored model']
        for record in models:
            require(digest(ROOT / record['source_path']) == record['sha256'], 'Stored model changed')
            checked.append({'path': record['source_path'], 'sha256': record['sha256']})
        fixture_record = next(r for r in original['files'] if r['path'] == 'fixture/inference_input_2025-08-01.parquet')
        require(digest(ROOT / fixture_record['source_path']) == fixture_record['sha256'], 'Archived fixture changed')

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            duckdb = import_bounded_duckdb(threads=8)
            import joblib
            import numpy as np
            import pandas as pd
            import pyarrow as pa
            import pyarrow.parquet as pq
            import scipy.linalg
            import lightgbm as lgb
            import xgboost as xgb
            import sklearn
            import optuna
            import shap
            import nbformat
            from threadpoolctl import threadpool_info

            feature_manifest = json.loads((ROOT / plan['workspace'].replace('R0-C-20261110-01', 'R0-C-20261110-02-STAGING') /
                                            'base/reports_challenger/feature_manifest.json').read_text())
            features = feature_manifest['features']
            require(len(features) == len(set(features)) == 81, 'Feature order invalid')
            stage_root = ROOT / '.local/r0c/runs/R0-C-20261110-02-STAGING'
            for year in range(2021, 2026):
                path = stage_root / f'base/challenger_parquet/modeling_{year}.parquet'
                require(pq.ParquetFile(path).metadata.num_rows == next(r['rows'] for r in prior_verification['years'] if r['year'] == year), 'Annual row count changed')
                require(next(r['model_feature_selection_order'] for r in prior_verification['years'] if r['year'] == year) == features, 'Feature order changed')
            with duckdb.connect(config={'threads': 8, 'pin_threads': 'off', 'memory_limit': '1GB'}) as con:
                require(con.sql("SELECT current_setting('threads'),current_setting('pin_threads')").fetchone() == (8, 'off'), 'Native SQL thread contract failed')
                require(con.sql('SELECT sum(i) FROM range(1000000) t(i)').fetchone()[0] == 499999500000, 'Native SQL result changed')
            rng = np.random.default_rng(42)
            matrix = rng.normal(size=(768, 768))
            for _ in range(12):
                require(np.isfinite((matrix @ matrix.T).sum()), 'Native BLAS failure')
            spd = matrix[:128, :128] @ matrix[:128, :128].T + np.eye(128)
            require(np.isfinite(scipy.linalg.solve(spd, np.ones(128))).all(), 'SciPy native failure')
            native_x = rng.normal(size=(10000, 81)).astype('float32')
            require(xgb.DMatrix(native_x, nthread=8).num_row() == 10000, 'XGBoost native matrix failure')
            dataset = lgb.Dataset(native_x, label=np.arange(10000) % 2,
                                  params={'num_threads': 8, 'verbosity': -1}).construct()
            require(dataset.num_data() == 10000 and dataset.num_feature() == 81, 'LightGBM native dataset failure')
            require(pa.array([1, 2, 3]).to_pylist() == [1, 2, 3], 'Arrow native failure')
            base_path = ROOT / next(r['source_path'] for r in models if 'optimized' in r['path'])
            temporal_path = ROOT / next(r['source_path'] for r in models if 'recalibrator' in r['path'])
            base, temporal = joblib.load(base_path), joblib.load(temporal_path)
            require(base['features'] == features, 'Stored base 81-feature order changed')
            require(len(temporal['feature_names']) == 23, 'Temporal contract is not 23 features')
            fixture = pd.read_parquet(ROOT / fixture_record['source_path'])
            x = fixture[features].iloc[:128].astype('float32')
            native_model_checks = {}
            for name, model in base['models'].items():
                values = (model.predict_proba(x)[:, 1] if hasattr(model, 'predict_proba') else model.predict(x))
                require(np.isfinite(values).all(), f'Stored learner prediction failed: {name}')
                native_model_checks[name] = {'rows': len(values), 'finite': True}
            tuned = base['models']['xgb_tuned_challenger']
            shap_values = shap.TreeExplainer(tuned).shap_values(x.iloc[:16])
            require(np.asarray(shap_values).shape == (16, 81) and np.isfinite(shap_values).all(), 'Native SHAP compatibility failed')
            # Synthetic schema-only call: no evaluation, fitting, or substituted research data.
            require(np.isfinite(temporal['model'].predict_proba(np.zeros((16, 23), dtype='float32'))).all(), 'Stored temporal estimator runtime failed')
            pools = threadpool_info()
            require(all(p['num_threads'] <= 8 for p in pools), 'Native pool exceeds eight-thread contract')
            result['warnings'] = [str(w.message) for w in caught]
            result['native_libraries'] = pools
            result['native_model_checks'] = native_model_checks
            result['feature_order'] = features
            result['temporal_feature_order'] = temporal['feature_names']
        before = cpu_counters()
        time.sleep(2)
        after = cpu_counters()
        busy = {}
        for cpu in cpus:
            delta = [b - a for a, b in zip(before[cpu], after[cpu])]
            busy[cpu] = 1 - (delta[3] + delta[4]) / max(1, sum(delta[:8]))
        available_memory = int(next(l.split()[1] for l in Path('/proc/meminfo').read_text().splitlines() if l.startswith('MemAvailable:'))) * 1024
        require(available_memory > 80 * 2**30, 'Insufficient available RAM for bounded run plus headroom')
        require(shutil.disk_usage(ROOT).free > 48 * 2**30, 'Insufficient free disk/scratch headroom')
        require(sum(busy.values()) / 8 < 0.9, 'Selected CPUs too busy for responsible shared-server launch')
        result.update(status='PASS', cpu_affinity=cpus, virtual_address_limit_bytes=64 * 2**30,
            native_checks=['8-thread BLAS', 'SciPy solve', '8-thread DuckDB SQL', 'XGBoost DMatrix',
                           'LightGBM Dataset.construct (no training)', 'Arrow', 'stored learner predict',
                           'stored XGBoost SHAP', 'stored temporal schema-only predict'],
            python=sys.version, platform=platform.platform(), versions=versions, checked_hashes=checked,
            feature_order_verified=True, prior_exhaustive_data_equality_retained_by_hash=True,
            resource_snapshot={'mem_available_bytes': available_memory, 'disk_free_bytes': shutil.disk_usage(ROOT).free,
                               'load_average': os.getloadavg(), 'selected_cpu_busy_fraction': busy},
            mixed_sklearn_provenance='Approved 1.8.0 runtime; original base embeds 1.9.0 sklearn objects; producer environment not certified')
    except BaseException:
        result['error'] = traceback.format_exc()
    result['elapsed_seconds'] = time.monotonic() - started
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'status': result['status'], 'seconds': result['elapsed_seconds'],
                      'error': result.get('error')}), flush=True)
    return 0 if result['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
