---
title: _read_group и search_fetch — один запрос вместо цикла
slug: read-group-and-search-fetch
direction: odoo-technical
module: performance
order: 50
level: advanced
kind: lesson
est_minutes: 20
summary: 'Как убрать лишние запросы: search как search_fetch без полей, _read_group с агрегатами и рефакторинг цикла с search() и search_count() в один запрос.'
outcomes:
- Почему search() — это search_fetch() без полей и как работает вставка в кэш
- 'Как _read_group строит GROUP BY: агрегаты, groupby, having и рекордсеты-группы'
- Как переписать цикл с search() и search_count() на один _read_group()
prerequisites: []
tags:
- performance
- orm
- read-group
- search-fetch
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
- title: odoo/tools/query.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/query.py
- title: odoo/orm/environments.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/environments.py
- title: odoo/orm/fields_relational.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields_relational.py
- title: odoo/sql_db.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/sql_db.py
- title: addons/web/models/models.py
  url: https://github.com/odoo/odoo/blob/19.0/addons/web/models/models.py
- title: odoo/addons/base/models/res_partner.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/res_partner.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Пятый урок модуля 5 «Производительность и PostgreSQL». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/orm/models.py`, `odoo/tools/query.py`, `odoo/orm/environments.py`, `odoo/orm/fields_relational.py`, `odoo/sql_db.py`, `addons/web/models/models.py` и `odoo/addons/base/models/res_partner.py`. Номера строк даны по состоянию ветки на момент подготовки урока (HEAD `69f6b042`), поэтому они приблизительные (`~`). Если что-то не проверено в коде, это сказано прямо.
:::

::: tip
В уроках 26–29 мы научились **видеть** лишние запросы (лог SQL, профайлер, `EXPLAIN`) и ускорять один запрос индексом. Сегодня — как **убрать** лишние запросы совсем: заменить циклы с `search()`/`search_count()` на один `_read_group()`, а пару «`search()` + чтение полей» — на `search_fetch()`.
:::

## 1. Тема и зачем она нужна

Типичная находка в профайлере из урока 27 — такая «лесенка» одинаковых запросов:

```python
# антипаттерн: N запросов COUNT(*) — по одному на запись
for partner in partners:
    partner.child_count = self.env['res.partner'].search_count(
        [('parent_id', '=', partner.id)])
```

Индекс тут не поможет: каждый запрос быстрый, но их `N`, и каждый — это поход в PostgreSQL. В 19.0 у ORM есть два инструмента, которые делают ту же работу **одним** запросом:

- `_read_group(domain, groupby, aggregates, having, offset, limit, order)` — `SELECT ... GROUP BY ... HAVING`. Возвращает список кортежей, а группы по реляционным полям — уже **рекордсетами** с общим prefetch.
- `search_fetch(domain, field_names, ...)` — `search()` и `fetch()` в одном `SELECT id, f1, f2 ... WHERE ...`: найденные записи сразу лежат в кэше.

Где это пригодится в реальных проектах:

- **Счётчики на кнопках (smart buttons)** и любые compute-поля «сколько/сумма по связанным» — классический источник N+1.
- **Отчёты и проверки в `@api.constrains`**: «есть ли дубликаты», «сумма по группе не больше лимита».
- **Миграция с 16/17.** Публичный `read_group()` в 19.0 помечен как *Deprecated* (докстринг \~2755), а веб-клиент ходит через `formatted_read_group()`, который внутри вызывает `_read_group()`. Старый код на `read_group(...)['__count']` лучше переписать.

## 2. `search()` — это `search_fetch()` без полей

`odoo/orm/models.py` \~1376:

```python
def search(self, domain, offset=0, limit=None, order=None) -> Self:
    ...
    return self.search_fetch(domain, [], offset=offset, limit=limit, order=order)
