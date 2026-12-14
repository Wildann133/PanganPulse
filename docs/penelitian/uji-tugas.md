# Uji tugas dan SUS (5–8 orang)

## Naskah
"Yang diuji alatnya, bukan kamu. Tolong bicarakan apa yang sedang kamu pikirkan. Kamu boleh berhenti kapan saja."

**Tugas:** *"Cari harga cabai rawit di kotamu bulan lalu, lalu nilai apakah harganya wajar."*

1. Putaran baseline: responden memakai sumber yang sudah ada (berkas data.go.id atau PIHPS).
2. Putaran PanganPulse: mulai dari beranda (jalurnya: Perbandingan Wilayah, pilih Daerahku dan komoditas).
3. Catat detik sampai responden menyatakan jawabannya (batas 5 menit) dan apakah jawabannya benar.
4. Separuh responden memulai dari PanganPulse, separuh dari baseline, untuk mengurangi efek belajar.

Isi `lembar_uji.csv` (satu baris per responden per sumber), lalu jalankan
`python etl/hitung_sus.py docs/penelitian/lembar_uji.csv`.

## SUS (1 = sangat tidak setuju, 5 = sangat setuju)

1. Saya ingin sering memakai alat ini.
2. Alat ini terasa rumit tanpa perlu.
3. Alat ini mudah digunakan.
4. Saya perlu bantuan orang teknis untuk memakai alat ini.
5. Fitur-fiturnya terpadu dengan baik.
6. Terlalu banyak hal yang tidak konsisten.
7. Kebanyakan orang akan cepat paham memakainya.
8. Alat ini merepotkan digunakan.
9. Saya merasa percaya diri memakainya.
10. Saya perlu belajar banyak dulu sebelum bisa memakainya.
