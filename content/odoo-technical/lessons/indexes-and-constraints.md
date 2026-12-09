---
title: Индексы и ограничения — index=, models.Index, UniqueIndex и Constraint
slug: indexes-and-constraints
direction: odoo-technical
module: performance
order: 40
level: advanced
kind: lesson
est_minutes: 20
summary: Как объявлять составные, частичные и уникальные индексы и CHECK-ограничения через models.Index, UniqueIndex и Constraint и что ORM делает с ними при -i и -u.
outcomes:
- Как ORM узнаёт о табличных объектах и применяет Constraint.apply_to_database
- Чем отличаются Index и UniqueIndex и как задавать частичные индексы
- Когда индексы и ограничения создаются при -i и -u
- Как они отражаются в ir.model.constraint, удаляются и показываются пользователю при нарушении
prerequisites: []
tags:
- performance
- postgresql
- indexes
- constraints
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/orm/table_objects.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/table_objects.py
- title: odoo/tools/sql.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/sql.py
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
- title: odoo/orm/model_classes.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/model_classes.py
- title: odoo/orm/registry.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py
- title: odoo/orm/fields.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py
- title: odoo/modules/loading.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/modules/loading.py
- title: odoo/addons/base/models/ir_model.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_model.py
- title: odoo/service/model.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/service/model.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Четвёртый урок модуля 5 «Производительность и PostgreSQL». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/orm/table_objects.py`, `odoo/tools/sql.py`, `odoo/orm/models.py`, `odoo/orm/model_classes.py`, `odoo/orm/registry.py`, `odoo/orm/fields.py`, `odoo/modules/loading.py`, `odoo/addons/base/models/ir_model.py`, `odoo/service/model.py`, а примеры — из `account`, `mail` и `base`. Номера строк даны по состоянию ветки на момент подготовки урока (HEAD `bd14e91f`), поэтому они приблизительные (`~`). Если что-то не проверено в коде, это сказано прямо.
:::

::: tip
В уроке 28 мы получили план запроса через `EXPLAIN (ANALYZE, BUFFERS)` и кратко разобрали `index=` у поля. Сегодня — следующий шаг после плана: как объявить в модели **составной, частичный или уникальный** индекс и CHECK-ограничение, и что именно ORM делает с ними при `-u`.
:::

## 1. Тема и зачем она нужна

После `EXPLAIN` из урока 28 обычно понятно, какой индекс нужен. Например, `(account_id, partner_id) WHERE reconciled IS NOT TRUE`. Атрибут `index=` такой индекс не создаст: он умеет только **одну колонку** и три фиксированных варианта. Для всего остального в 19.0 есть «табличные объекты» (`TableObject`) из `odoo/orm/table_objects.py`:

- `models.Constraint("CHECK (...)" | "UNIQUE (...)" | ..., message)` — `ALTER TABLE ... ADD CONSTRAINT`. В 19.0 он заменяет старый `_sql_constraints`;
- `models.Index("(a, b) WHERE ...")` — `CREATE INDEX`;
- `models.UniqueIndex("(a, b) WHERE ...", message)` — `CREATE UNIQUE INDEX` (уникальность с условием, чего не умеет `UNIQUE`-constraint).

Где это пригодится в реальных проектах:

- **Миграция с 17/18 на 19.** `_sql_constraints` больше не работает. Код его не применяет, а только пишет warning в лог. Если не переписать ограничения, уникальность молча пропадёт для новых баз.
- **Тюнинг производительности.** Нужен составной или частичный индекс под конкретный домен, причём такой, чтобы он не терялся и не пересоздавался на каждом обновлении модуля.
- **Сопровождение продакшена.** Важно понимать, что произойдёт при `-u`, если данные нарушают новое ограничение, если DBA вручную пересоздал индекс или если индекс убрали из кода.

## 2. Откуда ORM знает о табличных объектах

### 2.1. `_sql_constraints` в 19.0 — только предупреждение

`odoo/orm/model_classes.py`, \~159–164:

```python
    if hasattr(model_def, '_constraints'):
        _logger.warning("Model attribute '_constraints' is no longer supported, "
                        "please use @api.constrains on methods instead.")
    if hasattr(model_def, '_sql_constraints'):
        _logger.warning("Model attribute '_sql_constraints' is no longer supported, "
                        "please define models.Constraint on the model.")
