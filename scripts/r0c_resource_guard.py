#!/usr/bin/env python3
"""Linux process-tree watchdog. No ML imports; kills only its own run descendants.

CPU affinity is inherited and checked for every thread. RSS and scratch are
sampled safeguards, not kernel cgroup quotas. All limit violations fail closed.
The monitor is a child subreaper so orphaned/detached descendants remain tracked.
"""
import argparse
import ctypes
import datetime
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import time


def affinity_observation(pid, tid, expected, process_info):
    """Record identity on both sides of the syscall; PID/TID reuse is observable."""
    process = Path('/proc') / str(pid)
    thread = process / 'task' / str(tid)

    def identity():
        raw = (thread / 'stat').read_text()
        fields = raw[raw.rfind(')') + 2:].split()
        leader_raw = (process / 'stat').read_text()
        leader_fields = leader_raw[leader_raw.rfind(')') + 2:].split()
        return dict(process_start=int(leader_fields[19]), thread_start=int(fields[19]),
                    process_comm=leader_raw[leader_raw.find('(') + 1:leader_raw.rfind(')')],
                    thread_comm=raw[raw.find('(') + 1:raw.rfind(')')])

    event = dict(pid=pid, tid=tid, expected_cpu_affinity=list(expected),
                 observed_cpu_affinity=None,
                 timestamp_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                 monotonic_seconds=time.monotonic(), snapshot_process_start=process_info['start'])
    try:
        event['identity_before'] = identity()
        event['observed_cpu_affinity'] = sorted(os.sched_getaffinity(tid))
        event['identity_after'] = identity()
        event['stable_identity'] = (all(event['identity_before'][key] == event['identity_after'][key]
                                       for key in ('process_start', 'thread_start'))
            and event['identity_after']['process_start'] == process_info['start'])
        event['outside_expected'] = not set(event['observed_cpu_affinity']).issubset(expected)
        event['classification'] = ('STABLE_OBSERVATION' if event['stable_identity']
                                   else 'IDENTITY_CHANGED_DURING_OBSERVATION')
    except (FileNotFoundError, ProcessLookupError):
        event['classification'] = 'TASK_DISAPPEARED_DURING_OBSERVATION'
    # Optional descriptive fields can disappear after a valid affinity reading.
    try:
        event['executable'] = os.readlink(process / 'exe')
        event['command_line'] = (process / 'cmdline').read_bytes().replace(b'\0', b' ').decode(errors='replace').strip()
    except (FileNotFoundError, ProcessLookupError):
        event['process_exited_before_description'] = True
    return event


def surviving_descendants(monitor_pid):
    """Re-snapshot AFTER poll/reap: a pre-poll snapshot may show the exited child."""
    snapshot = process_snapshot()
    owned = descendants(snapshot, monitor_pid)
    live = {pid: info for pid, info in owned.items()
            if pid != monitor_pid and info['state'] != 'Z'}
    return snapshot, live


def process_snapshot():
    result = {}
    for path in Path('/proc').iterdir():
        if not path.name.isdigit():
            continue
        try:
            raw = (path / 'stat').read_text()
            values = raw[raw.rfind(')') + 2:].split()
            result[int(path.name)] = dict(
                ppid=int(values[1]), group=int(values[2]), session=int(values[3]),
                start=int(values[19]), rss=max(0, int(values[21])) * os.sysconf('SC_PAGE_SIZE'),
                cpu=(int(values[11]) + int(values[12])) / os.sysconf('SC_CLK_TCK'),
                state=values[0])
        except (OSError, ValueError, IndexError):
            continue  # A process can disappear between listing and reading stat.
    return result


def descendants(snapshot, root):
    selected = {root}
    while True:
        more = {pid for pid, info in snapshot.items() if info['ppid'] in selected}
        if more.issubset(selected):
            break
        selected.update(more)
    return {pid: snapshot[pid] for pid in selected if pid in snapshot}


def scratch_bytes(root):
    total = 0
    for directory, _, files in os.walk(root, followlinks=False):
        for name in files:
            path = Path(directory) / name
            try:
                info = path.lstat()
                if not path.is_symlink():
                    total += max(info.st_size, info.st_blocks * 512)
            except FileNotFoundError:
                pass
    return total


