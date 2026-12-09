from django import template

from apps.core.directions import lesson_count_label

register = template.Library()


@register.filter
def lesson_badge_text(count: int) -> str:
    return lesson_count_label(int(count or 0))