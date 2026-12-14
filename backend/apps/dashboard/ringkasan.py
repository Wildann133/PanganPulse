"""Data untuk Dashboard (/api/ringkasan): satu respons berisi semua yang digambar halaman.

Nasional memakai `ringkasan_bulanan` (median atau rata-rata). Daerah dan sebaran provinsi memakai
`regional_comparison_prices`, yang hanya menyimpan RATA-RATA bulanan.
"""
import json
from functools import lru_cache
from pathlib import Path

from django.conf import settings

from . import daerah, services

KOLEKSI = daerah.KOLEKSI


@lru_cache(maxsize=1)
def komoditas_peta():
    """Komoditas yang tersedia di Peta Klaster (agar tautannya tidak salah sasaran)."""
    berkas = Path(settings.BASE_DIR) / "static" / "regional_clustering" / "monthly.json"
    try:
        return sorted(json.loads(berkas.read_text(encoding="utf-8"))["commodities"])
    except (OSError, KeyError, ValueError):
        return []


def _seri_nasional(db, ukuran):
    seri = {}
    for d in db.ringkasan_bulanan.find({}, {"_id": 0}).sort("periode", 1):
        seri.setdefault(d["periode"], {})[d["komoditas"]] = d
    return seri


def _seri_daerah(db, level, provinsi, nama):
    """Bentuk yang sama dengan seri nasional, supaya `services.bandingkan` bisa dipakai lagi."""
    seri = {}
    kursor = db[KOLEKSI].find({"level": level, "provinsi": provinsi, "nama_wilayah": nama}, {"_id": 0})
    for d in kursor:
        seri.setdefault(d["periode"], {})[d["komoditas"]] = {
            "rata_rata": d["harga_rata2"],
            "n_observasi": d.get("n_obs", 0),
            "n_wilayah": d.get("jumlah_kabkota", 1),
            "minimum": d["harga_rata2"],
            "maksimum": d["harga_rata2"],
            "selisih_pct": d.get("selisih_persen"),
        }
    return seri


def _sebaran_provinsi(db, periode):
    """{komoditas: [[provinsi, harga rata-rata], ...]} urut termurah ke termahal."""
    hasil = {}
    kursor = db[KOLEKSI].find(
        {"level": "provinsi", "periode": periode},
        {"_id": 0, "komoditas": 1, "nama_wilayah": 1, "harga_rata2": 1},
    )
    for d in kursor:
        hasil.setdefault(d["komoditas"], []).append([d["nama_wilayah"], round(d["harga_rata2"])])
    for daftar in hasil.values():
        daftar.sort(key=lambda x: x[1])
    return hasil


def bangun(db, periode=None, pembanding=None, ukuran="median", ambang=None, provinsi="", kabupaten_kota=""):
    if ukuran not in services.UKURAN_VALID:
        raise services.ParameterTidakValid("ukuran tidak tersedia")
    daftar = list(db.periode.find({}, {"_id": 0}).sort("periode", 1))
    if not daftar:
        raise services.DataBelumSiap("Ringkasan belum dibuat. Jalankan etl/mongo/build_ringkasan.py")
    tersedia = [p["periode"] for p in daftar]

    periode = periode or services.pilih_periode_awal(daftar)
    if periode not in tersedia:
        raise services.ParameterTidakValid("periode tidak tersedia")
    if not pembanding or pembanding == periode:
        pembanding = services.periode_sebelumnya(daftar, periode)
    elif pembanding not in tersedia:
        raise services.ParameterTidakValid("pembanding tidak tersedia")
    ambang = services.baca_ambang(ambang)

    if provinsi:
        wilayah = daerah.daftar_daerah(db)
        if provinsi not in wilayah:
            raise services.ParameterTidakValid("provinsi tidak tersedia")
        if kabupaten_kota and kabupaten_kota not in wilayah[provinsi]:
            raise services.ParameterTidakValid("kabupaten_kota tidak tersedia di provinsi itu")
        ukuran = "rata_rata"  # data daerah tidak menyimpan median
        level = "kabupaten_kota" if kabupaten_kota else "provinsi"
        seri = _seri_daerah(db, level, provinsi, kabupaten_kota or provinsi)
    else:
        seri = _seri_nasional(db, ukuran)

    sekarang = seri.get(periode, {})
    komoditas = services.bandingkan(sekarang, seri.get(pembanding, {}), ukuran)
    for k in komoditas:
        k["selisih_pct"] = sekarang[k["nama"]].get("selisih_pct")

    lengkap = {p["periode"] for p in daftar if p["lengkap"]}
    tampil = lengkap | {periode, pembanding}
    tren = {}
    for per in tersedia:
        if per not in tampil:
            continue
        for nama, d in seri.get(per, {}).items():
            tren.setdefault(nama, []).append([per, round(d[ukuran])])

    info = {p["periode"]: p for p in daftar}
    catatan = []
    for label, per in (("Periode", periode), ("Pembanding", pembanding)):
        if per and not info[per]["lengkap"]:
            catatan.append(f"{label} {per} belum lengkap (data sampai {info[per]['tanggal_akhir']}).")
    if pembanding and info[pembanding]["jumlah_komoditas"] != info[periode]["jumlah_komoditas"]:
        catatan.append("Jumlah komoditas kedua periode berbeda; perubahan hanya untuk yang ada di keduanya.")

    return {
        "periode": periode,
        "pembanding": pembanding,
        "ukuran": ukuran,
        "ambang": ambang,
        "provinsi": provinsi,
        "kabupaten_kota": kabupaten_kota,
        "periode_tersedia": tersedia,
        "komoditas": komoditas,
        "tren": tren,
        "sebaran": _sebaran_provinsi(db, periode),
        "peta": komoditas_peta(),
        "status": services.ambil_status(db),
        "catatan": catatan,
    }


