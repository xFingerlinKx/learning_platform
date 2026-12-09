---
title: 'Лексика: документация Odoo — ORM и модели'
slug: vocabulary-odoo-docs-orm-and-models
direction: english
module: week-7
order: 30
level: intermediate
kind: lesson
est_minutes: 30
summary: 'Лексика IT и работы: документация Odoo — ORM и модели. Слова и фразы с примерами, коллокации, упражнения с ключами и письменное задание.'
outcomes:
- Как устроен ORM
- Поля и наследование
- Работа с данными
- Предлоги, которые ломают фразу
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

Тема — **язык документации Odoo: ORM и модели**. Это слова, которые разработчик каждый день видит в доках Odoo, в коде модулей, в тикетах и в чатах с коллегами, но, скорее всего, читает «по-русски в голове». Здесь учимся их **произносить, правильно сочетать и писать сам**: объяснить клиенту, почему поле не сохраняется, описать в тикете, что переопределил метод, или на собеседовании рассказать, как ORM строит запросы. Модальные глаголы здесь везде: документация Odoo почти целиком состоит из *must / should / can / may*.

Слова прошлых уроков (*computed field, depend on, trigger, by default, stored, constraint, deprecated, raise an exception, keyword argument, decorator*) встречаются в примерах, но новыми не считаются. Здесь 15 новых. Время: 25–30 минут (теория 12–15, упражнения A–D 10, задание E — 10 минут за компьютером).

::: note
**План урока**. 1) как устроен ORM (5 слов), 2) поля и наследование (5 слов), 3) работа с данными (5 слов), 4) предлоги, которые ломают фразу, 5) модальные в документации Odoo + как читать доки вслух, 6) упражнения A–D, 7) E — 15 своих предложений.
:::

## Часть 1. Как устроен ORM

| # | Слово | Значение и заметки | Пример |
| --- | --- | --- | --- |
| 1 | **an ORM** · **map** sth **to** sth | \[ˌəʊ ɑːr ˈem\] — object-relational mapping, прослойка между Python-классами и таблицами БД. Читается по буквам, первый звук гласный → **an** ORM. Про Odoo — *the ORM* (конкретный, «наш»). Глагол: *the ORM **maps** a model **to** a table* — предлог **to**, не *on*, не *with*. | *Odoo has **its own ORM**; it doesn't use SQLAlchemy. Each model **is mapped to** a PostgreSQL table*. |
| 2 | **a model** · **define / extend a model** | модель: класс + таблица + бизнес-логика. Глаголы: *define* (создать новую), *extend* (дополнить существующую), *register*. Техническое имя — *the technical name*: `sale.order`. Произношение: \[ˈmɒdl\], ударение на первый слог. | *I **defined a new model**, `fleet.trip`, and **extended** the `res.partner` model with two fields*. |
| 3 | **a schema** · **the database schema** | \[ˈskiːmə\] (не «схема» с \[ʃ\]!) — структура БД: таблицы, колонки, ключи, индексы. Мн. ч.: *schemas*. В Odoo при *-u module* ORM *updates the schema*. Spelling: **sch**ema. | *When you add a stored field, the ORM **updates the database schema** during the module upgrade*. |
| 4 | **a record** · **a recordset** | \[ˈrekɔːd\] (сущ., ударение на 1-й слог; глагол *to record* \[rɪˈkɔːd\] — на 2-й) — одна запись = одна строка таблицы. *a recordset* — упорядоченный набор записей одной модели (0, 1 или много). Методы ORM почти всегда **return a recordset**. | *`search()` **returns a recordset**, even if it finds only one **record** or none*. |
| 5 | **a query** · **run a query** · **query** the database | \[ˈkwɪəri\] — запрос к БД. Сущ.: *run / execute / optimize a query*, мн. ч. *queries* (y → ies). Глагол: *query the database* (без *to*, без *from*). Не путай с *request* — это HTTP-запрос или просьба. | *The ORM **generates** the SQL **query** for you. This report **runs 300 queries** — we should optimize it*. |

::: tip
**Артикли с ORM-словами**. ***an** ORM* (вообще какой-то), ***the** ORM* (Odoo, понятно какой); ***a** model* → ***the** model* (когда уже назвал); ***the** database* (БД твоего проекта — она одна, всем понятно). *PostgreSQL*, *Odoo*, *Python* — без артикля (имена). ✅ *Odoo uses **an** ORM. **The** ORM maps each model to **a** table in **the** database*.
:::

