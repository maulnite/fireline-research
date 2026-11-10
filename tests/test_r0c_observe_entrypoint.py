"""Observer/entrypoint transparency checks without ML imports or real fitting."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from r0c_observe_entrypoint import FitObserver


class ObserverTest(unittest.TestCase):
    def test_nested_fit_trace_counted_once(self):
        stream = io.StringIO()
        observer = FitObserver(stream)
        frame = SimpleNamespace(f_code=SimpleNamespace(co_name='fit'),
            f_globals={'__name__': 'lightgbm.sklearn'},
            f_locals={'self': SimpleNamespace(), 'X': SimpleNamespace(shape=(10, 81))})
        nested = SimpleNamespace(**frame.__dict__)
        observer.profile(frame, 'call', None)
        observer.profile(nested, 'call', None)
        observer.profile(nested, 'return', object())
        observer.profile(frame, 'return', object())
        self.assertEqual(sum(observer.started.values()), 1)
        self.assertEqual(sum(observer.completed.values()), 1)
        self.assertEqual(json.loads(stream.getvalue().splitlines()[0])['shape'], [10, 81])

    def run_script(self, contents):
        with tempfile.TemporaryDirectory(prefix='r0c-observer-') as temporary:
            root = Path(temporary)
            script = root / 'original.py'
            script.write_text(contents)
            sha = hashlib.sha256(script.read_bytes()).hexdigest()
            result = subprocess.run([sys.executable, str(ROOT / 'scripts/r0c_observe_entrypoint.py'),
                '--script', str(script), '--sha256', sha, '--events', str(root / 'events.jsonl'),
                '--summary', str(root / 'summary.json')], capture_output=True, text=True)
            self.assertEqual(hashlib.sha256(script.read_bytes()).hexdigest(), sha)
            return result, json.loads((root / 'summary.json').read_text())

    def test_original_main_file_and_argv(self):
        result, summary = self.run_script('import sys\nfrom pathlib import Path\nassert __name__=="__main__"\nassert Path(sys.argv[0]).resolve()==Path(__file__).resolve()\n')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(summary['status'], 'PASS')
        self.assertEqual(summary['outer_fits_started'], {})

    def test_exception_propagates_and_no_false_pass(self):
        result, summary = self.run_script('raise RuntimeError("controlled fixture failure")\n')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(summary['status'], 'FAIL')
        self.assertIn('controlled fixture failure', result.stderr)


if __name__ == '__main__':
    unittest.main()
