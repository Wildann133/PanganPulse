from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET
from pymongo.errors import PyMongoError

from utils.mongo import get_db

from . import daerah, services


@require_GET
def home(request):
    """Beranda: Dashboard Overview. Datanya diambil browser dari /api/ringkasan."""
    return render(request, "dashboard/home.html")


@require_GET
def api_ringkasan(request):
    """JSON untuk Dashboard Overview. Parameter (daftar putih): `periode` dan `pembanding` (YYYY-MM), `ukuran` (median | rata_rata), `ambang` (5 | 10 | 15 | 20)."""
    try:
        data = services.bangun_ringkasan(
            get_db(),
            periode=request.GET.get("periode") or None,
            ukuran=request.GET.get("ukuran", "median"),
            pembanding=request.GET.get("pembanding") or None,
            ambang=request.GET.get("ambang") or None,
        )
    except services.ParameterTidakValid as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except services.DataBelumSiap as exc:
        return JsonResponse({"error": str(exc)}, status=503)
    except PyMongoError:
        return JsonResponse({"error": "MongoDB tidak dapat dijangkau"}, status=503)
    return JsonResponse(data, json_dumps_params={"ensure_ascii": False})


def _jawab_json(ambil):
    """Jalankan `ambil()` dan ubah error yang dikenal menjadi JSON dengan status HTTP yang sesuai."""
    try:
        data = ambil()
    except services.ParameterTidakValid as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except services.DataBelumSiap as exc:
        return JsonResponse({"error": str(exc)}, status=503)
    except PyMongoError:
        return JsonResponse({"error": "MongoDB tidak dapat dijangkau"}, status=503)
    return JsonResponse(data, json_dumps_params={"ensure_ascii": False})


@require_GET
def api_daerah(request):
    """Daftar provinsi dan kabupaten/kota untuk pemilih "Daerahku"."""
    return _jawab_json(lambda: {"daerah": daerah.daftar_daerah(get_db())})


@require_GET
def api_ringkasan_daerah(request):
    """Parameter: `provinsi`, `kabupaten_kota` (opsional), `periode`, `pembanding` (opsional), `ambang`."""
    return _jawab_json(lambda: daerah.ringkasan_daerah(
        get_db(),
        provinsi=request.GET.get("provinsi", ""),
        kabupaten_kota=request.GET.get("kabupaten_kota", ""),
        periode=request.GET.get("periode", ""),
        pembanding=request.GET.get("pembanding", ""),
        ambang=services.baca_ambang(request.GET.get("ambang")),
    ))
