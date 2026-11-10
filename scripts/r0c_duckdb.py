"""Bound DuckDB 1.4.3 default-connection startup before importing its package.

The package import constructs SQL types via the default connection. Its automatic
thread pinning ignores the inherited mask on this host. No package patching or
runtime affinity repair is used: configure resource controls before creation.
"""
import os
import sys


def import_bounded_duckdb(threads=2, memory_limit='1GB'):
    if 'duckdb' in sys.modules:
        raise RuntimeError('DuckDB package already imported before bounded bootstrap')
    if not 1 <= threads <= len(os.sched_getaffinity(0)):
        raise ValueError('DuckDB thread count must fit inherited CPU affinity')
    import _duckdb
    if _duckdb.__version__ != '1.4.3':
        raise RuntimeError('Bootstrap verified only for pinned DuckDB 1.4.3')
    connection = _duckdb.connect(config=dict(threads=threads, memory_limit=memory_limit,
                                           pin_threads='off'))
    _duckdb.set_default_connection(connection)
    import duckdb
    return duckdb
