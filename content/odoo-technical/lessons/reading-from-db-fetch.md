---
title: Чтение из БД — fetch, _fetch_field и _fetch_query
slug: reading-from-db-fetch
direction: odoo-technical
module: orm-core
order: 40
level: advanced
kind: lesson
est_minutes: 20
summary: 'Как поле читается из базы пачкой: от Field.__get__ к _fetch_field, fetch, _determine_fields_to_fetch и _fetch_query, и как search_fetch и read используют тот же конвейер.'
outcomes:
- Как _fetch_field выбирает пачку записей и имена полей
- Что делает fetch и как _determine_fields_to_fetch выбирает поля для SQL
- Как _fetch_query собирает SELECT и пишет результат в кэш
- Как search_fetch и read используют тот же конвейер
prerequisites: []
tags:
- orm
- fetch
- sql
- prefetch
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
- title: odoo/orm/fields.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py
- title: odoo/orm/environments.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/environments.py
- title: odoo/orm/fields_relational.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields_relational.py
- title: odoo/tools/query.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/query.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/orm/models.py`, `odoo/orm/fields.py`, `odoo/orm/environments.py`, `odoo/orm/fields_relational.py`, `odoo/tools/query.py`.
:::

## 1. Тема и зачем она нужна

В уроке 8 мы разобрали, что при промахе кэша для хранимого поля на реальной записи `Field.__get__` вызывает `_to_prefetch` и затем `_fetch_field`. Сегодня разбираем, **как ORM собирает SELECT для всей пачки prefetch** и кладёт результат в кэш: `_fetch_field` → `fetch` → `_determine_fields_to_fetch` → `_fetch_query`.

Где это важно в реальных проектах:

- Один доступ `partner.name` может утащить десятки колонок для тысячи записей (или, наоборот, только одно поле — если `prefetch=False` / отдельная группа).
- `search_fetch(domain, fields)` делает поиск и загрузку полей **одним** запросом вместо `search` + отдельного `fetch`/`read`.
- Значения из SELECT идут через `_insert_cache` (setdefault): незафлашенные dirty-изменения в кэше **не затираются** прочитанным из БД.
- Перед SELECT `Environment.execute_query` автоматически делает flush полей из метаданных SQL (`to_flush`) — иначе вы читали бы устаревшие колонки после своего же `write`.
- Поля без колонки (one2many / many2many) идут отдельным путём: `Field.read` на fetched-записях.

`modified` / дерево триггеров / очередь `tocompute` остаются в модуле 3. Сегодня только чтение из БД.

## 2. Мост из урока 8: от `__get__` к пачке

```python
# odoo/orm/fields.py (ветка cache miss для store + real id)
if self.store and record_id:
    recs = self._to_prefetch(record)
    try:
        recs._fetch_field(self)
        fallback_single = False
    except AccessError:
        if len(recs) == 1:
            raise
        fallback_single = True
    if fallback_single:
        record._fetch_field(self)
    value = field_cache.get(record_id, SENTINEL)
    if value is SENTINEL:
        raise MissingError(...)
```

`_to_prefetch` уже был в уроке 8:

```python
# odoo/orm/fields.py
def _to_prefetch(self, record: ModelType) -> ModelType:
    ids = expand_ids(record.id, record._prefetch_ids)
    field_cache = self._get_cache(record.env)
    prefetch_ids = (id_ for id_ in ids if id_ not in field_cache)
    return record.browse(itertools.islice(prefetch_ids, PREFETCH_MAX))
