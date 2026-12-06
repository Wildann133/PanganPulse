# PanganPulse

PanganPulse merupakan dashboard pemantauan harga pangan di Indonesia yang menyajikan ringkasan harga bulanan, perbandingan harga antarwilayah, serta analisis tren harga harian berdasarkan komoditas dan kabupaten/kota.

**Tech Stack:** Django 5 · MongoDB · pandas · Apache Airflow · MinIO · Plotly

## Daftar Isi

- [Fitur dan Status](#fitur-dan-status)
- [Data](#data)
- [Arsitektur dan Struktur Proyek](#arsitektur-dan-struktur-proyek)
- [Menjalankan Secara Lokal](#menjalankan-secara-lokal)
- [Pipeline ETL](#pipeline-etl)
- [Endpoint API](#endpoint-api)
- [Tes](#tes)
- [Konfigurasi](#konfigurasi)
- [Masalah Umum](#masalah-umum)
- [Keterbatasan](#keterbatasan)
- [Tim](#tim)
- [Alur Kerja Git](#alur-kerja-git)

## Fitur dan Status

| Fitur | URL | Status | Keterangan |
|---|---|---|---|
| Ringkasan Harga (Dashboard) | `/` | Selesai | Menampilkan median atau rata-rata harga setiap komoditas per periode, termasuk kenaikan dan penurunan harga serta filter berdasarkan ambang perubahan. |
| Perbandingan Wilayah | `/perbandingan-wilayah/` | Selesai | Membandingkan harga antarwilayah melalui selisih harga, peringkat wilayah, dan tingkat disparitas menggunakan Coefficient of Variation (CV). |
| Analisis Tren Harga | `/price-analysis/` | Selesai | Menampilkan tren harga harian, ringkasan statistik, status tren, serta detail harga pada tanggal tertentu melalui interaksi dengan titik grafik. |
| Pipeline ETL + Airflow + MinIO | - | Selesai | Menangani pembersihan dan pengolahan data, pengarsipan dataset mentah, perhitungan metrik, hingga pemuatan data ke MongoDB. |
| Regional Clustering | - | Belum diimplementasikan | Aplikasi Django masih berupa kerangka awal. Persiapan matriks untuk proses clustering sudah tersedia di `etl/ETL.ipynb`. |

## Data

- **Sumber:** https://data.go.id/dataset/dataset/nilai-harga-rata-rata-barang-kebutuhan-pokok
- **Cakupan:** Data harga harian setiap komoditas di tingkat kabupaten/kota dari seluruh provinsi di Indonesia, mencakup periode 2 Januari 2025 hingga 13 November 2026.
- **Dataset mentah:** Terdiri dari 12 file bulanan tahun 2025 (`januari.csv` hingga `desember.csv`) dengan format lebar (wide format) dan kolom tanggal, serta satu file `data-2026.csv` dengan format UTF-16, pemisah tab, dan pemisah ribuan berupa titik. Seluruh file tersedia di `etl/data/dataset/`.
- **Data hasil pengolahan:** Menghasilkan sekitar 4,6 juta observasi harga. Baris dengan nilai harga kosong atau nonnumerik dihapus selama proses pembersihan. Ringkasan proses ETL dapat dilihat di `etl/data/processed/etl_log.csv`.
- **Normalisasi komoditas:** Nama komoditas diseragamkan antarperiode melalui mapping yang tersedia di `etl/pangan_etl/config.py`. Sebagai contoh, `CABAI MERAH BESAR` diseragamkan menjadi `CABAI MERAH`.

Folder `etl/data/processed/` tidak disertakan dalam repository Git karena ukuran datanya cukup besar, yaitu lebih dari 1 GB. Seluruh isinya dapat dihasilkan kembali melalui `etl/ETL.ipynb` dan pipeline ETL.

## Arsitektur dan Struktur Proyek

Secara umum, alur pengolahan data PanganPulse dimulai dari dataset CSV mentah yang diproses melalui ETL. Hasil pengolahan kemudian dimuat ke MongoDB untuk digunakan oleh aplikasi Django. Sementara itu, dataset mentah diarsipkan ke MinIO.

Airflow digunakan untuk menjalankan pipeline secara terjadwal.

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
```

Struktur utama repository:

```text
backend/   Django. Berisi aplikasi dashboard, regional_comparison,
           price_analysis, dan regional_clustering (belum diimplementasikan).

etl/       Pipeline ETL (pangan_etl), skrip MongoDB (mongo),
           ETL.ipynb, dan pengujian (tests).

airflow/   DAG panganpulse_regional_comparison.

docker/    docker-compose.yml untuk menjalankan MongoDB,
           mongo-express, MinIO, dan Airflow.
```

**Koleksi MongoDB**

Seluruh data disimpan dalam database `panganpulse`, dengan koleksi berikut:

- `harga_pangan`
- `komoditas`
- `wilayah`
- `periode`
- `ringkasan_bulanan`
- `etl_log`
- `regional_comparison_prices`
- `regional_comparison_summary`

## Menjalankan Secara Lokal

### Prasyarat

Pastikan beberapa kebutuhan berikut sudah tersedia sebelum menjalankan proyek:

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
docker compose --env-file .env -f docker/docker-compose.yml up -d mongo minio mongo-express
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

### 4. Menyiapkan Database dan Data

Jalankan skrip berikut secara berurutan:

```bash
# Membuat koleksi dan indeks MongoDB
python etl/mongo/init_db.py

# Mengimpor data harga (50.000 baris untuk uji coba)
python etl/mongo/import_harga.py --limit 50000

# Membuat ringkasan harga bulanan
python etl/mongo/build_ringkasan.py
```

Jika ingin mengimpor seluruh data, hilangkan parameter `--limit 50000`. Perlu diperhatikan bahwa proses import penuh membutuhkan waktu lebih lama karena terdapat sekitar 4,6 juta dokumen.

Skrip `import_harga.py` membaca file:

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

### Antarmuka Layanan Pendukung

Beberapa layanan yang dijalankan melalui Docker juga menyediakan antarmuka untuk memantau dan mengelola data.

| Layanan | Alamat | Login |
|---|---|---|
| mongo-express | http://localhost:8081 | Tanpa login |
| MinIO Console | http://localhost:9001 | `minioadmin` / `minioadmin` |
| Airflow | http://localhost:8080 | `admin` / `admin` |

### Menjalankan Airflow (Opsional)

Airflow digunakan untuk menjalankan pipeline ETL secara terjadwal. Untuk menjalankannya, gunakan perintah berikut:

```powershell
docker compose --env-file .env -f docker/docker-compose.yml up -d --build airflow
```

Pada proses build pertama, Docker membutuhkan waktu beberapa menit untuk menyiapkan image dan menjalankan layanan Airflow.

### Menghentikan Layanan

Untuk menghentikan seluruh layanan Docker yang sedang berjalan:

```powershell
docker compose -f docker/docker-compose.yml down
```

## Pipeline ETL

Pipeline ETL menangani proses pengolahan data mulai dari pengecekan dataset mentah hingga validasi data yang sudah dimuat ke MongoDB.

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

1. **`cek_file_mentah`**: Memastikan seluruh 13 file dataset sumber tersedia sebelum pipeline dijalankan.

2. **`arsip_ke_minio`**: Mengunggah dataset mentah ke bucket `raw` di MinIO. Proses upload dilewati jika ukuran file dan nilai SHA-256 masih sama dengan file yang sudah tersimpan.

3. **`bersihkan_ringkas_bulanan`**: Mengubah format data dari wide menjadi long, membersihkan nilai harga, menyeragamkan nama komoditas, serta menghitung rata-rata harga bulanan untuk setiap wilayah.

4. **`hitung_metrik`**: Menghitung selisih harga, peringkat wilayah, dan Coefficient of Variation (CV) untuk mengukur tingkat disparitas harga antarwilayah.

   Kategori disparitas ditentukan berdasarkan nilai CV:

   | Nilai CV | Tingkat Disparitas |
   |---|---|
   | Di bawah 15% | Rendah |
   | 15–30% | Sedang |
   | Di atas 30% | Tinggi |

5. **`muat_ke_mongodb`**: Memasukkan hasil pengolahan ke koleksi MongoDB yang digunakan oleh fitur Perbandingan Wilayah.

6. **`validasi_data`**: Memeriksa hasil pemuatan data untuk memastikan data yang tersimpan sesuai dengan hasil pengolahan.

Pipeline yang sama dapat dijalankan melalui dua cara:

- **Airflow:** Menggunakan DAG `panganpulse_regional_comparison` dengan jadwal eksekusi mingguan.
- **Manual:** Menjalankan modul `pangan_etl.run_pipeline` secara langsung.

```bash
python -m pangan_etl.run_pipeline
```

Tersedia juga beberapa parameter tambahan:

- `--skip-minio`: Melewati proses pengarsipan dataset ke MinIO.
- `--skip-load`: Melewati proses pemuatan data ke MongoDB.

**Catatan:** Skrip di `etl/mongo/` digunakan untuk menyiapkan data Dashboard dan Analisis Tren Harga. Proses tersebut belum menjadi bagian dari DAG Airflow sehingga masih perlu dijalankan secara manual.

## Endpoint API

Aplikasi menyediakan beberapa endpoint untuk mengambil data yang ditampilkan pada dashboard.

| Endpoint | Parameter | Keterangan |
|---|---|---|
| `GET /api/ringkasan` | `periode`, `pembanding` (YYYY-MM), `ukuran` (`median` / `rata_rata`), `ambang` (5, 10, 15, 20) | Mengambil data ringkasan harga untuk Dashboard. |
| `GET /api/tren/options/` | - | Menyediakan pilihan filter komoditas, wilayah, dan periode. |
| `GET /api/tren/` | `komoditas`, `kabupaten_kota`, serta `periode` (YYYY-MM) atau `start_date` dan `end_date` (YYYY-MM-DD) | Mengambil deret harga harian, ringkasan statistik, dan status tren. |
| `GET /api/detail/` | `komoditas`, `kabupaten_kota`, `tanggal` (YYYY-MM-DD) | Mengambil detail catatan harga dan anomali pada tanggal tertentu. |

**Penentuan Status Tren**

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

**1. Tes Django**

Menjalankan 35 tes untuk aplikasi backend:

```powershell
cd backend
python manage.py test apps
cd ..
```

**2. Tes ETL**

Menjalankan 11 tes untuk pipeline ETL. Pengujian menggunakan `mongomock` sebagai mock MongoDB sehingga tidak membutuhkan koneksi ke database yang sebenarnya.

```powershell
cd etl
python -m pytest tests
cd ..
```

## Konfigurasi

Seluruh konfigurasi lingkungan tersedia dalam file `.env.example`. Salin file tersebut menjadi `.env`, kemudian sesuaikan nilainya jika diperlukan.

| Variabel | Fungsi | Nilai Bawaan |
|---|---|---|
| `DJANGO_SECRET_KEY` | Secret key untuk Django. | Kunci pengembangan |
| `DJANGO_DEBUG` | Mengatur mode debug aplikasi. | `true` |
| `DJANGO_ALLOWED_HOSTS` | Daftar host yang diizinkan, dipisahkan dengan koma. | Kosong |
| `MONGO_URI` | URI koneksi MongoDB. | `mongodb://localhost:27017` |
| `MONGO_DB_NAME` | Nama database MongoDB. | `panganpulse` |
| `MINIO_ENDPOINT` | Endpoint layanan MinIO. | `localhost:9000` |
| `MINIO_ACCESS_KEY` | Access key MinIO. | `minioadmin` |
| `MINIO_SECRET_KEY` | Secret key MinIO. | `minioadmin` |
| `MINIO_SECURE` | Mengatur penggunaan koneksi HTTPS pada MinIO. | `false` |
| `MINIO_BUCKET_RAW` | Nama bucket untuk menyimpan dataset mentah. | `raw` |

**Konfigurasi untuk server**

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

## Keterbatasan

Beberapa bagian proyek masih memiliki keterbatasan yang dapat dikembangkan lebih lanjut:

- **Regional Clustering:** Fitur clustering wilayah belum diimplementasikan. Saat ini, aplikasi Django baru berupa kerangka awal dan persiapan matriks clustering tersedia di `etl/ETL.ipynb`.
- **Integrasi Airflow:** DAG Airflow baru mencakup pipeline Regional Comparison. Proses pengolahan data untuk Dashboard dan Analisis Tren Harga melalui skrip `etl/mongo/` masih dijalankan secara manual.
- **Deployment Django:** Aplikasi Django belum dimasukkan sebagai layanan dalam `docker-compose.yml`, sehingga web masih dijalankan melalui development server menggunakan `runserver`.
- **Versi Image MinIO:** Image MinIO masih menggunakan tag `latest`. Penggunaan versi spesifik disarankan agar versi layanan lebih konsisten.
- **Ukuran Repository:** Dataset mentah dengan ukuran sekitar 58 MB masih disimpan langsung di repository Git.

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

Setiap perubahan dikembangkan pada branch masing-masing terlebih dahulu, kemudian digabungkan ke branch `dev` untuk proses integrasi. Setelah perubahan siap, branch `dev` dapat di-merge ke `main`.

Alur pengembangan:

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