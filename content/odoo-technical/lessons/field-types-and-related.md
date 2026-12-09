---
title: Типы полей и related как частный случай compute
slug: field-types-and-related
direction: odoo-technical
module: fields
order: 10
level: advanced
kind: lesson
est_minutes: 20
summary: 'Поле как дескриптор: _get_attrs, _column_type и convert_to_*, setup и setup_related, _compute_related, _inverse_related, _search_related и хранимый related.'
outcomes:
- Как поле устроено как дескриптор и как сливаются атрибуты через _get_attrs
- 'Из чего состоит тип поля: _column_type, falsy_value и конвертеры convert_to_*'
- Почему related — это обычный compute с готовыми compute, inverse и search
- Как работает хранимый related и быстрый путь при создании колонки
prerequisites: []
tags:
- orm
- fields
- related
- compute
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/orm/fields.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py
- title: odoo/orm/fields_numeric.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields_numeric.py
- title: odoo/orm/fields_textual.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields_textual.py
- title: odoo/orm/fields_misc.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields_misc.py
- title: odoo/orm/fields_selection.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields_selection.py
- title: odoo/orm/fields_relational.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields_relational.py
- title: odoo/orm/model_classes.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/model_classes.py
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/orm/fields.py`, `odoo/orm/fields_numeric.py`, `odoo/orm/fields_textual.py`, `odoo/orm/fields_misc.py`, `odoo/orm/fields_selection.py`, `odoo/orm/fields_relational.py`, `odoo/orm/model_classes.py`, `odoo/orm/models.py`. Номера строк — по состоянию ветки на момент подготовки урока (ветка живая, могут сдвинуться).
:::

## 1. Тема и зачем она нужна

Начинаем модуль 3 «Поля и пересчёт». Прежде чем разбирать `@api.depends`, триггеры и `modified`, нужно чётко понимать, **что такое поле в 19.0 как объект**: какие атрибуты у него появляются «сами», откуда берётся тип колонки, в каком формате значение живёт в кэше, и почему `related` — это не отдельный механизм, а **обычный compute с готовыми `compute` / `inverse` / `search`**.

Где это стреляет в реальных проектах:

- `related` поле неожиданно читается **в sudo** и показывает данные, которые пользователь не должен видеть (М4 «утечки через related»).
- `related` через one2many/many2many молча берёт **первую** запись.
- `related` поле нельзя сортировать/группировать, или поиск по нему внезапно возвращает записи с пустой связью.
- Хранимое `related` при установке модуля считается одним `UPDATE ... FROM`, а при изменении цепочки — уже через ORM-пересчёт.
- `Float` округляется **уже в кэше**, а `Integer` превращает `False` в `0` — отсюда «странные» значения в onchange.

## 2. Поле — дескриптор, который в конструкторе почти ничего не делает

`odoo/orm/fields.py`, `Field.__init__` (\~314):

```python
def __init__(self, string: str | Sentinel = SENTINEL, **kwargs):
    kwargs['string'] = string
    self._sequence = next(_global_seq)
    self._args__ = ReadonlyDict({key: val for key, val in kwargs.items() if val is not SENTINEL})
```

Построчно:

1. Первый позиционный аргумент — `string`.
2. `_sequence` — глобальный счётчик: порядок объявления полей в классе (по нему поля сортируются).
3. **Все параметры складываются в `_args__`** (`ReadonlyDict`), атрибутами они ещё не стали. Неуказанные параметры (`SENTINEL`) отбрасываются — так ORM отличает «не задано» от «задано `False`».

Регистрация типа — `__init_subclass__` (\~327):

```python
if cls.type:
    cls._by_type__.setdefault(cls.type, cls)

# compute class attributes to avoid calling dir() on fields
cls.related_attrs = []
cls.description_attrs = []
for attr in dir(cls):
    if attr.startswith('_related_'):
        cls.related_attrs.append((attr[9:], attr))
    elif attr.startswith('_description_'):
        cls.description_attrs.append((attr[13:], attr))
```

- `_by_type__` — словарь `type → класс` (`'char' → Char` и т. д.). `setdefault` значит: первый класс с данным `type` выигрывает (комментарий в `fields_misc.py` у `Id`: `type = 'integer'  # note this conflicts with Integer`).
- Для каждого класса **один раз** собираются списки атрибутов с префиксами `_related_` (что копировать в related-поле) и `_description_` (что отдавать клиенту в `fields_get`). Запомните `related_attrs` — вернёмся в §7.

