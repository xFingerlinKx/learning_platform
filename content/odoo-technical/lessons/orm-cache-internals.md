---
title: Кэш ORM изнутри — Field.__get__/__set__, _get_cache и depends_context
slug: orm-cache-internals
direction: odoo-technical
module: orm-core
order: 30
level: advanced
kind: lesson
est_minutes: 20
summary: 'Как устроен кэш полей: _get_cache, ключ кэша и depends_context, построчный разбор Field.__get__ и __set__, dirty-флаг и переводимые поля.'
outcomes:
- Структура кэша поля и вычисление ключа через depends_context
- Построчный разбор Field.__get__ и Field.__set__
- Роли _update_cache, _insert_cache и флага dirty
- Как хранимый compute, переводимые поля и остаток класса Cache вписаны в кэш
prerequisites: []
tags:
- orm
- cache
- fields
- depends-context
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/orm/fields.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py
- title: odoo/orm/environments.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/environments.py
- title: odoo/orm/fields_textual.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields_textual.py
- title: odoo/orm/fields_relational.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields_relational.py
- title: odoo/orm/decorators.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/decorators.py
- title: odoo/orm/registry.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/orm/fields.py`, `odoo/orm/environments.py`, `odoo/orm/fields_textual.py`, `odoo/orm/fields_relational.py`, `odoo/orm/decorators.py`, `odoo/orm/registry.py`, `odoo/orm/models.py`.
:::

## 1. Тема и зачем она нужна

В уроке 7 мы выяснили, что кэш живёт в `Transaction` и общий для всех окружений одной транзакции. Сегодня спускаемся на уровень ниже: что именно происходит, когда вы пишете `record.name` или `record.name = 'x'`. В 19.0 здесь большая перестройка: вся логика кэша переехала **в сам `Field`** (`_get_cache`, `_update_cache`, `_insert_cache`, `_invalidate_cache`), а класс `Cache` остался тонкой обёрткой, у которой половина методов выдаёт `DeprecationWarning`.

Где это важно в реальных проектах:

- Кастомный код и сторонние модули, которые трогали `env.cache.set(...)`, `env.cache.get_records_different_from(...)` или `cache.patch(...)`, при миграции на 19 начинают сыпать предупреждениями, а часть из них меняет смысл.
- Поле с `@api.depends_context` хранится в кэше **отдельно на каждую комбинацию значений ключей контекста**. Если ключ выбран неудачно, кэш раздувается или, наоборот, вы получаете чужое значение.
- Нехранимый compute считается не для одной записи, а для **всей пачки prefetch**. Отсюда и выигрыш в скорости, и неожиданные `AccessError`/`MissingError`.
- Присваивание `record.field = value` на реальной записи — это полноценный `write()`, а на новой (`NewId`) записи или на записи «под защитой» (`protecting`) — только запись в кэш.

## 2. Как устроен кэш поля: `_get_cache`

Начнём с главного метода. Любой доступ к кэшу поля в 19.0 идёт через него.

```python
# odoo/orm/fields.py
def _get_cache(self, env: Environment) -> MutableMapping[IdType, typing.Any]:
    try:
        return env._field_cache_memo[self]
    except KeyError:
        field_cache = self._get_cache_impl(env)
        env._field_cache_memo[self] = field_cache
        return field_cache

def _get_cache_impl(self, env: Environment) -> MutableMapping[IdType, typing.Any]:
    cache = env.transaction.field_data[self]
    if self in env._field_depends_context:
        cache = cache.setdefault(env.cache_key(self), {})
    return cache
