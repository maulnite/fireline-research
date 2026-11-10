#!/usr/bin/env python3
"""Read legacy evidence; never import or execute legacy model/training code.

Requires the private local downloads and connector logs documented in reports.
Outputs authored aggregate evidence only. DuckDB limited to two threads / 2 GiB.
"""
from __future__ import annotations
import csv
import hashlib
import io
import json
from pathlib import Path
import zipfile
import re
import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

BASE=Path('.local/phase0')
OUT=Path('legacy/manifests')
OUT.mkdir(parents=True,exist_ok=True)
def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
 return h.hexdigest()
def dump(name,obj):
 (OUT/name).write_text(json.dumps(obj,indent=2,default=str)+'\n')
def fetch_content(key):
 return json.loads((BASE/'logs'/f'fetch_{key}.json').read_text())['structuredContent']['content']
def rows_dict(cur):
 return [dict(zip([d[0] for d in cur.description],r)) for r in cur.fetchall()]

original={r['file_name']:r for r in csv.DictReader(io.StringIO(fetch_content('original_manifest')))}
archives=[]; members=[]; checks=[]
for p in sorted((BASE/'archive').glob('*.zip')):
 with zipfile.ZipFile(p) as z:
  bad=z.testzip(); names=z.namelist(); h=sha(p)
  files=[n for n in names if not n.endswith('/')]
  e=original.get(p.name)
  archives.append(dict(name=p.name,size_bytes=p.stat().st_size,sha256=h,zip_entries=len(names),zip_file_members=len(files),zip_integrity='PASS' if bad is None else 'FAIL',original_sha256_match=h==e['sha256'] if e else None,original_file_count_match=len(files)==int(e['zip_file_members']) if e else None))
  # Archive-specific paths prevent collisions between root-level legacy releases.
  for info in z.infolist():
   if info.is_dir(): continue
   target=(BASE/'sources'/p.stem/info.filename).resolve()
   safe=(BASE/'sources'/p.stem).resolve()
   if safe not in target.parents: raise ValueError('unsafe ZIP member')
   target.parent.mkdir(parents=True,exist_ok=True)
   target.write_bytes(z.read(info))
   members.append(dict(archive=p.name,member=info.filename,size_bytes=info.file_size,sha256=sha(target)))
   if info.filename.endswith('.parquet'):
    try:
     pf=pq.ParquetFile(target)
     # Read all pages, not just a footer check; one file/batch at a time.
     n=sum(batch.num_rows for batch in pf.iter_batches(batch_size=65536))
     checks.append(dict(archive=p.name,member=info.filename,status='readable',rows=n,columns=len(pf.schema_arrow)))
    except Exception as exc:
     checks.append(dict(archive=p.name,member=info.filename,status='unreadable',error=str(exc)))
dump('archive_verification.json',archives)
dump('archive_members.json',members)
dump('embedded_parquet_checks.json',checks)

# Verify archive-internal manifests without changing any archived member.
internal=[]
for manifest_file in (BASE/'sources').rglob('*'):
 if manifest_file.name not in ['SHA256SUMS.txt','CHECKSUMS.sha256']: continue
 for line in manifest_file.read_text().splitlines():
  match=re.match(r'^([0-9a-f]{64})\s+\*?(.+)$',line)
  if not match: continue
  expected_hash,name=match.groups(); member=manifest_file.parent/name
  status='match' if member.is_file() and sha(member)==expected_hash else 'missing' if not member.exists() else 'mismatch'
  internal.append(dict(manifest=str(manifest_file.relative_to(BASE/'sources')),member=name,status=status))
dump('internal_checksum_verification.json',internal)


