---
title: modified, tocompute и когда stored-compute действительно выполняется
slug: modified-tocompute-recompute
direction: odoo-technical
module: fields
order: 40
level: advanced
kind: lesson
est_minutes: 20
summary: 'Как ORM помечает stored compute через modified и очередь tocompute, как ходит по дереву триггеров и когда реально выполняется пересчёт: flush и Field.recompute.'
outcomes:
- 'Как работает очередь tocompute: пометить сейчас, посчитать позже'
- Как modified обходит дерево и выбирает между store и invalidate
- 'Когда выполняется пересчёт: flush, _recompute_* и Field.recompute'
- Как write, _create и unlink вызывают modified
prerequisites: []
tags:
- orm
- fields
- compute
- recompute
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
- title: odoo/orm/registry.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py
- title: odoo/orm/utils.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/utils.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/orm/models.py`, `odoo/orm/fields.py`, `odoo/orm/environments.py`, `odoo/orm/registry.py`, `odoo/orm/utils.py`. Номера строк — по состоянию ветки на момент подготовки урока (HEAD `8196ff1a`). `fields.py`, `environments.py` и `registry.py` в этом состоянии побайтово совпадают с копией, с которой сверены фрагменты; в `models.py` с 6.11 поменялись два несвязанных места (`_read_group_format_result` и запись inverse в `_update_cache`), блоки `write` / `modified` / `_recompute_*` / `flush_model` — нет, номера строк те же.
:::

## 1. Тема и зачем она нужна

В [Урок 15: Дерево триггеров get\_trigger\_tree](/directions/odoo-technical/lessons/trigger-tree/) мы собрали дерево триггеров: «поле F изменили — вот какие поля зависят от него и по каким рёбрам идти назад, чтобы найти их записи». Само дерево ещё ничего не пересчитывает. Сегодня — следующий слой: как ORM **ходит по этому дереву** в `modified` / `_modified`, что попадает в очередь `transaction.tocompute`, а что только инвалидируется в кэше, и **когда** stored-compute действительно выполняется (`_recompute_model` / `Field.recompute`) — почти всегда не в момент `write()`, а на ближайшем flush.

Цепочка, которую разберём по исходникам:

`write` / `_create` / `unlink` → `modified` → `_modified` + `_modified_triggers` → `add_to_compute` или `_invalidate_cache` → позже `flush_model` / `flush_all` → `_recompute_*` → `Field.recompute` / `compute_value`.

Где это стреляет в реальных проектах:

- Изменили `line.order_id` — итог должен пересчитаться на **обоих** заказах, старом и новом. Для этого `write` вызывает `modified` дважды: до и после записи реляционного поля.
- Compute «уже должен был обновиться», а в БД ещё старое значение: его только пометили в `tocompute`. Пока не было flush (поиск, `flush_all`, конец транзакции), SQL не писался.
- Наоборот, compute отработал «слишком рано»: внутри `modified` или `write` кто-то вызвал search/flush, и метод посчитал поле, пока соседние значения ещё не в кэше. Комментарий в `write` как раз про `res.partner.display_name` и `parent_id`.
- Тяжёлый `@api.depends('partner_id.name')` на большой базе: `modified(['name'])` сам по себе обходит дерево, делает inverse/search и наполняет `tocompute`. Пересчёт — отдельный, ещё более дорогой шаг.
- Нехранимый compute после `write` не стоит в очереди: его кэш сбросили. Значение появится при следующем чтении. Это не баг, так устроен `modified`.

Связь с [Урок 11: flush и invalidate — когда ORM пишет в БД и сбрасывает кэш](/directions/odoo-technical/lessons/flush-and-invalidate/): flush сначала доигрывает pending-пересчёт, и только потом пишет dirty-значения в PostgreSQL. Сегодня смотрим именно первую половину.

## 2. Очередь `tocompute`: пометить сейчас, посчитать позже

Очередь живёт не в Environment и не в recordset, а в `Transaction` (`environments.py`, \~552, \~582):

```python
# pending computations {field: ids}
self.tocompute = defaultdict["Field", OrderedSet["IdType"]](OrderedSet)
```

Это общая структура транзакции: все `env` с одним курсором видят одну очередь. Ключ — объект `Field` (конкретное поле конкретной модели), значение — множество id записей, которые надо пересчитать.

Пометить и снять пометку можно только через Environment:

```python
def add_to_compute(self, field: Field, records: BaseModel) -> None:
    """ Mark ``field`` to be computed on ``records``. """
    if not records:
        return
    assert field.store and field.compute, "Cannot add to recompute no-store or no-computed field"
    self.transaction.tocompute[field].update(records._ids)

