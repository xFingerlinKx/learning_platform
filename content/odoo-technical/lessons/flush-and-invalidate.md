---
title: flush и invalidate — когда ORM пишет в БД и сбрасывает кэш
slug: flush-and-invalidate
direction: odoo-technical
module: orm-core
order: 60
level: advanced
kind: lesson
est_minutes: 20
summary: 'Когда ORM откладывает запись и когда её выполняет: dirty-поля, flush_all, flush_model, invalidate_*, flush перед SQL и поведение прямого cr.execute.'
outcomes:
- Где хранится «грязное» состояние и как поле становится dirty
- Разница между flush_all, flush_model, flush_recordset и _flush
- Как работают invalidate_model, invalidate_recordset и _invalidate_cache
- Как ORM делает flush перед SQL и что делать при прямом cr.execute
prerequisites: []
tags:
- orm
- flush
- invalidate
- cache
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/orm/environments.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/environments.py
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
- title: odoo/orm/fields.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py
- title: odoo/tools/sql.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/sql.py
- title: odoo/tools/query.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/query.py
- title: odoo/sql_db.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/sql_db.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/orm/environments.py`, `odoo/orm/models.py`, `odoo/orm/fields.py`, `odoo/tools/sql.py`, `odoo/tools/query.py`, `odoo/sql_db.py`.
:::

## 1. Тема и зачем она нужна

Главная идея ORM Odoo 19: **запись в поле — это запись в кэш, а не в БД.** SQL `UPDATE` уходит позже, пачкой. Из этого следуют два вопроса, на которые сегодня отвечаем по исходнику:

1. **Когда** ORM реально пишет в БД (flush) и **кто** это инициирует?
2. **Когда** кэш надо выбросить (invalidate) и почему «просто выбросить» — иногда опасно?

Где это бьёт в реальных проектах:

- Вы пишете `rec.write({...})` / `rec.x = 1`, затем `self.env.cr.execute("SELECT ... WHERE x = 1")` — и **не видите** своё изменение, потому что оно ещё в кэше.
- Обратная ситуация: `cr.execute("UPDATE ...")`, затем `rec.x` — **читаете старое значение** из кэша.
- Массовый импорт / миграция: правильный `flush_model(['field'])` + `invalidate_model(['field'])` вокруг сырого SQL.
- Тесты и shell: «почему search не находит то, что я только что записал?» (на самом деле ORM-search как раз находит — разберём почему, а `cr.execute` — нет).

`modified` / триггеры / граф перевычисления — **модуль 3**. Здесь мы лишь используем `_recompute_*` как «предварительный шаг» flush.

## 2. Где живёт «грязное» состояние

Всё хранится в `Transaction` (общий для всех `Environment` одной транзакции):

```python
# odoo/orm/environments.py (Transaction.__init__, ~570)
# pending computations {field: ids}
self.tocompute = defaultdict["Field", OrderedSet["IdType"]](OrderedSet)
...
self.field_dirty = defaultdict["Field", OrderedSet["IdType"]](OrderedSet)
```

И короткий геттер у `Environment`:

```python
# odoo/orm/environments.py (~505)
@functools.cached_property
def _field_dirty(self):
    """ Map fields to set of dirty ids. """
    return self.transaction.field_dirty
```

Итого три структуры, которые важны сегодня:

| Структура | Что хранит |
| --- | --- |
| `transaction.field_data` | кэш значений: `{field: {id: value}}` (для context-dependent полей — ещё уровень по ключу контекста) |
| `transaction.field_dirty` | `{field: {id, ...}}` — значения, которые **есть в кэше, но ещё не в БД** |
| `transaction.tocompute` | stored-computed поля, которые ещё надо пересчитать (подробно — М3) |

> Я проверил, что `field_dirty` и `tocompute` объявлены именно так в `Transaction`; конкретные номера строк в этом уроке приблизительные (`~`) — ветка `19.0` живая.

## 3. Как поле становится dirty

```python
# odoo/orm/fields.py (Field.write, ~1501)
def write(self, records, value):
    # discard recomputation of self on records
    records.env.remove_to_compute(self, records)

    # discard the records that are not modified
    cache_value = self.convert_to_cache(value, records)
    records = self._filter_not_equal(records, cache_value)
    if not records:
        return

    # update the cache
    self._update_cache(records, cache_value, dirty=True)
