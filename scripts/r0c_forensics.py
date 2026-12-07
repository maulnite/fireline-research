#!/usr/bin/env python3
"""Bounded, fixed-model numerical forensics; no fitting or model selection."""
import argparse
import datetime
import hashlib
import io
import itertools
import json
from pathlib import Path
import sys
import time
import warnings

from r0c_prepare_inputs import ROOT, digest, require
from r0c_compare_training import align, save, score_difference, LABEL, KEYS
from r0c_observe_entrypoint import FitObserver


def distribution(values):
    import numpy as np
    x = np.asarray(values, dtype='float64')
    return dict(n=len(x), quantiles={str(q): float(np.quantile(x, q))
        for q in [0, .01, .25, .5, .75, .99, 1]} if len(x) else {})


def alert_counts(scores, threshold, labels):
    import numpy as np
    a = np.asarray(scores) >= threshold
    y = np.asarray(labels)
    return dict(alerts=int(a.sum()), tp=int((a & (y == 1)).sum()), fp=int((a & (y == 0)).sum()))


def boundary_analysis(old, new, labels, old_threshold, new_threshold):
    import numpy as np
    old, new = np.asarray(old, dtype='float32'), np.asarray(new, dtype='float32')
    y = np.asarray(labels)
    matrix = {f'{s}_score__{t}_threshold': alert_counts(p, threshold, y)
        for s, p in [('archived', old), ('reproduced', new)]
        for t, threshold in [('archived', old_threshold), ('reproduced', new_threshold)]}
    changed = (old >= old_threshold) != (new >= new_threshold)
    transitions = []
    pairs, counts = np.unique(np.column_stack([old[changed].view('uint32'), new[changed].view('uint32'),
                                               y[changed].astype('uint32')]), axis=0, return_counts=True)
    for pair, count in zip(pairs, counts):
        transitions.append(dict(archived=float(pair[:1].view('float32')[0]),
            reproduced=float(pair[1:2].view('float32')[0]), label=int(pair[2]), rows=int(count)))
    neighborhoods = []
    for name, threshold in [('archived', old_threshold), ('reproduced', new_threshold)]:
        bit = int(np.asarray(threshold, dtype='float32').view('uint32'))
        for radius in [0, 1, 2, 8, 32]:
            mask = ((old.view('uint32').astype('int64')-bit).__abs__() <= radius) | (
                    (new.view('uint32').astype('int64')-bit).__abs__() <= radius)
            neighborhoods.append(dict(threshold=name, radius_float32_ulps=radius, rows=int(mask.sum()),
                positives=int(y[mask].sum()), changed_alerts=int((changed & mask).sum()),
                archived_scores=distribution(old[mask]), reproduced_scores=distribution(new[mask])))
    return dict(thresholds={'archived':old_threshold,'reproduced':new_threshold},
        threshold_delta=float(new_threshold-old_threshold), matrix=matrix,
        actual_changed_alerts=int(changed.sum()), transitions=transitions, neighborhoods=neighborhoods,
        score_delta_all=distribution(new.astype('float64')-old.astype('float64')),
        score_delta_changed=distribution(new[changed].astype('float64')-old[changed].astype('float64')),
        decomposition_note='2x2 counterfactuals only; thresholds and canonical predictions never changed')


def interval_analysis(raw, archived, calibrator):
    import numpy as np
    x, y = calibrator.X_thresholds_, calibrator.y_thresholds_
    raw, archived = np.asarray(raw), np.asarray(archived)
    left = np.clip(np.searchsorted(x, raw, side='right')-1, 0, len(x)-2)
    flat = (y[left] == y[left+1]) & (raw > x[left]) & (raw < x[left+1])
    at = np.searchsorted(x, raw, side='left')
    knot = (at < len(x)) & (x[np.minimum(at, len(x)-1)] == raw)
    return dict(strict_flat_interval_rows=int(flat.sum()),
        archived_different_from_exact_flat_height=int(np.count_nonzero(archived[flat] != y[left[flat]])),
        exact_knot_rows=int(knot.sum()),
        archived_different_at_exact_knots=int(np.count_nonzero(archived[knot] != y[at[knot]])),
        implication='A correct fixed-knot linear evaluation on a flat interior returns its stored height. Differences there cannot be attributed solely to input rounding or nonzero segment slope arithmetic.')