def remove_to_compute(self, field: Field, records: BaseModel) -> None:
    """ Mark ``field`` as computed on ``records``. """
    if not records:
        return
    ids = self.transaction.tocompute.get(field, None)
    if ids is None:
        return
    ids.difference_update(records._ids)
    if not ids:
        del self.transaction.tocompute[field]
```

Построчно:

1. В очередь имеют право попасть **только stored compute**. Нехранимое поле, обычное stored без `compute`, related без `store` — `assert` упадёт. `modified` поэтому для них идёт другой веткой: инвалидация кэша, без `add_to_compute`.
2. `update(records._ids)` добавляет id, не затирая уже стоявшие. Одна и та же запись может быть помечена повторно — множество просто останется тем же.
3. `remove_to_compute` вычитает id; пустой ключ удаляют, чтобы `tocompute.items()` не таскал отработанные поля.

Рядом полезные предикаты: `is_to_compute(field, record)`, `records_to_compute(field)`, `fields_to_compute()` (\~435–451). Они только читают ту же карту.

## 3. `modified`: обход дерева и развилка store / invalidate

Публичный вход — `BaseModel.modified` (`models.py`, \~6775). Его вызывают `write`, `_create`, `unlink`, обновление переводов и `parent_path`. Сам метод **не считает** compute: он решает, кого пометить и чей кэш сбросить.

```python
@api.private
def modified(self, fnames: Collection[str], create: bool = False, before: bool = False) -> None:
    """ Notify that fields will be or have been modified on ``self``. This
    invalidates the cache where necessary, and prepares the recomputation of
    dependent stored fields.
    ...
    """
    if not self or not fnames:
        return

    if before:
        # When called before modification, we should determine what
        # currently depends on self, and it should not be recomputed before
        # the modification.  So we only collect what should be marked for
        # recomputation.
        marked = self.env.transaction.tocompute     # {field: ids}
        tomark = defaultdict(OrderedSet)            # {field: ids}
    else:
        # When called after modification, one should traverse backwards
        # dependencies by taking into account all fields already known to
        # be recomputed.  In that case, we mark fieds to compute as soon as
        # possible.
        marked = {}
        tomark = self.env.transaction.tocompute

    # determine what to trigger (with iterators)
    todo = [self._modified([self._fields[fname] for fname in fnames], create)]
```

Два режима:

- `before=True` (ещё не записали новые значения). Зависимости снимают по **текущим** связям. Новые пометки копят в локальном `tomark` и вливают в `tocompute` только в конце метода — чтобы промежуточный flush не пересчитал поле по старым данным, которые сейчас же изменятся. `marked` при этом указывает на уже существующую очередь: из неё recursive-поля понимают, кого уже обрабатывали.
- `before=False` (значение уже в кэше / в записи). `tomark` — это сам `transaction.tocompute`: id попадают в очередь сразу («as soon as possible»). Комментарий «mark fieds» — опечатка исходника, не наша.

`fnames` итерируется как коллекция имён. Поэтому `self.modified(vals)` и `self.modified(self._fields, create=True)` работают: у dict итерация идёт по ключам, то есть по именам полей.

Дальше ленивый обход итераторов:

```python
for field, records, create in itertools.chain.from_iterable(todo):
    records -= self.env.protected(field)
    if not records:
        continue

    if field.recursive:
        # discard already processed records, in order to avoid cycles
        if field.compute and field.store:
            ids = (marked.get(field) or set()) | (tomark.get(field) or set())
            records = records.browse(id_ for id_ in records._ids if id_ not in ids)
        else:
            # get only records that have a value in cache (in any context)
            ids_in_cache = field._get_all_cache_ids(self.env)
            records = records.browse(id_ for id_ in records._ids if id_ in ids_in_cache)
        if not records:
            continue
        # recursively trigger recomputation of field's dependents
        todo.append(records._modified([field], create))

    # mark for recomputation (now or later, depending on 'before')
    if field.compute and field.store:
        tomark[field].update(records._ids)
    else:
        # Don't force the recomputation of compute fields which are
        # not stored as this is not really necessary.
        field._invalidate_cache(self.env, records._ids)

