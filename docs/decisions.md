# Decision log

| ID / tanggal | Keputusan | Dasar / status |
|---|---|---|
| D001 / 2026-11-10 | Repo private milik akun personal maulnite; tanpa open-source license | Instruksi owner; hak data/IP tim belum ditinjau |
| D002 / 2026-11-10 | Legacy immutable; source URLs/checksums dan authored summaries di Git | Bootstrap owner; data/log/export lokal ignored |
| D003 / 2026-11-10 | Phase 0 tanpa training/tuning/GPU; PR tidak auto-merge | Mandatory STOP criteria |
| D004 / 2026-11-10 | 2025 frozen historical development benchmark | Handoff menyebut reuse; bukan independent test |
| D005 / 2026-11-10 | Pisahkan observed anomaly, verified fire, response dan prediction | Target/product semantics owner |
| D006 / 2026-11-10 | Gunakan gh-orie untuk operasi GitHub | Klarifikasi eksplisit owner pada 2026-11-10 |
| D007 / 2026-11-10 | Belum membuat pyproject atau model code | Audit dahulu; environment legacy belum diketahui |
| D008 / 2026-11-10 | Local repo memakai cwd or-fireline | Workspace bersih selain bootstrap; remote fireline-research tidak ada |

Setiap keputusan baru wajib mencatat evidence, ketidakpastian dan implikasi; jangan rewrite klaim historis tanpa provenance.

## Phase 0 decisions — 2026-11-10

- D009: Gunakan subset ZIP target/FIRMS copies untuk crosschecks setelah SHA identik terhadap processed catalog; tidak mengganti data atau mengasumsikan provider-native completeness.
- D010: Audit memakai venv lokal DuckDB 1.4.3/PyArrow 22.0.0, karena project orie tidak menyediakan bin/python; shared packages tidak diubah. Model runtime belum dipilih/resolved.
- D011: Checkpoints dan 25 partisi (~1,8 GB transfer scope) diunduh setelah mengecek disk; weather multi-GB/backup tidak diunduh. Master grid dan small raw FIRMS export ditambahkan untuk bounded provenance checks.
- D012: Full R0 raw reproduction BLOCKED; stored-score verification COMPLETE; model inference deferred untuk staging/environment/review. Temporal dan spatial context contracts wajib dilaporkan terpisah.
- D013: Git HTTPS audit push memakai ephemeral helper `gh-orie auth git-credential`; tidak mengubah global helper atau authentication state.
- D014: Original bootstrap dan seluruh team docs/data/model/log tetap lokal/Drive; Git hanya authored summaries, metadata, source IDs/checksums dan audit scripts. PR terbuka untuk owner/advisor; jangan merge otomatis.
