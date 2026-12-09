"""Тесты прогресса по урокам."""
import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.contentlib.loader import load_all_directions
from apps.progress.models import LessonProgress
from apps.progress.services import direction_progress_for, load_completed_by_direction, toggle_lesson_progress
from tests.content_helpers import first_lesson_slug, source_published_lesson_count

User = get_user_model()


@pytest.fixture
def user(db):
    return User.objects.create_user(email="learner@example.com", password="very-strong-pass")


@pytest.mark.django_db
def test_toggle_progress_idempotent_htmx_and_form(user):
    call_command("build_content")
    client = Client()
    client.force_login(user)
    url = reverse(
        "catalog:lesson-progress-toggle",
        kwargs={"direction_slug": "odoo-functional", "lesson_slug": first_lesson_slug()},
    )
    first = client.post(url, HTTP_HX_REQUEST="true")
    assert first.status_code == 200
    assert LessonProgress.objects.filter(user=user).count() == 1
    assert "Урок пройден".encode() in first.content
    second = client.post(url, HTTP_HX_REQUEST="true")
    assert second.status_code == 200
    assert LessonProgress.objects.filter(user=user).count() == 0
    third = client.post(url)
    assert third.status_code == 302
    assert LessonProgress.objects.filter(user=user).count() == 1


@pytest.mark.django_db
def test_anonymous_progress_post_redirects(client):
    url = reverse(
        "catalog:lesson-progress-toggle",
        kwargs={"direction_slug": "odoo-functional", "lesson_slug": first_lesson_slug()},
    )
    response = client.post(url)
    assert response.status_code == 302
    assert "/accounts/login/" in response.url


@pytest.mark.django_db
def test_anonymous_progress_post_htmx_401(client):
    url = reverse(
        "catalog:lesson-progress-toggle",
        kwargs={"direction_slug": "odoo-functional", "lesson_slug": first_lesson_slug()},
    )
    response = client.post(url, HTTP_HX_REQUEST="true")
    assert response.status_code == 401
    assert response["HX-Redirect"]


@pytest.mark.django_db
def test_deleted_lesson_not_counted_in_progress(user):
    LessonProgress.objects.create(user=user, direction_slug="odoo-functional", lesson_slug="ghost-lesson")
    direction = load_all_directions()[0]
    for d in load_all_directions():
        if d.slug == "odoo-functional":
            direction = d
            break
    stats = direction_progress_for(direction, load_completed_by_direction(user))
    assert stats is not None
    assert stats.total == source_published_lesson_count()
    assert stats.completed == 0


@pytest.mark.django_db
def test_catalog_progress_query_budget(user, client):
    call_command("build_content")
    client.force_login(user)
    toggle_lesson_progress(user, "odoo-functional", first_lesson_slug())
    with CaptureQueriesContext(connection) as ctx:
        response = client.get("/directions/")
    assert response.status_code == 200
    progress_queries = [q for q in ctx.captured_queries if "progress_lessonprogress" in q["sql"].lower()]
    assert len(progress_queries) == 1
    assert f"из {source_published_lesson_count()}".encode() in response.content


@pytest.mark.django_db
def test_direction_page_shows_continue(user, client):
    call_command("build_content")
    client.force_login(user)
    toggle_lesson_progress(user, "odoo-functional", first_lesson_slug())
    response = client.get("/directions/odoo-functional/")
    assert response.status_code == 200
    assert f"1 из {source_published_lesson_count()}".encode() in response.content
    assert "Продолжить обучение".encode() in response.content