if before:
    # effectively mark for recomputation now
    for field, ids in tomark.items():
        records = self.env[field.model_name].browse(ids)
        self.env.add_to_compute(field, records)
```

Построчно:

1. `records -= self.env.protected(field)` выбрасывает записи, которые сейчас под `env.protecting(...)`. Так `write` защищает поля, которые сам пишет (и их «соседей» из `field_computed`): иначе `modified` тут же поставил бы их в очередь и пересчёт затёр бы только что присвоенное значение. `protecting` подробно будет в следующем уроке М3; сегодня достаточно видеть эту развилку и вызов в `write`.
2. Если поле `recursive`, ORM отсекает уже обработанные записи (для stored — id из `marked | tomark`; для остальных — только те, у кого значение есть в кэше) и **дописывает** в `todo` ещё один обход `_modified([field], create)`. Это уже не сборка дерева из урока 15 (`seen` там рвал циклы при построении `TriggerTree`), а обход в рантайме: изменение recursive-поля само является триггером для своих dependents, и так по цепочке записей.
3. Stored compute: id кладут в `tomark`. Всё остальное (обычные поля, нехранимый compute, related без store): `_invalidate_cache` по этим id. Пересчитывать нехранимое «на будущее» смысла нет — его посчитают при чтении.
4. В режиме `before` только здесь вызывается `add_to_compute`. В режиме «после» id уже лежат в `tocompute`, потому что `tomark` на него ссылался.

## 4. `_modified` и `_modified_triggers`: как ходят по дереву

`_modified` (\~6859) готовит дерево и отдаёт обход. Это та зацепка, на которой закончился урок 15:

```python
def _modified(self, fields: list[Field], create: bool) -> Iterable[tuple[Field, BaseModel, bool]]:
    def select(field):
        return (field.compute and field.store) or bool(field._get_all_cache_ids(self.env))

    tree = self.pool.get_trigger_tree(fields, select=select)
    if not tree:
        return ()

    return self.sudo().with_context(active_test=False)._modified_triggers(tree, create)
```

`select` оставляет в узлах дерева:

- stored compute — их надо пометить в `tocompute`;
- остальные поля — только если в кэше этой транзакции уже есть значения, которые стоит сбросить.

Нехранимый compute без кэша в дерево не попадает, и тяжёлый inverse по его ветке не выполняют. Если после `merge` у поддерева пустой `root` и нет детей, ребро отбрасывается (это `__bool__` у `TriggerTree` из урока 15).

Дальше обход идёт на `sudo()` и с `active_test=False`. Inverse и `search` не должны терять архивные записи и не должны упираться в права текущего пользователя: очередь пересчёта — про целостность данных, не про ACL. Сам compute позже может пойти через `compute_sudo` уже в `Field.compute_value`.

```python
def _modified_triggers(self, tree: TriggerTree, create: bool = False) -> Iterable[tuple[Field, BaseModel, bool]]:
    if not self:
        return

    # first yield what to compute
    for field in tree.root:
        yield field, self, create

    # then traverse dependencies backwards, and proceed recursively
    for field, subtree in tree.items():
        if create and field.type in ('many2one', 'many2one_reference'):
            # upon creation, no other record has a reference to self
            continue
        ...
        yield from records._modified_triggers(subtree)
