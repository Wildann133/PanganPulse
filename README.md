# PanganPulse

PanganPulse merupakan dashboard pemantauan harga pangan di Indonesia yang menyajikan ringkasan harga bulanan, perbandingan harga antarwilayah, analisis tren harga harian berdasarkan komoditas dan kabupaten/kota, serta peta klaster harga antarprovinsi.

**Tech Stack:** Django 5 · MongoDB · pandas · scikit-learn · Apache Airflow · MinIO · Plotly

## Daftar Isi

- [Fitur dan Status](#fitur-dan-status)
- [Data](#data)
- [Arsitektur dan Struktur Proyek](#arsitektur-dan-struktur-proyek)
- [Menjalankan Secara Lokal](#menjalankan-secara-lokal)
- [Pipeline ETL](#pipeline-etl)
- [Peta Klaster Harga](#peta-klaster-harga)
- [Endpoint API](#endpoint-api)
- [Tes](#tes)
- [Gaya Tampilan](#gaya-tampilan)
- [Konfigurasi](#konfigurasi)
- [Masalah Umum](#masalah-umum)
- [Keterbatasan](#keterbatasan)
- [Tim](#tim)
- [Alur Kerja Git](#alur-kerja-git)

## Fitur dan Status

| Fitur | URL | Status | Keterangan |
|---|---|---|---|
| Ringkasan Harga (Dashboard) | `/` | Selesai | Harga tertinggi dan terendah, kenaikan dan penurunan terbesar, grafik tren dan sebaran antarprovinsi, serta tabel semua komoditas. Filter: wilayah, periode, pembanding, komoditas, penanda perubahan, dan rata-rata atau median. |
| Perbandingan Wilayah | `/perbandingan-wilayah/` | Selesai | Membandingkan harga antarwilayah melalui selisih harga, peringkat wilayah, dan tingkat disparitas menggunakan Coefficient of Variation (CV). |
| Analisis Tren Harga | `/price-analysis/` | Selesai | Menampilkan tren harga harian, ringkasan statistik, status tren, serta detail harga pada tanggal tertentu melalui interaksi dengan titik grafik. |
| Harga wajar dan lonjakan | di `/perbandingan-wilayah/` dan `/` | Selesai | Kartu Daerahku memberi label murah, wajar, atau mahal; Ringkasan Harga memuat wilayah yang melonjak. Perlu `run_pipeline`. |
| Peta Klaster Harga (Regional Clustering) | `/klaster-wilayah/` | Selesai | Menampilkan peta 38 provinsi berdasarkan tingkat harga relatif (rendah, menengah, dan tinggi) untuk 13 komoditas dan 23 bulan, dihitung dari seluruh data (bukan sampel). Pengelompokan menggunakan K-Means, GMM, dan Ward. Data disimpan sebagai berkas statis sehingga halaman dapat diakses tanpa koneksi MongoDB. |
| Pipeline ETL + Airflow + MinIO | - | Selesai | Menangani pembersihan dan pengolahan data, pengarsipan dataset mentah, perhitungan metrik, hingga pemuatan data ke MongoDB. |

## Mesin Data (silver, gold, publish atomik)

`run_pipeline` juga membangun silver (Parquet), skema bintang di DuckDB (`etl/pangan_etl/sql/`), dan gold, lalu
mengganti koleksi `gold_harga` secara atomik (staging + rename). Koleksi Perbandingan Wilayah kini diganti dengan cara yang sama.

Harga wilayah di kartu "wajar atau tidak" sama dengan Perbandingan Wilayah (rata-rata); pembandingnya memakai median.

Cache Redis bersifat opsional: `docker compose -f docker/docker-compose.yml up -d redis`, lalu isi
`REDIS_URL=redis://localhost:6379/0`. Tanpa itu dipakai cache di memori.

Dokumen: [DMAIC](docs/dmaic.md) · [keputusan arsitektur](docs/keputusan-arsitektur.md) ·
[operasional](docs/operasional.md) · [benchmark](docs/hasil-benchmark.md) · [survei](docs/penelitian/survei-kebutuhan.md) ·
[uji tugas](docs/penelitian/uji-tugas.md)

## Data

Dataset yang digunakan dalam PanganPulse berasal dari sumber berikut:

- **Sumber:** [Data Harga Rata-Rata Barang Kebutuhan Pokok – data.go.id](https://data.go.id/dataset/dataset/nilai-harga-rata-rata-barang-kebutuhan-pokok)
- **Cakupan:** Data harga harian setiap komoditas di tingkat kabupaten/kota dari seluruh provinsi di Indonesia, mencakup periode 2 Januari 2025 hingga 13 November 2026.
- **Dataset mentah:** Terdiri dari 12 file bulanan tahun 2025 (`januari.csv` hingga `desember.csv`) dengan format lebar (wide format) dan kolom tanggal, serta satu file `data-2026.csv` dengan format UTF-16, pemisah tab, dan pemisah ribuan berupa titik. Seluruh file tersedia di `etl/data/dataset/`.
- **Data hasil pengolahan:** Menghasilkan sekitar 4,6 juta observasi harga. Baris dengan nilai harga kosong atau nonnumerik dihapus selama proses pembersihan. Ringkasan proses ETL dapat dilihat di `etl/data/processed/etl_log.csv`.
- **Normalisasi komoditas:** Nama komoditas diseragamkan antarperiode melalui mapping di `etl/pangan_etl/config.py`. Sebagai contoh, `CABAI MERAH BESAR` diseragamkan menjadi `CABAI MERAH`.
- **Batas wilayah peta:** Data batas 38 provinsi pada Peta Klaster Harga menggunakan *Indonesia GeoJSON & TopoJSON Maps (38 Provinces)* dengan lisensi CC BY 4.0. Informasi lebih lanjut mengenai lisensi dapat dilihat di `backend/static/regional_clustering/DATA_LICENSE.md`.

Folder `etl/data/processed/` tidak disertakan dalam repository Git (diabaikan lewat `.gitignore`) karena ukuran datanya cukup besar, yaitu lebih dari 1 GB. Seluruh isinya dapat dihasilkan kembali melalui `etl/ETL.ipynb` dan pipeline ETL. Hanya dataset mentah di `etl/data/dataset/` (sekitar 58 MB) yang disimpan di Git.

## Arsitektur dan Struktur Proyek

Secara umum, PanganPulse menggunakan ETL untuk mengolah dataset CSV mentah sebelum hasilnya dimuat ke MongoDB. Data tersebut kemudian digunakan oleh aplikasi Django untuk menampilkan informasi harga pangan melalui dashboard.

Dataset mentah juga disimpan di MinIO sebagai arsip, sedangkan Airflow digunakan untuk menjalankan pipeline secara terjadwal.

Peta Klaster Harga memiliki alur pengolahan yang terpisah. Hasil clustering dihitung dari `regional_monthly_prices.csv` (keluaran pipeline ETL) melalui skrip `etl/regional_clustering_monthly.py`, kemudian disimpan dalam bentuk berkas JSON statis yang dibaca langsung oleh halaman Django.

**Alur pengolahan data:**

```text
Dataset CSV mentah
        |
        v
   ETL.ipynb / pangan_etl
        |
        v
     CSV bersih
        |
        v
      MongoDB <------ Django ------> Browser (Plotly)
        ^
        |
Airflow menjalankan pipeline
secara terjadwal

Dataset CSV mentah ------> MinIO
                           (Arsip)

Dataset CSV mentah
        |
        v
regional_clustering_monthly.py
        |
        v
    monthly.json
     (Data statis)
        |
        v
 Peta Klaster Harga
```

**Struktur utama repository:**

```text
backend/   Django. Berisi aplikasi dashboard, regional_comparison,
           price_analysis, dan regional_clustering (data peta
           statis di static/regional_clustering/). Gaya tampilan
           ada di static/css/ (theme.css dan tailwind.css).

etl/       Pipeline ETL (pangan_etl), skrip MongoDB (mongo),
           run_all.py (penyiapan data satu perintah),
           regional_clustering_monthly.py, ETL.ipynb,
           dan pengujian (tests).

airflow/   DAG panganpulse_regional_comparison.

docker/    docker-compose.yml untuk menjalankan MongoDB,
           mongo-express, MinIO, dan Airflow.
```

**Koleksi MongoDB**

Data aplikasi disimpan dalam database `panganpulse`, dengan koleksi sebagai berikut:

- `harga_pangan`
- `komoditas`
- `wilayah`
- `periode`
- `ringkasan_bulanan`
- `etl_log`
- `regional_comparison_prices`
- `regional_comparison_summary`
- `gold_harga`

**Catatan:** Aplikasi `regional_clustering` di Django hanya menyajikan halaman peta. Datanya berupa berkas statis di `backend/static/regional_clustering/`, bukan koleksi MongoDB.

## Menjalankan Secara Lokal

### Prasyarat

Sebelum menjalankan proyek, pastikan perangkat sudah memiliki:

- Python 3.11 atau lebih baru
- Docker Desktop
- Git

Seluruh perintah dijalankan dari root proyek, kecuali jika terdapat keterangan direktori yang berbeda.

### 1. Konfigurasi Environment

Buat file `.env` berdasarkan template yang sudah disediakan:

```powershell
copy .env.example .env
```

Untuk macOS/Linux:

```bash
cp .env.example .env
```

File `.env` digunakan oleh Django dan Docker Compose untuk membaca konfigurasi aplikasi.

Sementara itu, skrip ETL di direktori `etl/` menggunakan nilai bawaan yang mengarah ke `localhost`. Jika ingin mengubahnya, atur variabel lingkungan melalui terminal sebelum menjalankan skrip.

### 2. Menjalankan Layanan Docker

Jalankan MongoDB, MinIO, dan mongo-express menggunakan Docker Compose:

```powershell
docker compose --env-file .env -f docker/docker-compose.yml up -d mongo minio mongo-express redis
```

Pastikan seluruh container berhasil dijalankan sebelum melanjutkan ke tahap berikutnya.

### 3. Menyiapkan Environment Python

Buat dan aktifkan virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\activate
```

Untuk macOS/Linux:

```bash
source .venv/bin/activate
```

Install seluruh dependency yang dibutuhkan oleh backend dan ETL:

```bash
pip install -r backend/requirements.txt -r etl/requirements.txt
```

Dependency tersebut juga mencakup `scikit-learn` yang digunakan dalam proses clustering.

### 4. Menyiapkan Database dan Data

**Cara cepat (satu perintah).** Skrip berikut menjalankan seluruh langkah 4 dan 5, ditambah data Peta Klaster Harga:

```bash
python etl/run_all.py --limit 50000    # uji cepat; hapus --limit untuk impor penuh
```

Tambahkan `--dry-run` untuk melihat rencananya tanpa menjalankan, `--skip-minio` bila MinIO tidak aktif, atau `--skip-clustering` untuk melewati data peta. Langkah impor dilewati otomatis (dengan pesan) bila file CSV hasil `ETL.ipynb` belum ada. Semua langkah aman diulang.

Jika ingin menjalankan satu per satu, jalankan skrip berikut secara berurutan:

```bash
# Membuat koleksi dan indeks MongoDB
python etl/mongo/init_db.py

# Mengimpor data harga (50.000 baris untuk uji coba)
python etl/mongo/import_harga.py --limit 50000

# Membuat ringkasan harga bulanan
python etl/mongo/build_ringkasan.py
```

Jika ingin mengimpor seluruh data, hilangkan parameter `--limit 50000`. Perlu diperhatikan bahwa proses import penuh membutuhkan waktu lebih lama karena terdapat sekitar 4,6 juta dokumen.

Skrip `import_harga.py` membaca file berikut:

```text
etl/data/processed/harga_pangan_2025_2026_normalized.csv
```

Jika file tersebut belum tersedia, jalankan `etl/ETL.ipynb` terlebih dahulu. Proses ini membutuhkan dependency tambahan dari `backend/requirements-notebook.txt`.

Alternatifnya, file hasil pengolahan dapat diperoleh dari anggota tim.

### 5. Menjalankan Pipeline Perbandingan Wilayah

Pipeline ETL untuk fitur Perbandingan Wilayah dapat dijalankan secara manual melalui perintah berikut:

```powershell
cd etl
python -m pangan_etl.run_pipeline
cd ..
```

Jika MinIO tidak tersedia, tambahkan parameter `--skip-minio` agar proses pengarsipan dataset mentah dilewati.

### 6. Menjalankan Aplikasi Django

Masuk ke direktori backend dan jalankan development server:

```powershell
cd backend
python manage.py runserver
```

Setelah server berjalan, aplikasi dapat diakses melalui alamat berikut:

| Halaman | URL |
|---|---|
| Ringkasan Harga | http://127.0.0.1:8000/ |
| Perbandingan Wilayah | http://127.0.0.1:8000/perbandingan-wilayah/ |
| Analisis Tren Harga | http://127.0.0.1:8000/price-analysis/ |
| Peta Klaster Harga | http://127.0.0.1:8000/klaster-wilayah/ |

Khusus Peta Klaster Harga, halaman dapat langsung diakses tanpa menjalankan MongoDB maupun langkah 4 dan 5. Hal ini karena data yang digunakan sudah tersedia sebagai berkas statis di repository.

### Antarmuka Layanan Pendukung

Beberapa layanan yang dijalankan melalui Docker juga menyediakan antarmuka untuk memantau dan mengelola data.

| Layanan | Alamat | Login |
|---|---|---|
| mongo-express | http://localhost:8081 | Tanpa login |
| MinIO Console | http://localhost:9001 | `minioadmin` / `minioadmin` |
| Airflow | http://localhost:8080 | `admin` / `admin` |

### Menjalankan Airflow (Opsional)

Untuk mencatat pembaruan seluruh fitur di Airflow, jalankan layanan dari root proyek.

```powershell
docker compose -f docker/docker-compose.yml up -d --build airflow
```

Pada proses build pertama, Docker membutuhkan waktu beberapa menit untuk menyiapkan image dan menjalankan layanan Airflow.

1. Siapkan file mentah di `etl/data/dataset/`. Data November dan Desember 2026 masuk ke `data-2026.csv`.
2. Buka Airflow di http://127.0.0.1:8080, aktifkan DAG `panganpulse_full_refresh`, lalu klik **Trigger DAG**.
3. Pantau status dan log tiap tahap di tab **Grid**. DAG mengarsipkan RAW di MinIO, menjalankan sel normalisasi yang ditandai pada notebook, mengisi MongoDB, membangun data Harga Wajar dan Peringatan Lonjakan, dan menerbitkan ulang JSON klaster. Setelah semua task sukses, muat ulang web.

Riwayat dan log disimpan di `docker/airflow-state/` sehingga tetap tersedia saat container dibuat ulang. Gunakan DAG penuh tanpa menjalankan `etl/run_all.py` atau DAG Perbandingan Wilayah secara bersamaan karena ketiganya memakai data lokal yang sama.

### Menghentikan Layanan

Untuk menghentikan seluruh layanan Docker yang sedang berjalan:

```powershell
docker compose -f docker/docker-compose.yml down
```

## Pipeline ETL

Pipeline ETL menangani pengolahan data mulai dari pengecekan dataset mentah hingga validasi data yang sudah dimuat ke MongoDB.

Urutan prosesnya adalah sebagai berikut:

```text
cek_file_mentah
       |
       v
arsip_ke_minio
       |
       v
bersihkan_ringkas_bulanan
       |
       v
hitung_metrik
       |
       v
muat_ke_mongodb
       |
       v
validasi_data
```

Berikut penjelasan setiap tahap:

1. **`cek_file_mentah`**

   Memastikan seluruh 13 file dataset sumber tersedia sebelum pipeline dijalankan.

2. **`arsip_ke_minio`**

   Mengunggah dataset mentah ke bucket `raw` di MinIO. Proses upload dilewati jika ukuran file dan nilai SHA-256 masih sama dengan file yang sudah tersimpan.

3. **`bersihkan_ringkas_bulanan`**

   Mengubah format data dari wide menjadi long, membersihkan nilai harga, menyeragamkan nama komoditas, serta menghitung rata-rata harga bulanan untuk setiap wilayah.

4. **`hitung_metrik`**

   Menghitung selisih harga, peringkat wilayah, dan Coefficient of Variation (CV) untuk mengukur tingkat disparitas harga antarwilayah.

   Kategori disparitas ditentukan berdasarkan nilai CV:

   | Nilai CV | Tingkat Disparitas |
   |---|---|
   | Di bawah 15% | Rendah |
   | 15–30% | Sedang |
   | Di atas 30% | Tinggi |

5. **`muat_ke_mongodb`**

   Memasukkan hasil pengolahan ke koleksi MongoDB yang digunakan oleh fitur Perbandingan Wilayah.

6. **`validasi_data`**

   Memeriksa hasil pemuatan data untuk memastikan data yang tersimpan sesuai dengan hasil pengolahan.

Pipeline yang sama dapat dijalankan melalui dua cara:

- **Airflow:** Menggunakan DAG `panganpulse_regional_comparison` dengan jadwal eksekusi mingguan.
- **Manual:** Menjalankan modul `pangan_etl.run_pipeline` secara langsung.

```bash
python -m pangan_etl.run_pipeline
```

Tersedia juga beberapa parameter tambahan:

- `--skip-minio`: Melewati proses pengarsipan dataset ke MinIO.
- `--skip-load`: Melewati proses pemuatan data ke MongoDB.

**Catatan:** DAG `panganpulse_full_refresh` menjalankan skrip di `etl/mongo/` untuk menyiapkan Dashboard dan Analisis Tren Harga.

## Peta Klaster Harga

Peta Klaster Harga dapat diakses melalui halaman `/klaster-wilayah/`. Fitur ini menampilkan peta 38 provinsi di Indonesia berdasarkan tingkat harga relatif untuk satu komoditas pada satu bulan.

Pengguna dapat memilih komoditas, bulan, algoritma clustering, dan provinsi untuk melihat hasil pengelompokan beserta detailnya.

### Cara Kerja

Proses pembentukan klaster dilakukan melalui beberapa tahap:

1. **Pengambilan data**

   Skrip `etl/regional_clustering_monthly.py` membaca `etl/data/processed/regional_monthly_prices.csv`, yaitu rata-rata harga bulanan setiap kabupaten/kota dari seluruh dataset (keluaran pipeline ETL). Tidak ada pengambilan sampel. Komoditas yang dipakai adalah yang tersedia sekurang-kurangnya 20 bulan (saat ini 13 komoditas, Januari 2025 sampai November 2026).

2. **Perhitungan indeks harga relatif**

   Untuk setiap provinsi, bulan, dan komoditas, sistem menghitung median dari rata-rata harga bulanan seluruh kabupaten/kota di provinsi tersebut. Nilai tersebut kemudian dibandingkan dengan median provinsi lain pada komoditas dan bulan yang sama.

   Hasil perbandingan berupa indeks harga relatif. Nilai 100 menunjukkan bahwa harga suatu provinsi setara dengan median provinsi pembanding.

3. **Pengelompokan wilayah**

   Indeks harga relatif dikelompokkan menjadi tiga klaster, yaitu relatif rendah, menengah, dan relatif tinggi.

   Terdapat tiga algoritma yang digunakan:

   - **K-Means:** Mengelompokkan data berdasarkan kedekatan terhadap pusat klaster.
   - **Gaussian Mixture Model (GMM):** Mengelompokkan data berdasarkan probabilitas keanggotaannya pada distribusi Gaussian.
   - **Ward (Agglomerative Clustering):** Mengelompokkan data secara hierarkis dengan meminimalkan peningkatan variasi dalam klaster.

   Kualitas hasil pengelompokan diukur menggunakan skor silhouette.

4. **Penyimpanan dan visualisasi**

   Hasil clustering disimpan dalam `backend/static/regional_clustering/monthly.json`.

   Halaman kemudian membaca file tersebut bersama `provinces.geojson` sebagai data batas wilayah, lalu menampilkan peta menggunakan SVG.

Provinsi yang memiliki kurang dari tiga provinsi pembanding atau tidak memiliki observasi pada bulan yang dipilih akan ditampilkan dengan status **Data kurang**.

Di bawah filter, halaman juga menampilkan **nama komoditas pada file sumber** untuk tahun bulan yang dipilih, karena pipeline menyamakan nama antartahun. Contohnya `GULA PASIR` pada 2025 dan `GULA PASIR CURAH` pada 2026. Nama ini dibaca dari kolom `Komoditas` file mentah di `etl/data/dataset/` (opsi `--raw-dir` pada skrip untuk folder lain).

### Membuat Ulang Data Klaster

File `monthly.json` sudah tersedia di repository sehingga halaman Peta Klaster Harga dapat langsung digunakan tanpa menjalankan proses clustering kembali.

Jika ingin menghasilkan ulang data klaster, pastikan pipeline ETL sudah pernah dijalankan (`python etl/run_all.py`, atau `cd etl && python -m pangan_etl.run_pipeline --skip-minio --skip-load`) sehingga `regional_monthly_prices.csv` tersedia, lalu jalankan perintah berikut dari root proyek:

```powershell
python etl/regional_clustering_monthly.py
```

Proses ini membutuhkan dependency `scikit-learn` yang sudah tersedia melalui instalasi dependency ETL.

## Endpoint API

Aplikasi menyediakan beberapa endpoint untuk mengambil data yang ditampilkan pada dashboard.

| Endpoint | Parameter | Keterangan |
|---|---|---|
| `GET /api/ringkasan` | `periode`, `pembanding` (YYYY-MM), `ukuran` (`rata_rata` bawaan / `median`), `ambang` (5, 10, 15, 20), `provinsi`, `kabupaten_kota` | Data Dashboard: harga per komoditas, tren bulanan, sebaran provinsi, dan status data. Data daerah selalu memakai rata-rata. |
| `GET /api/ringkasan/wilayah` | `level`, `periode`, `pembanding`, `ambang`, `arah` (`naik` / `turun` / `semua`), `komoditas`, `provinsi`, `batas` | Wilayah yang harganya berubah antara dua periode (daftar di Dashboard). |
| `GET /api/daerah` | - | Daftar provinsi dan kabupaten/kota untuk pilihan "Daerahku". |
| `GET /api/daerah/ringkasan` | `provinsi`, `kabupaten_kota` (opsional), `periode`, `pembanding`, `ambang` | Harga rata-rata bulanan, perubahan, dan lonjakan satu daerah (dari data Perbandingan Wilayah). |
| `GET /api/cek-harga` | `komoditas`, `wilayah` (`Provinsi` atau `Provinsi\|Kab/Kota`), `periode` (opsional) | Label, kalimat ringkas, dan riwayat satu daerah. |
| `GET /api/peringatan` | `level`, `periode`, `ambang`, `provinsi` (opsional) | Wilayah yang harganya melonjak. |
| `GET /api/tren/options/` | - | Menyediakan pilihan filter komoditas, wilayah, dan periode. |
| `GET /api/tren/` | `komoditas`, `kabupaten_kota`, serta `periode` (YYYY-MM) atau `start_date` dan `end_date` (YYYY-MM-DD) | Mengambil deret harga harian, ringkasan statistik, dan status tren. |
| `GET /api/detail/` | `komoditas`, `kabupaten_kota`, `tanggal` (YYYY-MM-DD) | Mengambil detail catatan harga dan anomali pada tanggal tertentu. |

### Penentuan Status Tren

Status tren harga ditentukan berdasarkan nilai Coefficient of Variation (CV) dan perubahan harga dari awal hingga akhir periode pengamatan.

| Kondisi | Status Tren |
|---|---|
| CV di atas 5% | Berfluktuasi Tinggi |
| CV tidak lebih dari 5% dan perubahan harga di atas +1% | Cenderung Naik |
| CV tidak lebih dari 5% dan perubahan harga di bawah -1% | Cenderung Turun |
| CV tidak lebih dari 5% dan perubahan harga berada di antara -1% hingga +1% | Stabil |

Jika terjadi error pada server, API akan mengembalikan pesan error generik. Detail teknis dapat diperiksa melalui log Django pada terminal tempat server dijalankan.

## Tes

Pengujian dilakukan untuk memastikan fungsi backend dan pipeline ETL berjalan sesuai dengan yang diharapkan.

Terdapat dua kelompok pengujian:

### 1. Tes Django

<<<<<<< HEAD
Menjalankan 68 tes untuk aplikasi backend:
=======
Menjalankan 78 tes untuk aplikasi backend:
>>>>>>> 3c19e41ebd3bd35469d1b780d4f9557cb4570298

```powershell
cd backend
python manage.py test apps
cd ..
```

### 2. Tes ETL

Menjalankan 35 tes untuk pipeline ETL, mesin data, SUS, klaster, dan skrip `run_all.py`. Pengujian menggunakan `mongomock` sebagai mock MongoDB sehingga tidak membutuhkan koneksi ke database yang sebenarnya.

```powershell
cd etl
python -m pytest tests
cd ..
```

### 3. Integrasi Berkelanjutan (CI)

Workflow GitHub Actions di `.github/workflows/ci.yml` berjalan otomatis pada setiap push dan Pull Request ke `dev` maupun `main`. Isinya: tes Django, tes ETL, dan pemeriksaan bahwa `backend/static/css/tailwind.css` sesuai dengan template (yang terakhir ini hanya peringatan dan tidak memblokir). Merge sebaiknya hanya dilakukan setelah tes Django dan tes ETL hijau.

## Gaya Tampilan

Semua halaman memakai satu pendekatan: token warna dan komponen di `backend/static/css/theme.css` (termasuk mode gelap), ditambah utilitas Tailwind yang sudah dibuild menjadi `backend/static/css/tailwind.css`, jadi tidak ada lagi ketergantungan pada CDN Tailwind. Jika menambah kelas Tailwind baru pada template atau JavaScript, bangun ulang CSS-nya (butuh Node.js):

```bash
cd backend
npx tailwindcss@3.4.17 -c tailwind.config.js -i static/css/tailwind.input.css -o static/css/tailwind.css --minify
```

## Konfigurasi

Seluruh konfigurasi lingkungan tersedia dalam file `.env.example`. Salin file tersebut menjadi `.env`, kemudian sesuaikan nilainya jika diperlukan.

| Variabel | Fungsi | Nilai Bawaan |
|---|---|---|
| `DJANGO_SECRET_KEY` | Secret key untuk Django. | Kunci pengembangan |
| `DJANGO_DEBUG` | Mengatur mode debug aplikasi. | `true` |
| `DJANGO_ALLOWED_HOSTS` | Daftar host yang diizinkan, dipisahkan dengan koma. | Kosong |
| `REDIS_URL` | Alamat cache Redis (opsional). | Kosong |
| `MONGO_URI` | URI koneksi MongoDB. | `mongodb://localhost:27017` |
| `MONGO_DB_NAME` | Nama database MongoDB. | `panganpulse` |
| `MINIO_ENDPOINT` | Endpoint layanan MinIO. | `localhost:9000` |
| `MINIO_ACCESS_KEY` | Access key MinIO. | `minioadmin` |
| `MINIO_SECRET_KEY` | Secret key MinIO. | `minioadmin` |
| `MINIO_SECURE` | Mengatur penggunaan koneksi HTTPS pada MinIO. | `false` |
| `MINIO_BUCKET_RAW` | Nama bucket untuk menyimpan dataset mentah. | `raw` |

### Konfigurasi untuk Server

Sebelum aplikasi dijalankan di lingkungan server, beberapa konfigurasi perlu disesuaikan:

- Atur `DJANGO_DEBUG=false`.
- Isi `DJANGO_SECRET_KEY` dengan secret key yang aman.
- Isi `DJANGO_ALLOWED_HOSTS` dengan daftar domain atau alamat host yang digunakan.

Django akan menolak aplikasi untuk berjalan jika mode debug dinonaktifkan tetapi secret key belum diisi.

Perlu diperhatikan bahwa kredensial bawaan MinIO dan Airflow hanya ditujukan untuk pengembangan lokal. Gunakan kredensial yang lebih aman untuk lingkungan server.

## Masalah Umum

Beberapa kendala yang mungkin ditemukan saat menjalankan proyek beserta langkah pemeriksaannya:

| Masalah | Kemungkinan Penyebab dan Solusi |
|---|---|
| Halaman tren kosong atau muncul pesan "Data harga belum tersedia". | Data harga belum diimpor ke MongoDB atau layanan MongoDB belum berjalan. Periksa container melalui `docker ps` dan pastikan proses import sudah dilakukan. |
| Django gagal terhubung ke MongoDB. | Pastikan container `panganpulse-mongo` berstatus healthy dan nilai `MONGO_URI` sudah sesuai. |
| Port bentrok (27017, 9000, 9001, 8080, atau 8081). | Terdapat aplikasi lain yang menggunakan port tersebut. Hentikan aplikasi yang sedang memakai port terkait atau sesuaikan konfigurasi port. |
| Muncul `ModuleNotFoundError`. | Pastikan virtual environment sudah aktif dan seluruh dependency sudah terpasang. Jika belum, jalankan kembali perintah `pip install` sesuai kebutuhan. |
| API mengembalikan error 500. | Periksa terminal tempat `runserver` dijalankan untuk melihat detail error yang terjadi. |
| Peta klaster menampilkan "Data peta gagal dimuat". | Berkas `monthly.json` atau `provinces.geojson` di `backend/static/regional_clustering/` tidak ditemukan. Pastikan branch `dev` sudah di-pull dan server dijalankan dari folder `backend`. |

## Keterbatasan

Beberapa bagian proyek masih memiliki keterbatasan yang dapat dikembangkan lebih lanjut:

- **Peta Klaster Harga:** Data klaster bersifat statis (`monthly.json`) sehingga tidak otomatis diperbarui ketika data di MongoDB berubah; jalankan ulang `etl/regional_clustering_monthly.py` (atau `etl/run_all.py`). Hanya 13 komoditas yang tersedia sepanjang 2025 sampai 2026 yang disertakan, dan klaster dibentuk dari satu indikator (indeks harga relatif).
- **Integrasi Airflow:** DAG `panganpulse_full_refresh` dipicu manual setelah data mentah diperbarui. DAG `panganpulse_regional_comparison` hanya memproses Perbandingan Wilayah.
- **Deployment Django:** Aplikasi Django belum dimasukkan sebagai layanan dalam `docker-compose.yml`, sehingga web masih dijalankan melalui development server menggunakan `runserver`.
- **Versi Image MinIO:** Image MinIO masih menggunakan tag `latest`. Penggunaan versi spesifik disarankan agar versi layanan lebih konsisten.
- **Ukuran Repository:** Dataset mentah (sekitar 58 MB) disimpan langsung di Git. Hasil olahan di `etl/data/processed/` kini diabaikan lewat `.gitignore`, tetapi riwayat commit lama masih menyimpan file olahan sehingga `git clone` tetap cukup berat.

## Tim

Pembagian kontribusi berikut disusun berdasarkan riwayat commit pada repository GitHub.

| GitHub | Kontribusi |
|---|---|
| `Wildann133` | Menyiapkan struktur proyek, mengembangkan ETL, dan melakukan normalisasi data melalui `ETL.ipynb`. |
| `kaindraa` | Menyiapkan MongoDB, mengembangkan proses import data dan ringkasan bulanan, serta membangun Dashboard. |
| `shafamirazka` | Mengembangkan fitur Perbandingan Wilayah, DAG Airflow, dan integrasi antarmuka. |
| `PejuangCS` | Mengembangkan backend Analisis Tren Harga dan proses pengarsipan dataset ke MinIO. |

## Alur Kerja Git

Pengembangan proyek menggunakan tiga jenis branch utama, yaitu branch fitur, `dev`, dan `main`.

Setiap perubahan dikerjakan pada branch masing-masing terlebih dahulu, kemudian digabungkan ke branch `dev` untuk proses integrasi. Setelah perubahan siap, branch `dev` dapat di-merge ke `main`.

**Alur pengembangan:**

```text
feature/<nama>  ->  dev  ->  main
```

Beberapa ketentuan yang digunakan dalam pengelolaan repository:

- Seluruh perubahan masuk ke branch `dev` terlebih dahulu.
- Branch `main` hanya menerima merge dari branch `dev`.
- Gunakan nama branch yang mencerminkan fitur atau perbaikan yang dikerjakan.
- Gunakan format pesan commit yang konsisten:

| Prefix | Penggunaan |
|---|---|
| `feat:` | Menambahkan fitur baru. |
| `fix:` | Memperbaiki bug atau kesalahan. |
| `chore:` | Melakukan perubahan konfigurasi atau pemeliharaan proyek. |
| `docs:` | Memperbarui dokumentasi. |
| `test:` | Menambahkan atau memperbarui pengujian. |