### `__set_name__` — когда поле узнаёт своё имя (\~382)

```python
self.model_name = owner._name
self.name = name
if getattr(owner, 'pool', None) is None:  # models.is_model_definition(owner)
    # only for fields on definition classes, not registry classes
    self._module = owner._module
    owner._field_definitions.append(self)

if not self._args__.get('related'):
    self._direct = True
if self._direct or self._toplevel:
    self._setup_attrs__(owner, name)
    if self._toplevel:
        # free memory from stuff that is no longer useful
        self.__dict__.pop('_args__', None)
        if not self.related:
            # keep _base_fields__ on related fields for incremental model setup
            self.__dict__.pop('_base_fields__', None)
```

Это Python-хук: вызывается, когда класс с полем создаётся. Связь с уроком 3:

- **Direct**-поле — не-related поле из класса-определения; его можно настроить сразу и **разделять между registry**.
- **Toplevel**-поле — поле, положенное `add_field` на класс модели в registry (`field._toplevel = True` в `model_classes.add_field`, \~616). После настройки у него выбрасывается `_args__` ради памяти, но **related-поля сохраняют `_base_fields__`** — для инкрементальной перенастройки модели.
- Related-поле на классе-определении **не direct**: его базовая настройка пропускается, потому что related всегда пересоздаётся на уровне registry.

Когда поле переопределено в нескольких `_inherit`, `_setup` в `model_classes.py` (\~411) делает так:

```python
if len(fields_) == 1 and fields_[0]._direct and fields_[0].model_name == model_cls._name:
    model_cls._fields__[name] = fields_[0]
else:
    Field = type(fields_[-1])
    add_field(model_cls, name, Field(_base_fields__=tuple(fields_)))
```

Класс итогового поля — класс **последнего** определения; параметры всех определений будут слиты в `_get_attrs`.

## 3. `_get_attrs`: слияние параметров и неявные умолчания (\~414)

```python
for field in self._args__.get('_base_fields__', ()):
    if not isinstance(self, type(field)):
        # 'self' overrides 'field' and their types are not compatible;
        # so we ignore all the parameters collected so far
        attrs.clear()
        modules.clear()
        continue
    attrs.update(field._args__)
    ...
attrs.update(self._args__)
```

- Параметры собираются **по порядку переопределений**: поздние перекрывают ранние.
- Если тип поля сменили несовместимо (был `Char`, стал `Selection`), всё накопленное **выбрасывается** — старые `size`, `translate` и т. п. не протекут в новое поле.

Дальше — умолчания, которые важно знать наизусть:

```python
if name == 'state':
    # by default, `state` fields should be reset on copy
    attrs['copy'] = attrs.get('copy', False)
if attrs.get('compute'):
    # by default, computed fields are not stored, computed in superuser
    # mode if stored, not copied (unless stored and explicitly not
    # readonly), and readonly (unless inversible)
    attrs['store'] = store = attrs.get('store', False)
    attrs['compute_sudo'] = attrs.get('compute_sudo', store)
    if not (attrs['store'] and not attrs.get('readonly', True)):
        attrs['copy'] = attrs.get('copy', False)
    attrs['readonly'] = attrs.get('readonly', not attrs.get('inverse'))
if attrs.get('related'):
    # by default, related fields are not stored, computed in superuser
    # mode, not copied and readonly
    attrs['store'] = store = attrs.get('store', False)
    attrs['compute_sudo'] = attrs.get('compute_sudo', attrs.get('related_sudo', True))
    attrs['copy'] = attrs.get('copy', False)
    attrs['readonly'] = attrs.get('readonly', True)
```

| Параметр | обычный compute | related |
| --- | --- | --- |
| `store` | `False` | `False` |
| `compute_sudo` | `= store` (хранимый — в sudo, нехранимый — нет) | **`True`** (если не задан `related_sudo` / `compute_sudo`) |
| `copy` | `False`, кроме `store=True, readonly=False` | `False` |
| `readonly` | `not inverse` | `True` |

Ещё детали из того же метода:

