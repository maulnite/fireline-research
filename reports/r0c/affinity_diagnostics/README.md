# R0-C affinity diagnosis dan staging verification

**RESOLVED_FOR_STAGING — stop untuk technical review.** Attempt baru **R0-C-20261110-02-STAGING** hanya menjalankan diagnosis, staging dan verifikasi; nol training, Optuna trials, atau model fits. Attempt gagal **R0-C-20261110-01** tetap BLOCKED_PRETRAINING beserta seluruh evidence aslinya, byte-for-byte.

Kode: commit `df899b0`. [Diagnostic summary](diagnostic_summary.json) mencatat kasus diagnostik, timestamps, code/log hashes, source references dan development failures; [attempt contract](../../../configs/r0c/staging_attempt_02.json) memisahkan ID/workspace dari plan asli. PR baru ditumpuk pada PR #4 yang masih terbuka; tidak ada PR yang di-merge dalam tugas ini.

## Root cause yang terverifikasi

Pada isolated Python3.12.12 / DuckDB1.4.3 yang sama, inherited main-thread affinity `[0,1]` tetap benar. Tetapi **`import duckdb` membuat default connection**, melalui SQL type initialization di package, lalu membentuk63 worker threads. Setelah import terdapat64 threads: main `[0,1]` dan workers dipin ke CPU0–62. Sebanyak61 worker berada di luar mask yang disetujui. Ini pelanggaran nyata, bukan sekadar thread hilang selama observasi.

Contoh [event terukur](import_original_order.json): PID1989264, TID1989267, expected `[0,1]`, observed `[2]`, UTC `2026-11-10T12:31:20.382979+00:00`; process start346029185 dan thread start346029203 identik sebelum/sesudah syscall. Event memuat executable, command line, process/thread comm dan monotonic timestamp. Semua61 escape dalam probe tersebut mempunyai identitas stabil. Ini ID dari reproduksi diagnostik baru; exact PID/TID attempt gagal pertama tidak bisa dipulihkan dari log lamanya.

Tracing observational terpisah memakai [C interposer](../../../scripts/r0c_affinity_trace.c) yang meneruskan affinity calls tanpa mengubah argumen/hasil. Backtrace menunjukkan `pthread_setaffinity_np` dari **`duckdb::TaskScheduler::RelaunchThreadsInternal(int)`**, kemudian database initialization dan `DefaultConnectionHolder::Get`. [Trace-case report](duckdb_call_trace.json) merekam PID/TID target dari guard; TID pada raw C trace adalah **caller**, bukan target pthread. Raw trace tetap lokal, path/hash dan jumlah63 calls dicatat pada diagnostic summary. Interposer tidak dipakai pada corrected probes, staging, atau verifikasi.

Probe `duckdb_only` menunjukkan NumPy/pandas/pyarrow/sklearn/XGBoost/LightGBM belum dimuat, dan mapping OpenBLAS/OpenMP tidak hadir. Probe NumPy saja menghasilkan dua threads yang tetap `[0,1]`. Jadi tidak ada bukti untuk menyalahkan OpenMP atau OpenBLAS pada escape ini. Urutan import hanyalah awal petunjuk; native caller trace dan stable identity memberi atribusi langsung ke scheduler DuckDB.

