"""Adversarial small fixtures for exhaustive staging comparison, no model code."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from r0c_verify_staging import aligned_batches, compare_arrays
import numpy as np
import pyarrow as pa


class StagingComparisonTest(unittest.TestCase):
    def test_different_batch_boundaries(self):
        table = pa.table({'value': [1, 2, 3, 4, 5]})
        paired = list(aligned_batches(table.to_batches(max_chunksize=3),
                                     table.to_batches(max_chunksize=2)))
        self.assertEqual(sum(len(a) for a, _ in paired), 5)
        self.assertTrue(all(a.equals(b) for a, b in paired))

    def test_missing_rows_fail(self):
        with self.assertRaisesRegex(RuntimeError, 'unequal row counts'):
            list(aligned_batches(pa.table({'x': [1, 2]}).to_batches(),
                                 pa.table({'x': [1]}).to_batches()))

    def test_float32_single_bit_change_detected(self):
        a = pa.array(np.array([1.0, 2.0], dtype='float32'))
        b = pa.array(np.array([np.nextafter(np.float32(1), np.float32(2)), 2], dtype='float32'))
        self.assertEqual(compare_arrays(a, b), (0, 1))

    def test_signed_zero_and_null_mask_not_hidden(self):
        self.assertEqual(compare_arrays(pa.array([0.0], type=pa.float32()),
                                        pa.array([-0.0], type=pa.float32())), (0, 1))
        self.assertGreater(compare_arrays(pa.array([None], type=pa.float32()),
                                          pa.array([0.0], type=pa.float32()))[0], 0)

    def test_equal_nan_and_null_values(self):
        values = pa.array([None, float('nan'), 1.0], type=pa.float32())
        self.assertEqual(compare_arrays(values, values), (0, 0))

    def test_preserve_source_float64_and_reject_downcast(self):
        values = pa.array([1.0000000000000002, None], type=pa.float64())
        self.assertEqual(compare_arrays(values, values), (0, 0))
        with self.assertRaisesRegex(RuntimeError, 'Dtype changed'):
            compare_arrays(values, values.cast(pa.float32()))

    def test_string_representation_normalization_only(self):
        a = pa.array(['abc', None], type=pa.string())
        self.assertEqual(compare_arrays(a, a.cast(pa.large_string())), (0, 0))
        self.assertNotEqual(compare_arrays(a, pa.array(['abd', None])), (0, 0))


if __name__ == '__main__':
    unittest.main()