```

- Код проверяет атрибут на **классе-определении** модели и только пишет warning.
- Ни в `model_classes.py`, ни в `models.py` я не нашёл кода, который читает `_sql_constraints`. Значит, в 19.0 такие ограничения **не создаются**. Уже существующие в базе ограничения этот код сам по себе не удаляет. Как ведёт себя `ir.model.constraint` для старых записей, разобрано в разделе 6.

### 2.2. `__set_name__`: имя атрибута = имя объекта

`odoo/orm/table_objects.py`, \~40–58:

```python
    def __set_name__(self, owner, name):
        assert name.startswith('_'), "Names of SQL objects in a model must start with '_'"
        assert not name.startswith(f"_{owner.__name__}__"), "Names of SQL objects must not be mangled"
        self.name = name[1:]
        if getattr(owner, 'pool', None) is None:  # models.is_model_definition(owner)
            self._module = owner._module
            owner._table_object_definitions.append(self)
    ...
    def full_name(self, model: BaseModel) -> str:
        assert self.name, f"The table object is not named ({self.definition})"
        name = f"{model._table}_{self.name}"
        return sql.make_identifier(name)
```

Построчно:

- `__set_name__` — стандартный хук Python. Он вызывается, когда в теле класса пишут `_foo = models.Index(...)`, и получает имя атрибута.
- Имя **обязано** начинаться с `_`, иначе будет `AssertionError` при импорте модуля. Двойное подчёркивание (`__x`, name mangling) запрещено.
- `self.name = name[1:]`: ведущее `_` отрезается.
- `_module` запоминается **от класса, где объект объявлен**. Он понадобится для xmlid в `ir.model.constraint`.
- Объект попадает в `_table_object_definitions` этого класса-определения.
- `full_name` даёт имя в базе: `{_table}_{name}` с **одним** подчёркиванием. Если имя длиннее 63 символов, `make_identifier` (`sql.py`, \~800–809) обрезает его до 54 символов и добавляет `_` + crc32.

Сравните с индексом от `index=`: у него имя `make_index_name` = `{table}__{field}_index` с **двумя** подчёркиваниями (`sql.py`, \~812–814). Пример из `account`: `_partner_id_ref_idx` на `account.move.line` даёт `account_move_line_partner_id_ref_idx`, а `index=True` на `partner_id` дал бы `account_move_line__partner_id_index`.

### 2.3. Сбор объектов по всем `_inherit`

`odoo/orm/model_classes.py`, \~455–462:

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

- `_model_classes__` — это классы-определения из MRO, от самого производного к базовому (\~358). `reversed` идёт от базового к производному.
- Ключ словаря — **полное имя в базе**. Если модуль-наследник объявит атрибут с тем же именем, его объект окажется в словаре позже и **заменит** родительский. Так в 19.0 переопределяют ограничение или индекс родителя. Это прямое следствие кода словаря; на реальном модуле я это не запускал.
- Тот же ключ потом используется для поиска сообщения об ошибке по `exc.diag.constraint_name` (раздел 7).

## 3. `Constraint.apply_to_database`

`odoo/orm/table_objects.py`, \~109–122:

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

С чем сравнивается определение — `odoo/tools/sql.py`, \~471–481:

```sql
SELECT COALESCE(d.description, pg_get_constraintdef(c.oid))
FROM pg_constraint c
JOIN pg_class t ON t.oid = c.conrelid
LEFT JOIN pg_description d ON c.oid = d.objoid
WHERE t.relname = %s AND conname = %s
AND t.relnamespace = current_schema::regnamespace
```

И как ограничение создаётся (\~484–496):

```python
    query1 = SQL(
        "ALTER TABLE %s ADD CONSTRAINT %s %s",
        SQL.identifier(tablename), SQL.identifier(constraintname), SQL(definition.replace('%', '%%')),
    )
    query2 = SQL(
        "COMMENT ON CONSTRAINT %s ON %s IS %s",
        SQL.identifier(constraintname), SQL.identifier(tablename), definition,
    )
