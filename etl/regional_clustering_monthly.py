"""Hitung klaster harga relatif per provinsi dan bulan dari seluruh data sumber."""
import json
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.metrics import silhouette_score
from sklearn.mixture import GaussianMixture

from pangan_etl.config import COLUMNS_RENAME, NON_DATE_COLUMNS, RAW_DIR, RAW_FILES, SOURCE_FORMATS
from pangan_etl.extract_transform import _normalize_region_name, _read_raw

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "backend/static/regional_clustering/monthly.json"

# Gunakan satu nama sumber per tahun agar tiap seri hanya membandingkan
# kandidat yang dipilih. Urutan pasangan adalah nama pada 2025 dan 2026.
COMMODITY_SOURCES = {
    "BAWANG MERAH": ("BAWANG MERAH", "BAWANG MERAH"),
    "BERAS MEDIUM": ("BERAS MEDIUM", "BERAS MEDIUM"),
    "BERAS PREMIUM": ("BERAS PREMIUM", "BERAS PREMIUM"),
    "DAGING AYAM RAS": ("DAGING AYAM RAS", "DAGING AYAM RAS"),
    "TELUR AYAM RAS": ("TELUR AYAM RAS", "TELUR AYAM RAS"),
    "TEPUNG TERIGU": ("TEPUNG TERIGU", "TEPUNG TERIGU"),
    "GULA PASIR": ("GULA PASIR", "GULA PASIR CURAH"),
    "BAWANG PUTIH": ("BAWANG PUTIH", "BAWANG PUTIH HONAN"),
    "DAGING SAPI": ("DAGING SAPI", "DAGING SAPI PAHA BELAKANG"),
    "CABAI MERAH": ("CABAI MERAH", "CABAI MERAH BESAR"),
    "IKAN KEMBUNG": (
        "IKAN KEMBUNG/IKAN GEMBUNG/ IKAN BANYAR/IKAN GEMBOLO/ IKAN ASO-ASO",
        "IKAN KEMBUNG",
    ),
}


def read_prices(path, today):
    fmt = SOURCE_FORMATS[path.name]
    raw = _read_raw(path)
    date_headers = raw.columns.difference(NON_DATE_COLUMNS, sort=False)
    dates = pd.Series(pd.to_datetime(date_headers, format=fmt["date_format"], errors="coerce"),
                      index=date_headers)
    dates = dates[dates.between(pd.Timestamp("2025-01-01"), pd.Timestamp(today))]
    data = raw.rename(columns=COLUMNS_RENAME)
    data["provinsi"] = data["provinsi"].str.strip().str.upper()
    data["kabupaten_kota"] = _normalize_region_name(data["kabupaten_kota"]).str.upper()
    data["komoditas"] = data["komoditas"].str.strip().str.upper()
    data = data[data["provinsi"].fillna("").ne("") & data["kabupaten_kota"].fillna("").ne("")]
    data = data.rename(columns={"provinsi": "province", "kabupaten_kota": "region",
                                "komoditas": "commodity"})
    parts = []
    identifiers = ["province", "region", "commodity"]
    for year, columns in dates.groupby(dates.dt.year):
        if year not in (2025, 2026):
            continue
        source_names = {
            names[year - 2025]: commodity for commodity, names in COMMODITY_SOURCES.items()
        }
        selected = data.loc[data["commodity"].isin(source_names), identifiers + list(columns.index)].copy()
        if selected.empty:
            continue
        selected["commodity"] = selected["commodity"].map(source_names)
        prices = selected.melt(id_vars=identifiers, var_name="day", value_name="price")
        prices["day"] = prices["day"].map(columns)
        values = prices["price"].str.strip()
        if fmt["thousands_separator"]:
            values = values.str.replace(fmt["thousands_separator"], "", regex=False)
        prices["price"] = pd.to_numeric(values, errors="coerce").astype(float)
        parts.append(prices.loc[np.isfinite(prices["price"]) & prices["price"].gt(0)])
    return parts, len(raw)


def main():
    today = date.today()
    observations = []
    audit = {}
    for filename in RAW_FILES:
        parts, source_rows = read_prices(RAW_DIR / filename, today)
        observations.extend(parts)
        audit[filename] = {"sourceRows": source_rows, "validPrices": sum(map(len, parts))}
    if not observations:
        raise ValueError("Tidak ada data harga untuk komoditas peta.")
    prices = pd.concat(observations, ignore_index=True)
    if prices.empty:
        raise ValueError("Tidak ada harga valid untuk komoditas peta.")
    latest = prices["day"].max().date()
    # Satu harga per kabupaten/kota dan tanggal, agar baris duplikat
    # tidak memberi bobot tambahan pada tanggal yang sama.
    daily = (prices.groupby(["province", "region", "commodity", "day"], as_index=False)
             .agg(price=("price", "median")))
    daily["month"] = daily["day"].dt.strftime("%Y-%m")
    keys = ["month", "province", "commodity"]
    regional = daily.groupby(keys + ["region"]).price.median()
    local = regional.groupby(keys).agg(price="median", regions="size").reset_index()
    peers = local.groupby(["month", "commodity"]).price
    local["peers"] = peers.transform("size")
    local["ratio"] = 100 * local.price / peers.transform("median")
    models = {"K-Means": KMeans(3, n_init=20, random_state=42),
              "GMM": GaussianMixture(3, n_init=10, random_state=42),
              "Ward": AgglomerativeClustering(3, linkage="ward")}
    catalog = {}
    for commodity, rows in local.groupby("commodity"):
        eligible = rows[rows.peers >= 3]
        x = eligible[["ratio"]].to_numpy()
        scores = {}
        if len(x) > 3 and len(np.unique(x)) >= 3:
            for name, model in models.items():
                labels = model.fit_predict(x)
                centers = sorted(set(labels), key=lambda g: x[labels == g].mean())
                if len(centers) == 3:
                    scores[name] = round(float(silhouette_score(x, labels)), 4)
                    local.loc[eligible.index, name] = [centers.index(g) for g in labels]
        catalog[commodity] = {
            "months": sorted(rows.month.unique()),
            "scores": scores,
            "sourceNames": dict(zip(("2025", "2026"), COMMODITY_SOURCES[commodity])),
        }
    result = {"latest": str(latest), "audit": audit, "commodities": catalog,
              "models": list(models), "observations": len(daily),
              "months": [str(m) for m in pd.period_range("2025-01", today, freq="M")],
              "rows": json.loads(local.round(2).to_json(orient="records"))}
    OUTPUT.parent.mkdir(exist_ok=True, parents=True)
    file = NamedTemporaryFile(mode="w", encoding="utf-8", dir=OUTPUT.parent, delete=False)
    temporary = Path(file.name)
    try:
        with file:
            json.dump(result, file, ensure_ascii=False, separators=(",", ":"))
        temporary.replace(OUTPUT)
    finally:
        temporary.unlink(missing_ok=True)
    source_total = sum(item["sourceRows"] for item in audit.values())
    print(f"{source_total:,} baris sumber, {len(daily):,} harga harian, "
          f"{len(catalog)} komoditas, {len(local):,} kombinasi provinsi-komoditas-bulan")


if __name__ == "__main__":
    main()
