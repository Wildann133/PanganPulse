"""
Medallion ringan: bronze (CSV mentah, diarsipkan ke MinIO) -> silver (Parquet) -> gold.

  silver : regional_monthly_prices.csv yang sudah bersih, bertipe, dalam format kolumnar
  gold   : dokumen siap saji untuk halaman Cek Harga dan Peringatan (dihitung DuckDB, lihat sql/)

Jalankan sendiri (dari folder etl/):  python -m pangan_etl.lakehouse
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pandas as pd

from .config import MONTHLY_PRICES_CSV, PROCESSED_DIR
from .quality import check_silver, write_catalog
from .regional_clustering import EXTRA_ALIASES

SQL_DIR = Path(__file__).resolve().parent / "sql"
SILVER_PATH = PROCESSED_DIR / "silver" / "harga_bulanan.parquet"
GOLD_DIR = PROCESSED_DIR / "gold"

# Ambang label (persen terhadap median pembanding / bulan lalu). Pilihan tim, bukan standar baku.
THRESHOLDS = {"mahal": 10.0, "murah": 10.0, "tajam": 10.0}
MIN_ALERT_PCT = 5.0  # pilihan ambang terkecil di halaman Peringatan
SOURCE = "data.go.id, Nilai Harga Rata-Rata Barang Kebutuhan Pokok"


def build_silver(monthly_csv=MONTHLY_PRICES_CSV, output=SILVER_PATH):
    """CSV bulanan -> Parquet. Nama ikan kembung 2025 dan 2026 disatukan (sama dengan peta klaster)."""
    df = pd.read_csv(monthly_csv, dtype={"kode_provinsi": "string", "kode_daerah": "string"})
    df["komoditas"] = df["komoditas"].replace(EXTRA_ALIASES)
    df = df.rename(columns={"harga_rata2": "harga"})
    df = df[["komoditas", "provinsi", "kabupaten_kota", "periode", "harga", "n_obs"]]
    df = df.sort_values(["komoditas", "provinsi", "kabupaten_kota", "periode"]).reset_index(drop=True)
    quality = check_silver(df)  # gagal di sini = gold lama tetap dipakai
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(output, index=False, compression="zstd")
    return {"file": str(output), "baris": len(df), "mutu": quality}


def build_warehouse(silver_path=SILVER_PATH, thresholds=THRESHOLDS):
    """Muat silver ke DuckDB (in-memory) sebagai skema bintang + tabel metrik."""
    con = duckdb.connect()
    con.register("silver_df", pd.read_parquet(silver_path))
    con.execute("CREATE TABLE silver AS SELECT * FROM silver_df")
    con.execute((SQL_DIR / "warehouse.sql").read_text(encoding="utf-8"))
    values = {k: float(v) for k, v in thresholds.items()}
    con.execute((SQL_DIR / "metrik.sql").read_text(encoding="utf-8").format(**values))
    return con


def _records(con, sql):
    cursor = con.execute(sql)
    names = [c[0] for c in cursor.description]
    return [dict(zip(names, row)) for row in cursor.fetchall()]


def build_documents(con, version):
    """Susun dokumen 'query first': satu _id menjawab satu tampilan halaman."""
    periods = _records(con, "SELECT periode, lengkap FROM dim_waktu ORDER BY periode")
    commodities = [r["komoditas"] for r in _records(con, "SELECT komoditas FROM dim_komoditas ORDER BY 1")]
    paths = {r["wilayah_id"]: r["jalur"] for r in _records(con, "SELECT wilayah_id, jalur FROM hierarki")}
    rows = _records(con, """
        SELECT k.komoditas, w.provinsi, w.kabupaten_kota, m.*
        FROM metrik m
        JOIN dim_komoditas k USING (komoditas_id)
        JOIN dim_wilayah w USING (wilayah_id)
        ORDER BY k.komoditas, m.wilayah_id, m.periode
    """)

    checks, alerts, ranks = {}, {}, {}
    history_keys = (
        "periode", "harga", "median_pembanding", "median_nasional", "selisih_pct", "perubahan_pct",
        "rata3", "persentil", "peringkat", "total_wilayah", "bulan_naik", "bulan_turun",
        "n_kabkota", "label", "naik_tajam",
    )
    for r in rows:
        key = f"cek|{r['komoditas']}|{r['wilayah_id']}"
        doc = checks.setdefault(key, {
            "_id": key, "komoditas": r["komoditas"], "level": r["level"],
            "provinsi": r["provinsi"], "kabupaten_kota": r["kabupaten_kota"],
            "jalur": paths[r["wilayah_id"]], "riwayat": [],
        })
        doc["riwayat"].append({k: r[k] for k in history_keys})

        wilayah = r["kabupaten_kota"] or r["provinsi"]
        if r["perubahan_pct"] is not None and r["perubahan_pct"] >= MIN_ALERT_PCT:
            key = f"lonjakan|{r['level']}|{r['periode']}"
            alerts.setdefault(key, {"_id": key, "items": []})["items"].append({
                "komoditas": r["komoditas"], "wilayah": wilayah, "provinsi": r["provinsi"],
                "harga": r["harga"], "perubahan_pct": r["perubahan_pct"], "bulan_naik": r["bulan_naik"],
            })
        if r["level"] == "provinsi":
            key = f"peringkat|{r['komoditas']}|{r['periode']}"
            ranks.setdefault(key, {
                "_id": key, "median_nasional": r["median_nasional"], "items": [],
            })["items"].append({"provinsi": r["provinsi"], "harga": r["harga"],
                                "peringkat": r["peringkat"], "selisih_pct": r["selisih_pct"]})

    for doc in alerts.values():
        doc["items"].sort(key=lambda i: (-i["perubahan_pct"], i["komoditas"], i["wilayah"]))
    for doc in ranks.values():
        doc["items"].sort(key=lambda i: (i["peringkat"], i["provinsi"]))

    regions = {}
    for r in _records(con, "SELECT provinsi, kabupaten_kota FROM dim_wilayah WHERE level <> 'nasional' ORDER BY 1, 2"):
        children = regions.setdefault(r["provinsi"], [])
        if r["kabupaten_kota"]:
            children.append(r["kabupaten_kota"])

    meta = {
        "_id": "meta", "versi": version, "sumber": SOURCE,
        "dibuat_pada": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "periode": periods, "komoditas": commodities,
        "wilayah": [{"provinsi": p, "kabupaten_kota": k} for p, k in regions.items()],
        "ambang": THRESHOLDS,
    }
    return [meta, *checks.values(), *alerts.values(), *ranks.values()]


def build_gold(silver_path=SILVER_PATH, gold_dir=GOLD_DIR):
    """Hitung metrik dan tulis gold: dokumen JSONL (untuk MongoDB) + Parquet untuk analis."""
    gold_dir = Path(gold_dir)
    gold_dir.mkdir(parents=True, exist_ok=True)
    version = hashlib.sha256(Path(silver_path).read_bytes()).hexdigest()[:12]
    con = build_warehouse(silver_path)
    documents = build_documents(con, version)

    con.execute("SELECT * FROM metrik").df().to_parquet(gold_dir / "metrik.parquet", index=False)
    olap = con.execute((SQL_DIR / "olap.sql").read_text(encoding="utf-8")).df()
    olap.to_parquet(gold_dir / "olap_rollup.parquet", index=False)

    with open(gold_dir / "dokumen.jsonl", "w", encoding="utf-8") as handle:
        for doc in documents:
            handle.write(json.dumps(doc, ensure_ascii=False, allow_nan=False) + "\n")

    write_catalog(gold_dir / "katalog.json", silver_path, gold_dir, version)
    return {"versi": version, "dokumen": len(documents), "folder": str(gold_dir)}


def run_lakehouse():
    return {"silver": build_silver(), "gold": build_gold()}


if __name__ == "__main__":
    print(run_lakehouse())
