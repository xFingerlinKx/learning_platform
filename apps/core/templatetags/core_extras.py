from django import template

from apps.core.directions import lesson_count_label

register = template.Library()

_LEVEL_LABELS = {
    "intro": "Вводный",
    "basic": "Базовый",
    "intermediate": "Средний",
    "advanced": "Продвинутый",
    "expert": "Эксперт",
}


@register.filter
def lesson_badge_text(count: int) -> str:
    return lesson_count_label(int(count or 0))


@register.filter
def lesson_level_label(level: str) -> str:
    return _LEVEL_LABELS.get(level, level)


@register.filter
def dict_get(mapping, key):
    if not mapping:
        return None
    return mapping.get(key)