---
title: Как registry отражается в базе — ir.model, ir.model.fields и XML id
slug: registry-reflection-ir-model
direction: odoo-technical
module: registry
order: 40
level: advanced
kind: lesson
est_minutes: 20
summary: Как Registry.init_models превращает классы моделей в записи ir.model и ir.model.fields, создаёт XML id и удаляет исчезнувшие поля.
outcomes:
- Как _reflect_models и _reflect_fields сравнивают код и базу и делают upsert
- Почему у модели несколько XML id и как они связаны с модулями
- Что происходит, когда поле или модель исчезают из кода, и роль _process_end
- 'Как ручные поля идут в обратном направлении: из базы в registry'
prerequisites: []
tags:
- orm
- registry
- ir-model
- xml-id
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

В уроках 2 и 3 мы собрали класс модели и её поля **в памяти**: это `registry`. Но в базе есть второй «каталог» тех же моделей и полей: таблицы `ir_model`, `ir_model_fields`, `ir_model_fields_selection`, `ir_model_constraint`, `ir_model_inherit`. Сегодня разбираем, как registry **отражается** (reflect) в эти таблицы и почему от этого зависят очень практичные вещи:

- `model_id:model_sale_order` в `ir.model.access.csv` и `field_sale_order__partner_id` в данных и view работают только потому, что при загрузке модуля создаются XML id для моделей и полей.
- Удалили stored-поле из кода, обновили модуль, и колонка в PostgreSQL **исчезла вместе с данными**. Это делает не «магия», а `_process_end` и `ir.model.fields.unlink`.
- Отчёты, экспорт, трекинг, Studio, `ir.rule` и `ir.model.access` ссылаются на записи `ir.model` / `ir.model.fields`, а не на Python-классы.
- Перенос поля из одного модуля в другой без потери колонки упирается ровно в механику XML id, которую мы сегодня читаем.

## 2. Где запускается отражение: `Registry.init_models`

Файл [`odoo/orm/registry.py`](https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py). Из урока 1 вы помните, что `load_module_graph` для каждого устанавливаемого/обновляемого модуля вызывает `registry.init_models(env.cr, model_names, {'module': package.name}, ...)`. Внутри:

```python
for model in models:
    model._auto_init()
    model.init()

env['ir.model']._reflect_models(model_names)
env['ir.model.fields']._reflect_fields(model_names)
env['ir.model.fields.selection']._reflect_selections(model_names)
env['ir.model.constraint']._reflect_constraints(model_names)
env['ir.model.inherit']._reflect_inherits(model_names)

self._ordinary_tables = None

while self._post_init_queue:
    func = self._post_init_queue.popleft()
    func()
```

Построчно:

1. Сначала `_auto_init()` и `init()` — схема таблиц (колонки, NOT NULL, индексы) приводится к коду. Отражение в `ir_*` идёт **после** схемы.
2. Пять `_reflect_*` по очереди: модели → поля (полям нужен `model_id`) → значения selection → SQL-ограничения → связи `_inherit`.
3. `_post_init_queue` — отложенные функции. Как увидим ниже, туда кладётся `mark_modified`, чтобы зависимые compute-поля на `ir.model*` пересчитались после того, как все строки уже в базе.\
   Важная деталь: `env` здесь создан как `Environment(cr, SUPERUSER_ID, context)`, а `context` — это `{'module': package.name}`. Ключ `module` потом решает, будут ли созданы XML id.

## 3. `_reflect_models`: diff кортежей и upsert

Файл [`odoo/addons/base/models/ir_model.py`](https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_model.py). Что именно пишется про модель:

```python
def _reflect_model_params(self, model):
    """ Return the values to write to the database for the given model. """
    return {
        'model': model._name,
        'name': model._description,
        'order': model._order,
        'info': next(cls.__doc__ for cls in self.env.registry[model._name].mro() if cls.__doc__),
        'state': 'manual' if model._custom else 'base',
        'abstract': model._abstract,
        'transient': model._transient,
        'fold_name': model._fold_name,
    }
```

- `info` берётся из первого docstring по **MRO** собранного класса (урок 2): поэтому docstring последнего наследника «перекрывает» исходный.
- `state` — `manual` только для моделей, созданных из базы (`_custom`, урок 3), иначе `base`.\
  Теперь сам алгоритм:

