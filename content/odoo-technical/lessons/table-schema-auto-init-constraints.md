---
title: Схема таблицы из кода — _auto_init, models.Constraint/Index и хуки модуля
slug: table-schema-auto-init-constraints
direction: odoo-technical
module: registry
order: 50
level: advanced
kind: lesson
est_minutes: 20
summary: 'Как ORM создаёт и обновляет таблицы: _auto_init, Field.update_db, models.Constraint, Index и UniqueIndex, ir.model.constraint, хуки модуля и init().'
outcomes:
- Как _auto_init и update_db создают колонки и выставляют NOT NULL
- Как объявлять ограничения и индексы через models.Constraint, Index и UniqueIndex в Odoo 19
- Когда ограничения применяются и почему они могут молча не примениться при -u
- Что класть в init(), а что в хуки модуля и как это отражается в ir.model.constraint
prerequisites: []
tags:
- orm
- postgresql
- schema
- constraints
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
status: published
updated: 2026-12-09
lang: ru
---

::: note
Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0).
:::

## 1. Тема и зачем она нужна

В уроке 4 мы смотрели, как registry отражается в каталог `ir_model*`. Но до отражения `init_models` делает самое важное: вызывает `_auto_init()` и `init()`, то есть **приводит схему PostgreSQL к коду**. Сегодня закрываем модуль 1 именно этим: таблицы, колонки, `NOT NULL`, SQL-ограничения и индексы, плюс хуки модуля. Зачем это в реальных проектах:

- При переезде на 19 `_sql_constraints` больше **не работает**: Odoo пишет warning, а ограничения в базе нет. Если не заметить лог, уникальность «тихо» пропадает.
- Добавили `required=True` на таблицу с миллионами строк, и `-u` внезапно идёт час: понятно почему, если знать `_init_column` и отложенный `SET NOT NULL`.
- Добавили `UNIQUE` на поле, где в проде уже есть дубли: модуль обновится, но ограничения не будет. Где искать строку в логе?
- DBA вручную пересоздал индекс, а Odoo его не трогает. Это не баг, это правило в `Index.apply_to_database`.
- `pre_init_hook`, `init()`, `post_init_hook` и миграции: что когда выполняется и куда класть DDL.

## 2. Где мы в `init_models`

Файл [`odoo/orm/registry.py`](https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py), полный порядок (в уроке 4 мы видели только середину):

```python
try:
    self._post_init_queue: deque[Callable] = deque()
    # (table1, column1) -> (table2, column2, ondelete, model, module)
    self._foreign_keys: dict[tuple[str, str], tuple[str, str, str, BaseModel, str]] = {}
    self._is_install: bool = install

    for model in models:
        model._auto_init()
        model.init()

    env['ir.model']._reflect_models(model_names)
    # ... ещё четыре _reflect_* (урок 4)

    while self._post_init_queue:
        func = self._post_init_queue.popleft()
        func()

    self.check_indexes(cr, model_names)
    self.check_foreign_keys(cr)

    env.flush_all()

    # make sure all tables are present
    self.check_tables_exist(cr)

finally:
    del self._post_init_queue
    del self._foreign_keys
    del self._is_install
```

1. `_post_init_queue`, `_foreign_keys`, `_is_install` живут только на время одного вызова (`finally: del`). `_is_install` = `update_operation == 'install'` из `load_module_graph`.
2. `_auto_init()` + `init()` для каждой модели: колонки, `NOT NULL`, `models.Constraint`/`Index`.
3. Отражение в `ir_*` (урок 4), затем очередь `post_init`: туда, в частности, попадают `add_not_null` и регистрация внешних ключей.
4. `check_indexes` — индексы из атрибута поля `index=`; `check_foreign_keys` — FK для many2one и many2many.
5. `check_tables_exist` — для моделей без таблицы вызывает `init()` ещё раз (важно для моделей с `_auto = False`, например SQL view).

## 3. `_auto_init`: таблица, колонки, NOT NULL