def kill_owned(snapshot, monitor_pid):
    # Verify PID identity immediately before signaling; never signal a foreign PID.
    owned = descendants(snapshot, monitor_pid)
    owned.pop(monitor_pid, None)
    for pid, info in owned.items():
        try:
            current = process_snapshot().get(pid)
            if current and current['start'] == info['start']:
                os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rss-bytes', type=int, default=64 * 2**30)
    parser.add_argument('--scratch-bytes', type=int, default=40 * 2**30)
    parser.add_argument('--wall-seconds', type=float, default=4 * 3600)
    parser.add_argument('--sample-seconds', type=float, default=0.5)
    parser.add_argument('--cpus', type=int, default=8)
    parser.add_argument('--scratch-root', required=True)
    parser.add_argument('--report', required=True)
    parser.add_argument('--samples', required=True)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    if not command or args.cpus < 1 or min(args.rss_bytes, args.scratch_bytes,
                                          args.wall_seconds, args.sample_seconds) <= 0:
        parser.error('A command and strictly positive limits are required')
    cpus = sorted(os.sched_getaffinity(0))[:args.cpus]
    if len(cpus) != args.cpus:
        raise RuntimeError('Insufficient permitted CPUs')
    os.sched_setaffinity(0, cpus)
    if ctypes.CDLL(None, use_errno=True).prctl(36, 1, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), 'PR_SET_CHILD_SUBREAPER failed')
    root = Path(args.scratch_root).resolve(strict=True)
    report, samples = Path(args.report), Path(args.samples)
    if report.exists() or samples.exists():
        raise RuntimeError('Refusing to overwrite resource evidence')
    report.parent.mkdir(parents=True, exist_ok=True)
    samples.parent.mkdir(parents=True, exist_ok=True)
    initial_scratch = scratch_bytes(root)
    if initial_scratch >= args.scratch_bytes:
        raise RuntimeError('Initial scratch already exceeds limit')
    interrupted = []
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, lambda number, frame: interrupted.append(number))
    start = time.monotonic()
    peak_rss = peak_scratch = peak_processes = 0
    cpu_totals = {}
    affinity_events = []
    child = None
    violation = None
    returncode = None
    monitor_pid = os.getpid()
    try:
        child = subprocess.Popen(command, start_new_session=True)
        with samples.open('x') as stream:
            while True:
                snapshot = process_snapshot()
                owned = descendants(snapshot, monitor_pid)
                elapsed = time.monotonic() - start
                rss = sum(info['rss'] for info in owned.values())
                scratch = scratch_bytes(root)
                peak_rss, peak_scratch = max(peak_rss, rss), max(peak_scratch, scratch)
                peak_processes = max(peak_processes, len(owned))
                for pid, info in owned.items():
                    cpu_totals[(pid, info['start'])] = info['cpu']
                    if info['state'] == 'Z':
                        continue
                    try:
                        threads = list((Path('/proc') / str(pid) / 'task').iterdir())
                    except FileNotFoundError:
                        continue
                    for thread in threads:
                        event = affinity_observation(pid, int(thread.name), cpus, info)
                        if event.get('outside_expected') or event['classification'] != 'STABLE_OBSERVATION':
                            affinity_events.append(event)
                        if event.get('outside_expected') and event.get('stable_identity'):
                            violation = 'CPU_AFFINITY_ESCAPE'
                if rss > args.rss_bytes:
                    violation = 'AGGREGATE_RSS_LIMIT'
                if scratch > args.scratch_bytes:
                    violation = 'SCRATCH_LIMIT'
                if elapsed >= args.wall_seconds:
                    violation = 'WALL_TIME_LIMIT'
                if interrupted:
                    violation = 'INTERRUPTED'
                stream.write(json.dumps(dict(seconds=elapsed, rss_bytes=rss,
                    scratch_bytes=scratch, processes=len(owned), violation=violation,
                    affinity_events=affinity_events[-20:] if violation else [])) + '\n')
                stream.flush()
                returncode = child.poll()
                if violation:
                    kill_owned(snapshot, monitor_pid)
                    break
                if returncode is not None:
                    snapshot, live_children = surviving_descendants(monitor_pid)
                    if live_children:
                        violation = 'UNEXPECTED_SURVIVING_DESCENDANTS'
                        kill_owned(snapshot, monitor_pid)
                    break
                time.sleep(args.sample_seconds)
        returncode = child.wait(timeout=10)
    except BaseException as error:
        violation = f'MONITOR_FAILURE:{type(error).__name__}:{error}'
        kill_owned(process_snapshot(), monitor_pid)
        if child is not None:
            returncode = child.wait(timeout=10)
    finally:
        # Reap adopted children and ensure termination of all surviving descendants.
        kill_owned(process_snapshot(), monitor_pid)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            try:
                pid, _ = os.waitpid(-1, os.WNOHANG)
                if pid == 0:
                    time.sleep(0.02)
            except ChildProcessError:
                break
        result = dict(status='PASS' if not violation and returncode == 0 else 'FAIL',
            violation=violation, returncode=returncode, command=command,
            elapsed_seconds=time.monotonic() - start, peak_aggregate_rss_bytes=peak_rss,
            peak_scratch_bytes=peak_scratch, initial_scratch_bytes=initial_scratch,
            peak_process_count_including_monitor=peak_processes,
            observed_cpu_seconds=sum(cpu_totals.values()), cpu_affinity=cpus,
            affinity_events=affinity_events,
            rss_limit_bytes=args.rss_bytes, wall_limit_seconds=args.wall_seconds,
            scratch_limit_bytes=args.scratch_bytes, sample_seconds=args.sample_seconds,
            enforcement='Inherited thread affinity; sampled aggregate RSS/scratch/wall; SIGKILL owned descendants; subreaper',
            sampling_limitation='Not a kernel quota; transients between samples may be missed',
            child_maxrss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
        report.write_text(json.dumps(result, indent=2) + '\n')
        print(json.dumps(result), flush=True)
    return 0 if result['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
