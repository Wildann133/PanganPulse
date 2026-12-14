from django.urls import path

from . import views

app_name = "regional_clustering"

urlpatterns = [
    path("", views.index, name="index"),
]