```python
rows = [
    self._reflect_model_params(self.env[model_name])
    for model_name in model_names
]
cols = list(unique(['model'] + list(rows[0])))
expected = [tuple(row[col] for col in cols) for row in rows]

model_ids = {}
existing = {}
for row in select_en(self, ['id'] + cols, model_names):
    model_ids[row[1]] = row[0]
    existing[row[1]] = row[1:]

# create or update rows
rows = [row for row in expected if existing.get(row[0]) != row]
if rows:
    ids = upsert_en(self, cols, rows, ['model'])
    for row, id_ in zip(rows, ids):
        model_ids[row[0]] = id_
    self.pool.post_init(mark_modified, self.browse(ids), cols[1:])
```

1. `expected` — список кортежей «как должно быть по коду».
2. `select_en` делает **один** `SELECT ... WHERE model IN (...)`; переводимые колонки (`name`, `info` — jsonb) читаются как `col->>'en_US'`, чтобы сравнивать со строками из кода.
3. Сравнение целых кортежей: если в базе всё совпадает, **ни одного UPDATE не будет**. Это ключ к скорости `-u` на больших базах.
4. Изменившиеся/новые строки уходят в `upsert_en` одним запросом.
5. ORM при этом не используется для записи (нет `create`/`write`), поэтому кэш и зависимости надо поправить вручную: `post_init(mark_modified, ...)`.

### `upsert_en` и переводы

```python
query = SQL("""
    INSERT INTO %(table)s (%(cols)s) VALUES %(values)s
    ON CONFLICT (%(conflict)s) DO UPDATE SET (%(cols)s) = (%(excluded)s)
    RETURNING id
    """,
```

- Конфликт для `ir_model` — по `model` (есть `models.Constraint('UNIQUE (model)', ...)`), для `ir_model_fields` — по `(model, name)`.
- Значения переводимых колонок оборачиваются в `Json({'en_US': val})`.
- Для полей с `translate is True` в `SET` стоит `CASE`: если английский исходник **изменился**, старые переводы выбрасываются (`THEN new`), иначе новый `en_US` вливается в существующий jsonb (`COALESCE(old, '{}'::jsonb) || new`), и переводы на другие языки сохраняются.

### `mark_modified`

```python
def mark_modified(records, fnames):
    """ Mark the given fields as modified on records. """
    # protect all modified fields, to avoid them being recomputed
    fields = [records._fields[fname] for fname in fnames]
    with records.env.protecting(fields, records):
        records.modified(fnames)
```

Это мостик к модулю 3: прямой SQL обошёл ORM, поэтому зависимые от этих колонок compute-поля нужно пометить на пересчёт (`modified`), а сами записанные поля — защитить (`protecting`), чтобы ORM не попытался их «пересчитать» поверх только что записанных значений.

## 4. XML id модели: почему у `res.partner` их много

Конец `_reflect_models`:

```python
module = self.env.context.get('module')
if not module:
    return

data_list = []
for model_name, model_id in model_ids.items():
    model = self.env[model_name]
    if model._module == module:
        # model._module is the name of the module that last extended model
        xml_id = model_xmlid(module, model_name)
        record = self.browse(model_id)
        data_list.append({'xml_id': xml_id, 'record': record})
self.env['ir.model.data']._update_xmlids(data_list)
```

и

```python
def model_xmlid(module, model_name):
    """ Return the XML id of the given model. """
    return '%s.model_%s' % (module, model_name.replace('.', '_'))
```

- Без `module` в контексте XML id не создаются вовсе. Это важно для второго прохода `models_to_check` в конце `load_modules`: там контекст `{'models_to_check': True, 'update_custom_fields': True}`, строки `ir_model*` обновляются, а XML id — нет.
- `model._module` — модуль, который **последним** расширил модель на момент загрузки текущего модуля. Пока грузится, скажем, модуль `X`, расширяющий `res.partner`, последним расширителем является сам `X`, поэтому он получает свой `X.model_res_partner`. Так у одной записи `ir.model` появляется много XML id от разных модулей. Проверьте это на практике (задание ниже).

## 5. `_reflect_fields`: то же самое, но для полей

Параметры поля (фрагмент, полностью — строки около `_reflect_field_params`):

```python
return {
    'model_id': model_id,
    'model': field.model_name,
    'name': field.name,
    'field_description': field.string,
    'ttype': field.type,
    'state': 'manual' if field.manual else 'base',
    'relation': field.comodel_name or None,
    'index': bool(field.index),
    'store': bool(field.store),
    'related': field.related or None,
    'readonly': bool(field.readonly),
    'required': bool(field.required),
    'selectable': bool(field.search or field.store),
    'relation_table': field.relation if field.type == 'many2many' else None,
    # ...
}
```

Это снимок **итогового** объекта `Field` после `_setup` (урок 3), то есть после слияния атрибутов всех `_inherit`. `selectable` — поле можно использовать в поиске, если оно stored или у него есть `search=`.\
Алгоритм diff/upsert тот же, ключ — `(model, name)`. Перед этим метод ещё логирует предупреждение, если у двух полей одной модели одинаковый `string` («Two fields ... have the same label»).\
Самое интересное — кому достаётся XML id поля:

