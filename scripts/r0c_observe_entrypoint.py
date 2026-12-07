#!/usr/bin/env python3
"""Execute a hash-verified original entrypoint, observing outer fit calls only.

sys.setprofile observes Python calls; estimator methods/arguments/returns and
original source are never patched. Nested implementation fits are not counted
as additional top-level historical estimators.
"""
import argparse
from collections import Counter
import datetime
import json
from pathlib import Path
import runpy
import sys
import time

from r0c_prepare_inputs import digest, require


class FitObserver:
    def __init__(self, stream):
        self.stream = stream
        self.active = None
        self.started = Counter()
        self.completed = Counter()

    def emit(self, event):
        self.stream.write(json.dumps(event) + '\n')
        self.stream.flush()

    def profile(self, frame, event, arg):
        if frame.f_code.co_name != 'fit':
            return
        module = frame.f_globals.get('__name__', '')
        if not module.startswith(('xgboost.', 'lightgbm.', 'sklearn.')):
            return
        if event == 'call' and self.active is None:
            estimator = frame.f_locals.get('self')
            if estimator is None:
                return
            name = type(estimator).__name__
            shape = getattr(frame.f_locals.get('X'), 'shape', None)
            record = dict(event='fit_start', estimator=name, module=module,
                          timestamp_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                          monotonic=time.monotonic(), shape=list(shape) if shape is not None else None)
            self.active = (id(frame), record)
            self.started[name] += 1
            self.emit(record)
        elif event == 'return' and self.active is not None and id(frame) == self.active[0]:
            record = self.active[1]
            self.completed[record['estimator']] += 1
            self.emit(dict(record, event='fit_return', seconds=time.monotonic() - record['monotonic'],
                           returned_type=type(arg).__name__,
                           note='None return may indicate exception; entrypoint exit status decides success'))
            self.active = None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--script', required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--events', required=True)
    parser.add_argument('--summary', required=True)
    args = parser.parse_args()
    script = Path(args.script).resolve(strict=True)
    require(digest(script) == args.sha256, 'Original entrypoint hash mismatch')
    events, summary = Path(args.events), Path(args.summary)
    require(not events.exists() and not summary.exists(), 'Refusing to overwrite fit-observation evidence')
    events.parent.mkdir(parents=True, exist_ok=True)
    summary.parent.mkdir(parents=True, exist_ok=True)
    status = 'FAIL'
    started = time.monotonic()
    with events.open('x') as stream:
        observer = FitObserver(stream)
        try:
            sys.path.insert(0, str(script.parent))
            sys.argv = [str(script)]
            sys.setprofile(observer.profile)
            runpy.run_path(str(script), run_name='__main__')
            status = 'PASS'
        finally:
            sys.setprofile(None)
            require(digest(script) == args.sha256, 'Original entrypoint changed during execution')
            summary.write_text(json.dumps(dict(status=status, script=str(script), sha256=args.sha256,
                elapsed_seconds=time.monotonic() - started, outer_fits_started=dict(observer.started),
                outer_fit_returns=dict(observer.completed), active_fit_at_exit=observer.active is not None,
                method='sys.setprofile on calling thread; no estimator patches; nested fits suppressed'), indent=2) + '\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
