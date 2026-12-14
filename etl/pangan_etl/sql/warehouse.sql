-- Skema bintang: fakta_harga (grain: komoditas x kabupaten/kota x bulan) dan tiga dimensi.
-- Masukan: tabel `silver` (komoditas, provinsi, kabupaten_kota, periode, harga, n_obs).

CREATE TABLE dim_waktu AS
WITH per_bulan AS (
    SELECT periode, MAX(n_obs) AS hari FROM silver GROUP BY periode
),
ambang AS (SELECT MEDIAN(hari) * 0.6 AS minimal FROM per_bulan)
SELECT periode,
       CAST(LEFT(periode, 4) AS INTEGER)                                   AS tahun,
       CAST(RIGHT(periode, 2) AS INTEGER)                                  AS bulan,
       (CAST(RIGHT(periode, 2) AS INTEGER) + 2) // 3                       AS kuartal,
       CAST(LEFT(periode, 4) AS INTEGER) * 12 + CAST(RIGHT(periode, 2) AS INTEGER) AS idx,
       hari >= minimal                                                     AS lengkap
FROM per_bulan, ambang;

CREATE TABLE dim_komoditas AS
SELECT ROW_NUMBER() OVER (ORDER BY komoditas) AS komoditas_id, komoditas
FROM (SELECT DISTINCT komoditas FROM silver);

-- Hierarki wilayah: nasional -> provinsi -> kabupaten/kota
CREATE TABLE dim_wilayah AS
WITH prov AS (SELECT DISTINCT provinsi FROM silver),
     kab  AS (SELECT DISTINCT provinsi, kabupaten_kota FROM silver)
SELECT 'ID' AS wilayah_id, NULL AS induk_id, 'nasional' AS level, 'Indonesia' AS nama,
       '' AS provinsi, '' AS kabupaten_kota
UNION ALL
SELECT provinsi, 'ID', 'provinsi', provinsi, provinsi, '' FROM prov
UNION ALL
SELECT provinsi || '|' || kabupaten_kota, provinsi, 'kabupaten_kota', kabupaten_kota, provinsi, kabupaten_kota FROM kab;

-- CTE rekursif: jalur tiap wilayah dari akar (dipakai sebagai "remah roti" di halaman)
CREATE TABLE hierarki AS
WITH RECURSIVE pohon AS (
    SELECT wilayah_id, level, 0 AS kedalaman, [nama] AS jalur FROM dim_wilayah WHERE induk_id IS NULL
    UNION ALL
    SELECT w.wilayah_id, w.level, p.kedalaman + 1, list_append(p.jalur, w.nama)
    FROM dim_wilayah w JOIN pohon p ON w.induk_id = p.wilayah_id
)
SELECT * FROM pohon;

CREATE TABLE fakta_harga AS
SELECT k.komoditas_id, w.wilayah_id, s.periode, s.harga, s.n_obs
FROM silver s
JOIN dim_komoditas k USING (komoditas)
JOIN dim_wilayah w ON w.wilayah_id = s.provinsi || '|' || s.kabupaten_kota;
