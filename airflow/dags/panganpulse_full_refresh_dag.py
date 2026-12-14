"""Pembaruan data semua fitur setelah berkas sumber disiapkan."""
import logging
import os
from pathlib import Path
import subprocess
import sys
from datetime import timedelta

import pendulum
from airflow.decorators import dag, task


logger = logging.getLogger(__name__)


def run_mongo_script(name):
    from pangan_etl.config import ETL_DIR

    command = [sys.executable, "-u", str(ETL_DIR / "mongo" / name)]
    with subprocess.Popen(
        command, cwd=ETL_DIR, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
    ) as process:
        for line in process.stdout:
            logger.info("%s", line.rstrip())
        if (returncode := process.wait()) != 0:
            raise subprocess.CalledProcessError(returncode, command)


@dag(
    dag_id="panganpulse_full_refresh",
    description="Arsip RAW dan perbarui data seluruh fitur PanganPulse",
    start_date=pendulum.datetime(2026, 1, 1, tz="Asia/Jakarta"),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    default_args={"owner": "panganpulse", "retries": 1, "retry_delay": timedelta(minutes=2)},
    tags=["panganpulse", "etl"],
)
def full_refresh():
    @task
    def cek_file_mentah():
        from pangan_etl.extract_transform import check_raw_files

        return check_raw_files()

    @task
    def arsip_ke_minio():
        from pangan_etl.minio_storage import archive_all_raw_files

        return archive_all_raw_files()

    @task
    def normalisasi_harga_harian():
        import nbformat
        from nbclient import NotebookClient
        from pangan_etl.config import ETL_DIR, PROCESSED_DIR

        notebook = nbformat.read(ETL_DIR / "ETL.ipynb", as_version=4)
        notebook.cells = [
            cell for cell in notebook.cells
            if cell.cell_type == "code" and "airflow-normalization" in cell.metadata.get("tags", [])
        ]
        if not notebook.cells:
            raise ValueError("Sel normalisasi Airflow tidak ditemukan di ETL.ipynb.")
        output = PROCESSED_DIR / "harga_pangan_2025_2026_normalized.csv"
        before = output.stat().st_mtime_ns if output.exists() else None
        NotebookClient(
            notebook,
            timeout=1800,
            kernel_name="python3",
            resources={"metadata": {"path": str(ETL_DIR)}},
        ).execute()
        if not output.is_file() or output.stat().st_mtime_ns == before:
            raise RuntimeError("Notebook tidak memperbarui CSV harga harian.")
        # Laporkan keluaran teks sel tanpa menyalin tabel notebook ke log.
        for cell in notebook.cells:
            for item in cell.get("outputs", []):
                if item.output_type == "stream":
                    logger.info("%s", item.text.strip())
        return {"file": str(output), "ukuran_byte": output.stat().st_size}

    @task
    def siapkan_mongodb():
        run_mongo_script("init_db.py")

    @task
    def impor_harga_harian():
        run_mongo_script("import_harga.py")

    @task
    def bangun_ringkasan_dashboard():
        run_mongo_script("build_ringkasan.py")

    @task
    def ringkas_harga_bulanan():
        from pangan_etl.extract_transform import build_monthly_prices

        return build_monthly_prices()

    @task
    def hitung_metrik_perbandingan():
        from pangan_etl.regional_metrics import run_compute_metrics

        return run_compute_metrics()

    @task
    def muat_perbandingan():
        from pangan_etl.load_mongo import run_load

        return run_load()

    @task
    def bangun_silver_gold():
        from pangan_etl.lakehouse import run_lakehouse

        return run_lakehouse()

    @task
    def publish_gold_atomik():
        from pangan_etl.publish import publish_gold

        return publish_gold()

    @task
    def hitung_klaster():
        from pangan_etl.regional_clustering import DEFAULT_OUTPUT, main

        output = Path(os.getenv("PANGANPULSE_CLUSTER_OUTPUT", str(DEFAULT_OUTPUT)))
        pending = output.with_suffix(".json.tmp")
        try:
            result = main(["--output", str(pending)])
            pending.replace(output)
        finally:
            pending.unlink(missing_ok=True)
        return {"file": str(output), "periode_terakhir": result["latest_month"]}

    @task
    def validasi_data():
        from pangan_etl.config import MONGO_DB_NAME, MONGO_URI
        from pangan_etl.load_mongo import validate_load
        from pymongo import MongoClient

        comparison = validate_load()
        with MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000) as client:
            db = client[MONGO_DB_NAME]
            counts = {
                name: db[name].estimated_document_count()
                for name in ("harga_pangan", "ringkasan_bulanan", "periode", "gold_harga")
            }
        if not all(counts.values()):
            raise RuntimeError(f"Koleksi web belum lengkap: {counts}")
        return {"perbandingan": comparison, **counts}

    (
        cek_file_mentah() >> arsip_ke_minio() >> normalisasi_harga_harian()
        >> siapkan_mongodb() >> impor_harga_harian() >> bangun_ringkasan_dashboard()
        >> ringkas_harga_bulanan() >> hitung_metrik_perbandingan() >> muat_perbandingan()
        >> bangun_silver_gold() >> publish_gold_atomik() >> hitung_klaster() >> validasi_data()
    )


full_refresh()