expected=list(csv.DictReader(io.StringIO(fetch_content('partition_manifest'))))
con=duckdb.connect()
con.execute("SET threads=2")
con.execute("SET memory_limit='2GB'")
con.execute("SET temp_directory='.local/phase0/duckdb_temp'")
partitions=[]; schemas={}; grid_by_year={}; features=None
manifest=BASE/'sources/FIRELINE_Full_Domain_4691_Optimized_v3/FIRELINE_Full_Domain_4691_Optimized_v3/reports/feature_manifest.json'
# The release manifest contains the actual 81-model-feature contract.
features=json.loads(manifest.read_text())['features']
for e in expected:
 p=BASE/'model_partitions'/e['file']
 pf=pq.ParquetFile(p); schema=[(f.name,str(f.type)) for f in pf.schema_arrow]
 schemas[e['file']]=schema
 # DuckDB CREATE VIEW cannot use prepared parameters; paths are locally generated.
 safe_path=str(p).replace("'","''")
 con.execute(f"CREATE OR REPLACE VIEW panel AS SELECT * FROM read_parquet('{safe_path}')")
 metrics=rows_dict(con.execute('''SELECT count(*) AS "rows", count(DISTINCT grid_id) grids,
 count(DISTINCT feature_date) dates, min(feature_date) feature_min, max(feature_date) feature_max,
 min(target_date) target_min, max(target_date) target_max,
 count(*)-count(DISTINCT (grid_id,feature_date)) duplicate_keys,
 count(*) FILTER(WHERE grid_id IS NULL OR feature_date IS NULL) null_keys,
 count(*) FILTER(WHERE target_date != feature_date + INTERVAL 1 DAY) misaligned_target,
 count(*) FILTER(WHERE year(target_date) != target_year) wrong_target_year,
 count(*) FILTER(WHERE model_eligible_target) eligible_rows,
 count(*) FILTER(WHERE model_eligible_target AND hotspot_detected_next_day=1) eligible_positives,
 count(*) FILTER(WHERE NOT model_eligible_target) ineligible_rows,
 count(*) FILTER(WHERE hotspot_detected_next_day IS NULL) null_labels,
 count(*) FILTER(WHERE hotspot_detected_next_day NOT IN (0,1)) invalid_labels,
 count(*) FILTER(WHERE weather_available=0) weather_unavailable,
 count(*) FILTER(WHERE soil_moisture_missing=1) soil_missing,
 count(*) FILTER(WHERE feature_day_observation_available=0) feature_observation_unavailable,
 count(*) FILTER(WHERE month(feature_date)=12 AND day(feature_date)=31) dec31_feature_rows
 FROM panel'''))[0]
 observed_hash=sha(p)
 metrics.update(file=e['file'],sha256=observed_hash,bytes=p.stat().st_size,row_groups=pf.num_row_groups,
 checksum_match=observed_hash==e['sha256'],rows_match=metrics['rows']==int(e['rows']),grids_match=metrics['grids']==int(e['grids']),
 eligible_prevalence=metrics['eligible_positives']/metrics['eligible_rows'],
 feature_contract_missing=[f for f in features if f not in pf.schema_arrow.names])
 metrics['splits']=rows_dict(con.execute('SELECT split, target_year, count(*) AS "rows" FROM panel GROUP BY ALL ORDER BY 1,2'))
 metrics['province']=rows_dict(con.execute('SELECT province_primary, count(*) AS "rows" FROM panel GROUP BY ALL'))
 metrics['daily_coverage']=rows_dict(con.execute('SELECT min(grids) min_grids,max(grids) max_grids,count(*) AS "days" FROM (SELECT feature_date,count(DISTINCT grid_id) grids FROM panel GROUP BY 1)'))[0]
 ids={r[0] for r in con.execute('SELECT DISTINCT grid_id FROM panel').fetchall()}
 year=e['year']; used=grid_by_year.setdefault(year,set())
 metrics['grid_overlap_prior_partition_same_year']=len(ids & used); used.update(ids)
 nulls={}
 for batch in pf.iter_batches(batch_size=65536):
  for name, col in zip(batch.schema.names,batch.columns):
   nulls[name]=nulls.get(name,0)+col.null_count
 metrics['null_counts']=nulls
 metrics['coverage_masks']=rows_dict(con.execute('SELECT model_eligible_target, weather_available, soil_moisture_missing, feature_day_observation_available, worldcover_coverage_available, count(*) AS "rows" FROM panel GROUP BY ALL ORDER BY ALL'))
 partitions.append(metrics)
 print('AUDITED',e['file'],metrics['rows'],metrics['eligible_positives'],flush=True)
base_schema=list(schemas.values())[0]
summary=dict(partitions=len(partitions),total_rows=sum(p['rows'] for p in partitions),total_bytes=sum(p['bytes'] for p in partitions),
 all_checksums_match=all(p['checksum_match'] for p in partitions),schemas_identical=all(s==base_schema for s in schemas.values()),
 columns=base_schema,model_features=features,grids_per_year={k:len(v) for k,v in grid_by_year.items()},
 same_grid_domain_each_year=all(v==next(iter(grid_by_year.values())) for v in grid_by_year.values()),
 duplicate_keys_total=sum(p['duplicate_keys'] for p in partitions),misaligned_targets=sum(p['misaligned_target'] for p in partitions))
dump('partition_audit.json',dict(summary=summary,partitions=partitions))
# Footer and all-page checks above apply to archive predictions too; no model is loaded.
print(json.dumps(summary,default=str),flush=True)