- Поле с именем **`state`** по умолчанию `copy=False`.
- `precompute` без `compute`/`related` или без `store` — warning и сброс в `False`.
- `company_dependent` → `copy=False`, `index='btree_not_null'`, `prefetch='company_dependent'` (отдельная prefetch-группа), `_depends_context=('company',)`.
- `depends=` / `depends_context=` в параметрах поля сохраняются в `_depends` / `_depends_context`.
- `group_operator` → `DeprecationWarning` («Since Odoo 18 ... use 'aggregator'»).

`_setup_attrs__` (\~491) затем кладёт всё в `self.__dict__` и делает три вещи:

```python
# prefetch only stored, column, non-manual fields
if not self.store or not self.column_type or self.manual:
    self.prefetch = False

if not self.string and not self.related:
    # related fields get their string from their parent field
    self.string = (
        name[:-4] if name.endswith('_ids') else
        name[:-3] if name.endswith('_id') else name
    ).replace('_', ' ').title()

# self.default must be either None or a callable
if self.default is not None and not callable(self.default):
    value = self.default
    self.default = lambda model: value
```

- **Prefetch только у хранимых полей с колонкой** (связь с уроками 6–9): one2many, many2many, нехранимые compute и ручные поля в пакет `_fetch_query` не попадают.
- Метка `partner_id` → «Partner», `tag_ids` → «Tag»; **related метку не генерирует** — возьмёт у целевого поля.
- Статический `default` оборачивается в лямбду.
- Неизвестные параметры попадают в `_extra_keys__` и проверяются в `setup()` через `model._valid_field_parameter`; базовая реализация в `models.py` (\~479) разрешает только `related_sudo`. Иначе — warning «unknown parameter».

## 4. Тип поля = `_column_type` + `falsy_value` + конвертеры

У базового `Field` (\~250):

```python
type: str                           # type of the field (string)
relational: bool = False            # whether the field is a relational one
translate: bool = False             # whether the field is translated
is_text: bool = False               # whether the field is a text type in the database
falsy_value: T | None = None        # falsy value for comparisons (optional)
...
# Database column type (ident, spec) for non-company-dependent fields.
# Company-dependent fields are stored as jsonb (see column_type).
_column_type: tuple[str, str] | None = None
```

И итоговый тип колонки (\~780):

```python
@functools.cached_property
def column_type(self) -> tuple[str, str] | None:
    """ Return the actual column type for this field, if stored as a column. """
    return ('jsonb', 'jsonb') if self.company_dependent or self.translate else self._column_type
```

- Пара `(ident, spec)`: `ident` сравнивается с `udt_name` в `information_schema` (`update_db_column`, \~1140), `spec` идёт в `CREATE`/`ALTER COLUMN`.
- **Переводимые и company-dependent поля — `jsonb`**, независимо от типа.
- `None` → у поля нет колонки (one2many, many2many и т. п.), `update_db` сразу возвращает `False`.
- Это `cached_property`; в конце `setup()` вызывается `reset_cached_properties(self)` с комментарием «column\_type might be changed during Field.setup».

Сводная таблица по реальным классам:

| Класс (файл) | `type` | `_column_type` | `falsy_value` |
| --- | --- | --- | --- |
| `Integer` (`fields_numeric.py`) | `integer` | `('int4', 'int4')` | `0` |
| `Float` | `float` | property: `numeric`, если задан `digits`, иначе `('float8', 'double precision')` | `0.0` |
| `Monetary` | `monetary` | `('numeric', 'numeric')` | `0.0` |
| `Char` (`fields_textual.py`) | `char` | property: `('varchar', pg_varchar(self.size))` | `''` (от `BaseString`) |
| `Text`, `Html` | `text` / `html` | `('text', 'text')` | `''` |
| `Boolean` (`fields_misc.py`) | `boolean` | `('bool', 'bool')` | `False` |
| `Json` | `json` | `('jsonb', 'jsonb')` | — |
| `Selection` (`fields_selection.py`) | `selection` | `('varchar', pg_varchar())` | — |
| `Date` / `Datetime` (`fields_temporal.py`) | `date` / `datetime` | `('date', 'date')` / `('timestamp', 'timestamp')` | — |
| `Many2one` (`fields_relational.py`) | `many2one` | `('int4', 'int4')` | — |

Комментарий в `Float._column_type` объясняет выбор: «FLOAT8 type is still the default when there is no precision because it is faster for most operations». `digits=0` или `digits=False` (явно «falsy» digits) дают `NUMERIC` без фиксированной точности.

