---
title: 'Техническое чтение: Odoo docs «Recordsets, field access и record cache»'
slug: reading-odoo-docs-recordsets-field-access-cache
direction: english
module: week-7
order: 40
level: intermediate
kind: lesson
est_minutes: 30
summary: 'Техническое чтение: фрагмент документации Odoo о recordsets, доступе к полям и кэше записей. Лексика, вопросы на понимание и ключи.'
outcomes:
- Глоссарий (15 выражений)
- Как устроены предложения в документации
- Произношение
- Recordsets
prerequisites: []
tags:
- english
- reading
- b1-b2
applies_to: []
sources: []
status: published
updated: 2026-12-20
lang: ru
---

---

В [уроке лексики](/directions/english/lessons/vocabulary-odoo-docs-orm-and-models/) было 15 слов про ORM и модели — здесь читаем **настоящий кусок официальной документации Odoo 18**, где эти слова живут: раздел ORM API → *Recordsets*, *Field access* и *Record cache and prefetching*. Это тот текст, который полезно понимать и на собеседовании («почему цикл по 1000 партнёрам не делает 2000 запросов?»), и в работе, когда объясняешь коллеге или клиенту, почему отчёт тормозит.

Слова из урока лексики (*recordset, singleton, cache, iterate over, attribute, query, retrieve/fetch, relational field*) здесь уже не новые — ищи их в тексте. Новых выражений сегодня 15. Время: 25–30 минут (чтение и разбор 12–15, упражнения A–D 10, задание E — 10 минут за компьютером).

::: note
**План урока.** 1) читаем отрывок (1-й проход — только смысл, без словаря), 2) глоссарий 15 выражений, 3) как устроены предложения в доках: пассив, герундий в роли подлежащего, модальные и «would» без if, артикли, 4) произношение, 5) упражнения A–D, 6) E — объясни джуниору prefetching.
:::

## Часть 1. Текст

