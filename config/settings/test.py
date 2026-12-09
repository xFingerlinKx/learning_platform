"""Settings for test environment."""
from pathlib import Path

from .base import *  # noqa: F403

DEBUG = True

SECRET_KEY = "test-secret-key-for-ci"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "test_learnsite",
        "USER": "postgres",
        "PASSWORD": "postgres",
        "HOST": "localhost",
        "PORT": "5432",
    }
}

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}

ALLOWED_HOSTS = ["*"]

# Keep django_vite in INSTALLED_APPS but point it to test fixtures
DJANGO_VITE_DEV_MODE = False
DJANGO_VITE_MANIFEST_PATH = str(Path(__file__).parent.parent.parent / "tests" / "fixtures" / "manifest.json")
DJANGO_VITE_ASSETS_PATH = str(Path(__file__).parent.parent.parent / "tests" / "fixtures")

# Disable manifest storage for tests (fixture files are not collected/post-processed)
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}
