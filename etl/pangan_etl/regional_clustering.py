"""
Klaster tingkat harga relatif antarprovinsi (fitur Peta Klaster Harga).

Sumber data: ``regional_monthly_prices.csv`` (hasil tahap "bersihkan_ringkas_bulanan"
pada pipeline ETL). File itu memuat rata-rata harga bulanan tiap kabupaten/kota untuk
SELURUH dataset, jadi hasil klaster tidak lagi berasal dari sampel acak.

Langkah:
  1. Harga satu provinsi = median harga rata-rata bulanan seluruh kabupaten/kota-nya.
  2. Indeks relatif = 100 * harga provinsi / median harga seluruh provinsi
     (komoditas dan bulan yang sama). Indeks 100 = setara median nasional provinsi.
  3. Per komoditas, indeks seluruh bulan dikelompokkan jadi 3 klaster
     (0 = relatif rendah, 1 = menengah, 2 = relatif tinggi) dengan K-Means.

Cara pakai (dari root proyek):
    python etl/regional_clustering_monthly.py
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

from .config import COMMODITY_MAPPING, MONTHLY_PRICES_CSV, RAW_DIR, RAW_FILES, SOURCE_FORMATS

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = ROOT / "backend" / "static" / "regional_clustering" / "monthly.json"

N_CLUSTERS = 3
MIN_MONTHS = 20      # komoditas harus punya data minimal sebanyak ini bulan
MIN_PROVINCES = 3    # klaster hanya dihitung jika (bulan, komoditas) punya >= 3 provinsi

# Nama komoditas yang di sumber berbeda antartahun tetapi sebenarnya sama.
# (Mapping lain sudah ditangani pipeline lewat COMMODITY_MAPPING di config.py.)
EXTRA_ALIASES = {
    "IKAN KEMBUNG/IKAN GEMBUNG/ IKAN BANYAR/IKAN GEMBOLO/ IKAN ASO-ASO": "IKAN KEMBUNG",
}

MODEL_NAMES = ["K-Means"]
COLUMNS = ["month", "province", "commodity", "price", "regions", "ratio", *MODEL_NAMES]


def load_monthly_prices(path=MONTHLY_PRICES_CSV) -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"{path} tidak ditemukan. Buat dulu dengan: "
            "cd etl && python -m pangan_etl.run_pipeline --skip-minio --skip-load"
        )
    return pd.read_csv(path)


def source_names(raw_dir=RAW_DIR, aliases=None) -> dict:
    """
    Nama komoditas ASLI pada file sumber, per tahun, untuk tiap nama komoditas standar.
    Contoh: {"GULA PASIR": {"2025": "GULA PASIR", "2026": "GULA PASIR CURAH"}}.
    Dibaca dari kolom Komoditas file mentah (hanya satu kolom, jadi cepat); file yang
    tidak ada dilewati.
    """
    mapping = {**COMMODITY_MAPPING, **(EXTRA_ALIASES if aliases is None else aliases)}
    found = {}
    for filename in RAW_FILES:
        path = Path(raw_dir) / filename
        if not path.exists():
            continue
        year = "2026" if "2026" in filename else "2025"
        fmt = SOURCE_FORMATS[filename]
        column = pd.read_csv(
            path, sep=fmt["sep"], encoding=fmt["encoding"], dtype="string",
            usecols=lambda c: c.strip() == "Komoditas",
        ).iloc[:, 0]
        for raw in column.dropna().str.strip().str.upper().unique():
            found.setdefault(mapping.get(raw, raw), {}).setdefault(year, set()).add(raw)
    return {
        standard: {year: " / ".join(sorted(names)) for year, names in years.items()}
        for standard, years in found.items()
    }


def province_prices(monthly: pd.DataFrame, aliases=None) -> pd.DataFrame:
    """Harga per (periode, provinsi, komoditas) = median antar kabupaten/kota."""
    aliases = EXTRA_ALIASES if aliases is None else aliases
    df = monthly.assign(komoditas=monthly["komoditas"].replace(aliases))
    regional = (
        df.groupby(["periode", "provinsi", "kabupaten_kota", "komoditas"])["harga_rata2"]
        .mean()
        .reset_index()
    )
    local = (
        regional.groupby(["periode", "provinsi", "komoditas"])["harga_rata2"]
        .agg(price="median", regions="size")
        .reset_index()
    )
    return local


def add_relative_index(local: pd.DataFrame) -> pd.DataFrame:
    """Tambah kolom ``peers`` (jumlah provinsi) dan ``ratio`` (indeks relatif)."""
    grouped = local.groupby(["periode", "komoditas"])["price"]
    out = local.copy()
    out["peers"] = grouped.transform("size")
    out["ratio"] = 100 * out["price"] / grouped.transform("median")
    return out


def select_commodities(local: pd.DataFrame, min_months: int = MIN_MONTHS) -> list:
    """Komoditas yang datanya cukup panjang (mencakup dua tahun) untuk dibandingkan."""
    months = local.groupby("komoditas")["periode"].nunique()
    return sorted(months[months >= min_months].index)


def cluster_ratios(x: np.ndarray):
    """
    Klasterkan indeks relatif (array 1 kolom) dengan tiap algoritma.
    Mengembalikan (label_per_model, skor_silhouette). Label diurutkan menurut
    rata-rata indeks: 0 = paling rendah, 2 = paling tinggi.
    """
    if len(x) <= N_CLUSTERS or len(np.unique(x)) < N_CLUSTERS:
        return {}, {}
    labels = KMeans(N_CLUSTERS, n_init=20, random_state=42).fit_predict(x)
    groups = sorted(set(labels), key=lambda g: x[labels == g].mean())
    if len(groups) != N_CLUSTERS:
        return {}, {}
    rank = {g: i for i, g in enumerate(groups)}
    return (
        {"K-Means": np.array([rank[g] for g in labels])},
        {"K-Means": round(float(silhouette_score(x, labels)), 4)},
    )


def build_period_result(prices: pd.DataFrame, min_provinces: int, names: dict) -> dict:
    local = add_relative_index(prices)
    for name in MODEL_NAMES:
        local[name] = np.nan

    catalog = {}
    for commodity, rows in local.groupby("komoditas"):
        eligible = rows[rows["peers"] >= min_provinces]
        labels, scores = cluster_ratios(eligible[["ratio"]].to_numpy())
        for name, values in labels.items():
            local.loc[eligible.index, name] = values
        catalog[commodity] = {"months": sorted(rows["periode"].unique()), "scores": scores}
        if names and commodity in names:
            catalog[commodity]["sourceNames"] = names[commodity]

    local = local.sort_values(["komoditas", "periode", "provinsi"])
    columns = ["periode", "provinsi", "komoditas", "price", "regions", "ratio", *MODEL_NAMES]
    table = []
    for periode, provinsi, komoditas, price, regions, ratio, *labels in (
        local[columns].itertuples(index=False, name=None)
    ):
        table.append([periode, provinsi, komoditas, round(float(price)), int(regions),
                      round(float(ratio), 2),
                      *[None if pd.isna(v) else int(v) for v in labels]])

    months = sorted(local["periode"].unique())
    return {
        "latest_month": months[-1] if months else None,
        "months": months,
        "models": MODEL_NAMES,
        "commodities": catalog,
        "columns": COLUMNS,
        "rows": table,
    }


def build_result(monthly: pd.DataFrame, min_months: int = MIN_MONTHS,
                 min_provinces: int = MIN_PROVINCES, names: dict = None) -> dict:
    provinces = province_prices(monthly)
    keep = select_commodities(provinces, min_months)
    result = build_period_result(provinces[provinces["komoditas"].isin(keep)], min_provinces, names)

    # Rata-rata tahunan kabupaten/kota berbobot jumlah observasi, lalu median provinsi.
    source = monthly.assign(komoditas=monthly["komoditas"].replace(EXTRA_ALIASES))
    source = source[source["komoditas"].isin(keep)].copy()
    source["tahun"] = source["periode"].str[:4]
    source["bobot"] = source["n_obs"] if "n_obs" in source else 1
    source["total_harga"] = source["harga_rata2"] * source["bobot"]
    annual = source.groupby(["tahun", "provinsi", "kabupaten_kota", "komoditas"], as_index=False).agg(
        total_harga=("total_harga", "sum"), bobot=("bobot", "sum")
    )
    annual["harga_rata2"] = annual["total_harga"] / annual["bobot"]
    yearly = build_period_result(province_prices(annual.rename(columns={"tahun": "periode"})), min_provinces, names)
    coverage = source.groupby(["komoditas", "tahun"])["periode"].nunique()
    for commodity, info in yearly["commodities"].items():
        info["covered_months"] = {year: int(coverage.loc[commodity, year]) for year in info["months"]}

    return {
        **result,
        "source": "regional_monthly_prices.csv",
        "source_observations": int(monthly["n_obs"].sum()) if "n_obs" in monthly else None,
        "annual": yearly,
    }


def write_result(result: dict, output) -> Path:
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")),
                      encoding="utf-8")
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(description="Hitung klaster harga relatif antarprovinsi")
    parser.add_argument("--input", default=str(MONTHLY_PRICES_CSV),
                        help="regional_monthly_prices.csv (hasil pipeline ETL)")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="berkas JSON keluaran")
    parser.add_argument("--raw-dir", default=str(RAW_DIR),
                        help="folder CSV mentah (untuk nama komoditas pada sumber)")
    parser.add_argument("--min-months", type=int, default=MIN_MONTHS)
    parser.add_argument("--min-provinces", type=int, default=MIN_PROVINCES)
    args = parser.parse_args(argv)

    names = source_names(args.raw_dir)
    if not names:
        print(f"Peringatan: tidak ada file mentah di {args.raw_dir}; nama pada sumber tidak disertakan.")
    result = build_result(load_monthly_prices(args.input), args.min_months, args.min_provinces, names)
    path = write_result(result, args.output)
    print(f"{len(result['commodities'])} komoditas, {len(result['rows'])} baris "
          f"({result['months'][0]} s.d. {result['latest_month']}) -> {path}")
    return result


if __name__ == "__main__":
    main()