```

Значит, `search()` — частный случай: тот же путь, но с **пустым** списком полей. Сам `search_fetch` (\~1396):

```python
@api.model
@api.private
@api.readonly
def search_fetch(self, domain, field_names=None, offset=0, limit=None, order=None) -> Self:
    # first determine a query that satisfies the domain and access rules
    query = self._search(domain, offset=offset, limit=limit, order=order or self._order)

    if query.is_empty():
        # optimization: don't execute the query at all
        if not self.env.su:  # check access to fields
            self._determine_fields_to_fetch(field_names)
        return self.browse()

    fields_to_fetch = self._determine_fields_to_fetch(field_names)

    return self._fetch_query(query, fields_to_fetch)
```

Построчно:

1. `@api.private` — метод нельзя вызвать через RPC. `@api.readonly` — его можно выполнять на read-only курсоре (реплике).
2. `_search()` (\~5343) ещё **ничего не выполняет**. Он строит объект `Query`: проверяет ACL (`check_access('read')`, \~5372), добавляет домен record rules из `ir.rule._compute_domain` (\~5395) и `active_test`.
3. `query.is_empty()` в `odoo/tools/query.py` \~177 — это просто `self._ids == ()`. Такое бывает, когда домен заранее известен как ложный. Запрос не выполняется вовсе, но права на поля **всё равно** проверяются (кроме `su`). Это важно: `search_fetch` по полю с `groups=` упадёт с `AccessError` даже на пустом результате (вспомните урок 22).
4. `_determine_fields_to_fetch()` превращает имена полей в список **хранимых** `Field`.
5. `_fetch_query()` выполняет один `SELECT` и кладёт значения в кэш.

### 2.1. Какие поля реально попадут в SELECT

`_determine_fields_to_fetch` (\~3826), главные ветки:

```python
if field_names is None:
    return [
        field
        for field in self._fields.values()
        if field.prefetch is True and self._has_field_access(field, 'read')
    ]

if not field_names:
    return []
...
for field_name in field_names:
    field = self._fields[field_name]          # KeyError -> ValueError
    self._check_field_access(field, 'read')   # AccessError для groups=
    fields_todo.append(field)

while fields_todo:
    field = fields_todo.popleft()
    ...
    if field.store:
        fields_to_fetch.append(field)
    else:
        # optimization: fetch field dependencies
        for dotname in self.pool.field_depends[field]:
            dep_field = self._fields[dotname.split('.', 1)[0]]
            if (not dep_field.store) or (
                dep_field.prefetch is True
                and self._has_field_access(dep_field, 'read')
            ):
                fields_todo.append(dep_field)
```

Что из этого следует:

- `field_names=None` — все поля с `prefetch=True`, к которым у пользователя есть доступ. Это то же множество, что подтягивает обычный prefetch из урока 8.
- `[]` — ни одного поля: это и есть `search()`.
- **Нехранимое compute-поле** в списке не попадёт в SELECT. Вместо него ORM подтянет его хранимые зависимости из `field_depends` (урок 14), но только **первый сегмент** пути (`partner_id.name` → `partner_id`). Сам compute выполнится позже, при чтении, и, возможно, сделает свои запросы.

### 2.2. Один SELECT и вставка в кэш «без перезаписи»

`_fetch_query` (\~3885), сокращённо:

```python
for field in fields:
    if field.name == 'id':
        continue
    assert field.store
    (column_fields if field.column_type else other_fields).add(field)

if column_fields:
    sql_terms = [SQL.identifier(self._table, 'id')]
    for field in column_fields:
        ...
        sql = self._field_to_sql(self._table, field.name, query)
        # flushing is necessary to retrieve the en_US value of fields without a translation
        # otherwise, re-create the SQL without flushing
        if not field.translate:
            to_flush = (f for f in sql.to_flush if f != field)
            sql = SQL("%s", sql, to_flush=to_flush)
        sql_terms.append(sql)

    rows = self.env.execute_query(query.select(*sql_terms))
    ...
    ids = next(column_values)
    fetched = self.browse(ids)
    for field, values in zip(column_fields, column_values, strict=True):
        # store values in cache, but without overwriting
        field._insert_cache(fetched, values)
else:
    fetched = self.browse(query)

# process non-column fields
if fetched:
    for field in other_fields:
        field.read(fetched)
