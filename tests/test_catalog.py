"""Tests for directions catalog."""
import re

import pytest
from django.core.management import call_command

from apps.contentlib.content_index import require_minimum_directions
from apps.contentlib.loader import clear_content_cache, get_direction, get_lesson, load_all_directions
from tests.content_helpers import first_lesson_slug, first_lesson_title, source_published_lesson_count


@pytest.fixture(autouse=True)
def reset_content_cache():
    from apps.contentlib.lesson_body import clear_lesson_body_cache

    clear_content_cache()
    clear_lesson_body_cache()
    yield
    clear_content_cache()
    clear_lesson_body_cache()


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
    assert direction.lesson_count == source_published_lesson_count()
    response = client.get("/directions/odoo-functional/")
    assert response.status_code == 200
    assert first_lesson_slug().encode() in response.content


@pytest.mark.django_db
def test_direction_without_lessons_shows_empty_state(client, settings, tmp_path):
    """Пустое направление (без уроков) показывает заглушку, независимо от того, какие реальные направления уже наполнены."""
    direction_dir = tmp_path / "empty-demo"
    direction_dir.mkdir()
    (direction_dir / "_direction.yml").write_text(
        "slug: empty-demo\n"
        "title: Пустое направление\n"
        "tagline: Тестовое направление без уроков\n"
        "description: Направление без опубликованных уроков для проверки пустого состояния страницы.\n"
        "icon: server\n"
        "accent: indigo\n"
        "order: 999\n"
        "modules:\n"
        "  - slug: first\n"
        "    title: Первый модуль\n"
        "    summary: Модуль без уроков\n"
        "    order: 10\n",
        encoding="utf-8",
    )
    settings.CONTENT_SOURCE_PATH = tmp_path
    clear_content_cache()
    direction = get_direction("empty-demo")
    assert direction is not None
    assert direction.lesson_count == 0
    response = client.get("/directions/empty-demo/")
    assert response.status_code == 200
    assert "Уроки готовятся".encode() in response.content


@pytest.mark.django_db
def test_odoo_functional_lesson_sequential_numbers(client):
    response = client.get("/directions/odoo-functional/")
    assert response.status_code == 200
    html = response.content.decode()
    assert "lesson-row__index" in html
    indexes = [
        int(value)
        for value in re.findall(r'class="lesson-row__index">\s*(\d+)\s*<', html)
    ]
    assert indexes == list(range(1, source_published_lesson_count() + 1))


@pytest.mark.django_db
def test_loader_reads_five_directions_from_dist_without_source(settings, tmp_path):
    call_command("build_content")
    expected_lessons = source_published_lesson_count()
    count = require_minimum_directions(settings.CONTENT_DIST_PATH / "index.json", minimum=5)
    assert count == 5
    settings.CONTENT_SOURCE_PATH = tmp_path / "missing-content"
    clear_content_cache()
    directions = load_all_directions()
    assert len(directions) == 5
    odoo = get_direction("odoo-functional")
    assert odoo is not None
    assert odoo.lesson_count == expected_lessons
    assert get_lesson("odoo-functional", first_lesson_slug()) is not None


@pytest.mark.django_db
def test_catalog_prod_like_pages_use_content_dist(settings, tmp_path, client):
    call_command("build_content")
    settings.CONTENT_SOURCE_PATH = tmp_path / "no-content-in-bundle"
    clear_content_cache()
    from apps.contentlib.lesson_body import clear_lesson_body_cache

    clear_lesson_body_cache()
    assert len(load_all_directions()) == 5
    home = client.get("/")
    catalog = client.get("/directions/")
    direction = client.get("/directions/odoo-functional/")
    lesson = client.get(f"/directions/odoo-functional/lessons/{first_lesson_slug()}/")
    assert home.status_code == 200
    assert catalog.status_code == 200
    assert direction.status_code == 200
    assert lesson.status_code == 200
    assert b"lesson-prose" in lesson.content
    assert b"odoo-functional" in catalog.content
    assert first_lesson_title().encode() in direction.content


@pytest.mark.django_db
def test_legacy_napravleniya_redirects(client):
    response = client.get("/napravleniya/")
    assert response.status_code == 301
    assert response["Location"].endswith("/directions/")