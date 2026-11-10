#!/usr/bin/env python3
"""R0-B stored temporal-model replay. Prediction/evaluation only, CPU bounded.

Only verified local inputs may be deserialized. Historical main/train functions
are never executed: pure design/history functions are selected with AST.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback
import threading
import warnings

KEYS = ['grid_id', 'target_date']
LABEL = 'hotspot_detected_next_day'
CONTEXT = [f'prior_{kind}_{window}d' for window in (7, 14, 30)
           for kind in ('same', 'neighborhood')]
TRAINING_ATTEMPTS = []


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def configure(config):
    # Applied before scientific imports. Affinity also bounds serialized n_jobs=8.
    for name in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
                 'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS']:
        os.environ[name] = str(config['cpu_count'])
    os.environ['CUDA_VISIBLE_DEVICES'] = ''
    cpus = sorted(os.sched_getaffinity(0))[:config['cpu_count']]
    os.sched_setaffinity(0, cpus)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    limit = config['address_space_limit_bytes']
    resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    def rss_watchdog():
        while True:
            with open('/proc/self/status') as handle:
                for line in handle:
                    if line.startswith('VmRSS:'):
                        rss = int(line.split()[1]) * 1024
                        if rss > config['rss_limit_bytes']:
                            print(json.dumps(dict(error='RSS budget exceeded', rss_bytes=rss)), file=sys.stderr, flush=True)
                            os._exit(70)
                        break
            time.sleep(0.25)
    threading.Thread(target=rss_watchdog, daemon=True).start()
    return cpus


def science_imports():
    global np, pd, pq, pa, duckdb, convolve
    import numpy as np
    import pandas as pd
    import pyarrow as pa
    import pyarrow.parquet as pq
    import duckdb
    from scipy.ndimage import convolve
    pa.set_cpu_count(2)
    pa.set_io_thread_count(2)


def install_training_guards():
    from xgboost import XGBModel, XGBClassifier, XGBRanker
    from lightgbm import LGBMModel, LGBMClassifier, LGBMRanker
    from sklearn.linear_model import LogisticRegression
    from sklearn.isotonic import IsotonicRegression
    for cls in [XGBModel, XGBClassifier, XGBRanker, LGBMModel,
                LGBMClassifier, LGBMRanker, LogisticRegression, IsotonicRegression]:
        name = cls.__module__ + '.' + cls.__name__
        def forbidden(*args, _name=name, **kwargs):
            TRAINING_ATTEMPTS.append(_name)
            raise RuntimeError('Training is forbidden in R0-B: ' + _name)
        setattr(cls, 'fit', forbidden)


def original_function(path, name):
    """Load just a pure function definition, excluding all archived main code."""
    tree = ast.parse(path.read_text())
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name]
    if len(nodes) != 1:
        raise ValueError(f'Expected exactly one historical function {name}')
    for node in ast.walk(nodes[0]):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in {'fit', 'fit_transform', 'fit_predict', 'partial_fit'}:
                raise ValueError('Historical helper includes a forbidden training call')
    namespace = {'np': np, 'pd': pd, 'convolve': convolve}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), namespace)
    return namespace[name]


def verify_staging(stage, manifest):
    for row in manifest['files']:
        path = stage / row['path']
        if sha(path) != row['sha256']:
            raise ValueError('Staged input SHA mismatch: ' + row['path'])
        if path.stat().st_mode & 0o222:
            raise ValueError('Staged input is writable: ' + row['path'])


def load_predictor(stage, config):
    path = stage / 'scripts/fireline_v4_inference.py'
    spec = importlib.util.spec_from_file_location('fireline_legacy_inference', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # __name__ is not __main__; inference-only module
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter('always')
        predictor = module.FirelineV4Predictor(
            stage / 'models/fireline_optimized_v3_base.joblib',
            stage / 'models/context_recalibrator_v4.joblib')
    feature_names = list(predictor.recal['feature_names'])
    if len(predictor.features) != config['base_feature_count']:
        raise ValueError('Wrong base feature count')
    if len(feature_names) != config['temporal_feature_count']:
        raise ValueError('Not the temporal 23-feature recalibrator')
    if predictor.recal['model'].n_features_in_ != 23:
        raise ValueError('Stored logistic estimator is not temporal 23-feature model')
    metadata = json.loads((stage / 'metadata/temporal_metadata.json').read_text())
    if feature_names != metadata['feature_names']:
        raise ValueError('Stored temporal feature order differs from archived metadata')
    if not np.isclose(sum(predictor.base['ensemble_spec'].values()), 1, atol=1e-15):
        raise ValueError('Unexpected ensemble weights')
    devices = {name: predictor.base['models'][name].get_params().get('device')
               for name in predictor.base['ensemble_spec']}
    if any(device not in [None, 'cpu'] for device in devices.values()):
        raise ValueError('Replay requires a CPU model')
    info = dict(base_feature_names=predictor.features, temporal_feature_names=feature_names,
                threshold=float(predictor.threshold), ensemble_weights=predictor.base['ensemble_spec'],
                selected_model_devices=devices,
                deserialization_warnings=[dict(category=w.category.__name__, message=str(w.message))
                                          for w in captured],
                training_guards_installed=True)
    return predictor, info


def compare_frames(actual, expected, actual_score, expected_score, actual_alert,
                   expected_alert, atol):
    if actual[KEYS].isna().any().any() or expected[KEYS].isna().any().any():
        raise ValueError('Null comparison key')
    if actual.duplicated(KEYS).any() or expected.duplicated(KEYS).any():
        raise ValueError('Duplicate comparison key')
    a = actual[KEYS + [actual_score, actual_alert]].rename(
        columns={actual_score: 'actual_score', actual_alert: 'actual_alert'})
    e = expected[KEYS + [expected_score, expected_alert]].rename(
        columns={expected_score: 'expected_score', expected_alert: 'expected_alert'})
    joined = a.merge(e, on=KEYS, how='outer', validate='one_to_one', indicator=True)
    missing = int(joined['_merge'].ne('both').sum())
    both = joined[joined['_merge'].eq('both')]
    difference = np.abs(both.actual_score.to_numpy(float) - both.expected_score.to_numpy(float))
    invalid = int((~np.isfinite(both.actual_score.to_numpy(float))).sum())
    invalid += int((~np.isfinite(both.expected_score.to_numpy(float))).sum())
    mismatches = int(both.actual_alert.ne(both.expected_alert).sum())
    violations = int((difference > atol).sum())
    return dict(rows_actual=len(actual), rows_expected=len(expected), joined_rows=len(both),
                missing_or_extra_keys=missing, invalid_scores=invalid,
                max_abs_score_difference=float(difference.max()) if len(both) else None,
                mean_abs_score_difference=float(difference.mean()) if len(both) else None,
                score_difference_p50_p95_p99=[float(v) for v in np.quantile(difference, [.5, .95, .99])]
                if len(both) else [],
                score_atol=atol, score_rtol=0, score_tolerance_violations=violations,
                alert_mismatches=mismatches,
                alert_agreement_rate=1-mismatches/len(both) if len(both) else None,
                status='PASS' if len(both) and not (missing or invalid or violations or mismatches) else 'FAIL')


def fixture(predictor, stage, output, report, config):
    start = time.perf_counter()
    frame = pd.read_parquet(stage / 'fixture/inference_input_2025-08-01.parquet')
    expected = pd.read_parquet(stage / 'fixture/expected_output_2025-08-01.parquet')
    if len(frame) != config['expected_fixture_rows']:
        raise ValueError('Fixture must contain 4,691 rows')
    replay = predictor.predict(frame)  # exact unmodified historical deployment method
    output.mkdir(parents=True, exist_ok=True)
    path = output / 'fixture_predictions.parquet'
    replay.to_parquet(path, index=False, compression='zstd')
    result = compare_frames(replay, expected, 'risk_score', 'context_recalibrated_score',
                            'alert_flag_f2', 'context_recalibrated_alert', config['fixture_score_atol'])
    reproduced = pd.read_parquet(stage / 'fixture/reproduced_output_2025-08-01.parquet')
    result['versus_archived_deployment_output'] = compare_frames(
        replay, reproduced, 'risk_score', 'risk_score', 'alert_flag_f2', 'alert_flag_f2',
        config['fixture_score_atol'])
    if result['versus_archived_deployment_output']['status'] != 'PASS':
        result['status'] = 'FAIL'
    result.update(experiment_id=config['experiment_id'], method='Original FirelineV4Predictor.predict',
                  seconds=time.perf_counter()-start, output_path=str(path), output_sha256=sha(path),
                  target_dates=sorted(replay.target_date.dt.strftime('%Y-%m-%d').unique().tolist()),
                  min_stored_score_distance_to_threshold=float(np.abs(replay.risk_score-predictor.threshold).min()))
    save(report / 'fixture_comparison.json', result)
    print(json.dumps(dict(stage='fixture', **result)), flush=True)
    if result['status'] != 'PASS':
        raise RuntimeError('Fixture failed; full replay is prohibited')
    return frame


def reconstruct_context(stage, output, fixture_frame, report):
    start = time.perf_counter()
    cols = KEYS + [LABEL]
    parts = [pd.read_parquet(stage / 'history/target_2023.parquet', columns=cols)]
    for period in ['validation', 'test']:
        # Archived raw/calibrated probabilities are deliberately not read here.
        parts.append(pd.read_parquet(stage / f'history/{period}_predictions.parquet', columns=cols))
    rows_by_source = [len(part) for part in parts]
    frame = pd.concat(parts, ignore_index=True).sort_values(['target_date', 'grid_id']).reset_index(drop=True)
    del parts
    if frame.duplicated(KEYS).any():
        raise ValueError('Duplicate history keys')
    grid = pd.read_csv(stage / 'grid/kalimantan_grid_0p1deg.csv')
    history = original_function(stage / 'scripts/analyze_new_vs_recurrent.py', 'add_history_context')
    with_history = history(frame, grid)
    selected = with_history.loc[with_history.target_date.dt.year.eq(2025), KEYS + CONTEXT].copy()
    del with_history, frame
    if len(selected) != 1712215:
        raise ValueError('Unexpected 2025 history rows')
    expected = fixture_frame[KEYS + CONTEXT]
    check = expected.merge(selected, on=KEYS, validate='one_to_one', suffixes=('_fixture', '_rebuilt'))
    differences = {name: int(check[name + '_fixture'].ne(check[name + '_rebuilt']).sum()) for name in CONTEXT}
    if len(check) != len(expected) or any(differences.values()):
        raise ValueError('Rebuilt context does not exactly match archived fixture context')
    path = output / 'context_2025.parquet'
    selected.to_parquet(path, index=False, compression='zstd')
    save(report / 'context_verification.json', dict(status='PASS', rows=len(selected),
         source_rows=rows_by_source, original_function='add_history_context',
         current_target_day_excluded=True, missing_history_policy='Original zero fill, unchanged',
         fixture_context_mismatches=differences, seconds=time.perf_counter()-start,
         output_path=str(path), output_sha256=sha(path)))
    return selected.set_index(KEYS)


def full_predictions(predictor, stage, output, context, config, report):
    start = time.perf_counter()
    design = original_function(stage / 'scripts/posthoc_context_recalibration.py', 'design')
    writer = None
    total = 0
    path = output / 'full_2025_predictions.parquet'
    try:
        for partition in sorted((stage / 'model_ready/2025').glob('*.parquet')):
            for record_batch in pq.ParquetFile(partition).iter_batches(
                    batch_size=config['batch_rows'], use_threads=False):
                frame = record_batch.to_pandas()
                frame = frame.loc[frame.model_eligible_target.fillna(False)].copy()
                if not len(frame):
                    continue
                if not frame.target_date.dt.year.eq(2025).all():
                    raise ValueError('Non-2025 target in replay')
                if not frame.target_date.eq(frame.feature_date + pd.Timedelta(days=1)).all():
                    raise ValueError('Target alignment failed')
                if frame[LABEL].isna().any() or not frame[LABEL].isin([0, 1]).all():
                    raise ValueError('Missing or invalid eligible label')
                for name in predictor.features:
                    frame[name] = pd.to_numeric(frame[name], errors='raise').astype('float32')
                frame = frame.join(context, on=KEYS, how='left', validate='one_to_one')
                if frame[CONTEXT].isna().any().any():
                    raise ValueError('Missing context key')
                # Original trainer: each learner output cast to float32, then blend.
                components = {name: predictor.base['models'][name].predict_proba(
                    frame[predictor.features])[:, 1].astype('float32')
                    for name in predictor.base['ensemble_spec']}
                raw = sum(components[name] * weight for name, weight in
                          predictor.base['ensemble_spec'].items()).astype('float32')
                frame['raw_score'] = raw
                matrix, names = design(frame, predictor.province_levels)
                if names != predictor.recal['feature_names'] or matrix.shape[1] != 23:
                    raise ValueError('Temporal feature contract mismatch')
                score = predictor.recal['model'].predict_proba(matrix)[:, 1]
                if not np.isfinite(score).all() or not ((score >= 0) & (score <= 1)).all():
                    raise ValueError('Invalid replay score')
                result = frame[KEYS + ['province_primary', LABEL]].copy()
                result['base_raw_score'] = raw
                result['risk_score_float64'] = score
                result['risk_score'] = score.astype('float32')
                result['alert_flag_f2'] = (score >= predictor.threshold).astype('int8')
                table = pa.Table.from_pandas(result, preserve_index=False)
                if writer is None:
                    writer = pq.ParquetWriter(path, table.schema, compression='zstd')
                writer.write_table(table)
                total += len(frame)
            print(json.dumps(dict(stage='full_predictions', partition=partition.name, rows_so_far=total)), flush=True)
    finally:
        if writer is not None:
            writer.close()
    if total != config['expected_2025_rows']:
        raise ValueError(f'Expected full 2025 rows, got {total}')
    info = dict(rows=total, batch_rows=config['batch_rows'], seconds=time.perf_counter()-start,
                output_path=str(path), output_sha256=sha(path),
                arithmetic=config['full_replay_arithmetic'])
    save(report / 'prediction_run.json', info)
    return path


def db_records(connection, sql):
    cursor = connection.execute(sql)
    return [dict(zip([col[0] for col in cursor.description], row)) for row in cursor.fetchall()]


def quoted(path):
    return "'" + str(path).replace("'", "''") + "'"


def metrics(connection, view, score, alert):
    connection.execute(f'''CREATE OR REPLACE VIEW scores AS
        SELECT cast({score} AS DOUBLE) p, cast({LABEL} AS INTEGER) y,
        grid_id,target_date,cast({alert} AS INTEGER) a FROM {view}''')
    result = db_records(connection, '''SELECT count(*) AS n_rows,sum(y) positives,
        avg(y) prevalence,avg((p-y)*(p-y)) brier,
        sum(a) alerts,sum(a*y) tp,sum(a*(1-y)) fp,sum((1-a)*y) fn,
        sum(a*y)*1.0/nullif(sum(a),0) AS "precision",
        sum(a*y)*1.0/nullif(sum(y),0) recall FROM scores''')[0]
    result.update(db_records(connection, '''WITH grouped AS
        (SELECT p,sum(y) pos,count(*)-sum(y) neg,count(*) n FROM scores GROUP BY p),
        ranks AS (SELECT *,sum(pos) OVER(ORDER BY p DESC) cum_pos,
        sum(n) OVER(ORDER BY p DESC) cum_n,
        sum(neg) OVER(ORDER BY p ASC ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) neg_below
        FROM grouped)
        SELECT sum(pos*cum_pos/cum_n)/sum(pos) pr_auc_ap,
        sum(pos*(coalesce(neg_below,0)+0.5*neg))/(sum(pos)*sum(neg)) roc_auc FROM ranks''')[0])
    return result


def evaluate(path, stage, output, report, config):
    start = time.perf_counter()
    connection = duckdb.connect()
    connection.execute('SET threads=2')
    connection.execute(f"SET memory_limit='{config['duckdb_memory_limit']}'")
    connection.execute(f"SET temp_directory={quoted(output / 'duckdb_temp')}")
    connection.execute(f'CREATE VIEW actual AS SELECT * FROM read_parquet({quoted(path)})')
    reference = stage / 'references/champion_2025.parquet'
    connection.execute(f'CREATE VIEW expected AS SELECT * FROM read_parquet({quoted(reference)})')
    connection.execute(f'''CREATE VIEW base_expected AS SELECT * FROM read_parquet(
        {quoted(stage / 'history/test_predictions.parquet')})''')
    keys = db_records(connection, '''SELECT count(*) AS joined_rows,
        count(*) FILTER(WHERE a.grid_id IS NULL OR e.grid_id IS NULL) missing_keys,
        count(*) FILTER(WHERE a.hotspot_detected_next_day IS DISTINCT FROM e.hotspot_detected_next_day) label_mismatches
        FROM actual a FULL OUTER JOIN expected e USING(grid_id,target_date)''')[0]
    for view in ['actual', 'expected', 'base_expected']:
        invalid = db_records(connection, f'''SELECT count(*)-count(DISTINCT (grid_id,target_date)) duplicates,
            count(*) FILTER(WHERE grid_id IS NULL OR target_date IS NULL) null_keys FROM {view}''')[0]
        if invalid['duplicates'] or invalid['null_keys']:
            raise ValueError('Invalid comparison keys in ' + view)
    differences = db_records(connection, f'''SELECT
        max(abs(a.risk_score_float64-e.context_recalibrated_score)) max_abs_score_difference,
        avg(abs(a.risk_score_float64-e.context_recalibrated_score)) mean_abs_score_difference,
        count(*) FILTER(WHERE abs(a.risk_score_float64-e.context_recalibrated_score)>{config['full_score_atol']}) tolerance_violations,
        count(*) FILTER(WHERE NOT isfinite(a.risk_score_float64) OR a.risk_score_float64 IS NULL) invalid_scores,
        count(*) FILTER(WHERE a.alert_flag_f2 IS DISTINCT FROM e.context_recalibrated_alert) alert_mismatches,
        count(*) FILTER(WHERE a.risk_score IS DISTINCT FROM e.context_recalibrated_score) float32_score_bit_value_mismatches
        FROM actual a JOIN expected e USING(grid_id,target_date)''')[0]
    base_difference = db_records(connection, f'''SELECT count(*) AS rows,
        count(*) FILTER(WHERE a.grid_id IS NULL OR e.grid_id IS NULL) missing_keys,
        max(abs(a.base_raw_score-e.raw_score)) max_abs_score_difference,
        count(*) FILTER(WHERE abs(a.base_raw_score-e.raw_score)>{config['full_score_atol']}) tolerance_violations,
        count(*) FILTER(WHERE a.base_raw_score IS DISTINCT FROM e.raw_score) float32_value_mismatches
        FROM actual a FULL OUTER JOIN base_expected e USING(grid_id,target_date)'''.replace('count(*) AS rows', 'count(*) AS "rows"'))[0]
    replay_metrics = metrics(connection, 'actual', 'risk_score_float64', 'alert_flag_f2')
    stored_metrics = metrics(connection, 'expected', 'context_recalibrated_score', 'context_recalibrated_alert')
    stored32_metrics = metrics(connection, 'actual', 'risk_score', 'alert_flag_f2')
    base_metrics = metrics(connection, 'actual', 'base_raw_score', 'alert_flag_f2')
    archived = pd.read_csv(stage / 'metadata/archived_metrics.csv', float_precision='round_trip')
    archived = archived.loc[archived.model.eq('context_recalibration_v4')].iloc[0]
    comparisons = {}
    for name, tolerance in config['metric_atol'].items():
        value, old, stored = replay_metrics[name], float(archived[name]), stored_metrics[name]
        comparisons[name] = dict(replay=value, archived_float64_report=old, stored_float32_reference=stored,
                                 abs_delta_archived_report=abs(value-old), abs_delta_stored_reference=abs(value-stored),
                                 atol=tolerance, within_tolerance=abs(value-old)<=tolerance and abs(value-stored)<=tolerance)
    daily = []
    top_k = []
    for k in config['top_k']:
        per_view = {}
        for view, score in [('actual', 'risk_score_float64'), ('expected', 'context_recalibrated_score')]:
            ranked = f'''WITH ranked AS (SELECT *,row_number() OVER(
                PARTITION BY target_date ORDER BY {score} DESC,grid_id ASC) rank,
                sum({LABEL}) OVER(PARTITION BY target_date) day_positives FROM {view})
                SELECT strftime(target_date,'%Y-%m-%d') target_date, max(day_positives) positives,
                sum(cast(rank<={k} AS INTEGER)) alerts,
                sum(CASE WHEN rank<={k} THEN {LABEL} ELSE 0 END) captured
                FROM ranked GROUP BY target_date ORDER BY target_date'''
            per_view[view] = db_records(connection, ranked)
        for actual_day, expected_day in zip(per_view['actual'], per_view['expected'], strict=True):
            if actual_day['target_date'] != expected_day['target_date']:
                raise ValueError('Daily comparison date mismatch')
            positives = actual_day['positives']
            daily.append(dict(k=k, target_date=actual_day['target_date'], positives=positives,
                              alerts=actual_day['alerts'], replay_captured=actual_day['captured'],
                              reference_captured=expected_day['captured'],
                              replay_recall=actual_day['captured']/positives if positives else None,
                              reference_recall=expected_day['captured']/positives if positives else None))
        selected = [row for row in daily if row['k'] == k]
        defined = [row for row in selected if row['positives'] > 0]
        captured = sum(row['replay_captured'] for row in selected)
        expected_captured = sum(row['reference_captured'] for row in selected)
        top_k.append(dict(k=k, days=len(selected), positive_days=len(defined), zero_positive_days=len(selected)-len(defined),
                          alerts=sum(row['alerts'] for row in selected), replay_captured=captured,
                          reference_captured=expected_captured,
                          micro_recall=captured/replay_metrics['positives'],
                          reference_micro_recall=expected_captured/stored_metrics['positives'],
                          macro_recall_on_positive_days=sum(row['replay_recall'] for row in defined)/len(defined),
                          daily_capture_mismatches=sum(row['replay_captured']!=row['reference_captured'] for row in selected)))
    passed = (keys['joined_rows']==config['expected_2025_rows'] and not keys['missing_keys']
              and not keys['label_mismatches'] and not differences['tolerance_violations']
              and not differences['invalid_scores'] and not differences['alert_mismatches']
              and differences['float32_score_bit_value_mismatches']==0
              and base_difference['rows']==config['expected_2025_rows']
              and not base_difference['missing_keys'] and not base_difference['tolerance_violations']
              and base_difference['float32_value_mismatches']==0
              and replay_metrics['positives']==config['expected_2025_positives']
              and all(row['within_tolerance'] for row in comparisons.values())
              and all(row['daily_capture_mismatches']==0 for row in top_k))
    result = dict(experiment_id=config['experiment_id'], status='PASS' if passed else 'FAIL',
                  keys=keys, champion_comparison=differences, base_comparison=base_difference,
                  replay_float64_metrics=replay_metrics, replay_stored_float32_metrics=stored32_metrics,
                  reference_stored_float32_metrics=stored_metrics,
                  base_raw_ranking_metrics={name:base_metrics[name] for name in ['pr_auc_ap','roc_auc','brier']},
                  metric_comparisons=comparisons, daily_top_k=top_k,
                  tie_break=config['top_k_tie_break'],
                  seconds=time.perf_counter()-start, evaluation_scope=config['evaluation_scope'])
    save(report / 'full_2025_comparison.json', result)
    save(report / 'daily_top_k.json', daily)
    connection.close()
    print(json.dumps(dict(stage='evaluation', status=result['status'], metrics=replay_metrics,
                          differences=differences, top_k=top_k)), flush=True)
    if not passed:
        raise RuntimeError('Full replay discrepancies require review; no model changes authorized')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=['fixture', 'all'], default='fixture')
    parser.add_argument('--config', type=Path, default=Path('configs/r0b/replay.json'))
    parser.add_argument('--stage', type=Path, default=Path('.local/r0b/staged'))
    parser.add_argument('--manifest', type=Path, default=Path('reports/r0b/staging_manifest.json'))
    parser.add_argument('--output', type=Path, default=Path('.local/r0b/outputs'))
    parser.add_argument('--report', type=Path, default=Path('reports/r0b'))
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    start = time.perf_counter()
    cpus = configure(config)
    science_imports()
    install_training_guards()
    manifest = json.loads(args.manifest.read_text())
    verify_staging(args.stage, manifest)
    status = 'FAIL'
    runtime = dict(experiment_id=config['experiment_id'], mode=args.mode,
                   config_sha256=sha(args.config), dependency_lock_sha256=sha('configs/r0b/requirements.lock'),
                   staging_manifest_sha256=sha(args.manifest), script_sha256=sha(__file__),
                   command=[str(Path(sys.executable).relative_to(Path.cwd())), *sys.argv],
                   python=sys.version, python_executable=str(Path(sys.executable)), platform=platform.platform(),
                   dependencies={dist.metadata['Name']: dist.version for dist in importlib.metadata.distributions()},
                   cpu_affinity=cpus, max_address_space_bytes=config['address_space_limit_bytes'],
                   rss_watchdog_limit_bytes=config['rss_limit_bytes'],
                   gpu_visible=False, phase0_commit=config['phase0_commit'])
    try:
        predictor, info = load_predictor(args.stage, config)
        runtime['model_contract'] = info
        fixture_frame = fixture(predictor, args.stage, args.output, args.report, config)
        if args.mode == 'all':
            context = reconstruct_context(args.stage, args.output, fixture_frame, args.report)
            prediction_path = full_predictions(predictor, args.stage, args.output, context, config, args.report)
            del context
            evaluate(prediction_path, args.stage, args.output, args.report, config)
        verify_staging(args.stage, manifest)
        status = 'PASS'
    except Exception as exc:
        runtime['error'] = dict(type=type(exc).__name__, message=str(exc))
        traceback.print_exc()
        raise
    finally:
        usage = resource.getrusage(resource.RUSAGE_SELF)
        runtime.update(status=status, elapsed_seconds=time.perf_counter()-start,
                       user_cpu_seconds=usage.ru_utime, system_cpu_seconds=usage.ru_stime,
                       peak_rss_bytes=usage.ru_maxrss*1024, training_attempts=TRAINING_ATTEMPTS,
                       source_hashes_rechecked_unchanged=(status=='PASS'))
        save(args.report / ('runtime_' + args.mode + '.json'), runtime)


if __name__ == '__main__':
    main()
