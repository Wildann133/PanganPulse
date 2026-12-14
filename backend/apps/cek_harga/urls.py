from django.urls import path

from . import views

app_name = "cek_harga"

urlpatterns = [
    path("api/cek-harga", views.api_cek_harga, name="api_cek_harga"),
    path("api/peringatan", views.api_peringatan, name="api_peringatan"),
    path("cek-harga/umpan-balik", views.umpan_balik, name="umpan_balik"),
]
