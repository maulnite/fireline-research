"""Constant-interval rounding and endpoint probes without estimator fitting."""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from r0c_forensic_convex_probe import convex32


class ConvexProbeTests(unittest.TestCase):
    def test_float32_convex_form_can_split_an_exact_plateau(self):
        x=np.array([0,1],dtype='float32')
        height=np.float32(.07392776757478714)
        y=np.array([height,height],dtype='float32')
        result=convex32(np.linspace(0,1,1003,dtype='float32'),x,y)
        self.assertTrue(np.any(result != height))
        self.assertLessEqual(float(np.max(np.abs(result-height))),float(np.spacing(height)))

    def test_knots_and_clipped_endpoints_are_preserved(self):
        x=np.array([0,.5,1],dtype='float32')
        y=np.array([.1,.2,.9],dtype='float32')
        np.testing.assert_array_equal(convex32(x,x,y),y)
        np.testing.assert_array_equal(convex32([-1,2],x,y),y[[0,-1]])


if __name__=='__main__':unittest.main()