```python
for (field_model, field_name), field_id in field_ids.items():
    model = self.env[field_model]
    field = model._fields.get(field_name)
    if field and (
        module == model._original_module
        or module in field._modules
        or any(
            # module introduced field on model by inheritance
            field_name in self.env[parent]._fields
            for parent, parent_module in model._inherit_module.items()
            if module == parent_module
        )
    ):
        xml_id = field_xmlid(module, field_model, field_name)
```

Три случая, когда модуль получает `module.field_<model>__<name>`:

1. Модуль **создал** модель (`_original_module`, ставится в `model_classes.py` при первом определении) — он получает XML id на все её поля, включая унаследованные и магические.
2. Модуль **определял или переопределял** это поле: `field._modules` — кортеж модулей, чьи определения поля слились при `_get_attrs` (урок 3).
3. Модуль добавил модели родителя через `_inherit` (`_inherit_module` — словарь «родитель → модуль, который его подключил»), и поле пришло от этого родителя. Например, модуль, который добавил `mail.thread` к своей модели, получает XML id на `message_ids` и прочие поля миксина.

## 6. Обратная сторона: как поле исчезает из базы

`_update_xmlids` после записи в `ir_model_data` делает:

```python
# update loaded_xmlids
self.pool.loaded_xmlids.update("%s.%s" % row[:2] for row in rows)
```