```

Что из этого следует:

- **Источник правды — комментарий.** При создании ORM пишет исходную строку определения в `COMMENT ON CONSTRAINT`. При следующем `-u` он сравнивает **строку из кода** с комментарием. Если комментария нет, сравнивает с `pg_get_constraintdef`, то есть с нормализованным видом PostgreSQL.
- Сравнение **строковое**. Любая правка текста определения (пробелы, регистр `check`/`CHECK`, переносы строк) — это `DROP CONSTRAINT` и новый `ADD CONSTRAINT` на следующем обновлении модуля. Для большой таблицы это полная проверка всех строк. Это следует из `==` в коде; время на реальных объёмах я не замерял.
- `% → %%`: определение вклеивается как сырой SQL, поэтому `LIKE 'x\_%'` (пример из `ir.model.fields`, `ir_model.py` \~660) не ломает подстановку параметров.
- **Порядок важен:** `drop_constraint` выполняется **сразу**, а `add_constraint` идёт через `post_constraint`, который может отложить его (раздел 5).

## 4. `Index` и `UniqueIndex`

`odoo/orm/table_objects.py`, \~145–182:

```python
    def get_definition(self, registry: Registry):
        if callable(self._index_definition):
            definition = self._index_definition(registry)
        else:
            definition = self._index_definition
        if not definition:
            return ''
        return f"{'UNIQUE ' if self.unique else ''}INDEX {definition}"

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

        if callable(self._index_definition):
            definition_clause = self._index_definition(model.pool)
        else:
            definition_clause = self._index_definition
        if not definition_clause:
            # Don't create index with an empty definition
            return
        model.pool.post_constraint(cr, lambda cr: sql.add_index(
            cr,
            conname,
            model._table,
            comment=definition,
            definition=definition_clause,
            unique=self.unique,
        ), conname)
```

Построчно:

- Определение может быть **строкой** или **функцией от `Registry`** (тип `IndexDefinitionType`, \~20–23). Функция нужна, когда индекс зависит от базы, например от наличия `unaccent` или `pg_trgm` (`registry.has_unaccent`, `registry.has_trigram`, `registry.unaccent`, `registry.py` \~318–322). В скачанных файлах (`account_move_line`, `mail_message`, `ir_attachment`, `ir_model`) примеров с функцией нет, везде строки.
- `get_definition` возвращает строку вида `INDEX (partner_id, ref)` или `UNIQUE INDEX (module, name)`. Именно она пишется **в комментарий** индекса (`comment=definition`). Само SQL-тело (`definition_clause`) — это только ваша строка.
- Логика «ничего не делать»:
  - комментарий в базе **совпадает** с определением → индекс не трогаем;
  - индекс есть, а комментария **нет** → тоже не трогаем. Это сознательная лазейка: в комментарии кода сказано, что так support вручную тюнит индексы. Если вы пересоздали индекс руками в `psql` без `COMMENT ON INDEX`, ORM его не перезапишет.
- Иначе существующий индекс удаляется **сразу** (`DROP INDEX IF EXISTS`, `sql.py` \~659–662), а создание откладывается через `post_constraint`.
- Если функция вернула пустую строку, индекс не создаётся. Причём уже существующий индекс **с комментарием** перед этим будет удалён. Так делается «условный» индекс.
- `UniqueIndex` отличается только `unique = True` (\~185–190) и параметром `message`.

Сам `CREATE` — `sql.add_index`, \~630–650:

```python
    query = SQL(
        "CREATE %sINDEX %s ON %s %s",
        SQL("UNIQUE ") if unique else SQL(),
        SQL.identifier(indexname),
        SQL.identifier(tablename),
        definition,
    )
    query_comment = SQL(
        "COMMENT ON INDEX %s IS %s",
        SQL.identifier(indexname), comment,
    ) if comment else None
```

- Это обычный `CREATE INDEX` **без `CONCURRENTLY`**: на время построения PostgreSQL блокирует запись в таблицу. На больших таблицах индекс лучше построить заранее руками через `CREATE INDEX CONCURRENTLY` с тем же именем и `COMMENT ON INDEX ... IS 'INDEX (...)'` с точной строкой `get_definition`. Тогда ORM увидит совпадение комментария и ничего не будет делать. Это вывод из кода выше, на реальной базе я его не проверял.
- Индексы от `index=` создаются через `create_index(...)` **без** `comment` (`registry.py` \~937). Поэтому у них комментария нет, и сверяются они по-другому (раздел 5.3).

Реальные примеры из 19.0:

```python
# addons/account/models/account_move_line.py, ~504–510
    _partner_id_ref_idx = models.Index("(partner_id, ref)")
    _date_name_id_idx = models.Index("(date desc, move_name desc, id)")
    # Match exactly how the ORM converts domains to ensure the query planner uses it
    _unreconciled_index = models.Index("(account_id, partner_id) WHERE reconciled IS NOT TRUE")
    _journal_id_neg_amnt_residual_idx = models.Index("(journal_id) WHERE amount_residual < 0")
    # covers the standard index on account_id
    _account_id_date_idx = models.Index("(account_id, date)")

