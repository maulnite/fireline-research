"""Real subprocess tests of enforcement; no datasets or ML estimators involved."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import r0c_resource_guard as guard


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

    def test_worker_thread_escape_has_exact_identity(self):
        other = sorted(os.sched_getaffinity(0))[2]
        code = ('import os,time,threading; '
                f'threading.Thread(target=lambda:(os.sched_setaffinity(0,{{{other}}}),time.sleep(30))).start(); '
                'time.sleep(30)')
        result = self.run_case(code, 'CPU_AFFINITY_ESCAPE')
        event = next(e for e in result['affinity_events'] if e.get('outside_expected'))
        self.assertNotEqual(event['pid'], event['tid'])
        self.assertTrue(event['stable_identity'])
        self.assertEqual(event['expected_cpu_affinity'], result['cpu_affinity'])
        self.assertEqual(event['observed_cpu_affinity'], [other])
        self.assertTrue(event['timestamp_utc'])
        self.assertEqual(event['identity_before']['thread_start'], event['identity_after']['thread_start'])
        self.assertIn('python', event['executable'])

    def test_finished_child_is_not_a_surviving_orphan(self):
        child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(.1)'])
        stale = guard.process_snapshot()
        self.assertIn(child.pid, guard.descendants(stale, os.getpid()))
        self.assertNotEqual(stale[child.pid]['state'], 'Z')
        child.wait(timeout=3)
        _, fresh_live = guard.surviving_descendants(os.getpid())
        self.assertNotIn(child.pid, fresh_live)

    def test_thread_disappears_during_affinity_read(self):
        stop = threading.Event()
        thread = threading.Thread(target=stop.wait)
        thread.start()
        info = guard.process_snapshot()[os.getpid()]
        original = os.sched_getaffinity

        def read_then_exit(tid):
            affinity = original(tid)
            stop.set()
            thread.join(timeout=2)
            # join() releases the Python thread state before Linux removes its TID.
            deadline = time.monotonic() + 2
            while Path('/proc/self/task', str(tid)).exists() and time.monotonic() < deadline:
                time.sleep(0.001)
            return affinity

        with patch.object(guard.os, 'sched_getaffinity', side_effect=read_then_exit):
            event = guard.affinity_observation(os.getpid(), thread.native_id,
                                              sorted(original(0)), info)
        self.assertEqual(event['classification'], 'TASK_DISAPPEARED_DURING_OBSERVATION')
        self.assertFalse(event.get('outside_expected', False))

    def test_reused_pid_snapshot_is_not_a_verified_escape(self):
        info = dict(guard.process_snapshot()[os.getpid()])
        info['start'] -= 1  # Deterministically simulate a snapshot of a previous PID owner.
        event = guard.affinity_observation(os.getpid(), threading.get_native_id(),
                                          sorted(os.sched_getaffinity(0))[:1], info)
        self.assertEqual(event['classification'], 'IDENTITY_CHANGED_DURING_OBSERVATION')
        self.assertFalse(event['stable_identity'])

    def test_duckdb_bounded_bootstrap_and_native_query(self):
        scripts = str(GUARD.parent)
        code = (f'import sys; sys.path.insert(0,{scripts!r}); '
                'from r0c_duckdb import import_bounded_duckdb; '
                'd=import_bounded_duckdb(); '
                'assert d.sql("SELECT current_setting(\'threads\'),current_setting(\'pin_threads\')").fetchone()==(2,"off"); '
                'assert d.sql("SELECT sum(i) FROM range(10000) t(i)").fetchone()[0]==49995000; '
                'import pyarrow,numpy,time; time.sleep(.2)')
        self.run_case(code, None)

    @unittest.skipUnless(os.cpu_count() > 64 and sorted(os.sched_getaffinity(0))[:2] == [0, 1],
                         'Unconfigured DuckDB 1.4.3 pinning reproduction needs this large-host CPU layout')
    def test_unconfigured_duckdb_reproduces_real_escape(self):
        self.run_case('import duckdb,time; time.sleep(1)', 'CPU_AFFINITY_ESCAPE')

    def test_detached_orphan_is_killed_and_reaped(self):
        child = ('import os,pathlib,time; os.setsid(); '
                 'pathlib.Path(os.environ["R0C_TEST_SCRATCH"],"orphan.pid").write_text(str(os.getpid())); '
                 'time.sleep(30)')
        self.run_case('import subprocess,sys,time; '
                      f'subprocess.Popen([sys.executable,"-c",{child!r}]); time.sleep(0.15)',
                      'UNEXPECTED_SURVIVING_DESCENDANTS')


if __name__ == '__main__':
    unittest.main()
