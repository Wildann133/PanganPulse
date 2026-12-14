from django.shortcuts import render


def index(request):
    """Halaman Peta Klaster Harga. Datanya statis (static/regional_clustering/monthly.json)."""
    return render(request, "regional_clustering/index.html", {"current": "regional_clustering"})
