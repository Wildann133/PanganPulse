from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET
from pymongo.errors import PyMongoError

from utils.mongo import get_db

from . import daerah, ringkasan, services


@require_GET
def home(request):
    """Beranda: Dashboard Overview. Datanya diambil browser dari /api/ringkasan."""
    return render(request, "dashboard/home.html")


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


@require_GET
def api_ringkasan(request):
    """JSON untuk Dashboard. Parameter (divalidasi): `periode`, `pembanding` (YYYY-MM), `ukuran`
    (rata_rata | median), `ambang` (5 | 10 | 15 | 20), `provinsi`, `kabupaten_kota`."""
    q = request.GET
    return _jawab_json(lambda: ringkasan.bangun(
        get_db(),
        periode=q.get("periode") or None,
        pembanding=q.get("pembanding") or None,
        ukuran=q.get("ukuran", "rata_rata"),
        ambang=q.get("ambang") or None,
        provinsi=q.get("provinsi", ""),
        kabupaten_kota=q.get("kabupaten_kota", ""),
    ))


@require_GET
def api_ringkasan_wilayah(request):
    """Wilayah yang harganya berubah. Parameter: `level`, `periode`, `pembanding`, `ambang`,
    `arah` (naik | turun | semua), `komoditas`, `provinsi`, `batas`."""
    q = request.GET
    return _jawab_json(lambda: ringkasan.wilayah_berubah(
        get_db(),
        level=q.get("level", "provinsi"),
        periode=q.get("periode") or None,
        pembanding=q.get("pembanding") or None,
        ambang=q.get("ambang") or None,
        arah=q.get("arah", "naik"),
        komoditas=q.get("komoditas", ""),
        provinsi=q.get("provinsi", ""),
        batas=q.get("batas", 8),
    ))
