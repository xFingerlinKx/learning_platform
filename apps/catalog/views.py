from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from apps.contentlib.lesson_body import LessonBody, get_lesson_body
from apps.contentlib.loader import get_direction, get_lesson, load_all_directions
from apps.contentlib.markdown_renderer import render_lesson_markdown
from apps.core.templatetags.core_extras import lesson_level_label as _lesson_level_label
from apps.progress.services import (
    direction_progress_for,
    flat_ordered_lessons,
    is_lesson_completed,
    lesson_neighbors,
    load_completed_by_direction,
    module_is_complete,
    progress_map_for_directions,
    toggle_lesson_progress,
)


def _breadcrumbs(*items: tuple[str, str | None]) -> list[dict[str, str | None]]:
    return [{"label": label, "url": url} for label, url in items]


def _lesson_meta(direction, lesson, sequence: int | None):
    module_title = ""
    for module in direction.modules:
        if module["slug"] == lesson.module:
            module_title = module["title"]
            break
    return {
        "sequence": sequence,
        "module_title": module_title,
        "level_label": _lesson_level_label(lesson.level),
    }


def _lesson_sequence(direction, lesson_slug: str) -> int | None:
    for section in direction.numbered_module_sections():
        for item in section["lessons"]:
            if item["lesson"].slug == lesson_slug:
                return item["sequence"]
    return None


def directions_catalog(request: HttpRequest) -> HttpResponse:
    directions = load_all_directions()
    progress_map = progress_map_for_directions(request.user, directions)
    return render(
        request,
        "catalog/index.html",
        {
            "directions": directions,
            "progress_map": progress_map,
            "meta_description": "Каталог направлений обучения: Odoo, backend, ИИ и другие треки с уроками и роадмапами.",
            "breadcrumb_trail": _breadcrumbs(("Главная", "/"), ("Направления", None)),
        },
    )


def direction_detail(request: HttpRequest, slug: str) -> HttpResponse:
    direction = get_direction(slug)
    if direction is None:
        raise Http404
    description = direction.description[:160].replace("\n", " ")
    completed_by_direction = load_completed_by_direction(request.user) if request.user.is_authenticated else {}
    completed_slugs = completed_by_direction.get(slug, set())
    direction_progress = direction_progress_for(direction, completed_by_direction) if request.user.is_authenticated else None
    module_sections = direction.numbered_module_sections()
    completed_module_slugs = [
        section["module"]["slug"]
        for section in module_sections
        if module_is_complete(section["module"]["slug"], direction, completed_slugs)
    ]
    return render(
        request,
        "catalog/direction_detail.html",
        {
            "direction": direction,
            "module_sections": module_sections,
            "direction_progress": direction_progress,
            "completed_slugs": completed_slugs,
            "completed_module_slugs": completed_module_slugs,
            "meta_description": description,
            "breadcrumb_trail": _breadcrumbs(
                ("Главная", "/"),
                ("Направления", "/directions/"),
                (direction.title, None),
            ),
        },
    )


def lesson_detail(request: HttpRequest, direction_slug: str, lesson_slug: str) -> HttpResponse:
    direction = get_direction(direction_slug)
    lesson = get_lesson(direction_slug, lesson_slug)
    body = get_lesson_body(direction_slug, lesson_slug)
    if direction is None or lesson is None or body is None:
        raise Http404

    sequence = _lesson_sequence(direction, lesson_slug)
    prev_lesson, next_lesson = lesson_neighbors(direction, lesson_slug)
    completed_slugs = set()
    if request.user.is_authenticated:
        completed_slugs = load_completed_by_direction(request.user).get(direction_slug, set())
    is_completed = is_lesson_completed(completed_slugs, lesson_slug)
    direction_progress = None
    if request.user.is_authenticated:
        direction_progress = direction_progress_for(direction, load_completed_by_direction(request.user))

    lesson_url = reverse(
        "catalog:lesson-detail",
        kwargs={"direction_slug": direction_slug, "lesson_slug": lesson_slug},
    )

    return render(
        request,
        "catalog/lesson_detail.html",
        {
            "direction": direction,
            "lesson": lesson,
            "lesson_body": body.html,
            "lesson_toc": body.toc,
            "lesson_meta": _lesson_meta(direction, lesson, sequence),
            "prev_lesson": prev_lesson,
            "next_lesson": next_lesson,
            "is_completed": is_completed,
            "direction_progress": direction_progress,
            "lesson_url": lesson_url,
            "meta_description": lesson.summary[:160],
            "breadcrumb_trail": _breadcrumbs(
                ("Главная", "/"),
                ("Направления", "/directions/"),
                (direction.title, reverse("catalog:direction-detail", kwargs={"slug": direction.slug})),
                (lesson.title, None),
            ),
        },
    )


