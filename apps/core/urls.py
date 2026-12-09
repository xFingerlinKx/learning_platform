from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("napravleniya/", views.legacy_directions_index, name="legacy-directions-index"),
    path("napravleniya/<slug:slug>/", views.legacy_direction_detail, name="legacy-direction-detail"),
    path("me/", views.progress_stub, name="progress-stub"),
    path("healthz", views.healthz, name="healthz"),
]