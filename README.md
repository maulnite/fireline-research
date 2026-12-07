![FIRELINE Research — spatiotemporal ML for Kalimantan](docs/assets/fireline-research-banner.svg)

# FIRELINE Research

Riset ML untuk **ranking risiko anomali termal hari berikutnya di Kalimantan**, dengan data lineage, reproduksi historis, dan evaluasi operasional yang dapat ditinjau.

**Owner:** Orie · **Repository:** private · **Domain historis:** 4.691 grid, resolusi 0,1°

> **Status saat ini** — R0-C historical procedural reproduction **diterima**. Numerical discrepancies tetap dicatat; **full numerical parity tidak diklaim**. Protokol B0 diajukan untuk review, **belum dieksekusi**.
>
> Target adalah deteksi satelit VIIRS NOAA-20 yang eligible, **bukan kebakaran atau ignition terkonfirmasi**. Tahun 2025 adalah development benchmark historis yang telah dilihat berulang, bukan independent test.

[Forensic closure](reports/r0c/forensics_04/README.md) · [B0 evaluation proposal](docs/b0/evaluation_protocol.md) · [Research roadmap](docs/research-roadmap.md) · [Decision log](docs/decisions.md)

## Research progress

| Tahap | Status | Bukti utama |
|---|---|---|
| Phase 0 · artifact & data integrity | Accepted secara kondisional; generalisasi belum disertifikasi | [Audit reports](reports/phase0/README.md) |
| R0-B · stored-model inference replay | Accepted; fixture dan full 2025 replay lolos | [Replay report](reports/r0b/replay_report.md) |
| R0-C · historical training reproduction | **Procedural reproduction accepted**; numerical discrepancies retained | [Training03](reports/r0c/training_03/README.md) |
| R0-C · numerical forensic follow-up | Closed; threshold effects quantified, producer-level origin **unresolved** | [Forensic evidence](reports/r0c/forensics_04/README.md) |
| B0 · Verified Baseline | **Proposed / not trained**; data/availability/review gates masih terbuka | [Evaluation protocol](docs/b0/evaluation_protocol.md) |

R0-C menjalankan resep asli: 12 Optuna trials, 31 tree fits, 2 isotonic fits dan 1 temporal logistic fit. Runtime 29m49s, peak 14,61 GiB RSS, zero affinity escapes, tanpa mengubah metodologi historis. [Execution manifest](reports/r0c/training_03/execution_manifest.json).

## Historical benchmark snapshot

Temporal champion pada development benchmark 2025, dihitung ulang dari stored float32 predictions:

| PR-AUC / AP | ROC-AUC | Precision | Recall | Brier | Recall@235/hari |
|---:|---:|---:|---:|---:|---:|
| 0,226862 | 0,934862 | 0,189445 | 0,469821 | 0,00628335 | 0,367515 |

Angka ini mendokumentasikan perilaku historis. Bukan hasil B0 atau bukti validasi deployment. Temporal alert decisions dan daily Top-K capture cocok; base calibrated outputs dan 12 ranker-containing candidate AP values mempunyai discrepancies yang tetap dipertahankan. [Full comparison](reports/r0c/training_03/comparison_final/summary.json).

## What we are verifying next

Usulan B0 memisahkan historical replay dari evaluasi yang menguji temporal transfer, spatial generalization dan data yang benar-benar tersedia pada issue time.

| Fokus | Kontrak yang diusulkan |
|---|---|
| Temporal validation | Expanding temporal folds; preprocessing, calibration diagnostics dan operating point terpisah |
| Leakage control | Train-only statistics, as-of events, publication timestamps dan explicit unknown observations |
| Spatial transfer | Leave-one-province-out + proposed 50 km buffer; strict transfer dipisahkan dari operational history |
| New-hotspot detection | Local/neighbor history dan coverage dibedakan; bukan klaim ignition |
| Operational ranking | Fixed 235 alerts/day, deterministic ties, subgroup capture pada budget global |
| Forecast availability | As-issued vintages dan lead/valid-period checks; realized weather tidak menggantikan forecast diam-diam |

**B0 memerlukan review dan execution readiness tersendiri.** Full raw-feature lineage, label observability dan historical as-issued forecasts belum cukup terverifikasi. [Blocking prerequisites](docs/b0/evaluation_protocol.md#8-blocking-prerequisites-and-stop-criteria).

## Start here

| Kebutuhan | Baca |
|---|---|
| Konteks dan tujuan proyek | [Project overview](docs/project-overview.md) |
| Kontrak ilmiah | [Methodology](docs/methodology.md) |
| Asal data, hashes dan batas akses | [Data lineage](docs/data-lineage.md) |
| Keputusan dan ketidakpastian | [Decision log](docs/decisions.md) |
| Provenance nama/checkpoint lama | [Legacy registry](docs/legacy-experiment-registry.md) |
| Rencana evaluasi selanjutnya | [B0 protocol](docs/b0/evaluation_protocol.md) |
| Instruksi agent dan batas eksekusi | [AGENTS.md](AGENTS.md) |

## Repository map

```text
configs/       Immutable run contracts, locks, proposed evaluation specifications
docs/          Research context, lineage, decisions, B0 protocol
experiments/   Registry per experiment / investigation ID
legacy/        Source IDs, checksum manifests, historical provenance
reports/       Audit, replay, training and forensic summaries
scripts/       Reproduction, resource guard and prediction-only diagnostics
tests/         Resource enforcement and numerical comparison checks
.local/        Private datasets, environments, weights and raw logs — ignored Git
```

Reproduction scripts membutuhkan verified local artifacts dan isolated environment pada run contract masing-masing. Existing experiment IDs dan create-only evidence paths tidak boleh dipakai ulang. Tidak ada default command yang otomatis memulai training.

Uji forensik kecil tanpa fitting, pada existing isolated environment:

```bash
taskset -c 0,1 env OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 \
  .local/r0c/venv/bin/python -m unittest discover \
  -s tests -p test_r0c_forensics.py -v
```

## Research boundaries

- **Preserve legacy:** historical models, source predictions dan canonical datasets tetap immutable; angka yang belum terjelaskan tidak diperbaiki dengan mengganti threshold/tolerance.
- **Separate channels:** observed hotspots mendukung active-response; future risk scores mendukung predictive/preventive monitoring. Prediksi bukan instruksi dispatch otomatis.
- **Review before execution:** tidak ada B0/new-model training, extra HPO atau default-branch merge tanpa otorisasi yang sesuai.
- **Keep private artifacts private:** Git menyimpan kode, authored reports dan checksum metadata; data, weights, exports dan raw logs tetap di luar Git. Repository private sampai hak redistribusi/IP dan sensitivitas selesai ditinjau; belum ada open-source license yang ditetapkan.
