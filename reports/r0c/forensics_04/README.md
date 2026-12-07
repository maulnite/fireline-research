# R0-C numerical forensic closure

**Historical procedural reproduction accepted; numerical discrepancies retained.** Follow-up `R0-C-20261110-04-FORENSICS` untuk parent `R0-C-20261110-03-TRAIN` ditutup **UNRESOLVED_AT_PRODUCER_LEVEL**. Full numerical parity tidak diklaim. Tidak ada retraining, `.fit()`, Optuna, penggantian threshold/tolerance, atau perubahan scientific artifacts.

**Scope dan integrity.** Dedicated Python 3.12.12 / sklearn 1.8.0 yang sama; read-only training03 inputs/models/outputs. Guard 2 CPU / 8 GiB RSS / 1.200s total budget / 40 GiB scratch / 0 GPU. Main run 68,483s + satu evidence-driven arithmetic addendum 20,464s = **88,947s**, peak **1,838 GiB RSS**; kedua guard PASS, nol affinity event. Nol fit calls teramati; 165 hashes sama sebelum/sesudah, 166 pada addendum termasuk cache baru. [Frozen scope](../../../configs/r0c/forensics_04.json), [addendum](../../../configs/r0c/forensics_04_convex_addendum.json), [closure metadata](closure.json).

## Confirmed: mengapa alert berubah

Raw base scores dan payload float32 knot arrays identik. Threshold historis `0.07392777502536774` dan reproduced `0.07392776757478714` berbeda **satu float32 ULP** (`7,45058e-9`). Atol historis `1e-6`, rtol `0`, dan zero-alert-disagreement rule tetap dipertahankan.

| Skor calibrated 2025 | Threshold | Alerts | TP | FP |
|---|---|---:|---:|---:|
| Archived | Archived | 33.830 | 5.883 | 27.947 |
| Archived | Reproduced | 34.915 | 5.956 | 28.959 |
| Reproduced | Archived | 33.695 | 5.875 | 27.820 |
| Reproduced | Reproduced | 35.035 | 5.964 | 29.071 |

Ini counterfactual evaluation saja, bukan perubahan operating point. Sebanyak **1.205 alert ditambah, nol dihapus**: 1.085 mempunyai skor yang sama tetapi direklasifikasi oleh threshold yang lebih rendah; 120 lainnya berpindah dari `0.07392776012420654` ke `0.07392776757478714` dan juga melewati threshold baru. Tambahan total **81 TP + 1.124 FP**. Jika perubahan skor dihitung lebih dahulu pada threshold lama, efeknya −135 alert lalu +1.340 akibat threshold; attribution bergantung urutan, sehingga matriks lengkap disimpan.

Validation 2024: tambahan 1.608 alert = 1.443 unchanged-score boundary changes + 165 score-and-boundary changes. Semua alert changes berada pada neighborhood satu ULP di sekitar threshold asli. Neighborhood gabungan skor archived/reproduced mencakup 1.771 validation rows (131 positif) dan 1.340 benchmark rows (89 positif). Score delta global: median/IQR nol, persentil1/99 sekitar ±9,31323e-10, extrema ±5,96046e-8. Semua changed rows mempunyai delta skor nol atau +7,45058e-9. [Distributions, transitions, dan neighborhoods 0/1/2/8/32 ULP](calibration.json).

## Confirmed evidence versus supported hypotheses

**Confirmed state/prediction facts:** archived dan reproduced public calibrators pada runtime saat ini menghasilkan nilai yang sama. In-memory joblib serialization round-trip mempertahankan prediksi tersebut, tidak memperbaiki mismatch terhadap archival calibrated outputs. Public float32/float64 input, SciPy float64 input, NumPy interpolation, one-round multiply-add dan right-endpoint probes tidak merekonstruksi arsip. Maximum score discrepancy tetap di bawah atol, tetapi alert gate tetap gagal.

Pada strict flat knot intervals, 493.593 validation dan 505.911 benchmark archived probabilities berbeda dari stored plateau height. Ini menolak penjelasan yang hanya mengandalkan input rounding pada segmen dengan slope bukan nol. **Tidak menolak semua ekspresi interpolasi floating-point:** penjumlahan convex dua endpoint float32 dapat memberi one-ULP variation bahkan saat kedua endpoint sama; fixture test membuktikannya.