```

Построчно:

1. `env._field_cache_memo` — это `functools.cached_property` в `Environment`, который возвращает обычный `{}` (в коде прямо написано: «Memo for `Field._get_cache(env)`. Do not use it.»). То есть **у каждого окружения свой memo** «поле → словарь `{id: значение}`». Повторный доступ к полю в том же env — один поиск в dict, без вычисления ключа контекста.
2. При промахе вызывается `_get_cache_impl`. `transaction.field_data` — общий для транзакции `defaultdict` (урок 7): `field_data[self]` создаёт словарь поля при первом обращении.
3. Если поле зависит от контекста (`self in env._field_depends_context`, это тоже `cached_property`, который ссылается на `registry.field_depends_context`), то внутри `field_data[field]` лежит ещё один уровень: `{cache_key: {id: value}}`. Метод выбирает (или создаёт) словарь для текущего ключа.

Итог по структуре:

```python
# обычное поле
transaction.field_data[field] = {id: value, ...}
# поле с depends_context
transaction.field_data[field] = {(ключ1, ключ2, ...): {id: value, ...}, ...}
```

Важная деталь: memo **надо сбрасывать**, когда кэш целиком выбрасывается, иначе окружение держало бы ссылку на старый словарь. Это делает `Transaction.invalidate_field_data()`:

```python
# odoo/orm/environments.py
def invalidate_field_data(self) -> None:
    self.field_data.clear()
    # reset Field._get_cache()
    for env in self.envs:
        with suppress(AttributeError):
            del env._field_cache_memo
```

Отсюда комментарий в `__get__`: «cache could have been entirely invalidated by compute» — после compute метод заново вызывает `self._get_cache(env)`, а не использует старую ссылку.

## 3. Ключ кэша: `cache_key` и откуда берётся `depends_context`

```python
# odoo/orm/environments.py
def cache_key(self, field: Field) -> typing.Any:
    def get(key, get_context=self.context.get):
        if key == 'company':
            return self.company.id
        elif key == 'uid':
            return self.uid if field.compute_sudo else (self.uid, self.su)
        elif key == 'lang':
            return get_context('lang') or None
        elif key == 'active_test':
            return get_context('active_test', field.context.get('active_test', True))
        elif key.startswith('bin_size'):
            return bool(get_context(key))
        else:
            val = get_context(key)
            if type(val) is list:
                val = tuple(val)
            try:
                hash(val)
            except TypeError:
                raise TypeError("Can only create cache keys from hashable values, ...") from None
            else:
                return val

    return tuple(get(key) for key in self.registry.field_depends_context[field])
```

Что здесь стоит запомнить:

- `'company'` берётся через `self.company.id`, а не из контекста напрямую. Свойство `env.company` (урок 7) проверяет `allowed_company_ids` без `su` и может бросить `AccessError` прямо **во время чтения поля из кэша**.
- `'uid'` даёт `(uid, su)`, но только `uid`, если у поля `compute_sudo=True`. Логика такая: если compute и так идёт под sudo, флаг `su` на результат не влияет.
- `'active_test'` по умолчанию берёт значение из `field.context` (контекст, объявленный на поле), иначе `True`.
- Для всех остальных ключей список превращается в кортеж, а нехешируемое значение (например, dict в контексте) даёт `TypeError` с понятным сообщением.

Откуда реестр знает ключи? В конце `Registry.setup_models` для каждого поля вызывается `field.get_depends(model)`:

```python
# odoo/orm/registry.py
for field in model._fields.values():
    depends, depends_context = field.get_depends(model)
    self.field_depends[field] = tuple(depends)
    self.field_depends_context[field] = tuple(depends_context)
```

А сам `get_depends` собирает ключи из трёх источников:

```python
# odoo/orm/fields.py (Field.get_depends, сокращено)
if self.related:
    ...
    for field_name in self.related.split('.'):
        field_model = model.env[field_model_name]
        field = field_model._fields[field_name]
        depends_context.extend(field.get_depends(field_model)[1])
        field_model_name = field.comodel_name
    depends_context = tuple(unique(depends_context))
    return [self.related], depends_context
...
depends_context = list(self._depends_context or ())
for func in funcs:
    deps = getattr(func, '_depends_context', ())
    ...
    depends_context.extend(getattr(func, '_depends_context', ()))
