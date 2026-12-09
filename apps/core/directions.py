"""Метаданные направлений для главной (без каталога)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class DirectionCard:
    slug: str
    title: str
    description: str
    icon: str
    published: bool


HOME_DIRECTIONS: tuple[DirectionCard, ...] = (
    DirectionCard(
        slug="odoo-functional",
        title="Odoo: функциональные настройки",
        description="Настраиваем Odoo без программирования: права, Studio, отчёты и процессы.",
        icon="settings",
        published=True,
    ),
    DirectionCard(
        slug="odoo-technical",
        title="Odoo: разработка",
        description="Модули, ORM, XML, JS OWL и интеграции для технических консультантов.",
        icon="code",
        published=False,
    ),
    DirectionCard(
        slug="backend",
        title="Backend-разработка",
        description="Python, API, базы данных и архитектура сервисов.",
        icon="server",
        published=False,
    ),
    DirectionCard(
        slug="llm",
        title="LLM и ИИ-агенты",
        description="Промпты, RAG, инструменты и безопасное внедрение в продукт.",
        icon="sparkles",
        published=False,
    ),
    DirectionCard(
        slug="english",
        title="English for IT",
        description="Технический английский для созвонов, документации и собеседований.",
        icon="globe",
        published=False,
    ),
)