"""Real subprocess tests of enforcement; no datasets or ML estimators involved."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


GUARD = Path(__file__).resolve().parents[1] / 'scripts/r0c_resource_guard.py'


class GuardTest(unittest.TestCase):
    def run_case(self, code, expected, *limits):
        with tempfile.TemporaryDirectory(prefix='r0c-guard-') as temporary:
            root = Path(temporary)
            scratch = root / 'scratch'
            scratch.mkdir()
            completed = subprocess.run([sys.executable, str(GUARD), '--cpus', '2',
                '--scratch-root', str(scratch), '--report', str(root / 'result.json'),
                '--samples', str(root / 'samples.jsonl'), '--wall-seconds', '8',
                '--sample-seconds', '0.02', *limits, '--', sys.executable, '-c', code],
                env=dict(os.environ, R0C_TEST_SCRATCH=str(scratch)),
                capture_output=True, text=True, timeout=15)
            self.assertTrue((root / 'result.json').exists(), completed.stderr)
            result = json.loads((root / 'result.json').read_text())
            self.assertEqual(result['violation'], expected, result)
            self.assertEqual(completed.returncode, 0 if expected is None else 1)
            self.assertEqual(len(result['cpu_affinity']), 2)
            self.assertLess(result['elapsed_seconds'], 10)
            for path in scratch.glob('*.pid'):
                self.assertFalse(Path('/proc', path.read_text().strip()).exists(), result)
            return result

    def test_normal_command_inherits_affinity(self):
        self.run_case('import os,subprocess,sys; assert len(os.sched_getaffinity(0))==2; '
                      'subprocess.run([sys.executable,"-c",'
                      '"import os; assert len(os.sched_getaffinity(0))==2"],check=True)', None)

    def test_aggregate_rss_includes_grandchild(self):
        child = 'import time; payload=bytearray(64*1024*1024); time.sleep(30)'
        code = ('import subprocess,sys,time,os,pathlib; payload=bytearray(64*1024*1024); '
                f'p=subprocess.Popen([sys.executable,"-c",{child!r}]); '
                'pathlib.Path(os.environ["R0C_TEST_SCRATCH"],"child.pid").write_text(str(p.pid)); '
                'time.sleep(30)')
        result = self.run_case(code, 'AGGREGATE_RSS_LIMIT', '--rss-bytes', str(130 * 2**20))
        self.assertGreaterEqual(result['peak_process_count_including_monitor'], 3)
        self.assertGreater(result['peak_aggregate_rss_bytes'], 130 * 2**20)

    def test_wall_limit(self):
        self.run_case('import time; time.sleep(30)', 'WALL_TIME_LIMIT', '--wall-seconds', '0.3')

    def test_scratch_limit(self):
        self.run_case('import os,pathlib,time; '
                      'pathlib.Path(os.environ["R0C_TEST_SCRATCH"],"payload").write_bytes(b"x"*2**22); '
                      'time.sleep(30)', 'SCRATCH_LIMIT', '--scratch-bytes', str(2**20))

    def test_affinity_escape(self):
        other = sorted(os.sched_getaffinity(0))[2]
        self.run_case(f'import os,time; os.sched_setaffinity(0,{{{other}}}); time.sleep(30)',
                      'CPU_AFFINITY_ESCAPE')

    def test_detached_orphan_is_killed_and_reaped(self):
        child = ('import os,pathlib,time; os.setsid(); '
                 'pathlib.Path(os.environ["R0C_TEST_SCRATCH"],"orphan.pid").write_text(str(os.getpid())); '
                 'time.sleep(30)')
        self.run_case('import subprocess,sys,time; '
                      f'subprocess.Popen([sys.executable,"-c",{child!r}]); time.sleep(0.15)',
                      'UNEXPECTED_SURVIVING_DESCENDANTS')


if __name__ == '__main__':
    unittest.main()