## Часть 2. Поля и наследование

| # | Слово | Значение и заметки | Пример |
| --- | --- | --- | --- |
| 6 | **an attribute** · **a field attribute** | \[ˈætrɪbjuːt\] — атрибут, параметр поля: `required`, `readonly`, `string`, `help`, `index`. Ударение на 1-й слог (глагол *to attribute* \[əˈtrɪbjuːt\] — «приписывать» — тебе пока не нужен). Spelling: a**tt**ribute. Артикль **an**. | *Set the `required` **attribute** to `True`. The `string` **attribute** defines the label in the form view*. |
| 7 | **a relational field** · **refer to** / **point to** | поле-связь: `Many2one`, `One2many`, `Many2many`. Читается: *many-to-one*, *one-to-many*, *many-to-many*. Глаголы: поле ***refers to** / **points to*** модель (предлог **to**), *be linked to*. Мн. ч. после *one of*: *one of the relational field**s***. | *`partner_id` is **a relational field**: it **points to** the `res.partner` model. One of the **fields** on this form **refers to** an archived company*. |
| 8 | **inherit from** · **inheritance** | \[ɪnˈherɪt\] · \[ɪnˈherɪtəns\] — наследовать / наследование. Предлог **from**: *inherit **from** a model* (❌ *inherit of*, ❌ *inherit to*). Без предлога тоже можно: *this model inherits `mail.thread`*. В доках Odoo три вида: *classical inheritance, extension, delegation*. Spelling: inherit**a**nce. | *Our model **inherits from** `mail.thread`, so it gets the chatter. Odoo supports three types of **inheritance***. |
| 9 | **override** a method · **call super()** | \[ˌəʊvəˈraɪd\] — переопределить метод. Неправильный глагол: **override – overrode – overridden** (одна d в overrode, две в overridden). Почти всегда с *call super()* — вызвать родительский метод. Не путай с *overwrite* — перезаписать файл / данные. | *I **overrode** `action_confirm()` to check the credit limit, and of course I **called super()***. |
| 10 | **enforce** a rule / a constraint | \[ɪnˈfɔːs\] — принудительно обеспечить соблюдение правила; «следить, чтобы правило нельзя было нарушить». *enforce a constraint / a rule / access rights / a policy*. Сущ. *enforcement*. Спокойнее, чем русское «заставить»: это про систему, а не про людей. | *The SQL constraint **enforces** a unique reference per company. Record rules **are enforced** by the ORM, not by the UI*. |

::: tip
**Ловушка: override vs overwrite vs overload**. *override* — переопределить метод в наследнике (ООП, Odoo); *overwrite* — перезаписать данные/файл (*the import overwrote the prices*); *overload* — перегрузка (в Python почти не встречается) или «перегрузить систему». ✅ *I **overrode** `write()`, and it accidentally **overwrote** the existing notes*.
:::

## Часть 3. Работа с данными

| # | Слово | Значение и заметки | Пример |
| --- | --- | --- | --- |
| 11 | **retrieve** · **fetch** records | \[rɪˈtriːv\] — получить, достать данные (формальное, из доков). *fetch* \[fetʃ\] — то же, чуть разговорнее; в Odoo это ещё и *prefetching*. Spelling: retr**ie**ve (i перед e). *retrieve sth **from** the database*. | *The ORM **retrieves** the values **from** the database only when you access the field. `read()` **fetches** several fields at once*. |
| 12 | **iterate over** · **loop through** | \[ˈɪtəreɪt\] — пройти циклом по набору. Предлог **over** (iterate) / **through** (loop). ❌ *iterate the records by*, ❌ *iterate on* (бывает, но звучит хуже). Сущ. *an iteration*. | *When you **iterate over** a recordset, each element is a singleton. Let's **loop through** the order lines and sum the taxes*. |
| 13 | **the cache** · **be cached** · **invalidate the cache** | \[kæʃ\] — как *cash*! (не «кэйч», не «каше»). Кэш значений полей в ORM. *be cached* — храниться в кэше; *invalidate / clear / flush* — сбросить, записать. Spelling: ca**che**. | *Field values **are cached** per environment. After a raw SQL update you must **invalidate the cache**, or users will see old data*. |
| 14 | **a singleton** · **ensure** | \[ˈsɪŋɡltən\] — recordset ровно из одной записи. Знаменитая ошибка: `ValueError: Expected singleton`. *ensure* \[ɪnˈʃʊə\] — гарантировать, убедиться: `ensure_one()` *ensures that the recordset is a singleton*. Не путай *ensure* и *insure* (страховать). | *The method crashed with "**Expected singleton**" because I called it on two records. Call `ensure_one()` to **ensure** there is exactly one*. |
| 15 | **bypass** the ORM / access rights | \[ˈbaɪpɑːs\] — обойти (механизм, проверку). *bypass the ORM* = писать raw SQL; *bypass access rights* — `sudo()`. Прошедшее: *bypassed*. Нейтрально-техническое, но в ревью звучит как предупреждение. | *Raw SQL **bypasses the ORM**: no access rights, no computed fields, no cache update. `sudo()` **bypasses** record rules*. |