```

Построчно:

1. `expand_ids` ставит текущий id первым, затем остальные из `_prefetch_ids` (урок 6).
2. Уже закэшированные id отбрасываются — повторный доступ к тому же полю у соседней записи не делает лишний SELECT, если значение уже есть.
3. Обрезка до `PREFETCH_MAX` (1000): одна «волна» prefetch не тянет больше тысячи id.
4. Если пачка упала с `AccessError` (record rules), ORM повторяет `_fetch_field` **только для одной** текущей записи.

Дальше вся работа — в `BaseModel`.

## 3. `_fetch_field`: какие имена попадают в пачку

```python
# odoo/orm/models.py
def _fetch_field(self, field: Field) -> None:
    """ Read from the database in order to fetch ``field`` for ``self`` in cache. """
    if self.env.context.get('prefetch_fields', True) and field.prefetch:
        fnames = [
            name
            for name, f in self._fields.items()
            if f.prefetch == field.prefetch
            if self._has_field_access(f, 'read')
        ]
        if field.name not in fnames:
            fnames.append(field.name)
    else:
        fnames = [field.name]
    self.fetch(fnames)
```

Ключевые правила:

1. Контекст `prefetch_fields=False` (его ставят некоторые внутренние пути) отключает расширение пачки: читается **только** запрошенное поле.
2. Атрибут `Field.prefetch` по умолчанию `True`. Все такие поля модели попадают в одну группу: доступ к `name` подтянет и `email`, и `phone`, и прочие «обычные» колонки с доступом по `groups`.
3. Сравнение идёт через `f.prefetch == field.prefetch`. Строковые группы (`'company_dependent'`, свои кастомные) **не смешиваются** с `True`. У `company_dependent` в `_setup_attrs__` как раз выставляется `prefetch='company_dependent'`.
4. `prefetch=False` (часто у больших binary / ручных полей) означает: поле не участвует в чужих пачках; при его собственном чтении `field.prefetch` ложно → ветка `else` → снова только одно имя.
5. Поля, к которым нет доступа по `groups`, в список не попадают — но **само** запрошенное поле всё равно дописывается через `append`, если его отфильтровали (проверку доступа сделает уже `fetch` / `_determine_fields_to_fetch`).

## 4. `fetch`: публичная точка входа

```python
# odoo/orm/models.py
@api.private
def fetch(self, field_names: Collection[str] | None = None) -> None:
    """ Make sure the given fields are in memory for the records in ``self``,
    by fetching what is necessary from the database.  Non-stored fields are
    mostly ignored, except for their stored dependencies. ...
    """
    self = self._origin  # filtered out new records
    if not self or not (field_names is None or field_names):
        return

    fields_to_fetch = self._determine_fields_to_fetch(field_names, ignore_when_in_cache=True)

    if any(field.column_type for field in fields_to_fetch):
        query = self._search([('id', 'in', self.ids)], active_test=False)
    else:
        try:
            self.check_access('read')
        except MissingError:
            self = self.exists()
            self.check_access('read')
        if not fields_to_fetch:
            return
        query = self._as_query(ordered=False)

    fetched = self._fetch_query(query, fields_to_fetch)

    if fetched != self:
        forbidden = (self - fetched).exists()
        if forbidden:
            raise self.env['ir.rule']._make_access_error('read', forbidden)
```

Разбор:

1. **`self._origin`** — NewId отбрасываются; fetch работает только с реальными id (урок 6–8).
2. Пустой recordset или пустой список имён — no-op. `field_names is None` означает «все prefetch=True».
3. **Два способа построить Query:**
   - Если среди полей есть хотя бы одно с `column_type` (обычная колонка таблицы) — `_search([('id', 'in', self.ids)], active_test=False)`. Так подключаются record rules и ACL, а `active_test=False` не отфильтрует архивные записи из уже известного набора id.
   - Если колонок нет (только o2m/m2m и т.п.) — достаточно `check_access('read')` и `_as_query(ordered=False)`: Query с уже известными id без лишнего SELECT по правилам для колонок.
4. `fetched != self` после `_fetch_query` означает: часть id «пропала» из результата (обычно отрезали record rules). Для реально существующих, но запрещённых записей — `AccessError` через `ir.rule._make_access_error`.
5. Docstring прямо говорит: метод **не надо** переопределять; кастомизация — через `_fetch_query` / `_determine_fields_to_fetch`.

`_as_query` — тонкая обёртка:

```python
# odoo/orm/models.py
def _as_query(self, ordered: bool = True) -> Query:
    query = Query(self.env, self._table, self._table_sql)
    query.set_result_ids(self._ids, ordered)
    return query