Implementasi release persis [DuckDB v1.4.3 task scheduler](https://github.com/duckdb/duckdb/blob/v1.4.3/src/parallel/task_scheduler.cpp) mengaktifkan AUTO pinning berdasarkan hardware concurrency >64 dan memakai nomor worker sebagai CPU index, bukan inherited affinity mask. [Config v1.4.3](https://github.com/duckdb/duckdb/blob/v1.4.3/src/main/config.cpp) menentukan default threads dari hardware/cgroup atau SLURM. Host ini mempunyai256 logical CPUs dan `cpu.max=6400000 100000` (64-CPU quota), konsisten dengan64-thread default pool yang teramati. Bukti ini berasal dari pinned source + actual binary trace; tidak mengasumsikan fix upstream lebih baru sudah tersedia di1.4.3.

## Koreksi terkecil yang dipilih

[Bounded bootstrap](../../../scripts/r0c_duckdb.py) memuat `_duckdb` terlebih dahulu (probe low-level import tidak membuat pool), membuat connection dengan **threads2, memory1GB, pin_threads=off**, memasangnya sebagai default, baru mengimpor package `duckdb`. Explicit staging connection memakai resource settings yang sama. Tidak memodifikasi installed package, dependency versions, model parameters, feature definitions, atau preprocessing. Bootstrap menolak package yang sudah terlanjur di-import dan versi selain1.4.3, agar tidak diam-diam berlaku pada runtime lain.

`pin_threads=off` membuat worker mewarisi OS affinity yang sudah dibatasi, bukan memperluasnya. Guard masih memeriksa setiap observed thread dan menghentikan stable escape; tidak melakukan repair/repinning setelah pelanggaran, tidak mengabaikan worker, dan tidak menambah limit. Corrected full-native probes lulus pada mask **`[0,1]` dan `[2,3]`**. Mask nonzero menguji bahwa solusi tidak bergantung pada penomoran CPU dari nol. Kedua probes mengimpor DuckDB, PyArrow, NumPy, pandas, sklearn, XGBoost, LightGBM, SHAP, Optuna dan melakukan tiny matrix/SQL/Arrow/C-API calls, tanpa estimator fitting atau model loading.

## Race monitor yang terpisah

Short initial probes juga mengungkap false `UNEXPECTED_SURVIVING_DESCENDANTS`: snapshot diambil saat child masih hidup; child selesai selama scan; `child.poll()` mereap child; guard lama kemudian memakai snapshot sebelum `poll()` untuk mengklaim child masih hidup. NumPy-only case memiliki nol affinity escape tetapi terkena false orphan ini. Pada DuckDB-only short case, child checkpoints menunjukkan escape, namun guard sempat melewatkan interval tersebut lalu melaporkan false orphan. Ini contoh keterbatasan sampling, bukan bukti affinity aman.

Koreksi monitor: **ambil snapshot baru setelah `poll()`** sebelum memutuskan ada surviving descendants. Detached orphan yang benar-benar hidup tetap dibunuh dan direap. Identitas proses/thread diverifikasi dengan start time sebelum/sesudah `sched_getaffinity`; vanished/reused tasks diberi classification tersendiri, bukan ditafsirkan sebagai stable escape. Descriptive comm/executable tetap dicatat; rename tidak dianggap PID reuse. Event identitas tidak stabil dipertahankan sebagai evidence, dan tugas yang masih hidup diperiksa kembali pada scan berikutnya.

Watchdog tetap sampled, bukan kernel quota. Pelanggaran singkat di antara scan dapat tidak terlihat; RSS menjumlahkan shared pages secara konservatif. Koreksi ini tidak mengklaim menghapus keterbatasan tersebut. Native startup escape yang tereproduksi stabil dihentikan oleh guard; corrected staging dan verifier menyelesaikan workload dengan nol affinity event.

## Tests dan diagnostic outcomes

**12 watchdog tests PASS**, termasuk inherited mask, aggregate RSS dengan grandchild, wall/scratch kill, main/worker escape dengan PID/TID detail, detached-orphan cleanup, deterministic stale-snapshot-after-reap, disappearing thread, reused PID snapshot, actual unconfigured DuckDB escape, dan corrected native DuckDB query. Actual unconfigured pinning regression membutuhkan large-host CPU layout yang sesuai; test ditandai conditional untuk mesin lain.

**7 comparison tests PASS**: batch boundaries berbeda, missing row, float32 single-bit change, signed zero, null mask, NaN/null equality, exact float64 preservation/downcast rejection, dan string representation normalization. [Final comparison-test guard](comparison_tests_final_resources.json) juga PASS. Python compile, C warnings/syntax check dan diff validation lulus.

| Kasus utama | Hasil | Implikasi |
|---|---|---|
| Original import order | FAIL,61 stable CPU escapes | Real violation dengan exact identities |
| Native call trace | FAIL,61 stable CPU escapes | Calls berasal dari DuckDB TaskScheduler |
| Low-level `_duckdb` import | PASS | Default package initialization dapat dikonfigurasi lebih dahulu |
| Configured low-level + package | PASS | Default threads2 / pinning off terkonfirmasi |
| Corrected all-native `[0,1]` | PASS,3,30s | Tidak ada affinity escape |
| Corrected all-native `[2,3]` | PASS,3,55s | Tidak bergantung pada CPU0 |
| Corrected guarded staging | PASS,67,79s | Nol affinity event |
| Exhaustive guarded verification | PASS,40,92s termasuk guard | Nol affinity event |

Seluruh hasil awal tetap tercatat. Dua kesalahan pada diagnostic/verification harness diperbaiki secara terbuka: temporary connection pada native probe ditutup sebelum relation fetch (diperbaiki dengan context-managed connection); verifier pertama salah mengasumsikan semua source columns float32. Keduanya bukan scientific-result mismatch, tidak memicu model rerun, dan tidak diatasi dengan perubahan data/toleransi. Source2021 memang81float32; source2022–2025 masing-masing62float64+19float32. Verifier sekarang menuntut dtype persis sama dengan sumber. Original trainer yang belum dijalankan melakukan cast kefloat32 setelah loading; itu tidak berarti Parquet sumber semuanya float32.

## Staging yang sudah terverifikasi

Workspace baru `.local/r0c/runs/R0-C-20261110-02-STAGING/` berisi14 independent read-only source copies dan5 sorted annual derivatives, seluruhnya mode0444. [19-file manifest](staged_file_manifest.json) mencatat paths, bytes dan SHA-256. Original plan/lock tetap identik; tidak ada workspace attempt pertama yang dibuat ulang atau ditimpa.

[Staging preflight](staging_02_preflight.json) memverifikasi39 original input/script/reference hashes, schemas, keys/masks/labels, horizon satu hari dan baseline **`probability`** alignment. [Exhaustive verifier](../../../scripts/r0c_verify_staging.py) membaca semua89 kolom untuk setiap baris, membandingkan source yang diurutkan `grid_id,feature_date` dengan urutan fisik staged Parquet, menggunakan bounded Arrow batches dengan alignment independen dari row groups. Semua81 fitur dipilih dalam urutan manifest asli; physical column order dan source dtypes dipertahankan. Float valid dibandingkan payload bit persis (termasuk signed zero); null masks dibandingkan terpisah. Hanya metadata string/large_string representation dinormalisasi untuk logical equality; tidak ada feature value transform.

| Target year | Rows | Eligible | Positif eligible | Value/null/target mismatches |
|---|---:|---:|---:|---:|
| 2021 | 1.712.215 | 1.712.215 | 7.833 | 0 |
| 2022 | 1.712.215 | 1.712.215 | 7.498 | 0 |
| 2023 | 1.712.215 | 1.688.760 | 28.717 | 0 |
| 2024 | 1.716.906 | 1.707.524 | 15.393 | 0 |
| 2025 | 1.712.215 | 1.712.215 | 12.492 | 0 |

Total **8.565.766 rows / 762.353.174 cells** (termasuk693.827.046 feature cells). [Machine-readable verification](staging_02_verification.json) memuat semua checks, annual SHA-256, feature order dan dtype counts. Semua staged hashes dicek sebelum/sesudah exhaustive scan. Canonical datasets dan kedua stored models juga cocok checksum aslinya; tidak ada model yang dimuat atau dieksekusi. Failed-attempt reports tetap byte-identical terhadap commit43fbed2.

| Tahap | Wall termasuk guard | Peak sampled aggregate RSS | Peak conservative scratch |
|---|---:|---:|---:|
| Staging | 67,794s | 1,758GiB | 3,976GiB |
| Verification | 40,923s | 1,666GiB | 3,966GiB |

Keduanya memakai **2 CPU / 8GiB aggregate RSS / 1.800s per step / 40GiB scratch / 0GPU**, lebih ketat dari cap training yang pernah disetujui. Guard headers mencatat limits dan nol affinity events. Scratch accounting konservatif dapat menghitung hardlinked package/cache file lebih dari sekali. Tidak ada limit yang dinaikkan.

## Reproduction commands

Jalankan dari repo root memakai isolated environment yang sudah di-hash-lock. Evidence paths dan attempt/workspace bersifat create-only; gunakan ID dan report paths baru yang direview untuk pengulangan. Perintah berikut mendokumentasikan run yang sudah dilakukan, bukan instruksi untuk menimpa artifacts atau meluncurkan training.

```bash
.local/r0c/venv/bin/python tests/test_r0c_resource_guard.py
.local/r0c/venv/bin/python scripts/r0c_resource_guard.py \
  --cpus 2 --rss-bytes 8589934592 --wall-seconds 60 --sample-seconds 0.02 \
  --scratch-root .local/r0c --report REPORT.json --samples PRIVATE_SAMPLES.jsonl \
  -- .local/r0c/venv/bin/python scripts/r0c_affinity_probe.py --bootstrap \
  duckdb pyarrow numpy pandas sklearn xgboost lightgbm shap optuna --native-calls
```

Exact stage/verification commands dan filenames ada pada resource JSON; urutannya:

```bash
CUDA_VISIBLE_DEVICES='' .local/r0c/venv/bin/python scripts/r0c_resource_guard.py \
  --cpus 2 --rss-bytes 8589934592 --wall-seconds 1800 --scratch-root .local/r0c \
  --report reports/r0c/affinity_diagnostics/staging_02_resources.json \
  --samples .local/r0c/affinity_diagnostics/staging_02_resources_samples.jsonl \
  -- .local/r0c/venv/bin/python scripts/r0c_prepare_inputs.py \
  --attempt configs/r0c/staging_attempt_02.json --stage \
  --report reports/r0c/affinity_diagnostics/staging_02_preflight.json

CUDA_VISIBLE_DEVICES='' .local/r0c/venv/bin/python scripts/r0c_resource_guard.py \
  --cpus 2 --rss-bytes 8589934592 --wall-seconds 1800 --scratch-root .local/r0c \
  --report reports/r0c/affinity_diagnostics/verification_02_final_resources.json \
  --samples .local/r0c/affinity_diagnostics/verification_02_final_samples.jsonl \
  -- .local/r0c/venv/bin/python scripts/r0c_verify_staging.py \
  --attempt configs/r0c/staging_attempt_02.json \
  --report reports/r0c/affinity_diagnostics/staging_02_verification.json
```

Optional native tracing membutuhkan `gcc`; compile command ada di source interposer. Gunakan `LD_PRELOAD` hanya pada isolated diagnostic child, dengan `R0C_AFFINITY_TRACE` mengarah ke ignored local log; guard tetap aktif. Jangan memakai observer itu untuk staging atau model execution. Seluruh raw logs, native trace, binaries, data dan environment tetap di luar Git.

**Stop untuk technical review.** Resource blocker untuk staging terselesaikan dan data staging terverifikasi. Ini tidak menghasilkan historical training results atau izin menjalankan fitting pada tugas diagnostik ini. Belum ada READY_TO_TRAIN execution freeze untuk pipeline historis;2025 tetap reused development benchmark, temporal/spatial contracts dan seluruh keterbatasan metodologis plan tetap berlaku. Tidak ada B0/new modeling.