```

Построчно:

1. Поля делятся на «колоночные» (есть `column_type`) и «прочие» (`one2many`, `many2many` — у них собственный `Field.read()`).
2. Колоночные поля собираются в **один** `SELECT "table".id, f1, f2 ...` поверх того же `Query`: с тем же `WHERE`, record rules, `ORDER BY`, `LIMIT`.
3. Тонкость с flush: само выбираемое поле исключается из `to_flush`. Если у записи в кэше есть несохранённое значение, ORM не делает flush ради него. `_insert_cache` **не перезаписывает** уже лежащие в кэше значения, поэтому «грязное» значение выживает. Флашатся только поля из `WHERE`/`ORDER BY` — их `env.execute_query` флашит сам (`environments.py` \~527: `self.flush_query(query)`).
4. Ветка `else` — путь обычного `search()`: `self.browse(query)`. `browse` (\~5902) делает `tuple(ids)`, а `Query.__iter__` вызывает `get_result_ids()` (`query.py` \~222) — это `SELECT id` с мемоизацией в `_ids`.
5. `one2many`/`many2many` читаются отдельными запросами, но **батчем** на все найденные записи.

Итог по числу запросов для 500 партнёров:

| Код | Запросы |
| --- | --- |
| `search(dom)`, потом `p.name` в цикле | 2: `SELECT id`  • один prefetch-`SELECT` по всем полям с `prefetch=True` |
| `search_fetch(dom, ['name', 'email'])` | 1: `SELECT id, name, email` |
| `search([('id', '=', p.id)])` внутри цикла | N + N — настоящий N+1 |

Это не догма. `search()` + prefetch уже не N+1, а «1+1» (урок 8). `search_fetch` экономит один запрос и, главное, **не тянет лишние колонки**: тяжёлые `text`/`html`/`jsonb`, переводимые поля. На больших таблицах это заметно.

### 2.3. Сам фреймворк так и делает

`One2many.read` в `odoo/orm/fields_relational.py` (\~950):

```python
# optimization: fetch the inverse and active fields with search()
domain = self.get_comodel_domain(records) & Domain(inverse, 'in', records.ids)
field_names = [inverse]
if comodel._active_name:
    field_names.append(comodel._active_name)
try:
    lines = comodel.search_fetch(domain, field_names)
...
group = defaultdict(list)
for line in lines:
    group[get_id(line[inverse])].append(line.id)
values = [tuple(group[id_]) for id_ in records._ids]
self._insert_cache(records, values)
```

Одним запросом ORM находит строки для **всех** записей рекордсета, берёт только обратное поле (и `active`) и раскладывает id по родителям в Python. Это ровно тот приём, который нужен в вашем коде.

Ещё пример — `res.partner._check_partner_company` (\~559):

```python
companies = self.env['res.company'].search_fetch([('partner_id', 'in', partners.ids)], ['partner_id'])
```

### 2.4. `fetch()` для уже имеющегося рекордсета

Если записи уже есть (например, пришли в `self`), используйте `records.fetch(['f1', 'f2'])` (\~3781):

```python
fields_to_fetch = self._determine_fields_to_fetch(field_names, ignore_when_in_cache=True)
if any(field.column_type for field in fields_to_fetch):
    query = self._search([('id', 'in', self.ids)], active_test=False)
...
fetched = self._fetch_query(query, fields_to_fetch)
if fetched != self:
    forbidden = (self - fetched).exists()
    if forbidden:
        raise self.env['ir.rule']._make_access_error('read', forbidden)
```

Отличия от `search_fetch`: поля, которые **уже в кэше**, пропускаются (`ignore_when_in_cache=True`). Запрос строится через `_search`, поэтому record rules применяются. Записи, отсеянные правилами, превращаются в `AccessError`, а не тихо пропадают.

## 3. `_read_group()` — GROUP BY внутри ORM

Сигнатура (\~1867) и контракт из докстринга:

```python
def _read_group(self, domain, groupby=(), aggregates=(), having=(),
                offset=0, limit=None, order=None) -> list[tuple]:
    # :return: list of tuples containing in the order the groups values and
    #   aggregates values (flatten):
    #   [(groupby_1_value, ... , aggregate_1_value_aggregate, ...), ...]
    #   If group is related field, the value of it will be a recordset
    #   (with a correct prefetch set).
