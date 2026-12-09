"""Загрузка направлений и уроков из content/ или content_dist/index.json."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import yaml
from django.conf import settings
from pydantic import ValidationError

from apps.contentlib.schemas import Direction, LessonFrontmatter, LessonKind, LessonStatus


@dataclass(frozen=True)
class LessonEntry:
    slug: str
    direction: str
    module: str
    title: str
    summary: str
    order: int
    level: str
    kind: str
    est_minutes: int
    status: str

    @property
    def key(self) -> str:
        return f"{self.direction}/{self.slug}"


@dataclass
class DirectionView:
    slug: str
    title: str
    tagline: str
    description: str
    icon: str
    accent: str
    order: int
    modules: list[dict]
    audience: str | None
    prerequisites_note: str | None
    lessons: list[LessonEntry] = field(default_factory=list)

    @property
    def published_lessons(self) -> list[LessonEntry]:
        return [lesson for lesson in self.lessons if lesson.status == LessonStatus.PUBLISHED.value]

    @property
    def lesson_count(self) -> int:
        return len(self.published_lessons)

    @property
    def levels(self) -> list[str]:
        seen: dict[str, None] = {}
        for lesson in self.published_lessons:
            seen.setdefault(lesson.level, None)
        return sorted(seen.keys())

    def lessons_for_module(self, module_slug: str) -> list[LessonEntry]:
        items = [lesson for lesson in self.published_lessons if lesson.module == module_slug]
        return sorted(items, key=lambda item: item.order)

    def numbered_module_sections(self) -> list[dict]:
        """Модули с уроками и сквозной нумерацией 1..N по порядку модулей."""
        sequence = 0
        sections: list[dict] = []
        for module in self.modules:
            entries: list[dict] = []
            for lesson in self.lessons_for_module(module["slug"]):
                sequence += 1
                entries.append({"sequence": sequence, "lesson": lesson})
            sections.append({"module": module, "lessons": entries})
        return sections


def _normalize_description(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


def _source_root() -> Path:
    return Path(settings.CONTENT_SOURCE_PATH)


def _dist_index_path() -> Path:
    return Path(settings.CONTENT_DIST_PATH) / "index.json"


def _has_source_directions(root: Path) -> bool:
    if not root.is_dir():
        return False
    for path in root.iterdir():
        if path.is_dir() and not path.name.startswith("_") and (path / "_direction.yml").is_file():
            return True
    return False


def _parse_lesson_file(path: Path) -> LessonEntry | None:
    content = path.read_text(encoding="utf-8")
    if not content.startswith("---"):
        return None
    parts = content.split("---", 2)
    if len(parts) < 3:
        return None
    try:
        data = LessonFrontmatter(**yaml.safe_load(parts[1]))
    except ValidationError:
        return None
    return _lesson_from_frontmatter(data)


def _lesson_from_frontmatter(data: LessonFrontmatter) -> LessonEntry:
    return LessonEntry(
        slug=data.slug,
        direction=data.direction,
        module=data.module,
        title=data.title,
        summary=data.summary,
        order=data.order,
        level=data.level.value,
        kind=data.kind.value,
        est_minutes=data.est_minutes,
        status=data.status.value,
    )


def _lesson_from_index_row(row: dict) -> LessonEntry:
    return LessonEntry(
        slug=row["slug"],
        direction=row["direction"],
        module=row["module"],
        title=row["title"],
        summary=row["summary"],
        order=int(row["order"]),
        level=str(row["level"]),
        kind=str(row.get("kind", LessonKind.LESSON.value)),
        est_minutes=int(row["est_minutes"]),
        status=str(row.get("status", LessonStatus.PUBLISHED.value)),
    )


def _direction_view_from_model(model: Direction, lessons: list[LessonEntry]) -> DirectionView:
    modules = sorted([module.model_dump() for module in model.modules], key=lambda item: item["order"])
    return DirectionView(
        slug=model.slug,
        title=model.title,
        tagline=model.tagline,
        description=_normalize_description(model.description),
        icon=model.icon,
        accent=model.accent,
        order=model.order,
        modules=modules,
        audience=model.audience,
        prerequisites_note=model.prerequisites_note,
        lessons=lessons,
    )


def _direction_view_from_index(direction_data: dict, lessons: list[LessonEntry]) -> DirectionView:
    modules = sorted(direction_data["modules"], key=lambda item: item["order"])
    return DirectionView(
        slug=direction_data["slug"],
        title=direction_data["title"],
        tagline=direction_data["tagline"],
        description=_normalize_description(direction_data["description"]),
        icon=direction_data["icon"],
        accent=direction_data["accent"],
        order=int(direction_data["order"]),
        modules=modules,
        audience=direction_data.get("audience"),
        prerequisites_note=direction_data.get("prerequisites_note"),
        lessons=lessons,
    )


def _load_direction_from_path(direction_path: Path) -> DirectionView | None:
    direction_file = direction_path / "_direction.yml"
    if not direction_file.is_file():
        return None
    try:
        raw = yaml.safe_load(direction_file.read_text(encoding="utf-8"))
        model = Direction(**raw)
    except (ValidationError, yaml.YAMLError):
        return None

    lessons: list[LessonEntry] = []
    lessons_path = direction_path / "lessons"
    if lessons_path.is_dir():
        for lesson_file in sorted(lessons_path.glob("*.md")):
            lesson = _parse_lesson_file(lesson_file)
            if lesson and lesson.direction == model.slug:
                lessons.append(lesson)
    return _direction_view_from_model(model, lessons)


def _load_from_source(root: Path) -> tuple[DirectionView, ...]:
    directions: list[DirectionView] = []
    for path in sorted(root.iterdir()):
        if not path.is_dir() or path.name.startswith("_") or path.name == "assets":
            continue
        direction = _load_direction_from_path(path)
        if direction is not None:
            directions.append(direction)
    return tuple(sorted(directions, key=lambda item: item.order))


def _load_from_dist_index() -> tuple[DirectionView, ...]:
    index_path = _dist_index_path()
    if not index_path.is_file():
        return ()

    data = json.loads(index_path.read_text(encoding="utf-8"))
    lessons_by_direction: dict[str, list[LessonEntry]] = {}
    for row in data.get("lessons", []):
        lesson = _lesson_from_index_row(row)
        lessons_by_direction.setdefault(lesson.direction, []).append(lesson)

    directions: list[DirectionView] = []
    for direction_data in data.get("directions", []):
        slug = direction_data["slug"]
        lessons = lessons_by_direction.get(slug, [])
        directions.append(_direction_view_from_index(direction_data, lessons))
    return tuple(sorted(directions, key=lambda item: item.order))


@lru_cache(maxsize=1)
def load_all_directions() -> tuple[DirectionView, ...]:
    source_root = _source_root()
    if _has_source_directions(source_root):
        return _load_from_source(source_root)
    return _load_from_dist_index()


def get_direction(slug: str) -> DirectionView | None:
    for direction in load_all_directions():
        if direction.slug == slug:
            return direction
    return None


def get_lesson(direction_slug: str, lesson_slug: str) -> LessonEntry | None:
    direction = get_direction(direction_slug)
    if direction is None:
        return None
    for lesson in direction.lessons:
        if lesson.slug == lesson_slug and lesson.status == LessonStatus.PUBLISHED.value:
            return lesson
    return None


def clear_content_cache() -> None:
    load_all_directions.cache_clear()