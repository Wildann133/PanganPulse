# Hasil benchmark

Diukur 2026-12-14 di Linux x86_64, Python 3.13.18. Median dari beberapa ulangan; angka berbeda di komputer lain.
Sumber data: `regional_monthly_prices.csv`.

## CSV vs Parquet (isi sama, 235,613 baris)

| Format | Ukuran (MB) | Baca semua kolom (ms) | Baca 1 kolom (ms) |
|---|---|---|---|
| CSV | 15.20 | 21.4 | 24.4 |
| Parquet (zstd) | 0.70 | 13.5 | 3.8 |

## DuckDB

- Bangun skema bintang + seluruh metrik window/CTE: **1262 ms** (254,854 baris metrik).

## MongoDB: indeks dan satu-baca

_Dilewati: MongoDB tidak terjangkau (ServerSelectionTimeoutError)._

## Redis

- Ambil + parse satu dokumen Cek Harga dari cache: **0.11 ms** (7.2 KB).