```

Формат спецификаций разбирает `parse_read_group_spec` (\~125) регуляркой `(\w+)(\.([\w\.]+))?(?::(\w+))?$` (\~113):

- groupby: `'partner_id'`, `'date:month'`, `'partner_id.country_id'` (путь через many2one);
- aggregates: `'amount:sum'`, `'id:count_distinct'`, `'line_ids:recordset'` и особый `'__count'`.

### 3.1. Тело метода

```python
self.browse().check_access('read')

query = self._search(domain)
if query.is_empty():
    if not groupby:
        # when there is no group, postgresql always return a row
        return [tuple(
            self._read_group_empty_value(spec)
            for spec in itertools.chain(groupby, aggregates)
        )]
    return []

query.limit = limit
query.offset = offset

groupby_terms: dict[str, SQL] = {
    spec: self._read_group_groupby(self._table, spec, query)
    for spec in groupby
}
aggregates_terms: list[SQL] = [
    self._read_group_select(spec, query)
    for spec in aggregates
]
select_args = [*[groupby_terms[spec] for spec in groupby], *aggregates_terms]
if groupby_terms:
    query.order = self._read_group_orderby(order, groupby_terms, query)
    query.groupby = SQL(", ").join(groupby_terms.values())
    query.having = self._read_group_having(list(having), query)

row_values = self.env.execute_query(query.select(*select_args))
...
column_iterator = zip(*row_values)
for spec in groupby:
    column = self._read_group_postprocess_groupby(spec, next(column_iterator))
    ...
for spec in aggregates:
    column = self._read_group_postprocess_aggregate(spec, next(column_iterator))
    ...