```

```python
# odoo/orm/fields.py (Field._update_cache, ~1612)
field_cache = self._get_cache(env)
for id_ in records._ids:
    field_cache[id_] = cache_value

# dirty only makes sense for stored column fields
if self.column_type and self.store:
    if dirty:
        env._field_dirty[self].update(id_ for id_ in records._ids if id_)
```

Разбор:

1. `remove_to_compute` — явная запись **отменяет** отложенный пересчёт этого поля на этих записях.
2. `_filter_not_equal` — если значение в кэше уже такое же, **ничего не делаем** (не станет dirty).
3. `_update_cache(..., dirty=True)` — кладём значение в кэш и помечаем `(field, id)` как dirty. Только для **stored column** полей (`column_type and store`); для one2many/non-stored dirty не бывает.
4. `id_ for id_ in records._ids if id_` — у `NewId` (виртуальных записей) id «ложный» → в dirty не попадают.

А `Model.write` (models.py \~4340) для каждого поля вызывает именно это:

```python
# odoo/orm/models.py (BaseModel.write, ~4470)
for field, value in sorted(field_values, key=lambda item: item[0].write_sequence):
    field.write(self, value)
```

Комментарий рядом объясняет `write_sequence`: x2many пишутся **последними**, «because they flush other fields when deleting lines». Это первая подсказка: flush вызывается изнутри ORM, не только в конце транзакции.

> Я не разбирал целиком конец `write()` (ветка parent\_store и т. д.) — только фрагмент выше и вызов `self.flush_model([self._parent_name])` для `_parent_store` (\~4493).

## 4. Среда: `flush_all` и `invalidate_all`

```python
# odoo/orm/environments.py (~380)
def flush_all(self) -> None:
    """ Flush all pending computations and updates to the database. """
    for _ in range(MAX_FIXPOINT_ITERATIONS):
        self._recompute_all()
        model_names = OrderedSet(field.model_name for field in self._field_dirty)
        if not model_names:
            break
        for model_name in model_names:
            self[model_name].flush_model()
    else:
        _logger.warning("Too many iterations for flushing fields!")
```

Построчно:

- `MAX_FIXPOINT_ITERATIONS = 10` (`environments.py:37`) — цикл до неподвижной точки: `flush_model` вызывает `_flush` → `_write_multi`, а тот может породить новые изменения/пересчёты. Если за 10 заходов не успокоилось — warning.
- `_recompute_all()` — сначала **все** pending stored-computed на реальных записях пересчитываются (тоже с лимитом 10 итераций). Их результат — это те же dirty-значения.
- `model_names` — модели, у которых есть хотя бы одно dirty-поле; порядок — по первому появлению в `field_dirty` (`OrderedSet`).
- `self[model_name].flush_model()` — flush **всей модели** без списка полей.

```python
# odoo/orm/environments.py (~357)
def invalidate_all(self, flush: bool = True) -> None:
    """ ...
    :param flush: whether pending updates should be flushed before invalidation.
        It is ``True`` by default, which ensures cache consistency.
        Do not use this parameter unless you know what you are doing.
    """
    if flush:
        self.flush_all()
    self.transaction.invalidate_field_data()
```

`invalidate_all` **по умолчанию сначала flush**, и только потом чистит кэш. А сама очистка:

```python
# odoo/orm/environments.py (Transaction.invalidate_field_data, ~620)
""" Invalidate the cache of all the fields.

This operation is unsafe by default, and must be used with care.
Indeed, invalidating a dirty field on a record may lead to an error,
because doing so drops the value to be written in database.
"""
self.field_data.clear()
# reset Field._get_cache()
for env in self.envs:
    with suppress(AttributeError):
        del env._field_cache_memo