```

Сначала из `tree.root` yield'ятся поля, которые зависят «прямо здесь»: их надо пометить/инвалидировать на текущих записях `self`. Затем по каждому ребру — inverse, чтобы получить записи модели, лежащей ближе к зависимому полю, и рекурсия в поддерево.

Ребро `many2one` / `many2one_reference` при `create=True` пропускают: только что созданная запись ещё ни у кого не стоит в many2one, искать «кто на нас ссылается» бессмысленно. После `write` того же many2one флаг `create` уже ложен, и обратный проход выполняется.

Как находят `records` для ребра (\~6900–6935), коротко:

- Берут inverse поля `field` **без домена** (`field_inverses`). Inverse с доменом пропускают: он сузил бы набор и часть dependents можно было бы не найти.
- Для обычного inverse читают `self[invf.name]` (с запасным `self.exists()` при `MissingError`). Для `many2one_reference` собирают id вручную, сверяя `invf.model_field` с `field.model_name`.
- Если ни один «чистый» inverse не подошёл (ветка `else` у `for ... break`), для реальных id делают `model.search([(field.name, 'in', real_records.ids)], order='id')`. Это как раз дорогой путь: `modified` сам может вызвать search, search — flush, flush — пересчёт. New-записи в search не отдают; их ищут в кэше поля.
- Если `self` — new-записи (`not any(self._ids)`), найденный recordset тоже переводят на `NewId`.

Точная механика inverse-полей — тема следующего урока. Здесь важно: обход дерева в рантайме — это не «магия зависимостей», а конкретные чтение inverse или `search`, плюс особые случаи `create` и new-записей.

## 5. Когда выполняется пересчёт: flush → `_recompute_*` → `Field.recompute`

Пометить поле ≠ посчитать его. Пересчёт стартует с flush. `flush_model` (\~6372) начинается так:

```python
def flush_model(self, fnames: Collection[str] | None = None) -> None:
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

Сначала доигрывают очередь compute, потом пишут dirty-строки. `flush_recordset` делает то же через `_recompute_recordset`: пересчёт ограничивают id из `self`, а не всей моделью.

```python
def _recompute_model(self, fnames: Collection[str] | None = None) -> None:
    """ Process the pending computations of the fields of ``self``'s model. """
    if fnames is None:
        fields = self._fields.values()
    else:
        fields = [self._fields[fname] for fname in fnames]

    for field in fields:
        if field.compute and field.store:
            self._recompute_field(field)

def _recompute_field(self, field: Field, ids: Sequence[IdType] | None = None) -> None:
    ids_to_compute = self.env.transaction.tocompute.get(field, ())
    if ids is None:
        ids = ids_to_compute
    else:
        ids = [id_ for id_ in ids if id_ in ids_to_compute]
    if not ids:
        return

    # do not force recomputation on new records; those will be
    # recomputed by accessing the field on the records
    records = self.browse(tuple(id_ for id_ in ids if id_))
    field.recompute(records)
```

Важные детали:

- В `_recompute_model` без `fnames` перебираются **все** поля модели, но вызывается только stored compute. Id берутся из очереди: если поле не в `tocompute`, `_recompute_field` сразу выходит.
- `flush_recordset` передаёт `self._ids`, и в очередь попадают только пересечение. Остальные id того же поля остаются ждать следующего flush.
- `if id_` отфильтровывает new-записи (`NewId` в булевом контексте ложен). Их не считают «насильно» при flush: посчитаются при обращении к полю. Это согласовано с комментарием.

Дальше работа уже в `Field.recompute` (`fields.py`, \~1851) — метод рассчитан только на stored compute:

```python
def recompute(self, records: BaseModel) -> None:
    to_compute_ids = records.env.transaction.tocompute.get(self)
    if not to_compute_ids:
        return
    ...
    if self.recursive:
        def recursive_compute(records):
            for record in records:
                if record.id in to_compute_ids:
                    self.compute_value(record)
        apply_except_missing(recursive_compute, records)
        return

    for record in records:
        if record.id in to_compute_ids:
            ids = expand_ids(record.id, to_compute_ids)
            recs = record.browse(itertools.islice(ids, PREFETCH_MAX))
            try:
                apply_except_missing(self.compute_value, recs)
                continue
            except AccessError:
                pass
            self.compute_value(record)
```

Не-recursive поле считают батчами: `expand_ids` (`odoo/orm/utils.py`, \~116) выдаёт `id0`, затем остальные id из очереди **того же рода** (все реальные или все new), без повторов. От батча берут не больше `PREFETCH_MAX` (1000, `odoo/tools/constants.py`). Если на батче поймали `AccessError`, падают назад на одну запись. `apply_except_missing` глотает `MissingError`, считает `exists()` и снимает пропавшие id с очереди — иначе они висели бы в `tocompute` навсегда и могли зациклить flush. Снимают не только `self`, а все поля из `records.pool.field_computed[self]` (вычислились одним методом).

