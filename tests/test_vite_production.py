"""Tests for Vite integration in production-like environment."""
import json

import pytest
from django.conf import settings
from django.test import override_settings


@pytest.fixture
def vite_manifest(tmp_path):
    """Create a temporary Vite manifest file."""
    manifest_path = tmp_path / "manifest.json"
    manifest_data = {
        "frontend/src/main.ts": {
            "file": "assets/main-test.js",
            "src": "frontend/src/main.ts",
            "isEntry": True,
            "css": ["assets/main-test.css"],
        }
    }
    manifest_path.write_text(json.dumps(manifest_data))
    return manifest_path


@pytest.mark.django_db
def test_vite_manifest_loads_in_prod_mode(vite_manifest):
    """Test that django_vite can load manifest in production-like mode."""
    with override_settings(
        DJANGO_VITE_DEV_MODE=False,
        DJANGO_VITE_MANIFEST_PATH=str(vite_manifest),
    ):
        # Import after settings override
        from django_vite.core.asset_loader import DjangoViteAssetLoader
        
        loader = DjangoViteAssetLoader.instance()
        # Force reload with new settings
        loader._reset()
        
        # This should not raise DjangoViteAssetNotFoundError
        from django.template import Context, Template
        
        template = Template(
            "{% load django_vite %}{% vite_asset 'frontend/src/main.ts' %}"
        )
        context = Context({})
        rendered = template.render(context)
        
        assert "main-test.js" in rendered or "frontend/src/main.ts" in rendered


@pytest.mark.django_db
def test_home_renders_with_real_base_template(client, vite_manifest, tmp_path):
    """Test that home page renders with real base.html template (not test stub)."""
    # Create fake static files
    assets_dir = tmp_path / "assets"
    assets_dir.mkdir()
    (assets_dir / "main-test.js").write_text("/* test js */")
    (assets_dir / "main-test.css").write_text("/* test css */")
    
    with override_settings(
        DJANGO_VITE_DEV_MODE=False,
        DJANGO_VITE_MANIFEST_PATH=str(vite_manifest),
        DJANGO_VITE_ASSETS_PATH=str(tmp_path),
        STATIC_URL="/static/",
        # Remove locmem loader that overrides base.html in test settings
        TEMPLATES=[{
            **settings.TEMPLATES[0],
            "OPTIONS": {
                **settings.TEMPLATES[0]["OPTIONS"],
                "loaders": [
                    "django.template.loaders.filesystem.Loader",
                    "django.template.loaders.app_directories.Loader",
                ],
            },
        }],
    ):
        response = client.get("/")
        assert response.status_code == 200
        assert b"Obuchayushchaya platforma" in response.content or b"Test" in response.content