Файл [`odoo/orm/models.py`](https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py). Docstring прямо говорит: *«you should not override this method. Instead, you can modify the model's database schema by overriding method init»*. Тело:

```python
raise_on_invalid_object_name(self._name)

# This prevents anything called by this method (in particular default
# values) from prefetching a field for which the corresponding column
# has not been added in database yet!
self = self.with_context(prefetch_fields=False)

cr = self.env.cr
update_custom_fields = self.env.context.get('update_custom_fields', False)
must_create_table = not sql.table_exists(cr, self._table)
parent_path_compute = False

if self._auto:
    if must_create_table:
        def make_type(field):
            return field.column_type[1] + (" NOT NULL" if field.required else "")

        sql.create_model_table(cr, self._table, self._description, [
            (field.name, make_type(field), field.string)
            for field in sorted(self._fields.values(), key=lambda f: f.column_order)
            if field.name != 'id' and field.store and field.column_type
        ])
```

- `prefetch_fields=False` — первый привет модулю 2: пока колонки ещё нет, ORM не должен пытаться её префетчить (например, при вычислении default).
- `update_custom_fields` приходит только во втором проходе `models_to_check` (урок 4): ручные поля обычно не трогаются.
- Новая таблица создаётся сразу со всеми колонками; `NOT NULL` ставится в `CREATE TABLE`, ведь строк ещё нет. `column_order` — порядок колонок (магические поля и т.п.).
- Всё под `if self._auto`: для `_auto = False` (SQL view, отчёты) схема целиком на вашем `init()`.

Дальше для существующей таблицы:

```python
if not must_create_table:
    self._check_removed_columns(log=False)

# update the database schema for fields
columns = sql.table_columns(cr, self._table)
fields_to_compute = []

for field in sorted(self._fields.values(), key=lambda f: f.column_order):
    if not field.store:
        continue
    if field.manual and not update_custom_fields:
        continue            # don't update custom fields
    new = field.update_db(self, columns)
    if new and field.compute:
        fields_to_compute.append(field)

if fields_to_compute:
    # mark existing records for computation now, so that computed
    # required fields are flushed before the NOT NULL constraint is
    # added to the database
    cr.execute(SQL('SELECT id FROM %s', SQL.identifier(self._table)))
    records = self.browse(row[0] for row in cr.fetchall())
    if records:
        for field in fields_to_compute:
            _logger.info("Prepare computation of %s", field)
            self.env.add_to_compute(field, records)

if self._auto:
    self._add_sql_constraints()
```

1. `_check_removed_columns(log=False)` снимает `NOT NULL` с колонок, которых **нет** в `_fields` (поле удалено или его добавит другой модуль позже). Иначе `INSERT` без этой колонки упал бы. Колонку он не удаляет (урок 4).
2. `columns` — один запрос в `information_schema` на всю таблицу, дальше каждое поле решает само через `update_db`.
3. Если создана **новая** колонка у stored-compute поля, все существующие id ставятся в очередь пересчёта (`add_to_compute`). Строка `Prepare computation of ...` в логе — ровно это. На большой таблице здесь и уходят минуты: пересчёт пройдёт при ближайшем flush. Механику пересчёта разберём в модуле 3.
4. В конце — SQL-объекты модели (`_add_sql_constraints`, раздел 5).

## 4. `Field.update_db`: колонка, тип, значения, NOT NULL

Файл [`odoo/orm/fields.py`](https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py):

```python
def update_db(self, model: BaseModel, columns: dict[str, dict[str, typing.Any]]) -> bool:
    if not self.column_type:
        return False

    column = columns.get(self.name)

    # create/update the column, not null constraint; the index will be
    # managed by registry.check_indexes()
    self.update_db_column(model, column)
    self.update_db_notnull(model, column)
    ...
    return not column
```

- Возвращает `True`, если колонки не было: так `_auto_init` узнаёт про «новую compute-колонку».
- Пропущенный фрагмент — оптимизация для простого stored related вида `foo_id.bar`: вместо пересчёта через ORM в `post_init` ставится `update_db_related`, который заполняет колонку одним `UPDATE ... FROM`, и метод возвращает `False`.