# odoo/addons/base/models/ir_model.py (ir.model.data), ~2267–2269
    _name_nospaces = models.Constraint("CHECK(name NOT LIKE '% %')", "External IDs cannot contain spaces")
    _module_name_uniq_index = models.UniqueIndex('(module, name)')
    _model_res_id_index = models.Index('(model, res_id)')
```

Обратите внимание на комментарий над `_unreconciled_index`: условие частичного индекса подобрано так, чтобы **совпадать с тем, как ORM переводит домен в SQL**. Иначе планировщик не докажет, что `WHERE` запроса входит в `WHERE` индекса. Boolean-условие ORM пишет именно так — `odoo/orm/fields_misc.py`, \~37–52:

```python
    def _condition_to_sql(self, field_expr: str, operator: str, value, model: BaseModel, alias: str, query: Query) -> SQL:
        if operator not in ('in', 'not in'):
            return super()._condition_to_sql(field_expr, operator, value, model, alias, query)
        ...
        is_true = True in possible_values
        return SQL("%s IS TRUE", sql_field) if is_true else SQL("%s IS NOT TRUE", sql_field)
```

То есть «ложь» для ORM — это `IS NOT TRUE` (включая `NULL`), а не `= false`. Код обрабатывает операторы `in`/`not in`. Что `('reconciled', '=', False)` до этого места доходит как `in`, я сегодня в `odoo/orm/domains.py` не перепроверял, поэтому сверяйте с SQL из `print(query)` (урок 28). Та же мысль, что в уроке 28 про `unaccent` у trigram: подтвердить совпадение можно только через план `EXPLAIN`. Комментарий `covers the standard index on account_id` говорит, что составной `(account_id, date)` заменяет одиночный индекс по `account_id`, потому что btree работает и по ведущей колонке.

## 5. Когда всё это выполняется при `-i` / `-u`

### 5.1. Порядок в `init_models`

`odoo/orm/registry.py`, \~800–817 (вызывается из `odoo/modules/loading.py` \~196 для каждого модуля):

```python
            for model in models:
                model._auto_init()
                model.init()

            env['ir.model']._reflect_models(model_names)
            env['ir.model.fields']._reflect_fields(model_names)
            env['ir.model.fields.selection']._reflect_selections(model_names)
            env['ir.model.constraint']._reflect_constraints(model_names)
            env['ir.model.inherit']._reflect_inherits(model_names)
            ...
            self.check_indexes(cr, model_names)
            self.check_foreign_keys(cr)
```

А в конце `_auto_init` (`odoo/orm/models.py`, \~3249–3250 и \~3268–3273):

```python
        if self._auto:
            self._add_sql_constraints()
    ...
    def _add_sql_constraints(self):
        for obj in self._table_objects.values():
            obj.apply_to_database(self)
```

Итог по порядку:

1. `_auto_init`: таблица, колонки, NOT NULL, затем **все** `Constraint`/`Index`/`UniqueIndex` модели. Только для `_auto = True`: у `_auto = False` (SQL-view) табличные объекты не применяются.
2. `init()`: ваш хук. Это место для того, чего табличные объекты не умеют, например `CREATE INDEX` через `sql.create_index` с проверкой `index_exists` (`sql.py` \~597–627). Docstring `_auto_init` прямо говорит: переопределяйте `init`, а не `_auto_init`.
3. Отражение в `ir.model.constraint` (раздел 6).
4. `check_indexes`: индексы **полей** (`index=`). Docstring `_auto_init` всё ещё говорит «add the indexes on indexed fields», но реально это делает `check_indexes` после всех моделей. Об этом прямо сказано в `fields.py` (\~1106–1107): «the index will be managed by registry.check\_indexes()».

### 5.2. `post_constraint` и `finalize_constraints`

`odoo/orm/registry.py`, \~740–771:

```python
    def post_constraint(self, cr: BaseCursor, func: Callable[[BaseCursor], None], key) -> None:
        """ Call the given function, and delay it if it fails during an upgrade. """
        try:
            if key not in self._constraint_queue:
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

Построчно:

