"""
Menyiapkan seluruh data PanganPulse dalam SATU perintah.

Urutan langkah (sama dengan langkah 4-5 di README, ditambah data peta klaster):
  1. cek koneksi MongoDB
  2. init_db           : koleksi + indeks
  3. import_harga      : CSV hasil ETL -> MongoDB          (butuh harga_pangan_2025_2026_normalized.csv)
  4. build_ringkasan   : ringkasan bulanan untuk dashboard (butuh file yang sama)
  5. run_pipeline      : pipeline Regional Comparison (arsip MinIO, metrik, muat ke MongoDB)
  6. regional_clustering_monthly : data Peta Klaster Harga

Cara pakai (dari root proyek, virtual environment aktif, MongoDB sudah jalan):
    python etl/run_all.py                    # semua langkah
    python etl/run_all.py --limit 50000      # impor harga hanya 50.000 baris (uji cepat)
    python etl/run_all.py --skip-minio       # tanpa arsip MinIO
    python etl/run_all.py --skip-clustering  # tanpa data peta klaster
    python etl/run_all.py --dry-run          # hanya tampilkan rencana
"""
import argparse
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ETL_DIR = ROOT / "etl"
NORMALIZED_CSV = ETL_DIR / "data" / "processed" / "harga_pangan_2025_2026_normalized.csv"


@dataclass
class Step:
    name: str
    command: list = field(default_factory=list)
    cwd: Path = ROOT
    skip_reason: str = ""


def build_steps(args, python=None, root=ROOT, normalized_csv=NORMALIZED_CSV):
    """Susun daftar langkah. Langkah yang dilewati diberi ``skip_reason``."""
    python = python or sys.executable
    etl = root / "etl"
    has_csv = Path(normalized_csv).exists()
    missing_csv = (
        "" if has_csv else
        "harga_pangan_2025_2026_normalized.csv belum ada (jalankan etl/ETL.ipynb atau minta dari tim)"
    )

    import_cmd = [python, str(etl / "mongo" / "import_harga.py")]
    if args.limit:
        import_cmd += ["--limit", str(args.limit)]

    pipeline_cmd = [python, "-m", "pangan_etl.run_pipeline"]
    if args.skip_minio:
        pipeline_cmd.append("--skip-minio")

    return [
        Step("Buat koleksi dan indeks MongoDB", [python, str(etl / "mongo" / "init_db.py")], root),
        Step("Impor data harga ke MongoDB", import_cmd, root,
             "dilewati lewat --skip-import" if args.skip_import else missing_csv),
        Step("Bangun ringkasan bulanan (Dashboard)", [python, str(etl / "mongo" / "build_ringkasan.py")], root,
             "dilewati lewat --skip-import" if args.skip_import else missing_csv),
        Step("Jalankan pipeline Perbandingan Wilayah", pipeline_cmd, etl),
        Step("Hitung data Peta Klaster Harga", [python, str(etl / "regional_clustering_monthly.py")], root,
             "dilewati lewat --skip-clustering" if args.skip_clustering else ""),
    ]


def check_mongo(uri, timeout_ms=3000):
    from pymongo import MongoClient
    MongoClient(uri, serverSelectionTimeoutMS=timeout_ms).admin.command("ping")


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Siapkan seluruh data PanganPulse")
    parser.add_argument("--limit", type=int, default=None, help="impor hanya N baris pertama (uji cepat)")
    parser.add_argument("--skip-minio", action="store_true", help="lewati arsip dataset ke MinIO")
    parser.add_argument("--skip-import", action="store_true", help="lewati impor harga dan ringkasan bulanan")
    parser.add_argument("--skip-clustering", action="store_true", help="lewati data Peta Klaster Harga")
    parser.add_argument("--dry-run", action="store_true", help="tampilkan rencana tanpa menjalankan")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    steps = build_steps(args)

    if args.dry_run:
        for i, step in enumerate(steps, 1):
            status = f"DILEWATI ({step.skip_reason})" if step.skip_reason else "jalankan"
            print(f"{i}. {step.name}: {status}")
            if not step.skip_reason:
                print(f"     {' '.join(step.command)}   [cwd={step.cwd}]")
        return 0

    from pangan_etl.config import MONGO_URI  # etl/ ada di sys.path saat skrip dijalankan
    try:
        check_mongo(MONGO_URI)
    except Exception as exc:
        print(f"MongoDB tidak dapat dihubungi di {MONGO_URI}: {exc}")
        print("Nyalakan dulu: docker compose --env-file .env -f docker/docker-compose.yml up -d mongo minio mongo-express")
        return 1

    for i, step in enumerate(steps, 1):
        print(f"\n[{i}/{len(steps)}] {step.name}")
        if step.skip_reason:
            print(f"    dilewati: {step.skip_reason}")
            continue
        result = subprocess.run(step.command, cwd=step.cwd)
        if result.returncode != 0:
            print(f"\nLangkah {i} gagal (kode {result.returncode}). Perbaiki lalu jalankan ulang; "
                  "semua langkah aman diulang.")
            return result.returncode

    print("\nSelesai. Jalankan web: cd backend && python manage.py runserver")
    return 0


if __name__ == "__main__":
    sys.exit(main())