`falsy_value` — тот самый атрибут из урока 12: он определяет, когда `condition_to_sql` добавляет `OR ... IS NULL`. Теперь видно, у кого он есть: `Integer`, `Float`, `Monetary`, строковые поля и `Boolean`.

## 5. Четыре формата значения: `convert_to_*`

Значение поля существует в нескольких форматах, и класс поля отвечает за переходы между ними (`fields.py`, \~981–1082):

```javascript
write/create-формат ──convert_to_cache──▶ кэш ──convert_to_record──▶ record (то, что видит Python)
                                                          └─convert_to_read──▶ read()/JSON-RPC
кэш ──convert_to_column / get_column_update──▶ параметр SQL (flush, урок 11)
```

Базовые реализации тривиальны: `convert_to_cache` возвращает значение как есть, `convert_to_record` / `convert_to_read` превращают `None` в `False`. А `convert_to_write` собран из трёх других:

```python
def convert_to_write(self, value, record):
    cache_value = self.convert_to_cache(value, record, validate=False)
    record_value = self.convert_to_record(cache_value, record)
    return self.convert_to_read(record_value, record)
```

Самое интересное — в подклассах.

**Integer** (`fields_numeric.py`, \~35):

```python
def convert_to_cache(self, value, record, validate=True):
    if isinstance(value, dict):
        # special case, when an integer field is used as inverse for a one2many
        return value.get('id', None)
    return int(value or 0)
```

`False`/`None` в кэше Integer становятся `0`. Пустого целого в кэше просто не бывает.

**Float** (\~166):

```python
def convert_to_cache(self, value, record, validate=True):
    # apply rounding here, otherwise value in cache may be wrong!
    value = float(value or 0.0)
    digits = self.get_digits(record.env)
    return float_round(value, precision_digits=digits[1]) if digits else value
```

Округление по `digits` — **при записи в кэш**, ещё до БД. Если `digits='Product Price'` (строка), точность берётся из `decimal.precision` через `get_digits(env)` — то есть из БД.

**Строки** (`BaseString.convert_to_cache`, \~107): `False`/`None` → `None`, `bytes` декодируются, значение обрезается `s[:self.size]`.

**Many2one** (`fields_relational.py`, \~329):

```python
def convert_to_cache(self, value, record, validate=True):
    # cache format: id or None
    if type(value) is int or type(value) is NewId:
        id_ = value
    elif isinstance(value, BaseModel):
        if validate and (value._name != self.comodel_name or len(value) > 1):
            raise ValueError("Wrong value for %s: %r" % (self, value))
        id_ = value._ids[0] if value._ids else None
    elif isinstance(value, tuple):
        # value is either a pair (id, name), or a tuple of ids
        id_ = value[0] if value else None
    elif isinstance(value, dict):
        # return a new record (with the given field 'id' as origin)
        comodel = record.env[self.comodel_name]
        origin = comodel.browse(value.get('id'))
        id_ = comodel.new(value, origin=origin).id
    else:
        id_ = None
```

```python
def convert_to_record(self, value, record):
    # use registry to avoid creating a recordset for the model
    ids = () if value is None else (value,)
    prefetch_ids = PrefetchMany2one(record, self)
    return record.pool[self.comodel_name](record.env, ids, prefetch_ids)
```

- **В кэше many2one — голый `id` или `None`**, а не recordset. Recordset собирается при каждом чтении.
- Принимаются `int`, `NewId`, recordset (с проверкой модели и `len <= 1`), пара `(id, name)` из `read()`, `dict` (создаёт `new`-запись — путь onchange).
- `convert_to_record` вешает **`PrefetchMany2one(record, self)`** — ленивый набор id для prefetch по всем записям исходного prefetch-набора. Именно поэтому `order.partner_id.name` в цикле не даёт N+1 (урок 10).

## 6. `setup()` и ветка `setup_related` (\~526, \~604)

```python
def setup(self, model: BaseModel) -> None:
    if not self._setup_done:
        # validate field params
        for key in self._extra_keys__:
            if not model._valid_field_parameter(self, key):
                _logger.warning(...)
        if self.related:
            self.setup_related(model)
        else:
            self.setup_nonrelated(model)
        ...
        self._setup_done = True
        # column_type might be changed during Field.setup
        reset_cached_properties(self)
```

`setup_related` — главный фрагмент урока:

