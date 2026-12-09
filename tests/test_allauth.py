"""Tests for allauth configuration and auth UI."""

import pytest

from apps.core.github_oauth import github_oauth_configured, socialaccount_providers_from_env
from config.settings import base as base_settings


@pytest.mark.django_db
def test_home_page_renders(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Направления обучения".encode() in response.content


@pytest.mark.django_db
def test_signup_page_renders(client):
    response = client.get("/accounts/signup/")
    assert response.status_code == 200
    assert "Создать аккаунт".encode() in response.content


@pytest.mark.django_db
def test_login_page_renders(client):
    response = client.get("/accounts/login/")
    assert response.status_code == 200
    assert "Вход в аккаунт".encode() in response.content


@pytest.mark.django_db
def test_login_page_without_github_button(client, monkeypatch):
    monkeypatch.delenv("GITHUB_OAUTH_CLIENT_ID", raising=False)
    monkeypatch.delenv("GITHUB_OAUTH_CLIENT_SECRET", raising=False)
    monkeypatch.delenv("GITHUB_CLIENT_ID", raising=False)
    monkeypatch.delenv("GITHUB_CLIENT_SECRET", raising=False)
    response = client.get("/accounts/login/")
    assert response.status_code == 200
    assert "Войти через GitHub".encode() not in response.content


@pytest.mark.django_db
def test_login_page_with_github_button(client, monkeypatch, settings):
    monkeypatch.setenv("GITHUB_OAUTH_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("GITHUB_OAUTH_CLIENT_SECRET", "test-client-secret")
    settings.SOCIALACCOUNT_PROVIDERS = {
        "github": {
            "APP": {"client_id": "test-client-id", "secret": "test-client-secret"},
            "SCOPE": ["user:email"],
        }
    }
    response = client.get("/accounts/login/")
    assert response.status_code == 200
    assert "Войти через GitHub".encode() in response.content


def test_github_provider_config_when_env_set(monkeypatch):
    monkeypatch.setenv("GITHUB_OAUTH_CLIENT_ID", "cid")
    monkeypatch.setenv("GITHUB_OAUTH_CLIENT_SECRET", "secret")
    providers = socialaccount_providers_from_env()
    assert providers["github"]["APP"]["client_id"] == "cid"
    assert providers["github"]["APP"]["secret"] == "secret"
    assert providers["github"]["SCOPE"] == ["user:email"]
    assert github_oauth_configured() is True


def test_github_provider_absent_without_env(monkeypatch):
    monkeypatch.delenv("GITHUB_OAUTH_CLIENT_ID", raising=False)
    monkeypatch.delenv("GITHUB_OAUTH_CLIENT_SECRET", raising=False)
    monkeypatch.delenv("GITHUB_CLIENT_ID", raising=False)
    monkeypatch.delenv("GITHUB_CLIENT_SECRET", raising=False)
    assert socialaccount_providers_from_env() == {}
    assert github_oauth_configured() is False


def test_socialaccount_login_on_get_is_false():
    assert base_settings.SOCIALACCOUNT_LOGIN_ON_GET is False


@pytest.mark.django_db
def test_progress_stub_page(client):
    response = client.get("/me/")
    assert response.status_code == 200
    assert "Мой прогресс".encode() in response.content