def candidate_catalog(components):
    names = list(components)
    for name, score in components.items():
        yield name, score
    for a, b in itertools.combinations(names, 2):
        for w in [.25, .5, .75]:
            yield f'blend_{a}_{w:.2f}_{b}', (components[a]*w + components[b]*(1-w)).astype('float32')
    for name, members in [('blend_xgb_lgbm_ranker_equal', names[:3]),
                           ('blend_xgb_ranker_baseline_equal', [names[0],names[2],names[3]])]:
        yield name, sum(components[k]*(1/3) for k in members).astype('float32')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--contract', default='configs/r0c/forensics_04.json')
    args = parser.parse_args()
    import joblib
    import numpy as np
    import pandas as pd
    import pyarrow.parquet as pq
    from sklearn.metrics import average_precision_score
    import sklearn.isotonic
    import scipy.interpolate
    import importlib.metadata
    contract = json.loads((ROOT/args.contract).read_text())
    require(contract['scope']=='PREDICTION_ONLY_FORENSICS', 'Wrong scope')
    require(sorted(__import__('os').sched_getaffinity(0))==[0,1], 'Wrong CPU mask')
    for path, sha in contract['code_sha256'].items():
        require(digest(ROOT/path)==sha, f'Forensic implementation drift: {path}')
    output, private = ROOT/contract['report_dir'], ROOT/contract['private_dir']
    output.mkdir(parents=True, exist_ok=False)
    private.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    checked = contract['immutable_files']
    for record in checked:
        require(digest(ROOT/record['path'])==record['sha256'], f"Immutable hash drift: {record['path']}")
    workspace = ROOT/contract['training_workspace']
    originals = json.loads((ROOT/'reports/r0b/staging_manifest.json').read_text())['files']
    original_model = next(r for r in originals if r['role']=='stored model' and 'optimized' in r['path'])
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        old_model = joblib.load(ROOT/original_model['source_path'])
        new_model = joblib.load(workspace/'base/optimization_outputs/models/fireline_optimized_challenger.joblib')
    events = (private/'fit_observations.jsonl').open('x')
    observer = FitObserver(events)
    sys.setprofile(observer.profile)
    try:
        calibration = {}
        for period in ['validation','test']:
            original = next(r for r in originals if r['path']==f'history/{period}_predictions.parquet')
            new, old = align(pd.read_parquet(workspace/f'base/optimization_outputs/predictions/{period}_predictions.parquet'),
                             pd.read_parquet(ROOT/original['source_path']))
            raw = new['raw_score'].to_numpy(dtype='float32')
            require(np.array_equal(raw.view('uint32'), old['raw_score'].to_numpy().view('uint32')), 'Raw score mismatch')
            a, b = old_model['final_calibrator'], new_model['final_calibrator']
            knots = {name:dict(bit_exact=bool(np.array_equal(getattr(a,name).view('uint32'),getattr(b,name).view('uint32'))),
                              archived_dtype=str(getattr(a,name).dtype), reproduced_dtype=str(getattr(b,name).dtype))
                     for name in ['X_thresholds_','y_thresholds_']}
            raw32 = np.clip(raw,a.X_min_,a.X_max_)
            raw64 = raw32.astype('float64')
            x,y = a.X_thresholds_,a.y_thresholds_
            left=np.clip(np.searchsorted(x,raw32,side='left')-1,0,len(x)-2)
            slope=(y[left+1]-y[left])/(x[left+1]-x[left])
            # Fixed, predeclared arithmetic probes; no state changes or data-derived tuning.
            probes = {'archived_public':a.predict(raw),'reproduced_public':b.predict(raw),
                'public_float64_input':a.predict(raw64),
                'scipy_float64_input':a.f_(raw64).astype('float32'),
                'numpy_float64_interpolation':np.interp(raw64,x,y).astype('float32'),
                'one_round_multiply_add':(slope.astype('float64')*(raw32-x[left]).astype('float64')+y[left].astype('float64')).astype('float32'),
                'right_endpoint':(y[left+1]-(x[left+1]-raw32)*slope).astype('float32')}
            roundtrip = io.BytesIO(); joblib.dump(a, roundtrip); roundtrip.seek(0)
            restored=joblib.load(roundtrip)
            probes['in_memory_serialization_roundtrip']=restored.predict(raw)
            comparison = {name:dict(versus_archived=score_difference(v,old['calibrated_probability'],1e-6),
                                    versus_reproduced=score_difference(v,new['calibrated_probability'],1e-6))
                          for name,v in probes.items()}
            calibration[period] = dict(rows=len(new), knots=knots, precision_probes=comparison,
                public_predict_roundtrip_bit_exact=bool(np.array_equal(probes['archived_public'].view('uint32'),probes['in_memory_serialization_roundtrip'].view('uint32'))),
                boundary=boundary_analysis(old['calibrated_probability'],new['calibrated_probability'],new[LABEL],
                                          old_model['threshold_f2'],new_model['threshold_f2']),
                flat_and_knot_checks=interval_analysis(raw,old['calibrated_probability'].to_numpy(),a))
        save(output/'calibration.json',calibration)
        # Model inference only on verified validation2024 inputs; no2025-based candidate selection.
        features=new_model['features']
        source=workspace/'base/challenger_parquet/modeling_2024.parquet'
        keys=[]; chunks={name:[] for name in new_model['models']}
        for batch in pq.ParquetFile(source).iter_batches(batch_size=32768,
                columns=KEYS+['model_eligible_target',LABEL]+features,use_threads=False):
            frame=batch.to_pandas(); frame=frame.loc[frame['model_eligible_target'].fillna(0).astype(bool)]
            if frame.empty:continue
            xframe=frame[features].astype('float32')
            keys.append(frame[KEYS+[LABEL]].reset_index(drop=True))
            for name, model in new_model['models'].items():
                values=model.predict_proba(xframe)[:,1] if hasattr(model,'predict_proba') else model.predict(xframe)
                chunks[name].append(values.astype('float32'))
        key_frame=pd.concat(keys,ignore_index=True)
        components={name:np.concatenate(chunks[name]) for name in chunks}
        rank_raw=components['xgb_ranker_challenger'].copy()
        c=new_model['ranker_calibrator']
        components['xgb_ranker_challenger']=c.predict(rank_raw).astype('float32')
        baseline=pd.read_parquet(workspace/'base/data/processed/predictions/validation_predictions.parquet',columns=KEYS+['probability'])
        baseline=key_frame[KEYS].assign(_order=np.arange(len(key_frame))).merge(baseline,on=KEYS,validate='one_to_one').sort_values('_order')
        components['released_baseline']=baseline['probability'].to_numpy(dtype='float32')
        reference=pd.read_parquet(workspace/'base/optimization_outputs/predictions/validation_predictions.parquet')
        reconstructed=key_frame.assign(raw_score=(components['xgb_tuned_challenger']*.5+components['lightgbm_challenger']*.5).astype('float32'))
        reconstructed,reference=align(reconstructed,reference)
        require(np.array_equal(reconstructed['raw_score'].to_numpy().view('uint32'),reference['raw_score'].to_numpy().view('uint32')), 'Selected ensemble reconstruction mismatch')
        for name,v in components.items():key_frame[name]=v
        key_frame['ranker_native_raw']=rank_raw
        cache=private/'validation_components.parquet'; key_frame.to_parquet(cache,index=False,compression='zstd');cache.chmod(0o444)
        old_csv=workspace/'reference/base/validation_candidate_comparison.csv'
        new_csv=workspace/'base/optimization_outputs/reports/validation_candidate_comparison.csv'
        old_table=pd.read_csv(old_csv,float_precision='round_trip').set_index('model')
        new_table=pd.read_csv(new_csv,float_precision='round_trip').set_index('model')
        yy=key_frame[LABEL].to_numpy(dtype='int8')
        rank_probes={'public':components['xgb_ranker_challenger'],
                     'numpy_float64':np.interp(np.clip(rank_raw,c.X_min_,c.X_max_).astype('float64'),c.X_thresholds_,c.y_thresholds_).astype('float32')}
        candidate_rows=[]
        for probe, rank in rank_probes.items():
            probe_components=dict(components);probe_components['xgb_ranker_challenger']=rank
            catalog=list(candidate_catalog(probe_components))
            require({n for n,v in catalog}==set(new_table.index)==set(old_table.index),'Candidate catalog drift')
            for name,v in catalog:
                ap=float(average_precision_score(yy,v))
                candidate_rows.append(dict(probe=probe,model=name,ap=ap,archived_ap=float(old_table.loc[name,'pr_auc_ap']),
                    reproduced_ap=float(new_table.loc[name,'pr_auc_ap']),
                    delta_vs_archived=ap-float(old_table.loc[name,'pr_auc_ap']),
                    delta_vs_reproduced=ap-float(new_table.loc[name,'pr_auc_ap']),
                    unique_scores=int(len(np.unique(v)))))
        rank_stats={name:dict(ap=float(average_precision_score(yy,v)),unique_scores=int(len(np.unique(v))))
                    for name,v in {'native_ranker_raw':rank_raw,**rank_probes}.items()}
        state_before=hashlib.sha256(new_model['models']['xgb_ranker_challenger'].get_booster().save_raw()).hexdigest()
        # No selection, thresholds or candidate predictions are applied back to the pipeline.
        save(output/'candidates.json',dict(rows=len(yy),positives=int(yy.sum()),feature_order=features,
            selected_ensemble_raw_bit_exact=True,candidate_rows=candidate_rows,rank_score_ties=rank_stats,
            original_candidate_score_vectors_available=False,
            lineage_limitation='Archived reports retain aggregate candidate AP, not the component vectors or a certified producer runtime. Diagnostic probes do not establish how those original vectors were computed.',
            component_artifact=dict(path=str(cache.relative_to(ROOT)),sha256=digest(cache),bytes=cache.stat().st_size),
            ranker_native_state_sha256_after_prediction=state_before))
        implementation={name:dict(path=str(Path(module.__file__)),sha256=digest(Path(module.__file__)))
                        for name,module in [('sklearn_isotonic',sklearn.isotonic),('scipy_interpolate',scipy.interpolate)]}
        require(sum(observer.started.values())==0,'Unexpected fit call during forensics')
        for record in checked:
            require(digest(ROOT/record['path'])==record['sha256'],f"Immutable hash drift after forensics: {record['path']}")
        result=dict(investigation_id=contract['investigation_id'],parent_training_id='R0-C-20261110-03-TRAIN',
            status='CLOSED_WITH_RETAINED_UNRESOLVED_NUMERICAL_DISCREPANCIES',procedural_reproduction='ACCEPTED_BY_OWNER',
            full_numerical_parity=False,fit_calls=dict(observer.started),optuna_executed=False,
            immutable_files_verified_before_and_after=len(checked),
            versions={n:importlib.metadata.version(n) for n in ['scikit-learn','numpy','scipy','pandas','xgboost','lightgbm','joblib']},
            local_prediction_implementation=implementation,warnings=[str(w.message) for w in caught],
            elapsed_seconds=time.monotonic()-started,thresholds_or_tolerances_changed=False,
            code_sha256=contract['code_sha256'],stop_after='Review forensic closure and proposed B0 protocol; no B0 execution')
        save(output/'summary.json',result)
        print(json.dumps(result),flush=True)
    finally:
        sys.setprofile(None);events.close()


if __name__=='__main__':
    main()
