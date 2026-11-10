#!/usr/bin/env python3
"""Cross-check archived targets, processed detections, and stored prediction metrics.
No model deserialization, inference, fit, tuning, or legacy code execution.
"""
import csv
import hashlib
import io
import json
from pathlib import Path
import duckdb
import pyarrow.parquet as pq
BASE=Path('.local/phase0'); OUT=Path('legacy/manifests')
con=duckdb.connect();con.execute('SET threads=2');con.execute("SET memory_limit='2GB'")
con.execute("SET temp_directory='.local/phase0/duckdb_temp'")
def records(cur):return [dict(zip([d[0] for d in cur.description],r)) for r in cur.fetchall()]
def query(sql):return records(con.execute(sql))
def quote(p):return "'"+str(p).replace("'","''")+"'"
def dump(name,obj):(OUT/name).write_text(json.dumps(obj,indent=2,default=str)+'\n')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
root=BASE/'sources/FIRELINE_Explainable_Modeling_250Grids_v1'
targetroot=root/'data/processed/fireline_target_v1'
firms=targetroot/'firms_noaa20_kalimantan_2018_2025.parquet'
con.execute(f'CREATE VIEW firms AS SELECT * FROM read_parquet({quote(firms)})')
firms_checks=query('''SELECT count(*) AS n_rows,min(acq_date) date_min,max(acq_date) date_max,
 count(*) FILTER(WHERE is_primary_detection IS DISTINCT FROM (type=0 AND confidence IN ('n','h'))) flag_mismatch,
 count(*) FILTER(WHERE is_primary_detection) primary_detections FROM firms''')[0]
con.execute('''CREATE VIEW positive AS SELECT grid_id, acq_date AS target_date,count(*) detections
 FROM firms WHERE type=0 AND confidence IN ('n','h') GROUP BY 1,2''')
cat=json.loads((BASE/'logs/fetch_dataset_catalog.json').read_text())['structuredContent']['content']
catalog={r['path']:r for r in csv.DictReader(io.StringIO(cat))}
# Canonical domain and bounded standalone raw-export lineage; no label replacement.
grid=BASE/'raw_selected/kalimantan_grid_0p1deg.csv'
raw=BASE/'raw_selected/fireline_hotspot_kalimantan_viirs_noaa20_2024_2026.csv'
con.execute(f'CREATE VIEW canonical_grid AS SELECT * FROM read_csv_auto({quote(grid)})')
con.execute(f'CREATE VIEW domain_2021 AS SELECT DISTINCT grid_id FROM read_parquet({quote(BASE/"model_partitions/2021/*.parquet")})')
grid_check=query('SELECT count(*) AS n_rows,count(DISTINCT grid_id) unique_grids FROM canonical_grid')[0]
grid_check.update(sha256=sha(grid),catalog_sha256_match=sha(grid)==catalog['00_reference/kalimantan_grid_0p1deg.csv']['sha256'])
grid_check['domain_symmetric_difference']=query('SELECT count(*) n FROM canonical_grid g FULL OUTER JOIN domain_2021 m USING(grid_id) WHERE g.grid_id IS NULL OR m.grid_id IS NULL')[0]['n']
con.execute(f'CREATE VIEW standalone_raw AS SELECT * FROM read_csv_auto({quote(raw)})')
raw_check=query('SELECT count(*) AS n_rows,min(acq_date) date_min,max(acq_date) date_max FROM standalone_raw')[0]
raw_check.update(sha256=sha(raw),scope='Bounded lineage check only; not replacement targets')
raw_check['dec31_2025_detections_inside_any_canonical_cell']=query("SELECT count(*) AS n FROM standalone_raw r WHERE acq_date=DATE '2025-12-31' AND EXISTS (SELECT 1 FROM canonical_grid g WHERE r.longitude>=g.lon_min AND r.longitude<g.lon_max AND r.latitude>=g.lat_min AND r.latitude<g.lat_max)")[0]['n']
dump('grid_and_raw_lineage_checks.json',dict(grid=grid_check,standalone_raw=raw_check))
targets=[]
for year in range(2021,2026):
 p=next(targetroot.glob(f'grid_day_target/*/target_year={year}/part-000.parquet'))
 con.execute(f'CREATE OR REPLACE VIEW target AS SELECT * FROM read_parquet({quote(p)},hive_partitioning=false)')
 con.execute(f'CREATE OR REPLACE VIEW model AS SELECT * FROM read_parquet({quote(BASE / "model_partitions" / str(year) / "*.parquet")},union_by_name=true)')
 t=query('''SELECT count(*) AS n_rows,count(*)-count(DISTINCT (grid_id,feature_date)) duplicate_keys,
 count(*) FILTER(WHERE target_date != feature_date+INTERVAL 1 DAY) misalignment,
 count(*) FILTER(WHERE NOT model_eligible_target AND hotspot_detected_next_day IS NOT NULL) ineligible_nonnull_label,
 count(*) FILTER(WHERE model_eligible_target AND hotspot_detected_next_day IS NULL) eligible_null_label,
 count(*) FILTER(WHERE model_eligible_target AND hotspot_detected_next_day=1) positives,
 count(*) FILTER(WHERE model_eligible_target IS DISTINCT FROM (observation_status_target_day='available')) mask_status_mismatch
 FROM target''')[0]
 t.update(year=year,sha256=sha(p),catalog_sha256_match=sha(p)==catalog[f'01_targets/target_{year}.parquet']['sha256'])
 t['observation_status']=query('SELECT observation_status_target_day,count(*) AS n_rows,count(DISTINCT target_date) dates FROM target GROUP BY 1')
 t['unavailable_dates']=query('SELECT DISTINCT target_date FROM target WHERE NOT model_eligible_target ORDER BY 1')
 t['model_join']=query('''SELECT count(*) AS joined_rows,
 count(*) FILTER(WHERE m.model_eligible_target IS DISTINCT FROM t.model_eligible_target) mask_mismatch,
 count(*) FILTER(WHERE m.model_eligible_target AND m.hotspot_detected_next_day IS DISTINCT FROM t.hotspot_detected_next_day) eligible_label_mismatch,
 count(*) FILTER(WHERE m.hotspot_detected_next_day IS DISTINCT FROM coalesce(t.hotspot_detected_next_day,0)) placeholder_mismatch
 FROM model m FULL OUTER JOIN target t USING (grid_id,feature_date)''')[0]
 t['firms_join']=query('''SELECT count(*) AS n_rows,
 count(*) FILTER(WHERE t.model_eligible_target AND t.hotspot_detected_next_day IS DISTINCT FROM cast(coalesce(p.detections,0)>0 AS TINYINT)) mismatch,
 count(*) FILTER(WHERE NOT t.model_eligible_target AND coalesce(p.detections,0)>0) positive_on_unavailable
 FROM target t LEFT JOIN positive p USING (grid_id,target_date)''')[0]
 targets.append(t)