```

1. Явный параметр поля `depends_context=...` (в `_setup_attrs__` он переименовывается в `_depends_context`).
2. Декоратор `@api.depends_context(...)` на compute-методе. В `decorators.py` это просто `attrsetter('_depends_context', args)`. Ключи собираются **со всех методов по MRO** (`resolve_mro`), так что переопределение compute в наследнике добавляет ключи, а не заменяет их.
3. **Related-поля наследуют ключи всех полей цепочки.** `related='product_id.price'` к полю с `depends_context('pricelist')` тоже становится контекстно-зависимым, хотя вы ничего такого не писали.

И ещё один неочевидный источник — `company_dependent`:

```python
# odoo/orm/fields.py (_setup_attrs__)
if attrs.get('company_dependent'):
    ...
    attrs['prefetch'] = attrs.get('prefetch', 'company_dependent')
    attrs['_depends_context'] = ('company',)
```

Любое company-dependent поле автоматически получает `depends_context=('company',)` и свою prefetch-группу.

## 4. Чтение: `Field.__get__` построчно

Поле — это дескриптор, так что `record.name` вызывает `Field.__get__(record)`. Разберём по частям.

```python
# odoo/orm/fields.py
def __get__(self, record: BaseModel, owner=None) -> T:
    if record is None:
        return self         # the field is accessed through the owner class

    env = record.env
    if not (env.su or record._has_field_access(self, 'read')):
        record._check_field_access(self, 'read')

    record_len = len(record._ids)
    if record_len != 1:
        if record_len:
            record.ensure_one()
            assert False, "unreachable"
        # null record -> return the null value for this field
        value = self.convert_to_cache(False, record, validate=False)
        return self.convert_to_record(value, record)
```

- Доступ через класс (`ResPartner.name`) возвращает сам объект `Field`.
- Проверка `groups` на поле делается **до** кэша и только без `su`. Значит, даже если значение уже лежит в общем кэше (его прочитал sudo-код), пользователь без группы получит `AccessError`.
- Пустой recordset даёт «нулевое» значение поля (`False`, пустой recordset для relational), несколько записей дают ошибку `ensure_one`.

```python
    if self.compute and self.store:
        # process pending computations
        self.recompute(record)

    record_id = record._ids[0]
    field_cache = self._get_cache(env)
    try:
        value = field_cache[record_id]
        return self.convert_to_record(value, record)
    except KeyError:
        pass
```

- Для хранимого compute сначала обрабатывается очередь `tocompute` (см. §7). Это и есть «ленивый» пересчёт: значение пересчитывается при чтении, а не при `write` зависимости.
- Быстрый путь — попадание в кэш. Обратите внимание: `KeyError` может бросить и `convert_to_record`. Для переводимого поля, когда в кэше лежит dict языков без нужного, `convert_to_record` делает `value[lang]` — в коде прямо стоит комментарий «raise a KeyError for the **get** function».

Дальше в коде есть подробный комментарий-таблица поведения при промахе. Ветки такие.

**Ветка 1. Реальная запись, хранимое поле: чтение из БД.**

```python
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

`_to_prefetch` берёт `record._prefetch_ids`, отбрасывает уже закэшированные id и обрезает до `PREFETCH_MAX`:

```python
def _to_prefetch(self, record: ModelType) -> ModelType:
    ids = expand_ids(record.id, record._prefetch_ids)
    field_cache = self._get_cache(record.env)
    prefetch_ids = (id_ for id_ in ids if id_ not in field_cache)
    return record.browse(itertools.islice(prefetch_ids, PREFETCH_MAX))
```

`_fetch_field` (в `models.py`) читает не одно поле, а все поля с тем же значением атрибута `prefetch`, к которым у пользователя есть доступ по `groups`, если в контексте не выключено `prefetch_fields`. Если пачка упала с `AccessError` (record rules запретили часть записей), идёт повторная попытка только для одной записи. Если и после этого значения нет, значит строки в БД нет: `MissingError`.

**Ветка 2. Новая запись с `_origin`** (форма редактирования, onchange): значение берётся из `rec._origin[self.name]` для всей пачки и кладётся в кэш через `_update_cache`. Исключение — хранимые compute-поля с `readonly=True`: они пересчитываются (ветка 3).

