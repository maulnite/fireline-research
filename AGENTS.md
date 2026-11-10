# FIRELINE Research — agent instructions

Owner: Orie. Komunikasi utama bahasa Indonesia. Baca `docs/project-overview.md`, `docs/methodology.md`, `docs/data-lineage.md`, dan `docs/decisions.md` sebelum mengubah kode.

- Phase 0 tetap immutable sebagai audit. Owner telah mengizinkan R0-B stored-model prediction replay: loading model, prediksi dan evaluasi saja, CPU bounded. Tidak training, tuning, calibration refit, optimasi, atau GPU jobs.
- Legacy immutable. Pertahankan nama checkpoint asli dalam provenance; jangan menamai eksperimen baru v3/v4/v5.
- Setiap eksperimen punya ID unik, parameter immutable, seed, input/checksum, environment, command, split, metrics, dan artifact paths. Jangan menjalankan eksperimen saat fase belum disetujui.
- Tidak boleh memakai future data. Split berdasarkan target_date bila relevan; audit issue time, weather publication/lead, lag/rolling, neighbors, climatology, dan observability label.
- 2025 adalah benchmark development historis yang telah dilihat berulang; bukan untouched test baru. Satellite-observed anomaly bukan verified fire. Missing observation bukan observed negative.
- Prioritaskan Recall@Top-K per hari dengan alert budget tetap, subgroup dan transfer, bersama PR-AUC/calibration. Pisahkan active-response dan predictive/preventive channels.
- Minta review sebelum costly training, dataset mutation, atau default-branch merge. Jangan merge PR otomatis.
- Repository harus private sampai owner mengulas hak redistribusi, lisensi pihak ketiga, kontribusi tim, dan sensitivitas. Jangan menambahkan open-source license sendiri.
- Gunakan `gh-orie` untuk semua operasi GitHub, akun `maulnite`; jangan gunakan `gh` default. Jangan tampilkan credentials.
- Jangan commit data, weights, ZIP/Parquet/CSV besar, private exports, bootstrap asli, raw logs, atau .env. Gunakan checksum manifests dan source IDs. Review `git status --short` dan ukuran prospective files sebelum staging eksplisit.
- Bukti dari script/config/run metadata/stored metrics mengungguli PM narrative untuk apa yang benar-benar dijalankan. Tulis confirmed/suspected/not tested dan P0/P1/P2; jangan membuat pass/fail tanpa akses.
- Jangan mengubah pekerjaan/proses pengguna lain. Gunakan CPU/RAM/storage bersama secara terbatas. Periksa environment/dependencies; jangan mengganti paket bersama tanpa persetujuan.

## R0-B execution protocol (completed and accepted)

User authorization: stored-model inference replay only (2026-11-10). Read all five `reports/phase0/` reports and `reports/r0b/replay_report.md` before changes. Use `configs/r0b/replay.json` as the immutable run contract, with model/input hashes and pinned isolated environment. Never execute an archived trainer/main, calibration fitting, or parameter search. Original helper functions may be loaded selectively by AST.

Stage independent read-only copies under `.local/r0b/staged/`; keep outputs/logs private under `.local/r0b/outputs/` and `logs/`. Fixture must pass keyed comparison and frozen tolerance before full 2025 replay. Preserve the 23-feature temporal contract and historical float32 blending; spatial 21-feature model is outside scope. Runtime affinity is two CPUs, RSS watchdog 8 GiB; address-space cap 32 GiB accommodates native mappings and is not a RAM reservation.

R0-B PR is stacked on the still-unmerged Phase 0 branch; do not merge either PR automatically. Stop after replay for owner/advisor review. No permission for historical retraining or new experiments.

## Active phase: R0-C planning only

Owner accepted R0-B technical reproduction and requested stricter PASS predicates, unchanged-evidence verification, sequential merge preparation for PR #1/#2, and an R0-C execution plan. See `reports/r0b/pass_gate_hardening.json`, `reports/review/sequential_merge.md`, and `reports/r0c/execution_plan.md`. PRs remain open; preparation is not merge authorization. Preserve original commits using merge commits when later authorized; retarget PR #2 to main only after PR #1 actually merges.

Read the R0-C plan and `configs/r0c/plan.json` before further work. R0-C is **PLANNED_NOT_EXECUTED**. Read-only input preflight is permitted; isolated training dependency install, annual staging, all fitting and the legacy 12-trial search remain deferred to reviewed execution. Proposed runtime/version contract and compute/tolerances require review. Do not execute archived trainers, `.fit()`, optimization, or calibration refitting now. The verified processed-input 81-feature scope differs from raw-data reconstruction; keep historical limitations and temporal/spatial contracts explicit.
