"""Tests for health check endpoints."""
import pytest
from django.test import Client


@pytest.fixture
def client():
    return Client()


@pytest.mark.django_db
def test_healthz_returns_ok(client):
    """Health check should return 200 OK."""
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.django_db
def test_home_loads(client):
    """Home page should load successfully."""
    response = client.get("/")
    assert response.status_code == 200
    assert "Направления обучения" in response.content.decode()
