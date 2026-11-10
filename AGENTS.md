# FIRELINE Research — agent instructions

Owner: Orie. Komunikasi utama bahasa Indonesia. Baca `docs/project-overview.md`, `docs/methodology.md`, `docs/data-lineage.md`, dan `docs/decisions.md` sebelum mengubah kode.

- Phase 0 hanya audit read-only dan dokumentasi; tidak training, tuning, optimasi, atau GPU jobs.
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
