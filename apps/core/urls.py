from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("napravleniya/", views.directions_index, name="directions-index"),
    path("napravleniya/<slug:slug>/", views.direction_coming_soon, name="direction-detail"),
    path("me/", views.progress_stub, name="progress-stub"),
    path("healthz", views.healthz, name="healthz"),
]