```

Важно: `invalidate_field_data` **не трогает** `field_dirty` — он чистит только `field_data`. Если вы вызвали его (или `invalidate_all(flush=False)`) при dirty-полях, dirty-флаг останется, а значения нет → на `_flush` будет `KeyError`, который превратится в `AssertionError("Could not find all values of ... to flush them")` (см. §5). Это ровно то, что докстринг называет «drops the value to be written».

Для сравнения — «жёсткий сброс»:

```python
# odoo/orm/environments.py (Environment.clear, ~350)
""" Clear all record caches, and discard all fields to recompute.
    This may be useful when recovering from a failed ORM operation.
"""
reset_cached_properties(self)
self.transaction.clear()   # чистит кэш, field_dirty, tocompute — БЕЗ flush
```

`Transaction.clear` (\~605) делает `invalidate_field_data()`, `field_data_patches.clear()`, `field_dirty.clear()`, `tocompute.clear()`. Это «выбросить всё, не записывая» — используется при откате/ошибке.

## 5. Модель: `flush_model`, `flush_recordset`, `_flush`

```python
# odoo/orm/models.py (~6372)
@api.private
def flush_model(self, fnames=None):
    """ Process the pending computations and database updates on ``self``'s
    model.  When the parameter is given, the method guarantees that at least
    the given fields are flushed to the database.  More fields can be
    flushed, though.
    """
    self._recompute_model(fnames)
    dirty_fields = self.env._field_dirty
    if fnames is None or any(self._fields[fname] in dirty_fields for fname in fnames):
        self._flush()
```

1. Сначала `_recompute_model(fnames)` — для каждого `compute and store` поля из `fnames` (или всех) вызывается `_recompute_field`. Нужен, потому что «ожидающий пересчёт» тоже должен попасть в БД.
2. Дешёвая проверка: если `fnames` задан и ни одно из этих полей не dirty — **`_flush` вообще не вызывается** (ноль SQL).
3. Контракт — «**at least** the given fields»: фактически `_flush` сбросит **все** dirty-поля этой модели (см. ниже).

```python
# odoo/orm/models.py (~6386)
@api.private
def flush_recordset(self, fnames=None):
    if not self:
        return
    self._recompute_recordset(fnames)
    ...
    ids = set(self._ids)
    dirty_fields = self.env._field_dirty
    if not all(ids.isdisjoint(dirty_fields.get(field, ())) for field in fields):
        self._flush()
```

Та же логика, но проверка по пересечению **ids** с dirty-ids. Опять же: docstring честно говорит «More fields and records can be flushed, though» — внутри всё равно зовётся `self._flush()` модели, а не точечный UPDATE.

Сам `_flush`:

```python
# odoo/orm/models.py (~6406)
def _flush(self) -> None:
    # pop dirty fields and their corresponding record ids from cache
    dirty_fields = self.env._field_dirty
    dirty_field_ids = {
        field: ids
        for field in self._fields.values()
        if (ids := dirty_fields.pop(field, None))
    }
    if not dirty_field_ids:
        return
    ...
    dirty_ids = sorted(
        OrderedSet(id_ for ids in dirty_field_ids.values() for id_ in ids),
        key=lambda id_: sum(
            1 << field_index
            for field_index, ids in enumerate(dirty_field_ids.values())
            if id_ in ids
        ),
    )

    # perform updates in batches in order to limit memory footprint
    BATCH_SIZE = 1000
    for some_ids in split_every(BATCH_SIZE, dirty_ids):
        vals_list = []
        try:
            for id_ in some_ids:
                record = model.browse((id_,))
                vals_list.append({
                    f.name: f.get_column_update(record)
                    for f, ids in dirty_field_ids.items()
                    if id_ in ids
                })
        except KeyError:
            raise AssertionError(
                f"Could not find all values of {record} to flush them\n" ...
            )
        model.browse(some_ids)._write_multi(vals_list)
