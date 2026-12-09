"""Вспомогательные подписи для направлений (данные — в content/)."""


def lesson_count_label(count: int) -> str:
    if count <= 0:
        return "Скоро"
    if count % 10 == 1 and count % 100 != 11:
        return f"{count} урок"
    if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
        return f"{count} урока"
    return f"{count} уроков"