dump('target_crosschecks.json',dict(firms=dict(path=str(firms),sha256=sha(firms),catalog_sha256_match=sha(firms)==catalog['01_targets/firms_noaa20_kalimantan_2018_2025.parquet']['sha256'],checks=firms_checks),targets=targets))

# Score-tie-aware AP and ROC-AUC. AP uses grouped thresholds, not trapezoidal PR area.
champ=BASE/'sources/FIRELINE_ContextRecalibration_v4_SpatialVerified_Champion/FIRELINE_ContextRecalibration_v4_SpatialVerified_Champion'
pred=champ/'predictions/test_context_recalibrated_predictions.parquet'
con.execute(f'CREATE VIEW predictions AS SELECT * FROM read_parquet({quote(pred)})')
metrics=[]
for score in ['optimized_v3_raw_score','context_recalibrated_score']:
 con.execute(f'''CREATE OR REPLACE VIEW scores AS SELECT cast({score} AS DOUBLE) p,
 cast(hotspot_detected_next_day AS INTEGER) y,grid_id,target_date,
 context_recalibrated_alert FROM predictions''')
 m=query('''SELECT count(*) AS n_rows,sum(y) positives,avg(y) prevalence,
 count(*)-count(DISTINCT (grid_id,target_date)) duplicate_keys,
 count(*) FILTER(WHERE p IS NULL OR NOT isfinite(p) OR p<0 OR p>1) invalid_scores,
 avg((p-y)*(p-y)) brier FROM scores''')[0]
 m.update(score=score,file=str(pred),sha256=sha(pred))
 m.update(query('''WITH grouped AS (SELECT p,sum(y) pos,count(*)-sum(y) neg,count(*) n FROM scores GROUP BY p),
 ranks AS (SELECT *,sum(pos) OVER(ORDER BY p DESC) cum_pos,sum(n) OVER(ORDER BY p DESC) cum_n,
 sum(neg) OVER(ORDER BY p ASC ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) neg_below FROM grouped)
 SELECT sum(pos*cum_pos/cum_n)/sum(pos) average_precision,
 sum(pos*(coalesce(neg_below,0)+0.5*neg))/(sum(pos)*sum(neg)) roc_auc FROM ranks''')[0])
 if score=='context_recalibrated_score':
  m['stored_alert_metrics']=query('''SELECT sum(context_recalibrated_alert) alerts,
 sum(y*context_recalibrated_alert) tp,
 sum((1-y)*context_recalibrated_alert) fp,
 sum(y*(1-context_recalibrated_alert)) fn,
 sum(y*context_recalibrated_alert)*1.0/sum(context_recalibrated_alert) AS "precision",
 sum(y*context_recalibrated_alert)*1.0/sum(y) recall FROM scores''')[0]
  m['top5_deterministic']=query('''WITH ranked AS (SELECT *,row_number() OVER(PARTITION BY target_date ORDER BY p DESC,grid_id) rank,
 count(*) OVER(PARTITION BY target_date) daily_n FROM scores)
 SELECT count(*) AS alerts,sum(y) captured,sum(y)*1.0/(SELECT sum(y) FROM scores) recall
 FROM ranked WHERE rank<=ceil(daily_n*0.05)''')[0]
 metrics.append(m)
dump('stored_prediction_metrics.json',metrics)

# Exact schemas / dtype changes, individual notebook SHA and stored-error checks.
schemas={}
for p in sorted((BASE/'model_partitions').rglob('*.parquet')):
 schemas[str(p.relative_to(BASE/'model_partitions'))]=[(f.name,str(f.type)) for f in pq.ParquetFile(p).schema_arrow]
dump('partition_schemas.json',schemas)
original=json.loads((BASE/'logs/fetch_original_manifest.json').read_text())['structuredContent']['content']
expected={r['file_name']:r for r in csv.DictReader(io.StringIO(original))}
early=[]
for p in sorted([*(BASE/'early').iterdir(),*(BASE/'original_docs').iterdir()]):
 name=p.name.removesuffix('.bin')
 if name not in expected:continue
 r=dict(file=name,local_path=str(p),sha256=sha(p),original_sha256_match=sha(p)==expected[name]['sha256'])
 if name.endswith('.ipynb'):
  nb=json.loads(p.read_text());r.update(cells=len(nb['cells']),stored_errors=sum(o.get('output_type')=='error' for c in nb['cells'] for o in c.get('outputs',[])))
 early.append(r)
dump('early_artifact_verification.json',early)
print(json.dumps(dict(targets=targets,metrics=metrics,early=early),indent=2,default=str))
