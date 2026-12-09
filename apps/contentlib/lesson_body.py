"""Загрузка отрендеренного HTML урока из content_dist или исходника."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings

from apps.contentlib.markdown_renderer import TocEntry, render_lesson_markdown


@dataclass(frozen=True)
class LessonBody:
    html: str
    toc: tuple[TocEntry, ...]


_DIST_CACHE: dict[str, LessonBody] = {}


def _lesson_dist_stem(direction_slug: str, lesson_slug: str) -> str:
    return f"{direction_slug}_{lesson_slug}"


def _html_path(stem: str) -> Path:
    return Path(settings.CONTENT_DIST_PATH) / "lessons" / f"{stem}.html"


def _meta_path(stem: str) -> Path:
    return Path(settings.CONTENT_DIST_PATH) / "lessons" / f"{stem}.meta.json"


def _read_source_body(direction_slug: str, lesson_slug: str) -> str | None:
    lesson_path = Path(settings.CONTENT_SOURCE_PATH) / direction_slug / "lessons" / f"{lesson_slug}.md"
    if not lesson_path.is_file():
        return None
    content = lesson_path.read_text(encoding="utf-8")
    if not content.startswith("---"):
        return None
    parts = content.split("---", 2)
    if len(parts) < 3:
        return None
    return parts[2].strip()


def _load_from_dist(stem: str) -> LessonBody | None:
    if stem in _DIST_CACHE:
        return _DIST_CACHE[stem]

    html_path = _html_path(stem)
    if not html_path.is_file():
        return None

    toc: tuple[TocEntry, ...] = ()
    meta_path = _meta_path(stem)
    if meta_path.is_file():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        toc = tuple(TocEntry(**row) for row in meta.get("toc", []))

    body = LessonBody(html=html_path.read_text(encoding="utf-8"), toc=toc)
    _DIST_CACHE[stem] = body
    return body


def get_lesson_body(direction_slug: str, lesson_slug: str) -> LessonBody | None:
    stem = _lesson_dist_stem(direction_slug, lesson_slug)
    cached = _load_from_dist(stem)
    if cached is not None:
        return cached

    body_md = _read_source_body(direction_slug, lesson_slug)
    if body_md is None:
        return None
    rendered = render_lesson_markdown(body_md)
    return LessonBody(html=rendered.html, toc=rendered.toc)


def clear_lesson_body_cache() -> None:
    _DIST_CACHE.clear()