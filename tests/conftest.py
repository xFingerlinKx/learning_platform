"""Pytest configuration and fixtures."""
import pytest
from django.template import engines
from django.template.backends.django import DjangoTemplates


@pytest.fixture(autouse=True)
def mock_vite_asset(monkeypatch):
    """Mock django_vite templatetag to avoid manifest issues in tests."""
    def mock_vite_tag(*args, **kwargs):
        return ""
    
    try:
        from django_vite.templatetags import django_vite
        monkeypatch.setattr(django_vite, "vite_asset", mock_vite_tag)
    except ImportError:
        pass