return list(zip(*column_result))
```

Построчно:

1. ACL модели и `_search(domain)` — те же, что у `search`. Значит, **record rules действуют**, и агрегаты считаются только по видимым пользователю записям. Под `sudo()` — по всем.
2. Пустой домен без `groupby` всё равно возвращает одну строку «пустых» значений (`0` для count, `False` или пустой рекордсет для остальных). Так ведёт себя и PostgreSQL: агрегат без `GROUP BY` всегда даёт одну строку.
3. Каждая спецификация groupby превращается в SQL-выражение и при необходимости добавляет JOIN в тот же `Query`.
4. `order` по умолчанию — порядок самих `groupby`. `having` — домен, где «поля» — это агрегаты.
5. **Один** `execute_query` (с автоматическим flush полей из запроса). Кэш записей `_read_group` не использует и не заполняет — он читает только базу.
6. Постобработка идёт **по колонкам**, а не по строкам. Поэтому для каждой колонки можно собрать общий prefetch.

### 3.2. Агрегаты: что разрешено

`READ_GROUP_AGGREGATE` (\~300):

```python
READ_GROUP_AGGREGATE = {
    'sum': lambda table, expr: SQL('SUM(%s)', expr),
    'avg': lambda table, expr: SQL('AVG(%s)', expr),
    'max': lambda table, expr: SQL('MAX(%s)', expr),
    'min': lambda table, expr: SQL('MIN(%s)', expr),
    'bool_and': lambda table, expr: SQL('BOOL_AND(%s)', expr),
    'bool_or': lambda table, expr: SQL('BOOL_OR(%s)', expr),
    'array_agg': lambda table, expr: SQL('ARRAY_AGG(%s ORDER BY %s)', expr, SQL.identifier(table, 'id')),
    'array_agg_distinct': lambda table, expr: SQL('ARRAY_AGG(DISTINCT %s ORDER BY %s)', expr, expr),
    # 'recordset' aggregates will be post-processed to become recordsets
    'recordset': lambda table, expr: SQL('ARRAY_AGG(%s ORDER BY %s)', expr, SQL.identifier(table, 'id')),
    'count': lambda table, expr: SQL('COUNT(%s)', expr),
    'count_distinct': lambda table, expr: SQL('COUNT(DISTINCT %s)', expr),
}
```

В `_read_group_select` (\~1959):

- `'__count'` → `COUNT(*)`. Это не то же самое, что `'partner_id:count'`: тот даёт `COUNT(partner_id)` и не считает `NULL`.
- Функция обязательна: `'amount'` без `:sum` → `ValueError("Aggregate method is mandatory ...")`. Атрибут поля `aggregator` здесь **не подставляется**. Его использует обёртка для веб-клиента и старый `read_group`.
- `'recordset'` разрешён только для реляционных полей или `id`.
- `'sum_currency'` — только для `monetary`: ORM приклеивает LEFT JOIN на подзапрос к `res_currency_rate` (курс на сегодня для корневой компании `env.company.root_id`) и считает `SUM(amount / COALESCE(rate, 1.0))`.
- Точка в агрегате (`'partner_id.name:max'`) запрещена: `"this dot notation is not supported"`. Путь разрешён только в groupby.

### 3.3. Группировки: что происходит в SQL

`_read_group_groupby` (\~2021), основные ветки:

- **Путь через many2one** (`'partner_id.country_id'`): LEFT JOIN на таблицу комодели. Если у комодели есть record rules (и не `su`), JOIN идёт на **подзапрос** `comodel._search([])` с отдельным алиасом `{fname}__{uid}`. Затем рекурсивно вызывается `comodel._read_group_groupby`. Для других типов: `"Only many2one path is accepted"`.
- **many2many**: только хранимые. LEFT JOIN на таблицу связи (`field.relation`), группа — `rel_alias.column2`. Следствие: запись с тремя тегами попадёт **в три группы**, и `SUM` по ней посчитается трижды.
- **date/datetime**: гранулярность обязательна (`"Granularity not set on a date(time) field"`). Для datetime сначала перевод в таймзону пользователя (`property_to_sql(..., 'tz', ...)`), затем `date_trunc`. `'week'` учитывает первый день недели из языка (`get_lang(self.env).week_start`), а у `date` результат приводится обратно к `::date`. Есть и «номерные» гранулярности: `year_number`, `month_number`, `day_of_week` и т. п.
- **boolean**: `COALESCE(expr, FALSE)`, поэтому `NULL` и `False` попадают в одну группу.

### 3.4. Постобработка: рекордсеты с общим prefetch

`_read_group_postprocess_groupby` (\~2254):

```python
if field.relational or fname == 'id':
    ...
    Model = self.pool[field.comodel_name] if field.relational else self.pool[self._name]
    prefetch_ids = tuple(raw_value for raw_value in raw_values if raw_value)

    def recordset(value):
        return Model(self.env, (value,), prefetch_ids) if value else empty_value

    return (recordset(value) for value in raw_values)

return ((value if value is not None else empty_value) for value in raw_values)
```

Каждая группа — рекордсет **из одной записи**, но с `prefetch_ids` всей колонки. Поэтому `partner.name` для первой группы подтянет имена **всех** партнёров-групп одним запросом. `NULL` превращается в пустое значение: пустой рекордсет для реляционных полей, `False` для прочих, `0` для count (`_read_group_empty_value`, \~2236). Для агрегата `'recordset'` (\~2283) так же: `ARRAY_AGG` → рекордсет из уникальных id с общим prefetch по всем массивам.

### 3.5. HAVING и ORDER

`_read_group_having` (\~2127) разбирает домен в польской нотации. Левая часть — агрегатная спецификация (через тот же `_read_group_select`), операторы только `in, not in, <, >, <=, >=, =, !=`. Реальный пример — `res.partner._check_barcode_unicity` (\~657):

```python
has_duplicate = bool(self.env['res.partner']._read_group(
    domain=[('barcode', 'in', list(barcodes))],
    groupby=['barcode'],
    having=[('__count', '>', 1)],
    limit=1,
))
```

Один запрос `... GROUP BY barcode HAVING COUNT(*) > 1 LIMIT 1` вместо цикла с `search_count` по каждому штрихкоду. Обратите внимание: для одного штрихкода код выше (\~655) использует `search_count(..., limit=2) > 1`. Это ещё дешевле, потому что PostgreSQL остановится на второй строке.

`_read_group_orderby` (\~2156): в `order` можно писать groupby-спецификации и агрегаты (`'amount:sum desc'`). Если `order` задан явно и группа — many2one с комоделью, у которой `_order != 'id'`, сортировка идёт по `_order` комодели. Это добавляет JOIN и колонки в `GROUP BY`. Без явного `order` сортировка по самим id групп, без JOIN.

## 4. Рефакторинг: из цикла в один запрос

Счётчик дочерних контактов (пример написан для урока, в `base` такого compute нет):

```python
child_count = fields.Integer(compute='_compute_child_count')

