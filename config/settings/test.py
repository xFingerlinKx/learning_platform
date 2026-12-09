"""Settings for test environment."""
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

# Remove django_vite from INSTALLED_APPS for tests
_base_apps = list(INSTALLED_APPS)  # noqa: F405
INSTALLED_APPS = [app for app in _base_apps if app != "django_vite"]

# Use simple base template without vite tags
TEMPLATES[0]["DIRS"] = [BASE_DIR / "templates"]  # noqa: F405
