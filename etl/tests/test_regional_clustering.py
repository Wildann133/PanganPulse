import json

import numpy as np
import pandas as pd
import pytest

from pangan_etl import regional_clustering as rc


def make_monthly(n_provinces=9, months=("2025-01", "2025-02"), commodity="BERAS MEDIUM"):
    """Data sintetis: provinsi ke-i selalu lebih mahal dari provinsi ke-(i-1)."""
    rows = []
    for month in months:
        for i in range(n_provinces):
            base = 10_000 + i * 1_000
            for k in range(3):  # 3 kabupaten/kota per provinsi
                rows.append({
                    "kode_provinsi": i, "provinsi": f"PROV{i}", "kode_daerah": i * 10 + k,
                    "kabupaten_kota": f"PROV{i}-KAB{k}", "komoditas": commodity,
                    "periode": month, "harga_rata2": base + k * 10, "n_obs": 20,
                })
    return pd.DataFrame(rows)


def test_province_price_is_median_of_regions():
    local = rc.province_prices(make_monthly(n_provinces=2, months=("2025-01",)))
    row = local[local.provinsi == "PROV0"].iloc[0]
    assert row.price == 10_010          # median dari 10000, 10010, 10020
    assert row.regions == 3


def test_alias_merges_commodity_names():
    long_name = next(iter(rc.EXTRA_ALIASES))
    df = pd.concat([make_monthly(commodity=long_name, months=("2025-01",)),
                    make_monthly(commodity="IKAN KEMBUNG", months=("2026-01",))])
    local = rc.province_prices(df)
    assert set(local.komoditas) == {"IKAN KEMBUNG"}
    assert local.periode.nunique() == 2


def test_relative_index_100_means_median():
    local = rc.add_relative_index(rc.province_prices(make_monthly(n_provinces=9, months=("2025-01",))))
    median_row = local.sort_values("price").iloc[4]      # provinsi ke-5 dari 9 = median
    assert median_row.ratio == pytest.approx(100.0)
    assert local.peers.eq(9).all()


def test_select_commodities_requires_enough_months():
    local = pd.concat([
        rc.province_prices(make_monthly(months=tuple(f"2025-{m:02d}" for m in range(1, 13)), commodity="PANJANG")),
        rc.province_prices(make_monthly(months=("2025-01",), commodity="PENDEK")),
    ])
    assert rc.select_commodities(local, min_months=12) == ["PANJANG"]


def test_cluster_labels_are_ordered_low_to_high():
    x = np.array([[90.0], [91], [92], [100], [101], [102], [150], [151], [152]])
    labels, scores = rc.cluster_ratios(x)
    assert set(labels) == set(rc.MODEL_NAMES)
    for name in rc.MODEL_NAMES:
        assert list(labels[name]) == [0, 0, 0, 1, 1, 1, 2, 2, 2]
        assert 0 < scores[name] <= 1


def test_cluster_ratios_returns_empty_when_too_few_distinct_values():
    labels, scores = rc.cluster_ratios(np.array([[100.0]] * 10))
    assert labels == {} and scores == {}


def test_build_result_structure_and_labels():
    months = tuple(f"2025-{m:02d}" for m in range(1, 13))
    result = rc.build_result(make_monthly(months=months), min_months=12)
    assert result["columns"] == rc.COLUMNS
    assert result["months"] == list(months) and result["latest_month"] == "2025-12"
    assert list(result["commodities"]) == ["BERAS MEDIUM"]
    table = [dict(zip(result["columns"], r)) for r in result["rows"]]
    assert len(table) == 9 * 12
    cheapest = [r for r in table if r["province"] == "PROV0"]
    priciest = [r for r in table if r["province"] == "PROV8"]
    assert all(r["K-Means"] == 0 for r in cheapest)
    assert all(r["K-Means"] == 2 for r in priciest)


def test_annual_prices_are_weighted_by_observation_count():
    monthly = make_monthly(months=("2025-01", "2025-02", "2026-01"))
    january = monthly.periode.eq("2025-01")
    february = monthly.periode.eq("2025-02")
    monthly.loc[january, "n_obs"] = 1
    monthly.loc[february, "n_obs"] = 3
    monthly.loc[february, "harga_rata2"] += 400

    annual = rc.build_result(monthly, min_months=1)["annual"]
    rows = [dict(zip(annual["columns"], row)) for row in annual["rows"]]
    province = next(row for row in rows if row["month"] == "2025" and row["province"] == "PROV0")
    assert province["price"] == 10_310
    assert province["regions"] == 3
    assert annual["commodities"]["BERAS MEDIUM"]["covered_months"] == {"2025": 2, "2026": 1}


def test_main_writes_json(tmp_path):
    months = tuple(f"2025-{m:02d}" for m in range(1, 13))
    source = tmp_path / "monthly.csv"
    make_monthly(months=months).to_csv(source, index=False)
    output = tmp_path / "out" / "monthly.json"
    rc.main(["--input", str(source), "--output", str(output), "--min-months", "12"])
    saved = json.loads(output.read_text(encoding="utf-8"))
    assert saved["latest_month"] == "2025-12"
    assert saved["rows"]


def test_missing_input_gives_helpful_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="run_pipeline"):
        rc.load_monthly_prices(tmp_path / "tidak-ada.csv")


def _write_raw(raw_dir, filename, names, encoding="utf-8-sig", sep=","):
    header = sep.join(["No", "Kode Provinsi", "Provinsi", "Kode Daerah", "Kabupaten Kota", "Komoditas", "01/01/25"])
    lines = [header] + [sep.join(["1", "11", "ACEH", "1101", "KAB X", name, "1000"]) for name in names]
    (raw_dir / filename).write_text("\n".join(lines) + "\n", encoding=encoding)


def test_source_names_reads_original_names_per_year(tmp_path):
    long_name = next(iter(rc.EXTRA_ALIASES))
    _write_raw(tmp_path, "januari.csv", ["GULA PASIR", "BERAS MEDIUM", long_name])
    _write_raw(tmp_path, "data-2026.csv", ["GULA PASIR CURAH", "BERAS MEDIUM", "IKAN KEMBUNG"],
               encoding="utf-16", sep="\t")
    names = rc.source_names(tmp_path)
    assert names["GULA PASIR"] == {"2025": "GULA PASIR", "2026": "GULA PASIR CURAH"}
    assert names["BERAS MEDIUM"] == {"2025": "BERAS MEDIUM", "2026": "BERAS MEDIUM"}
    assert names["IKAN KEMBUNG"] == {"2025": long_name, "2026": "IKAN KEMBUNG"}


def test_source_names_empty_when_raw_files_missing(tmp_path):
    assert rc.source_names(tmp_path) == {}


def test_build_result_includes_source_names_when_given():
    months = tuple(f"2025-{m:02d}" for m in range(1, 13))
    names = {"BERAS MEDIUM": {"2025": "BERAS MEDIUM", "2026": "BERAS MEDIUM X"}}
    result = rc.build_result(make_monthly(months=months), min_months=12, names=names)
    assert result["commodities"]["BERAS MEDIUM"]["sourceNames"] == names["BERAS MEDIUM"]
    no_names = rc.build_result(make_monthly(months=months), min_months=12)
    assert "sourceNames" not in no_names["commodities"]["BERAS MEDIUM"]
