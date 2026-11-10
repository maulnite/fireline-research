# Phase 0 — Artifact inventory (in progress)

Tanggal audit: 2026-11-10 UTC. Inputs: bootstrap owner; connected Drive primary archive; `.local/phase0/archive/`; original manifest Drive ID `1VyxRMhE2kFEkNHNmt_C3TTBfMbpGQwQx`. Scope: read-only, tanpa model fitting atau GPU jobs.

## Pemeriksaan selesai

- `git --version`: 2.25.1; `gh-orie --version`: 2.102.0; authenticated user `maulnite`. Remote repository sebelumnya tidak ditemukan (GraphQL dan REST 404). Private repository dibuat dan main dipush; audit terpisah di branch `phase0/artifact-and-data-audit`.
- SHA-256 bootstrap lokal: `5b6e5ba91a0ceb7b77017560c0d6f633f5c9cd22af99f105c1cfebf11f6fb71a`. Dokumen asli tidak dicommit.
- Listing primary archive, experiments, processed, raw, 10 checkpoint lama, parity pilot, 25 model-ready partitions, target dan reference berhasil melalui konektor Google Drive.
- Seluruh 10 ZIP checkpoint cocok SHA-256 dan ukuran pada manifest asli serta lolos `zipfile.ZipFile.testzip()`; tidak ada arsip yang diubah. Parity ZIP tambahan lolos integrity; checksum dihitung lokal, tidak ada reference pada original manifest lama.
- Detail per ZIP dan setiap member: [archive_verification.json](../../legacy/manifests/archive_verification.json), [archive_members.json](../../legacy/manifests/archive_members.json). Entry ZIP termasuk directory berbeda dari file-member count; pembandingan manifest memakai non-directory members.
- Seluruh 7 notebook individual dan satu downloader sudah diunduh; cell count/error dan checksums sedang dicatat. Notebook target/static ternyata membaca hasil preprocessing; jangan menyebutnya full preprocessing entrypoint tanpa bukti kode pembentuknya.

## Evidence dan batasan sementara

Raw connector responses/logs tersimpan lokal di `.local/phase0/logs/`, bukan Git. Safe IDs/URLs dicatat pada [source register](../../legacy/manifests/drive_source_register.json). Listing bukan verifikasi isi. ERA5 CSV 8 file dan ZIP 5 file sudah dilisting; tidak diunduh karena full-domain model-ready tersedia untuk audit. Tidak ada kesimpulan mengenai provenance provider-native yang belum diuji.

Inventaris entrypoints/dependency, audit row-level, dan laporan final akan ditambahkan pada commit berikut. Reproduction belum dinyatakan ready. Semua blokir dan temuan metodologi akan dicatat tanpa mengubah sejarah arsip.