- Попытка идёт в **savepoint**: ошибка `ADD CONSTRAINT`/`CREATE UNIQUE INDEX` не ломает транзакцию загрузки модулей.
- При **установке** (`_is_install`, это `update_operation == 'install'` из `loading.py` \~196) ошибка пишется как `ERROR` в логгер `odoo.schema`, но **не повторяется** и не останавливает установку.
- При **обновлении** ошибка пишется как `INFO`, а функция кладётся в очередь. Если ключ уже в очереди (другой модуль поверх того же объекта), новая функция просто заменяет старую, без немедленной попытки. Причина объяснена в комментарии кода: иначе в конце будет «already exists».
- `finalize_constraints` вызывается один раз после загрузки всех модулей (`loading.py` \~511–512, «STEP 3.6»). Если и там ошибка, это только `WARNING`.

Главная ловушка для продакшена: вы поменяли текст `Constraint`, а старые данные новое правило нарушают. На `-u` старое ограничение удаляется **сразу** (раздел 3), новое не создаётся, а в логе есть только `INFO` и `WARNING`. **Обновление проходит успешно, а таблица остаётся без ограничения вообще.** То же самое с `UniqueIndex` при дубликатах. Поэтому после `-u` проверяйте лог `odoo.schema` или сам каталог (`\d table`).

### 5.3. Индексы полей сверяются иначе

Коротко, потому что это было в уроке 28 (`registry.py` \~881–942). `check_indexes` сравнивает только **метод доступа** (`btree` против `gin`) по `pg_am`. Определение и `WHERE` он не сравнивает и комментарии не использует. Сравните три механизма:

|  | `index=` на поле | `models.Index` / `UniqueIndex` | `models.Constraint` |
| --- | --- | --- | --- |
| Где применяется | `Registry.check_indexes` после всех моделей | `_auto_init` → `_add_sql_constraints` | `_auto_init` → `_add_sql_constraints` |
| Имя в базе | `{table}__{field}_index` | `{table}_{name}` | `{table}_{name}` |
| С чем сверяется | метод (`btree`/`gin`) | `COMMENT ON INDEX` = `get_definition` | комментарий, иначе `pg_get_constraintdef` |
| Изменили определение | пересоздаётся только при смене метода | DROP сразу + CREATE (может отложиться) | DROP сразу + ADD (может отложиться) |
| Убрали из кода | остаётся, `Keep unexpected index` | удаляется через `ir.model.constraint` (раздел 6) | удаляется через `ir.model.constraint` (раздел 6) |
| Ручная правка DBA | не тронут, если метод тот же | не тронут, если без комментария | перезаписан, если текст не совпал |
| Ошибка создания | `_schema.error`, без очереди | очередь `post_constraint` | очередь `post_constraint` |

## 6. Отражение в `ir.model.constraint` и удаление

`odoo/addons/base/models/ir_model.py`, \~2006–2024:

```python
    def _reflect_model(self, model):
        """ Reflect the _table_objects of the given model. """
        data_list = []
        for conname, cons in model._table_objects.items():
            module = cons._module
            if not conname or not module:
                _logger.warning("Missing module or constraint name for %s", cons)
                continue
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
```

- Каждый объект становится записью `ir.model.constraint` с `type = 'i'` (`Index` и `UniqueIndex`, который наследует `Index`) или `'u'` («все остальные», то есть `Constraint` любого вида: CHECK, UNIQUE, EXCLUDE). `'f'` — это внешние ключи, они отражаются отдельно.
- xmlid — `<модуль>.constraint_<полное имя>`. Строковое `message` сохраняется в переводимое поле `message`, а callable-сообщение — нет (`None`).
- И `_update_xmlids`, и `_load_xmlid` добавляют xmlid в `registry.loaded_xmlids` (`ir_model.py` \~2433, \~2475).

Почему объект, убранный из кода, удаляется из базы:

1. В конце загрузки `loading.py` (\~525) вызывает `ir.model.data._process_end(updated_modules)`.
2. `_process_end` (`ir_model.py` \~2657–2731) удаляет записи с xmlid обновлённых модулей, которых **нет** в `loaded_xmlids`, то есть которые в этот раз не загружались.
3. `IrModelConstraint.unlink` (\~1916–1945) удаляет объект в базе:

