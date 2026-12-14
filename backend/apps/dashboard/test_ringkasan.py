from unittest.mock import patch

import mongomock
from django.test import SimpleTestCase
from django.urls import reverse

from . import ringkasan, services


def db_ringkasan():
    """MongoDB palsu: dua bulan, dua komoditas, nasional dan satu provinsi."""
    db = mongomock.MongoClient().panganpulse
    for periode, cabai, beras in (("2026-09", 40000, 14000), ("2026-10", 50000, 14000)):
        db.periode.insert_one({"periode": periode, "lengkap": True, "tanggal_akhir": periode + "-28",
                               "hari_observasi": 20, "jumlah_komoditas": 2})
        for komoditas, harga in (("CABAI RAWIT", cabai), ("BERAS MEDIUM", beras)):
            db.ringkasan_bulanan.insert_one({
                "periode": periode, "komoditas": komoditas, "median": harga, "rata_rata": harga + 100,
                "minimum": harga / 2, "maksimum": harga * 2, "n_observasi": 10, "n_wilayah": 2})
            db.regional_comparison_prices.insert_one({
                "level": "provinsi", "periode": periode, "komoditas": komoditas, "provinsi": "Jawa Barat",
                "nama_wilayah": "Jawa Barat", "harga_rata2": float(harga + 200), "selisih_persen": 1.5})
            db.regional_comparison_prices.insert_one({
                "level": "kabupaten_kota", "periode": periode, "komoditas": komoditas, "provinsi": "Jawa Barat",
                "nama_wilayah": "Kota. Bogor", "harga_rata2": float(harga + 300), "selisih_persen": 2.0})
    return db


class RingkasanTests(SimpleTestCase):
    def test_nasional_memuat_perubahan_tren_dan_sebaran(self):
        data = ringkasan.bangun(db_ringkasan(), ukuran="median")
        self.assertEqual((data["periode"], data["pembanding"]), ("2026-10", "2026-09"))
        cabai = next(k for k in data["komoditas"] if k["nama"] == "CABAI RAWIT")
        self.assertEqual(cabai["perubahan_pct"], 25.0)
        self.assertEqual(data["tren"]["CABAI RAWIT"], [["2026-09", 40000], ["2026-10", 50000]])
        self.assertEqual(data["sebaran"]["CABAI RAWIT"], [["Jawa Barat", 50200]])

    def test_daerah_selalu_rata_rata(self):
        data = ringkasan.bangun(db_ringkasan(), ukuran="median", provinsi="Jawa Barat")
        self.assertEqual(data["ukuran"], "rata_rata")
        self.assertEqual(data["komoditas"][0]["selisih_pct"], 1.5)

    def test_parameter_di_luar_data_ditolak(self):
        for kw in ({"periode": "1999-01"}, {"provinsi": "Narnia"}, {"ukuran": "modus"}, {"pembanding": "1999-01"}):
            with self.assertRaises(services.ParameterTidakValid):
                ringkasan.bangun(db_ringkasan(), **kw)

    def test_api(self):
        url = reverse("dashboard:api_ringkasan")
        with patch("apps.dashboard.views.get_db", return_value=db_ringkasan()):
            ok = self.client.get(url)
            salah = self.client.get(url, {"provinsi": "Narnia"})
        self.assertEqual((ok.status_code, salah.status_code), (200, 400))
        self.assertEqual(ok.json()["ukuran"], "rata_rata")


class WilayahBerubahTests(SimpleTestCase):
    def test_mengikuti_pembanding_dan_arah(self):
        db = db_ringkasan()
        naik = ringkasan.wilayah_berubah(db, ambang="5")
        self.assertEqual((naik["pembanding"], naik["jumlah"]), ("2026-09", 1))
        self.assertEqual(naik["items"][0]["komoditas"], "CABAI RAWIT")
        turun = ringkasan.wilayah_berubah(db, periode="2026-09", pembanding="2026-10", ambang="5", arah="turun")
        self.assertEqual((turun["pembanding"], turun["jumlah"]), ("2026-10", 1))

    def test_jumlah_tidak_terpotong_batas(self):
        hasil = ringkasan.wilayah_berubah(db_ringkasan(), level="kabupaten_kota", ambang="5", arah="semua", batas=1)
        self.assertEqual((hasil["jumlah"], len(hasil["items"])), (1, 1))

    def test_tanpa_bulan_sebelumnya_kosong(self):
        self.assertEqual(ringkasan.wilayah_berubah(db_ringkasan(), periode="2026-09")["jumlah"], 0)

    def test_parameter_salah_ditolak(self):
        for kw in ({"level": "pulau"}, {"arah": "samping"}, {"ambang": "7"}, {"batas": "x"}, {"pembanding": "1999-01"}):
            with self.assertRaises(services.ParameterTidakValid):
                ringkasan.wilayah_berubah(db_ringkasan(), **kw)