```

## 5. `_determine_fields_to_fetch`: что реально пойдёт в SQL

```python
# odoo/orm/models.py
def _determine_fields_to_fetch(self, field_names=None, ignore_when_in_cache=False) -> list[Field]:
    if field_names is None:
        return [
            field
            for field in self._fields.values()
            if field.prefetch is True and self._has_field_access(field, 'read')
        ]

    if not field_names:
        return []

    fields_to_fetch: list[Field] = []
    fields_todo = deque[Field]()
    fields_done = {self._fields['id']}  # trick: ignore 'id'
    for field_name in field_names:
        try:
            field = self._fields[field_name]
        except KeyError as e:
            raise ValueError(f"Invalid field {field_name!r} on {self._name!r}") from e
        self._check_field_access(field, 'read')
        fields_todo.append(field)

    while fields_todo:
        field = fields_todo.popleft()
        if field in fields_done:
            continue
        fields_done.add(field)
        if ignore_when_in_cache and not any(field._cache_missing_ids(self)):
            continue
        if field.store:
            fields_to_fetch.append(field)
        else:
            for dotname in self.pool.field_depends[field]:
                dep_field = self._fields[dotname.split('.', 1)[0]]
                if (not dep_field.store) or (
                    dep_field.prefetch is True
                    and self._has_field_access(dep_field, 'read')
                ):
                    fields_todo.append(dep_field)

    return fields_to_fetch
```

Механика:

| Запрос | Результат |
| --- | --- |
| `None` | все поля с `prefetch is True` (строго `True`, не строковая группа!) + доступ |
| `[]` | пусто |
| конкретные имена | BFS по зависимостям нехранимых compute |

Важные детали:

- `id` заранее в `fields_done` — колонку id всё равно добавит `_fetch_query` в SELECT отдельно.
- `ignore_when_in_cache=True` в `fetch`: если у **всех** записей `self` значение уже в кэше (`_cache_missing_ids` пуст), поле не фетчится. В `search_fetch` этот флаг **не** передаётся (по умолчанию `False`) — после поиска кэш для новых id пуст, и зависимости всё равно нужно подтянуть осознанно.
- Нехранимое поле само в SQL не идёт; вместо него в очередь попадают зависимости из `registry.field_depends`. Хранимая зависимость с `prefetch is True` и доступом — да; хранимая с другой prefetch-группой / без доступа — **нет** (её подтянут позже при реальном доступе). Нехранимая зависимость всегда ставится в `fields_todo` (дальше раскрутится её дерево).

## 6. `_fetch_query`: сборка SELECT и запись в кэш

Это сердце урока — метод, который docstring `read` и `fetch` рекомендуют смотреть/переопределять.

```python
# odoo/orm/models.py
def _fetch_query(self, query: Query, fields: Sequence[Field]) -> Self:
    column_fields: OrderedSet[Field] = OrderedSet()
    other_fields: OrderedSet[Field] = OrderedSet()
    for field in fields:
        if field.name == 'id':
            continue
        assert field.store
        (column_fields if field.column_type else other_fields).add(field)

    context = self.env.context

    if column_fields:
        sql_terms = [SQL.identifier(self._table, 'id')]
        for field in column_fields:
            if field.type == 'binary' and (
                    context.get('bin_size') or context.get('bin_size_' + field.name)):
                sql = self._field_to_sql(self._table, field.name, query)
                sql = SQL("pg_size_pretty(length(%s)::bigint)", sql)
            else:
                sql = self._field_to_sql(self._table, field.name, query)
                if not field.translate:
                    to_flush = (f for f in sql.to_flush if f != field)
                    sql = SQL("%s", sql, to_flush=to_flush)
            sql_terms.append(sql)

        rows = self.env.execute_query(query.select(*sql_terms))

        if not rows:
            return self.browse()

        column_values = zip(*rows)
        ids = next(column_values)
        fetched = self.browse(ids)

        for field, values in zip(column_fields, column_values, strict=True):
            field._insert_cache(fetched, values)
    else:
        fetched = self.browse(query)

    if fetched:
        for field in other_fields:
            field.read(fetched)

    return fetched
