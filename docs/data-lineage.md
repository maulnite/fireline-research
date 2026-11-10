# Data lineage

Tanggal: 2026-11-10. Source register awal dari handoff; akses listing tidak berarti checksum/content terverifikasi.

| Source | URL / ID | Peran dan batasan |
|---|---|---|
| Primary archive | https://drive.google.com/drive/folders/1oXNjvgKcCVTetrIrU5kW1KhMJNQVWdC0 | README, experiments, processed, raw |
| Legacy checkpoints | https://drive.google.com/drive/folders/1QVBIBP--RgYkMdrSUaM9GsiLqbWL_qit | 10 ZIP historis |
| DS team | https://drive.google.com/drive/folders/1Iprc4mySv9Iir4sjewRTmCfs4CIjDfq3 | Kontribusi tim; bukan otomatis model final |
| PM archive | https://drive.google.com/drive/folders/1rtr8hCibXqV-QY-MjWIgf1rcEMVC4Osm | Narrative lintas fungsi |
| Tableau master | https://docs.google.com/spreadsheets/d/1AG6zsHip6RY3udPhKeN42kuEaEaNIAIecBZ0x_erkfM/edit | Grid summary, bukan daily table |
| Strategic concept | https://docs.google.com/document/d/14StJAWbVXqr-TwlzAETMMy0NwEGfxDOE6YePfOsG8bY/edit | Konsep; sebagian hasil 110-grid |
| Responsibilities | https://docs.google.com/document/d/1E2TieN8u6VpAHkuYkkn9iweRQ9MERu4KcwyHhzyxYkA/edit | Pembagian kerja |
| Old Orie analysis | https://docs.google.com/document/d/1DmjnDQjnJn_oLlL5uX6Gi_3_TdmC99tjA-0hcaNJWRQ/edit | 370-grid, bukan final full-domain |
| Team integration | https://drive.google.com/file/d/1qBsLCI3IZmpXBWGtljs1T_8CJjdlmZfj/view | Dapat memakai coverage/metric checkpoint lama |

Alur yang perlu diverifikasi: master grid + FIRMS → filter/aggregation/targets; ERA5-Land + WorldCover/static → historical features; lag/rolling/neighbors → 25 yearly/province model-ready partitions (81 model features, handoff claim) → ensemble → context recalibration → predictions/reports. GFS/IFS fixed-lead parity pilot adalah jalur serving terpisah.

Raw FIRMS 2024–2026 tersedia menurut handoff; processed FIRMS/targets 2018–2025 diarsipkan tetapi seluruh provider-native export lama tidak dipertahankan. Delapan annual ERA5-Land CSV 2018–2025 dan ZIP backup 2021–2025 overlap: tidak boleh di-append sebagai data berbeda. Local storage: `.local/phase0/`, ignored Git; rekam checksum sumber/hasil transfer dan jangan mengubah arsip.
