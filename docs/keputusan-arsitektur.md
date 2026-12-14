# Keputusan arsitektur (analisis, sebagian tidak diterapkan)

Beban: baca jauh lebih banyak daripada tulis, data berubah paling sering mingguan, silver 235 ribu baris
(sumber harian sekitar 4,6 juta observasi), satu server pengembangan.

**CAP / PACELC.** Pengembangan memakai satu node MongoDB, jadi CAP belum berlaku. Bila direplikasi, saat
partisi layanan baca sebaiknya tetap tersedia; saat normal latensi diutamakan daripada konsistensi terbaru
(PA/EL). Membaca data versi minggu lalu selama beberapa detik dapat diterima; data setengah jadi tidak,
karena itu publish memakai staging + rename.

**Replikasi dan sharding.** Replica set tiga node baru berguna bila layanan dibuka publik. Sharding belum
perlu: seluruh koleksi muat di satu node. Bila kelak perlu, kandidat shard key `gold_harga` adalah `_id` (hashed);
rename koleksi ber-shard tidak didukung dengan cara yang sama, sehingga mekanisme publish harus ditinjau.

| Teknologi | Kapan masuk akal | Mengapa belum sekarang |
|---|---|---|
| NewSQL (mis. CockroachDB) | Banyak penulisan transaksional lintas wilayah | Tidak ada transaksi pengguna |
| Hadoop / Spark | Data tidak muat atau terlalu lambat di satu mesin | DuckDB menghitung semuanya dalam hitungan detik |
| Cassandra | Tulis sangat tinggi, mis. harga per jam dari ribuan pasar | Tulis hanya berkala |
| Neo4j | Pertanyaan berbentuk jejaring, mis. rantai pasok antardaerah | Data tidak punya relasi distribusi |
