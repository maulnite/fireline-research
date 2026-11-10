#!/usr/bin/env python3
"""Exhaustive bounded-memory annual staging verification. No model operations."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import time

from r0c_prepare_inputs import ROOT, digest, require
from r0c_duckdb import import_bounded_duckdb


def aligned_batches(left, right):
    """Align independent Arrow readers without assuming matching row groups."""
    left, right = iter(left), iter(right)
    a = b = None
    ia = ib = 0
    while True:
        if a is None or ia == len(a):
            a, ia = next(left, None), 0
        if b is None or ib == len(b):
            b, ib = next(right, None), 0
        if a is None or b is None:
            require(a is None and b is None, 'Readers have unequal row counts')
            return
        count = min(len(a) - ia, len(b) - ib)
        yield a.slice(ia, count), b.slice(ib, count)
        ia, ib = ia + count, ib + count


def compare_arrays(left, right):
    import numpy as np
    import pyarrow as pa
    # VARCHAR vs large_string is a representation choice, not a feature transform.
    if pa.types.is_string(left.type) or pa.types.is_large_string(left.type):
        left = left.cast(pa.large_string())
        right = right.cast(pa.large_string())
    require(left.type == right.type, f'Dtype changed: {left.type} vs {right.type}')
    valid_left = left.is_valid().to_numpy(zero_copy_only=False)
    valid_right = right.is_valid().to_numpy(zero_copy_only=False)
    null_mismatches = int(np.count_nonzero(valid_left != valid_right))
    if pa.types.is_floating(left.type):
        a = left.to_numpy(zero_copy_only=False)
        b = right.to_numpy(zero_copy_only=False)
        unsigned = np.dtype(f'u{a.dtype.itemsize}')
        # Compare exact float payloads for valid values, including signed zero.
        value_mismatches = int(np.count_nonzero(
            a.view(unsigned)[valid_left & valid_right] !=
            b.view(unsigned)[valid_left & valid_right]))
    else:
        value_mismatches = 0 if left.equals(right) else 1
    return null_mismatches, value_mismatches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--attempt', required=True)
    parser.add_argument('--report', required=True)
    args = parser.parse_args()
    started = time.monotonic()
    os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:2])
    duckdb = import_bounded_duckdb()
    import pyarrow as pa
    import pyarrow.parquet as pq

    attempt_path = ROOT / args.attempt
    attempt = json.loads(attempt_path.read_text())
    plan_path = ROOT / attempt['reference_plan']
    require(digest(plan_path) == attempt['reference_plan_sha256'], 'Original plan hash changed')
    plan = json.loads(plan_path.read_text())
    workspace = ROOT / attempt['workspace']
    require(attempt['scope'] == 'STAGING_AND_VERIFICATION_ONLY', 'Wrong scope')
    frozen = json.loads((workspace / 'staging_manifest.json').read_text())
    for record in frozen:
        require(digest(ROOT / record['path']) == record['sha256'], 'Staged hash changed')
    for record in plan['model_ready_partitions'] + plan['copy_inputs']:
        require(digest(ROOT / record['source']) == record['sha256'], 'Original source hash changed')
    feature_manifest = json.loads((workspace / 'base/reports_challenger/feature_manifest.json').read_text())
    features = feature_manifest['features']
    require(len(features) == len(set(features)) == 81, 'Feature manifest invalid')
    con = duckdb.connect(config={'threads': 2, 'memory_limit': '1GB', 'pin_threads': 'off'})
    temp = workspace / 'verification_tmp'
    temp.mkdir(exist_ok=True)
    con.execute('SET temp_directory = ?', [str(temp)])
    years = []
    for year in range(2021, 2026):
        parts = [r for r in plan['model_ready_partitions'] if r['year'] == year]
        paths = [str(ROOT / r['source']) for r in parts]
        staged = workspace / f'base/challenger_parquet/modeling_{year}.parquet'
        source_names = pq.read_schema(paths[0]).names
        require(source_names == pq.read_schema(staged).names, 'Physical column order changed')
        require(set(features).issubset(source_names) and len(source_names) == 89, 'Column contract changed')
        columns = [name for name in source_names if name not in features] + features
        source_schema, staged_schema = pq.read_schema(paths[0]), pq.read_schema(staged)
        for name in features:
            require(staged_schema.field(name).type == source_schema.field(name).type,
                    f'Feature dtype changed: year={year} column={name}')
        con.read_parquet(str(staged)).create_view('staged', replace=True)
        counts = con.execute('''
            SELECT count(*), count(DISTINCT (grid_id, feature_date)),
              count(*) FILTER (WHERE model_eligible_target),
              sum(hotspot_detected_next_day) FILTER (WHERE model_eligible_target),
              count(*) FILTER (WHERE target_date IS NULL OR feature_date IS NULL
                OR target_date <> feature_date + INTERVAL 1 DAY
                OR target_year IS NULL OR target_year <> ?)
            FROM staged
        ''', [year]).fetchone()
        expected = [sum(p[key] for p in parts) for key in ('rows', 'eligible_rows', 'eligible_positives')]
        require(counts[0] == counts[1] == expected[0] and list(counts[2:4]) == expected[1:]
                and counts[4] == 0, f'Annual counts/target alignment mismatch: {year}')
        projection = ', '.join('"' + name.replace('"', '""') + '"' for name in columns)
        reference = con.read_parquet(paths).order('grid_id, feature_date').project(projection)
        reader = reference.fetch_record_batch(32768)
        physical = pq.ParquetFile(staged).iter_batches(batch_size=32768, columns=columns,
                                                    use_threads=False)
        rows = cells = 0
        for source_batch, staged_batch in aligned_batches(reader, physical):
            for name, left, right in zip(columns, source_batch.columns, staged_batch.columns):
                null_diffs, value_diffs = compare_arrays(left, right)
                require(null_diffs == value_diffs == 0,
                        f'Value mismatch year={year} column={name} offset={rows}')
            rows += len(source_batch)
            cells += len(source_batch) * len(columns)
        require(rows == counts[0], 'Incomplete comparison')
        result = dict(year=year, rows=rows, eligible_rows=counts[2], eligible_positives=counts[3],
            compared_cells=cells, columns=89, features=81, value_mismatches=0,
            null_mask_mismatches=0, target_alignment_mismatches=counts[4],
            physical_column_order_matches_source=True,
            source_feature_dtype_counts=dict(Counter(str(source_schema.field(name).type)
                                                    for name in features)),
            staged_feature_dtypes_match_source=True,
            model_feature_selection_order=features,
            physical_rows_match_source_sorted_by=['grid_id', 'feature_date'],
            staged_sha256=digest(staged), staged_bytes=staged.stat().st_size)
        years.append(result)
        print(json.dumps({'year': year, 'status': 'PASS', 'rows': rows}), flush=True)
    # Recheck bytes after exhaustive scans; original model files are only copied, never loaded.
    for record in frozen:
        require(digest(ROOT / record['path']) == record['sha256'], 'Post-scan staged hash changed')
    result = dict(attempt_id=attempt['attempt_id'], status='STAGING_VERIFIED', training_executed=False,
        attempt_manifest_sha256=digest(attempt_path), original_plan_sha256=digest(plan_path),
        staged_manifest_sha256=digest(workspace / 'staging_manifest.json'),
        all_39_source_hashes_match=True, staged_file_count=len(frozen), years=years,
        total_rows=sum(r['rows'] for r in years), total_compared_cells=sum(r['compared_cells'] for r in years),
        duckdb=duckdb.__version__, duckdb_threads=2, duckdb_pin_threads='off',
        equality='All columns and null masks; exact valid float payloads; string/large_string normalized only',
        elapsed_seconds=time.monotonic() - started)
    report = ROOT / args.report
    require(not report.exists(), 'Refusing to overwrite verification evidence')
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'status': result['status'], 'rows': result['total_rows'],
                      'cells': result['total_compared_cells']}), flush=True)


if __name__ == '__main__':
    main()
