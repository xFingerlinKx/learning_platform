from django.urls import path

from . import views

app_name = "catalog"

urlpatterns = [
    path(
        "debug/lesson-typography-preview/",
        views.lesson_typography_preview,
        name="lesson-typography-preview",
    ),
    path("directions/", views.directions_catalog, name="directions-index"),
    path("directions/<slug:slug>/", views.direction_detail, name="direction-detail"),
    path(
        "directions/<slug:direction_slug>/lessons/<slug:lesson_slug>/",
        views.lesson_detail,
        name="lesson-detail",
    ),
    path(
        "directions/<slug:direction_slug>/lessons/<slug:lesson_slug>/progress/",
        views.lesson_progress_toggle,
        name="lesson-progress-toggle",
    ),
]