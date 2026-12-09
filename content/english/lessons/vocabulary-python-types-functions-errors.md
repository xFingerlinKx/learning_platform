---
title: 'Лексика: Python — типы, функции, ошибки'
slug: vocabulary-python-types-functions-errors
direction: english
module: week-3
order: 30
level: intermediate
kind: lesson
est_minutes: 30
summary: 'Лексика IT и работы: Python — типы, функции, ошибки. Слова и фразы с примерами, коллокации, упражнения с ключами и письменное задание.'
outcomes:
- Типы данных
- Ошибки и исключения
- Предлоги и «правильные» глаголы
- Как читать код вслух
prerequisites: []
tags:
- english
- vocabulary
- b1-b2
applies_to: []
sources: []
lang: ru
status: published
updated: 2026-12-09
---

Тема: **Python — типы, функции, ошибки**. Разработчик каждый день пишет это кодом, но по-английски об этом говорят немного иначе, чем по-русски: в Python исключение не «бросают», а *raise*, функцию не «используют», а *call*, аргумент не «дают», а *pass to*. Это ровно те слова, которые встретятся при чтении документации, на code review и на техническом собеседовании. И раз в этом уроке важны артикли, в каждом примере смотри на *a / an / the*: *an integer*, *a string*, *the function returns*…. Время: 25–30 минут.

::: note
**План урока**. 1) типы данных (4 слова), 2) функции (7 слов), 3) ошибки и исключения (4 слова), 4) предлоги и «правильные» глаголы, 5) как читать код вслух, 6) упражнения A–C, 7) 15 своих предложений.
:::

## Часть 1. Типы данных

| # | Слово | Значение и заметки | Пример |
| --- | --- | --- | --- |
| 1 | **data type** / **type** | тип данных. Спрашивают *What type is*…? или *What's the type of*…? | *What's **the type** of the `amount_total` field? — It's a Monetary field*. |
| 2 | **integer · float · string · boolean** | целое, дробное, строка, логическое. Произношение: **integer** \[ˈɪntɪdʒə\] (не «интеГер»), **boolean** \[ˈbuːliən\]. В речи часто *an int, a bool, a str*. | *The function expects **an integer**, but you passed **a string***. |
| 3 | **mutable / immutable** | изменяемый / неизменяемый | *Lists are **mutable**, tuples are **immutable**, so never use a list as a default value*. |
| 4 | **convert X to (into) Y** | преобразовать. Синонимы: *cast* (чаще в других языках), *parse* (из строки) | *We need to **convert** the date string **to** a `datetime` object first*. |

::: tip
**Артикли с типами**. Тип как категория вообще — без артикля или во мн. числе: *Strings are immutable in Python*. Одно значение этого типа — с a/an по звуку: ***an** integer, **an** empty list, **a** float, **a** boolean, **a** dict*. **None** — имя, без артикля: *The method returns None*. ❌ *returns a None*. Бонус: **empty** — пустой: *an empty string, an empty recordset*.
:::

## Часть 2. Функции

| # | Слово | Значение и заметки | Пример |
| --- | --- | --- | --- |
| 5 | **call a function** | вызвать функцию. Не *use*, не *start*. Существительное: *a function call*. Формальный синоним: *invoke*. | *This method is **called** from the cron job every night*. |
| 6 | **pass an argument to** | передать аргумент. **Parameter** — имя в `def`, **argument** — значение при вызове. | *You need to **pass** the partner ID **to** the method as **the** second argument*. |
| 7 | **return** / **return value** | возвращать / возвращаемое значение | *The function **returns** a recordset, not a list. Check **the return value** before you use it*. |
| 8 | **default value** / **default to** | значение по умолчанию / «по умолчанию равно» | *The `limit` parameter **defaults to** 80. Its **default value** is 80*. |
| 9 | **keyword argument** | именованный аргумент (`kwargs`). Противоположность: *positional argument*. | *Pass `context` as **a keyword argument**, it's easier to read*. |
| 10 | **type hint** / **type annotation** | аннотация типа | *I've added **type hints** to the helper functions, so the IDE catches more bugs*. |
| 11 | **decorator** / **decorate** | декоратор / пометить декоратором | *The method is **decorated with** `@api.depends`, so it's recomputed when the lines change*. |

## Часть 3. Ошибки и исключения

| # | Слово | Значение и заметки | Пример |
| --- | --- | --- | --- |
| 12 | **raise an exception** | выбросить исключение. В Python говорят **raise**; *throw* — это Java/JS, его поймут, но в Python-доках его нет. | *The method **raises** a `UserError` if the order has no lines*. |
| 13 | **catch / handle an exception** | поймать / обработать исключение (`try/except`). *Unhandled exception* — необработанное. | *We **catch** the `ConnectionError` and retry three times. The error **is handled** in the except block*. |
| 14 | **traceback** (= stack trace) | трейсбек, стек вызовов. Исчисляемое: *a traceback, the full traceback*. | *Could you send me **the full traceback**? It **points to** line 42 in `models/sale.py`*. |
| 15 | **deprecated** / **deprecation warning** | устаревший (ещё работает, но скоро удалят) | *`name_get` is **deprecated in** Odoo 17, use `_compute_display_name` instead*. |