`compute_value` (\~1898) — место, где очередь сходится с методом модели:

```python
def compute_value(self, records: BaseModel) -> None:
    """ Invoke the compute method on ``records``; the results are in cache. """
    env = records.env
    if self.compute_sudo:
        records = records.sudo()
    fields = records.pool.field_computed[self]

    # Just in case the compute method does not assign a value, we already
    # mark the computation as done. This is also necessary if the compute
    # method accesses the old value of the field: the field will be fetched
    # with _read(), which will flush() it. If the field is still to compute,
    # the latter flush() will recursively compute this field!
    for field in fields:
        if field.store:
            env.remove_to_compute(field, records)

    try:
        with records.env.protecting(fields, records):
            records._compute_field_value(self)
    except Exception:
        for field in fields:
            if field.store:
                env.add_to_compute(field, records)
        raise
```

Сначала поле **снимают с очереди**, потом считают. Если этого не сделать, чтение старого значения внутри compute вызовет `_read` → `flush` → снова `recompute` того же поля — бесконечная рекурсия. Если compute упал, id возвращают в `tocompute` и пробрасывают исключение. Во время вызова запись защищена `protecting`: зависимости, которые compute сам трогает, не поставят это же поле в очередь заново. `_compute_field_value` (\~4960) — это `determine(field.compute, self)` плюс `_validate_fields` для stored, у которых в `_ids` есть реальные id.

Полный flush транзакции — `Environment.flush_all` / `_recompute_all` (\~368–390). Оба крутятся до неподвижной точки, максимум `MAX_FIXPOINT_ITERATIONS = 10` (`environments.py`, \~37): пересчёт одного поля может пометить другое, запись dirty может снова потребовать compute. Если за 10 кругов очередь или dirty не опустели — warning в лог, не исключение.

## 6. Как `write` / `_create` / `unlink` вызывают `modified`

В `write` (\~4446–4490) это выглядит так:

```python
# protect fields being written against recomputation
with env.protecting(protected, self):
    # Determine records depending on values. When modifying a relational
    # field, you have to recompute what depends on the field's values
    # before and after modification.  This is because the modification
    # has an impact on the "data path" between a computed field and its
    # dependency.  Note that this double call to modified() is only
    # necessary for relational fields.
    #
    # It is best explained with a simple example: consider two sales
    # orders SO1 and SO2.  The computed total amount on sales orders
    # indirectly depends on the many2one field 'order_id' linking lines
    # to their sales order.  Now consider the following code:
    #
    #   line = so1.line_ids[0]      # pick a line from SO1
    #   line.order_id = so2         # move the line to SO2
    #
    # In this situation, the total amount must be recomputed on *both*
    # sales order: the line's order before the modification, and the
    # line's order after the modification.
    self.modified(fnames_modifying_relations, before=True)

    ...
    for field, value in sorted(field_values, key=lambda item: item[0].write_sequence):
        field.write(self, value)

    # determine records depending on new values
    #
    # Call modified after write, because the modified can trigger a
    # search which can trigger a flush which can trigger a recompute
    # which remove the field from the recompute list while all the
    # values required for the computation could not be yet in cache.
    # e.g. Write on ``name`` of ``res.partner`` trigger the recompute of
    # ``display_name``, which triggers a search on child_ids to find the
    # childs to which the display_name must be recomputed, which
    # triggers the flush of ``display_name`` because the _order of
    # res.partner includes display_name. The computation of display_name
    # is then done too soon because the parent_id was not yet written.
    self.modified(vals)
```

`fnames_modifying_relations` собирают через `registry.is_modifying_relations(field)` (\~698): поле само реляционное, либо у него есть inverses, либо то же верно для кого-то из `get_dependent_fields`. Для таких полей нужен снимок «кто зависел по старым связям». Обычный `Char` в этот список не попадает — ему достаточно одного `modified(vals)` после `field.write`.

