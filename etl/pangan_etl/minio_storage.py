"""
Integrasi MinIO untuk penyimpanan (staging/arsip) dataset mentah PanganPulse.

Fungsi utama:
  - Membuat bucket 'raw' secara otomatis jika belum tersedia.
  - Mengunggah dataset mentah CSV ke MinIO sebelum tahap transformasi Pandas
    agar data sumber tetap utuh, dapat diaudit, dan bisa diputar ulang (replay).
  - Menyediakan helper untuk mengunduh kembali file mentah dari MinIO.

Jalankan mandiri dari folder etl/:
    python -m pangan_etl.minio_storage
"""
import hashlib
from pathlib import Path

from minio import Minio
from minio.error import S3Error

from .config import (
    MINIO_ACCESS_KEY,
    MINIO_BUCKET_RAW,
    MINIO_ENDPOINT,
    MINIO_SECRET_KEY,
    MINIO_SECURE,
    RAW_DIR,
    RAW_FILES,
)


def get_minio_client() -> Minio:
    """Membuat instance client MinIO berdasarkan konfigurasi environment."""
    return Minio(
        MINIO_ENDPOINT,
        access_key=MINIO_ACCESS_KEY,
        secret_key=MINIO_SECRET_KEY,
        secure=MINIO_SECURE,
    )


def ensure_bucket(client: Minio, bucket_name: str = MINIO_BUCKET_RAW) -> str:
    """Memastikan bucket tujuan tersedia di MinIO; buat baru jika belum ada."""
    if not client.bucket_exists(bucket_name):
        client.make_bucket(bucket_name)
    return bucket_name


def _compute_sha256(file_path: Path) -> str:
    """Menghitung hash SHA-256 file mentah untuk verifikasi integritas arsip."""
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def upload_raw_file(
    file_path: Path | str,
    object_name: str | None = None,
    client: Minio | None = None,
    bucket_name: str = MINIO_BUCKET_RAW,
    skip_if_unchanged: bool = True,
) -> dict:
    """
    Mengunggah satu file dataset mentah ke bucket MinIO.
    Jika objek dengan ukuran dan hash SHA-256 yang sama sudah ada, unggahan dilewati
    agar proses pipeline idempoten dan cepat.
    """
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"File dataset mentah tidak ditemukan: {path}")

    minio_client = client or get_minio_client()
    ensure_bucket(minio_client, bucket_name)

    target_object = object_name or f"dataset/{path.name}"
    file_size = path.stat().st_size
    file_hash = _compute_sha256(path)

    if skip_if_unchanged:
        try:
            stat = minio_client.stat_object(bucket_name, target_object)
            existing_hash = (stat.metadata or {}).get("x-amz-meta-sha256")
            if stat.size == file_size and existing_hash == file_hash:
                return {
                    "object_name": target_object,
                    "status": "skipped",
                    "size_bytes": file_size,
                    "sha256": file_hash,
                }
        except S3Error as err:
            if err.code != "NoSuchKey":
                raise

    minio_client.fput_object(
        bucket_name=bucket_name,
        object_name=target_object,
        file_path=str(path),
        content_type="text/csv",
        metadata={"sha256": file_hash, "source_filename": path.name},
    )

    return {
        "object_name": target_object,
        "status": "uploaded",
        "size_bytes": file_size,
        "sha256": file_hash,
    }


def archive_all_raw_files(
    client: Minio | None = None,
    bucket_name: str = MINIO_BUCKET_RAW,
) -> dict:
    """Mengarsipkan seluruh file mentah yang terdaftar di RAW_FILES ke MinIO."""
    minio_client = client or get_minio_client()
    ensure_bucket(minio_client, bucket_name)

    uploaded = 0
    skipped = 0
    details = []

    for file_name in RAW_FILES:
        res = upload_raw_file(
            file_path=RAW_DIR / file_name,
            object_name=f"dataset/{file_name}",
            client=minio_client,
            bucket_name=bucket_name,
        )
        if res["status"] == "uploaded":
            uploaded += 1
        else:
            skipped += 1
        details.append(res)

    return {
        "bucket": bucket_name,
        "endpoint": MINIO_ENDPOINT,
        "total_files": len(RAW_FILES),
        "uploaded": uploaded,
        "skipped": skipped,
        "files": details,
    }


def download_raw_file(
    object_name: str,
    dest_path: Path | str,
    client: Minio | None = None,
    bucket_name: str = MINIO_BUCKET_RAW,
) -> Path:
    """Mengunduh file mentah dari MinIO ke path lokal (untuk replay ETL)."""
    minio_client = client or get_minio_client()
    destination = Path(dest_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    minio_client.fget_object(bucket_name, object_name, str(destination))
    return destination


def list_raw_objects(
    client: Minio | None = None,
    bucket_name: str = MINIO_BUCKET_RAW,
    prefix: str = "dataset/",
) -> list[dict]:
    """Menampilkan daftar file mentah yang tersimpan di bucket MinIO."""
    minio_client = client or get_minio_client()
    if not minio_client.bucket_exists(bucket_name):
        return []

    objects = minio_client.list_objects(bucket_name, prefix=prefix, recursive=True)
    return [
        {
            "object_name": obj.object_name,
            "size_bytes": obj.size,
            "last_modified": obj.last_modified.isoformat() if obj.last_modified else None,
        }
        for obj in objects
    ]


if __name__ == "__main__":
    summary = archive_all_raw_files()
    print(f"[MinIO] Bucket '{summary['bucket']}' @ {summary['endpoint']}")
    print(f"  Total file : {summary['total_files']}")
    print(f"  Diunggah   : {summary['uploaded']}")
    print(f"  Dilewati   : {summary['skipped']} (sudah up-to-date)")