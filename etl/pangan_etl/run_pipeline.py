"""
Menjalankan seluruh pipeline Regional Comparison dari terminal (tanpa Airflow).

Cara pakai (dari folder etl/):
    python -m pangan_etl.run_pipeline              # semua tahap sampai MongoDB
    python -m pangan_etl.run_pipeline --skip-load  # berhenti sebelum MongoDB
"""
import argparse

from .extract_transform import build_monthly_prices, check_raw_files
from .lakehouse import run_lakehouse
from .load_mongo import run_load, validate_load
from .publish import publish_gold
from .regional_metrics import run_compute_metrics
from .minio_storage import archive_all_raw_files


def main():
    parser = argparse.ArgumentParser(description="Pipeline ETL PanganPulse")
    parser.add_argument("--skip-minio", action="store_true",
                        help="lewati tahap arsip dataset mentah ke MinIO")
    parser.add_argument("--skip-load", action="store_true",
                        help="jangan muat ke MongoDB (hanya hasilkan CSV)")
    args = parser.parse_args()

    print("1/8 Cek file mentah ...", check_raw_files())
    if not args.skip_minio:
        print("2/8 Arsip dataset mentah ke MinIO ...", archive_all_raw_files())
    else:
        print("2/8 Arsip MinIO dilewati.")

    print("3/8 Bersihkan & ringkas bulanan ...", build_monthly_prices())
    print("4/8 Hitung metrik ...", run_compute_metrics())
    print("5/8 Silver Parquet & gold ...", run_lakehouse())
    if args.skip_load:
        print("Selesai (MongoDB dilewati).")
        return
    print("6/8 Muat ke MongoDB ...", run_load())
    print("7/8 Validasi ...", validate_load())
    print("8/8 Publish gold (atomik) ...", publish_gold())
    print("Selesai.")


if __name__ == "__main__":
    main()
    