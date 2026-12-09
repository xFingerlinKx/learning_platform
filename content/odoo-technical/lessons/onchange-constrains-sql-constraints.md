---
title: onchange в 19, @api.constrains и SQL-ограничения
slug: onchange-constrains-sql-constraints
direction: odoo-technical
module: fields
order: 60
level: advanced
kind: lesson
est_minutes: 25
summary: 'Как в Odoo 19 работают onchange, @api.constrains и SQL-ограничения: где живёт onchange, когда бежит Python-проверка и как IntegrityError превращается в ValidationError.'
outcomes:
- Где живёт onchange в 19 и кого клиент вызывает на самом деле
- Когда @api.constrains действительно выполняется
- Как работают models.Constraint и путь IntegrityError до ValidationError
prerequisites: []
tags:
- orm
- fields
- onchange
- constraints
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/orm/decorators.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/decorators.py
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
- title: odoo/orm/model_classes.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/model_classes.py
- title: odoo/orm/table_objects.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/table_objects.py
- title: odoo/service/model.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/service/model.py
- title: addons/web/models/models.py
  url: https://github.com/odoo/odoo/blob/19.0/addons/web/models/models.py
- title: odoo/addons/base/models/ir_ui_view.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_ui_view.py
- title: odoo/addons/base/models/res_partner.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/res_partner.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Последний теоретический урок модуля 3. Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/orm/decorators.py`, `odoo/orm/models.py`, `odoo/orm/model_classes.py`, `odoo/orm/table_objects.py`, `odoo/service/model.py`, `addons/web/models/models.py`, `odoo/addons/base/models/ir_ui_view.py`, `odoo/addons/base/models/res_partner.py`. Номера строк — по состоянию ветки на момент подготовки урока (HEAD `048307fa`). ORM-файлы `models.py`, `fields.py`, `decorators.py` побайтово совпадают со сверкой урока 17 (тогда HEAD был `f898bddc`); сегодняшний коммит ветки — несвязанный фикс во `web`.
:::

## 1. Тема и зачем она нужна

В [Урок 17: inverse, search для нехранимых compute и protecting](/directions/odoo-technical/lessons/inverse-search-protecting/) мы разобрали, как запись и поиск нехранимого compute доходят до настоящих колонок. Сегодня — два соседних механизма, которые часто путают и с compute, и друг с другом.

- **onchange в 19** — как форма *ещё до сохранения* дотягивает значения, предупреждения и пересчёт compute. В 19.0 сам метод `BaseModel.onchange` в ORM — заглушка: реализация живёт в модуле `web`. Клиент вызывает его, только если представление пометило поле `on_change="1"`.
- **`@api.constrains`** — Python-проверки, которые ORM запускает в `create` / `write` (и после stored-compute). Это уже не UI, а серверная валидация перед тем, как транзакция станет «готовой».
- **SQL-ограничения** (`models.Constraint` в 19, не `_sql_constraints`) — проверки PostgreSQL в момент flush. `IntegrityError` ORM переводит в `ValidationError`. Схему этих объектов мы уже разбирали в [Урок 5: Схема таблицы из кода — \_auto\_init, models.Constraint/Index и хуки модуля](/directions/odoo-technical/lessons/table-schema-auto-init-constraints/); сегодня — путь ошибки в рантайме.

В реальном проекте типичные поломки выглядят так: «в форме страна сбрасывает штат, а импорт и cron — нет» (логика сидела только в `@api.onchange`); «ограничение на сумму не срабатывает, когда меняют только количество» (в `write` не было поля из `@api.constrains`); «CHECK в Postgres показывает сырое сообщение, а не текст из модели» (для `CheckViolation` нет генерируемого текста, нужен `message` у `Constraint`).

## 2. onchange: где он живёт в 19 и кого клиент вообще вызывает

### 2.1. Заглушка в ORM, реализация в `web`

В `odoo/orm/models.py` (\~7015–7016) метод объявлен так:

```python
def onchange(self, values: dict, field_names: list[str], fields_spec: dict) -> dict:
    raise NotImplementedError("onchange() is implemented in module 'web'")
```

Если модуль `web` не загружен (например, чисто серверный скрипт без этого аддона), `onchange()` упадёт. Реальная реализация — это `_inherit = 'base'` в `addons/web/models/models.py` (\~1989). Рядом появился и пакетный вход (\~1976–1987):

```python
@api.model
def onchange_batch(self, values_list: list[dict], field_names: list[str], fields_spec: dict) -> list[dict]:
    """
    Apply onchange to a batch of new records.
    This method only supports new records, so ``self`` must be empty.
    """
    assert not self, "self must be empty"
    return [
        self.onchange(values, field_names, fields_spec)
        for values in values_list
    ]
