"""Aturan mutu data dan katalog sederhana (governance): apa datanya, dari mana, seberapa sehat."""
import json
from pathlib import Path

import pandas as pd

KEY = ["komoditas", "provinsi", "kabupaten_kota", "periode"]


def check_silver(df):
    """Aturan wajib. Melanggar salah satunya = build dibatalkan."""
    rules = {
        "tidak_kosong": len(df) > 0,
        "tanpa_nilai_hilang": not df[KEY + ["harga", "n_obs"]].isna().any().any(),
        "harga_positif": bool((df["harga"] > 0).all()),
        "kunci_unik": not df.duplicated(KEY).any(),
        "format_periode": bool(df["periode"].astype(str).str.fullmatch(r"\d{4}-(0[1-9]|1[0-2])").all()),
    }
    failed = [name for name, ok in rules.items() if not ok]
    if failed:
        raise ValueError(f"Aturan mutu silver gagal: {', '.join(failed)}")
    return {name: "lulus" for name in rules}


def write_catalog(path, silver_path, gold_dir, version):
    """Katalog metadata + lineage untuk tiap dataset lapisan silver dan gold."""
    entries = []
    for name, file, upstream in (
        ("silver.harga_bulanan", Path(silver_path), "etl/data/processed/regional_monthly_prices.csv"),
        ("gold.metrik", Path(gold_dir) / "metrik.parquet", "silver.harga_bulanan (sql/warehouse.sql, sql/metrik.sql)"),
        ("gold.olap_rollup", Path(gold_dir) / "olap_rollup.parquet", "silver.harga_bulanan (sql/olap.sql)"),
    ):
        df = pd.read_parquet(file)
        entries.append({
            "dataset": name, "berkas": file.name, "berasal_dari": upstream,
            "baris": len(df), "kolom": {c: str(t) for c, t in df.dtypes.items()},
        })
    catalog = {"versi": version, "pemilik": "tim PanganPulse", "data_pribadi": False, "dataset": entries}
    Path(path).write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")
    return catalog
