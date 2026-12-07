#!/usr/bin/env python3
"""One evidence-driven float32 convex-interpolation probe; no fitting or repair."""
import json
import sys
import warnings

from r0c_prepare_inputs import ROOT, digest, require
from r0c_compare_training import align, score_difference, save, KEYS, LABEL
from r0c_forensics import candidate_catalog
from r0c_observe_entrypoint import FitObserver


def convex32(raw, x, y):
    import numpy as np
    values=np.clip(np.asarray(raw,dtype='float32'),x[0],x[-1])
    left=np.clip(np.searchsorted(x,values,side='left')-1,0,len(x)-2)
    weight=(values-x[left])/(x[left+1]-x[left])
    return ((1-weight)*y[left]+weight*y[left+1]).astype('float32')


def main():
    import joblib
    import numpy as np
    import pandas as pd
    from sklearn.metrics import average_precision_score
    config=json.loads((ROOT/'configs/r0c/forensics_04_convex_addendum.json').read_text())
    require(digest(ROOT/'scripts/r0c_forensic_convex_probe.py')==config['script_sha256'],'Code drift')
    output=ROOT/'reports/r0c/forensics_04/convex_arithmetic_addendum.json'
    require(not output.exists(),'Refusing to overwrite evidence')
    files=config['immutable_files']
    for r in files:require(digest(ROOT/r['path'])==r['sha256'],f"Hash drift: {r['path']}")
    w=ROOT/'.local/r0c/runs/R0-C-20261110-03-TRAIN'
    with warnings.catch_warnings(record=True):
        warnings.simplefilter('always')
        model=joblib.load(w/'base/optimization_outputs/models/fireline_optimized_challenger.joblib')
    events=(ROOT/'.local/r0c/forensics_04/convex_fit_observations.jsonl').open('x')
    observer=FitObserver(events);sys.setprofile(observer.profile)
    try:
        sources=json.loads((ROOT/'reports/r0b/staging_manifest.json').read_text())['files']
        base={}
        for period in ['validation','test']:
            source=next(r for r in sources if r['path']==f'history/{period}_predictions.parquet')
            new,old=align(pd.read_parquet(w/f'base/optimization_outputs/predictions/{period}_predictions.parquet'),
                          pd.read_parquet(ROOT/source['source_path']))
            c=model['final_calibrator']
            probe=convex32(new['raw_score'].to_numpy(),c.X_thresholds_,c.y_thresholds_)
            old_threshold=json.loads((ROOT/'reports/r0c/training_03/calibration_diagnostic.json').read_text())['thresholds']['archived']
            base[period]=dict(score_difference=score_difference(probe,old['calibrated_probability'],1e-6),
                archived_threshold_alert_mismatches=int(np.count_nonzero((probe>=old_threshold)!=
                    (old['alert_f2'].to_numpy() if 'alert_f2' in old else old['calibrated_probability'].to_numpy()>=old_threshold))))
        cache=pd.read_parquet(ROOT/'.local/r0c/forensics_04/validation_components.parquet')
        names=['xgb_tuned_challenger','lightgbm_challenger','xgb_ranker_challenger','released_baseline']
        components={name:cache[name].to_numpy(dtype='float32') for name in names}
        c=model['ranker_calibrator']
        components['xgb_ranker_challenger']=convex32(cache['ranker_native_raw'],c.X_thresholds_,c.y_thresholds_)
        old_table=pd.read_csv(w/'reference/base/validation_candidate_comparison.csv',float_precision='round_trip').set_index('model')
        new_table=pd.read_csv(w/'base/optimization_outputs/reports/validation_candidate_comparison.csv',float_precision='round_trip').set_index('model')
        rows=[]
        for name,score in candidate_catalog(components):
            ap=float(average_precision_score(cache[LABEL],score))
            rows.append(dict(model=name,probe_ap=ap,archived_ap=float(old_table.loc[name,'pr_auc_ap']),
                reproduced_ap=float(new_table.loc[name,'pr_auc_ap']),
                delta_vs_archived=ap-float(old_table.loc[name,'pr_auc_ap']),
                unique_scores=int(len(np.unique(score)))))
        require(not observer.started,'Unexpected fitting')
        for r in files:require(digest(ROOT/r['path'])==r['sha256'],f"Post-probe hash drift: {r['path']}")
        save(output,dict(investigation_id=config['investigation_id'],formula='float32((1-w)*y_lo+w*y_hi), w=float32((x-x_lo)/(x_hi-x_lo))',
            base=base,candidate_rows=rows,fit_calls=dict(observer.started),thresholds_or_tolerances_changed=False,
            canonical_artifacts_modified=False,immutable_hashes_verified_before_after=len(files),
            interpretation='A matching deterministic arithmetic signature can explain score/tie differences. It does not identify the historical producer implementation/version or change accepted runtime/outputs. No repair was applied.'))
        print(json.dumps({'base':base,'max_candidate_ap_delta_vs_archive':max(abs(r['delta_vs_archived']) for r in rows)}),flush=True)
    finally:sys.setprofile(None);events.close()


if __name__=='__main__':main()