```

Построчно:

1. **`dirty_fields.pop(field, None)`** — dirty-флаги **снимаются сразу** (pop), до записи. Берутся все поля `self._fields` — то есть всей модели, не только запрошенные в `fnames`.
2. **Ранний `return`** — нет dirty, нет SQL.
3. **Сортировка по битовой маске.** Каждому id сопоставляется число: бит `i` включён, если поле №`i` dirty у этого id. Записи с одинаковым набором изменённых полей идут подряд → в соседних `UPDATE` один и тот же набор колонок, их можно склеить.
4. **Батчи по 1000** (`BATCH_SIZE`) — ограничение памяти.
5. **`f.get_column_update(record)`** — берёт значение из кэша и готовит его как SQL-параметр (`fields.py ~1008`): для `company_dependent` собирается JSON по ключам контекста; для полей, зависящих от контекста, берётся первое найденное значение (в комментарии прямо сказано, что >1 — логическая ошибка дизайна модели); иначе `field_cache[record_id]` → `convert_to_column_insert`.
6. **`KeyError` → `AssertionError`** — как раз ситуация «dirty-флаг есть, значения в кэше нет» (кто-то инвалидировал dirty-поле без flush).
7. **`_write_multi(vals_list)`** — низкоуровневая запись (`models.py ~4530`): здесь рождается настоящий `UPDATE`. Я её тело в этом уроке **не разбирал**.

## 6. Invalidate: `invalidate_model`, `invalidate_recordset`, `_invalidate_cache`

```python
# odoo/orm/models.py (~6728)
def invalidate_model(self, fnames=None, flush=True):
    """ Invalidate the cache of all records of ``self``'s model, when the
    cached values no longer correspond to the database values. ..."""
    if flush:
        self.flush_model(fnames)
    self._invalidate_cache(fnames)

def invalidate_recordset(self, fnames=None, flush=True):
    if flush:
        self.flush_recordset(fnames)
    self._invalidate_cache(fnames, self._ids)
```

Паттерн один и тот же: **сначала flush тех же полей/записей, потом инвалидация.** Именно поэтому «безопасная» пара вокруг сырого SQL — это `flush_*` до и `invalidate_*` после.

```python
# odoo/orm/models.py (~6757)
def _invalidate_cache(self, fnames=None, ids=None):
    if ids is not None and not ids:  # Avoid invalidating field_inverses for no reason
        return
    ...
    for field in fields:
        field._invalidate_cache(env, ids)
        # TODO VSC: used to remove the inverse of many_to_one from the cache ...
        for invf in self.pool.field_inverses[field]:
            self.env[invf.model_name].flush_model([invf.name])
            invf._invalidate_cache(env)
```

Два важных нюанса:

- **Инвалидация поля тянет за собой инверсные поля** (`pool.field_inverses`): для m2o — его one2many. Перед тем как выбросить кэш инверсного поля, ORM делает `flush_model([invf.name])` — то есть `invalidate_model(flush=False)` всё равно может вызвать flush *других* полей.
- Само удаление из кэша — `Field._invalidate_cache`:

```python
# odoo/orm/fields.py (~1550)
def _invalidate_cache(self, env, ids=None):
    """ Invalidate the field's cache for the given ids, or all record ids if ``None``. """
    cache = env.transaction.field_data.get(self)
    if not cache:
        return

    caches = cache.values() if self in env._field_depends_context else (cache,)
    for field_cache in caches:
        if ids is None:
            field_cache.clear()
            continue
        for id_ in ids:
            field_cache.pop(id_, None)
