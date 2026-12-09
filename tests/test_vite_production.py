"""Tests for Vite integration in production-like environment."""
import pytest


@pytest.mark.django_db
def test_vite_manifest_loads_in_prod_mode(client):
    """Test that django_vite can load manifest in production-like mode."""
    # Test settings already configure django_vite with fixtures/manifest.json
    # Just render a template that uses vite tags
    from django.template import Context, Template
    
    template = Template(
        "{% load django_vite %}{% vite_asset 'frontend/src/main.ts' %}"
    )
    context = Context({})
    rendered = template.render(context)
    
    # Should render without DjangoViteAssetNotFoundError
    assert "main-test.js" in rendered


@pytest.mark.django_db
def test_home_renders_with_real_base_template(client):
    """Test that home page renders with real base.html template."""
    # Test settings keep django_vite in INSTALLED_APPS with fixture manifest
    # This tests the actual base.html template with vite tags
    response = client.get("/")
    assert response.status_code == 200
    # Check for content from real base.html and home.html
    assert b"html" in response.content.lower()
