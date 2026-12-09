"""URL configuration."""
from django.contrib import admin
from django.urls import include, path

handler404 = "apps.catalog.views.page_not_found"
handler500 = "apps.catalog.views.server_error"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("allauth.urls")),
    path("", include("apps.catalog.urls")),
    path("", include("apps.core.urls")),
]