```python
            typ = data.type
            if typ in ('f', 'u'):
                ...
                hname = sql.make_identifier(name)
                if self.env.execute_query(SQL(
                    """SELECT
                    FROM pg_constraint cs
                    JOIN pg_class cl
                    ON (cs.conrelid = cl.oid)
                    WHERE cs.contype IN %s AND cs.conname = %s AND cl.relname = %s
                    AND cl.relnamespace = current_schema::regnamespace
                    """, ('c', 'u', 'x') if typ == 'u' else (typ,), hname, table
                )):
                    self.env.execute_query(SQL(
                        'ALTER TABLE %s DROP CONSTRAINT %s', ...))
            if typ == 'i':
                hname = sql.make_identifier(name)
                # drop index if it exists
                self.env.execute_query(SQL("DROP INDEX IF EXISTS %s", SQL.identifier(hname)))
```

- Перед удалением проверяется, что ограничением не владеет **другой модуль** (`external_ids - ids_set`). Если владеет, ограничение остаётся.
- Это же объясняет миграцию с `_sql_constraints`. После перехода на 19.0 старые записи `ir.model.constraint` с тем же xmlid не загружаются, если вы не объявили `models.Constraint` с **тем же именем атрибута**. Тогда `_process_end` удалит и запись, и ограничение. Если имя совпало, xmlid тот же, и запись просто обновится. Это вывод из цепочки кода выше; реальную миграцию 18 → 19 я на этом не прогонял (там ещё участвуют скрипты upgrade, их я не читал).

## 7. Сообщение пользователю при нарушении

`odoo/orm/models.py`, \~3276–3291:

```python
    def _sql_error_to_message(self, exc: psycopg2.Error) -> str:
        if (constraint_name := exc.diag.constraint_name) and (cons := self._table_objects.get(constraint_name)):
            cons_rec = self.env['ir.model.constraint'].sudo().search_fetch([
                ('name', '=', constraint_name),
                ('model.model', '=', self._name),
            ], ['message'], limit=1)
            if message := cons_rec.message:
                return message
            # get the message from the object
            if message := cons.get_error_message(self, exc.diag):
                return message
        return self._sql_error_to_message_generic(exc)
```

И где это вызывается при RPC (`odoo/service/model.py`, \~207–214):

```python
                if isinstance(exc, IntegrityError):
                    model = env['base']
                    for rclass in env.registry.values():
                        if exc.diag.table_name == rclass._table:
                            model = env[rclass._name]
                            break
                    message = env._("The operation cannot be completed: %s", model._sql_error_to_message(exc))
                    raise ValidationError(message) from exc
```

- PostgreSQL сообщает имя нарушенного объекта в `diag.constraint_name`. Для уникального индекса это имя индекса, поэтому `UniqueIndex` тоже может показать своё `message`.
- Сначала берётся **переводимое** `message` из `ir.model.constraint` (его можно поправить в базе), затем `message` объекта (в том числе callable, который получает `env` и `diagnostics`), затем общее сообщение.
- Модель ищется по `diag.table_name`. Внутренний `cr.execute` в вашем коде тоже даст `IntegrityError`, но красивое сообщение появится только тогда, когда исключение дойдёт до этого обработчика, либо при импорте (`load`, \~997–1000).

## 8. Краткое резюме механики

- `models.Constraint`, `models.Index`, `models.UniqueIndex` — дескрипторы из `odoo/orm/table_objects.py`. Имя атрибута должно начинаться с `_`, в базе объект называется `{_table}_{имя без _}`.
- `_sql_constraints` в 19.0 даёт только warning; объекты не создаются.
- `_table_objects` собирается по всем классам `_inherit` от базового к производному. Одинаковое имя у наследника заменяет объект родителя.
- Применяются в `_auto_init` → `_add_sql_constraints` → `apply_to_database`, до `init()` и до `check_indexes`.
- Сверка — по **комментарию** в базе (точная строка). Несовпадение → DROP сразу, CREATE/ADD через `post_constraint`: savepoint, при `-u` ошибка уходит в очередь до `finalize_constraints`, итог — только warning.
- `Index` без комментария в базе не трогается (лазейка для ручного тюнинга). Пустое определение из функции → индекса нет.
- Удалили объект из кода → xmlid `constraint_*` не загружен → `_process_end` → `ir.model.constraint.unlink` → DROP. Индекс от `index=` при удалении атрибута остаётся.
- Нарушение → `_sql_error_to_message`: `message` из `ir.model.constraint` → `message` объекта → общее сообщение.
- `CREATE INDEX` без `CONCURRENTLY` блокирует запись на время построения.

## 9. Практическое задание (локальный Odoo 19)

