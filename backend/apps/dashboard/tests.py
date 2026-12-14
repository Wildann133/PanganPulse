from unittest.mock import patch

import mongomock
from django.test import SimpleTestCase
from django.urls import reverse

from utils.nama import nama_komoditas

from . import daerah, services


def dok(median, n=100):
    return {"median": median, "rata_rata": median * 1.1, "n_observasi": n, "n_wilayah": 10, "minimum": median / 2, "maksimum": median * 2}


class BandingkanTests(SimpleTestCase):
    def test_persen_perubahan(self):
        hasil = services.bandingkan({"CABAI": dok(120)}, {"CABAI": dok(100)}, "median")
        self.assertEqual(hasil[0]["perubahan_pct"], 20.0)
        self.assertEqual(hasil[0]["nilai_pembanding"], 100)

    def test_komoditas_tanpa_pembanding_tidak_punya_perubahan(self):
        hasil = services.bandingkan({"BARU": dok(50)}, {"LAMA": dok(40)}, "median")
        self.assertIsNone(hasil[0]["perubahan_pct"])

    def test_memakai_ukuran_yang_dipilih(self):
        hasil = services.bandingkan({"X": dok(100)}, {"X": dok(100)}, "rata_rata")
        self.assertEqual(hasil[0]["nilai"], 110.00000000000001)
        self.assertEqual(hasil[0]["perubahan_pct"], 0.0)


class KpiTests(SimpleTestCase):
    def setUp(self):
        sekarang = {"A": dok(130), "B": dok(95), "C": dok(100), "D": dok(60)}
        sebelumnya = {"A": dok(100), "B": dok(100), "C": dok(100)}
        self.kpi = services.susun_kpi(services.bandingkan(sekarang, sebelumnya, "median"))

    def test_naik_dan_turun_terbesar(self):
        self.assertEqual(self.kpi["naik_terbesar"]["nama"], "A")
        self.assertEqual(self.kpi["turun_terbesar"]["nama"], "B")

    def test_lonjakan_memakai_ambang(self):
        self.assertEqual([k["nama"] for k in self.kpi["lonjakan"]], ["A"])

    def test_tertinggi_dan_terendah(self):
        self.assertEqual(self.kpi["tertinggi"][0]["nama"], "A")
        self.assertEqual(self.kpi["terendah"][0]["nama"], "D")

    def test_tanpa_kenaikan_tidak_ada_naik_terbesar(self):
        kpi = services.susun_kpi(services.bandingkan({"A": dok(90)}, {"A": dok(100)}, "median"))
        self.assertIsNone(kpi["naik_terbesar"])


class PeriodeTests(SimpleTestCase):
    daftar = [
        {"periode": "2026-09", "lengkap": True},
        {"periode": "2026-10", "lengkap": True},
        {"periode": "2026-11", "lengkap": False},
    ]

    def test_periode_awal_melewati_bulan_berjalan(self):
        self.assertEqual(services.pilih_periode_awal(self.daftar), "2026-10")

    def test_periode_sebelumnya(self):
        self.assertEqual(services.periode_sebelumnya(self.daftar, "2026-10"), "2026-09")
        self.assertIsNone(services.periode_sebelumnya(self.daftar, "2026-09"))


class AmbangDanRentangTests(SimpleTestCase):
    def test_ambang_bawaan_dan_pilihan(self):
        self.assertEqual(services.baca_ambang(None), services.AMBANG_LONJAKAN)
        self.assertEqual(services.baca_ambang("15"), 15.0)

    def test_ambang_di_luar_daftar_putih_ditolak(self):
        for mentah in ("7", "abc", "1e9", "-5"):
            with self.assertRaises(services.ParameterTidakValid):
                services.baca_ambang(mentah)

    def test_ambang_mengubah_daftar_lonjakan(self):
        data = services.bandingkan({"A": dok(112), "B": dok(103)}, {"A": dok(100), "B": dok(100)}, "median")
        self.assertEqual([k["nama"] for k in services.susun_kpi(data, 10.0)["lonjakan"]], ["A"])
        self.assertEqual([k["nama"] for k in services.susun_kpi(data, 5.0)["lonjakan"]], ["A"])
        self.assertEqual(services.susun_kpi(data, 20.0)["lonjakan"], [])

    def test_bandingkan_membawa_rentang_dan_wilayah(self):
        item = services.bandingkan({"A": dok(100)}, {}, "median")[0]
        self.assertEqual((item["minimum"], item["maksimum"], item["n_wilayah"]), (50, 200, 10))