`update_db_column`: нет колонки → `sql.create_column`; есть, но `udt_name` не совпадает с `column_type[0]` → `_convert_db_column` → `sql.convert_column`. Типы, которые нельзя сконвертировать через `ALTER ... TYPE`, — тема модуля 9 (миграции).

Самое интересное — `update_db_notnull`:

```python
has_notnull = column and column['is_nullable'] == 'NO'

if not column or (self.required and not has_notnull):
    # the column is new or it becomes required; initialize its values
    if model._table_has_rows():
        model._init_column(self.name)

if self.required and not has_notnull:
    # _init_column may delay computations in post-init phase
    @model.pool.post_init
    def add_not_null():
        field = model._fields[self.name]
        if not field.required or not field.store:
            return
        if field.compute:
            records = model.browse(id_ for id_, in model.env.execute_query(SQL(
                "SELECT id FROM %s AS t WHERE %s IS NULL",
                SQL.identifier(model._table), model._field_to_sql('t', field.name),
            )))
            model.env.add_to_compute(field, records)
        # Flush values before adding NOT NULL constraint.
        model.flush_model([field.name])
        model.pool.post_constraint(
            model.env.cr,
            lambda cr: sql.set_not_null(cr, model._table, field.name),
            key=f"add_not_null:{model._table}:{field.name}",
        )

elif not self.required and has_notnull:
    sql.drop_not_null(model.env.cr, model._table, self.name)
```

1. Новая колонка (или поле стало required) на непустой таблице → `_init_column` заполняет её default-значением.
2. `SET NOT NULL` **не** выполняется сразу: он отложен в `post_init`. Перед ним compute-поля с `NULL` пересчитываются и сбрасываются (`flush_model`), и только потом ограничение идёт через `post_constraint` (раздел 6).
3. Внутри `add_not_null` поле берётся заново из `model._fields`: к этому моменту registry мог быть перенастроен, и поле может уже не быть required.
4. Если `required` убрали — `DROP NOT NULL` сразу.

`_init_column` (в `models.py`):

```python
field = self._fields[column_name]
if field.default:
    value = field.default(self)
    value = field.convert_to_write(value, self)
    value = field.convert_to_column_insert(value, self)
else:
    value = None
# Write value if non-NULL, except for booleans for which False means
# the same as NULL - this saves us an expensive query on large tables,
# if the boolean is required we still write False to allow NOT NULL constraints.
necessary = (value is not None) if field.type != 'boolean' or field.required else value
if necessary:
    ...
    self.env.cr.execute(SQL(
        "UPDATE %(table)s SET %(field)s = %(value)s WHERE %(field)s IS NULL",
        ...
    ))
```

- Default вычисляется **один раз** на всю таблицу (`field.default(self)` на пустом recordset), а не для каждой записи. Lambda-default, зависящий от записи или пользователя, здесь даст одно значение на все строки (под суперпользователем из `init_models`).
- Это один `UPDATE` на всю таблицу: на 10 млн строк это долгий и тяжёлый для WAL запрос.
- Boolean с default `False` и без `required` вообще не пишется: ORM считает `NULL` и `False` одним и тем же.
- Комментарий в коде прямо говорит, что `default_get()` здесь не используется, потому что `ir.default` ещё не готов. Значения из `ir.default` при этом **не** применяются.

## 5. `models.Constraint`, `Index`, `UniqueIndex` в 19

