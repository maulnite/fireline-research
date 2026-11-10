# Methodology and evaluation contract

Tanggal: 2026-11-10. Ini kebijakan riset; verifikasi implementasi legacy dicatat di laporan Phase 0.

1. Satu prediksi memakai data yang tersedia pada issue time. Catat timezone, latency provider, weather source/vintage/lead, dan observability label.
2. Verifikasi target_date = feature_date + 1 hari dan pemisahan train/validation/benchmark berdasarkan target date, termasuk 31 Desember → 1 Januari.
3. Hari tanpa pengamatan satelit bukan observed negative. Jangan mengasumsikan nol deteksi berarti coverage tersedia.
4. Lag/rolling/neighbor/climatology tidak boleh memasukkan masa depan, target, atau informasi held-out yang tidak tersedia saat serving. Bedakan temporal overlap dan spatial transfer.
5. 2024 dapat berperan dalam early stopping/recalibration/threshold; audit reuse. 2025 telah dilihat berulang dalam pengembangan historis dan dibekukan sebagai development benchmark, bukan test independen untuk seleksi baru.
6. Tujuan mendatang: Recall@Top-K per hari pada budget tetap, precision@K, subgroup tanpa local/neighbor history, PR-AUC, ROC-AUC, calibration, temporal dan spatial transfer. Tetapkan tie handling, hari observasi, K, dan uncertainty sebelum eksperimen.
7. Prediction-only recomputation memakai stored models/predictions lebih dahulu; training reproduction hanya setelah review, dependency contract, input checksums, commands, dan resource budget disepakati.
8. Development mendatang memakai rolling/OOF yang mencegah reuse selection; holdout yang benar-benar independen harus ditetapkan sebelum optimasi. GPU availability tidak menentukan arsitektur.

Semua metrics historis pada registry adalah archival claims sampai diverifikasi; jangan mengklaim reproduksi hanya dari pembacaan laporan.
