"""Membaca dokumen gold (dibuat etl/pangan_etl/lakehouse.py). Satu _id menjawab satu tampilan.

Pola cache-aside: cek cache -> bila tidak ada, baca MongoDB -> simpan. Kunci memuat versi data,
jadi begitu gold baru dipublish, cache lama otomatis tidak terpakai.
"""
import hashlib
import logging

from django.core.cache import cache

from utils.nama import nama_daerah, nama_komoditas

KOLEKSI = "gold_harga"
TTL_DOKUMEN = 60 * 60
TTL_META = 30
BATAS_CAKUPAN_TIPIS = 5     # provinsi dengan kab/kota melapor lebih sedikit dari ini diberi catatan
AMBANG_PILIHAN = (5.0, 10.0, 15.0, 20.0)
BULAN = ("Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
         "Agustus", "September", "Oktober", "November", "Desember")

logger = logging.getLogger(__name__)


class ParameterTidakValid(ValueError):
    pass


class DataBelumSiap(RuntimeError):
    pass


def rupiah(nilai):
    return "Rp" + f"{round(nilai):,}".replace(",", ".")


def persen(nilai):
    return f"{abs(nilai):.1f}".replace(".", ",").removesuffix(",0") + "%"


def nama_periode(periode):
    tahun, bulan = periode.split("-")
    return f"{BULAN[int(bulan) - 1]} {tahun}"


def _cache(operasi, *args):
    """Cache mati (mis. Redis tidak jalan) tidak boleh mematikan halaman."""
    try:
        return getattr(cache, operasi)(*args)
    except Exception:  # noqa: BLE001 - tiap backend melempar jenis error berbeda
        logger.warning("cache tidak tersedia", exc_info=True)
        return None


def _ambil(db, kunci_cache, _id, ttl):
    kunci = "cek:" + hashlib.sha1(kunci_cache.encode()).hexdigest()
    dokumen = _cache("get", kunci)
    if dokumen is None:
        dokumen = db[KOLEKSI].find_one({"_id": _id})
        if dokumen is not None:
            _cache("set", kunci, dokumen, ttl)
    return dokumen


def ambil_meta(db):
    meta = _ambil(db, "meta", "meta", TTL_META)
    if not meta:
        raise DataBelumSiap("Data belum tersedia. Jalankan: cd etl && python -m pangan_etl.run_pipeline")
    return meta


def _dokumen(db, meta, _id):
    return _ambil(db, f"{meta['versi']}|{meta['dibuat_pada']}|{_id}", _id, TTL_DOKUMEN)


def periode_awal(meta):
    """Bulan lengkap terakhir; bulan berjalan tetap bisa dipilih."""
    lengkap = [p["periode"] for p in meta["periode"] if p["lengkap"]]
    return lengkap[-1] if lengkap else meta["periode"][-1]["periode"]


def info_periode(meta, periode):
    periode = periode or periode_awal(meta)
    for p in meta["periode"]:
        if p["periode"] == periode:
            return p
    raise ParameterTidakValid("Bulan yang dipilih tidak tersedia.")


def pecah_wilayah(meta, wilayah):
    """'Jawa Barat|Kota Bogor' atau 'Jawa Barat' -> (provinsi, kabupaten_kota), divalidasi."""
    provinsi, _, kab = (wilayah or "").partition("|")
    for w in meta["wilayah"]:
        if w["provinsi"] == provinsi and (not kab or kab in w["kabupaten_kota"]):
            return provinsi, kab
    raise ParameterTidakValid("Daerah yang dipilih tidak tersedia.")


def susun_kalimat(komoditas, provinsi, kab, data):
    """Satu kalimat berbahasa awam yang menjawab 'wajar atau tidak'."""
    tempat = nama_daerah(kab) if kab else f"Provinsi {provinsi}"
    pembanding = provinsi if kab else "nasional"
    selisih = data["selisih_pct"]
    if abs(selisih) < 0.05:
        bagian = [f"sama dengan harga tengah {pembanding}"]
    else:
        arah = "di atas" if selisih > 0 else "di bawah"
        bagian = [f"{persen(selisih)} {arah} harga tengah {pembanding}"]

    jenis = "kabupaten/kota" if kab else "provinsi"
    if data["total_wilayah"] > 1:
        bagian.append(f"lebih mahal daripada {round(data['persentil'])}% {jenis} lain")
    if data["bulan_naik"] >= 2:
        bagian.append(f"naik {data['bulan_naik']} bulan berturut-turut")
    elif data["bulan_turun"] >= 2:
        bagian.append(f"turun {data['bulan_turun']} bulan berturut-turut")
    elif data["perubahan_pct"] is not None and abs(data["perubahan_pct"]) >= 0.05:
        kata = "naik" if data["perubahan_pct"] > 0 else "turun"
        bagian.append(f"{kata} {persen(data['perubahan_pct'])} dari bulan sebelumnya")
    return f"Harga {nama_komoditas(komoditas)} di {tempat} {rupiah(data['harga'])}: {', '.join(bagian)}."