@require_POST
def lesson_progress_toggle(request: HttpRequest, direction_slug: str, lesson_slug: str) -> HttpResponse:
    lesson_url = reverse(
        "catalog:lesson-detail",
        kwargs={"direction_slug": direction_slug, "lesson_slug": lesson_slug},
    )
    if not request.user.is_authenticated:
        login_url = f"{reverse('account_login')}?next={lesson_url}"
        if request.htmx:
            response = HttpResponse(status=401)
            response["HX-Redirect"] = login_url
            return response
        return redirect(login_url)

    try:
        is_completed = toggle_lesson_progress(request.user, direction_slug, lesson_slug)
    except ValueError:
        raise Http404 from None

    direction = get_direction(direction_slug)
    if direction is None:
        raise Http404
    direction_progress = direction_progress_for(direction, load_completed_by_direction(request.user))

    lesson = get_lesson(direction_slug, lesson_slug)
    prev_lesson, next_lesson = lesson_neighbors(direction, lesson_slug)
    context = {
        "direction": direction,
        "lesson": lesson,
        "is_completed": is_completed,
        "direction_progress": direction_progress,
        "lesson_url": lesson_url,
        "next_lesson": next_lesson,
        "prev_lesson": prev_lesson,
    }

    if request.htmx:
        return render(request, "catalog/partials/lesson_progress_response.html", context)

    messages.success(request, "Прогресс сохранён." if is_completed else "Отметка прогресса снята.")
    return redirect(lesson_url)


_STYLE_FIXTURE = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "sample_lesson_style.md"


@require_GET
def lesson_typography_preview(request: HttpRequest) -> HttpResponse:
    """Превью типографики из tests/fixtures (только DEBUG)."""
    if not settings.DEBUG:
        raise Http404
    if not _STYLE_FIXTURE.is_file():
        raise Http404
    raw = _STYLE_FIXTURE.read_text(encoding="utf-8")
    body_md = raw.split("---", 2)[2].strip()
    rendered = render_lesson_markdown(body_md)
    body = LessonBody(html=rendered.html, toc=rendered.toc)
    direction = get_direction("odoo-functional")
    if direction is None:
        raise Http404
    ordered = flat_ordered_lessons(direction)
    if not ordered:
        raise Http404
    next_lesson = (ordered[1].slug, ordered[1].title) if len(ordered) > 1 else None
    return render(
        request,
        "catalog/lesson_detail.html",
        {
            "direction": direction,
            "lesson": ordered[0],
            "lesson_body": body.html,
            "lesson_toc": body.toc,
            "lesson_meta": {
                "sequence": 1,
                "module_title": "Демо типографики",
                "level_label": _lesson_level_label("basic"),
            },
            "prev_lesson": None,
            "next_lesson": next_lesson,
            "is_completed": False,
            "direction_progress": None,
            "lesson_url": reverse("catalog:lesson-typography-preview"),
            "meta_description": "Превью типографики урока",
            "breadcrumb_trail": _breadcrumbs(
                ("Главная", "/"),
                ("Превью типографики", None),
            ),
        },
    )


def page_not_found(request: HttpRequest, exception: Exception | None = None) -> HttpResponse:
    return render(request, "errors/404.html", status=404)


def server_error(request: HttpRequest) -> HttpResponse:
    return render(request, "errors/500.html", status=500)