**Ветка 3. Compute.**

```python
    elif self.compute:
        if env.is_protected(self, record):
            value = self.convert_to_cache(False, record, validate=False)
            self._update_cache(record, value)
        else:
            recs = record if self.recursive else self._to_prefetch(record)
            try:
                self.compute_value(recs)
                fallback_single = False
            except (AccessError, MissingError):
                fallback_single = True
            if fallback_single:
                self.compute_value(record)
                recs = record

            missing_recs_ids = tuple(self._cache_missing_ids(recs))
            if missing_recs_ids:
                missing_recs = record.browse(missing_recs_ids)
                if self.readonly and not self.store:
                    raise ValueError(f"Compute method failed to assign {missing_recs}.{self.name}")
                false_value = self.convert_to_cache(False, record, validate=False)
                self._update_cache(missing_recs, false_value)

            field_cache = self._get_cache(env)
            value = field_cache[record_id]
```

Пять вещей, которые часто удивляют даже опытных:

1. Если поле сейчас «под защитой» (его как раз вычисляют), чтение возвращает `False`, а не запускает compute рекурсивно.
2. Compute вызывается **на всей пачке prefetch**, не на одной записи. Только поля с `recursive=True` считаются по одной записи.
3. Если пачка упала с `AccessError` или `MissingError`, compute повторяется только для текущей записи.
4. Если compute не присвоил значение части записей, то для `readonly` нехранимого поля это `ValueError("Compute method failed to assign ...")`, а для остальных в кэш молча кладётся `False`.
5. После compute `field_cache` берётся заново: compute мог вызвать `invalidate_all()`.

**Ветка 4.** Delegate many2one (`_inherits`) на новой записи создаёт новую родительскую запись через `new()` с унаследованными значениями.

**Ветка 5. Значение по умолчанию.** Сначала в кэш кладётся «нулевое» значение, и только потом вызывается `default_get`. В коде объяснено зачем: конвертация x2many-команд вроде `[(Command.LINK, id)]` читает текущее значение поля, и без начального значения получилась бы бесконечная рекурсия.

## 5. Запись: `Field.__set__` и `Field.write`

```python
# odoo/orm/fields.py
def __set__(self, records: BaseModel, value) -> None:
    protected_ids = []
    new_ids = []
    other_ids = []
    for record_id in records._ids:
        if record_id in records.env._protected.get(self, ()):
            protected_ids.append(record_id)
        elif not record_id:
            new_ids.append(record_id)
        else:
            other_ids.append(record_id)

    if protected_ids:
        # records being computed: no business logic, no recomputation
        protected_records = records.__class__(records.env, tuple(protected_ids), records._prefetch_ids)
        self.write(protected_records, value)

    if new_ids:
        # new records: no business logic
        new_records = records.__class__(records.env, tuple(new_ids), records._prefetch_ids)
        with records.env.protecting(records.pool.field_computed.get(self, [self]), new_records):
            if self.relational:
                new_records.modified([self.name], before=True)
            self.write(new_records, value)
            new_records.modified([self.name])
        ...

    if other_ids:
        # base case: full business logic
        records = records.__class__(records.env, tuple(other_ids), records._prefetch_ids)
        write_value = self.convert_to_write(value, records)
        records.write({self.name: write_value})
```

Один и тот же оператор `=` делает три разные вещи:

| Чьи id | Что происходит | Бизнес-логика `write()` |
| --- | --- | --- |
| Защищённые (внутри compute этого поля) | `Field.write`: только кэш и флаг dirty | нет |
| Новые (`NewId`) | `Field.write`  • `modified` под `protecting` | нет |
| Реальные | `convert_to_write`  • `records.write({...})` | да: переопределения `write`, проверки прав, триггеры |

Именно поэтому присваивание внутри compute-метода не вызывает ваш переопределённый `write()` и не пересчитывает поле повторно, а присваивание в обычном методе вызывает.