```python
# determine the chain of fields, and make sure they are all set up
field_seq = []
model_name = self.model_name
for name in self.related.split('.'):
    field = model.pool[model_name]._fields.get(name)
    if field is None:
        raise KeyError(
            f"Field {name} referenced in related field definition {self} does not exist."
        )
    if not field._setup_done:
        field.setup(model.env[model_name])
    field_seq.append(field)
    model_name = field.comodel_name

# check type consistency
if self.type != field.type:
    raise TypeError("Type of related field %s is inconsistent with %s" % (self, field))

self.related_field = field

# if field's setup is invalidated, then self's setup must be invalidated, too
model.pool.field_setup_dependents.add(field, self)

# determine dependencies, compute, inverse, and search
self.compute = self._compute_related
if self.inherited or not (self.readonly or field.readonly):
    self.inverse = self._inverse_related
if not self.store and all(f._description_searchable for f in field_seq):
    # allow searching on self only if the related field is searchable
    self.search = self._search_related
```

Построчно:

1. Путь `'a.b.c'` проходится по registry; каждое поле цепочки **рекурсивно настраивается**, если ещё не настроено (поэтому related на related работает в любом порядке объявления).
2. Нет поля → `KeyError` при загрузке registry. Типичная ошибка при удалении поля, на которое ссылается related в другом модуле.
3. **Тип related-поля обязан совпадать с типом конечного поля**: `fields.Char(related='partner_id.country_id')` → `TypeError`.
4. `field_setup_dependents` — если конечное поле перенастроят (например, при загрузке модуля, который его переопределил), related тоже перенастроится.
5. **`compute = _compute_related`** — с этого момента related для ORM — обычное compute-поле: тот же механизм кэша, `depends`, пересчёта и хранения.
6. **`inverse`** появляется, только если **и** само поле, **и** конечное поле не readonly (или это `_inherits`-поле). Значит, `readonly=False` на related ничего не даст, если конечное поле readonly.
7. **`search`** — только для **нехранимого** related, и только если **каждое** поле пути ищется (`_description_searchable` = `store or search`). Хранимому related search не нужен: он ищется по своей колонке.

Дальше — копирование атрибутов:

```python
# copy attributes from field to self (string, help, etc.)
for attr, prop in self.related_attrs:
    # check whether 'attr' is explicitly set on self (from its field
    # definition), and ignore its class-level value (only a default)
    if attr not in self.__dict__ and prop.startswith('_related_'):
        setattr(self, attr, getattr(field, prop))
```

- Копируется только то, что **не задано явно** в определении related (проверка по `self.__dict__`, а не `hasattr`, — классовое значение по умолчанию не считается).
- Набор зависит от класса: у всех — `comodel_name`, `string`, `help`, `groups`, `aggregator` (\~774); у `Float` — `_digits`, `_min_display_digits`; у строк — `translate`, у `Char` — `size`, `trim`; у `Html` — настройки санитайзера; у реляционных — `domain` и `context`.
- **`groups` копируется** — related на поле с `groups=` наследует ограничение, если вы не переопределили `groups` явно.
- `Selection.setup_related` (\~77) дополнительно делает `self.selection = lambda model: field._description_selection(model.env)` — список значений всегда берётся у исходного поля.
- `_related_domain` у реляционных (\~112) отбрасывает **строковый** домен (кроме `_inherits`): строковое выражение вычисляется в контексте другой модели и для related некорректно.

И особые случаи `_inherits`:

```python
if self.inherited:
    self.inherited_field = field
    if field.required:
        self.required = True
```

Откуда берутся такие поля — `model_classes._add_inherited_fields` (\~480):

```python
add_field(model_cls, name, field_cls(
    inherited=True,
    inherited_field=field,
    related=f"{parent_fname}.{name}",
    related_sudo=False,
    copy=field.copy,
    readonly=field.readonly,
    export_string_translation=field.export_string_translation,
))
```

То есть поля `res.partner` на `res.users` — это **related-поля `partner_id.<name>` с `related_sudo=False`**: комментарий в коде — «reading inherited fields should not bypass access rights». Обычный related по умолчанию читается в sudo, а `_inherits`-related — с правами пользователя.

## 7. `_compute_related`: обход «по полю», а не «по записи» (\~675)

