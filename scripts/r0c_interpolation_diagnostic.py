#!/usr/bin/env python3
"""Fixed-interpolant precision probes; never mutates estimators or applies a fix."""
import json
import warnings

from r0c_prepare_inputs import ROOT, digest, require
from r0c_compare_training import align, save, score_difference


def main():
    import joblib
    import numpy as np
    import pandas as pd
    manifest = json.loads((ROOT/'configs/r0c/training_03_ready.json').read_text())
    workspace = ROOT/manifest['workspace']
    require((workspace/'pipeline_completed.json').exists(), 'Original pipeline incomplete')
    output = ROOT/'reports/r0c/training_03/interpolation_precision_diagnostic.json'
    require(not output.exists(), 'Refusing to overwrite diagnostic evidence')
    files = json.loads((ROOT/'reports/r0b/staging_manifest.json').read_text())['files']
    model_record = next(r for r in files if r['role']=='stored model' and 'optimized' in r['path'])
    require(digest(ROOT/model_record['source_path']) == model_record['sha256'], 'Model reference drift')
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        old = joblib.load(ROOT/model_record['source_path'])
        new = joblib.load(workspace/'base/optimization_outputs/models/fireline_optimized_challenger.joblib')
    results = {}
    for period in ['validation', 'test']:
        record = next(r for r in files if r['path']==f'history/{period}_predictions.parquet')
        require(digest(ROOT/record['source_path'])==record['sha256'], 'Prediction reference drift')
        current, archived = align(pd.read_parquet(workspace/f'base/optimization_outputs/predictions/{period}_predictions.parquet'),
                                  pd.read_parquet(ROOT/record['source_path']))
        raw = current['raw_score'].to_numpy(dtype='float32')
        require(np.array_equal(raw, archived['raw_score'].to_numpy()), 'Raw score drift')
        c = old['final_calibrator']
        clipped32 = np.clip(raw, c.X_min_, c.X_max_)
        clipped64 = np.clip(raw.astype('float64'), c.X_min_, c.X_max_)
        probes = {
            'public_predict_float32': c.predict(raw),
            'public_predict_float64': c.predict(raw.astype('float64')),
            'fixed_interp_float32': c.f_(clipped32),
            'fixed_interp_float64': c.f_(clipped64),
            'numpy_interp_float64': np.interp(clipped64, c.X_thresholds_, c.y_thresholds_)}
        comparison = {}
        for name, values in probes.items():
            stored32 = np.asarray(values).astype('float32')
            comparison[name] = dict(output_dtype=str(values.dtype),
                versus_archived=score_difference(stored32, archived['calibrated_probability'], 1e-6),
                versus_reproduced=score_difference(stored32, current['calibrated_probability'], 1e-6))
            if period=='test':
                comparison[name]['archived_threshold_alert_mismatches'] = int(np.count_nonzero(
                    (stored32>=old['threshold_f2']) != archived['alert_f2'].to_numpy()))
        results[period] = comparison
    def interpolation_metadata(c):
        return dict(x_dtype=str(c.X_thresholds_.dtype), y_dtype=str(c.y_thresholds_.dtype),
            interpolator=type(c.f_).__name__, call=c.f_._call.__name__,
            interpolator_x_dtype=str(c.f_.x.dtype), interpolator_y_dtype=str(c.f_.y.dtype))
    value = dict(experiment_id=manifest['experiment_id'], fitting_executed=False,
        previous_public_predict_probe='calibration_diagnostic.json; incomplete attribution, not a fit-time knot difference',
        archived_interpolator=interpolation_metadata(old['final_calibrator']),
        reproduced_interpolator=interpolation_metadata(new['final_calibrator']), probes=results,
        interpretation='These are fixed-state numerical probes only. No stored object, training output, threshold, tolerance or methodology is changed. A matching probe does not certify the archived producer dependency versions.',
        warnings=[str(w.message) for w in caught])
    save(output, value)
    print(json.dumps({p:{k:v['versus_archived']['float32_bit_value_mismatches'] for k,v in row.items()}
                      for p,row in results.items()}), flush=True)


if __name__=='__main__':
    main()
