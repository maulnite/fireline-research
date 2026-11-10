"""Numerical fixtures for forensic conclusions; no estimator fitting."""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from r0c_forensics import boundary_analysis, interval_analysis, candidate_catalog


class ForensicsTests(unittest.TestCase):
    def test_adjacent_threshold_counterfactuals_and_labels(self):
        low=np.float32(.1); high=np.nextafter(low,np.float32(1))
        old=np.array([high,high,.5],dtype='float32')
        new=np.array([low,low,.5],dtype='float32')
        r=boundary_analysis(old,new,[1,0,1],float(high),float(low))
        self.assertEqual(r['actual_changed_alerts'],0)
        self.assertEqual(r['matrix']['reproduced_score__archived_threshold']['alerts'],1)
        self.assertEqual(r['matrix']['archived_score__reproduced_threshold']['alerts'],3)
        self.assertEqual(r['neighborhoods'][0]['rows'],2)

    def test_flat_interior_is_not_nonzero_slope_interpolation(self):
        c=SimpleNamespace(X_thresholds_=np.array([0,.5,1],dtype='float32'),
                          y_thresholds_=np.array([.1,.1,.9],dtype='float32'))
        raw=np.array([.25,.5,.75],dtype='float32')
        archived=np.array([np.nextafter(np.float32(.1),np.float32(1)),.1,.5],dtype='float32')
        r=interval_analysis(raw,archived,c)
        self.assertEqual(r['strict_flat_interval_rows'],1)
        self.assertEqual(r['archived_different_from_exact_flat_height'],1)
        self.assertEqual(r['exact_knot_rows'],1)
        self.assertEqual(r['archived_different_at_exact_knots'],0)

    def test_original_candidate_catalog_without_selection(self):
        names=['xgb_tuned_challenger','lightgbm_challenger','xgb_ranker_challenger','released_baseline']
        components={name:np.array([.1*i,.2],dtype='float32') for i,name in enumerate(names)}
        rows=dict(candidate_catalog(components))
        self.assertEqual(len(rows),24)
        expected=(components[names[0]]*.5+components[names[1]]*.5).astype('float32')
        np.testing.assert_array_equal(rows['blend_xgb_tuned_challenger_0.50_lightgbm_challenger'],expected)


if __name__=='__main__':unittest.main()