```

`onchange_batch` — только для *новых* записей (`self` пуст). Для существующей записи клиент по-прежнему зовёт `onchange` на recordset из одного id.

Сигнатура самого `onchange` (\~1993–1998):

- `values` — текущее состояние формы (имя поля → значение);
- `field_names` — какие поля только что изменили; **пустой список** означает первый вызов при открытии новой формы;
- `fields_spec` — спецификация полей вида, в том же формате, что у `web_read`; по ней форматируют ответ.

### 2.2. Как вид решает, что поле «onchange-овое»

Клиент не гадает и не смотрит на декораторы сам. При постпроцессинге arch, если вид «умеет onchange», вызывается `_postprocess_on_change` (`ir_ui_view.py`, \~1542–1543, 1595–1621). Умеют form, list и kanban (`_onchange_able_view_*` возвращают `True`, \~1781–1793).

Метод обходит дерево, собирает `field_nodes: {Field: [узлы]}` и для каждого поля спрашивает модель:

```python
if model._has_onchange(field, field_nodes):
    for node in nodes:
        if not node.get('on_change'):
            node.set('on_change', '1')
```

`_has_onchange` — уже в ORM (`models.py`, \~6985–6992):

```python
def _has_onchange(self, field: Field, other_fields: Collection[Field]) -> bool:
    """ Return whether ``field`` should trigger an onchange event in the
        presence of ``other_fields`.
    """
    return (field.name in self._onchange_methods) or any(
        dep in other_fields
        for dep in self.pool.get_dependent_fields(field.base_field)
    )
```

Два независимых основания вернуть `True`:

1. На поле есть методы из `@api.onchange` (или синтетический обработчик `change_default`, его добавляет `_onchange_methods`, \~581–590).
2. В том же виде есть поле, которое *зависит* от этого (через дерево триггеров, уроки 15–16). Тогда изменение `name` само по себе вызовет серверный `onchange`, даже если `@api.onchange('name')` никто не писал: сервер сделает `modified()` и пересчитает compute, который виден в форме.

Это и есть «onchange в 19» в практической формулировке: UI-пересчёт — не только декоратор, но и обычный compute, если зависимость и зависимый видны в arch. Декоратор нужен для того, чего compute не делает: предупреждение, разовое присваивание, логика, которую *нельзя* выполнять в `create`/`write`.

`@api.onchange` сам по себе — тонкий `attrsetter('_onchange', args)` (`decorators.py`, \~189–235). Он не регистрирует сигналы и не патчит `write`. Сбор методов — ленивое свойство `_onchange_methods` (`models.py`, \~560–594): `getmembers`, раскладка по именам полей, предупреждение, если имя не поле, плюс `onchange_default` для `change_default=True`. Результат мемоизируется на классе реестра.

### 2.3. Алгоритм `onchange()`: NewId, два снимка, цикл методов

Разбор по `addons/web/models/models.py`, \~2021–2211. Коротко по шагам.

**0. Подготовка.** `self.env.flush_all()` — комментарий прямо говорит: «this is for tests using `Form`». Проверка прав: на существующей записи `write`, на пустом recordset (создание) — `create`. Исключение — `res.users` и `SELF_WRITEABLE_FIELDS`. Если в `field_names` есть неизвестное поле, метод возвращает `{}` и ничего не считает.

**1. Первый вызов** (`first_call = not field_names`, \~2025, 2037–2050). Пустой список имён = «форма только открылась». Тогда `field_names` заполняют всеми ключами `values` кроме `id`, для отсутствующих в `values` полей вида берут `default_get`, остальным ставят `False` — но не compute *без* зависимостей, иначе их не пересчитают.

**2. Prefetch x2many и копия кэша на NewId** (\~2052–2079). Чтобы начальный снимок не считал stored-compute на новых строках заново, с реальных строк кэш копируют на `lines.browse(map(NewId, line_ids))`.

**3. Разделить «старое» и «изменившееся».** `changed_values` вынимают из `values` по `field_names`, остаток — `initial_values` (\~2103–2104). Это ещё и защита от противоречивых x2many, которые клиент может прислать в двух полях одновременно (длинный комментарий \~2081–2101).

**4. Собрать псевдозапись.**

```python
if self:
    cache_values = {fname: self[fname] for fname in fields_spec}
    record = self.new(cache_values, origin=self)
    record._update_cache(initial_values)