```

Для полей с `depends_context` кэш хранится по ключам контекста, поэтому чистятся **все** контекстные «срезы» (`cache.values()`) — см. урок 8. Для остальных — просто `pop(id_)`.

Следствие для пачек (урок 6–10): после `invalidate_*` следующий доступ — это промах кэша → снова `_to_prefetch` → `fetch` по `_prefetch_ids`. **`_prefetch_ids` у recordset не меняется** — пачка сохраняется, просто кэш пуст.

## 7. Как ORM flush-ит перед SQL (в 19.0 это не `_flush_search`)

Если вы помните `_flush_search` из старых версий — в `19.0` я такого метода **не нашёл**: `rg "_flush_search"` по `models.py`, `environments.py`, `fields.py`, `query.py`, `sql.py`, `sql_db.py` ничего не дало. Механизм другой — метаданные в самом SQL-объекте.

```python
# odoo/tools/sql.py (class SQL, ~78)
"""
The wrapper may also contain some metadata ``to_flush``.  If not ``None``,
its value is a field which the SQL code depends on.  The metadata of a
wrapper and its parts can be accessed by the iterator ``sql.to_flush``.
"""
```

Поле, превращаясь в SQL, **подписывает** фрагмент этим метаданным:

```python
# odoo/orm/fields.py (Field.to_sql, ~1217)
sql_field = SQL.identifier(alias, self.name, to_flush=self)
```

`SQL` при композиции собирает `to_flush` всех вложенных частей, так что итоговый запрос «знает», какие поля задействованы. Исполнитель:

```python
# odoo/orm/environments.py (~515)
def flush_query(self, query: SQL) -> None:
    """ Flush all the fields in the metadata of ``query``. """
    fields_to_flush = tuple(query.to_flush)
    if not fields_to_flush:
        return

    fnames_to_flush = defaultdict[str, OrderedSet[str]](OrderedSet)
    for field in fields_to_flush:
        fnames_to_flush[field.model_name].add(field.name)
    for model_name, field_names in fnames_to_flush.items():
        self[model_name].flush_model(field_names)

def execute_query(self, query: SQL) -> list[tuple]:
    """ Execute the given query, fetch its result and it as a list of tuples
    (or an empty list if no result to fetch).  The method automatically
    flushes all the fields in the metadata of the query.
    """
    assert isinstance(query, SQL)
    self.flush_query(query)
    self.cr.execute(query)
    return [] if self.cr.description is None else self.cr.fetchall()
```

Цепочка для обычного `search`:

1. `_search` (`models.py ~5343`) строит `Query` и `where`-условия через `domain._to_sql(...)`, поля в условиях/order превращаются в `SQL` с `to_flush`.
2. Query лениво исполняется в `Query.get_result_ids`:

```python
# odoo/tools/query.py (~222)
if self._ids is None:
    self._ids = tuple(id_ for id_, in self._env.execute_query(self.select()))
```

3. `env.execute_query` → `flush_query` → `flush_model(поля из where/order)` → только потом `cr.execute`.

Поэтому ORM-`search` по полю, которое вы только что изменили, **видит** изменение: в WHERE это поле, оно подписано `to_flush`, и перед SELECT вызывается `flush_model([поле])`.

Ещё два места, где это видно:

- **`_table_sql` / `_depends`** (`models.py ~489`): для моделей-SQL-вью (`_auto = False` с `_table_query`) ORM добавляет в `table_sql` метаданные `to_flush` по полям из `_depends` (с транзитивным замыканием) — чтобы flush-нуть таблицы, из которых строится вью. Это проверено по коду; я не проверял, у каких конкретных отчётных моделей `_depends` заполнен.
- **`_fetch_query`** (`models.py ~3885`): при чтении колонок `SQL` для поля **без** `translate` пересоздаётся с `to_flush`, из которого убрано само читаемое поле:

```python
# odoo/orm/models.py (_fetch_query, ~3917)
# flushing is necessary to retrieve the en_US value of fields without a translation
# otherwise, re-create the SQL without flushing
if not field.translate:
    to_flush = (f for f in sql.to_flush if f != field)
    sql = SQL("%s", sql, to_flush=to_flush)