::: tip
:::

## Часть 4. Предлоги, которые ломают фразу

| Правильно | Типичная калька | Как запомнить |
| --- | --- | --- |
| *map a model **to** a table* | ❌ *map on / with* | куда отображаем → **to** |
| *inherit **from** a model* | ❌ *inherit of* | «от кого» → **from** |
| *refer **to** / point **to** a model* | ❌ *refer on*, ❌ *point on* | «ссылается на» → **to** (не on!) |
| *iterate **over** records* · *loop **through*** | ❌ *iterate by* | «по» набору → **over / through** |
| *retrieve **from** the database* | ❌ *retrieve of* | откуда → **from** |
| *a field **on** a model / **on** a form* | ❌ *a field in the model* (так тоже говорят, но в доках Odoo — **on**) | поле «висит на» модели |
| *query the database* | ❌ *query to the database* | глагол без предлога |
| *depend **on*** (повтор недели 5) | ❌ *depend from* | **on**, всегда |

## Часть 5. Модальные в документации Odoo + как читать вслух

Вот отрывок в стиле официальной документации Odoo (ORM API). Прочитай вслух, обращая внимание на модальные и слова урока.

```text
Models are mapped to database tables by the ORM. Each model must have a
unique technical name. When you extend an existing model, you should
inherit from it with _inherit instead of copying its code.

Methods may be overridden in inheriting models. An overriding method
must call super(), otherwise the original behaviour is lost.

Most ORM methods return a recordset. You can iterate over it; each
element is a singleton. Raw SQL queries bypass the ORM: access rights
are not enforced and the cache must be invalidated manually.
```

| Модальный в доке | Что значит для тебя | Перевод |
| --- | --- | --- |
| *must have / must call* | жёсткое правило: нарушишь — сломается | обязан |
| *should inherit* | лучшая практика: можно иначе, но будут проблемы | следует, рекомендуется |
| *may be overridden* | разрешено (не «возможно»!) | можно, допускается |
| *can iterate* | техническая возможность | можно, получится |
| *must be invalidated* | пассив + must: это сделаешь ты, ORM не сделает сам | нужно сбросить вручную |

**Как читать вслух**: `_inherit` — «underscore inherit»; `res.partner` — «res dot partner» (или «res partner»); `super()` — «super»; `Many2one` — «many-to-one»; `ensure_one()` — «ensure one»; `self.env['sale.order']` — «self dot env, sale order».

## Часть 6. Упражнения для самопроверки

### A. Вставь слово (12 предложений, 13 пропусков)

Слова: *mapped, schema, recordset, query, attribute, points, inherits, overrode, enforces, retrieve, iterate, singleton, bypasses, cache* (одно слово лишнее).

1. Each Odoo model is \_\_\_ to a table in PostgreSQL.
2. `search()` always returns a \_\_\_, even when nothing is found.
3. After I added a stored field, the module upgrade changed the database \_\_\_.
4. This report is slow: it runs a separate \_\_\_ for every line.
5. The `readonly` \_\_\_ makes the field non-editable in the form.
6. `partner_id` \_\_\_ to the `res.partner` model.
7. Our model \_\_\_ from `mail.thread`, so it has the chatter.
8. Yesterday I \_\_\_ `action_confirm()` and called super().
9. A unique SQL constraint \_\_\_ one reference per company.
10. You can \_\_\_ over a recordset with a simple `for` loop.
11. The error "Expected \_\_\_" means the method got more than one record.
12. Raw SQL \_\_\_ the ORM, so you must invalidate the \_\_\_ yourself.