```

### 6.1. Два ведра полей

- **`column_fields`** — `store` и есть `column_type` (Char, Integer, Many2one как FK-колонка, …).
- **`other_fields`** — `store`, но без колонки на этой таблице: в первую очередь one2many / many2many. У них свой `Field.read`.

`assert field.store` — сюда не должны попасть нехранимые: их уже отфильтровал `_determine_fields_to_fetch`.

### 6.2. Как собирается SELECT

1. Первый терм всегда `table.id`.
2. Для каждой колонки — `self._field_to_sql(self._table, field.name, query)`. Метод проверяет доступ на чтение и для related/inherits/properties может добавить JOIN в тот же `query`.
3. Binary + контекст `bin_size` / `bin_size_<name>` — вместо содержимого файла в SELECT идёт `pg_size_pretty(length(...))` (размер, не байты).
4. Для **непереводимых** полей из SQL выкидывают сам `field` из `to_flush`, оставляя чужие зависимости flush. Комментарий в коде: flushing нужен, чтобы достать `en_US` у полей **с** переводом; для обычных колонок повторный flush самого поля перед чтением не нужен — значения и так должны быть согласованы через `_insert_cache` / dirty. Переводимые поля оставляют свой `to_flush`.
5. `query.select(*sql_terms)` (класс `Query` в `odoo/tools/query.py`) склеивает `SELECT ... FROM ... WHERE ... ORDER BY ... LIMIT ...` в один объект `SQL`.

```python
# odoo/tools/query.py
def select(self, *args: str | SQL) -> SQL:
    sql_args = map(SQL, args) if args else [SQL.identifier(self.table, 'id')]
    return SQL(
        "%s%s%s%s%s%s%s%s",
        SQL("SELECT %s", SQL(", ").join(sql_args)),
        SQL(" FROM %s", self.from_clause),
        SQL(" WHERE %s", self.where_clause) if self._where_clauses else SQL(),
        ...
    )
```

### 6.3. Flush перед чтением

```python
# odoo/orm/environments.py
def execute_query(self, query: SQL) -> list[tuple]:
    assert isinstance(query, SQL)
    self.flush_query(query)
    self.cr.execute(query)
    return [] if self.cr.description is None else self.cr.fetchall()

def flush_query(self, query: SQL) -> None:
    fields_to_flush = tuple(query.to_flush)
    if not fields_to_flush:
        return
    fnames_to_flush = defaultdict(OrderedSet)
    for field in fields_to_flush:
        fnames_to_flush[field.model_name].add(field.name)
    for model_name, field_names in fnames_to_flush.items():
        self[model_name].flush_model(field_names)
```

Любой `SQL.identifier(..., to_flush=field)` или фрагмент с `to_flush=` попадает в метаданные запроса. Перед `cr.execute` ORM сбрасывает эти поля в БД. Поэтому после `partner.name = 'X'` (dirty в кэше) следующий fetch того же партнёра через путь с переводом / чужими зависимостями увидит уже записанное значение — а через `_insert_cache` dirty и так защищён (см. ниже).

### 6.4. Раскладка строк → кэш

Строки `(id, a, b, ...)`. `zip(*rows)` даёт колонки; первая — ids → `browse(ids)`. Для каждой пары `(field, values)`:

```python
# odoo/orm/fields.py
def _insert_cache(self, records: BaseModel, values: Iterable) -> None:
    field_cache = self._get_cache(records.env)
    collections.deque(map(field_cache.setdefault, records._ids, values), maxlen=0)
