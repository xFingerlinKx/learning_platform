---
title: "Фикстура урока для тестов"
slug: fixture-lesson
direction: test-direction
module: basics
order: 1
level: basic
kind: lesson
est_minutes: 5
summary: "Тестовый урок для проверки рендера Markdown, врезок, подсветки кода и санитизации HTML."
outcomes:
  - "Проверить admonitions"
  - "Проверить code fence"
status: published
updated: 2026-12-09
---

## Введение

Текст урока <script>alert(1)</script> не должен попасть в HTML.

::: note
Заметка для читателя.
:::

## Пример кода

```python
print("odoo")
```

## Предупреждение

::: warning
Следите за правами доступа.
:::