import json

import mongomock
import pandas as pd
import pytest

from pangan_etl import lakehouse, publish, quality


def monthly(tmp_path):
    """2 provinsi, 3 kab/kota; 'Kab. A' naik 3 bulan lalu ada bulan yang hilang."""
    rows = []
    harga = {("P1", "Kab. A"): {"2026-01": 100, "2026-02": 110, "2026-03": 121, "2026-05": 130},
             ("P1", "Kab. B"): {"2026-01": 100, "2026-02": 100, "2026-03": 100, "2026-05": 100},
             ("P2", "Kab. C"): {"2026-01": 200, "2026-02": 190, "2026-03": 180, "2026-05": 180}}
    for (prov, kab), deret in harga.items():
        for periode, h in deret.items():
            rows.append({"kode_provinsi": "1", "provinsi": prov, "kode_daerah": "11", "kabupaten_kota": kab,
                         "komoditas": "CABAI", "periode": periode, "harga_rata2": h,
                         "n_obs": 5 if periode == "2026-05" else 20})
    path = tmp_path / "m.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    return path


@pytest.fixture
def docs(tmp_path):
    silver = tmp_path / "silver.parquet"
    lakehouse.build_silver(monthly(tmp_path), silver)
    lakehouse.build_gold(silver, tmp_path / "gold")
    with open(tmp_path / "gold" / "dokumen.jsonl", encoding="utf-8") as handle:
        return {d["_id"]: d for d in map(json.loads, handle)}, tmp_path / "gold"


def test_window_metrics(docs):
    by_period = {r["periode"]: r for r in docs[0]["cek|CABAI|P1|Kab. A"]["riwayat"]}
    assert by_period["2026-03"]["perubahan_pct"] == 10.0
    assert by_period["2026-03"]["bulan_naik"] == 2
    assert by_period["2026-03"]["median_pembanding"] == 110.5   # median Kab A dan B
    assert by_period["2026-03"]["naik_tajam"] is True
    # April hilang: Mei tidak boleh dibandingkan dengan Maret
    assert by_period["2026-05"]["perubahan_pct"] is None
    assert by_period["2026-05"]["bulan_naik"] == 0


def test_national_median_is_median_of_provinces_and_labels(docs):
    p2 = docs[0]["cek|CABAI|P2"]["riwayat"][0]
    assert p2["median_nasional"] == 150 and p2["rata_nasional"] == 150 and p2["label"] == "mahal" and p2["peringkat"] == 1
    assert docs[0]["cek|CABAI|P1"]["riwayat"][0]["label"] == "murah"
    assert docs[0]["cek|CABAI|P2|Kab. C"]["riwayat"][1]["bulan_turun"] == 1


def test_meta_alerts_hierarchy_and_catalog(docs):
    documents, gold = docs
    meta = documents["meta"]
    assert [p["lengkap"] for p in meta["periode"]] == [True, True, True, False]
    assert meta["wilayah"][0] == {"provinsi": "P1", "kabupaten_kota": ["Kab. A", "Kab. B"]}
    assert documents["cek|CABAI|P1|Kab. A"]["jalur"] == ["Indonesia", "P1", "Kab. A"]
    assert documents["lonjakan|kabupaten_kota|2026-02"]["items"][0]["wilayah"] == "Kab. A"
    catalog = json.loads((gold / "katalog.json").read_text())
    assert [d["dataset"] for d in catalog["dataset"]] == ["silver.harga_bulanan", "gold.metrik", "gold.olap_rollup"]


def test_quality_rules_reject_duplicates_and_bad_price():
    row = {"komoditas": "A", "provinsi": "P", "kabupaten_kota": "K", "periode": "2026-01", "harga": 1, "n_obs": 1}
    with pytest.raises(ValueError, match="kunci_unik"):
        quality.check_silver(pd.DataFrame([row, row]))
    with pytest.raises(ValueError, match="harga_positif"):
        quality.check_silver(pd.DataFrame([{**row, "harga": 0}]))


def test_publish_is_all_or_nothing(docs):
    db = mongomock.MongoClient().db
    publish.publish_gold(db, docs[1])
    before = db.gold_harga.count_documents({})
    assert before == len(docs[0])

    def boom(collection):
        raise RuntimeError("gagal di tengah jalan")

    with pytest.raises(RuntimeError):
        publish.atomic_replace(db, "gold_harga", [{"_id": "baru"}], boom)
    assert db.gold_harga.count_documents({}) == before
    with pytest.raises(ValueError):
        publish.atomic_replace(db, "gold_harga", [])
    publish.atomic_replace(db, "gold_harga", [{"_id": "baru"}])     # staging sisa dibuang lebih dulu
    assert [d["_id"] for d in db.gold_harga.find()] == ["baru"]
