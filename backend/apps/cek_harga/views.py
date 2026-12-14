from datetime import datetime, timezone
from urllib.parse import urlencode

from django.http import HttpResponseRedirect, JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST
from pymongo.errors import PyMongoError

from utils.mongo import get_db

from . import services

PESAN_MONGO = "Basis data tidak dapat dijangkau. Coba lagi sebentar."
BATAS_BARIS = 100


def _status(exc):
    if isinstance(exc, services.ParameterTidakValid):
        return str(exc), 400
    if isinstance(exc, services.DataBelumSiap):
        return str(exc), 503
    return PESAN_MONGO, 503


GALAT = (services.ParameterTidakValid, services.DataBelumSiap, PyMongoError)


def _opsi(meta):
    return {
        "periode_opsi": [{"nilai": p["periode"], "label": services.nama_periode(p["periode"])
                          + ("" if p["lengkap"] else " (belum lengkap)")} for p in reversed(meta["periode"])],
        "wilayah_opsi": meta["wilayah"],
    }


@require_GET
def index(request):
    q = request.GET
    komoditas, wilayah = q.get("komoditas", ""), q.get("wilayah", "")
    konteks, status = {"pilih_komoditas": komoditas, "pilih_wilayah": wilayah,
                       "terima_kasih": "terima_kasih" in q}, 200
    try:
        db = get_db()
        meta = services.ambil_meta(db)
        periode = services.info_periode(meta, None)["periode"]
        konteks.update(_opsi(meta), pilih_periode=periode)
        konteks["komoditas_opsi"] = services.komoditas_periode(db, periode)
        periode = services.info_periode(meta, q.get("periode"))["periode"]
        konteks.update(pilih_periode=periode, komoditas_opsi=services.komoditas_periode(db, periode),
                       nama_periode=services.nama_periode(periode))
        if komoditas and wilayah:
            hasil = services.cek_harga(db, komoditas, wilayah, periode)
            konteks["hasil"] = hasil
            konteks["peringkat"] = services.peringkat(db, komoditas, periode)
            if hasil["tersedia"]:
                konteks["grafik"] = services.titik_grafik(hasil["riwayat"])
                konteks["riwayat_baru"] = hasil["riwayat"][::-1]
    except GALAT as exc:
        konteks["error"], status = _status(exc)
    return render(request, "cek_harga/index.html", konteks, status=status)


@require_GET
def halaman_peringatan(request):
    q = request.GET
    level = q.get("level", "provinsi")
    konteks, status = {"pilih_level": level, "pilih_provinsi": q.get("provinsi", ""),
                       "ambang_opsi": [int(a) for a in services.AMBANG_PILIHAN]}, 200
    try:
        db = get_db()
        konteks.update(_opsi(services.ambil_meta(db)))
        hasil = services.peringatan(db, level, q.get("periode"), q.get("ambang"), q.get("provinsi", ""))
        konteks.update(
            hasil=hasil, pilih_periode=hasil["periode"], pilih_ambang=int(hasil["ambang"]),
            nama_periode=services.nama_periode(hasil["periode"]),
            baris=hasil["items"][:BATAS_BARIS], jumlah=len(hasil["items"]), batas=BATAS_BARIS,
        )
    except GALAT as exc:
        konteks["error"], status = _status(exc)
    return render(request, "cek_harga/peringatan.html", konteks, status=status)


@require_GET
def api_cek_harga(request):
    q = request.GET
    try:
        data = services.cek_harga(get_db(), q.get("komoditas", ""), q.get("wilayah", ""), q.get("periode"))
    except GALAT as exc:
        pesan, status = _status(exc)
        return JsonResponse({"error": pesan}, status=status)
    return JsonResponse(data, json_dumps_params={"ensure_ascii": False})


@require_POST
def umpan_balik(request):
    """Kanal umpan balik (tahap Control). Tanpa akun, IP, atau data pribadi."""
    p = request.POST
    membantu = p.get("membantu")
    if membantu not in ("ya", "tidak"):
        return JsonResponse({"error": "Pilih ya atau tidak."}, status=400)
    konteks = {k: p.get(k, "")[:80] for k in ("komoditas", "wilayah", "periode")}
    try:
        get_db().umpan_balik.insert_one({
            "membantu": membantu == "ya", "komentar": p.get("komentar", "").strip()[:300],
            **konteks, "waktu": datetime.now(timezone.utc),
        })
    except PyMongoError:
        return JsonResponse({"error": PESAN_MONGO}, status=503)
    tujuan = reverse("cek_harga:index") + "?" + urlencode({**konteks, "terima_kasih": 1})
    return HttpResponseRedirect(tujuan)
