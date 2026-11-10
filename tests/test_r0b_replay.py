"""Keyed parity, temporal causality, and tied-score metric checks for R0-B."""
import importlib.util
import json
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('r0b', Path('scripts/r0b_replay.py'))
r0b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r0b)
r0b.configure(json.loads(Path('configs/r0b/replay.json').read_text()))
r0b.science_imports()
np, pd = r0b.np, r0b.pd


class ReplayChecks(unittest.TestCase):
    def comparison_inputs(self):
        return pd.DataFrame(dict(grid_id=['A', 'B'],
            target_date=pd.to_datetime(['2025-01-01', '2025-01-01']),
            score=[0.2, 0.8], alert=[0, 1]))

    def test_comparison_is_keyed_and_detects_missing_keys(self):
        frame = self.comparison_inputs()
        other = frame.iloc[::-1].reset_index(drop=True)
        result = r0b.compare_frames(frame, other, 'score', 'score', 'alert', 'alert', 1e-6)
        self.assertEqual(result['status'], 'PASS')
        result = r0b.compare_frames(frame, other.iloc[:1], 'score', 'score', 'alert', 'alert', 1e-6)
        self.assertEqual(result['missing_or_extra_keys'], 1)
        self.assertEqual(result['status'], 'FAIL')

    def test_duplicate_keys_rejected(self):
        frame = self.comparison_inputs()
        duplicate = pd.concat([frame, frame.iloc[:1]], ignore_index=True)
        with self.assertRaises(ValueError):
            r0b.compare_frames(duplicate, frame, 'score', 'score', 'alert', 'alert', 1e-6)

    def test_original_history_excludes_current_and_future_targets(self):
        helper = r0b.original_function(Path('.local/r0b/staged/scripts/analyze_new_vs_recurrent.py'),
                                      'add_history_context')
        grid = pd.DataFrame(dict(grid_id=['A', 'B'], lon_idx=[0, 1], lat_idx=[0, 0]))
        frame = pd.DataFrame(dict(grid_id=['A', 'B'] * 3,
            target_date=pd.to_datetime(['2024-12-30']*2 + ['2025-01-01']*2 + ['2025-01-02']*2),
            hotspot_detected_next_day=[1, 0, 0, 1, 1, 1]))
        baseline = helper(frame.copy(), grid)
        # Change current/future outcomes; historical context at Jan 1 must stay fixed.
        changed = frame.copy()
        changed.loc[changed.target_date.ge('2025-01-01'), r0b.LABEL] = [1, 0, 0, 0]
        replay = helper(changed, grid)
        jan1 = baseline.target_date.eq('2025-01-01')
        self.assertTrue(baseline.loc[jan1, r0b.CONTEXT].equals(replay.loc[jan1, r0b.CONTEXT]))
        self.assertEqual(baseline.loc[jan1, 'prior_same_7d'].tolist(), [1, 0])
        self.assertEqual(baseline.loc[jan1, 'prior_neighborhood_7d'].tolist(), [1, 1])
        # Missing Dec 31 was zero-filled as legacy did, without inventing an observation.

    def test_tied_score_ap_roc_and_brier(self):
        connection = r0b.duckdb.connect()
        connection.execute('SET threads=2')
        connection.execute('''CREATE TABLE actual AS SELECT * FROM (VALUES
            ('A', DATE '2025-01-01',1,0.9,1),('B', DATE '2025-01-01',1,0.8,1),
            ('C', DATE '2025-01-01',0,0.8,1),('D', DATE '2025-01-01',0,0.1,0))
            t(grid_id,target_date,hotspot_detected_next_day,score,alert)''')
        result = r0b.metrics(connection, 'actual', 'score', 'alert')
        self.assertAlmostEqual(result['pr_auc_ap'], 5/6, places=12)
        self.assertAlmostEqual(result['roc_auc'], .875, places=12)
        self.assertAlmostEqual(result['brier'], .175, places=12)
        connection.close()


if __name__ == '__main__':
    unittest.main()