```python
values = list(records)
for name in self.related.split('.')[:-1]:
    try:
        values = [next(iter(val := value[name]), val) for value in values]
    except AccessError as e:
        ...
        raise AccessError(env._(
            "%(previous_message)s\n\nImplicitly accessed through '%(document_kind)s' (%(document_model)s).",
            ...
        ))
# assign final values to records
for record, value in zip(records, values):
    record[self.name] = self._process_related(value[self.related_field.name], record.env)
```

Длинный комментарий над этим кодом объясняет главное: сначала для **всех** записей берётся первое звено (`a1.foo`, `a2.foo` — все `b` попадают в prefetch-набор), затем второе для всех — и `bar` читается **одним запросом** для всех `b`. Обход «запись за записью» вычитывал бы `bar` по одной записи.

Детали:

- `next(iter(val), val)` — **из x2many берётся первая запись** (а пустой recordset остаётся пустым). `related='line_ids.product_id'` молча показывает продукт первой строки.
- `AccessError` при обходе дополняется сообщением «Implicitly accessed through ...» — так пользователь видит, через какую модель произошёл доступ.
- Присваивание `record[self.name] = ...` внутри compute — обычная запись значения compute в кэш.
- В каком env это выполняется: `compute_sudo=True` (умолчание для related) означает, что ORM вызывает compute в sudo. Механику вызова compute (`_compute_field_value`, `compute_value`) разберём в следующих уроках модуля.
- `_process_related` в 19.0 — точка расширения «без преобразования по умолчанию»; переопределений в `odoo/orm/` я не нашёл (grep по файлам полей).
- `BaseString._compute_related` (`fields_textual.py`, \~48) — пример переопределения: при `edit_translations` в контексте вычисляет с `check_translations=True`.

Зависимости related — в `get_depends` (\~567):

```python
if self.related:
    if self._depends_context is not None:
        depends_context = self._depends_context
    else:
        depends_context = []
        field_model_name = model._name
        for field_name in self.related.split('.'):
            field_model = model.env[field_model_name]
            field = field_model._fields[field_name]
            depends_context.extend(field.get_depends(field_model)[1])
            field_model_name = field.comodel_name
        depends_context = tuple(unique(depends_context))
    return [self.related], depends_context
```

- `depends` related-поля — это **сам путь** `[self.related]`. Отсюда — триггеры пересчёта по всей цепочке (М3, следующие уроки).
- `depends_context` **собирается со всех полей пути**: related на company-dependent поле автоматически зависит от `company`.

## 8. `_inverse_related` и `_search_related`

```python
def _inverse_related(self, records: BaseModel) -> None:
    # store record values, otherwise they may be lost by cache invalidation!
    record_value = {record: record[self.name] for record in records}
    for record in records:
        target, field = self.traverse_related(record)
        # update 'target' only if 'record' and 'target' are both real or
        # both new (see `test_base_objects.py`, `test_basic`)
        if target and bool(target.id) == bool(record.id):
            target[field.name] = record_value[record]
```

- Значения **сначала сохраняются в dict**: запись в цель может инвалидировать кэш и «потерять» ещё не записанные значения.
- `traverse_related` идёт по пути, тоже беря первую запись x2many.
- Цель обновляется, только если **обе** записи настоящие или **обе** новые (`NewId`): onchange в форме не пишет в реальную запись в БД через related.
- Пустая цель (`partner_id` не задан) — запись молча пропускается.

```python
def _search_related(self, records: BaseModel, operator: str, value) -> DomainType:
    # Compute the new domain for ('x.y.z', op, value)
    # as ('x', 'any', [('y', 'any', [('z', op, value)])])
    # If the followed relation is a nullable many2one, we accept null
    # for that path as well.
    ...
    can_be_null = (  # (..., '=', False) or (..., 'not in', [truthy vals])
        (operator not in Domain.NEGATIVE_OPERATORS) == value_is_null
    )
    if operator in Domain.NEGATIVE_OPERATORS and not value_is_null:
        # we have a condition like 'not in' ['a']
        # let's call back with a positive operator
        return NotImplemented
    ...
    domain = Domain(field_seq[-1].name, operator, value)
    for field in reversed(field_seq[:-1]):
        domain = Domain(field.name, 'any!' if self.compute_sudo else 'any', domain)
        if can_be_null and field.type == 'many2one' and not field.required:
            domain |= Domain(field.name, '=', False)
    return domain
```