```

Как я это читаю (интерпретация, из кода не доказана): `sql.to_flush` для читаемого поля содержит само это поле, и ORM убирает его, чтобы чтение колонки не запускало flush этого же поля, а flush остальных полей из выражения (например, при `_field_to_sql` с join'ами) оставляет. Для translate-полей флаг не снимается — комментарий в коде связывает это с получением en\_US-значения. Что именно ломается без этого `if`, я не проверял.

## 8. А что с `cr.execute`?

```python
# odoo/sql_db.py (BaseCursor.execute, ~202)
def execute(self, query, params=None, log_exceptions=True) -> None:
    """ Execute a query inside the current transaction. """
    raise NotImplementedError
```

Реальная реализация — `Cursor.execute` (`sql_db.py ~420`). В показанном мной фрагменте (начало метода: приведение `SQL` → `code, params`, проверка типа params, замер времени) **вызова flush нет**; в `rg "flush" sql_db.py` встречаются только `BaseCursor.flush`, `savepoint`, `commit`. Вывод: `cr.execute` — **«тупой»** курсор. Он ничего не знает ни о кэше, ни о dirty. Flush делает не он, а:

- `env.execute_query(SQL)` — если в `SQL` есть `to_flush`;
- `cr.flush()` (`sql_db.py ~176`): `transaction.flush()` → `default_env.flush_all()` + precommit-хуки (до 10 итераций);
- `cr.commit()` (`~560`) — **сначала** `self.flush()`, потом `COMMIT`, потом `clear()`;
- `cr.savepoint()` по умолчанию — `_FlushingSavepoint`: flush при входе и при успешном выходе, `clear()` при откате.

Практическое следствие: в `env.cr.execute("SELECT ... FROM my_table WHERE x = ...")` — если `x` писался в этой же транзакции через ORM — **значения ещё нет в БД**. Это и есть «потерянные» записи/изменения при сыром SQL.

### 8.1. Три правильных шаблона

```python
# 1) сырой SELECT по тем полям, которые вы только что меняли
self.env['my.model'].flush_model(['x', 'state'])
self.env.cr.execute("SELECT id FROM my_model WHERE x = %s AND state = %s", (1, 'draft'))

# 2) то же, но с метаданными — flush сделает ORM
from odoo.tools import SQL
rows = self.env.execute_query(SQL(
    "SELECT id FROM %s WHERE %s = %s",
    SQL.identifier('my_model'),
    self.env['my.model']._field_to_sql('my_model', 'x'),   # подпись to_flush
    1,
))

