import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from pangan_etl.minio_storage import ensure_bucket, upload_raw_file


class MinioStorageTests(unittest.TestCase):
    def test_ensure_bucket_creates_when_missing(self):
        mock_client = MagicMock()
        mock_client.bucket_exists.return_value = False

        bucket = ensure_bucket(mock_client, "raw")

        self.assertEqual(bucket, "raw")
        mock_client.make_bucket.assert_called_once_with("raw")

    def test_upload_raw_file_puts_object_with_sha256_metadata(self):
        mock_client = MagicMock()
        mock_client.bucket_exists.return_value = True

        with tempfile.TemporaryDirectory() as tmpdir:
            sample_csv = Path(tmpdir) / "januari.csv"
            sample_csv.write_text("Provinsi,Komoditas,Harga\nAceh,CABAI MERAH,60000\n", encoding="utf-8")

            result = upload_raw_file(
                file_path=sample_csv,
                object_name="dataset/januari.csv",
                client=mock_client,
                bucket_name="raw",
                skip_if_unchanged=False,
            )

        self.assertEqual(result["status"], "uploaded")
        self.assertEqual(result["object_name"], "dataset/januari.csv")
        mock_client.fput_object.assert_called_once()
        kwargs = mock_client.fput_object.call_args.kwargs
        self.assertEqual(kwargs["bucket_name"], "raw")
        self.assertIn("sha256", kwargs["metadata"])


if __name__ == "__main__":
    unittest.main()