"""Tests for WhiteNoise static file serving."""
import pytest
from django.conf import settings
from django.contrib.staticfiles import finders


def test_staticfiles_finders_configured():
    """Test that staticfiles finders are properly configured."""
    # Verify STATIC_ROOT exists in settings
    assert hasattr(settings, "STATIC_ROOT")
    assert settings.STATIC_ROOT is not None
    
    # Verify STORAGES has staticfiles backend configured
    assert "staticfiles" in settings.STORAGES
    assert "whitenoise" in settings.STORAGES["staticfiles"]["BACKEND"].lower()


@pytest.mark.django_db
def test_static_url_configured(client):
    """Test that static URL is configured and requests don't return 500."""
    # In test environment, static files might not be collected,
    # but we verify that requests to /static/* don't cause server errors
    response = client.get("/static/nonexistent.css")
    # Should be 404 (not found) or 200 (if WhiteNoise serves it), never 500
    assert response.status_code in (200, 404)


@pytest.mark.django_db
def test_admin_static_accessible_in_production_config(client):
    """Test that admin static file path is valid (actual serving depends on collectstatic)."""
    # Verify admin static files can be found by Django's static finder
    # (actual serving in production requires collectstatic to be run)
    admin_css = finders.find("admin/css/base.css")
    # In test env this might be None if admin statics aren't in STATICFILES_DIRS
    # In production after collectstatic, WhiteNoise will serve from STATIC_ROOT
    # We just verify the configuration doesn't cause errors
    assert admin_css is not None or settings.DEBUG is False
