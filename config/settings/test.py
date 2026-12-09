"""Settings for test environment."""
import copy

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

# Deep copy TEMPLATES and override base.html with simple version (without vite tags)
TEMPLATES = copy.deepcopy(TEMPLATES)  # noqa: F405
TEMPLATES[0]["APP_DIRS"] = False
TEMPLATES[0]["OPTIONS"]["loaders"] = [
    ("django.template.loaders.locmem.Loader", {
        "base.html": """<!DOCTYPE html>
<html><head><meta charset="UTF-8"><title>{% block title %}Test{% endblock %}</title></head>
<body><main>{% block content %}{% endblock %}</main></body></html>"""
    }),
    "django.template.loaders.filesystem.Loader",
    "django.template.loaders.app_directories.Loader",
]