### B. Соедини слово и значение (matching)

| Слово |  | Значение |
| --- | --- | --- |
| 1. bypass |  | a) получить данные из БД |
| 2. enforce |  | b) набор записей одной модели |
| 3. retrieve |  | c) обойти проверку / механизм |
| 4. recordset |  | d) параметр поля (required, readonly) |
| 5. override |  | e) структура таблиц и колонок |
| 6. schema |  | f) следить, чтобы правило соблюдалось |
| 7. attribute |  | g) переопределить метод в наследнике |
| 8. singleton |  | h) ровно одна запись |

### C. Найди и исправь ошибку (8 предложений)

1. The ORM generate a SQL query for every search.
2. You must to call super() when you override create().
3. Yesterday I had overridden the write() method and had deployed it.
4. One of the field on this model is required.
5. I would like override the compute method.
6. Our model inherits of sale.order.
7. We need to iterate by all order lines.
8. Odoo uses a ORM, and ORM maps models on tables.

### D. Переведи на английский (5 предложений)

1. Это поле ссылается на модель `res.partner`.
2. Ты должен вызвать super(), иначе стандартная логика потеряется.
3. Метод получает записи из базы данных и проходит по ним циклом.
4. Если ты обходишь ORM, кэш стоит сбросить вручную.
5. Вчера я переопределил метод, и одна из записей вызвала ошибку «Expected singleton».

### E. 15 своих предложений

Напиши по одному предложению с каждым из 15 слов **о своей реальной работе**: модули, которые ты делаешь, баг, который чинил, деплой на сервер клиента, разговор с клиентом о том, почему поле «не сохраняется». Условия:

- минимум 4 предложения с модальными из урока про модальные глаголы: *must, should, could, might* (например, *You should inherit from*…, *It might be a cache issue*);
- минимум 2 предложения в Past Simple о том, что ты **реально делал** (без Past Perfect!);
- одно предложение с *one of the …s*;
- одно предложение с *I would like to* …;
- бонус: напиши 3–4 предложения, как объяснил бы **джуниору**, почему нельзя просто так писать raw SQL в Odoo (используй *bypass, enforce, cache, must, should*).

Перед отправкой проверь: после модальных — глагол без *to*? 3-е лицо *-s* (*the ORM generate**s***)? Предлоги: *inherit from, refer to, iterate over, map to*? Артикли: *an ORM, a record, the database*? Спеллинг: *schema, inheritance, retrieve, overridden*?

Упражнения A–D проверь сам по ключу ниже.

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A**. (лишнее слово — *retrieve*)

1. mapped
2. recordset
3. schema
4. query
5. attribute
6. points
7. inherits
8. overrode
9. enforces
10. iterate
11. singleton
12. bypasses · cache

**B**. 1 – c, 2 – f, 3 – a, 4 – b, 5 – g, 6 – e, 7 – d, 8 – h

**C**.

1. The ORM **generates** a SQL query for every search. (3-е лицо -s)
2. You must **call** super() when you override create(). (модальный без to)
3. Yesterday I **overrode** the write() method and **deployed** it. (простая хронология — Past Simple)
4. One of the **fields** on this model **is** required. (one of + мн. ч., глагол ед. ч.)
5. I would like **to** override the compute method.
6. Our model inherits **from** sale.order. (или просто *inherits sale.order*)
7. We need to iterate **over** all order lines. (или *loop through*)
8. Odoo uses **an** ORM, and **the** ORM maps models **to** tables. (an + гласный звук; the — уже известный; map to)

**D**. (возможны варианты)

1. This field refers to (points to) the res.partner model.
2. You must call super(), otherwise the standard logic will be lost.
3. The method retrieves records from the database and iterates over them.
4. If you bypass the ORM, you should invalidate the cache manually.
5. Yesterday I overrode a method, and one of the records caused an "Expected singleton" error.

</details>
