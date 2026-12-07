"""Small evaluation fixtures; no training or archived artifact mutation."""
from pathlib import Path
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from r0c_compare_training import (align, metrics, score_difference,
                                  daily_top_k, compare_top_k, fit_accounting, LABEL)


class TrainingComparisonTest(unittest.TestCase):
    def fixture(self):
        return pd.DataFrame(dict(grid_id=['b', 'a', 'b', 'a'],
            target_date=pd.to_datetime(['2025-01-01'] * 2 + ['2025-01-02'] * 2),
            hotspot_detected_next_day=[0, 1, 0, 0], score=[.1, .9, .1, .1]))

    def test_alignment_uses_keys_and_checks_labels(self):
        frame = self.fixture()
        new, old = align(frame.copy(), frame.iloc[::-1].copy())
        pd.testing.assert_frame_equal(new, old)
        wrong = frame.copy()
        wrong.loc[0, LABEL] = 1
        with self.assertRaises(RuntimeError):
            align(frame.copy(), wrong)
        duplicate = pd.concat([frame, frame.iloc[:1]], ignore_index=True)
        with self.assertRaises(RuntimeError):
            align(frame.copy(), duplicate)

    def test_metrics_known_probability_fixture(self):
        result = metrics(self.fixture(), 'score', [False, True, False, False])
        self.assertEqual(result['pr_auc_ap'], 1.)
        self.assertEqual(result['roc_auc'], 1.)
        self.assertEqual(result['precision'], 1.)
        self.assertEqual(result['recall'], 1.)
        self.assertAlmostEqual(result['brier'], .01)

    def test_tolerance_and_float32_difference_are_distinct(self):
        original = np.array([.5, .1], dtype='float32')
        changed = original.copy()
        changed[0] = np.nextafter(changed[0], np.float32(1))
        result = score_difference(changed, original, 1e-6)
        self.assertEqual(result['tolerance_violations'], 0)
        self.assertEqual(result['float32_bit_value_mismatches'], 1)
        changed[1] += .001
        self.assertEqual(score_difference(changed, original, 1e-6)['tolerance_violations'], 1)

    def test_daily_tie_break_and_zero_positive_day(self):
        frame = self.fixture()
        frame['score'] = .5
        daily = daily_top_k(frame, 'score')
        first = next(r for r in daily if r['k'] == 1 and r['target_date'] == '2025-01-01')
        second = next(r for r in daily if r['k'] == 1 and r['target_date'] == '2025-01-02')
        self.assertEqual(first['captured'], 1)  # grid a precedes b on a tie
        self.assertIsNone(second['recall'])
        compared = compare_top_k(daily, daily)[0]
        self.assertEqual(compared['zero_positive_days'], 1)
        self.assertEqual(compared['reproduced_mean_positive_day_recall'], 1.)

    def test_daily_capture_mismatch_does_not_cancel_across_days(self):
        daily = daily_top_k(self.fixture(), 'score')
        reference = [dict(r) for r in daily]
        one = [r for r in reference if r['k'] == 1]
        one[0]['captured'], one[1]['captured'] = 0, 1
        result = compare_top_k(daily, reference)[0]
        self.assertEqual(result['reproduced_captured'], result['archived_captured'])
        self.assertEqual(result['daily_capture_mismatches'], 2)

    def test_auxiliary_label_utilities_remain_visible_and_unknown_fits_fail(self):
        counts = {'XGBClassifier': 29, 'LabelBinarizer': 235, 'LabelEncoder': 3}
        result = fit_accounting([dict(outer_fits_started=counts, outer_fit_returns=counts)],
                                {'XGBClassifier': 29})
        self.assertTrue(result['expected_fit_counts_match'])
        self.assertEqual(result['observed_outer_fits'], counts)
        self.assertEqual(result['auxiliary_label_utility_fits']['LabelBinarizer'], 235)
        counts['UnexpectedRegressor'] = 1
        self.assertFalse(fit_accounting([dict(outer_fits_started=counts,
            outer_fit_returns=counts)], {'XGBClassifier': 29})['expected_fit_counts_match'])


if __name__ == '__main__':
    unittest.main()