Порядок «сначала все `field.write`, потом `modified(vals)`» тоже не случаен: `modified` может спровоцировать search → flush → `_recompute_field`, и если часть vals ещё не записана, compute увидит смесь старого и нового. Пример из комментария: `name` и `parent_id` на `res.partner`, `_order` содержит `display_name`.

Чуть выше (\~4438–4444) есть ещё один вызов `_recompute_recordset`: если пишут только часть полей из одной compute-функции (`field_computed`), остальные stored-соседи из `protected`, которых нет в `vals`, досчитывают **до** записи, чтобы inverse/защита не оставили их в противоречивом состоянии.

В `_create` (\~4936–4953) после INSERT:

```python
with self.env.protecting(protected):
    records.modified(self._fields, create=True)
    if other_fields:
        ...
        records.modified([field.name for field in other_fields], create=True)
```

`create=True` как раз отключает рёбра many2one в `_modified_triggers`. В `unlink` (\~4221–4236) наоборот: сначала записи снимают со всех очередей `tocompute` (чтобы не считать уже удаляемое), делают `flush_all()`, затем под `protecting` вызывают `modified(self._fields, before=True)` — dependents (суммы, агрегаты) помечают по связям, которые ещё существуют, и только потом исполняют `DELETE`.

## 7. Коротко: ключевые механизмы

- `transaction.tocompute` — общая на транзакцию очередь `{Field: ids}`. В неё `add_to_compute` кладёт только stored compute; остальное `modified` инвалидирует в кэше.
- `modified` не считает значения. Он обходит дерево триггеров, вычитает `protected`, для stored compute наполняет `tomark`, для остальных вызывает `_invalidate_cache`.
- `before=True`: пометки копят локально и вливают в очередь в конце, чтобы flush посреди обхода не посчитал поле до изменения. `before=False`: id попадают в `tocompute` сразу.
- `_modified` фильтрует дерево своим `select`, затем ходит по нему на `sudo()` и `active_test=False`. При `create=True` рёбра `many2one` / `many2one_reference` пропускают.
- Пересчёт стартует с flush: `flush_model` → `_recompute_model` → `_recompute_field` → `Field.recompute`. New-записи при flush не считают. Батч — `expand_ids` + `PREFETCH_MAX` (1000).
- `compute_value` снимает поле с очереди **до** вызова compute и оборачивает его в `protecting`. Иначе чтение старого значения ушло бы в рекурсивный flush того же поля. При исключении id возвращают в очередь.
- `write` для реляционных полей вызывает `modified` дважды (старые и новые связи). `modified(vals)` идёт после всех `field.write`, чтобы промежуточный flush не посчитал compute по неполным vals.
- `flush_all` / `_recompute_all` крутят пересчёт и запись dirty до неподвижной точки, не больше 10 итераций.

## 8. Практическое задание (локальный Odoo 19, `odoo-bin shell`)

Пункты 1–2 можно сделать на стандартной базе. Для 3–5 нужен короткий тестовый модуль.

1. **Очередь после `modified`, без `write`.** Возьмите партнёра и вызовите `modified` сами — так можно увидеть пометки, не перемешивая их с побочными flush внутри `write`:

```python
partner = env['res.partner'].search([('type', '=', 'contact')], limit=1)
display = env['res.partner']._fields['display_name']
print('store/compute', display.store, bool(display.compute))
print('до', env.transaction.tocompute.get(display))
partner.modified(['name'])
pending = [(f.model_name, f.name, len(ids))
           for f, ids in env.transaction.tocompute.items()
           if partner.id in ids]
print('поля на этом id:', pending[:20], 'всего', len(pending))
print('display_name в очереди?', partner.id in (env.transaction.tocompute.get(display) or ()))
```

Снимите пометки аккуратно: `env.flush_all()`. После flush `display_name` ещё в `tocompute`? Если нет — кто его посчитал? (Свяжите с `flush_model` → `_recompute_field`.)

