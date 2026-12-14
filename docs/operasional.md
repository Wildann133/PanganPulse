# Operasional

## Memperbarui data
`cd etl && python -m pangan_etl.run_pipeline` (atau DAG `panganpulse_regional_comparison`).
Bila aturan mutu gagal, gold tidak ditulis dan koleksi lama tetap melayani.

Katalog dan lineage: `etl/data/processed/gold/katalog.json`.

## Cadangkan dan pulihkan
Ulangi latihan ini sekali dan catat waktunya di tabel.

```bash
docker exec panganpulse-mongo mongodump --db panganpulse --archive=/tmp/pp.archive --gzip
docker cp panganpulse-mongo:/tmp/pp.archive ./pp.archive
# latihan pulih ke database lain supaya data asli aman
docker cp ./pp.archive panganpulse-mongo:/tmp/pp.archive
docker exec panganpulse-mongo mongorestore --archive=/tmp/pp.archive --gzip --nsFrom="panganpulse.*" --nsTo="pp_pulih.*"
```

| Tanggal | Ukuran arsip | Waktu dump | Waktu restore | Jumlah dokumen cocok? |
|---|---|---|---|---|
| | | | | |

`umpan_balik` hanya ada di MongoDB (tidak bisa dibuat ulang dari CSV), jadi wajib ikut dicadangkan.
Data lainnya bisa dibangun ulang dengan `python etl/run_all.py`.
