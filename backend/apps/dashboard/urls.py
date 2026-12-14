from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.home, name="home"),
    path("api/ringkasan", views.api_ringkasan, name="api_ringkasan"),
    path("api/ringkasan/wilayah", views.api_ringkasan_wilayah, name="api_ringkasan_wilayah"),
    path("api/daerah", views.api_daerah, name="api_daerah"),
    path("api/daerah/ringkasan", views.api_ringkasan_daerah, name="api_ringkasan_daerah"),
]
