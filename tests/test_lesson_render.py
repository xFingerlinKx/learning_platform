"""Тесты рендера уроков и страницы урока."""
from pathlib import Path

import pytest
from django.core.management import call_command

from apps.contentlib.lesson_body import clear_lesson_body_cache, get_lesson_body
from apps.contentlib.loader import clear_content_cache
from apps.contentlib.markdown_renderer import render_lesson_markdown
from tests.content_helpers import first_lesson_slug, first_lesson_title, second_lesson_slug

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "sample_lesson.md"


def _fixture_body() -> str:
    content = FIXTURE_PATH.read_text(encoding="utf-8")
    return content.split("---", 2)[2].strip()


def test_render_preserves_semantic_tags_after_sanitize():
    body = (Path(__file__).parent / "fixtures" / "sample_lesson_style.md").read_text(encoding="utf-8").split("---", 2)[2]
    result = render_lesson_markdown(body.strip())
    lowered = result.html.lower()
    assert "<h2 id=" in lowered
    assert "<ul>" in lowered or "<ol>" in lowered
    assert "code-block" in lowered
    assert "admonition-note" in lowered
    assert "admonition-warning" in lowered
    assert "<script>" not in lowered
    assert "highlight" in lowered or "<pre" in lowered
    assert "## " not in result.html
    assert ":::" not in result.html
    assert "<h2" in lowered and "три уровня" in lowered


def test_admonition_then_heading_without_blank_line():
    md = "::: note\nТекст **жирный**\n:::\n## Сразу после\n\nАбзац."
    result = render_lesson_markdown(md)
    assert "## " not in result.html
    assert "Сразу после" in result.html
    assert "<h2" in result.html.lower()
    assert "<strong>" in result.html or "жирный" in result.html


def test_render_highlight_admonitions_and_sanitize():
    result = render_lesson_markdown(_fixture_body())
    assert "admonition-note" in result.html
    assert "admonition-warning" in result.html
    assert "code-block" in result.html
    assert "print" in result.html
    assert "<script>" not in result.html.lower()
    assert len(result.toc) >= 2


@pytest.mark.django_db
def test_typography_preview_debug_only(client):
    from django.test import override_settings

    with override_settings(DEBUG=True):
        response = client.get("/debug/lesson-typography-preview/")
        assert response.status_code == 200
        assert b"lesson-prose" in response.content
        assert b"code-block" in response.content
    with override_settings(DEBUG=False):
        assert client.get("/debug/lesson-typography-preview/").status_code == 404


@pytest.fixture(autouse=True)
def reset_lesson_caches():
    clear_content_cache()
    clear_lesson_body_cache()
    yield
    clear_content_cache()
    clear_lesson_body_cache()


@pytest.mark.django_db
def test_lesson_neighbors_and_catalog(client):
    call_command("build_content")
    clear_lesson_body_cache()
    first = client.get(f"/directions/odoo-functional/lessons/{first_lesson_slug()}/")
    assert first.status_code == 200
    assert b"lesson-prose" in first.content
    assert first_lesson_title().encode() in first.content
    second_slug = second_lesson_slug()
    second = client.get(f"/directions/odoo-functional/lessons/{second_slug}/")
    assert second.status_code == 200
    assert "Предыдущий".encode() in second.content
    assert first.status_code == 200
    again = client.get(f"/directions/odoo-functional/lessons/{first_lesson_slug()}/")
    assert "Следующий".encode() in again.content


@pytest.mark.django_db
def test_lesson_page_prod_like_without_source(settings, tmp_path, client):
    call_command("build_content")
    settings.CONTENT_SOURCE_PATH = tmp_path / "missing"
    clear_content_cache()
    clear_lesson_body_cache()
    response = client.get(f"/directions/odoo-functional/lessons/{first_lesson_slug()}/")
    assert response.status_code == 200
    body = get_lesson_body("odoo-functional", first_lesson_slug())
    assert body is not None
    assert body.html