`registry.loaded_xmlids` — множество всех XML id, которые были «подтверждены» в ходе текущей загрузки (из данных модуля и из reflect). В конце `load_modules` (шаг 4 в [`odoo/modules/loading.py`](https://github.com/odoo/odoo/blob/19.0/odoo/modules/loading.py)) вызывается `env['ir.model.data']._process_end(registry.updated_modules)`:

```python
query = """ SELECT id, module || '.' || name, model, res_id FROM ir_model_data
            WHERE module IN %s AND res_id IS NOT NULL AND COALESCE(noupdate, false) != %s ORDER BY id DESC
        """
self.env.cr.execute(query, (tuple(modules), True))
for (id, xmlid, model, res_id) in self.env.cr.fetchall():
    if xmlid in loaded_xmlids:
        continue
    ...
    # if the record has other associated xids, only remove the xid
    if self.search_count([
        ("model", "=", model),
        ("res_id", "=", res_id),
        ("id", "!=", id),
        ("id", "not in", bad_imd_ids),
    ]):
        bad_imd_ids.append(id)
        continue

    _logger.info('Deleting %s@%s (%s)', res_id, model, xmlid)
    record = Model.browse(res_id)
    if record.exists():
        module = xmlid.split('.', 1)[0]
        record = record.with_context(module=module)
        self._process_end_unlink_record(record)
```

- Берутся все XML id обновлённых модулей с `noupdate=False`, которых нет в `loaded_xmlids`. Вы удалили поле из кода → `_reflect_fields` больше не создал `my_module.field_x__old` → он «осиротел».
- Если на ту же запись `ir.model.fields` есть **другие** XML id (поле ещё объявлено в другом модуле), удаляется только сам XML id, запись живёт.
- Иначе запись удаляется. Весь цикл идёт с контекстом `_force_unlink` (`MODULE_UNINSTALL_FLAG`).\
  Что делает `ir.model.fields.unlink`:

```python
# clean the registry from the fields to remove
self.pool.registry_invalidated = True
self.pool._discard_fields(fields)
...
model_names = self.mapped('model')
self._drop_column()
res = super(IrModelFields, self).unlink()

# The field we just deleted might be inherited, and the registry is
# inconsistent in this case; therefore we reload the registry.
if not self.env.context.get(MODULE_UNINSTALL_FLAG):
    # setup models; this re-initializes models in registry
    self.env.flush_all()
    self.pool._setup_models__(self.env.cr, model_names)
```

и в `_drop_column`:

```python
if field.store:
    if is_model and sql.column_exists(self.env.cr, model._table, field.name) and \
            sql.table_kind(self.env.cr, model._table) == sql.TableKind.Regular:
        self.env.cr.execute(SQL('ALTER TABLE %s DROP COLUMN %s CASCADE',
            SQL.identifier(model._table), SQL.identifier(field.name),
        ))
```

Итог: удалённое из кода stored-поле при `-u` модуля превращается в `ALTER TABLE ... DROP COLUMN ... CASCADE`. Данные исчезают. Именно поэтому переименование поля без `pre`-миграции (модуль 9) = потеря данных: старая колонка будет удалена, новая создана пустой.

::: warning
Колонку **не** удаляет `_check_removed_columns`: он вызывается на шаге 4 для каждой модели из `ir_model` и только снимает `NOT NULL` с «лишних» колонок, которых нет в коде (с `log=True` пишет debug-сообщение). Удаление делает именно `_process_end` → `unlink` → `_drop_column`.
:::

## 7. Ручные поля: обратное направление

Для `state = 'manual'` направление обратное: не код → база, а база → код. Это вы видели в уроке 3 (`_add_manual_fields`). Источник данных:

```python
@tools.ormcache(cache='stable')
def _all_manual_field_data(self):
    cr = self.env.cr
    # we cannot use self._fields to determine translated fields, as it has not been set up yet
    cr.execute("""
        SELECT *, field_description->>'en_US' AS field_description, help->>'en_US' AS help
        FROM ir_model_fields
        WHERE state = 'manual'
    """)
```

Один SQL на все ручные поля, кэш `stable` — он сбрасывается при перезагрузке registry. Поэтому `ir.model.fields` в базе — одновременно «зеркало» registry для `base`-полей и «источник истины» для `manual`-полей.

## 8. Коротко: ключевая механика

- `init_models` → `_auto_init`/`init` (схема) → пять `_reflect_*` → `post_init` очередь.
- Reflect = «ожидаемые кортежи» vs `select_en` → `upsert_en` только изменившихся строк, без ORM; затем `mark_modified` под `protecting`.
- XML id создаются только при `module` в контексте: модель — модулю, который последним её расширил; поле — создателю модели, модулям из `field._modules` и модулю, подключившему родителя через `_inherit`.
- `_update_xmlids` пополняет `loaded_xmlids`; `_process_end` удаляет записи с неподтверждёнными XML id; для полей это `DROP COLUMN ... CASCADE`.
- Если у записи есть другой XML id, удаляется только XML id.

## 9. Практика на локальном Odoo 19

1. Создайте модуль `lesson4_a` с моделью `lesson4.item` и stored-полями `name`, `old_code` (Char). Установите, заполните пару записей.
2. В `odoo-bin shell` выполните:

```python
env.cr.execute("""
    SELECT module, name FROM ir_model_data
    WHERE model IN ('ir.model', 'ir.model.fields')
      AND (name = 'model_res_partner' OR name LIKE 'field_lesson4_item__%')
    ORDER BY name, module
""")
for row in env.cr.fetchall():
    print(row)
```

Посмотрите, сколько XML id у `model_res_partner` в вашей базе и у каких модулей. Объясните список через условие `model._module == module`.\
3. Создайте второй модуль `lesson4_b` (зависит от `lesson4_a`), в котором `_inherit = 'lesson4.item'` **переобъявляет** `old_code` с другим `string`. Обновите оба. Проверьте, у каких модулей теперь есть `field_lesson4_item__old_code`.\
4. Удалите `old_code` только из `lesson4_a`, обновите `-u lesson4_a`. Колонка осталась? Почему? Затем удалите поле и из `lesson4_b`, обновите оба модуля с `--log-level=info` и найдите в логе строку `Deleting ... (… field_lesson4_item__old_code)`. Проверьте в `psql`, что колонки больше нет.\
5. Бонус: запустите `-u lesson4_a` второй раз без изменений с `--log-sql` и убедитесь, что `INSERT ... ON CONFLICT` в `ir_model_fields` для этой модели не появляется. Объясните, какая строка кода это обеспечивает.

## 10. Вопросы уровня эксперта

1. Почему после `-u` модуля без изменений в коде `_reflect_fields` не делает ни одного `INSERT ... ON CONFLICT` в `ir_model_fields`? Что именно сравнивается и почему переводимые колонки читаются через `->>'en_US'`?
2. Поле `x_code` объявлено в модулях `A` и `B` (B наследует модель из A). Вы удаляете его из `A` и делаете `-u A`. Что произойдёт с колонкой и с XML id? А если удалить его из обоих и обновить только `B`?
3. Зачем после `upsert_en` вызывается `mark_modified` через `post_init`, и что сломалось бы без `env.protecting(...)` внутри него?
4. Во втором проходе `init_models` с `{'models_to_check': True}` строки `ir_model_fields` обновляются, а XML id — нет. По какой строке кода это видно, и какую проблему этот проход решает (вспомните комментарий про модули B и C в `load_modules`)?
5. Вы переименовываете stored-поле `ref_old` → `ref_new` в коде без миграционного скрипта. Опишите по шагам, какие методы и SQL выполнятся при `-u` и в каком порядке, и чем закончится для данных.