Источник: [Odoo 18 Documentation → ORM API → Recordsets](https://www.odoo.com/documentation/18.0/developer/reference/backend/orm.html). Отрывок сокращён, примеры кода сохранены.

::: note
**1-й проход:** прочитай целиком, не останавливаясь. Ответь себе на вопрос: *почему цикл по 1000 записям не делает 2000 запросов?* **2-й проход:** с глоссарием из Части 2.
:::

### Recordsets

Interactions with models and records **are performed through** recordsets, an ordered collection of records of the same model.

::: warning
**Warning.** **Contrary to** what the name **implies**, it is currently possible for recordsets to contain duplicates. This **may** change in the future.
:::

Methods defined on a model are executed on a recordset, and their `self` is a recordset:

```py
class AModel(models.Model):
    _name = 'a.model'
    def a_method(self):
        # self can be anything between 0 records and all records in the
        # database
        self.do_operation()
```

Iterating on a recordset will **yield** new sets of a single record ("singletons"), **much like** iterating on a Python string yields strings of a single character:

```py
def do_operation(self):
    print(self) # => a.model(1, 2, 3, 4, 5)
    for record in self:
        print(record) # => a.model(1), then a.model(2), then a.model(3), ...
```

### Field access

Recordsets provide an "Active Record" **interface**: model fields can be read and written directly from the record as attributes. When accessing non-relational fields on a recordset of potentially multiple records, use `mapped()`:

```py
total_qty = sum(self.mapped('qty'))
```

Field values can also be accessed like dict items, which is more elegant and safer than `getattr()` for dynamic field names. Setting a field's value triggers an update to the database.

::: warning
**Warning.** Trying to read a field on multiple records will raise an error for non relational fields.
:::

Accessing a relational field (Many2one, One2many, Many2many) always returns a recordset, empty if the field is not set.

### Record cache and prefetching

Odoo maintains a cache for the fields of the records, so that not every field access **issues** a database request, which **would be terrible for performance**. The following example queries the database only for the first statement:

```py
record.name             # first access reads value from database
record.name             # second access gets value from cache
```

To avoid reading one field on one record at a time, Odoo **prefetches** records and fields following some **heuristics** to get good performance. **Once** a field must be read on a given record, the ORM actually reads that field on a larger recordset, and stores the returned values in cache for later use. The prefetched recordset is usually the recordset from which the record comes by iteration. **Moreover**, all simple stored fields (boolean, integer, float, char, text, date, datetime, selection, many2one) are fetched **altogether**; they **correspond to** the columns of the model's table, and are fetched efficiently in the same query.

Consider the following example, where `partners` is a recordset of 1000 records. Without prefetching, the loop **would make** 2000 queries to the database. With prefetching, only one query is made:

```py
for partner in partners:
    print partner.name          # first pass prefetches 'name' and 'lang'
                                # (and other fields) on all 'partners'
    print partner.lang
```

The prefetching also works on **secondary records**: when relational fields are read, their values (which are records) are **subscribed for** future prefetching. Accessing one of those secondary records prefetches all secondary records from the same model. This makes the following example generate only two queries, one for partners and one for countries:

```py
countries = set()
for partner in partners:
    country = partner.country_id        # first pass prefetches all partners
    countries.add(country.name)         # first pass prefetches all countries
```

The methods `search_fetch()` and `fetch()` can be used to **populate** the cache of records, **typically in cases where** the prefetching mechanism does not work well.

::: tip
Заметь: в примере с партнёрами в доке осталось `print partner.name` — это синтаксис Python 2. Даже официальная документация не идеальна. Умение такое заметить и сказать об этом по-английски — тоже навык: *"The example in the docs still uses Python 2 print syntax."*
:::

## Часть 2. Глоссарий (15 выражений)

| # | Выражение | Значение и заметки | Пример из твоей работы |
| --- | --- | --- | --- |
| 1 | **be performed through** sth | выполняется через / посредством. Предлог **through**, не *by means* и не *with* | All writes **are performed through** the ORM, not raw SQL. |
| 2 | **contrary to** sth | вопреки, в противоположность. Всегда **to** | **Contrary to** the client's expectations, the import took two hours. |
| 3 | **imply** / **infer** | imply — «подразумевать» (говорит текст/говорящий); infer — «делать вывод» (читатель). Ловушка для русскоязычных | The name **implies** uniqueness, but I **inferred** from the code that duplicates are possible. |
| 4 | **yield** \[jiːld\] | выдавать, порождать (по одному элементу). Тот же `yield`, что в генераторах | Iterating over a recordset **yields** singletons. |
| 5 | **much like** sth | во многом как, примерно как. Сравнение «похожего поведения» | A recordset behaves **much like** a Python list. |
| 6 | **an interface** | интерфейс. Артикль **an** (гласный звук), мн. ч. *interfaces* | Recordsets provide **an** Active Record **interface**. |
| 7 | **issue** a request / a query | (глагол!) отправлять, выполнять запрос. Не путай с существительным *an issue* = проблема/тикет | Every field access used to **issue a query**. |
| 8 | **be terrible / bad for performance** | убивать производительность. Предлог **for** | Calling `search()` inside a loop **is terrible for performance**. |
| 9 | **prefetch** · **prefetching** | заранее подгружать данные пачкой. Глагол правильный: *prefetched* | The ORM **prefetches** fields on the whole recordset. |
| 10 | **heuristics** \[hjʊəˈrɪstɪks\] | эвристики, практические правила «на глазок». Обычно мн. ч.: *some heuristics*, *a heuristic* | Odoo decides what to prefetch based on **heuristics**. |
| 11 | **once**  • Present Simple | «как только / после того как». После *once* — Present, не will (как после *if/when*) | **Once** the tests **pass**, I'll deploy to staging. |
| 12 | **altogether** vs **all together** | в доке *altogether* = «все разом»; в обычной речи чаще **all together** = все вместе, а **altogether** = «в целом / полностью» | Simple fields are fetched **all together** in one query. |
| 13 | **correspond to** sth | соответствовать. Предлог **to** (не *with* в этом значении) | Stored fields **correspond to** columns in the table. |
| 14 | **populate** (the cache / a field / a table) | заполнять (данными) | `fetch()` **populates** the cache before the loop. |
| 15 | **typically** · **in cases where**  • clause | обычно · в тех случаях, когда. Не *in cases when* | Use `fetch()` **in cases where** prefetching doesn't help. |

Бонус (знать пассивно): *duplicates* (дубликаты), *potentially* (потенциально), *secondary records* (связанные записи «второго уровня»), *be subscribed for* (поставлены в очередь на), *moreover* (более того — формальное, в речи лучше *also / on top of that*), *consider the following example* (рассмотрим пример).

## Часть 3. Как устроены предложения в документации

### 3.1. Пассив в Present Simple — главный «голос» документации

Документация описывает систему, а не человека, поэтому почти всё в пассиве: **is/are + V3**.

| --- | --- | --- |
| Interactions **are performed** through recordsets | ORM | We work with records through recordsets. |
| Methods **are executed** on a recordset | Odoo | Odoo runs methods on a recordset. |
| Simple fields **are fetched** altogether | ORM | The ORM fetches simple fields in one go. |
| Only one query **is made** | ORM | It makes only one query. |

Ловушка: *are fetch*, *is make*, *was maked* ❌. После is/are — всегда V3: *fetched, made, written, read* \[red\]. На следующей неделе пассив будет темой грамматики — сегодня просто замечай его.

### 3.2. Герундий как подлежащее

| Текст | Русская калька ❌ |
| --- | --- |
| **Iterating** on a recordset will yield singletons. | *Iterate on recordset yields…* / *To iterate on recordset yields…* |
| **Setting** a field's value triggers an update. | *Set value of field triggers…* |
| **Trying** to read a field on multiple records will raise an error. | *Try to read field raises error* |
| **Accessing** a relational field always returns a recordset. | *Access to relational field returns…* (можно, но с *access to*  • артикль) |

Правило: если действие стоит в начале предложения как подлежащее — **V-ing**. Глагол после него в 3-м лице ед. ч.: *Setting a value trigger**s***.

### 3.3. Модальные и «would» без if

- **This may change in the future.** — *may* = возможно (вероятность, официальный тон). В уроке о модальных глаголах это было *might* — в доках чаще *may*.
- **Once a field must be read…** — *must* = необходимость, в пассиве: *must be read* (не *must to be read*, не *must read*).
- **…which would be terrible for performance.** / **Without prefetching, the loop would make 2000 queries.** — это Second Conditional без *if*! «Без X» = «если бы не было X»: *Without prefetching = If there were no prefetching*. Вот где пригодится неделя 6.
- **…can be used to populate the cache** — *can be + V3* = «можно использовать».

### 3.4. Артикли в тексте — разбор

- **an** ordered collection — первое упоминание, исчисляемое, гласный звук;
- **a** recordset of 1000 records — какой-то один из многих;
- **the** ORM, **the** database, **the** cache — единственные в системе, все понимают, о каком речь;
- **the** first statement, **the** same query — с порядковыми и *same* всегда **the**;
- **performance**, **duplicates** — общие понятия: без артикля (неисчисляемое / мн. ч. в общем смысле).

## Часть 4. Произношение

| Слово | Как | Частая ошибка |
| --- | --- | --- |
| cache | \[kæʃ\] — как *cash* | ❌ «кэйч», «каче» |
| yield | \[jiːld\] | ❌ «йельд» |
| heuristics | \[hjʊəˈrɪstɪks\] — «хьюРИстикс» | ❌ «эвристикс» |
| duplicate (n.) / (v.) | \[ˈdjuːplɪkət\] / \[ˈdjuːplɪkeɪt\] | путают сущ. и глагол |
| read (V3) | \[red\] — *must be read* | ❌ \[riːd\] в пассиве |
| query | \[ˈkwɪəri\] | ❌ «кьюери» |

::: note
Прочитай вслух абзац *Record cache and prefetching* один раз медленно, второй раз — в нормальном темпе. Следи за *cache, heuristics, fetched \[fetʃt\]*.
:::

## Часть 5. Упражнения (self-check по ключу внизу)

### A. Понимание текста — ответь полными предложениями по-английски

1. What is a recordset, according to the docs?
2. Can a recordset contain duplicates? What does the warning say about the future?
3. What is `self` inside a model method?
4. What do you get when you iterate over a recordset? What Python comparison does the text use?
5. Why should you use `mapped()` on a recordset of several records?
6. What happens if you try to read a non-relational field on multiple records?
7. What does accessing an empty Many2one field return?
8. Why does Odoo keep a cache of field values?
9. In the 1000-partner example, how many queries are made with and without prefetching? Why?
10. In which cases should you use `search_fetch()` or `fetch()`?

### B. True or False? Исправь ложные

1. Recordsets are guaranteed to contain only unique records.
2. The second access to `record.name` reads the value from the database again.
3. All simple stored fields, such as char, date and many2one, are fetched in the same query.
4. Many2many fields are fetched together with simple stored fields.
5. The prefetched recordset is usually the recordset you iterate over.
6. The country example generates one query per partner.
7. Setting a field's value updates the database.
8. Field values can be accessed like dict items, which is safer than `getattr()` for dynamic names.

### C. Вставь выражение из глоссария (форма может меняться)

*be performed through · contrary to · imply · yield · much like · issue · terrible for performance · prefetch · heuristics · once · correspond to · populate · in cases where* (одно лишнее)

1. In Odoo, all database operations should \_\_\_ the ORM.
2. \_\_\_ popular belief, a recordset can contain duplicates.
3. A generator \_\_\_ values one by one, \_\_\_ a recordset yields singletons.
4. Calling `browse()` and `read()` inside a loop for each record is \_\_\_.
5. \_\_\_ the migration script finishes, we will restart the server.
6. Each stored field \_\_\_ a column in the database table.
7. Before the heavy report, I call `fetch()` to \_\_\_ the cache.
8. The ORM \_\_\_ fields on the whole recordset, so the loop doesn't \_\_\_ a query for every record.
9. Use raw SQL only \_\_\_ the ORM is really too slow.
10. Odoo chooses what to load using some \_\_\_.

### D. Исправь ошибки (по одной-две в каждом предложении — твои типичные)

1. Iterate on recordset yields singletons.
2. One of the record in this recordset have an empty partner.
3. All simple fields are fetch in the same query.
4. Last week I had found that the report had made 2000 queries.
5. Once the cache will be populated, the loop will be fast.
6. Stored fields correspond with columns of table.
7. I would like discuss the performance of this report.
8. The ORM must to read the field on a larger recordset.

### E.

Твой джуниор написал такой код в модуле и жалуется, что отчёт по 5000 заказам идёт минуту:

```py
for order_id in order_ids:
    order = self.env['sale.order'].search([('id', '=', order_id)])
    total += order.amount_total
```

Напиши ему сообщение (8–10 предложений), в котором ты:

- объясняешь, почему так медленно (что такое prefetching и почему здесь он не работает);
- предлагаешь исправление (`browse(order_ids)` + `mapped()` или `sum(...)`);
- используешь минимум **3 пассива** (*is fetched, are read, is made*…), **1 герундий-подлежащее** (*Calling search() in a loop…*), **2 модальных** (*should, must, might*), **1 «would» без if** (*Without prefetching, it would…*), и **2–3 слова из глоссария**;
- в конце 2 предложения в **Past Simple** о реальном случае, когда ты сам чинил медленный код (без Past Perfect, если нет второго, более раннего момента в прошлом).

Перед отправкой проверь: после is/are — V3? после *once* — Present? *one of the* + мн. ч.? *would like* + **to**? предлоги *correspond to, through, for performance*? артикли *the ORM, a loop, the cache*? спеллинг *prefetching, heuristics, performance, query/queries*?

Следующий урок: [Общение с клиентом: созвон по ТЗ (ролевая игра)](/directions/english/lessons/clients-requirements-call-roleplay/).

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A.** (возможны варианты)

1. A recordset is an ordered collection of records of the same model.
2. Yes, currently it can, contrary to what the name implies. The docs say this may change in the future.
3. Inside a model method, self is a recordset; it can contain anything from zero records to all records in the database.
4. You get singletons, recordsets of a single record, much like iterating over a Python string gives you one-character strings.
5. Because reading a non-relational field on several records raises an error; mapped() returns the values of all records as a list.
6. It raises an error.
7. It returns an empty recordset.
8. So that not every field access issues a database request, which would be terrible for performance.
9. Without prefetching, 2000 queries (1000 for name + 1000 for lang); with prefetching, only one, because the first access reads the fields on all 1000 partners and stores them in the cache.
10. Typically in cases where the prefetching mechanism does not work well; they populate the cache in advance.

**B.**

1. False — recordsets can currently contain duplicates.
2. False — the second access gets the value from the cache.
3. True.
4. False — only simple stored fields (including many2one) are fetched together; x2many fields are not in the list.
5. True.
6. False — it generates only two queries: one for partners and one for countries.
7. True.
8. True.

**C.** (лишнее — *imply*)

1. be performed through
2. Contrary to
3. yields · much like
4. terrible for performance
5. Once
6. corresponds to
7. populate
8. prefetches · issue
9. in cases where
10. heuristics

**D.**

1. **Iterating over (on)** **a** recordset yields singletons. (герундий-подлежащее + артикль)
2. One of the **records** in this recordset **has** an empty partner. (one of + мн. ч., глагол ед. ч.)
3. All simple fields are **fetched** in the same query. (пассив: is/are + V3)
4. Last week I **found** that the report **made** (или **was making**) 2000 queries. (простая хронология — Past Simple)
5. Once the cache **is** populated, the loop will be fast. (после once — Present)
6. Stored fields correspond **to** **the** columns of **the** table. (correspond to + артикли)
7. I would like **to** discuss the performance of this report.
8. The ORM must **read** the field on a larger recordset. (модальный без to)

**E.** Пример (не единственный правильный):

*Hi! I've looked at your report. Calling search() inside a loop is terrible for performance: a separate query is issued for every order, so 5000 queries are made. The ORM prefetches fields only on the recordset you iterate over, but here each search() returns a new recordset with one record, so prefetching can't help. You should browse all orders at once: orders = self.env\['sale.order'\].browse(order\_ids), and then total = sum(orders.mapped('amount\_total')). In this case amount\_total is fetched for all orders in one query. Without prefetching, even this loop would be slow, so you must avoid search() in loops. Last month I found a similar problem in our invoice report. I replaced the loop with mapped(), and the report became ten times faster.*

</details>
