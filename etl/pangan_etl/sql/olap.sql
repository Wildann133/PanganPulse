-- OLAP: roll-up komoditas -> tahun -> provinsi di atas skema bintang.
-- Drill-down = baris dengan `tingkat` lebih rinci; slice/dice = WHERE pada kolomnya.
SELECT k.komoditas, t.tahun, w.provinsi,
       GROUPING(t.tahun, w.provinsi) AS tingkat,   -- 0 rinci, 1 per tahun, 3 per komoditas
       ROUND(AVG(f.harga), 2) AS harga_rata2, ROUND(MEDIAN(f.harga), 2) AS harga_median,
       COUNT(*) AS n_baris
FROM fakta_harga f
JOIN dim_komoditas k USING (komoditas_id)
JOIN dim_waktu t USING (periode)
JOIN dim_wilayah w USING (wilayah_id)
GROUP BY k.komoditas, ROLLUP (t.tahun, w.provinsi)
ORDER BY k.komoditas, t.tahun, w.provinsi;