def db_daerah():
    """MongoDB palsu: dua bulan, satu provinsi dan satu kota."""
    db = mongomock.MongoClient().panganpulse
    for periode, cabai, beras in (("2026-09", 40000, 14000), ("2026-10", 50000, 14140)):
        for level, nama in (("provinsi", "Jawa Barat"), ("kabupaten_kota", "Kota. Bogor")):
            for komoditas, harga in (("CABAI RAWIT", cabai), ("BERAS MEDIUM", beras)):
                db.regional_comparison_prices.insert_one({
                    "level": level, "periode": periode, "komoditas": komoditas, "provinsi": "Jawa Barat",
                    "nama_wilayah": nama, "harga_rata2": float(harga), "selisih_persen": 1.5})
    return db


class DaerahkuTests(SimpleTestCase):
    def test_daftar_daerah(self):
        self.assertEqual(daerah.daftar_daerah(db_daerah()), {"Jawa Barat": ["Kota. Bogor"]})

    def test_perubahan_dan_lonjakan_daerah(self):
        data = daerah.ringkasan_daerah(db_daerah(), "Jawa Barat", "", "2026-10", "2026-09", 10.0)
        self.assertEqual(data["level"], "provinsi")
        self.assertEqual([k["perubahan_pct"] for k in data["komoditas"]], [25.0, 1.0])
        self.assertEqual([k["nama"] for k in data["lonjakan"]], ["CABAI RAWIT"])

    def test_level_kabupaten_dan_tanpa_pembanding(self):
        data = daerah.ringkasan_daerah(db_daerah(), "Jawa Barat", "Kota. Bogor", "2026-09", "", 10.0)
        self.assertEqual(data["level"], "kabupaten_kota")
        self.assertEqual(data["lonjakan"], [])
        self.assertIsNone(data["komoditas"][0]["perubahan_pct"])

    def test_parameter_di_luar_data_ditolak(self):
        for args in (("Narnia", "", "2026-10", ""), ("Jawa Barat", "Kota. Depok", "2026-10", ""),
                     ("Jawa Barat", "", "1999-01", ""), ("Jawa Barat", "", "2026-10", "1999-01")):
            with self.assertRaises(services.ParameterTidakValid):
                daerah.ringkasan_daerah(db_daerah(), *args)

    def test_api(self):
        url = reverse("dashboard:api_ringkasan_daerah")
        with patch("apps.dashboard.views.get_db", return_value=db_daerah()):
            ok = self.client.get(url, {"provinsi": "Jawa Barat", "periode": "2026-10", "pembanding": "2026-09"})
            salah = self.client.get(url, {"provinsi": "Narnia", "periode": "2026-10"})
        self.assertEqual((ok.status_code, salah.status_code), (200, 400))

    def test_data_kosong_menjadi_503(self):
        with patch("apps.dashboard.views.get_db", return_value=mongomock.MongoClient().panganpulse):
            resp = self.client.get(reverse("dashboard:api_daerah"))
        self.assertEqual(resp.status_code, 503)


class JudulKabarTests(SimpleTestCase):
    def kpi(self, sekarang, sebelumnya):
        lama = {k: dok(v) for k, v in sebelumnya.items()}
        return services.susun_kpi(services.bandingkan({k: dok(v) for k, v in sekarang.items()}, lama, "median"))

    def test_menyebut_yang_naik_dan_turun(self):
        kpi = self.kpi({"CABAI MERAH": 125, "TELUR": 90}, {"CABAI MERAH": 100, "TELUR": 100})
        self.assertEqual(services.judul_kabar("2026-09", kpi), "Cabai Merah naik, Telur turun")

    def test_lebih_dari_dua_disingkat(self):
        kpi = self.kpi({"A": 150, "B": 140, "C": 130, "D": 120}, {"A": 100, "B": 100, "C": 100, "D": 100})
        self.assertEqual(services.judul_kabar("2026-09", kpi), "Harga A, B, dan 2 lainnya naik")

    def test_tanpa_kenaikan_dan_tanpa_pembanding(self):
        kpi = self.kpi({"A": 101}, {"A": 100})
        self.assertEqual(services.judul_kabar("2026-09", kpi), "Tidak ada kenaikan harga yang besar")
        self.assertIn("Belum ada bulan sebelumnya", services.judul_kabar(None, kpi))


class HalamanDashboardTests(SimpleTestCase):
    def test_memuat_daerah_dan_filter(self):
        resp = self.client.get(reverse("dashboard:home"))
        self.assertContains(resp, 'id="daerahku"')
        self.assertContains(resp, 'id="komoditas"')
        self.assertContains(resp, 'id="ambang"')
        self.assertContains(resp, "js/daerahku.js")


class NamaKomoditasTests(SimpleTestCase):
    def test_nama_tampilan(self):
        self.assertEqual(nama_komoditas("CABAI RAWIT"), "Cabai Rawit")
        self.assertEqual(nama_komoditas("IKAN KEMBUNG/IKAN GEMBUNG/ IKAN BANYAR"), "Ikan Kembung (data 2025)")
        self.assertEqual(nama_komoditas("IKAN KEMBUNG"), "Ikan Kembung")
