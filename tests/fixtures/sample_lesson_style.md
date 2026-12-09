---
title: "Демо типографики урока (только тесты)"
slug: style-preview
direction: test-direction
module: basics
order: 1
level: basic
kind: lesson
est_minutes: 8
summary: "Фикстура для проверки заголовков, списков, таблиц, кода и врезок — не публикуется в content/."
outcomes:
  - "Проверить иерархию заголовков"
  - "Проверить блоки кода"
status: published
updated: 2026-12-09
---

## Зачем это знать

Абзац с **жирным**, `inline code` и [ссылкой](https://example.com). Второй абзац с воздухом между строками.

::: note
Заметка: права на модель без record rules ничего не покажут пользователю.
:::

## Три уровня (маркированный список)

- Группы безопасности
- Права на модели
- Правила записей

## Пошаговый сценарий

1. Выдать read на модель
2. Добавить record rule с доменом
3. Проверить под тестовым пользователем

::: tip
Совет: сначала воспроизведите на копии базы, потом переносите в прод.
:::

## Таблица прав

| Модель | Read | Write |
|--------|------|-------|
| sale.order | ✓ | ✗ |
| res.partner | ✓ | ✓ |

## Пример Python

```python
def can_read(env, model_name):
    return env[model_name].check_access_rights("read", raise_exception=False)
```

## XML группы

```xml
<record id="group_sale_own" model="res.groups">
  <field name="name">Sales: own documents</field>
</record>
```

::: warning
Важно: не путайте скрытие поля в UI с запретом на уровне ORM.
:::

## Цитата

> Доступ в Odoo — это пересечение групп, прав на модели и правил записей.