def _compute_child_count(self):
    counts = dict(self.env['res.partner']._read_group(
        [('parent_id', 'in', self.ids)],
        groupby=['parent_id'],
        aggregates=['__count'],
    ))
    for partner in self:
        partner.child_count = counts.get(partner._origin, 0)
```

Почему `dict(...)` с рекордсетом-ключом работает: `BaseModel.__hash__` (\~6681) — это `hash((self._name, frozenset(self._ids)))`, а `__eq__` (\~6627) сравнивает имя модели и множество id. Поэтому группа `res.partner(7,)` из `_read_group` и `partner` из `self` — равные ключи, даже если у них разный prefetch или окружение. `_origin` нужен для onchange: у новой записи `_ids` — это `NewId`, и ключ не совпадёт. `self.ids` уже возвращает реальные id (\~5924, `OriginIds`).

Суммы по связанным с несколькими агрегатами сразу:

```python
for partner, total, cnt, moves in self.env['account.move.line']._read_group(
        [('partner_id', 'in', self.ids), ('parent_state', '=', 'posted')],
        groupby=['partner_id'],
        aggregates=['balance:sum', '__count', 'move_id:recordset']):
    ...
```

(`account.move.line` здесь — иллюстрация вызова. Поля `balance`, `parent_state`, `move_id` в модели есть, но этот конкретный код в `account` не процитирован.)

Ловушки:

- **Права.** `_read_group` уважает record rules. Счётчик на кнопке под пользователем может отличаться от «правды». Это обычно правильно, но решите осознанно, когда нужен `sudo()` (урок 21).
- **Права на поля.** Каждое поле в groupby/aggregates проходит через `_field_to_sql` (\~2916), а он вызывает `self._check_field_access(field, 'read')` (\~2934). Группировка по полю с `groups=`, недоступному пользователю, даёт `AccessError`, а не тихий пропуск (урок 22). Проверьте это в практике, шаг 4.
- **many2many в groupby** дублирует строки, см. 3.3.
- **Кэш.** `_read_group` читает только базу, поэтому несохранённые изменения сначала флашатся (`execute_query` → `flush_query`). Внутри тяжёлого цикла записи + `_read_group` это скрытые flush-и.
- **`read_group` (старый).** Возвращает словари с `__domain`/`__context`, делает `lazy`-группировку и «заполнение» пустых групп. Это лишняя работа для бэкенд-кода. В 19.0 он помечен как *Deprecated*.

## 5. Коротко: ключевые механики

- `search(d)` = `search_fetch(d, [])`: `_search` строит `Query` (ACL + record rules), `browse(query)` выполняет `SELECT id`.
- `search_fetch(d, fields)`: один `SELECT id, f...`, значения в кэш **без перезаписи** грязных. Нехранимые compute заменяются их хранимыми зависимостями. `None` — все `prefetch=True`.
- `fetch(fields)`: то же для готового рекордсета, пропускает уже закэшированное, на отсеянных правилами записях бросает `AccessError`.
- `_read_group`: один `SELECT ... GROUP BY ... HAVING`, кортежи, реляционные группы — рекордсеты с общим prefetch, `NULL` → пустые значения.
- Агрегат всегда с функцией, `'__count'` = `COUNT(*)`. Путь с точкой — только в groupby и только через many2one. Даты — только с гранулярностью и в таймзоне пользователя.
- Ключи-рекордсеты работают в `dict` благодаря `__hash__`/`__eq__` по `(_name, set(_ids))`.

## 6. Практика (локальный Odoo 19, \~30–40 минут)

Работайте в `odoo-bin shell -d <db>` на тестовой базе с `base` и демо-данными. Счётчик запросов — `env.cr.sql_log_count` (`odoo/sql_db.py` \~451, увеличивается на каждый `execute`).

```python
def q(label, fn):
    env.invalidate_all()
    before = env.cr.sql_log_count
    res = fn()
    print(label, env.cr.sql_log_count - before)
    return res