# 3) сырой UPDATE/DELETE: flush ДО, invalidate ПОСЛЕ
Model = self.env['my.model']
Model.flush_model(['x'])
self.env.cr.execute("UPDATE my_model SET x = x + 1 WHERE state = 'draft'")
Model.invalidate_model(['x'])
```

> Шаблон 2 — мой пример по сигнатурам из `environments.py` и `models.py`; на живом Odoo 19 я его не запускал. Проверьте в практике (шаг 4).

## 9. Коротко: ключевые механизмы

- **Запись поля = запись в кэш + пометка `(field, id)` в `transaction.field_dirty`**; SQL откладывается.
- `flush_all` — цикл ≤10 раз: пересчитать все `tocompute`, потом `flush_model()` для каждой модели с dirty-полями.
- `flush_model(fnames)` / `flush_recordset(fnames)` — сначала `_recompute_*`, затем дешёвая проверка «что-то dirty?», затем `_flush()`. Гарантируют «**как минимум**» запрошенные поля.
- `_flush` — pop dirty-флагов, сортировка id по битовой маске полей, батчи по 1000, `get_column_update`, `_write_multi`.
- `invalidate_*` по умолчанию делают `flush` тех же полей/записей, затем `Field._invalidate_cache` (+ `flush` и инвалидация **инверсных** полей). `flush=False` — «unsafe»: dirty-значение пропадёт, а флаг останется → `AssertionError` на следующем flush.
- В 19.0 flush перед запросом — через метаданные `SQL.to_flush` → `Environment.flush_query` → `execute_query`. `_flush_search` не найден.
- `cr.execute` сам не flush-ит; `cr.commit()`, `cr.flush()` и `savepoint()` — flush-ат.
- `_prefetch_ids` после `invalidate` не меняется — пачка цела, пуст только кэш.

## 10. Практическое задание (локальный Odoo 19, `odoo-bin shell`)

Подойдёт `res.partner` (есть всегда). Включите SQL-лог (`--log-level=debug_sql` или логгер `odoo.sql_db`) и **записывайте, какие SQL видите**.

1. **Dirty и flush.** `p = env['res.partner'].search([], limit=3)`; `p[0].comment = 'x1'`. Посмотрите `env.cache` / `env.transaction.field_dirty` — есть ли поле `comment` и id? Появился ли `UPDATE` в логе? Затем `env.flush_all()` (или `p.flush_recordset(['comment'])`) — что в логе теперь?
2. **Сырой SQL не видит кэш.** `p[0].comment = 'x2'`; сразу `env.cr.execute("SELECT comment FROM res_partner WHERE id=%s", (p[0].id,)); print(env.cr.fetchone())`. Что напечатано? Повторите после `p.flush_recordset(['comment'])`.
3. **ORM-search видит.** `p[0].comment = 'x3'`; `env['res.partner'].search([('id','=',p[0].id),('comment','=','x3')])`. В каком порядке в логе идут `UPDATE` и `SELECT`? Что нашлось? Объясните через `to_flush`.
4. **Сырой UPDATE и устаревший кэш.** `print(p[0].comment)`; `env.cr.execute("UPDATE res_partner SET comment='raw' WHERE id=%s", (p[0].id,))`; `print(p[0].comment)`; затем `p[0].invalidate_recordset(['comment'])` и снова `print(p[0].comment)`. Сколько SELECT на каждом шаге?
5. **Невалидная инвалидация (в shell, не в проде!).** `p[0].comment = 'lost'`; `env.invalidate_all(flush=False)`; затем `env.flush_all()`. Что произошло: ошибка? Какая? (Ожидание из кода §5: `AssertionError` «Could not find all values…», но это моё прочтение — проверьте и опишите фактическое.) После теста — `env.cr.rollback()` и `env.clear()`.
6. **`execute_query` с подписью.** Повторите шаг 2 через `env.execute_query(SQL(...))` с `_field_to_sql` — видит ли он изменение без ручного flush?

Запишите числа SQL и фактический вывод — они понадобятся в ответе.

## 11. Вопросы уровня эксперта

1. `flush_model(['a'])` при dirty `a` и `b` в одной модели — какие поля реально уйдут в `UPDATE` и почему docstring говорит «at least»? Что это значит для кода, который рассчитывает, что `b` *не* записан?
2. `_flush` делает `dirty_fields.pop(...)` **до** `_write_multi`. Что произойдёт, если внутри `_write_multi` (или в переопределённом `write`) что-то снова изменит те же поля и вызовет flush — как это связано с циклом `MAX_FIXPOINT_ITERATIONS` в `flush_all`?
3. Почему `invalidate_model(fnames, flush=False)` для поля m2o всё равно может вызвать `flush_model` у *другой* модели? Назовите условия по коду `_invalidate_cache` и что именно будет инвалидировано дополнительно.
4. В `_fetch_query` для не-translate поля `to_flush` пересоздаётся без самого читаемого поля. Почему для translate-поля этого не делают, и какая ошибка возможна, если убрать этот `if`? (Опирайтесь только на комментарий в коде и на то, что поле читается из `jsonb`; что не следует из кода — так и скажите.)
5. Вы пишете кроном массовый сырой `UPDATE` по `account.move.line` и читаете потом ORM-ом. Составьте минимальный набор `flush_*`/`invalidate_*` вызовов (с указанием полей) и объясните, почему `env.invalidate_all()` без аргументов — худший вариант с точки зрения производительности, хотя «безопасный» по корректности. Чем изменится ответ, если часть полей — `company_dependent` или `depends_context`?