**Supported hypothesis, bukan root cause confirmed:** perbedaan arithmetic evaluation/tie splitting pada producer dapat menjelaskan sebagian pola. Satu probe convex endpoint yang dicatat sebelum eksekusinya mengurangi mismatch benchmark dari 509.709 menjadi 355.809 dan menyisakan 106 alert mismatch pada original threshold. Ia tetap **gagal** merekonstruksi seluruh arsip dan tidak diterapkan sebagai fix. [Arithmetic addendum](convex_arithmetic_addendum.json). Tidak ada pencarian formula terbuka atau pemilihan pengganti untuk pipeline.

**Source/serialization evidence:** `_build_f`, `_transform`, `__getstate__`, dan `__setstate__` pada [official sklearn 1.9.0 source](https://github.com/scikit-learn/scikit-learn/blob/1.9.0/sklearn/isotonic.py) mempunyai AST yang sama dengan local sklearn 1.8.0 untuk method tersebut. Serialized state mengeluarkan `f_`, dan loading membangun ulang interpolator; inspecting loaded `f_` tidak memulihkan callable producer asli. [Official SciPy 1.17.0 source](https://github.com/scipy/scipy/blob/v1.17.0/scipy/interpolate/_interpolate.py) juga memakai slope/offset expression pada method yang diperiksa, seperti local 1.16.3. Ini **bukan** bukti complete original environment, tidak mensertifikasi runtime tertentu sebagai penyebab, dan tidak mencakup seluruh kemungkinan dependency paths. [Source hashes/comparison](upstream_source_comparison.json). Tidak ada paket yang dipasang/diganti.

## Dua belas ranker-containing AP discrepancies

Inference batched pada 1.707.524 eligible validation rows / 81 features menghasilkan kembali **semua 24 candidate AP training03 persis**; selected ensemble raw scores juga bit-exact. Released-baseline tetap memakai source `probability`. Tidak ada candidate selection baru dan tidak memakai 2025 untuk memilih model.

| Ranker score representation | AP validation | Unique scores |
|---|---:|---:|
| Native raw ranker, diagnostic only | 0,117782554508 | 1.195.517 |
| Current fixed isotonic public prediction | 0,114876911864 | 202 |
| Archived ranker aggregate | 0,116161366743 | Vector tidak preserved |

Hanya 12 kandidat yang menyertakan ranker mempunyai archival AP discrepancy; terbesar −0,001284454879 pada ranker sendiri, terbesar pada mixed blend sekitar 7,55e-8. Calibration plateaus menggabungkan banyak raw ranks; AP sensitif terhadap ties, bukan invariant terhadap transformasi nondecreasing yang membuat ties. Probe NumPy float64 memberikan ranker AP yang sama dengan public path. Convex float32 probe mengubah ranker AP namun tetap berjarak −0,000368133503 dari arsip; tidak menjelaskan 12 angka seluruhnya. Kaitan arithmetic/tie structure adalah supported hypothesis, bukan bukti original producer formula. [48 public/float64 candidate comparisons dan component hashes](candidates.json), [convex candidate comparisons](convex_arithmetic_addendum.json).

## Closure dan batas bukti

**Unresolved:** complete original producer dependencies/code path, transient interpolation state, dan archived per-candidate/ranker score vectors tidak tersedia dalam reviewed artifact set. Original notebook adalah reporting notebook, bukan captured training/interpolation trace; release script menyalin artifacts dan tidak membuktikan runtime yang menghasilkannya. Native model/knot equality dan source metadata tidak cukup untuk mengisi bukti yang hilang.

Numerical discrepancy retained sebagai P1 provenance/reproducibility limitation. Boundary mechanism confirmed, producer-level root cause tidak diada-adakan. Historical training03 evidence tetap immutable; initial negative/incomplete probes dipertahankan. [Executables](../../../scripts/r0c_forensics.py), [bounded arithmetic probe](../../../scripts/r0c_forensic_convex_probe.py), 3 forensic + 2 convex fixtures PASS. Cached component vectors, raw logs, upstream source cache dan visual preview tetap di luar Git; [artifact manifest](artifact_manifest.json) hanya menyimpan hashes/paths.

R0-C ditutup sesuai keputusan owner sebagai **accepted procedural reproduction with retained numerical discrepancies**. [B0 evaluation protocol](../../../docs/b0/evaluation_protocol.md) hanya proposal; issue-time/observability/raw lineage/forecast archives dan execution approval tetap blocking prerequisites. Stop untuk review. Tidak ada B0/new-model training atau merge otomatis.