Теперь сам `Field.write` (его же вызывает `BaseModel.write` для каждого поля, отсортировав их по `write_sequence`):

```python
def write(self, records: BaseModel, value: typing.Any) -> None:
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

- Явная запись значения отменяет запланированный пересчёт этого поля для этих записей.
- `_filter_not_equal` отбрасывает записи, у которых в кэше **уже то же самое** значение. Для них ничего не становится dirty, и в БД не пойдёт UPDATE. Обратная сторона: если кэш устарел относительно БД (кто-то писал сырым SQL и не инвалидировал кэш), запись «того же» значения может молча потеряться.

## 6. `_update_cache`, `_insert_cache` и флаг dirty

```python
def _update_cache(self, records: BaseModel, cache_value: typing.Any, dirty: bool = False) -> None:
    env = records.env
    field_cache = self._get_cache(env)
    for id_ in records._ids:
        field_cache[id_] = cache_value

    # dirty only makes sense for stored column fields
    if self.column_type and self.store:
        if dirty:
            env._field_dirty[self].update(id_ for id_ in records._ids if id_)
        else:
            dirty_ids = env._field_dirty.get(self)
            if dirty_ids and not dirty_ids.isdisjoint(records._ids):
                _logger.error(
                    "Field._update_cache() updating the value on %s.%s where dirty flag is already set",
                    records, self.name, stack_info=True,
                )
```

- Dirty имеет смысл только для хранимых полей **с колонкой** (`column_type`). Для one2many/many2many (колонки нет) и нехранимых полей флага нет.
- `NewId` никогда не попадает в dirty (`if id_`): у новой записи нечего сбрасывать в БД.
- Перезаписать dirty-значение без `dirty=True` — ошибка программиста. В 19.0 это **лог ERROR со стектрейсом**, а не исключение. Кстати, docstring обёртки `Cache.set` до сих пор говорит «raises an exception» — код с этим не совпадает, верить нужно коду.

`_insert_cache` — противоположность: он кладёт значения только туда, где их ещё нет.

```python
def _insert_cache(self, records: BaseModel, values: Iterable) -> None:
    field_cache = self._get_cache(records.env)
    collections.deque(map(field_cache.setdefault, records._ids, values), maxlen=0)
```

Это то, чем ORM заполняет кэш после SELECT при fetch: если в кэше уже лежит изменённое, но ещё не сброшенное значение, прочитанное из БД его не затрёт. Трюк с `deque(map(...), maxlen=0)` — цикл на C, комментарий в коде говорит, что это примерно на 15% быстрее обычного `for`. В 19.0 `Cache.insert_missing` прямо пишет: «Since 19.0, use Field.\_insert\_cache».

## 7. Хранимый compute: `recompute` и `compute_value`

```python
def recompute(self, records: BaseModel) -> None:
    to_compute_ids = records.env.transaction.tocompute.get(self)
    if not to_compute_ids:
        return
    ...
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

При чтении одной записи пересчитываются до `PREFETCH_MAX` записей **из очереди `tocompute`** (не из prefetch!). `apply_except_missing` при `MissingError` пересчитывает только существующие записи и снимает удалённые с очереди, иначе, как сказано в комментарии, они остались бы «to compute forever».

```python
def compute_value(self, records: BaseModel) -> None:
    env = records.env
    if self.compute_sudo:
        records = records.sudo()
    fields = records.pool.field_computed[self]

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

- `field_computed[self]` — все поля, которые считает **тот же метод**. Они снимаются с очереди и защищаются вместе.
- Снятие с очереди **до** вызова метода — защита от бесконечной рекурсии: если compute читает старое значение поля, `_read` делает flush, и без этого flush снова запустил бы compute.
- При исключении поля возвращаются в очередь, так что ошибка не «теряет» пересчёт.
- `env` берётся **до** `sudo()`: очередь и защита общие для транзакции, так что это не важно, а вот само вычисление идёт под sudo, если `compute_sudo=True`. Для хранимых compute это значение по умолчанию (`compute_sudo` по умолчанию равен `store`).

## 8. Переводимые поля: кэш как «вид» на dict языков

`BaseString` в `fields_textual.py` переопределяет `_get_cache_impl`:

```python
# odoo/orm/fields_textual.py
def _get_cache_impl(self, env):
    cache = super()._get_cache_impl(env)
    if not self.translate or env.context.get('prefetch_langs'):
        return cache
    lang = self.translation_lang(env)
    return LangProxyDict(self, cache, lang)