Полезные глаголы для ошибок: an error **occurs** (происходит), **is raised** (выбрасывается), the test **fails** (падает), the server **crashes** (падает целиком). ❌ *The error was happened*. ✅ *The error **happened / occurred***. — *happen* и *occur* не бывают в пассиве.

## Часть 4. Предлоги и «правильные» глаголы

| ❌ Русская калька | ✅ Как говорят | Комментарий |
| --- | --- | --- |
| give an argument in a function | **pass** an argument **to** a function | pass + to |
| throw an exception | **raise** an exception | в Python-контексте |
| use a function | **call** a function | «использовать» — когда выбираешь инструмент |
| convert in a string | convert **to / into** a string | направление → to |
| iterate the records | iterate **over** the records | over обязателен |
| a field with type Char | a field **of** type Char | of type |
| deprecated since the Odoo 17 | deprecated **in** Odoo 17 / **since** Odoo 17 | Odoo без артикля |
| depend from | depend **on** | ты уже знаешь, но ошибка частая |

## Часть 5. Как читать код вслух

На code review и на интервью код приходится пересказывать словами. Попробуй прочитать вслух:

```python
def compute_total(lines: list[float], tax: float = 0.2) -> float:
    if not lines:
        raise ValueError("No lines to sum")
    return sum(lines) * (1 + tax)
```

> «***The** function takes two parameters: **a** list of floats and **a** tax rate. **The** tax rate **defaults to** 0.2. Both parameters have **type hints**. If **the** list is empty, **the** function **raises a** `ValueError`. Otherwise it **returns a** float — **the** sum with tax*.»

Обрати внимание: **a ValueError** — \[v\] согласный, а **an exception**, **an error**, **an** `IndexError` — гласный звук.

## Упражнения

### A. Code review: вставь слово (10 пропусков)

Слова: *raises · passed · returns · defaults to · deprecated · traceback · immutable · handle · call · convert*

1. Don't \_\_\_ this method in a loop, it's very slow.
2. The function \_\_\_ None if the partner isn't found.
3. You \_\_\_ a string, but the method expects an integer.
4. `limit` \_\_\_ 80, so you don't need to set it.
5. This method \_\_\_ a `ValidationError` if the dates overlap.
6. Tuples are \_\_\_, so you can't change them after creation.
7. Please attach the full \_\_\_ to the ticket.
8. We need to \_\_\_ the value to a float before we round it.
9. `name_get` is \_\_\_ in Odoo 17, so we should replace it with `_compute_display_name`.
10. If the API is down, we \_\_\_ the exception and log a warning.

### B. Предлог или артикль (8 пропусков)

1. Pass the context \_\_\_ the method as a keyword argument.
2. We iterate \_\_\_ all the invoice lines.
3. It's a field \_\_\_ type Many2one.
4. This compute method depends \_\_\_ `order_line.price_unit`.
5. The method returns \_\_\_ empty recordset if nothing matches.
6. This method is called \_\_\_ the cron job.
7. \_\_\_ exception was raised in the `_onchange_partner` method.
8. The function returns \_\_\_ None. (поставь артикль или прочерк)

### C. Найди и исправь ошибку (8 предложений: лексика + типичные ошибки)

1. The method throws an exception when the user doesn't have an access.
2. I used the function with wrong argument.
3. The error was happened after I had deployed the changes yesterday.
4. It's one of the most common error in the Odoo.
5. The function returns a None.
6. I would to add type hints to all helpers.
7. You need to convert the string in an integer.
8. We have catched the exception in the except block last week.

## ✍️ Письменное задание: 15 своих предложений

Напиши **15 предложений, по одному на каждое слово** (1–15), о своей реальной работе: Odoo-модули, задачи, деплой, баги, code review. Требования:

- Хотя бы **3 предложения в Past Simple** (что было на прошлой неделе) и **2 в Present Perfect** (что ты сделал недавно, без даты). Past Perfect только если одно прошлое раньше другого.
- В каждом предложении проверь артикли: исчисляемое в ед. числе не стоит голым; *an* перед гласным звуком (an integer, an exception, an API call); *Odoo, Python* — без артикля; *None* — без артикля.
- Используй хотя бы 3 предлога из Части 4 (pass to, iterate over, convert to, depend on, of type, deprecated in).
- Бонус: перескажи словами (3–4 предложения) любой свой метод из текущей задачи, как в Части 5.

Упражнения A–C проверь сам по ключу ниже.

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A**.

1. call
2. returns
3. passed
4. defaults to
5. raises
6. immutable
7. traceback
8. convert
9. deprecated
10. handle

**B**.

1. to
2. over
3. of
4. on
5. an (empty — гласный звук)
6. from (или by — «вызывается крон-задачей»)
7. An (exception — гласный звук; впервые)
8. — (None без артикля)

**C**.

1. The method **raises** an exception when the user doesn't have **access**. (access — неисчисляемое)
2. I **called** the function with **a wrong argument** / **the wrong argument**.
3. The error **happened** after I **deployed** the changes yesterday. (happen не бывает в пассиве; Past Perfect здесь не нужен — последовательность ясна из after)
4. It's one of the most common **errors** in **Odoo**. (one of + мн. число; Odoo без артикля)
5. The function returns **None**.
6. I **would like to** add type hints to all helpers.
7. You need to convert the string **to (into)** an integer.
8. We **caught** the exception in the except block last week. (catch — caught — caught; last week → Past Simple, не Present Perfect)

</details>
