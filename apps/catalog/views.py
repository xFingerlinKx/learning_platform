from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import render

from apps.contentlib.loader import get_direction, get_lesson, load_all_directions


def _breadcrumbs(*items: tuple[str, str | None]) -> list[dict[str, str | None]]:
    return [{"label": label, "url": url} for label, url in items]


def directions_catalog(request: HttpRequest) -> HttpResponse:
    directions = load_all_directions()
    return render(
        request,
        "catalog/index.html",
        {
            "directions": directions,
            "meta_description": "Каталог направлений обучения: Odoo, backend, ИИ и другие треки с уроками и роадмапами.",
            "breadcrumb_trail": _breadcrumbs(("Главная", "/"), ("Направления", None)),
        },
    )


def direction_detail(request: HttpRequest, slug: str) -> HttpResponse:
    direction = get_direction(slug)
    if direction is None:
        raise Http404
    description = direction.description[:160].replace("\n", " ")
    module_sections = [
        {
            "module": module,
            "lessons": direction.lessons_for_module(module["slug"]),
        }
        for module in direction.modules
    ]
    return render(
        request,
        "catalog/direction_detail.html",
        {
            "direction": direction,
            "module_sections": module_sections,
            "meta_description": description,
            "breadcrumb_trail": _breadcrumbs(
                ("Главная", "/"),
                ("Направления", "/directions/"),
                (direction.title, None),
            ),
        },
    )


def lesson_placeholder(request: HttpRequest, direction_slug: str, lesson_slug: str) -> HttpResponse:
    """Заглушка до PR с полноценной страницей урока."""
    direction = get_direction(direction_slug)
    lesson = get_lesson(direction_slug, lesson_slug)
    if direction is None or lesson is None:
        raise Http404
    return render(
        request,
        "catalog/lesson_placeholder.html",
        {
            "direction": direction,
            "lesson": lesson,
            "meta_description": lesson.summary[:160],
        },
    )


def page_not_found(request: HttpRequest, exception: Exception | None = None) -> HttpResponse:
    return render(request, "errors/404.html", status=404)


def server_error(request: HttpRequest) -> HttpResponse:
    return render(request, "errors/500.html", status=500)