```

1. **N+1 против GROUP BY.** Посчитайте контакты по стране двумя способами: (а) цикл по `env['res.country'].search([])` с `search_count([('country_id', '=', c.id)])`, (б) один `env['res.partner']._read_group([], ['country_id'], ['__count'])`. Сравните число запросов и убедитесь, что результаты совпадают (не забудьте группу «без страны»).
2. **search против search\_fetch.** Для `[('is_company', '=', True)]`: (а) `search`, затем в цикле `p.name, p.email`, (б) `search_fetch(dom, ['name', 'email'])` и тот же цикл. Включите `--log-sql` или `--log-level=debug_sql` (урок 26) и сравните сами SELECT: какие колонки тянет вариант (а)?
3. **Prefetch групп.** Выполните `_read_group([], ['country_id'], ['__count'])`, затем пройдите по группам и прочитайте `country.name`. Сколько запросов уйдёт на чтение имён? Объясните по `_read_group_postprocess_groupby`.
4. **Права.** Создайте пользователя без группы `base.group_system` и под `with_user(...)` вызовите `_read_group` с groupby по полю с `groups=` (найдите такое поле на `res.partner` или `res.users` через `_fields`). Что произойдёт и в каком месте стека?
5. **Дата и HAVING.** `_read_group([], ['create_date:month'], ['__count'], having=[('__count', '>', 1)])`. Затем `['create_date']` без гранулярности: какая ошибка? Посмотрите SQL в логе: где перевод в таймзону?
6. **Рефакторинг.** Напишите в своём тестовом модуле compute `child_count` из раздела 4 и тест, который через `self.assertQueryCount(...)` фиксирует, что для 1 и для 50 партнёров число запросов одинаковое.

## 7. Экспертные вопросы

1. `search_fetch(dom, ['display_name'])` на модели, где `display_name` зависит от `name` и `parent_id.name`. Какие колонки попадут в SELECT, сколько запросов будет при чтении `display_name` у 200 записей и почему? Опирайтесь на `_determine_fields_to_fetch` (`dotname.split('.', 1)[0]`) и prefetch из урока 8.
2. В транзакции вы сделали `partner.name = 'X'` (без flush), затем `env['res.partner'].search_fetch([('id', '=', partner.id)], ['name'])`. Что окажется в кэше и что в базе? А если домен будет `[('name', '=', 'X')]`? Объясните через `to_flush` в `_fetch_query`, `flush_query` и «вставку без перезаписи».
3. Отчёт `_read_group(dom, ['tag_ids'], ['amount:sum'])` по модели с many2many `tag_ids` показывает сумму по всем группам больше общей суммы. Почему, по коду `_read_group_groupby`? Как получить корректные цифры (два варианта)?
4. Пользователь с record rule «только свои документы» смотрит smart button со счётчиком, посчитанным через `_read_group`, а по клику открывается список без `sudo`. Совпадут ли цифры? Что изменится, если считать под `sudo()`, и почему путь через many2one в groupby (`'partner_id.country_id'`) получает отдельный алиас `{fname}__{uid}`?
5. Почему в 19.0 бэкенд-код должен вызывать `_read_group`, а не `read_group`/`formatted_read_group`? Назовите минимум три вещи, которые делают обёртки сверх одного SQL (`lazy`, `__domain`, `group_expand`/заполнение, `aggregator` по умолчанию) и чем каждая опасна в compute-методе.