```

`setdefault` = «положи, только если ключа ещё нет». Pending updates в кэше сохраняются; flush потом запишет их в БД. Это ровно та гарантия, о которой говорит комментарий в `_fetch_query`: *«If we assume that the value of a pending update is in cache, we can avoid flushing pending updates if the fetched values do not overwrite values in cache.»*

Если `rows` пуст — возвращается пустой browse: вызывающий `fetch` тогда разберётся с AccessError / Missing.

### 6.5. `other_fields`: one2many и many2many

После колонок для каждого remaining field вызывается `field.read(fetched)`.

**One2many** (сокращённо):

```python
# odoo/orm/fields_relational.py (One2many.read)
domain = self.get_comodel_domain(records) & Domain(inverse, 'in', records.ids)
lines = comodel.search_fetch(domain, field_names)  # inverse (+ active)
# group by inverse id → _insert_cache(records, values)
```

То есть o2m читается через **`search_fetch` на комодели** — тот же конвейер, что мы разбираем.

**Many2many:**

```python
# odoo/orm/fields_relational.py (Many2many.read)
query = comodel._search(domain, order=comodel._order, ...)
query.add_join('JOIN', self.relation, None, SQL("%s = %s", sql_id2, SQL.identifier(comodel._table, 'id')))
query.add_where(SQL("%s IN %s", sql_id1, tuple(records.ids)))
for id1, id2 in records.env.execute_query(query.select(sql_id1, sql_id2)):
    group[id1].append(id2)
self._insert_cache(records, values)
```

JOIN к таблице отношений + пары `(id_родителя, id_связанной)` одним запросом, снова `_insert_cache`.

## 7. `search_fetch` и `read`: кто вызывает тот же конвейер

```python
# odoo/orm/models.py
def search_fetch(self, domain, field_names=None, offset=0, limit=None, order=None) -> Self:
    query = self._search(domain, offset=offset, limit=limit, order=order or self._order)
    if query.is_empty():
        if not self.env.su:
            self._determine_fields_to_fetch(field_names)  # всё равно проверить доступ
        return self.browse()
    fields_to_fetch = self._determine_fields_to_fetch(field_names)
    return self._fetch_query(query, fields_to_fetch)
```

Отличие от `search` + `fetch`: один `_search` → сразу `_fetch_query` с тем же Query (те же WHERE / JOIN / LIMIT). Нет второго `SELECT id FROM ... WHERE id IN (...)`.

```python
def read(self, fields=None, load='_classic_read') -> list[ValuesType]:
    if not fields:
        fields = list(self.fields_get(attributes=()))
    elif not self and not self.env.su:
        self._determine_fields_to_fetch(fields)
    self._origin.fetch(fields)
    return self._read_format(fnames=fields, load=load)
