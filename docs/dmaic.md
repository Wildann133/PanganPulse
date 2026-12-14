# DMAIC PanganPulse

Masalah dan kebutuhan masyarakat memandu apa yang dibangun; materi kuliah menjadi mesin teknisnya.

## Define

Konsumen, pedagang kecil, dan pemda tidak punya cara mudah untuk menilai apakah harga pangan di daerahnya
**wajar**, dan kapan harga **melonjak**. Pengguna di bawah ini masih **hipotesis** sampai disurvei:
ibu rumah tangga dan pedagang kecil, tim pengendali inflasi daerah, peneliti atau jurnalis.

CTQ: jawaban "wajar atau tidak" di bawah 30 detik dan tiga klik; bahasa awam; sumber dan bulan data jelas; nyaman di ponsel.

## Measure

Dihitung dari `regional_monthly_prices.csv` (235.613 baris, 514 kabupaten/kota, 38 provinsi, 13 komoditas
lengkap, Januari 2025 – November 2026). Untuk angka analisis di bawah, harga provinsi = median kabupaten/kota dan
nasional = median provinsi. Di aplikasi, harga provinsi = rata-rata (sama dengan Perbandingan Wilayah).

| Masalah | Bukti |
|---|---|
| Lonjakan | Cabai rawit +122,6% dari titik terendah ke tertinggi; lonjakan sebulan +69,2% (Des 2025). Cabai merah +73,8%, bawang merah +53,1% (rentang terendah–tertinggi). |
| Kesenjangan wilayah (Nov 2026, belum sebulan penuh) | Ikan kembung 5,0× (Maluku Rp20.000 vs Papua Pegunungan Rp100.000), bawang merah 4,0×, cabai merah 3,9×, beras medium 2,1×. |
| Kontras | Beras medium, gula, minyak goreng stabil (koefisien variasi median nasional sekitar 2%). |
| Struktural | Papua Pegunungan termahal pada 248 dari 299 kombinasi komoditas–bulan; 14,3% kombinasi provinsi–komoditas–bulan ≥20% di atas median nasional. |

Kebutuhan pengguna diukur lewat [survei](penelitian/survei-kebutuhan.md) dan [uji tugas](penelitian/uji-tugas.md). **Hasilnya belum ada.**

## Analyze

| Akar masalah | Akibat | Jawaban di produk |
|---|---|---|
| Data terkunci dalam berkas bulanan | Sulit membandingkan | Label murah/wajar/mahal di Perbandingan Wilayah |
| Angka tanpa pembanding | "Rp80.000" tidak bermakna | Median provinsi/nasional dan persentil |
| Lonjakan baru ketahuan terlambat | Tidak sempat bereaksi | Kartu lonjakan di Ringkasan Harga |

Fokus (Pareto): cabai rawit, cabai merah, bawang merah, ikan kembung. Untuk beras dan gula yang relevan adalah kesenjangan wilayah.

**Keterbatasan:** data bulanan, bukan harian (PIHPS lebih segar); satuan tidak tercatat; cakupan di beberapa
provinsi tipis (diberi catatan di halaman); peringkat hanya membandingkan wilayah yang melapor.

## Improve

| Materi | Diterapkan di | Kebutuhan |
|---|---|---|
| Window function (`LAG`, `DENSE_RANK`, `PERCENT_RANK`, `AVG OVER`) | `etl/pangan_etl/sql/metrik.sql` | Wajar atau tidak, lonjakan |
| CTE, CTE rekursif, `CASE WHEN` | `sql/warehouse.sql`, `sql/metrik.sql` | Hierarki wilayah, label awam |
| Skema bintang, OLAP `ROLLUP` | `sql/warehouse.sql`, `sql/olap.sql` | Analisis pemda |
| Kolumnar / medallion | silver dan gold Parquet (`lakehouse.py`) | Efisiensi |
| Pemodelan dokumen "query first" | koleksi `gold_harga` | Satu baca menjawab satu halaman |
| Publish atomik | `publish.py` (staging + rename) | Tidak pernah tampil setengah jadi |
| Indeks dan `explain` | `load_mongo.py`, `etl/benchmark.py` | Respons cepat |
| Key-value cache | `apps/cek_harga/services.py` (Redis, cache-aside) | Kecepatan |
| Governance | `quality.py`, `gold/katalog.json` | Kepercayaan |

Publish atomik berlaku per koleksi: `gold_harga` berpindah versi sekaligus, tetapi tidak dalam satu transaksi
dengan dua koleksi Perbandingan Wilayah.

## Control

| Yang dijaga | Cara |
|---|---|
| Kemudahan pakai | SUS ≥ 68 dan waktu tugas turun dibanding baseline (belum diukur) |
| Kesegaran | DAG Airflow mingguan; bulan data dan sumber tampil di halaman |
| Mutu | Aturan wajib di `quality.py`; gagal = data lama tetap dipakai |
| Umpan balik | Formulir di kartu Daerahku → koleksi `umpan_balik` (tanpa data pribadi) |
| Regresi | Tes Django dan ETL di CI |
| Pemulihan | Lihat [operasional](operasional.md) |
