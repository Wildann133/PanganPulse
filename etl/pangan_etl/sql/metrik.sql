-- Metrik "Cek Harga Wajar" untuk level kabupaten/kota dan provinsi.
-- Harga provinsi = rata-rata kabupaten/kota (sama dengan Perbandingan Wilayah).
-- Kabupaten/kota dibandingkan dengan MEDIAN provinsinya; provinsi dengan median antarprovinsi.
-- Parameter diganti oleh lakehouse.py: {mahal} {murah} {tajam} (persen).

CREATE TABLE metrik AS
WITH kab AS (
    SELECT f.komoditas_id, f.wilayah_id, w.provinsi, 'kabupaten_kota' AS level, f.periode, f.harga
    FROM fakta_harga f JOIN dim_wilayah w USING (wilayah_id)
),
prov AS (
    SELECT komoditas_id, provinsi AS wilayah_id, provinsi, 'provinsi' AS level, periode, AVG(harga) AS harga,
           MEDIAN(harga) AS median_kab
    FROM kab GROUP BY komoditas_id, provinsi, periode
),
nasional AS (
    SELECT komoditas_id, periode, MEDIAN(harga) AS median_nasional, AVG(harga) AS rata_nasional FROM prov GROUP BY komoditas_id, periode
),
gabung AS (
    SELECT u.*, n.median_nasional, n.rata_nasional, t.idx,
           CASE WHEN u.level = 'kabupaten_kota' THEN p.median_kab ELSE n.median_nasional END AS median_pembanding,
           COUNT(*) FILTER (WHERE u.level = 'kabupaten_kota')
               OVER (PARTITION BY u.komoditas_id, u.periode, u.provinsi) AS n_kabkota
    FROM (SELECT * FROM kab
          UNION ALL SELECT komoditas_id, wilayah_id, provinsi, level, periode, harga FROM prov) u
    JOIN nasional n USING (komoditas_id, periode)
    JOIN prov p ON p.komoditas_id = u.komoditas_id AND p.provinsi = u.provinsi AND p.periode = u.periode
    JOIN dim_waktu t ON t.periode = u.periode
),
jendela AS (
    SELECT *,
           -- LAG hanya sah bila bulan sebelumnya benar-benar bersebelahan
           CASE WHEN idx - LAG(idx) OVER deret = 1 THEN LAG(harga) OVER deret END AS harga_lalu,
           AVG(harga) OVER (PARTITION BY komoditas_id, wilayah_id ORDER BY idx
                            RANGE BETWEEN 2 PRECEDING AND CURRENT ROW) AS rata3,
           PERCENT_RANK() OVER (PARTITION BY komoditas_id, level, periode ORDER BY harga) AS persentil,
           DENSE_RANK() OVER (PARTITION BY komoditas_id, level, periode ORDER BY harga DESC) AS peringkat,
           COUNT(*) OVER (PARTITION BY komoditas_id, level, periode) AS total_wilayah
    FROM gabung
    WINDOW deret AS (PARTITION BY komoditas_id, wilayah_id ORDER BY idx)
),
-- "gaps and islands": nomor pulau bertambah setiap kali kenaikan terputus
pulau AS (
    SELECT *,
           COUNT(*) FILTER (WHERE harga_lalu IS NULL OR harga <= harga_lalu)
               OVER (PARTITION BY komoditas_id, wilayah_id ORDER BY idx) AS grup_naik,
           COUNT(*) FILTER (WHERE harga_lalu IS NULL OR harga >= harga_lalu)
               OVER (PARTITION BY komoditas_id, wilayah_id ORDER BY idx) AS grup_turun
    FROM jendela
),
beruntun AS (
    SELECT *,
           COUNT(*) FILTER (WHERE harga > harga_lalu)
               OVER (PARTITION BY komoditas_id, wilayah_id, grup_naik ORDER BY idx) AS bulan_naik,
           COUNT(*) FILTER (WHERE harga < harga_lalu)
               OVER (PARTITION BY komoditas_id, wilayah_id, grup_turun ORDER BY idx) AS bulan_turun
    FROM pulau
),
hitung AS (
    SELECT *,
           (harga / median_pembanding - 1) * 100 AS selisih_pct,
           (harga / harga_lalu - 1) * 100        AS perubahan_pct
    FROM beruntun
)
SELECT komoditas_id, wilayah_id, level, periode, n_kabkota,
       ROUND(harga, 2) AS harga, ROUND(median_pembanding, 2) AS median_pembanding,
       ROUND(median_nasional, 2) AS median_nasional,
       ROUND(rata_nasional, 2) AS rata_nasional, ROUND(selisih_pct, 2) AS selisih_pct,
       ROUND(perubahan_pct, 2) AS perubahan_pct, ROUND(rata3, 2) AS rata3,
       ROUND(persentil * 100, 1) AS persentil, peringkat, total_wilayah, bulan_naik, bulan_turun,
       CASE WHEN selisih_pct >  {mahal} THEN 'mahal'
            WHEN selisih_pct < -{murah} THEN 'murah'
            ELSE 'wajar' END AS label,
       COALESCE(perubahan_pct >= {tajam}, FALSE) AS naik_tajam
FROM hitung;
