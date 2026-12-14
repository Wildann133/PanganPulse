"""API "wajar atau tidak" dan peringatan lonjakan. Tampilannya menyatu di halaman yang sudah ada:
Perbandingan Wilayah (kartu Daerahku) dan Ringkasan Harga (kartu lonjakan per wilayah)."""
from datetime import datetime, timezone
from urllib.parse import urlencode

from django.http import HttpResponseRedirect, JsonResponse
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST
from pymongo.errors import PyMongoError

from utils.mongo import get_db

from . import services

PESAN_MONGO = "Basis data tidak dapat dijangkau. Coba lagi sebentar."


def _jawab(ambil):
    try:
        data = ambil()
    except services.ParameterTidakValid as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except services.DataBelumSiap as exc:
        return JsonResponse({"error": str(exc)}, status=503)
    except PyMongoError:
        return JsonResponse({"error": PESAN_MONGO}, status=503)
    return JsonResponse(data, json_dumps_params={"ensure_ascii": False})


@require_GET
def api_cek_harga(request):
    q = request.GET
    return _jawab(lambda: services.cek_harga(
        get_db(), q.get("komoditas", ""), q.get("wilayah", ""), q.get("periode")))


@require_GET
def api_peringatan(request):
    q = request.GET
    return _jawab(lambda: services.peringatan(
        get_db(), q.get("level", "provinsi"), q.get("periode"), q.get("ambang"), q.get("provinsi", "")))


@require_POST
def umpan_balik(request):
    """Kanal umpan balik (tahap Control). Tanpa akun, IP, atau data pribadi."""
    p = request.POST
    membantu = p.get("membantu")
    if membantu not in ("ya", "tidak"):
        return JsonResponse({"error": "Pilih ya atau tidak."}, status=400)
    konteks = {k: p.get(k, "")[:80] for k in ("komoditas", "wilayah", "periode", "level")}
    try:
        get_db().umpan_balik.insert_one({
            "membantu": membantu == "ya", "komentar": p.get("komentar", "").strip()[:300],
            **konteks, "waktu": datetime.now(timezone.utc),
        })
    except PyMongoError:
        return JsonResponse({"error": PESAN_MONGO}, status=503)
    tujuan = reverse("regional_comparison:index") + "?" + urlencode({**konteks, "terima_kasih": 1})
    return HttpResponseRedirect(tujuan)