2. **Инвалидация, а не очередь.** Найдите на `res.partner` нехранимый compute (например, проверьте `field.store` у нескольких полей с `field.compute`). Снова вызовите `partner.modified(['name'])` и убедитесь: это поле **не** появляется в `tocompute` (иначе сработал бы `assert` в `add_to_compute`). Если значение было в кэше до вызова — после него его там уже нет (`field._get_cache(partner.env)` / чтение через `with_context` так, чтобы не сразу пересчитать, или сравнение `id in field._get_all_cache_ids(env)` до и после). Это ветка `_invalidate_cache` в `modified`.
3. **Двойной `modified` при смене many2one.** Модуль `x_lesson16`, модели `x.lesson16.order` / `x.lesson16.line`: у строки `order_id`, `amount`; у заказа stored `total` с `@api.depends('line_ids.amount', 'line_ids.order_id')`. Создайте два заказа, перенесите строку:

```python
Line = env['x.lesson16.line']
line = Line.search([], limit=1)
old, new = line.order_id, env['x.lesson16.order'].search([('id', '!=', line.order_id.id)], limit=1)
line.order_id = new
env.flush_all()
print(old.total, new.total)
```

Оба итога должны измениться. Затем в отладчике или временным `print` внутри своего `write` / логированием `env.transaction.tocompute` сравните состав очереди сразу после `modified(..., before=True)` и после `modified(vals)`. Почему без первого вызова «старый» заказ остался бы с неверным итогом?

4. **`create=True` и ребро many2one.** На той же модели создайте новую строку `Line.create({'order_id': order.id, 'amount': 10})`. До `flush_all` посмотрите, попал ли заказ в `tocompute` для `total`. Теперь сравните с ситуацией, когда строка уже существовала и вы только написали `line.order_id = order`. Если при create итог всё же помечается — по какому ребру дерева (не many2one, а например inverse `line_ids` со стороны заказа, которое `create` как раз не пропускает)? Проверьте деревом из урока 15: `env.registry.get_field_trigger_tree(Line._fields['order_id'])`.
5. **Ранний пересчёт и `remove_to_compute`.** На модели с двумя stored compute, которые зависят друг от друга или от одних и тех же полей, поставьте в compute лог и намеренно прочитайте «своё» поле в начале метода (`for rec in self: rec.field`). Без снятия с очереди в `compute_value` это ушло бы в рекурсию через flush. Наблюдайте: метод вызывается один раз, в логах нет повторного входа. Затем (на копии базы) временно закомментировать цикл `remove_to_compute` нельзя в стандартном коде — вместо этого объясните по исходнику, что произойдёт, и подтвердите вторую половину эксперимента: бросьте исключение из compute и проверьте, что после перехвата id снова лежит в `tocompute`.

## 9. Вопросы уровня эксперта

1. В `write` для переноса строки заказа (`line.order_id = so2`) вызываются два `modified`. Что именно находит первый (`before=True`) и что — второй? Зачем в режиме `before` пометки копят в локальном `tomark`, а не пишут сразу в `transaction.tocompute`? Что сломалось бы, если бы `modified(vals)` вызывали *до* цикла `field.write`, а не после? Опишите это на примере `display_name` / `parent_id` из комментария в исходнике.
2. `_modified` обходит дерево на `self.sudo().with_context(active_test=False)`. Какие записи потерялись бы без каждого из этих двух изменений окружения? Свяжите ответ с тем, что обход может делать `search` и читать inverse, а сам compute потом, возможно, идёт через `compute_sudo`.
3. Почему `add_to_compute` делает `assert field.store and field.compute`, а нехранимый compute в `modified` только инвалидируют? В каком случае нехранимое поле всё-таки окажется в дереве, которое строит `_modified` (посмотрите `select`), и что с ним произойдёт на шаге «mark / invalidate»?
4. `compute_value` вызывает `remove_to_compute` *до* `records._compute_field_value(self)`. Какой цикл это разрывает? Что будет, если compute упадёт исключение — и зачем тогда нужен ещё и `protecting(fields, records)` вокруг вызова?
5. `_recompute_field` делает `self.browse(tuple(id_ for id_ in ids if id_))` и не считает new-записи. Когда тогда считается stored compute на `new()`? Чем `_recompute_model` (из `flush_model`) отличается от `_recompute_recordset` (из `flush_recordset`) по набору id, и почему `flush_all` после `_recompute_all` ещё раз вызывает `flush_model()` в цикле до 10 итераций?
