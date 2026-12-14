"""Fitur "Daerahku": harga per komoditas di satu provinsi atau kabupaten/kota.

Datanya dari koleksi `regional_comparison_prices` (keluaran pipeline Perbandingan Wilayah),
yaitu RATA-RATA harga bulanan per wilayah, bukan median nasional seperti kartu Dashboard.
"""
from .services import AMBANG_LONJAKAN, ParameterTidakValid, DataBelumSiap

KOLEKSI = "regional_comparison_prices"


def daftar_daerah(db):
    """{provinsi: [kabupaten/kota, ...]} dari periode terbaru."""
    periode = sorted(db[KOLEKSI].distinct("periode"))
    if not periode:
        raise DataBelumSiap("Data wilayah belum tersedia. Jalankan pipeline Perbandingan Wilayah.")
    hasil = {}
    kursor = db[KOLEKSI].find(
        {"level": "kabupaten_kota", "periode": periode[-1]},
        {"_id": 0, "provinsi": 1, "nama_wilayah": 1},
    )
    for d in kursor:
        hasil.setdefault(d["provinsi"], set()).add(d["nama_wilayah"])
    return {p: sorted(hasil[p]) for p in sorted(hasil)}


def _harga(db, level, provinsi, nama, periode):
    if periode is None:
        return {}
    kursor = db[KOLEKSI].find(
        {"level": level, "periode": periode, "provinsi": provinsi, "nama_wilayah": nama},
        {"_id": 0},
    )
    return {d["komoditas"]: d for d in kursor}


def ringkasan_daerah(db, provinsi, kabupaten_kota, periode, pembanding, ambang=AMBANG_LONJAKAN):
    """Harga, perubahan, dan lonjakan satu daerah. Semua parameter divalidasi terhadap isi database."""
    daerah = daftar_daerah(db)
    if provinsi not in daerah:
        raise ParameterTidakValid("provinsi tidak tersedia")
    if kabupaten_kota and kabupaten_kota not in daerah[provinsi]:
        raise ParameterTidakValid("kabupaten_kota tidak tersedia di provinsi itu")

    tersedia = sorted(db[KOLEKSI].distinct("periode"))
    if periode not in tersedia:
        raise ParameterTidakValid("periode tidak tersedia")
    if pembanding and pembanding not in tersedia:
        raise ParameterTidakValid("pembanding tidak tersedia")

    level = "kabupaten_kota" if kabupaten_kota else "provinsi"
    nama = kabupaten_kota or provinsi
    sekarang = _harga(db, level, provinsi, nama, periode)
    lalu = _harga(db, level, provinsi, nama, pembanding or None)

    komoditas = []
    for k, d in sekarang.items():
        lama = lalu.get(k, {}).get("harga_rata2")
        komoditas.append({
            "nama": k,
            "harga": d["harga_rata2"],
            "harga_pembanding": lama,
            "perubahan_pct": round((d["harga_rata2"] / lama - 1) * 100, 2) if lama else None,
            "selisih_rata2_pct": d.get("selisih_persen"),
        })
    komoditas.sort(key=lambda k: (k["perubahan_pct"] is None, -(k["perubahan_pct"] or 0), k["nama"]))
    return {
        "level": level,
        "nama": nama,
        "provinsi": provinsi,
        "periode": periode,
        "pembanding": pembanding or None,
        "ambang_lonjakan": ambang,
        "komoditas": komoditas,
        "lonjakan": [k for k in komoditas if k["perubahan_pct"] is not None and k["perubahan_pct"] >= ambang],
    }