else:
    initial_values.update(dict.fromkeys(field_names, False))
    record = self.new(initial_values)
```

Это `NewId`, не `create`. Дальше onchange работает только с кэшем и compute. Комментарий в `decorators.py` (\~218–227) прямо запрещает на этом recordset вызывать `create` / `read` / `write` / `unlink`.

**5. Снимок «до», запись изменений, `modified`.** `snapshot0 = RecordSnapshot(record, fields_spec, fetch=(not first_call))`. Затем `record._update_cache(changed_values)` и под `protecting` — `record.modified(...)` (\~2153–2160). На первом вызове `modified` помечают *все* поля модели, иначе дефолты и compute могут не потянуть друг друга. `protecting` здесь тот же замок, что в уроке 17: только что записанные значения не должен снести пересчёт.

**6. Цикл `@api.onchange`.** `todo` сначала — изменённые (на первом вызове ещё и все поля вида). Пока список не пуст (\~2174–2190):

- для каждого имени вызывается `record._apply_onchange_methods(field_name, result, visited_onchanges)` (`models.py`, \~6994–7013): метод получают из `_onchange_methods`, присваивания вида `self.foo = ...` идут в кэш псевдозаписи, устаревший ключ `value` в возврате тоже раскладывают, `warning` копят в `OrderedSet`;
- один и тот же метод не зовут повторно в одном проходе (`visited_onchanges`);
- если контекст `recursive_onchanges` не выключен, в `todo` попадают поля вида, которые `snapshot0.has_changed` — то есть изменились *после* предыдущего прохода (другой onchange или compute). Так цепочка `country_id` → `state_id` → ещё что-то доходит до конца.

**7. Ответ клиенту.** `snapshot1 = RecordSnapshot(record, fields_spec)`, в `result['value']` кладут `snapshot1.diff(snapshot0, force=first_call)`. Для обычных полей diff идёт через `web_read`, для x2many — список команд (`CREATE` / `UPDATE` / `DELETE` или `UNLINK` / `LINK`). Предупреждения: одно — как пришло (`type` по умолчанию `dialog`), несколько склеивают в одно диалоговое.

`RecordSnapshot` (\~2268–2376) — словарь значений по `fields_spec`, для x2many — вложенные снимки строк. `has_changed` сравнивает снимок с текущим кэшем записи; `diff` возвращает только отличия (на первом вызове — принудительно все поля вида).

### 2.4. Эталон из `res.partner`: зачем onchange, если уже есть inverse

В [Урок 17: inverse, search для нехранимых compute и protecting](/directions/odoo-technical/lessons/inverse-search-protecting/) у `company_type` был compute + inverse. В той же модели рядом стоит ещё и onchange (`res_partner.py`, \~643–645):

```python
@api.onchange('company_type')
def onchange_company_type(self):
    self.is_company = (self.company_type == 'company')
```

Это не дубль «на всякий случай». `onchange()` не вызывает `write`, значит inverse **не** выполняется, пока форму не сохранили. Без этого метода форма не обновила бы `is_company` (и всё, что от него зависит в виде) до Save. Inverse по-прежнему нужен: импорт, RPC, cron, `write` в коде onchange не увидят.

Другой типичный UI-only пример — штат при смене страны (\~586–589):

```python
@api.onchange('country_id')
def _onchange_country_id(self):
    if self.country_id and self.country_id != self.state_id.country_id:
        self.state_id = False
