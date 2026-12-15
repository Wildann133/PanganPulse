import json
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase
from django.urls import reverse

DATA_DIR = Path(settings.BASE_DIR) / "static" / "regional_clustering"


def _key(name: str) -> str:
    """Sama dengan fungsi key() di regional_clustering.js."""
    return name.upper().replace(".", "").replace("DAERAH ISTIMEWA", "DI").strip()


class RegionalClusteringPageTests(SimpleTestCase):
    def test_page_renders(self):
        response = self.client.get(reverse("regional_clustering:index"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "regional_clustering/index.html")
        self.assertContains(response, "Peta klaster harga")
        self.assertContains(response, "regional_clustering/monthly.json")
        self.assertContains(response, "regional_clustering.js")
        self.assertContains(response, 'id="rc-source"')

    def test_algorithm_options_and_period_filters(self):
        response = self.client.get(reverse("regional_clustering:index"))
        self.assertContains(response, "Opsi algoritma")
        self.assertContains(response, 'id="rc-frequency"')
        self.assertContains(response, 'value="annual"')
        self.assertContains(response, 'id="rc-province"')
        self.assertNotContains(response, 'id="daerahku"')
        self.assertNotContains(response, 'id="rc-papua"')

    def test_url_is_klaster_wilayah(self):
        self.assertEqual(reverse("regional_clustering:index"), "/klaster-wilayah/")

    def test_navbar_links_to_page(self):
        response = self.client.get(reverse("dashboard:home"))
        self.assertContains(response, reverse("regional_clustering:index"))

    def test_page_does_not_use_tailwind_cdn(self):
        response = self.client.get(reverse("regional_clustering:index"))
        self.assertNotContains(response, "cdn.tailwindcss.com")


class RegionalClusteringDataTests(SimpleTestCase):
    """Memastikan berkas statis konsisten, sehingga peta tidak diam-diam kosong."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.data = json.loads((DATA_DIR / "monthly.json").read_text(encoding="utf-8"))
        cls.geo = json.loads((DATA_DIR / "provinces.geojson").read_text(encoding="utf-8"))
        cls.rows = [dict(zip(cls.data["columns"], r)) for r in cls.data["rows"]]

    def test_required_keys(self):
        for key in ("latest_month", "months", "models", "commodities", "columns", "rows"):
            self.assertIn(key, self.data)
        self.assertEqual(self.data["models"], ["K-Means"])
        self.assertEqual(self.data["latest_month"], self.data["months"][-1])

    def test_geojson_has_38_provinces(self):
        self.assertEqual(len(self.geo["features"]), 38)

    def test_every_row_province_exists_on_the_map(self):
        map_keys = {_key(f["properties"]["PROVINSI"]) for f in self.geo["features"]}
        data_keys = {_key(r["province"]) for r in self.rows}
        self.assertEqual(data_keys - map_keys, set(), "provinsi di data tidak ada di peta")

    def test_map_is_well_covered(self):
        """Regresi: klaster pernah dihitung dari sampel kecil sehingga hanya ~7 dari 38 provinsi terisi."""
        by_group = {}
        for r in self.rows:
            by_group.setdefault((r["month"], r["commodity"]), set()).add(r["province"])
        sizes = sorted(len(v) for v in by_group.values())
        median = sizes[len(sizes) // 2]
        self.assertGreaterEqual(median, 30)

    def test_labels_are_valid_and_ordered_by_price_index(self):
        for model in self.data["models"]:
            means = {}
            for r in self.rows:
                self.assertIn(r[model], (0, 1, 2, None))
                if r[model] is not None:
                    means.setdefault(r[model], []).append(r["ratio"])
            avg = [sum(means[k]) / len(means[k]) for k in (0, 1, 2)]
            self.assertLess(avg[0], avg[1])
            self.assertLess(avg[1], avg[2])

    def test_each_commodity_has_months_and_scores(self):
        for name, info in self.data["commodities"].items():
            self.assertTrue(info["months"], name)
            self.assertTrue(set(info["months"]) <= set(self.data["months"]), name)
            self.assertTrue(info["scores"], name)

    def test_source_names_are_kept_per_year(self):
        """Nama komoditas asli pada file sumber (mis. GULA PASIR CURAH pada 2026) tetap tersedia."""
        for name, info in self.data["commodities"].items():
            self.assertTrue(info.get("sourceNames"), name)
        self.assertEqual(self.data["commodities"]["GULA PASIR"]["sourceNames"],
                         {"2025": "GULA PASIR", "2026": "GULA PASIR CURAH"})
