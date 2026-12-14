"""API "wajar atau tidak" dan peringatan lonjakan. Tampilannya menyatu di halaman yang sudah ada:
Perbandingan Wilayah (kartu Daerahku) dan Ringkasan Harga (kartu lonjakan per wilayah)."""
from django.http import JsonResponse
from django.views.decorators.http import require_GET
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
