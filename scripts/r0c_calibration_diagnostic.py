#!/usr/bin/env python3
"""Attribute base alert drift using fixed stored calibrators only; never refits."""
import argparse
import json
from pathlib import Path
import warnings

from r0c_prepare_inputs import ROOT, digest, require
from r0c_compare_training import align, metrics, array_summary, save


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', default='configs/r0c/training_03_ready.json')
    parser.add_argument('--report', default='reports/r0c/training_03/calibration_diagnostic.json')
    args = parser.parse_args()
    import joblib
    import numpy as np
    import pandas as pd
    manifest = json.loads((ROOT / args.manifest).read_text())
    workspace = ROOT / manifest['workspace']
    require((workspace / 'pipeline_completed.json').exists(), 'Original pipeline incomplete')
    output = ROOT / args.report
    require(not output.exists(), 'Refusing to overwrite diagnostic evidence')
    original_models = json.loads((ROOT/'reports/r0b/staging_manifest.json').read_text())['files']
    reference = next(r for r in original_models if r['role']=='stored model' and 'optimized' in r['path'])
    require(digest(ROOT/reference['source_path']) == reference['sha256'], 'Archived model hash drift')
    old_path = ROOT/reference['source_path']
    new_path = workspace/'base/optimization_outputs/models/fireline_optimized_challenger.joblib'
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        old, new = joblib.load(old_path), joblib.load(new_path)
    old_prediction = next(r for r in original_models if r['path']=='history/test_predictions.parquet')
    require(digest(ROOT/old_prediction['source_path']) == old_prediction['sha256'], 'Archived prediction hash drift')
    new_pred, old_pred = align(pd.read_parquet(workspace/'base/optimization_outputs/predictions/test_predictions.parquet'),
                              pd.read_parquet(ROOT/old_prediction['source_path']))
    raw = new_pred['raw_score'].to_numpy(dtype='float32')
    same_raw = bool(np.array_equal(raw.view('uint32'), old_pred['raw_score'].to_numpy(dtype='float32').view('uint32')))
    predictions = {name: model['final_calibrator'].predict(raw).astype('float32')
                   for name, model in [('archived', old), ('reproduced', new)]}
    thresholds = {name: model['threshold_f2'] for name, model in [('archived', old), ('reproduced', new)]}
    matrix = {}
    for calibrator, values in predictions.items():
        for threshold_name, threshold in thresholds.items():
            alert = values >= threshold
            key = f'{calibrator}_calibrator__{threshold_name}_threshold'
            frame = new_pred.assign(diagnostic_score=values)
            matrix[key] = dict(threshold=threshold, metrics=metrics(frame, 'diagnostic_score', alert),
                alert_mismatches_against_archived=int(np.count_nonzero(alert != old_pred['alert_f2'].to_numpy())),
                alert_mismatches_against_reproduced=int(np.count_nonzero(alert != new_pred['alert_f2'].to_numpy())))
    old_cal, new_cal = old['final_calibrator'], new['final_calibrator']
    old_alert, new_alert = old_pred['alert_f2'].to_numpy(), new_pred['alert_f2'].to_numpy()
    changed = old_alert != new_alert
    stored_reconstruction = {
        'reproduced': int(np.count_nonzero(predictions['reproduced'] != new_pred['calibrated_probability'].to_numpy())),
        'archived': int(np.count_nonzero(predictions['archived'] != old_pred['calibrated_probability'].to_numpy()))}
    knots = {name: array_summary(getattr(new_cal, name), getattr(old_cal, name))
             for name in ['X_thresholds_', 'y_thresholds_']}
    result = dict(experiment_id=manifest['experiment_id'], fitting_executed=False,
        raw_score_float32_bit_exact=same_raw, stored_calibrated_score_reconstruction_mismatches=stored_reconstruction,
        thresholds=thresholds, calibration_knots=knots, fixed_calibrator_threshold_matrix=matrix,
        changed_alerts=int(changed.sum()), new_alerts_added=int(((new_alert==1)&(old_alert==0)).sum()),
        old_alerts_removed=int(((new_alert==0)&(old_alert==1)).sum()),
        changed_rows_on_reproduced_threshold=int((changed & (predictions['reproduced']==thresholds['reproduced'])).sum()),
        changed_rows_on_archived_threshold=int((changed & (predictions['archived']==thresholds['archived'])).sum()),
        confirmed_attribution=('Fixed final calibrator/threshold differences reproduce the base alert drift with identical raw scores'
            if same_raw and not any(stored_reconstruction.values()) else 'Attribution incomplete; inspect raw-score/reconstruction differences'),
        causal_limitation='Mixed archived sklearn1.9/runtime1.8 provenance is known. Knot values match; the origin of archived interpolation precision is not certified by this public-predict-only probe. No alternate fit or runtime attempted.',
        legacy_temporal_baseline_threshold_hardcoded=0.07392777502536774,
        legacy_temporal_baseline_note='Original temporal CSV baseline retains that historical constant; it is not the newly reproduced base model operating threshold.',
        archived_model_sha256=digest(old_path), reproduced_model_sha256=digest(new_path),
        warnings=[str(w.message) for w in caught])
    save(output, result)
    print(json.dumps({k:result[k] for k in ['raw_score_float32_bit_exact','stored_calibrated_score_reconstruction_mismatches','changed_alerts','confirmed_attribution']}), flush=True)


if __name__ == '__main__':
    main()