Связь с уроком 12:

1. Поиск по нехранимому related превращается в **цепочку `any`**, причём **`any!` при `compute_sudo`** — то есть без record rules комоделей (а значит, по уроку 12, для many2one — `LEFT JOIN`).
2. Отрицательный оператор с непустым значением (`not in ['a']`) → `NotImplemented`. В уроке 12 мы видели, что `_optimize_field_search_method` в этом случае пробует **положительный** оператор и инвертирует результат.
3. Поиск «пустого» значения (`= False`, или `not in` с непустыми значениями после инверсии) добавляет `OR many2one = False` для **необязательных many2one** в пути: запись без партнёра считается подходящей под `('partner_country_code', '=', False)`.

И SQL-путь для сортировки/группировки — `BaseModel._traverse_related_sql` (`models.py`, \~2895):

```python
assert field.related and not field.store
if not (self.env.su or field.compute_sudo or field.inherited):
    raise ValueError(f'Cannot convert {field} to SQL because it is not a sudoed related or inherited field')
...
for path_fname in path_fnames:
    path_field = model._fields[path_fname]
    if path_field.type != 'many2one':
        raise ValueError(f'Cannot convert {field} (related={field.related}) to SQL because {path_fname} is not a Many2one')
    model, alias = path_field.join(model, alias, query)
```

Нехранимый related можно превратить в SQL-выражение через **JOIN-ы**, только если путь состоит **из many2one** и поле sudo-related (или `_inherits`, или текущий env — su). Поэтому `_description_sortable` / `_description_groupable` (\~909, \~924) для такого поля пробуют построить SQL и ловят `ValueError` — так клиент узнаёт, можно ли сортировать по колонке.

## 9. Хранимый related: быстрый путь при создании колонки

`Field.update_db` (\~1094):

```python
# optimization for computing simple related fields like 'foo_id.bar'
if (
    not column
    and self.related and self.related.count('.') == 1
    and self.related_field.store and not self.related_field.compute
    and not (self.related_field.type == 'binary' and self.related_field.attachment)
    and self.related_field.type not in ('one2many', 'many2many')
):
    join_field = model._fields[self.related.split('.')[0]]
    if (
        join_field.type == 'many2one'
        and join_field.store and not join_field.compute
    ):
        model.pool.post_init(self.update_db_related, model)
        # discard the "classical" computation
        return False

return not column
```

```python
def update_db_related(self, model: BaseModel) -> None:
    """ Compute a stored related field directly in SQL. """
    ...
    model.env.cr.execute(SQL(
        """ UPDATE %(model_table)s AS x
            SET %(model_field)s = y.%(comodel_field)s
            FROM %(comodel_table)s AS y
            WHERE x.%(join_field)s = y.id """,
        ...
    ))
```

- Когда колонку **только что создали**, а related — простой `m2o.field` (одна точка, хранимый m2o и хранимое не-compute конечное поле, не x2many, не binary-attachment), значения заполняются **одним `UPDATE ... FROM`** в `post_init`, без ORM.
- Иначе `update_db` возвращает `True` («must be recomputed on existing rows») — значит, классический пересчёт через ORM на всех строках. Для таблицы с миллионами строк разница огромная: `'partner_id.country_id.code'` (две точки) уже идёт медленным путём.

## 10. Коротко: ключевые механизмы

- **Поле — дескриптор**: конструктор лишь сохраняет `_args__`; настройка в `__set_name__` / `_setup_attrs__` (direct/toplevel), полная — в `setup()`.
- **`_get_attrs` сливает переопределения** (несовместимый тип сбрасывает накопленное) и ставит умолчания: compute — `store=False`, `compute_sudo=store`, `readonly=not inverse`; related — `store=False`, `compute_sudo=True`, `copy=False`, `readonly=True`; поле `state` — `copy=False`.
- **Prefetch только у хранимых полей с колонкой**; `column_type` = `jsonb` для translate/company\_dependent, иначе `_column_type` класса.
- **Форматы значения**: `convert_to_cache` / `_record` / `_read` / `_column`; Integer `False` → `0`, Float округляется в кэше, many2one хранит `id`/`None` и собирает recordset с `PrefetchMany2one`.
- **related = compute + (inverse) + (search)**: `setup_related` проверяет тип, назначает `_compute_related`, `_inverse_related` (если обе стороны не readonly), `_search_related` (если нехранимый и путь ищется), копирует `_related_*` атрибуты, включая `groups`.
- **`_compute_related` обходит путь «по полю»** для максимального prefetch; из x2many берёт первую запись.
- **`_inherits`-поля — related с `related_sudo=False`**.
- **Поиск по related → `any`/`any!`** + `OR m2o = False` для пустых значений; SQL для сортировки/группировки — только через many2one.
- **Хранимый related `m2o.field`** при создании колонки заполняется одним `UPDATE ... FROM`.

