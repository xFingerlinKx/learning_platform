"""Tests for directions catalog."""
import pytest

from apps.contentlib.loader import clear_content_cache, get_direction, load_all_directions


@pytest.fixture(autouse=True)
def reset_content_cache():
    clear_content_cache()
    yield
    clear_content_cache()


@pytest.mark.django_db
def test_home_and_catalog_direction_slugs_match(client):
    home = client.get("/")
    catalog = client.get("/directions/")
    assert home.status_code == 200
    assert catalog.status_code == 200
    directions = load_all_directions()
    slugs = {direction.slug for direction in directions}
    assert len(slugs) >= 5
    for slug in slugs:
        assert slug.encode() in home.content
        assert slug.encode() in catalog.content


@pytest.mark.django_db
def test_catalog_page_returns_200(client):
    response = client.get("/directions/")
    assert response.status_code == 200
    assert "Направления обучения".encode() in response.content


@pytest.mark.django_db
def test_all_existing_directions_return_200(client):
    for direction in load_all_directions():
        response = client.get(f"/directions/{direction.slug}/")
        assert response.status_code == 200, direction.slug


@pytest.mark.django_db
def test_unknown_direction_returns_404(client):
    response = client.get("/directions/no-such-direction-slug/")
    assert response.status_code == 404
    assert "Такой страницы нет".encode() in response.content


@pytest.mark.django_db
def test_odoo_functional_published_lesson_count(client):
    direction = get_direction("odoo-functional")
    assert direction is not None
    assert direction.lesson_count == 2
    response = client.get("/directions/odoo-functional/")
    assert response.status_code == 200
    assert b"access-rights" in response.content or "Права доступа".encode() in response.content


@pytest.mark.django_db
def test_backend_direction_empty_state(client):
    direction = get_direction("backend")
    assert direction is not None
    assert direction.lesson_count == 0
    response = client.get("/directions/backend/")
    assert response.status_code == 200
    assert "Уроки готовятся".encode() in response.content


@pytest.mark.django_db
def test_odoo_functional_lesson_sequential_numbers(client):
    response = client.get("/directions/odoo-functional/")
    assert response.status_code == 200
    html = response.content.decode()
    assert 'lesson-row__index">1<' in html
    assert 'lesson-row__index">2<' in html
    assert 'lesson-row__index">10<' not in html


@pytest.mark.django_db
def test_legacy_napravleniya_redirects(client):
    response = client.get("/napravleniya/")
    assert response.status_code == 301
    assert response["Location"].endswith("/directions/")