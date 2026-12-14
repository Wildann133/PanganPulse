from django.urls import path

from . import views

app_name = "cek_harga"

urlpatterns = [
    path("cek-harga/", views.index, name="index"),
    path("cek-harga/umpan-balik", views.umpan_balik, name="umpan_balik"),
    path("peringatan/", views.halaman_peringatan, name="peringatan"),
    path("api/cek-harga", views.api_cek_harga, name="api_cek_harga"),
]