```

`write({'country_id': ...})` этот сброс **не** сделает. Если правило должно держаться и вне формы — это compute, inverse или `create`/`write`, а не onchange.

## 3. `@api.constrains`: когда Python-проверка действительно бежит

### 3.1. Декоратор и сбор методов

`@api.constrains` — снова `attrsetter`, плюс вариант «передать функцию, которая вернёт имена полей» (`decorators.py`, \~92–127). Документация фиксирует три ловушки, которые подтверждает и runtime:

- только простые имена, не `partner_id.customer`;
- метод зовут, только если *хотя бы одно* из объявленных полей попало в этот `create`/`write`;
- поле, которого нет в vals создания (нет в виде и нет дефолта), ограничение не разбудит — «проверить отсутствие значения» одним `@api.constrains` нельзя, нужен ещё `create`.

Сбор — свойство `_constraint_methods` (`models.py`, \~518–546). Если `_constrains` — callable, его вызывают как `func._constrains(self.sudo())` и оборачивают заново. Для каждого имени: нет такого поля — warning; поле не `store`, не `inverse` и не `inherited` — warning «not writeable». Список мемоизируют на классе реестра.

### 3.2. `_validate_fields`: sudo, пересечение имён, исключённые поля

```python
def _validate_fields(self, field_names: Iterable[str], excluded_names: Iterable[str] = ()) -> None:
    """ Invoke the constraint methods for which at least one field name is
    in ``field_names`` and none is in ``excluded_names`.
    """
    methods = self._constraint_methods
    if not methods:
        return
    # run constrains just as sudoed computed-stored fields
    # see Field.compute_value()
    records = self.sudo()
    field_names = set(field_names)
    excluded_names = set(excluded_names)
    for check in methods:
        if (not field_names.isdisjoint(check._constrains)
                and excluded_names.isdisjoint(check._constrains)):
            check(records)
```

(`models.py`, \~1253–1268.) Построчно:

1. Нет методов — сразу выход.
2. `records = self.sudo()`: проверка идёт от суперпользователя, «как stored-compute». `search` внутри ограничения тоже увидит sudo-окружение, если явно не вернуть `self.env` без sudo.
3. Метод вызывают, только если множество `field_names` пересекается с `check._constrains` и при этом `excluded_names` с ними *не* пересекается.
4. `field_names` может быть dict (`vals`): `set(vals)` — это ключи.

Ожидаемый сигнал ошибки — `ValidationError` (`exceptions.py`, \~119–125), наследник `UserError` (HTTP 422). Это не `IntegrityError` и не «сырой» `Exception`.

### 3.3. Кто вызывает `_validate_fields`

**`write`** (\~4495–4520) — два прохода, и только на реальных id (`real_recs = self.filtered('id')`). NewId, в том числе псевдозапись onchange, Python-ограничения здесь не проходят.

1. После всех `field.write` и `modified`, ещё *до* inverse: `real_recs._validate_fields(vals, inverse_fields)` — constrains, которые не ссылаются на только что пишущиеся inverse-поля.
2. После `determine_inverse`: `real_recs._validate_fields(inverse_fields)` — constrains по inverse-полям, уже когда зависимости (как `is_company`) должны быть записаны.

Зачем два раза: если ограничение читает и inverse-поле, и то, что inverse пишет, первый проход был бы слишком ранним. Если ограничение висит на поле, которое inverse пишет *под другим именем* (написали `company_type`, а `@api.constrains('is_company')`), второй проход его тоже не возьмёт — в `inverse_fields` будет `company_type`. Такое ограничение сработает, только если присваивание внутри inverse само уйдёт в вложенный `Model.write`. Это тонкое место.

**`_create`** (низкоуровневая вставка, \~4955–4956) проверяет *stored* поля: `records._validate_fields(name for data in data_list for name in data['stored'])`. Затем `create` после inverse (\~4745–4747) проверяет inversed, исключая уже проверенные stored: `data['record']._validate_fields(data['inversed'], data['stored'])`.

**Ещё одно место — stored compute** (`_compute_field_value`, \~4960–4966):

```python
def _compute_field_value(self, field: Field) -> None:
    determine(field.compute, self)
    if field.store and any(self._ids):
        fnames = [f.name for f in self.pool.field_computed[field]]
        self.filtered('id')._validate_fields(fnames)
```

Если `@api.constrains('total')`, а `total` — stored compute от строк, ограничение бежит *после пересчёта*, даже когда `write` был на строке, а не на `total`. Это важное исключение из правила «только поля из vals».

Канонический пример из `res.partner` (\~546–549):

```python
@api.constrains('parent_id')
def _check_parent_id(self):
    if self._has_cycle():
        raise ValidationError(_('You cannot create recursive Partner hierarchies.'))
```

Он сработает при `write({'parent_id': ...})` и при create, где `parent_id` попал в stored vals. Он **не** сработает в форме, пока запись не сохранили: onchange `_validate_fields` не вызывает.

## 4. SQL-ограничения: `models.Constraint` и путь `IntegrityError`

### 4.1. В 19 `_sql_constraints` больше нет

При регистрации класса `add_to_registry` пишет warning и *не* переносит старый атрибут (`model_classes.py`, \~162–164):

```python
if hasattr(model_def, '_sql_constraints'):
    _logger.warning("Model attribute '_sql_constraints' is no longer supported, "
                    "please define models.Constraint on the model.")