ARAH_VALID = ("naik", "turun", "semua")
BATAS_MAKS = 1000


def wilayah_berubah(db, level="provinsi", periode=None, pembanding=None, ambang=None, arah="naik",
                    komoditas="", provinsi="", batas=8):
    """Wilayah yang harganya berubah >= ambang antara `periode` dan `pembanding` (rata-rata bulanan).

    Dihitung langsung dari harga per wilayah, jadi mengikuti pembanding apa pun dan juga bisa penurunan.
    `jumlah` adalah seluruh yang lolos, walau `items` dibatasi `batas`.
    """
    if level not in ("provinsi", "kabupaten_kota"):
        raise services.ParameterTidakValid("tingkat wilayah tidak tersedia")
    if arah not in ARAH_VALID:
        raise services.ParameterTidakValid("arah tidak tersedia")
    daftar = list(db.periode.find({}, {"_id": 0}).sort("periode", 1))
    if not daftar:
        raise services.DataBelumSiap("Ringkasan belum dibuat. Jalankan etl/mongo/build_ringkasan.py")
    tersedia = [p["periode"] for p in daftar]
    periode = periode or services.pilih_periode_awal(daftar)
    if periode not in tersedia:
        raise services.ParameterTidakValid("periode tidak tersedia")
    if not pembanding or pembanding == periode:
        pembanding = services.periode_sebelumnya(daftar, periode)
    elif pembanding not in tersedia:
        raise services.ParameterTidakValid("pembanding tidak tersedia")
    ambang = services.baca_ambang(ambang)
    try:
        batas = min(max(int(batas), 1), BATAS_MAKS)
    except (TypeError, ValueError):
        raise services.ParameterTidakValid("batas harus berupa angka")
    hasil = {"periode": periode, "pembanding": pembanding, "ambang": ambang, "arah": arah, "jumlah": 0, "items": []}
    if not pembanding:
        return hasil

    saring = {"level": level, "periode": {"$in": [periode, pembanding]}}
    if komoditas:
        saring["komoditas"] = str(komoditas)
    if provinsi and level == "kabupaten_kota":
        saring["provinsi"] = str(provinsi)
    harga = {}
    kursor = db[KOLEKSI].find(saring, {"_id": 0, "komoditas": 1, "provinsi": 1, "nama_wilayah": 1,
                                       "periode": 1, "harga_rata2": 1})
    for d in kursor:
        harga.setdefault((d["komoditas"], d["provinsi"], d["nama_wilayah"]), {})[d["periode"]] = d["harga_rata2"]

    items = []
    for (nama, prov, wilayah), per in harga.items():
        sekarang, lalu = per.get(periode), per.get(pembanding)
        if not sekarang or not lalu:
            continue
        pct = round((sekarang / lalu - 1) * 100, 2)
        lolos = pct >= ambang if arah == "naik" else pct <= -ambang if arah == "turun" else abs(pct) >= ambang
        if lolos:
            items.append({"komoditas": nama, "provinsi": prov, "wilayah": wilayah, "harga": round(sekarang),
                          "harga_pembanding": round(lalu), "perubahan_pct": pct})
    items.sort(key=lambda i: (-abs(i["perubahan_pct"]), i["komoditas"], i["wilayah"]))
    hasil["jumlah"] = len(items)
    hasil["items"] = items[:batas]
    return hasil
