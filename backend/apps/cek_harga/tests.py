from unittest.mock import patch

import mongomock
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings
from django.urls import reverse

from . import services


def bulan(periode, harga, label="wajar", **lain):
    return {"periode": periode, "harga": harga, "median_pembanding": 70000, "median_nasional": 65000,
            "selisih_pct": round((harga / 70000 - 1) * 100, 2), "perubahan_pct": 5.0, "rata3": harga,
            "persentil": 80.0, "peringkat": 2, "total_wilayah": 10, "bulan_naik": 3, "bulan_turun": 0,
            "n_kabkota": 3, "label": label, "naik_tajam": False, **lain}


def isi_gold(db, versi="v1"):
    db.gold_harga.insert_many([
        {"_id": "meta", "versi": versi, "dibuat_pada": versi, "komoditas": ["CABAI RAWIT"],
         "periode": [{"periode": "2026-10", "lengkap": True}, {"periode": "2026-11", "lengkap": False}],
         "wilayah": [{"provinsi": "Jawa Barat", "kabupaten_kota": ["Kota Bogor"]}]},
        {"_id": "cek|CABAI RAWIT|Jawa Barat|Kota Bogor", "jalur": ["Indonesia", "Jawa Barat", "Kota Bogor"],
         "riwayat": [bulan("2026-10", 78400, "mahal"), bulan("2026-11", 70000)]},
        {"_id": "peringkat|CABAI RAWIT|2026-10", "median_nasional": 65000,
         "items": [{"provinsi": "Jawa Barat", "harga": 78400, "peringkat": 1, "selisih_pct": 20.0}]},
        {"_id": "lonjakan|provinsi|2026-10", "items": [
            {"komoditas": "CABAI RAWIT", "wilayah": "Jawa Barat", "provinsi": "Jawa Barat",
             "harga": 78400, "perubahan_pct": 12.0, "bulan_naik": 3},
            {"komoditas": "CABAI RAWIT", "wilayah": "Bali", "provinsi": "Bali",
             "harga": 50000, "perubahan_pct": 6.0, "bulan_naik": 1}]},
    ])


class Dasar(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.db = mongomock.MongoClient().db
        isi_gold(self.db)
        patcher = patch("apps.cek_harga.views.get_db", return_value=self.db)
        patcher.start()
        self.addCleanup(patcher.stop)

    def cek(self, **param):
        return self.client.get(reverse("cek_harga:api_cek_harga"), {
            "komoditas": "CABAI RAWIT", "wilayah": "Jawa Barat|Kota Bogor", **param})


class ServicesTests(Dasar):
    def test_kalimat_awam_dan_bulan_awal_adalah_bulan_lengkap(self):
        data = self.cek().json()
        self.assertEqual(data["periode"], "2026-10")
        self.assertEqual(data["kalimat"], "Harga Cabai Rawit di Kota Bogor Rp78.400: 12% di atas harga tengah "
                         "Jawa Barat, lebih mahal daripada 80% kabupaten/kota lain, naik 3 bulan berturut-turut.")
        self.assertEqual(len(data["riwayat"]), 1)   # bulan sesudah periode tidak ikut
        self.assertTrue(data["cakupan_tipis"])

    def test_parameter_di_luar_daftar_ditolak(self):
        for param in ({"komoditas": "EMAS"}, {"wilayah": "Jawa Barat|Kota Palsu"}, {"periode": "1999-01"}):
            self.assertEqual(self.cek(**param).status_code, 400, param)

    def test_daerah_tanpa_data_tidak_error(self):
        self.assertFalse(self.cek(wilayah="Jawa Barat").json()["tersedia"])

    def test_cache_dipakai_dan_versi_baru_membatalkannya(self):
        self.cek()
        self.db.gold_harga.delete_one({"_id": "cek|CABAI RAWIT|Jawa Barat|Kota Bogor"})
        self.assertTrue(self.cek().json()["tersedia"])          # dari cache
        self.db.gold_harga.delete_many({})
        isi_gold(self.db, versi="v2")
        self.db.gold_harga.delete_one({"_id": "cek|CABAI RAWIT|Jawa Barat|Kota Bogor"})
        cache.delete("cek:" + services.hashlib.sha1(b"meta").hexdigest())   # TTL meta habis
        self.assertFalse(self.cek().json()["tersedia"])

    def test_cache_mati_halaman_tetap_jalan(self):
        with patch.object(services.cache, "get", side_effect=ConnectionError), \
             patch.object(services.cache, "set", side_effect=ConnectionError), \
             self.assertLogs("apps.cek_harga.services", "WARNING"):
            self.assertEqual(self.cek().status_code, 200)


class HalamanTests(Dasar):
    def test_cek_harga_tampil_lengkap(self):
        r = self.client.get(reverse("cek_harga:index"),
                            {"komoditas": "CABAI RAWIT", "wilayah": "Jawa Barat|Kota Bogor"})
        self.assertContains(r, "badge-mahal")
        self.assertContains(r, "Rp78.400")
        self.assertContains(r, "<polyline", count=2)

    def test_peringatan_menyaring_ambang_dan_provinsi(self):
        url = reverse("cek_harga:peringatan")
        self.assertContains(self.client.get(url), "1 lonjakan")
        self.assertContains(self.client.get(url, {"ambang": 5}), "2 lonjakan")
        self.assertContains(self.client.get(url, {"ambang": 5, "provinsi": "Jawa Barat"}), "1 lonjakan")
        self.assertEqual(self.client.get(url, {"ambang": 7}).status_code, 400)

    def test_data_belum_dipublish(self):
        self.db.gold_harga.drop()
        self.assertEqual(self.client.get(reverse("cek_harga:index")).status_code, 503)

    def test_umpan_balik(self):
        url = reverse("cek_harga:umpan_balik")
        r = self.client.post(url, {"membantu": "ya", "komentar": "x" * 900})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(len(self.db.umpan_balik.find_one()["komentar"]), 300)
        self.assertEqual(self.client.post(url, {"membantu": "?"}).status_code, 400)

    @override_settings(MIDDLEWARE=["django.middleware.csrf.CsrfViewMiddleware"])
    def test_umpan_balik_butuh_token_csrf(self):
        client = self.client_class(enforce_csrf_checks=True)
        with self.assertLogs("django.security.csrf", "WARNING"):
            r = client.post(reverse("cek_harga:umpan_balik"), {"membantu": "ya"})
        self.assertEqual(r.status_code, 403)