```

`read` — высокоуровневый RPC-путь: сначала `fetch` в кэш, потом `_read_format` достаёт значения уже из кэша и гоняет через `convert_to_read` (для m2o — ещё и `display_name`, если `load='_classic_read'`). Переопределять `read` docstring не рекомендует; точка расширения снова `_fetch_query` / `_read_format`.

## 8. Коротко: ключевые механизмы

- Цепочка при промахе кэша: `__get__` → `_to_prefetch` (до 1000 id без кэша) → `_fetch_field` (группа `prefetch`) → `fetch` → `_determine_fields_to_fetch` → `_fetch_query`.
- `_fetch_field` расширяет пачку до всех полей с тем же `prefetch` и доступом; `prefetch_fields=False` или `prefetch=False` → одно поле.
- `fetch` всегда на `_origin`; Query через `_search(..., active_test=False)` если есть колонки, иначе `_as_query`; расхождение fetched/self → AccessError по record rules.
- `_determine_fields_to_fetch`: только store в SQL; нехранимые раскрываются в зависимости; `ignore_when_in_cache` экономит работу в `fetch`.
- `_fetch_query`: `SELECT id, col…` → `execute_query` (flush по `to_flush`) → `_insert_cache`; без колонок — `field.read` (o2m через `search_fetch`, m2m через JOIN к relation).
- `search_fetch` = минимальное число SQL для «найти и загрузить»; `read` = `fetch` + форматирование из кэша.

## 9. Практическое задание (локальный Odoo 19, `odoo-bin shell`)

Включите SQL-лог (`--log-sql` или уровень `odoo.sql_db`) либо считайте запросы через обёртку/профайлер — важно видеть **число** SELECT.

1. **Пачка колонок.** `partners = env['res.partner'].search([], limit=50)` (ещё не читайте поля). Затем `partners[0].name`. Сколько колонок в одном SELECT и сколько id в `IN` / результате? Сравните с `partners[0].with_context(prefetch_fields=False).email` на **новом** search (или после `invalidate_all`): должен уйти узкий SELECT.
2. **Группы prefetch.** Найдите поле с `prefetch is not True`: `[(n, f.prefetch) for n, f in env['res.partner']._fields.items() if f.prefetch is not True][:30]`. Прочитайте одно такое поле у записи из большой пачки и обычное Char — сравните списки колонок в SQL.
3. **`search_fetch` vs `search`+`read`.** Выполните `env['res.partner'].search_fetch([], ['name', 'email'], limit=20)` и отдельно `env['res.partner'].search([], limit=20).read(['name', 'email'])`. Сколько запросов в каждом варианте?
4. **`_insert_cache` vs dirty.** На партнёре: `p.name = 'TMP_FETCH_TEST'` (не делайте `flush`). Затем `env['res.partner'].browse(p.ids).fetch(['name'])` или прочитайте `name` у другого партнёра из того же prefetch-набора так, чтобы ваш `p` попал в SELECT. Убедитесь, что `p.name` всё ещё `'TMP_FETCH_TEST'`, а в `env.transaction.field_dirty` id на месте. Потом `p.flush_recordset(['name'])` и проверьте БД.
5. **o2m путь.** Возьмите запись с one2many (например, контакт с дочерними `child_ids`). После `invalidate` прочитайте `parent.child_ids` и найдите в логе `search_fetch`/SELECT по комодели с `parent_id IN (...)`.

Запишите числа запросов и куски SQL — они понадобятся для ответа.

## 10. Вопросы уровня эксперта

1. Почему `_fetch_field` сравнивает `f.prefetch == field.prefetch`, а `_determine_fields_to_fetch(None)` берёт только `field.prefetch is True`? Что произойдёт при `records.fetch()` без аргументов для модели, где часть полей в группе `'company_dependent'`? Когда эти поля всё-таки попадут в SELECT?
2. В `fetch` при наличии `column_type` вызывается `_search([('id', 'in', self.ids)], active_test=False)`, а не `_as_query`. Зачем нужен `_search` (record rules, joins) и почему `active_test=False` критичен, если в recordset уже есть архивные id? Что сломается, если всегда использовать `_as_query`?
3. Разберите цикл с `to_flush` в `_fetch_query` для непереводимого поля: зачем выкидывать **само** поле из `sql.to_flush`, но оставлять остальные? Приведите сценарий, где flush чужого поля перед SELECT обязателен, а flush текущего — вреден или лишний с учётом `_insert_cache`.
4. Разработчик пишет `for p in partners: use(p.name, p.category_id.mapped('name'))`, где `category_id` — many2many. Сколько примерно SQL будет на 200 партнёров с общим prefetch, и как изменится картина, если сначала сделать `partners.fetch(['name', 'category_id'])`, а затем уже цикл? Опишите путь o2m/m2m через `other_fields` / `Field.read`.
5. `search_fetch(domain, None)` и сразу `records.mapped('non_stored_compute')`, у которого в `field_depends` есть хранимое поле с `prefetch='my_group'` (не `True`). Попадёт ли это хранимое поле в первый `_fetch_query`? Когда оно будет прочитано? Свяжите ответ с условием в ветке `else` у `_determine_fields_to_fetch`.
