#!/usr/bin/env python3
"""Verify the R0-C input contract; optionally stage a NEW workspace. Never train.

Default: read-only source validation, small JSON report only. --stage is reserved
for the reviewed execution plan; it does not grant permission to execute a trainer.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import time


ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", default="configs/r0c/plan.json")
    parser.add_argument("--report", default="reports/r0c/preflight.json")
    parser.add_argument("--attempt", help="Separate immutable staging-attempt manifest")
    parser.add_argument("--stage", action="store_true")
    args = parser.parse_args()
    started = time.monotonic()
    os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:2])
    from r0c_duckdb import import_bounded_duckdb
    duckdb = import_bounded_duckdb()
    import pyarrow.parquet as pq

    plan_path = ROOT / args.plan
    plan = json.loads(plan_path.read_text())
    attempt = json.loads((ROOT / args.attempt).read_text()) if args.attempt else None
    if args.stage:
        require(attempt is not None, "Staging requires a new explicit --attempt; preserve failed attempts")
    if attempt:
        require(attempt['reference_plan_sha256'] == digest(plan_path), "Reviewed plan hash changed")
        require(attempt['scope'] == 'STAGING_AND_VERIFICATION_ONLY', "Wrong attempt scope")
        require(attempt['attempt_id'] != plan['plan_id'], "Do not reuse the failed attempt ID")
    workspace = ROOT / (attempt['workspace'] if attempt else plan["workspace"])
    if args.stage:
        require(not workspace.exists(), f"Refusing to overwrite {workspace}")
    records = plan["model_ready_partitions"] + plan["copy_inputs"]
    for record in records:
        path = ROOT / record["source"]
        require(path.is_file(), f"Missing source: {path}")
        require(path.stat().st_size == record["bytes"], f"Size mismatch: {path}")
        require(digest(path) == record["sha256"], f"SHA-256 mismatch: {path}")
    manifest_source = next(r["source"] for r in plan["copy_inputs"]
                           if r["destination"] == "base/reports_challenger/feature_manifest.json")
    features = json.loads((ROOT / manifest_source).read_text())["features"]
    require(len(features) == len(set(features)) == plan["features"] == 81,
            "Invalid ordered feature manifest")
    con = duckdb.connect(config={"threads": 2, "memory_limit": "1GB", "pin_threads": "off"})
    temp = ROOT / ".local/r0c/duckdb-temp"
    temp.mkdir(parents=True, exist_ok=True)
    con.execute("SET temp_directory = ?", [str(temp)])
    yearly = []
    baseline = []
    for year in range(2021, 2026):
        parts = [r for r in plan["model_ready_partitions"] if r["year"] == year]
        require(len(parts) == 5, f"Expected five province partitions: {year}")
        paths = [str(ROOT / r["source"]) for r in parts]
        schema = pq.read_schema(paths[0])
        require(set(features).issubset(schema.names), f"Missing features: {year}")
        for record, path in zip(parts, paths):
            require(pq.read_schema(path).equals(schema), f"Schema mismatch: {path}")
            require(pq.ParquetFile(path).metadata.num_rows == record["rows"],
                    f"Row count mismatch: {path}")
        con.read_parquet(paths).create_view("annual", replace=True)
        row = con.execute("""
            SELECT count(*), count(DISTINCT (grid_id, feature_date)),
                   count(DISTINCT grid_id), count(*) FILTER (WHERE model_eligible_target),
                   sum(hotspot_detected_next_day) FILTER (WHERE model_eligible_target),
                   count(*) FILTER (WHERE target_year <> ? OR target_year IS NULL
                     OR grid_id IS NULL OR feature_date IS NULL OR target_date IS NULL
                     OR target_date <> feature_date + INTERVAL 1 DAY
                     OR model_eligible_target IS NULL
                     OR hotspot_detected_next_day IS NULL
                     OR hotspot_detected_next_day NOT IN (0, 1))
            FROM annual
        """, [year]).fetchone()
        expected = [sum(r[k] for r in parts)
                    for k in ("rows", "eligible_rows", "eligible_positives")]
        require(row[0] == row[1] == expected[0] and row[2] == 4691
                and list(row[3:5]) == expected[1:] and row[5] == 0,
                f"Year contract failed: {year}: {row}")
        yearly.append(dict(zip(("rows", "unique_keys", "grids", "eligible_rows",
                                "eligible_positives", "invalid_rows"), row), year=year))
        if year in (2024, 2025):
            period = "validation" if year == 2024 else "test"
            source = next(r["source"] for r in plan["copy_inputs"]
                          if r["destination"] ==
                          f"base/data/processed/predictions/{period}_predictions.parquet")
            require("probability" in pq.read_schema(ROOT / source).names,
                    "Baseline must contain original probability column")
            con.read_parquet(str(ROOT / source)).create_view("baseline", replace=True)
            count, unique, invalid = con.execute("""
                SELECT count(*), count(DISTINCT (grid_id, target_date)),
                       count(*) FILTER (WHERE probability IS NULL OR NOT isfinite(probability)
                         OR probability < 0 OR probability > 1)
                FROM baseline
            """).fetchone()
            mismatches = con.execute("""
                SELECT count(*) FROM
                  (SELECT * FROM annual WHERE model_eligible_target) a
                FULL OUTER JOIN baseline b USING (grid_id, target_date)
                WHERE a.grid_id IS NULL OR b.grid_id IS NULL
                  OR a.hotspot_detected_next_day IS DISTINCT FROM b.hotspot_detected_next_day
                  OR a.feature_date IS DISTINCT FROM b.feature_date
            """).fetchone()[0]
            require(count == unique == row[3] and invalid == mismatches == 0,
                    f"Baseline key/label/probability mismatch: {period}")
            baseline.append({"period": period, "rows": count, "key_label_mismatches": mismatches,
                             "invalid_probabilities": invalid, "column": "probability"})
    result = {"plan_id": plan["plan_id"], "plan_sha256": digest(plan_path),
              "attempt_id": attempt['attempt_id'] if attempt else None,
              "status": "INPUT_PREFLIGHT_PASS", "training_executed": False,
              "training_dependencies_installed_by_this_script": False,
              "checked_sha256_files": len(records), "feature_count": len(features),
              "years": yearly, "released_baseline": baseline,
              "source_mutations": 0, "staging_executed": args.stage,
              "duckdb": duckdb.__version__, "cpu_affinity_count": 2,
              "duckdb_memory_limit": "1GB"}
    if args.stage:
        workspace.mkdir(parents=True, exist_ok=False)
        staged = []
        for record in plan["copy_inputs"]:
            destination = workspace / record["destination"]
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / record["source"], destination)
            require(digest(destination) == record["sha256"], f"Copy mismatch: {destination}")
            destination.chmod(0o444)
            staged.append({"path": str(destination.relative_to(ROOT)),
                           "sha256": record["sha256"], "kind": "immutable_copy"})
        annual_dir = workspace / "base/challenger_parquet"
        annual_dir.mkdir(parents=True)
        for year in range(2021, 2026):
            paths = [str(ROOT / r["source"]) for r in plan["model_ready_partitions"]
                     if r["year"] == year]
            destination = annual_dir / f"modeling_{year}.parquet"
            con.read_parquet(paths).order("grid_id, feature_date").write_parquet(
                str(destination), compression="zstd", row_group_size=250000)
            require(pq.ParquetFile(destination).metadata.num_rows ==
                    next(r["rows"] for r in yearly if r["year"] == year),
                    f"Staged annual rows differ: {year}")
            destination.chmod(0o444)
            staged.append({"path": str(destination.relative_to(ROOT)),
                           "sha256": digest(destination), "kind": "sorted_annual_derivative"})
        (workspace / "staging_manifest.json").write_text(json.dumps(staged, indent=2) + "\n")
        result["staging_manifest_sha256"] = digest(workspace / "staging_manifest.json")
    result["elapsed_seconds"] = time.monotonic() - started
    report = ROOT / args.report
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