Файл [`odoo/orm/model_classes.py`](https://github.com/odoo/odoo/blob/19.0/odoo/orm/model_classes.py):

```python
if hasattr(model_def, '_sql_constraints'):
    _logger.warning("Model attribute '_sql_constraints' is no longer supported, "
                    "please define models.Constraint on the model.")
```

::: warning
В 19 `_sql_constraints` **не** преобразуется в ограничения: только warning при сборке класса. После переезда кастомных модулей прогоните `grep -rn _sql_constraints` и проверьте лог на «is no longer supported».
:::

Как выглядит новый стиль (реальный код [`odoo/addons/base/models/res_currency.py`](https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/res_currency.py) и [`ir_attachment.py`](https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_attachment.py), [`ir_model.py`](https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_model.py)):

```python
# res.currency
_unique_name = models.Constraint(
    'unique (name)',
    "The currency code must be unique!",
)
_rounding_gt_zero = models.Constraint(
    'CHECK (rounding>0)',
    "The rounding factor must be greater than 0!",
)

# ir.attachment
_res_idx = models.Index("(res_model, res_id)")

# ir.model.data
_module_name_uniq_index = models.UniqueIndex('(module, name)')
```

Объявление в [`odoo/orm/table_objects.py`](https://github.com/odoo/odoo/blob/19.0/odoo/orm/table_objects.py):

```python
def __set_name__(self, owner, name):
    assert name.startswith('_'), "Names of SQL objects in a model must start with '_'"
    assert not name.startswith(f"_{owner.__name__}__"), "Names of SQL objects must not be mangled"
    self.name = name[1:]
    if getattr(owner, 'pool', None) is None:  # models.is_model_definition(owner)
        # only for fields on definition classes, not registry classes
        self._module = owner._module
        owner._table_object_definitions.append(self)

def full_name(self, model: BaseModel) -> str:
    assert self.name, f"The table object is not named ({self.definition})"
    name = f"{model._table}_{self.name}"
    return sql.make_identifier(name)
```

- Тот же приём, что у полей (урок 3): `__set_name__` срабатывает при создании класса-определения, объект попадает в `_table_object_definitions` и запоминает `_module`.
- Имя атрибута обязано начинаться с `_` и не может быть «замангленным» (`__x`).
- Имя в PostgreSQL: `res_currency` + `_unique_name` = `res_currency_unique_name`. Длиннее 63 символов → `make_identifier` обрежет до 54 и добавит crc32.

Сборка итогового словаря — шаг 7 в `_setup` (там же, `model_classes.py`):

```python
# 7. determine table objects
assert not model_cls._table_object_definitions, "model_cls is a registry model"
model_cls._table_objects = frozendict({
    cons.full_name(model_cls): cons
    for cls in reversed(model_cls._model_classes__)
    if isinstance(cls, models.MetaModel)
    for cons in cls._table_object_definitions
})
```

`_model_classes__` — классы-определения из MRO (урок 2). Обход идёт `reversed`, от базового к последнему наследнику, а ключ — полное имя. Значит, модуль-наследник, объявивший атрибут с **тем же именем**, **заменяет** ограничение родителя (его `_module` тоже станет модулем наследника). Так в 19 «переопределяют» SQL-ограничение.

### Применение к базе: `Constraint.apply_to_database`

```python
def apply_to_database(self, model: BaseModel):
    cr = model.env.cr
    conname = self.full_name(model)
    definition = self.get_definition(model.pool)
    current_definition = sql.constraint_definition(cr, model._table, conname)
    if current_definition == definition:
        return

    if current_definition:
        # constraint exists but its definition may have changed
        sql.drop_constraint(cr, model._table, conname)

    model.pool.post_constraint(
        cr, lambda cr: sql.add_constraint(cr, model._table, conname, definition), conname)
```

а в [`odoo/tools/sql.py`](https://github.com/odoo/odoo/blob/19.0/odoo/tools/sql.py):

```python
def constraint_definition(cr, tablename, constraintname):
    """ Return the given constraint's definition. """
    cr.execute(SQL("""
        SELECT COALESCE(d.description, pg_get_constraintdef(c.oid))
        FROM pg_constraint c
        JOIN pg_class t ON t.oid = c.conrelid
        LEFT JOIN pg_description d ON c.oid = d.objoid
        WHERE t.relname = %s AND conname = %s
        AND t.relnamespace = current_schema::regnamespace
    """, tablename, constraintname))
```

и `add_constraint` делает два запроса: `ALTER TABLE ... ADD CONSTRAINT ...` и `COMMENT ON CONSTRAINT ... IS <definition>`.

- Сравнение идёт со **строкой из кода**, сохранённой в `COMMENT`, а не с нормализованным `pg_get_constraintdef`. Меняете в коде регистр или пробелы (`'unique (name)'` → `'UNIQUE(name)'`) — при `-u` будет `DROP` + `ADD`, то есть полная проверка таблицы.
- Если комментария нет (ограничение создано руками), сравнивается `pg_get_constraintdef`, который почти никогда не совпадает с «рукописной» строкой → пересоздание.

### `Index.apply_to_database`

```python
def apply_to_database(self, model: BaseModel):
    cr = model.env.cr
    conname = self.full_name(model)
    definition = self.get_definition(model.pool)
    db_definition, db_comment = sql.index_definition(cr, conname)
    if db_comment == definition or (not db_comment and db_definition):
        # keep when the definition matches the comment in the database
        # or if we have an index without a comment (this is used by support to tweak indexes)
        return

    if db_definition:
        # constraint exists but its definition may have changed
        sql.drop_index(cr, conname, model._table)
    ...
    model.pool.post_constraint(cr, lambda cr: sql.add_index(
        cr,
        conname,
        model._table,
        comment=definition,
        definition=definition_clause,
        unique=self.unique,
    ), conname)
```

- `get_definition` даёт строку вида `INDEX (res_model, res_id)` или `UNIQUE INDEX ...`; она же уходит в `COMMENT ON INDEX`.
- Индекс с тем же именем, но **без** комментария не трогается вообще: комментарий в коде прямо говорит, что так поддержка тюнингует индексы. Если DBA пересоздал индекс по-своему и не поставил comment, Odoo его не перезапишет.
- Определение может быть callable от registry (`IndexDefinitionType = str | Callable[[Registry], str]`) — так можно, например, учесть `registry.has_unaccent`. Пустая строка → индекс не создаётся.
- `UniqueIndex` отличается от `Constraint('UNIQUE ...')` тем, что умеет частичные и функциональные определения (`WHERE`, выражения), которые в `ADD CONSTRAINT UNIQUE` не поддерживаются.

## 6. `post_constraint` и `finalize_constraints`: почему модуль обновился, а ограничения нет

```python
def post_constraint(self, cr: BaseCursor, func: Callable[[BaseCursor], None], key) -> None:
    """ Call the given function, and delay it if it fails during an upgrade. """
    try:
        if key not in self._constraint_queue:
            # Module A may try to apply a constraint and fail but another module B inheriting
            # from Module A may try to reapply the same constraint and succeed, ...
            with cr.savepoint(flush=False):
                func(cr)
        else:
            self._constraint_queue[key] = func
    except Exception as e:
        if self._is_install:
            _schema.error(*e.args)
        else:
            _schema.info(*e.args)
            self._constraint_queue[key] = func

def finalize_constraints(self, cr: Cursor) -> None:
    """ Call the delayed functions from above. """
    for func in self._constraint_queue.values():
        try:
            with cr.savepoint(flush=False):
                func(cr)
        except Exception as e:
            # warn only, this is not a deployment showstopper, and
            # can sometimes be a transient error
            _schema.warning(*e.args)
    self._constraint_queue.clear()
```

1. Каждая попытка — в `savepoint`: ошибка DDL не ломает транзакцию загрузки модуля.
2. **Install**: ошибка логируется как `ERROR` в логгер `odoo.schema`, в очередь **не** ставится.
3. **Upgrade**: ошибка — только `INFO`, функция ложится в `_constraint_queue`. Это нужно для случая, когда данные чинит более поздний модуль или `end`-миграция.
4. Если ключ уже в очереди, функция просто заменяется (комментарий про модули A и B).
5. `finalize_constraints` вызывается в [`odoo/modules/loading.py`](https://github.com/odoo/odoo/blob/19.0/odoo/modules/loading.py) на шаге `STEP 3.6: apply remaining constraints in case of an upgrade` — после `end`-миграций и до `_process_end`. Не получилось и там → `WARNING`, и **всё**: модуль в состоянии `installed`, ограничения в базе нет.

::: note
Практический вывод: после каждого `-u` в проде грепайте лог по `odoo.schema` на уровнях WARNING/ERROR. Это единственный след того, что `UNIQUE`/`CHECK`/`NOT NULL` не применились.
:::

## 7. Индексы из `index=` и внешние ключи

`check_indexes` в `registry.py` работает уже **после** `post_init` и только с атрибутом поля `index=`:

```python
expected = [
    (sql.make_index_name(Model._table, field.name), Model._table, field)
    for model_name in model_names
    for Model in [self.models[model_name]]
    if Model._auto and not Model._abstract
    for field in Model._fields.values()
    if field.column_type and field.store
]
```

- Имя: `make_index_name` → `{table}__{column}_index` (двойное подчёркивание).
- Допустимые значения: `assert index in ('btree', 'btree_not_null', 'trigram', True, False, None)`.
- Для переводимых полей поддерживается только `trigram` (иначе warning «Index attribute ... ignored»); trigram создаётся как `gin` с `gin_trgm_ops` и, если возможно, с `unaccent`.
- `btree_not_null` — частичный индекс `WHERE col IS NOT NULL`: идеален для редко заполненных many2one.
- Существующий индекс пересоздаётся только если «протух» метод доступа (`gin` vs `btree`). Убрали `index=True` из кода — индекс **не** удаляется: `_schema.info("Keep unexpected index %s on table %s", ...)`.

Внешние ключи. В [`odoo/orm/fields_relational.py`](https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields_relational.py) `Many2one.update_db_column` ставит в `post_init` `update_db_foreign_key`, а тот регистрирует ожидаемый FK:

```python
model.pool.add_foreign_key(
    model._table, self.name, comodel._table, 'id', self.ondelete or 'set null',
    model, self._module
)
```

`check_foreign_keys` одним запросом в `pg_constraint` читает существующие FK, создаёт отсутствующие, пересоздаёт те, у которых сменились таблица или `ON DELETE`, и отражает их в `ir.model.constraint` с типом `'f'`. FK не создаётся для `company_dependent`, для не-«обычных» таблиц (view) и если у comodel `_auto = False` или это `ir_actions`.

## 8. Отражение и удаление: `ir.model.constraint`

Файл `ir_model.py`, это пятый `_reflect_*` из урока 4:

```python
def _reflect_model(self, model):
    """ Reflect the _table_objects of the given model. """
    data_list = []
    for conname, cons in model._table_objects.items():
        module = cons._module
        ...
        definition = cons.get_definition(model.pool)
        message = cons.message
        if not isinstance(message, str) or not message:
            message = None
        typ = 'i' if isinstance(cons, models.Index) else 'u'
        record = self._reflect_constraint(model, conname, typ, definition, module, message)
        xml_id = '%s.constraint_%s' % (module, conname)
        if record:
            data_list.append(dict(xml_id=xml_id, record=record))
        else:
            self.env['ir.model.data']._load_xmlid(xml_id)
    if data_list:
        self.env['ir.model.data']._update_xmlids(data_list)
```

- Тип: `'i'` для `Index`/`UniqueIndex`, `'u'` для любого `Constraint` (в том числе `CHECK`), `'f'` — FK из раздела 7.
- XML id: `base.constraint_res_currency_unique_name`. Если запись не изменилась, `_load_xmlid` просто добавляет XML id в `loaded_xmlids` — это «подтверждение» из урока 4.
- Callable-message в `ir.model.constraint` не сохраняется (только строка); при нарушении `_sql_error_to_message` сначала ищет `message` в `ir.model.constraint`, потом вызывает `cons.get_error_message(self, exc.diag)`. Используется, например, в `odoo/service/model.py` при `IntegrityError`.

Убрали `Constraint` из кода → XML id не подтверждён → `_process_end` → `ir.model.constraint.unlink()`:

```python
# double-check we are really going to delete all the owners of this schema element
external_ids = {
    id_ for [id_] in self.env.execute_query(SQL(
        """SELECT id from ir_model_constraint where name=%s""", name
    ))
}
if external_ids - ids_set:
    # as installed modules have defined this element we must not delete it!
    continue
```

и дальше `ALTER TABLE ... DROP CONSTRAINT` для `'f'`/`'u'` (если в `pg_constraint` такой есть) или `DROP INDEX IF EXISTS` для `'i'`. Ограничение с тем же именем, объявленное ещё в другом модуле, не удаляется.

## 9. Хуки модуля и `init()`: что когда

Из `load_module_graph` (`odoo/modules/loading.py`):

```python
load_openerp_module(package.name)

if update_operation == 'install':
    py_module = sys.modules['odoo.addons.%s' % (module_name,)]
    pre_init = package.manifest.get('pre_init_hook')
    if pre_init:
        registry._setup_models__(env.cr, [])  # incremental setup
        getattr(py_module, pre_init)(env)

model_names = registry.load(package)
```

```python
if update_operation:
    if update_operation == 'install':
        post_init = package.manifest.get('post_init_hook')
        if post_init:
            getattr(py_module, post_init)(env)
```

| Что | Когда | Что уже есть |
| --- | --- | --- |
| `pre_init_hook(env)` | только install, до `registry.load(package)` | модели зависимостей; моделей самого модуля в registry ещё нет, их таблиц тоже |
| `init()` модели | каждый install и upgrade модуля, сразу после `_auto_init` этой модели | таблица и колонки модели; данных модуля ещё нет |
| `post_init_hook(env)` | только install, после data/demo, `post`-миграций и `_init_modules.add` | всё, включая XML-данные модуля |
| `uninstall_hook(env)` | STEP 5, перед `module_uninstall()` | модуль ещё в registry |

- Все хуки в 19 принимают `env` (вызов `getattr(py_module, hook)(env)`).
- `post_init_hook` при `-u` **не** вызывается: для апгрейда нужна миграция (модуль 9).
- `init()` вызывается на каждом обновлении, поэтому его DDL обязан быть идемпотентным (`CREATE ... IF NOT EXISTS`, `CREATE OR REPLACE VIEW`). Реальный пример — `init()` в `res_users.py` создаёт вспомогательную таблицу через `CREATE TABLE IF NOT EXISTS`. Для обычных индексов в 19 удобнее `models.Index`: он сам отражается в `ir.model.constraint` и удаляется вместе с модулем.

## 10. Коротко: ключевая механика

- `init_models`: `_auto_init` → `init()` → `_reflect_*` → `post_init` (NOT NULL, FK, related) → `check_indexes` → `check_foreign_keys` → `check_tables_exist`.
- `_auto_init`: создать таблицу или снять NOT NULL с лишних колонок; `update_db` по полям; новые compute-колонки → `add_to_compute`; `_add_sql_constraints`.
- `_init_column`: один default на всю таблицу, один `UPDATE ... WHERE IS NULL`; `SET NOT NULL` отложен и идёт через `post_constraint`.
- 19: `_sql_constraints` игнорируется; `models.Constraint`/`Index`/`UniqueIndex` → имя `{table}_{attr без _}`, определение хранится в `COMMENT`.
- Ошибка DDL: install → ERROR и забыто; upgrade → INFO, очередь, `finalize_constraints` → WARNING. Модуль ставится в любом случае.
- Удаление из кода: Constraint/Index → `_process_end` → DROP; `index=True` → индекс остаётся.

## 11. Практика на локальном Odoo 19

1. Создайте модуль `lesson5` с моделью `lesson5.ticket`:

```python
from odoo import fields, models


class Lesson5Ticket(models.Model):
    _name = 'lesson5.ticket'
    _description = 'Lesson 5 Ticket'

    name = fields.Char(required=True)
    code = fields.Char()
    email = fields.Char()
    priority = fields.Integer(default=1)
    company_id = fields.Many2one('res.company')

    _code_company_uniq = models.Constraint(
        'unique (code, company_id)',
        "Code must be unique per company.",
    )
    _priority_positive = models.Constraint('CHECK (priority > 0)', "Priority must be positive.")
    _email_lower_uniq = models.UniqueIndex('(lower(email)) WHERE email IS NOT NULL')
```

Установите с `--log-level=debug` (или `--log-handler=odoo.schema:DEBUG`) и найдите в логе строки `added constraint` / `created index`.

2. В `psql` посмотрите комментарии и отражение:

```sql
SELECT conname, obj_description(oid, 'pg_constraint')
  FROM pg_constraint WHERE conrelid = 'lesson5_ticket'::regclass;
SELECT indexname, obj_description(indexname::regclass, 'pg_class')
  FROM pg_indexes WHERE tablename = 'lesson5_ticket';
SELECT c.name, c.type, c.definition, d.module || '.' || d.name AS xmlid
  FROM ir_model_constraint c
  JOIN ir_model_data d ON d.model = 'ir.model.constraint' AND d.res_id = c.id
 WHERE c.model = (SELECT id FROM ir_model WHERE model = 'lesson5.ticket');
```

Найдите FK на `company_id` с типом `f` и объясните, откуда он взялся.

3. Создайте две записи с одинаковыми `code` и `company_id = NULL` (почему `UNIQUE` это пропускает?). Затем через SQL сделайте дубль при одной и той же компании, удалив ограничение: `ALTER TABLE lesson5_ticket DROP CONSTRAINT lesson5_ticket_code_company_uniq;`. Сделайте `-u lesson5`: найдите в логе путь `post_constraint` → `finalize_constraints` и итоговый WARNING. Есть ли ограничение в базе? В каком состоянии модуль?
4. Поменяйте в коде только регистр: `'UNIQUE (code, company_id)'`. Сначала удалите дубль, затем `-u` с `--log-sql`: увидите `DROP` + `ADD CONSTRAINT`. Объясните, какая строка это вызывает.
5. Добавьте поле `state = fields.Selection([('new', 'New'), ('done', 'Done')], required=True, default='new')`, создайте \~100 000 записей через SQL (`generate_series`), обновите с `--log-sql`. Выпишите порядок SQL: `ADD COLUMN`, `UPDATE ... WHERE state IS NULL`, `SET NOT NULL`. Повторите с `required=True` **без** default и найдите ошибку в `odoo.schema`.
6. Бонус: добавьте в класс `_sql_constraints = [...]` в стиле 17-й версии и убедитесь, что в базе ничего не появилось, а в логе есть «is no longer supported».

## 12. Вопросы уровня эксперта

1. Вы делаете `-u` модуля, который добавил `models.Constraint('unique (ref)')`, а в проде уже есть дубли `ref`. Пошагово: какие методы вызовутся, что будет в логе на каждом этапе, на каком шаге `load_modules` будет последняя попытка и в каком состоянии окажутся модуль и база? Чем это отличается от **установки** того же модуля?
2. DBA пересоздал `lesson5_ticket_email_lower_uniq` вручную с другим определением (через `CREATE UNIQUE INDEX CONCURRENTLY`), без комментария. Что сделает Odoo при следующем `-u`? А если бы это был `Constraint`, а не `Index`? Ответ обоснуйте строками кода.
3. Модуль `B` наследует модель из `A` и объявляет атрибут `_code_company_uniq` с другим определением. Что окажется в `_table_objects`, какой `module` будет в `ir_model_constraint` и что произойдёт с ограничением при удалении `B`?
4. Вы добавляете `required=True` stored-compute поле на таблицу 10 млн строк. Опишите все SQL и ORM-шаги по порядку от `update_db` до `SET NOT NULL`, объясните, зачем `add_not_null` перечитывает поле из `model._fields`, и предложите, как сократить время `-u` (подсказка: `pre`-миграция).
5. Нужен частичный уникальный индекс по `lower(email)` только для активных записей и функция в PostgreSQL для отчёта. Что из этого вы положите в `models.UniqueIndex`, что — в `init()`, а что — в `post_init_hook`? Учтите идемпотентность, удаление при деинсталляции и поведение при `-u`.
