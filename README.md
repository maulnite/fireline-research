# FIRELINE Research

Proyek riset ML spatiotemporal milik Orie untuk ranking risiko anomali termal t+1 di Kalimantan. Repository **private**, tanpa lisensi terbuka yang ditetapkan. Fase awal: inisialisasi dan audit Phase 0, tanpa training, tuning, atau GPU jobs.

Unit historis: 4.691 grid 0,1° × feature date. Label adalah deteksi satelit VIIRS NOAA-20 eligible di grid yang sama pada hari berikutnya; bukan kebakaran terkonfirmasi atau instruksi dispatch.

Mulai dari [project overview](docs/project-overview.md), [methodology](docs/methodology.md), [data lineage](docs/data-lineage.md), dan [decisions](docs/decisions.md). Lihat [legacy experiment registry](docs/legacy-experiment-registry.md), [roadmap](docs/research-roadmap.md), dan [Phase 0 reports](reports/phase0/README.md).

Skeleton `src/`, `configs/`, `tests/`, dan dua track eksperimen masih **planned**, belum implementasi model. Arsip, dataset, private exports, dan log mentah disimpan di `.local/` yang diabaikan Git. Jangan menyalin dokumen tim atau data ke history Git.

R0-B stored-model replay is now authorized and complete: [replay report](reports/r0b/replay_report.md). Fixture and full-2025 prediction parity passed; no training/refitting/optimization. Reproduce using `bash scripts/r0b_environment.sh` then `bash scripts/run_r0b.sh` with the verified local Phase 0 archives present. The audit/replay PRs remain unmerged for owner/advisor review.
