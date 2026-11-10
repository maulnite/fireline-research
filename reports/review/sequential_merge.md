# Persiapan merge PR #1 → PR #2

Status 2026-11-10: **PREPARED, NOT MERGED**. Owner menerima Phase 0 secara kondisional sebagai audit dan menerima reproduksi inference R0-B. Permintaan saat ini adalah persiapan merge. Tidak ada default-branch merge, auto-merge, force-push, atau rewrite history yang dijalankan.

[Snapshot GitHub](stack_readiness.json) merekam repository private, kedua PR OPEN/MERGEABLE/CLEAN, commits, checks, dan head. Tidak ada CI check atau GitHub approval record; technical acceptance berasal dari instruksi owner. Snapshot bukan jaminan terhadap perubahan berikutnya.

| Urutan | PR | Base sekarang | Head yang direview |
|---|---|---|---|
| 1 | [#1 Phase 0](https://github.com/maulnite/fireline-research/pull/1) | `main` | `0a56230e3792b9275b2c858b27186fb68afb8ae5` |
| 2 | [#2 R0-B](https://github.com/maulnite/fireline-research/pull/2) | `phase0/artifact-and-data-audit` | `0efb34fa4ebf2e25e6f933bfaf5f4608f502cea5` |

`main` saat snapshot: `0e079d5606e75260103c5d007cd6c0f110e29725`. PR #1 memiliki dua commits audit; PR #2 hanya tiga commits R0-B: `154e687`, `797c958`, `0efb34f`. Ancestry main → Phase 0 → R0-B terverifikasi. Branch perencanaan R0-C turun dari R0-B dan tidak masuk diff PR #1/#2.

## Runbook untuk operator setelah merge disetujui

Perintah mutasi di bawah **belum dieksekusi**. Jalankan tahap demi tahap, periksa hasil setiap tahap. Bila head, main, diff, atau scope berubah, berhenti untuk review perubahan tersebut. Jangan menambahkan unrelated work untuk menyelesaikan conflict.

1. Periksa ulang head/base/status kedua PR dan main dengan `gh-orie pr view` dan `gh-orie api repos/maulnite/fireline-research/branches/main`. Cocokkan SHA penuh di atas; inspect files/commits. Jangan hapus branch Phase 0 selama PR #2 masih menggunakannya.
2. Merge #1 menggunakan merge commit untuk mempertahankan kedua commit audit:

   ```bash
   gh-orie pr merge 1 --repo maulnite/fireline-research --merge --match-head-commit 0a56230e3792b9275b2c858b27186fb68afb8ae5
   gh-orie pr view 1 --repo maulnite/fireline-research --json state,mergeCommit
   gh-orie api repos/maulnite/fireline-research/branches/main --jq .commit.sha
   ```

   Lanjut hanya ketika state benar-benar `MERGED` dan main sama dengan merge commit #1. Status queued belum cukup. Fetch main dan pastikan head audit masih ancestor; bila main berisi tambahan yang belum direview, berhenti.
3. Pindahkan base stacked PR #2 setelah #1 masuk main:

   ```bash
   gh-orie pr edit 2 --repo maulnite/fireline-research --base main
   gh-orie pr view 2 --repo maulnite/fireline-research --json baseRefName,headRefOid,mergeable,mergeStateStatus,commits,files
   gh-orie pr diff 2 --repo maulnite/fireline-research --stat
   ```

   Tunggu status mergeability selesai dihitung. Verifikasi base `main`, head tetap `0efb34f…`, tiga commits R0-B saja, dan tidak ada audit/unrelated diff. Menggunakan merge commit pada #1 membuat ancestor audit tetap dikenali; squash/rebase akan merusak asumsi ini. `--match-head-commit` melindungi head, sehingga pemeriksaan main/base tetap wajib secara terpisah.
4. Setelah pemeriksaan scope lulus, merge #2:

   ```bash
   gh-orie pr merge 2 --repo maulnite/fireline-research --merge --match-head-commit 0efb34fa4ebf2e25e6f933bfaf5f4608f502cea5
   gh-orie pr view 2 --repo maulnite/fireline-research --json state,mergeCommit
   ```

   Verifikasi semua lima commits asli tetap ancestor main. Jangan gunakan `--auto`, `--admin`, `--squash`, `--rebase`, `--delete-branch`, atau force-push. Tidak ada cleanup branch dalam scope ini.
5. PR perencanaan R0-C tetap terpisah. Setelah #2 benar-benar merged, base PR perencanaan dapat dipindahkan dari branch R0-B ke main lalu diff diperiksa ulang. Merge dokumentasi bukan izin menjalankan training.

## Bukti perubahan reviewer

Commit `0efb34f` menambahkan tiga predicate PASS: zero base float32 mismatches, zero champion float32 mismatches, dan zero daily captured-positive mismatches untuk seluruh K. Empat existing tests dan full replay ulang lulus. [Bukti hardening](../r0b/pass_gate_hardening.json) mencatat tiga negative checks, hash keluaran identik, dan laporan accepted tetap tidak berubah. Selisih Brier agregasi ulang hanya `8.24e-17`; skor Parquet identik byte-for-byte.
