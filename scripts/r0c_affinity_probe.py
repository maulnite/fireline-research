#!/usr/bin/env python3
"""Low-cost import/native-call diagnostics. No datasets, models, fit, or search."""
import argparse
import importlib
import json
import os
import sys
from pathlib import Path
import threading
import time


def checkpoint(phase):
    threads = []
    for path in Path('/proc/self/task').iterdir():
        try:
            threads.append(dict(tid=int(path.name), comm=(path / 'comm').read_text().strip(),
                                affinity=sorted(os.sched_getaffinity(int(path.name)))))
        except (FileNotFoundError, ProcessLookupError):
            pass
    print(json.dumps(dict(phase=phase, pid=os.getpid(), monotonic=time.monotonic(),
                          threads=threads,
                          loaded_modules={name: name in sys.modules for name in
                            ['numpy', 'pandas', 'duckdb', 'pyarrow', 'sklearn', 'xgboost', 'lightgbm']},
                          native_mappings=sorted({line.split()[-1] for line in
                            Path('/proc/self/maps').read_text().splitlines()
                            if any(name in line.lower() for name in
                              ['openblas', 'libgomp', 'libomp', '_duckdb', 'jemalloc'])}))), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('modules', nargs='*')
    parser.add_argument('--native-calls', action='store_true')
    parser.add_argument('--bootstrap', action='store_true')
    args = parser.parse_args()
    checkpoint('baseline')
    time.sleep(0.1)
    if args.bootstrap:
        from r0c_duckdb import import_bounded_duckdb
        import_bounded_duckdb()
        checkpoint('after_bounded_bootstrap')
    for name in args.modules:
        checkpoint('before_import:' + name)
        importlib.import_module(name)
        checkpoint('after_import:' + name)
        time.sleep(0.1)
    if args.native_calls:
        import numpy as np
        import duckdb
        import pyarrow as pa
        import xgboost as xgb
        import lightgbm as lgb
        checkpoint('before_native_calls')
        assert (np.ones((32, 32)) @ np.ones((32, 32))).sum() == 32768
        with duckdb.connect(config={'threads': 2, 'memory_limit': '64MB', 'pin_threads': 'off'}) as con:
            assert con.sql('SELECT sum(i) FROM range(10000) t(i)').fetchone()[0] == 49995000
        assert pa.array([1, 2]).to_pylist() == [1, 2]
        assert xgb.DMatrix(np.ones((2, 2), dtype='float32')).num_row() == 2
        assert isinstance(lgb.basic._LIB.LGBM_GetLastError(), bytes)
        checkpoint('after_native_calls')
    # Exercise short-lived threads without widening their affinity.
    for _ in range(20):
        thread = threading.Thread(target=lambda: time.sleep(0.001))
        thread.start()
        thread.join()
    checkpoint('complete')


if __name__ == '__main__':
    main()