## 11. Практическое задание (локальный Odoo 19, `odoo-bin shell`)

Создайте маленький модуль `x_lesson13` (или используйте существующий тестовый) с моделью-наследником `res.partner` и полями:

```python
from odoo import fields, models

class ResPartner(models.Model):
    _inherit = 'res.partner'

    x_country_code = fields.Char(related='country_id.code')
    x_country_code_stored = fields.Char(related='country_id.code', store=True)
    x_parent_country_code = fields.Char(related='parent_id.country_id.code', store=True)
    x_first_child_name = fields.Char(related='child_ids.name')
    x_ratio = fields.Float(digits=(16, 2))
```

1. **Атрибуты.** В shell: `f = env['res.partner']._fields['x_country_code']`. Выведите `f.compute`, `f.inverse`, `f.search`, `f.compute_sudo`, `f.readonly`, `f.copy`, `f.store`, `f.string`, `f.size`, `f.related_field`. Откуда взялся `string`? Почему `inverse` равен `None` (или нет)? Сравните с `x_country_code_stored`: есть ли у него `search`?
2. **Установка.** Установите модуль с `--log-level=debug_sql` на БД с партнёрами. Найдите в логе `UPDATE "res_partner" AS x SET ...` — для каких из двух хранимых полей он есть, а для какого значения считались иначе? Объясните по `update_db`.
3. **x2many.** Возьмите компанию с несколькими контактами: `p.x_first_child_name` против `p.child_ids.mapped('name')`. Что показало related и почему?
4. **Поиск.** `print(env['res.partner']._search([('x_country_code', '=', False)]))` и `print(env['res.partner']._search([('x_country_code', '=', 'BY')]))`. Где появилось `country_id IS NULL`? JOIN или подзапрос (вспомните `any!` и урок 12)?
5. **Float в кэше.** `p = env['res.partner'].new({'x_ratio': 1.23456})`; `p.x_ratio` — округлилось ли значение, хотя в БД ничего не писалось? Добавьте `fields.Integer` и присвойте ему `False` на `new`-записи: что вернёт чтение?
6. **`_inherits`.** `u = env['res.users']._fields['email']`. Выведите `u.inherited`, `u.related`, `u.compute_sudo`, `u.inherited_field`. Почему `compute_sudo` здесь отличается от обычного related?

## 12. Вопросы уровня эксперта

1. Обычный `fields.Char(related='partner_id.email')` и поле `email` на `res.users`, пришедшее из `_inherits`, — оба related. Чем они отличаются по `compute_sudo`, `inverse` и `required`, и где в коде это задаётся? Какой риск безопасности у первого варианта в портальном контроллере?
2. Вы объявили `amount = fields.Float(related='order_id.amount_total', readonly=False)`, но `amount_total` — readonly compute. Будет ли у поля `inverse`? Что произойдёт при `write({'amount': 10})` на уровне ORM (подумайте и о проверках readonly в `write`, если помните их; если нет — скажите, что именно надо проверить в коде)?
3. Почему `_compute_related` обходит путь «по полю для всех записей», а не «по записи»? Опишите, сколько SQL-запросов будет для 1000 строк заказа при `related='order_id.partner_id.country_id.code'` в обоих подходах (при условии, что всё хранимое и нет кэша).
4. По `_search_related`: для `x_parent_country_code` нехранимого варианта (`related='parent_id.country_id.code'`) напишите домен, в который превратится `('x', '=', False)`. Почему здесь добавляется `OR parent_id = False`, а для `('x', '=', 'BY')` — нет?
5. Добавили хранимое related `'partner_id.country_id.code'` на таблицу из 5 млн строк. Почему установка модуля медленная, а с `'partner_id.ref'` — быстрая? Как бы вы заполнили первое поле быстро в миграционном скрипте, и какой инвариант ORM нужно при этом соблюсти?