```

Объекты собирают в `_setup` в словарь `_table_objects`: ключ — `cons.full_name(model_cls)` (обычно `{table}_{name без ведущего '_'}`), значение — сам объект (\~455–462). В БД их применяет `_add_sql_constraints` → `obj.apply_to_database(self)` (`models.py`, \~3268–3273). Как `Constraint.apply_to_database` добавляет `ADD CONSTRAINT` через `post_constraint`, мы уже разбирали в уроке 5.

Пример с партнёра (\~326–329):

```python
_check_name = models.Constraint(
    "CHECK ( (type='contact' AND name IS NOT NULL) or (type!='contact') )",
    "Contacts require a name",
)
```

Имя в БД будет вида `res_partner_check_name`. Второй аргумент — сообщение пользователю.

### 4.2. Когда SQL вообще проверяют

Python-constrains бегут внутри `create`/`write`/`compute`, ещё до коммита, по кэшу. SQL-ограничение PostgreSQL проверяет в `INSERT`/`UPDATE`/`DELETE` — то есть когда курсор *отправляет* изменения, обычно на `flush` (урок 11). Если валидация упала в Python, flush до сюда может и не дойти; если Python промолчал (поля не было в vals, или обошли через `_write`), Postgres ещё может отказать.

Пойманный `IntegrityError` обрабатывает не модель, а `retrying` в `odoo/service/model.py` (\~192–214). После `env.cr.flush()` в том же цикле:

```python
except (IntegrityError, OperationalError, ConcurrencyError) as exc:
    ...
    if isinstance(exc, IntegrityError):
        model = env['base']
        for rclass in env.registry.values():
            if exc.diag.table_name == rclass._table:
                model = env[rclass._name]
                break
        message = env._("The operation cannot be completed: %s", model._sql_error_to_message(exc))
        raise ValidationError(message) from exc
```

Транзакцию откатывают, модель находят по `diag.table_name`, сообщение строят через `_sql_error_to_message` (`models.py`, \~3276–3291): сначала `ir.model.constraint.message`, затем `cons.get_error_message` у объекта из `_table_objects`, иначе генерик.

Генерик (`_sql_error_to_message_generic`, \~3293–3346) различает:

- `NotNullViolation` — «не задано обязательное поле»;
- `ForeignKeyViolation` / `RestrictViolation` — «другая модель использует запись, лучше архивировать»;
- `UniqueViolation` — «значение уже существует» + `diag.message_detail`;
- `CheckViolation` — **отдельного шаблона нет**, в исходнике прямо написано: «No good message can be created for psycopg2.errors.CheckViolation». Без `message` у `Constraint` (или текста в `ir.model.constraint`) пользователь увидит `exception_to_unicode(exc)` — сырое сообщение Postgres.

`ValidationError` здесь тот же класс, что у `@api.constrains`: клиент показывает его одинаково. Разница — *когда* и *кто* его поднял.

## 5. Коротко: ключевые механизмы

- В 19 `BaseModel.onchange` в ORM — заглушка; реализация в `addons/web/models/models.py`. Без модуля `web` метода нет.
- Вид ставит `on_change="1"`, если есть `@api.onchange` *или* в том же arch есть compute, зависящий от поля (`_has_onchange`). Поэтому обычный compute в форме ведёт себя как onchange без декоратора.
- Серверный `onchange` работает на `self.new()` (NewId): дефолты / кэш, два `RecordSnapshot`, `modified` + `protecting`, цикл `_apply_onchange_methods`, `diff` в формате `web_read`/команд. `create`/`write` он не вызывает, `@api.constrains` не запускает.
- `@api.onchange` — UI-only. Импорт, RPC, cron, `write` в коде его не видят. То, что должно быть инвариантом данных, живёт в compute / inverse / constrains / SQL.
- `_validate_fields` бежит как `sudo()`, фильтрует методы пересечением имён и необязательным exclude. В `write` — два прохода (до и после inverse) и только `filtered('id')`. Stored compute проверяют отдельно после пересчёта.
- Ловушка декоратора: ограничение не вызывают, если ни одно его поле не входило в этот `create`/`write` (исключение — последующий stored compute).
- `_sql_constraints` в 19 не поддерживается, только `models.Constraint` / `Index` / `UniqueIndex`. `IntegrityError` на flush в `retrying` становится `ValidationError`. Для `CHECK` своё сообщение нужно задавать явно.

## 6. Практическое задание (локальный Odoo 19, `odoo-bin shell`)

Работайте на копии базы, не на проде. Цель — увидеть разницу onchange / constrains / SQL, а не собрать модуль.

1. **Onchange живёт только в UI.** В форме партнёра смените страну на другую, у которой текущий штат не живёт: штат должен сброситься (`_onchange_country_id`). Затем в шелле на том же партнёре:

```python
p = env['res.partner'].browse(ID)
old_state, old_country = p.state_id, p.country_id
other = env['res.country'].search([('id', '!=', old_country.id)], limit=1)
p.write({'country_id': other.id})
print(p.state_id, p.country_id)
env.cr.rollback()
```

Штат не должен сброситься: `write` не вызывает `@api.onchange`. Найдите в исходнике, почему.

2. **Тот же сценарий через `Form`.** Это серверная имитация формы, она как раз зовёт `onchange`:

```python
from odoo.tests.form import Form
p = env['res.partner'].browse(ID)
with Form(p) as f:
    f.country_id = env['res.country'].search([('code', '=', 'BE')], limit=1)
    print('state in form', f.state_id)
