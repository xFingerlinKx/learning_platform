"""Метаданные направлений для главной (без каталога)."""

from dataclasses import dataclass
from pathlib import Path

CONTENT_ROOT = Path(__file__).resolve().parent.parent.parent / "content"


@dataclass(frozen=True)
class DirectionCard:
    slug: str
    title: str
    description: str
    icon: str
    lesson_count: int


def _count_lesson_files(slug: str) -> int:
    lessons_dir = CONTENT_ROOT / slug / "lessons"
    if not lessons_dir.is_dir():
        return 0
    return sum(1 for path in lessons_dir.glob("*.md") if path.is_file())


def with_lesson_counts(directions: tuple[DirectionCard, ...]) -> list[DirectionCard]:
    return [
        DirectionCard(
            slug=item.slug,
            title=item.title,
            description=item.description,
            icon=item.icon,
            lesson_count=_count_lesson_files(item.slug),
        )
        for item in directions
    ]


_HOME_DIRECTIONS_META: tuple[DirectionCard, ...] = (
    DirectionCard(
        slug="odoo-functional",
        title="Odoo: функциональные настройки",
        description="Настраиваем Odoo без программирования: права, Studio, отчёты и процессы.",
        icon="settings",
        lesson_count=0,
    ),
    DirectionCard(
        slug="odoo-technical",
        title="Odoo: разработка",
        description="Модули, ORM, XML, JS OWL и интеграции для технических консультантов.",
        icon="code",
        lesson_count=0,
    ),
    DirectionCard(
        slug="backend",
        title="Backend-разработка",
        description="Python, API, базы данных и архитектура сервисов.",
        icon="server",
        lesson_count=0,
    ),
    DirectionCard(
        slug="llm",
        title="LLM и ИИ-агенты",
        description="Промпты, RAG, инструменты и безопасное внедрение в продукт.",
        icon="sparkles",
        lesson_count=0,
    ),
    DirectionCard(
        slug="english",
        title="English for IT",
        description="Технический английский для созвонов, документации и собеседований.",
        icon="globe",
        lesson_count=0,
    ),
)

HOME_DIRECTIONS: list[DirectionCard] = with_lesson_counts(_HOME_DIRECTIONS_META)


def lesson_count_label(count: int) -> str:
    if count <= 0:
        return "Скоро"
    if count % 10 == 1 and count % 100 != 11:
        return f"{count} урок"
    if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
        return f"{count} урока"
    return f"{count} уроков"