def titik_grafik(riwayat, lebar=600, tinggi=160, tepi=8):
    """Koordinat garis SVG (harga daerah dan harga tengah pembanding), dirender di server."""
    nilai = [r[k] for r in riwayat for k in ("harga", "median_pembanding")]
    bawah, atas = min(nilai), max(nilai)
    rentang = (atas - bawah) or 1
    # sumbu x mengikuti kalender, supaya bulan yang hilang terlihat sebagai jarak
    urutan = [int(r["periode"][:4]) * 12 + int(r["periode"][5:]) for r in riwayat]
    lebar_bulan = (urutan[-1] - urutan[0]) or 1

    def garis(kolom):
        titik = []
        for r, u in zip(riwayat, urutan):
            x = tepi + (u - urutan[0]) / lebar_bulan * (lebar - 2 * tepi)
            y = tinggi - tepi - (r[kolom] - bawah) / rentang * (tinggi - 2 * tepi)
            titik.append(f"{x:.1f},{y:.1f}")
        return " ".join(titik)

    return {"lebar": lebar, "tinggi": tinggi, "harga": garis("harga"), "pembanding": garis("median_pembanding"),
            "terendah": rupiah(bawah), "tertinggi": rupiah(atas),
            "awal": nama_periode(riwayat[0]["periode"]), "akhir": nama_periode(riwayat[-1]["periode"])}


def cek_harga(db, komoditas, wilayah, periode=None):
    meta = ambil_meta(db)
    if komoditas not in meta["komoditas"]:
        raise ParameterTidakValid("Komoditas yang dipilih tidak tersedia.")
    provinsi, kab = pecah_wilayah(meta, wilayah)
    info = info_periode(meta, periode)

    kunci_wilayah = f"{provinsi}|{kab}" if kab else provinsi
    dokumen = _dokumen(db, meta, f"cek|{komoditas}|{kunci_wilayah}")
    riwayat = [r for r in (dokumen or {}).get("riwayat", []) if r["periode"] <= info["periode"]]
    hasil = {
        "komoditas": komoditas, "provinsi": provinsi, "kabupaten_kota": kab,
        "periode": info["periode"], "lengkap": info["lengkap"], "versi": meta["versi"],
        "tersedia": bool(riwayat) and riwayat[-1]["periode"] == info["periode"],
    }
    if not hasil["tersedia"]:
        return hasil
    data = riwayat[-1]
    hasil.update(
        data=data, jalur=dokumen["jalur"],
        kalimat=susun_kalimat(komoditas, provinsi, kab, data),
        cakupan_tipis=data["n_kabkota"] < BATAS_CAKUPAN_TIPIS,
        riwayat=riwayat,
    )
    return hasil


def baca_ambang(mentah):
    try:
        nilai = float(mentah or 10)
    except ValueError:
        nilai = None
    if nilai not in AMBANG_PILIHAN:
        raise ParameterTidakValid("Ambang kenaikan tidak tersedia.")
    return nilai


def peringatan(db, level, periode=None, ambang=None, provinsi=""):
    meta = ambil_meta(db)
    if level not in ("provinsi", "kabupaten_kota"):
        raise ParameterTidakValid("Tingkat wilayah tidak tersedia.")
    if provinsi:
        pecah_wilayah(meta, provinsi)
    ambang = baca_ambang(ambang)
    info = info_periode(meta, periode)
    dokumen = _dokumen(db, meta, f"lonjakan|{level}|{info['periode']}") or {"items": []}
    items = [i for i in dokumen["items"]
             if i["perubahan_pct"] >= ambang and (not provinsi or i["provinsi"] == provinsi)]
    return {"periode": info["periode"], "lengkap": info["lengkap"], "ambang": ambang, "items": items}


def peringkat(db, komoditas, periode=None, jumlah=5):
    meta = ambil_meta(db)
    if komoditas not in meta["komoditas"]:
        raise ParameterTidakValid("Komoditas yang dipilih tidak tersedia.")
    info = info_periode(meta, periode)
    dokumen = _dokumen(db, meta, f"peringkat|{komoditas}|{info['periode']}")
    if not dokumen:
        return {"termahal": [], "termurah": [], "median_nasional": None}
    items = dokumen["items"]
    return {"termahal": items[:jumlah], "termurah": items[::-1][:jumlah],
            "median_nasional": dokumen["median_nasional"]}


def komoditas_periode(db, periode):
    """Komoditas yang punya data pada bulan itu (nama 2025 dan 2026 bisa berbeda)."""
    meta = ambil_meta(db)
    ada = [k for k in meta["komoditas"] if _dokumen(db, meta, f"peringkat|{k}|{periode}")]
    return ada or meta["komoditas"]