Одно задание в несколько шагов, на **тестовой** базе. Модуль `x_idx_lab`, модель `x.idx.lab` с полями `name` (Char), `code` (Char), `partner_id` (Many2one `res.partner`), `state` (Selection `draft`/`done`), `qty` (Integer), `active` (Boolean, default True). Запускайте с `--log-handler=odoo.schema:DEBUG`, чтобы видеть `added constraint`, `created index`, `dropped ...` из `sql.py`.

1. Объявите:
   - `_qty_positive = models.Constraint("CHECK (qty >= 0)", "Количество не может быть отрицательным")`;
   - `_code_active_uniq = models.UniqueIndex("(code) WHERE active", "Код должен быть уникален среди активных")`;
   - `_partner_state_idx = models.Index("(partner_id, state)")`.

   Установите модуль. В `psql` выполните `\d x_idx_lab` и найдите все три объекта по именам. Прочитайте комментарии: `SELECT c.relname, d.description FROM pg_class c JOIN pg_description d ON d.objoid = c.oid WHERE c.relname LIKE 'x_idx_lab%';`. Найдите записи в `ir.model.constraint` (`type`, `definition`, xmlid).
2. Создайте две активные записи с одинаковым `code` из интерфейса и из `odoo shell`. Сравните, что увидит пользователь и что придёт в shell. Объясните по разделу 7.
3. Поменяйте **только пробелы** в определении `CHECK` (например, `CHECK(qty>=0)`) и обновите модуль. Найдите в логе DROP + ADD. Затем вручную создайте в базе запись с `qty = -1` (через `psql`, временно удалив ограничение), измените условие на `CHECK (qty > 0)` и снова сделайте `-u`. Какие строки в логе на уровнях INFO/WARNING и есть ли ограничение после обновления?
4. В `psql` удалите `x_idx_lab_partner_state_idx` и создайте заново **без комментария** с `CONCURRENTLY` и другим порядком колонок. Сделайте `-u`: тронул ли его ORM? Потом добавьте `COMMENT ON INDEX` с неправильным текстом и повторите.
5. Уберите `_partner_state_idx` из кода и добавьте `index=True` на `code`. Обновите модуль, потом уберите `index=True`. Что удалилось, а что осталось (`Keep unexpected index`)? Объясните по разделам 5.3 и 6.
6. Снимите `EXPLAIN (ANALYZE, BUFFERS)` по рецепту урока 28 для `search([('partner_id', '=', pid), ('state', '=', 'done')])` на \~100 000 строк (`generate_series`, затем `ANALYZE x_idx_lab`) до и после шага 1. Используется ли `x_idx_lab_partner_state_idx`?

## 10. Экспертные вопросы

1. Модуль-наследник объявил `_check_name = models.Constraint(...)` с другим определением на модели, где родитель уже объявил `_check_name`. Что окажется в `_table_objects`, какой `_module` получит запись `ir.model.constraint` и что произойдёт с ограничением, когда наследника **удалят**? Опирайтесь на `model_classes.py` \~457–462, `_reflect_model` и `IrModelConstraint.unlink` (проверка `external_ids - ids_set`).
2. На `-u` в продакшене новая `UniqueIndex` упала из-за дубликатов. Опишите по коду `apply_to_database`/`post_constraint`/`finalize_constraints`, что было в базе до, во время и после обновления, какие строки лога и с какими уровнями появились. Как бы вы выкатили такое изменение безопасно (данные, `CONCURRENTLY`, комментарий)?
3. Почему у `Index` есть лазейка «индекс без комментария не трогаем», а у `Constraint` нет: при отсутствии комментария он сверяется с `pg_get_constraintdef`? Что из этого следует для ограничения, созданного руками в `psql` с тем же именем, но в другом написании?
4. Нужен частичный индекс под домен `[('reconciled', '=', False)]` на boolean-поле. Как убедиться, что `WHERE` индекса совпадает с SQL, который строит ORM (вспомните `Boolean._condition_to_sql` с `IS NOT TRUE` и комментарий у `_unreconciled_index`)? Что будет с планом, если написать в индексе `WHERE reconciled = false` и почему важна разница в `NULL`? Ответ проверьте через `EXPLAIN`, а не по памяти.
5. Когда оправдано создавать индекс в `init()` через `sql.create_index`, а не через `models.Index`? Сравните управление жизненным циклом (удаление, сверка, отражение в `ir.model.constraint`), реакцию на ошибку и поведение при изменении определения.
