"""Хелперы тестов: реальные уроки направления берутся из content/, без хардкода слагов и количества."""
from django.conf import settings

from apps.contentlib.loader import get_direction
from apps.progress.services import flat_ordered_lessons

ODOO_FUNCTIONAL = "odoo-functional"


def odoo_functional_lessons() -> list:
    direction = get_direction(ODOO_FUNCTIONAL)
    assert direction is not None
    lessons = flat_ordered_lessons(direction)
    assert len(lessons) >= 2, "в odoo-functional нужно минимум 2 опубликованных урока"
    return lessons


def first_lesson_slug() -> str:
    return odoo_functional_lessons()[0].slug


def second_lesson_slug() -> str:
    return odoo_functional_lessons()[1].slug


def first_lesson_title() -> str:
    return odoo_functional_lessons()[0].title


def source_published_lesson_count(direction_slug: str = ODOO_FUNCTIONAL) -> int:
    """Число опубликованных уроков по исходникам content/ (frontmatter status: published)."""
    lessons_dir = settings.CONTENT_SOURCE_PATH / direction_slug / "lessons"
    count = 0
    for path in lessons_dir.glob("*.md"):
        head = path.read_text(encoding="utf-8").split("---", 2)[1]
        if "status: draft" not in head:
            count += 1
    return count
