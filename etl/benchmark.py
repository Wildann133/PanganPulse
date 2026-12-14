"""
Mengukur, bukan mengklaim: CSV vs Parquet, waktu SQL DuckDB, indeks MongoDB (explain), dan cache Redis.
Bagian yang layanannya tidak aktif dilewati dengan keterangan.

    python etl/benchmark.py            # tulis docs/hasil-benchmark.md
"""
import json
import os
import platform
import statistics
import tempfile
import time
from datetime import date
from pathlib import Path

import pandas as pd

from pangan_etl.config import COLLECTION_GOLD, COLLECTION_PRICES, MONGO_URI, MONTHLY_PRICES_CSV
from pangan_etl.lakehouse import GOLD_DIR, SILVER_PATH, build_warehouse

OUTPUT = Path(__file__).resolve().parents[1] / "docs" / "hasil-benchmark.md"
REPEAT = 5


def timed(func, repeat=REPEAT):
    """Median waktu (ms) dari beberapa ulangan."""
    samples = []
    for _ in range(repeat):
        start = time.perf_counter()
        func()
        samples.append((time.perf_counter() - start) * 1000)
    return statistics.median(samples)


def bench_files():
    # CSV pembanding berisi kolom yang sama persis dengan silver, agar adil
    silver = pd.read_parquet(SILVER_PATH)
    with tempfile.TemporaryDirectory() as folder:
        csv = Path(folder) / "silver.csv"
        silver.to_csv(csv, index=False)
        rows = [
            ("CSV", csv.stat().st_size, timed(lambda: pd.read_csv(csv)),
             timed(lambda: pd.read_csv(csv, usecols=["harga"]))),
            ("Parquet (zstd)", SILVER_PATH.stat().st_size, timed(lambda: pd.read_parquet(SILVER_PATH)),
             timed(lambda: pd.read_parquet(SILVER_PATH, columns=["harga"]))),
        ]
    lines = ["## CSV vs Parquet (isi sama, " + f"{len(silver):,} baris)", "",
             "| Format | Ukuran (MB) | Baca semua kolom (ms) | Baca 1 kolom (ms) |", "|---|---|---|---|"]
    lines += [f"| {n} | {s / 1e6:.2f} | {a:.1f} | {b:.1f} |" for n, s, a, b in rows]
    return lines


def bench_sql():
    build = timed(build_warehouse, repeat=3)
    metrics = pd.read_parquet(GOLD_DIR / "metrik.parquet")
    return ["## DuckDB", "", f"- Bangun skema bintang + seluruh metrik window/CTE: **{build:.0f} ms** "
            f"({len(metrics):,} baris metrik)."]


def bench_mongo():
    from pymongo import MongoClient
    lines = ["## MongoDB: indeks dan satu-baca", ""]
    try:
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=1500)
        client.admin.command("ping")
    except Exception as exc:  # noqa: BLE001
        return lines + [f"_Dilewati: MongoDB tidak terjangkau ({type(exc).__name__})._"]
    db = client[os.environ.get("MONGO_DB_NAME", "panganpulse")]
    sample = db[COLLECTION_PRICES].find_one({"level": "kabupaten_kota"}, sort=[("periode", -1)])
    if not sample or not db[COLLECTION_GOLD].find_one({"_id": "meta"}):
        return lines + ["_Dilewati: data belum dimuat (jalankan run_pipeline)._"]
    query = {k: sample[k] for k in ("level", "periode", "provinsi", "nama_wilayah")}

    # salinan tanpa indeks supaya koleksi aktif tidak diganggu
    plain = db["_bench_tanpa_indeks"]
    plain.drop()
    db[COLLECTION_PRICES].aggregate([{"$out": plain.name}])
    lines += ["| Query panel Daerahku | Rencana | Dokumen diperiksa | Median (ms) |", "|---|---|---|---|"]
    for label, collection in (("sebelum indeks", plain), ("sesudah indeks", db[COLLECTION_PRICES])):
        explain = collection.find(query).explain()
        stage = explain["queryPlanner"]["winningPlan"]
        plan = json.dumps(stage)
        lines.append(f"| {label} | {'IXSCAN' if 'IXSCAN' in plan else 'COLLSCAN'} | "
                     f"{explain['executionStats']['totalDocsExamined']:,} | "
                     f"{timed(lambda: list(collection.find(query))):.2f} |")
    plain.drop()
    key = f"cek|{sample['komoditas']}|{sample['provinsi']}|{sample['nama_wilayah']}"
    one = timed(lambda: db[COLLECTION_GOLD].find_one({"_id": key}))
    lines += ["", f"- Satu dokumen gold untuk satu halaman Cek Harga (`find_one` lewat `_id`): {one:.2f} ms."]
    return lines


def bench_redis():
    lines = ["## Redis", ""]
    url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    try:
        import redis
        client = redis.Redis.from_url(url, socket_connect_timeout=1)
        client.ping()
    except Exception as exc:  # noqa: BLE001
        return lines + [f"_Dilewati: Redis tidak terjangkau ({type(exc).__name__})._"]
    with open(GOLD_DIR / "dokumen.jsonl", encoding="utf-8") as handle:
        document = next(line for line in handle if '"cek|' in line)
    client.set("bench:cek", document, ex=60)
    read = timed(lambda: json.loads(client.get("bench:cek")), repeat=200)
    client.delete("bench:cek")
    return lines + [f"- Ambil + parse satu dokumen Cek Harga dari cache: **{read:.2f} ms** "
                    f"({len(document.encode()) / 1024:.1f} KB)."]


def main():
    header = ["# Hasil benchmark", "",
              f"Diukur {date.today().isoformat()} di {platform.system()} {platform.machine()}, "
              f"Python {platform.python_version()}. Median dari beberapa ulangan; angka berbeda di komputer lain.",
              f"Sumber data: `{MONTHLY_PRICES_CSV.name}`."]
    sections = [header, bench_files(), bench_sql(), bench_mongo(), bench_redis()]
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text("\n\n".join("\n".join(s) for s in sections) + "\n", encoding="utf-8")
    print(OUTPUT.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