```

Для переводимого поля в `field_data` лежит `{id: {lang: value}}`, а `_get_cache` возвращает `LangProxyDict` — представление, которое по id отдаёт значение для одного языка. Поэтому `lang` **не является** ключом `depends_context`, и это закреплено проверкой в `_insert_cache`:

```python
assert self not in records.env._field_depends_context, f"translated field {self} cannot depend on context"
```

С `prefetch_langs=True` возвращается «сырой» словарь, и при fetch в кэш загружаются все установленные языки сразу. Отдельно обработаны `_cache_missing_ids` и `_to_prefetch`: даже с `prefetch_langs` текущий язык нужен всегда.

## 9. Что осталось от класса `Cache`

`env.cache` всё ещё существует (`Environment.cache` возвращает `transaction.cache`), но теперь это адаптер:

```python
# odoo/orm/environments.py
def _set_field_cache(self, model: BaseModel, field: Field) -> dict[IdType, typing.Any]:
    return field._get_cache(model.env)

def set(self, record, field, value, dirty=False) -> None:
    field._update_cache(record, value, dirty=dirty)

def insert_missing(self, records, field, values) -> None:
    warnings.warn("Since 19.0, use Field._insert_cache", DeprecationWarning)
    field._insert_cache(records, values)
```

С пометкой «Since 19.0» в коде предупреждения выдают `insert_missing`, `patch`, `patch_and_set`, `get_until_miss`, `get_records_different_from`, `get_dirty_fields`, `filtered_dirty_records`, `filtered_clean_records`, `has_dirty_fields`, `clear_dirty_field`. Полезным остался `Cache.check(env)`: он сверяет кэш с БД для хранимых колонок и пишет `Invalid cache: ...` в лог. Это хороший инструмент отладки, когда кто-то пишет в базу в обход ORM.

И про инвалидацию. `Field._invalidate_cache` для контекстно-зависимого поля чистит id **во всех ключах контекста** сразу:

```python
caches = cache.values() if self in env._field_depends_context else (cache,)
for field_cache in caches:
    if ids is None:
        field_cache.clear()
        continue
    for id_ in ids:
        field_cache.pop(id_, None)
