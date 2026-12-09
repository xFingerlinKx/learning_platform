"""Tests for allauth configuration."""
import pytest


@pytest.mark.django_db
def test_signup_page_renders(client):
    """Signup page should render without KeyError on username field."""
    response = client.get("/accounts/signup/")
    assert response.status_code == 200
    assert b"Sign Up" in response.content or b"signup" in response.content.lower()


@pytest.mark.django_db
def test_login_page_renders(client):
    """Login page should render successfully."""
    response = client.get("/accounts/login/")
    assert response.status_code == 200
    assert b"Sign In" in response.content or b"login" in response.content.lower()
