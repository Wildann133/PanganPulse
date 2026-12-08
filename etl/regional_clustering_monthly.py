"""Audit acak per file dan cluster tingkat harga relatif per provinsi-bulan."""
import csv
import json
import mmap
import random
import re
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.metrics import silhouette_score
from sklearn.mixture import GaussianMixture

from pangan_etl.config import RAW_DIR, RAW_FILES, SOURCE_FORMATS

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


def sample_file(path, quota, rng):
    fmt = SOURCE_FORMATS[path.name]
    wide = fmt["encoding"] == "utf-16"
    encoding = "utf-16-le" if wide else "utf-8-sig"
    newline = b"\n\x00" if wide else b"\n"
    # Index only newline offsets. Decode and parse only selected physical rows.
    with path.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        starts = [0] + [m.end() for m in re.finditer(newline, data)]
        if starts[-1] != len(data):
            starts.append(len(data))
        indices = rng.sample(range(1, len(starts) - 1), min(quota, len(starts) - 2))
        def fields(i):
            line = data[starts[i]:starts[i+1]].decode(encoding).strip("\ufeff\r\n")
            return next(csv.reader([line], delimiter=fmt["sep"], strict=True))
        header = [v.strip() for v in fields(0)]
        rows = [fields(i) for i in indices]
    return header, rows


def main():
    rng = random.Random(42)
    today = date.today()
    observations = []
    audit = {}
    for filename in RAW_FILES:
        fmt = SOURCE_FORMATS[filename]
        header, rows = sample_file(RAW_DIR / filename, 540 if filename == "data-2026.csv" else 119, rng)
        dates = [(i, datetime.strptime(col, fmt["date_format"]).date()) for i, col in enumerate(header) if re.fullmatch(r"\d+/\d+/\d+", col)]
        valid_rows = 0
        for row in rows:
            if len(row) != len(header):
                continue
            prov = row[header.index("Provinsi")].strip().upper()
            commodity = row[header.index("Komoditas")].strip().upper()
            region = row[header.index("Kabupaten Kota")].strip().upper()
            if not all((prov, commodity, region)):
                continue
            before = len(observations)
            for i, day in dates:
                value = row[i].strip()
                if fmt["thousands_separator"]:
                    value = value.replace(fmt["thousands_separator"], "")
                try:
                    price = float(value)
                except ValueError:
                    continue
                if date(2025, 1, 1) <= day <= today and np.isfinite(price) and price > 0:
                    observations.append((day, prov, region, commodity, price))
            valid_rows += len(observations) > before
        audit[filename] = {"sample": len(rows), "valid": valid_rows}
    df = pd.DataFrame(observations, columns=["day", "province", "region", "commodity", "price"])
    latest = df.day.max()
    source_lookup = {
        (year, name): commodity
        for commodity, names in COMMODITY_SOURCES.items()
        for year, name in zip((2025, 2026), names)
    }
    df["commodity"] = [
        source_lookup.get((day.year, name)) for day, name in zip(df.day, df.commodity)
    ]
    df = df.dropna(subset=["commodity"]).copy()
    df["month"] = df.day.map(lambda d: d.isoformat()[:7])
    keys = ["month", "province", "commodity"]
    regional = df.groupby(keys + ["region"]).price.median()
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
              "models": list(models), "observations": len(df),
              "months": [str(m) for m in pd.period_range("2025-01", today, freq="M")],
              "rows": json.loads(local.round(2).to_json(orient="records"))}
    OUTPUT.parent.mkdir(exist_ok=True, parents=True)
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    print(f"{len(catalog)} komoditas, {len(local)} observasi provinsi-komoditas-bulan")


if __name__ == "__main__":
    main()
