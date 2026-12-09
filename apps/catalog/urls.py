from django.urls import path

from . import views

app_name = "catalog"

urlpatterns = [
    path("directions/", views.directions_catalog, name="directions-index"),
    path("directions/<slug:slug>/", views.direction_detail, name="direction-detail"),
    path(
        "directions/<slug:direction_slug>/lessons/<slug:lesson_slug>/",
        views.lesson_placeholder,
        name="lesson-detail",
    ),
]