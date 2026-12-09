"""Агрегация прогресса по урокам из файлового контента."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from django.urls import reverse

from apps.contentlib.loader import DirectionView, get_direction
from apps.progress.models import LessonProgress

if TYPE_CHECKING:
    from collections.abc import Iterable

    from django.contrib.auth.models import AbstractBaseUser


@dataclass(frozen=True)
class DirectionProgress:
    completed: int
    total: int
    percent: int
    continue_url: str | None


def published_lesson_slugs(direction: DirectionView) -> set[str]:
    return {lesson.slug for lesson in direction.published_lessons}


def flat_ordered_lessons(direction: DirectionView) -> list:
    ordered: list = []
    for section in direction.numbered_module_sections():
        for item in section["lessons"]:
            ordered.append(item["lesson"])
    return ordered


def first_incomplete_lesson_url(direction: DirectionView, completed_slugs: set[str]) -> str | None:
    for lesson in flat_ordered_lessons(direction):
        if lesson.slug not in completed_slugs:
            return reverse(
                "catalog:lesson-detail",
                kwargs={"direction_slug": direction.slug, "lesson_slug": lesson.slug},
            )
    if direction.published_lessons:
        last = flat_ordered_lessons(direction)[-1]
        return reverse(
            "catalog:lesson-detail",
            kwargs={"direction_slug": direction.slug, "lesson_slug": last.slug},
        )
    return None


def load_completed_by_direction(user: AbstractBaseUser) -> dict[str, set[str]]:
    grouped: dict[str, set[str]] = {}
    for direction_slug, lesson_slug in LessonProgress.objects.filter(user=user).values_list(
        "direction_slug", "lesson_slug"
    ):
        grouped.setdefault(direction_slug, set()).add(lesson_slug)
    return grouped


def direction_progress_for(
    direction: DirectionView,
    completed_by_direction: dict[str, set[str]],
) -> DirectionProgress | None:
    total = direction.lesson_count
    if total == 0:
        return None
    valid = published_lesson_slugs(direction)
    done = len(valid & completed_by_direction.get(direction.slug, set()))
    percent = int(round(done / total * 100)) if total else 0
    continue_url = first_incomplete_lesson_url(direction, completed_by_direction.get(direction.slug, set()))
    return DirectionProgress(completed=done, total=total, percent=percent, continue_url=continue_url)


def progress_map_for_directions(
    user: AbstractBaseUser,
    directions: Iterable[DirectionView],
) -> dict[str, DirectionProgress]:
    if not user.is_authenticated:
        return {}
    completed_by_direction = load_completed_by_direction(user)
    result: dict[str, DirectionProgress] = {}
    for direction in directions:
        stats = direction_progress_for(direction, completed_by_direction)
        if stats is not None:
            result[direction.slug] = stats
    return result


def module_is_complete(module_slug: str, direction: DirectionView, completed_slugs: set[str]) -> bool:
    lessons = direction.lessons_for_module(module_slug)
    if not lessons:
        return False
    return all(lesson.slug in completed_slugs for lesson in lessons)


def lesson_neighbors(direction: DirectionView, lesson_slug: str) -> tuple[tuple[str, str] | None, tuple[str, str] | None]:
    ordered = flat_ordered_lessons(direction)
    slugs = [lesson.slug for lesson in ordered]
    if lesson_slug not in slugs:
        return None, None
    idx = slugs.index(lesson_slug)
    prev_pair = None
    next_pair = None
    if idx > 0:
        prev_lesson = ordered[idx - 1]
        prev_pair = (prev_lesson.slug, prev_lesson.title)
    if idx < len(ordered) - 1:
        next_lesson = ordered[idx + 1]
        next_pair = (next_lesson.slug, next_lesson.title)
    return prev_pair, next_pair


def toggle_lesson_progress(user, direction_slug: str, lesson_slug: str) -> bool:
    direction = get_direction(direction_slug)
    if direction is None:
        raise ValueError("direction not found")
    valid = published_lesson_slugs(direction)
    if lesson_slug not in valid:
        raise ValueError("lesson not found")
    existing = LessonProgress.objects.filter(
        user=user,
        direction_slug=direction_slug,
        lesson_slug=lesson_slug,
    ).first()
    if existing:
        existing.delete()
        return False
    LessonProgress.objects.create(
        user=user,
        direction_slug=direction_slug,
        lesson_slug=lesson_slug,
    )
    return True


def is_lesson_completed(completed_slugs: set[str], lesson_slug: str) -> bool:
    return lesson_slug in completed_slugs