# после выхода из with форма сохраняется; при необходимости rollback
```

Сравните `state_id` с пунктом 1. Откройте `odoo/tests/form.py` и найдите, где `Form` вызывает `onchange` (создание — с пустым списком имён, присвоение поля — с его именем).

3. **Constrains и множество полей.** Найдите `_check_parent_id` на `res.partner`. Попробуйте `write({'parent_id': p.id})` на партнёре — должен выйти `ValidationError` про рекурсию. Затем `write` только какого-нибудь другого поля (например, комментария) на том же партнёре с уже корректным `parent_id`: ограничение не должно вызываться. Свяжите это с условием `field_names.isdisjoint(check._constrains)`.
4. **SQL CHECK и сообщение.** В исходнике `res.partner` найдите `_check_name = models.Constraint(...)`. Через shell или UI попробуйте сделать контакт (`type='contact'`) без имени так, чтобы строка дошла до flush (не через форму, которая может не дать сохранить раньше). Поймайте `ValidationError` и пройдите путь `retrying` → `_sql_error_to_message` → `message` объекта. Почему для `CHECK` нельзя положиться на генерик?

## 7. Вопросы уровня эксперта

1. В форме меняют `company_type`. Почему без `onchange_company_type` значение `is_company` не обновится до Save, хотя у поля уже есть inverse `_write_company_type`? В какой момент inverse всё-таки выполнится и какой путь (`__set__` / `write` / `protecting`) из урока 17 здесь работает? Что было бы, если бы ту же строку `self.is_company = ...` оставили только в onchange и убрали inverse?
2. `_has_onchange(field, field_nodes)` возвращает `True` для поля, на котором нет ни одного `@api.onchange`. Приведите точное условие из исходника и опишите, что сделает серверный `onchange`, когда клиент пришлёт только это поле в `field_names`. Зачем тогда вообще нужен `@api.onchange`, если compute в виде и так пересчитается?
3. У модели есть `@api.constrains('state')`, внутри: если `state == 'done'` и `amount <= 0`, поднять `ValidationError`. Запись уже в `done`, вызывают `write({'amount': 0})`. Сработает ли ограничение? Почему? Как сделать так, чтобы инвариант «done ⇒ amount > 0» держался и в этом случае, не ломая лишними проверками каждый `write` по другим полям?
4. `write` вызывает `_validate_fields` дважды: сначала `_validate_fields(vals, inverse_fields)`, затем `_validate_fields(inverse_fields)`. Что именно исключает первый вызов? Почему нельзя обойтись одним вызовом `_validate_fields(vals)` после inverse? Как в эту схему встраивается `_compute_field_value` для stored compute?
5. Пользователь сохраняет форму, Python-constrains проходят, а на `env.cr.flush()` Postgres поднимает `IntegrityError` по `CHECK`. Кто и где превращает это в `ValidationError`? Откуда берётся текст, если у `models.Constraint` пустой `message`, и чем этот случай отличается от `UniqueViolation` на том же пути? Почему `_sql_constraints = [...]` в классе модели 19.0 для этого уже не поможет?
