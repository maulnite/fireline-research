#!/usr/bin/env python3
"""Prediction/artifact comparison for completed R0-C; never fits or selects models."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import time
import warnings

from r0c_prepare_inputs import ROOT, digest, require

KEYS = ['grid_id', 'target_date']
LABEL = 'hotspot_detected_next_day'
KS = [1, 5, 10, 25, 50, 100, 235]


def fit_accounting(observations, expected):
    """Keep label utilities visible without calling them additional trained models."""
    started, returned = Counter(), Counter()
    for observation in observations:
        started.update(observation['outer_fits_started'])
        returned.update(observation['outer_fit_returns'])
    auxiliary = {name: count for name, count in started.items()
                 if name in {'LabelEncoder', 'LabelBinarizer'}}
    recipe = {name: count for name, count in started.items() if name not in auxiliary}
    return dict(observed_outer_fits=dict(started), observed_outer_fit_returns=dict(returned),
                observed_recipe_fits=recipe, auxiliary_label_utility_fits=auxiliary,
                expected_fit_counts_match=recipe == expected and started == returned,
                auxiliary_note='Observed label utilities inside metrics/preprocessing; never additional tree/calibration fits')


def clean(value):
    import numpy as np
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, np.ndarray):
        return clean(value.tolist())
    if isinstance(value, np.generic):
        return clean(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    return value


def save(path, value):
    path.write_text(json.dumps(clean(value), indent=2, allow_nan=False) + '\n')


def align(new, old):
    import numpy as np
    import pandas as pd
    for frame in (new, old):
        require(not frame[KEYS].isna().any().any(), 'Null prediction key')
        frame['target_date'] = pd.to_datetime(frame['target_date']).astype('datetime64[ns]')
        require(not frame.duplicated(KEYS).any(), 'Duplicate prediction key')
    new = new.sort_values(KEYS).reset_index(drop=True)
    old = old.sort_values(KEYS).reset_index(drop=True)
    require(new[KEYS].equals(old[KEYS]), 'Prediction key sets differ')
    require(np.array_equal(new[LABEL], old[LABEL]), 'Prediction label sets differ')
    return new, old


def metrics(frame, score, alert):
    import numpy as np
    from sklearn.metrics import average_precision_score, roc_auc_score
    y = frame[LABEL].to_numpy(dtype='int8')
    p = frame[score].to_numpy(dtype='float64')
    a = np.asarray(alert, dtype=bool)
    require(np.isfinite(p).all() and ((p >= 0) & (p <= 1)).all(), 'Invalid probability')
    positives = int(y.sum())
    tp = int((a & (y == 1)).sum())
    fp = int((a & (y == 0)).sum())
    return dict(rows=len(y), positives=positives, alerts=int(a.sum()), tp=tp, fp=fp,
                fn=positives - tp, pr_auc_ap=float(average_precision_score(y, p)) if positives else None,
                roc_auc=float(roc_auc_score(y, p)) if len(np.unique(y)) == 2 else None,
                brier=float(np.mean((p - y) ** 2)), precision=tp / int(a.sum()) if a.sum() else 0.,
                recall=tp / positives if positives else None)


def score_difference(new, old, atol):
    import numpy as np
    a, b = np.asarray(new, dtype='float64'), np.asarray(old, dtype='float64')
    require(a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all(), 'Invalid score alignment')
    delta = np.abs(a - b)
    return dict(rows=len(a), max_abs=float(delta.max()), mean_abs=float(delta.mean()),
                p99_abs=float(np.quantile(delta, .99)), atol=atol, rtol=0,
                tolerance_violations=int((delta > atol).sum()),
                float32_bit_value_mismatches=int(np.count_nonzero(
                    a.astype('float32').view('uint32') != b.astype('float32').view('uint32'))))


def daily_top_k(frame, score):
    import numpy as np
    result = []
    p, y = frame[score].to_numpy(dtype='float64'), frame[LABEL].to_numpy(dtype='int8')
    ids = frame['grid_id'].to_numpy()
    for day, index in frame.groupby('target_date', sort=True).indices.items():
        index = np.asarray(index)
        order = index[np.lexsort((ids[index], -p[index]))]
        positives = int(y[index].sum())
        for k in KS:
            selected = order[:k]
            captured = int(y[selected].sum())
            result.append(dict(target_date=str(day.date()), k=k, alerts=len(selected),
                positives=positives, captured=captured, recall=captured / positives if positives else None))
    return result


def compare_top_k(new, old):
    result = []
    lookup = {(r['target_date'], r['k']): r for r in old}
    require(set(lookup) == {(r['target_date'], r['k']) for r in new}, 'Daily Top-K day/key mismatch')
    for k in KS:
        rows = [r for r in new if r['k'] == k]
        reference = [lookup[(r['target_date'], k)] for r in rows]
        positives = sum(r['positives'] for r in rows)
        defined = [r for r in rows if r['positives']]
        ref_defined = [r for r in reference if r['positives']]
        result.append(dict(k=k, days=len(rows), positive_days=len(defined),
            zero_positive_days=len(rows) - len(defined),
            reproduced_captured=sum(r['captured'] for r in rows),
            archived_captured=sum(r['captured'] for r in reference),
            reproduced_micro_recall=sum(r['captured'] for r in rows) / positives if positives else None,
            archived_micro_recall=sum(r['captured'] for r in reference) / positives if positives else None,
            reproduced_mean_positive_day_recall=sum(r['recall'] for r in defined) / len(defined) if defined else None,
            archived_mean_positive_day_recall=sum(r['recall'] for r in ref_defined) / len(ref_defined) if ref_defined else None,
            daily_capture_mismatches=sum(a['captured'] != b['captured'] for a, b in zip(rows, reference))))
    return result


def csv_comparison(new_path, old_path):
    import numpy as np
    import pandas as pd
    if not old_path.exists():
        return dict(status='ARCHIVE_UNAVAILABLE', new_path=str(new_path), expected_archive=str(old_path))
    new, old = pd.read_csv(new_path), pd.read_csv(old_path)
    key_candidates = [['number'], ['feature'], ['feature_set'], ['model', 'subtype_7d'],
                      ['province'], ['daily_alert_fraction'], ['model']]
    keys = next((k for k in key_candidates if all(c in new and c in old for c in k)
                 and not new.duplicated(k).any() and not old.duplicated(k).any()), None)
    if len(new) == len(old) == 1:
        keys = None
    if keys:
        new, old = new.set_index(keys).sort_index(), old.set_index(keys).sort_index()
    common = new.index.intersection(old.index)
    excluded = [c for c in ['datetime_start', 'datetime_complete', 'duration', 'fit_seconds'] if c in new]
    columns = {}
    for name in new.columns.intersection(old.columns):
        if name in excluded:
            continue
        a, b = new.loc[common, name], old.loc[common, name]
        if pd.api.types.is_numeric_dtype(a) and pd.api.types.is_numeric_dtype(b):
            x, y = a.to_numpy(dtype=float), b.to_numpy(dtype=float)
            delta = np.abs(x - y)
            finite = np.isfinite(delta)
            columns[name] = dict(exact_mismatches=int((~np.isclose(x, y, rtol=0, atol=0, equal_nan=True)).sum()),
                max_abs=float(delta[finite].max()) if finite.any() else None)
        else:
            columns[name] = dict(exact_mismatches=int((a.fillna('<NA>').astype(str).to_numpy() !=
                                                       b.fillna('<NA>').astype(str).to_numpy()).sum()))
    return dict(status='COMPARED', new_path=str(new_path.relative_to(ROOT)),
        archive_path=str(old_path.relative_to(ROOT)), reproduced_sha256=digest(new_path),
        archived_sha256=digest(old_path), rows_reproduced=len(new), rows_archived=len(old),
        keys=keys, missing_reproduced_keys=[str(v) for v in old.index.difference(new.index)],
        missing_archive_keys=[str(v) for v in new.index.difference(old.index)],
        columns_only_reproduced=list(new.columns.difference(old.columns)),
        columns_only_archived=list(old.columns.difference(new.columns)),
        timing_columns_excluded_from_parity=excluded, columns=columns)


def array_summary(new, old):
    import numpy as np
    a, b = np.asarray(new, dtype=float), np.asarray(old, dtype=float)
    return dict(reproduced_shape=list(a.shape), archived_shape=list(b.shape),
                max_abs=float(np.max(np.abs(a - b))) if a.shape == b.shape and a.size else None,
                exact_equal=bool(a.shape == b.shape and np.array_equal(a, b)))


def model_comparison(new_path, old_path, temporal=False):
    import joblib
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        new, old = joblib.load(new_path), joblib.load(old_path)
    result = dict(reproduced_sha256=digest(new_path), archived_sha256=digest(old_path),
                  warnings=[str(w.message) for w in caught])
    if temporal:
        result.update(feature_order_matches=new['feature_names'] == old['feature_names'],
            province_levels_match=new['province_levels'] == old['province_levels'],
            threshold_reproduced=new['threshold'], threshold_archived=old['threshold'],
            coefficient_difference=array_summary(new['model'].coef_, old['model'].coef_),
            intercept_difference=array_summary(new['model'].intercept_, old['model'].intercept_),
            iterations_reproduced=clean(new['model'].n_iter_), iterations_archived=clean(old['model'].n_iter_))
    else:
        result.update(feature_order_matches=new['features'] == old['features'],
            selected_reproduced=new['selected_name'], selected_archived=old['selected_name'],
            ensemble_reproduced=new['ensemble_spec'], ensemble_archived=old['ensemble_spec'],
            threshold_reproduced=new['threshold_f2'], threshold_archived=old['threshold_f2'], learners={})
        for name in new['models']:
            a, b = new['models'][name], old['models'][name]
            params_a, params_b = clean(a.get_params()), clean(b.get_params())
            item = dict(parameter_differences={key: {'reproduced': params_a.get(key), 'archived': params_b.get(key)}
                         for key in sorted(set(params_a) | set(params_b)) if params_a.get(key) != params_b.get(key)})
            if hasattr(a, 'get_booster'):
                item.update(rounds_reproduced=a.get_booster().num_boosted_rounds(),
                    rounds_archived=b.get_booster().num_boosted_rounds(),
                    best_iteration_reproduced=a.best_iteration, best_iteration_archived=b.best_iteration,
                    native_booster_sha256_reproduced=hashlib.sha256(a.get_booster().save_raw(raw_format='ubj')).hexdigest(),
                    native_booster_sha256_archived=hashlib.sha256(b.get_booster().save_raw(raw_format='ubj')).hexdigest())
            else:
                item.update(best_iteration_reproduced=a.best_iteration_, best_iteration_archived=b.best_iteration_,
                    native_booster_sha256_reproduced=hashlib.sha256(a.booster_.model_to_string().encode()).hexdigest(),
                    native_booster_sha256_archived=hashlib.sha256(b.booster_.model_to_string().encode()).hexdigest())
            item['native_booster_serialization_matches'] = (
                item['native_booster_sha256_reproduced'] == item['native_booster_sha256_archived'])
            result['learners'][name] = item
        for name in ['ranker_calibrator', 'final_calibrator']:
            result[name] = {attribute: array_summary(getattr(new[name], attribute), getattr(old[name], attribute))
                            for attribute in ['X_thresholds_', 'y_thresholds_']}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', default='configs/r0c/training_03_ready.json')
    parser.add_argument('--report-dir', default='reports/r0c/training_03/comparison')
    args = parser.parse_args()
    import numpy as np
    import pandas as pd
    manifest = json.loads((ROOT / args.manifest).read_text())
    workspace = ROOT / manifest['workspace']
    require((workspace / 'pipeline_completed.json').exists(), 'Full original pipeline has not completed')
    require(json.loads((ROOT / 'reports/r0c/training_03/training_resources.json').read_text())['status'] == 'PASS', 'Training resource enforcement failed')
    output = ROOT / args.report_dir
    output.mkdir(parents=True, exist_ok=False)
    detail_output = workspace / f'{output.name}_details'
    detail_output.mkdir(exist_ok=False)
    started = time.monotonic()
    base_archive = ROOT / '.local/phase0/sources/FIRELINE_Full_Domain_4691_Optimized_v3/FIRELINE_Full_Domain_4691_Optimized_v3'
    temporal_archive = ROOT / '.local/phase0/sources/FIRELINE_ContextRecalibration_v4_SpatialVerified_Champion/FIRELINE_ContextRecalibration_v4_SpatialVerified_Champion'
    base_output = workspace / 'base/optimization_outputs'
    temporal_output = workspace / 'temporal'
    original_base_metadata = json.loads((base_archive / 'reports/run_metadata.json').read_text())
    new_base_metadata = json.loads((base_output / 'reports/run_metadata.json').read_text())
    old_temporal_meta = json.loads((temporal_archive / 'reports/posthoc_context_recalibration_metadata.json').read_text())
    new_temporal_meta = json.loads((temporal_output / 'reports/posthoc_context_recalibration_metadata.json').read_text())
    atol = manifest['comparison_contract']['score_atol']
    archived_files = json.loads((ROOT/'reports/r0b/staging_manifest.json').read_text())['files']
    def archived_prediction(name):
        record = next(r for r in archived_files if r['path'] == f'history/{name}_predictions.parquet')
        path = ROOT / record['source_path']
        require(digest(path) == record['sha256'], 'Archived base prediction hash changed')
        return path
    predictions = {}
    subgroup_results = []
    for label, new_path, old_path, score, alert_column, new_threshold, old_threshold in [
        ('base_validation_2024', base_output/'predictions/validation_predictions.parquet', archived_prediction('validation'), 'raw_score', None, new_base_metadata['test_metrics']['threshold'], original_base_metadata['test_metrics']['threshold']),
        ('base_development_2025', base_output/'predictions/test_predictions.parquet', archived_prediction('test'), 'raw_score', 'alert_f2', new_base_metadata['test_metrics']['threshold'], original_base_metadata['test_metrics']['threshold']),
        ('temporal_development_2025', temporal_output/'predictions/test_context_recalibrated_predictions.parquet', temporal_archive/'predictions/test_context_recalibrated_predictions.parquet', 'context_recalibrated_score', 'context_recalibrated_alert', new_temporal_meta['validation_threshold_f2'], old_temporal_meta['validation_threshold_f2'])]:
        new, old = align(pd.read_parquet(new_path), pd.read_parquet(old_path))
        new_alert = new[alert_column].to_numpy() if alert_column else new['calibrated_probability'].to_numpy() >= new_threshold
        old_alert = old[alert_column].to_numpy() if alert_column else old['calibrated_probability'].to_numpy() >= old_threshold
        entry = dict(key_rows=len(new), key_mismatches=0, label_mismatches=0,
            reproduced_sha256=digest(new_path), archived_sha256=digest(old_path),
            score=score_difference(new[score], old[score], atol),
            alert_mismatches=int(np.count_nonzero(new_alert != old_alert)),
            reproduced_metrics=metrics(new, score, new_alert), archived_metrics=metrics(old, score, old_alert),
            threshold_reproduced=new_threshold, threshold_archived=old_threshold)
        entry['metric_differences_reproduced_minus_archived'] = {
            name: value - entry['archived_metrics'][name]
            for name, value in entry['reproduced_metrics'].items()
            if value is not None and entry['archived_metrics'][name] is not None}
        if score == 'raw_score':
            entry['calibrated_score'] = score_difference(new['calibrated_probability'], old['calibrated_probability'], atol)
            entry['calibrated_brier_reproduced'] = metrics(new, 'calibrated_probability', new_alert)['brier']
            entry['calibrated_brier_archived'] = metrics(old, 'calibrated_probability', old_alert)['brier']
        if label.endswith('2025'):
            new_daily, old_daily = daily_top_k(new, score), daily_top_k(old, score)
            entry['daily_top_k'] = compare_top_k(new_daily, old_daily)
            daily_path = detail_output/f'{label}_daily_top_k.json'
            save(daily_path, {'reproduced': new_daily, 'archived': old_daily})
            entry['daily_detail_artifact'] = dict(path=str(daily_path.relative_to(ROOT)),
                bytes=daily_path.stat().st_size, sha256=digest(daily_path))
            for grouping, group_values in [('province', new['province_primary'].astype(str)),
                                            ('month', new['target_date'].dt.month.astype(str))]:
                for group in sorted(group_values.unique()):
                    mask = group_values.eq(group).to_numpy()
                    subgroup_results.append(dict(model=label, grouping=grouping, group=group,
                        reproduced=metrics(new.loc[mask], score, new_alert[mask]),
                        archived=metrics(old.loc[mask], score, old_alert[mask])))
            context_meta = next(r for r in json.loads((ROOT/'reports/r0b/output_manifest.json').read_text())['outputs'] if r['path'].endswith('/context_2025.parquet'))
            require(digest(ROOT/context_meta['path']) == context_meta['sha256'], 'Verified history context changed')
            context = pd.read_parquet(ROOT/context_meta['path'], columns=KEYS+['prior_same_7d','prior_neighborhood_7d'])
            context['target_date'] = pd.to_datetime(context['target_date']).astype('datetime64[ns]')
            context = context.sort_values(KEYS).reset_index(drop=True)
            require(new[KEYS].equals(context[KEYS]), 'Subgroup context key mismatch')
            subtype = np.select([context['prior_same_7d'].gt(0),
                                 context['prior_same_7d'].eq(0) & context['prior_neighborhood_7d'].gt(0)],
                                 ['recurrent_same_grid','recurrent_nearby_only'], default='new_ignition')
            for group in sorted(set(subtype)):
                mask = subtype == group
                subgroup_results.append(dict(model=label, grouping='history_7d', group=group,
                    reproduced=metrics(new.loc[mask], score, new_alert[mask]),
                    archived=metrics(old.loc[mask], score, old_alert[mask]),
                    context_sha256=context_meta['sha256']))
        predictions[label] = entry
        del new, old
    save(output/'prediction_comparison.json', predictions)
    save(output/'subgroup_metrics.json', subgroup_results)
    tables = {}
    for folder, archived in [(base_output/'reports',base_archive/'reports'),
                              (base_output/'explainability',base_archive/'explainability'),
                              (temporal_output/'reports',temporal_archive/'reports')]:
        for path in sorted(folder.glob('*.csv')):
            tables[str(path.relative_to(workspace))] = csv_comparison(path, archived/path.name)
    save(output/'artifact_table_comparison.json', tables)
    original_models = [r for r in json.loads((ROOT/'reports/r0b/staging_manifest.json').read_text())['files'] if r['role']=='stored model']
    models = dict(base=model_comparison(base_output/'models/fireline_optimized_challenger.joblib',
                        ROOT/next(r['source_path'] for r in original_models if 'optimized' in r['path'])),
                  temporal=model_comparison(temporal_output/'models/context_recalibrator_v4.joblib',
                        ROOT/next(r['source_path'] for r in original_models if 'recalibrator' in r['path']), temporal=True))
    save(output/'model_comparison.json', models)
    original_params = json.loads((base_archive/'reports/best_params.json').read_text())
    new_params = json.loads((base_output/'reports/best_params.json').read_text())
    trial_table = tables['base/optimization_outputs/reports/optuna_trials.csv']
    trial_parameter_changes = sum(v['exact_mismatches'] for k,v in trial_table['columns'].items() if k.startswith('params_') or k == 'state')
    prediction_pass = all(e['score']['tolerance_violations']==0 and e['alert_mismatches']==0
        and e.get('calibrated_score',{}).get('tolerance_violations',0)==0
        and all(k['daily_capture_mismatches']==0 for k in e.get('daily_top_k',[])) for e in predictions.values())
    selection_pass = (original_params['params'] == new_params['params']
        and models['base']['selected_reproduced'] == models['base']['selected_archived']
        and models['base']['ensemble_reproduced'] == models['base']['ensemble_archived']
        and trial_parameter_changes == 0 and trial_table['rows_reproduced']==trial_table['rows_archived']==12
        and not trial_table['missing_reproduced_keys'] and not trial_table['missing_archive_keys'])
    accounting = fit_accounting([
        json.loads((workspace/f'logs/{name}_observation.json').read_text())
        for name in ['base','temporal']], manifest['original_recipe']['expected_outer_fits'])
    fits_match = accounting['expected_fit_counts_match']
    result = dict(experiment_id=manifest['experiment_id'],
        status='PREDICTION_AND_SELECTION_PARITY' if prediction_pass and selection_pass and fits_match else 'PROCEDURAL_REPLAY_WITH_UNRESOLVED_NUMERICAL_DISCREPANCIES',
        prediction_tolerance_and_alert_daily_pass=prediction_pass, selection_parameter_trial_parity=selection_pass,
        **accounting,
        archived_best_params=original_params, reproduced_best_params=new_params,
        trial_parameter_or_state_changes=trial_parameter_changes,
        trial_objective_value_difference=trial_table['columns'].get('value'),
        selected_reproduced=models['base']['selected_reproduced'], selected_archived=models['base']['selected_archived'],
        main_metrics={name:e['reproduced_metrics'] for name,e in predictions.items()},
        score_tolerance=manifest['comparison_contract'], elapsed_seconds=time.monotonic()-started,
        metric_precision='Metrics recomputed float64 from stored float32 scores; original unrounded CSV differences reported separately',
        tie_break='score descending, grid_id ascending; zero-positive days excluded only from mean daily recall',
        limitations=manifest['limitations'], no_extra_fitting=True)
    save(output/'summary.json', result)
    artifacts=[]
    for folder in [base_output,temporal_output/'models',temporal_output/'predictions',temporal_output/'reports',detail_output]:
        for path in sorted(folder.rglob('*')):
            if path.is_file():artifacts.append(dict(path=str(path.relative_to(ROOT)),bytes=path.stat().st_size,sha256=digest(path)))
    save(output/'output_manifest.json', {'experiment_id':manifest['experiment_id'],'artifacts':artifacts})
    print(json.dumps(clean(result),allow_nan=False),flush=True)


if __name__ == '__main__':
    main()
