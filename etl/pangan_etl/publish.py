"""
Publish atomik ke MongoDB: isi koleksi staging, validasi, lalu rename menggantikan koleksi aktif.
Pembaca selalu melihat versi lama yang utuh atau versi baru yang utuh, tidak pernah setengah.
"""
import json

from .config import COLLECTION_GOLD
from .lakehouse import GOLD_DIR

BATCH_SIZE = 1_000


def atomic_replace(db, name, documents, prepare=None):
    """Ganti isi koleksi `name` secara atomik. `prepare(koleksi)` membuat indeks sebelum ditukar."""
    if not documents:
        raise ValueError(f"tidak ada dokumen untuk {name}; koleksi lama dipertahankan")
    staging = db[f"{name}_staging"]
    staging.drop()
    for start in range(0, len(documents), BATCH_SIZE):
        # salinan dangkal: insert_many menambahkan _id ke dict aslinya
        staging.insert_many([dict(d) for d in documents[start:start + BATCH_SIZE]])
    if prepare:
        prepare(staging)
    count = staging.count_documents({})
    if count != len(documents):
        raise ValueError(f"staging {name} tidak lengkap: {count}/{len(documents)}")
    staging.rename(name, dropTarget=True)
    return count


def publish_gold(db=None, gold_dir=GOLD_DIR):
    if db is None:
        from .load_mongo import get_db
        db = get_db()
    with open(gold_dir / "dokumen.jsonl", encoding="utf-8") as handle:
        documents = [json.loads(line) for line in handle]
    count = atomic_replace(db, COLLECTION_GOLD, documents)
    return {"koleksi": COLLECTION_GOLD, "dokumen": count, "versi": documents[0]["versi"]}