```

`invalidate_model`/`invalidate_recordset` по умолчанию сначала делают flush, а `BaseModel._invalidate_cache` дополнительно сбрасывает (с flush) обратные поля из `field_inverses`.

## 10. Коротко: ключевые механизмы

- Кэш в 19.0 управляется методами `Field`: `_get_cache` → `_get_cache_impl` → `transaction.field_data[field]`, плюс отдельный memo на каждое окружение (`env._field_cache_memo`), который сбрасывает `invalidate_field_data`.
- Для полей из `registry.field_depends_context` появляется второй уровень `{cache_key: {id: value}}`. Ключи берутся из `depends_context=`, `@api.depends_context` всех compute-методов по MRO, цепочки related и автоматически `('company',)` для `company_dependent`.
- `cache_key`: `company` → `env.company.id` (возможен `AccessError`), `uid` → `(uid, su)` или только `uid` при `compute_sudo`; прочие значения должны быть хешируемыми.
- `__get__`: проверка `groups` → recompute для хранимого compute → кэш → при промахе fetch пачки prefetch / значение из `_origin` / compute пачки / default.
- `__set__`: защищённые и новые id — только кэш, реальные — полный `write()`. `Field.write` пропускает неизменённые значения и ставит dirty.
- `_update_cache` перезаписывает, `_insert_cache` не трогает уже существующие значения. Перезапись dirty без `dirty=True` даёт лог ERROR.
- Переводимые поля используют `LangProxyDict` и не могут зависеть от контекста. `Cache` — обёртка с массой deprecation-предупреждений.

## 11. Практическое задание (локальный Odoo 19, `odoo-bin shell`)

1. **Структура кэша.** Прочитайте `p = env['res.partner'].search([], limit=3); p.mapped('name')`. Выведите `type(env.transaction.field_data[p._fields['name']])` и его содержимое. Повторите с переводимым полем (например, `name` у `product.template`, если установлен `product`), сравните `p._fields['name']._get_cache(p.env)` и тот же вызов с `p.with_context(prefetch_langs=True).env`.
2. **depends\_context.** Найдите в реестре 3–5 полей с ключами: `[(f, k) for f, k in env.registry.field_depends_context.items() if k][:20]`. Выберите одно с `'company'` или `'uid'`, прочитайте его в двух окружениях (обычном и `sudo()` или `with_company(...)`) и выведите `env.transaction.field_data[field].keys()`.
3. **Пачка compute.** В своём тестовом модуле сделайте нехранимое compute-поле на `res.partner`, которое пишет в лог `len(self)`. Прочитайте его у первой записи из `search([], limit=50)` и у записи, полученной через `browse(id)`. Объясните разницу числом из лога.
4. **`__set__` три в одном.** Переопределите `write` в том же модуле с логом. Присвойте значение поля: реальной записи, записи из `env['res.partner'].new({...})` и (по желанию) внутри compute другого поля. Сколько раз вызвался ваш `write`?
5. **Dirty.** На реальной записи выполните `p.name = p.name` и проверьте `env.transaction.field_dirty.get(p._fields['name'])`. Затем `p.name = 'X'` и снова проверьте. После этого вызовите `p._fields['name']._update_cache(p, 'Y')` без `dirty=True` и найдите ERROR в логе.

Запишите вывод (числа и куски лога) — он понадобится для ответа.

## 12. Вопросы уровня эксперта

1. Почему `_get_cache` кэширует результат в `env._field_cache_memo`, а не в самом поле или в транзакции? Что бы сломалось, если бы `invalidate_field_data()` очищал `field_data`, но не удалял `_field_cache_memo` у окружений? Приведите конкретный сценарий с compute, вызывающим `invalidate_all()`.
2. Есть related-поле `partner_price = fields.Float(related='product_id.lst_price_ctx')`, где `lst_price_ctx` объявлено с `@api.depends_context('pricelist')`. Код вызывает `order_lines.mapped('partner_price')` в цикле, каждый раз с новым `with_context(pricelist=pl.id)`. Что происходит с кэшем `partner_price` и `lst_price_ctx`, и сколько compute-вызовов будет? Что изменится, если в контекст передать `pricelist=[pl.id]` или `pricelist={'id': pl.id}`?
3. В методе кнопки разработчик пишет `for line in self.line_ids: line.price_unit = line._get_price()` для 2 000 строк, а коллега переписывает это в `self.line_ids.write(...)` по группам с одинаковой ценой. Объясните по `__set__` и `Field.write`, в чём разница по SQL, вызовам `write()` и `modified`. Почему внутри compute того же цикла переопределённый `write` не вызвался бы вообще?
4. Нехранимое compute-поле с `readonly=True` в `__get__` иногда падает с `ValueError: Compute method failed to assign ...`, но только когда запись прочитана в составе большого списка, а не через `browse(id)`. Объясните по коду, при каких условиях это происходит (подсказка: `_to_prefetch`, `fallback_single`, ранний `return` или `continue` внутри цикла compute-метода) и как правильно писать такой compute.
5. Сторонний модуль после сырого `UPDATE` делает `env.cache.set(rec, field, new_value)`, чтобы «синхронизировать кэш». Чем это плохо в 19.0, если поле у записи уже dirty? Что будет при следующем flush? Как правильно поступить после сырого SQL, и чем помог бы `env.cache.check(env)`?
