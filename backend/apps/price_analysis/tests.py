from datetime import datetime
from unittest.mock import MagicMock, patch
from django.test import Client, TestCase
from django.urls import reverse

from .services import get_price_trend


class PriceTrendServiceTests(TestCase):
    @patch("apps.price_analysis.services.get_db")
    def test_get_price_trend_calculates_delta_and_summary(self, mock_get_db):
        mock_db = MagicMock()
        mock_db.komoditas.find_one.return_value = {"_id": 1}
        mock_db.wilayah.find_one.return_value = {"_id": 1}

        mock_db.harga_pangan.aggregate.side_effect = [
            [
                {
                    "_id": datetime(2025, 1, 1),
                    "provinsi": "ACEH",
                    "harga_rata2": 40000.0,
                    "harga_min": 40000.0,
                    "harga_max": 40000.0,
                    "jumlah_observasi": 1,
                },
                {
                    "_id": datetime(2025, 1, 2),
                    "provinsi": "ACEH",
                    "harga_rata2": 42000.0,
                    "harga_min": 42000.0,
                    "harga_max": 42000.0,
                    "jumlah_observasi": 1,
                },
                {
                    "_id": datetime(2025, 1, 3),
                    "provinsi": "ACEH",
                    "harga_rata2": 44000.0,
                    "harga_min": 44000.0,
                    "harga_max": 44000.0,
                    "jumlah_observasi": 1,
                },
            ],
        ]
        mock_get_db.return_value = mock_db

        result = get_price_trend(
            komoditas="Cabai Merah",
            kabupaten_kota="KAB. SIMEULUE",
            periode="2025-01",
        )

        self.assertEqual(result["meta"]["total_points"], 3)
        self.assertEqual(result["meta"]["provinsi"], "ACEH")
        self.assertEqual(result["summary"]["harga_awal"], 40000.0)
        self.assertEqual(result["summary"]["harga_akhir"], 44000.0)
        self.assertEqual(result["summary"]["selisih_rp"], 4000.0)
        self.assertEqual(result["summary"]["selisih_persen"], 10.0)
        self.assertEqual(result["series"][1]["perubahan_rp"], 2000.0)


class PriceTrendApiViewsTests(TestCase):
    def setUp(self):
        self.client = Client()

    def test_api_tren_missing_params_returns_400(self):
        response = self.client.get(reverse("price_analysis:api_tren"))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["status"], "error")

    @patch("apps.price_analysis.views.get_price_trend")
    def test_api_tren_success_returns_200(self, mock_trend):
        mock_trend.return_value = {
            "meta": {"komoditas": "Cabai Merah", "kabupaten_kota": "KAB. SIMEULUE", "total_points": 1},
            "summary": {"harga_awal": 45000.0, "harga_akhir": 45000.0, "status_tren": "Stabil"},
            "series": [{"tanggal": "2025-01-01", "harga": 45000.0}],
        }

        response = self.client.get(
            reverse("price_analysis:api_tren"),
            {"komoditas": "Cabai Merah", "wilayah": "KAB. SIMEULUE"},
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["data"]["summary"]["status_tren"], "Stabil")

    @patch("apps.price_analysis.services.get_db")
    def test_get_price_trend_rejects_unknown_komoditas(self, mock_get_db):
        mock_db = MagicMock()
        mock_db.komoditas.find_one.return_value = None
        mock_db.harga_pangan.find_one.return_value = None
        mock_get_db.return_value = mock_db

        with self.assertRaises(ValueError):
            get_price_trend(komoditas="Tidak Ada", kabupaten_kota="KAB. SIMEULUE")
        mock_db.harga_pangan.aggregate.assert_not_called()

    @patch("apps.price_analysis.services.get_db")
    def test_get_price_trend_rejects_unknown_wilayah(self, mock_get_db):
        mock_db = MagicMock()
        mock_db.komoditas.find_one.return_value = {"_id": 1}
        mock_db.wilayah.find_one.return_value = None
        mock_db.harga_pangan.find_one.return_value = None
        mock_get_db.return_value = mock_db

        with self.assertRaises(ValueError):
            get_price_trend(komoditas="Cabai Merah", kabupaten_kota="KAB. FIKTIF")


class PriceTrendPageTests(TestCase):
    @patch("apps.price_analysis.views.get_filter_options")
    def test_index_renders_page_with_filters(self, mock_options):
        mock_options.return_value = {
            "komoditas": ["Cabai Merah"],
            "kabupaten_kota": ["KAB. SIMEULUE"],
            "provinsi": ["ACEH"],
            "wilayah_detail": [{"provinsi": "ACEH", "kabupaten_kota": "KAB. SIMEULUE"}],
            "periode": ["2025-01"],
            "min_date": "2025-01-01",
            "max_date": "2025-01-31",
        }
        response = self.client.get(reverse("price_analysis:index"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "price_analysis/index.html")
        self.assertContains(response, "Analisis tren harga")
        self.assertContains(response, reverse("price_analysis:api_tren"))

    @patch("apps.price_analysis.views.get_filter_options", side_effect=RuntimeError("mongo mati"))
    def test_index_still_renders_when_mongo_fails(self, _mock_options):
        with self.assertLogs("apps.price_analysis.views", level="ERROR"):
            response = self.client.get(reverse("price_analysis:index"))
        self.assertEqual(response.status_code, 200)

    def test_navbar_links_to_price_analysis(self):
        response = self.client.get(reverse("regional_comparison:index"))
        self.assertContains(response, reverse("price_analysis:index"))

    @patch("apps.price_analysis.views.get_price_trend", side_effect=RuntimeError("mongodb://user:rahasia@host"))
    def test_api_tren_server_error_does_not_leak_details(self, _mock_trend):
        with self.assertLogs("apps.price_analysis.views", level="ERROR"):
            response = self.client.get(
                reverse("price_analysis:api_tren"),
                {"komoditas": "Cabai Merah", "wilayah": "KAB. SIMEULUE"},
            )
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("rahasia", response.content.decode())
        self.assertEqual(response.json()["status"], "error")

    @patch("apps.price_analysis.views.get_price_trend", side_effect=ValueError("Komoditas tidak valid: X"))
    def test_api_tren_validation_error_returns_400_with_message(self, _mock_trend):
        response = self.client.get(
            reverse("price_analysis:api_tren"),
            {"komoditas": "X", "wilayah": "KAB. SIMEULUE"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("tidak valid", response.json()["message"])

