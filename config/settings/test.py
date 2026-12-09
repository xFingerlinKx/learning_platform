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

DJANGO_VITE_DEV_MODE = False
DJANGO_VITE_ASSETS_PATH = BASE_DIR / "static_dist"  # noqa: F405
