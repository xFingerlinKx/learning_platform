---
title: Как модель получает свои поля (_setup, add_field, _inherits, ручные поля)
slug: model-fields-setup-and-inherits
direction: odoo-technical
module: registry
order: 30
level: advanced
kind: lesson
est_minutes: 20
summary: 'Как строится model_cls._fields: определения полей, setup_model_classes, слияние атрибутов по MRO, _inherits и ручные поля x_ из базы.'
outcomes:
- Как поля регистрируются при объявлении класса и собираются по reversed(MRO)
- 'Этапы setup_model_classes: _prepare_setup, _setup, _setup_fields'
- Как работают _inherits и унаследованные поля, и зачем нужен ondelete='cascade'
- Как подключаются ручные поля и почему битое ручное поле не роняет registry
prerequisites: []
tags:
- orm
- registry
- fields
- inherits
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/orm/model_classes.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/model_classes.py
- title: odoo/orm/fields.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
- title: odoo/addons/base/models/ir_model.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_model.py
status: published
updated: 2026-12-09
lang: ru
---

## 1. Зачем это в реальных проектах

Во втором уроке мы собрали класс модели в registry и разобрались с MRO. Но класс с правильным MRO ещё не знает свои поля: `model_cls._fields` строится отдельно, на этапе `setup_model_classes`. Отсюда растут вполне практические вещи:

- почему переопределение поля в наследнике **сливает** параметры, а не заменяет поле целиком, и почему смена типа поля их сбрасывает;
- почему поле из `_inherits` ведёт себя как related, но с проверкой прав (а не через sudo, как обычный related);
- почему `_inherits` падает с `TypeError`, если забыть `ondelete='cascade'`;
- откуда берутся поля `x_` из Studio и почему битое ручное поле не роняет весь registry, а битое поле в Python-коде роняет.

Весь код ниже из `odoo/orm/model_classes.py` и `odoo/orm/fields.py` ветки 19.0 (сверено с GitHub сегодня).

## 2. Разбор исходников

### 2.1. Где поля «запоминаются» при объявлении класса

Когда Python выполняет тело класса, для каждого атрибута-поля вызывается `Field.__set_name__` (стандартный протокол дескрипторов). Сначала `MetaModel.__new__` заводит пустой список:

```python
# odoo/orm/models.py, MetaModel.__new__
# this collects the fields defined on the class (via Field.__set_name__())
attrs.setdefault('_field_definitions', [])
```

А потом поле само себя туда кладёт:

```python
# odoo/orm/fields.py, Field.__set_name__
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

- `pool is None` означает «класс-определение» (то, что вы пишете в модуле), а не registry-класс. Только такие поля попадают в `_field_definitions` и получают `_module`.
- **Direct-поле** — не-related поле. Его можно настроить сразу из класса-определения и даже **шарить между registry** разных баз (экономия памяти; комментарий в `fields.py` прямо так и пишет).
- **Toplevel-поле** — поле, которое лежит на registry-классе. После настройки у него выбрасываются `_args__` (и `_base_fields__`, кроме related), потому что повторно «с нуля» его не собирают.

### 2.2. Порядок: setup\_model\_classes

```python
# odoo/orm/model_classes.py
def setup_model_classes(env: Environment):
    registry = env.registry
    _prepare_setup(registry['ir.model'])
    if registry._init_modules:
        _add_manual_models(env)
    models_classes = list(registry.values())
    for model_cls in models_classes:
        _prepare_setup(model_cls)
    for model_cls in models_classes:
        _setup(model_cls, env)
    for model_cls in models_classes:
        _setup_fields(model_cls, env)
    for model_cls in models_classes:
        model_cls(env, (), ())._post_model_setup__()
```

Четыре прохода по всем моделям, и это важно: **сначала у всех моделей определяется набор полей** (`_setup`), и только потом поля настраиваются полностью (`_setup_fields`). Иначе related-поле не нашло бы поле на другой модели, которая ещё не собрана. `ir.model` готовят первым, потому что `_add_manual_models` вызывает `env['ir.model']._instanciate_attrs`, а его переопределяют модули (комментарий в коде приводит пример `is_mail_thread`). Ручные модели добавляются только если `registry._init_modules` не пуст, то есть когда хотя бы базовые модули уже загружены.

### 2.3. \_setup: шаг 1 — слияние определений поля

```python
model_cls._model_classes__ = tuple(c for c in model_cls.mro() if getattr(c, 'pool', None) is None)

for name in model_cls._fields:
    discardattr(model_cls, name)
model_cls._fields__.clear()

definitions = defaultdict(list)
for cls in reversed(model_cls._model_classes__):
    if isinstance(cls, models.MetaModel):
        for field in cls._field_definitions:
            definitions[field.name].append(field)
...
    if len(fields_) == 1 and fields_[0]._direct and fields_[0].model_name == model_cls._name:
        model_cls._fields__[name] = fields_[0]
    else:
        Field = type(fields_[-1])
        add_field(model_cls, name, Field(_base_fields__=tuple(fields_)))
```

- `_model_classes__` — все классы-определения в MRO, без registry-классов. Это кэш, который потом использует `resolve_mro`.
- Старые поля снимаются с класса и `_fields__` очищается: `_setup` можно вызвать повторно (например, при установке нового модуля), и он пересоберёт всё с нуля.
- Обход `reversed(MRO)` = от самого базового определения к самому последнему переопределению. Поэтому в `definitions[name]` поля лежат **в порядке переопределения**.
- Оптимизация: если поле определено ровно один раз, оно direct и объявлено на этой же модели — объект поля используется **как есть**, без копии. Это и есть «шаринг» direct-полей.
- Иначе создаётся **новое** поле типа последнего определения, а все определения передаются ему в `_base_fields__`. Заметьте: поле, пришедшее с абстрактного миксина (`model_name` другой), всегда копируется.

Между этими кусками есть ещё одна страховка: если по базе поле сейчас переводимое (`_database_translated_fields`) или company\_dependent (колонка `jsonb`), а в коде этот флаг пропал, ORM дописывает в список фиктивное переопределение с `translate`/`company_dependent=True`, чтобы не сконвертировать колонку и не потерять данные.

### 2.4. Как сливаются параметры: Field.\_get\_attrs

```python
# odoo/orm/fields.py
for field in self._args__.get('_base_fields__', ()):
    if not isinstance(self, type(field)):
        # 'self' overrides 'field' and their types are not compatible;
        # so we ignore all the parameters collected so far
        attrs.clear()
        modules.clear()
        continue
    attrs.update(field._args__)
    if field._module:
        modules.append(field._module)
attrs.update(self._args__)
```

- Параметры накапливаются `dict.update` по порядку переопределения: последнее слово за последним модулем. Поэтому `name = fields.Char(required=True)` в наследнике сохраняет `string`, `size` и прочее из базового определения.
- Если тип поменялся на несовместимый (итоговое поле не является экземпляром класса предыдущего определения), всё накопленное **выбрасывается**. Поменяли `Char` на `Selection` — и все прежние параметры потеряны, нужно объявить их заново.
- `_modules` — кортеж всех модулей, определявших поле; `_module` — последний. Это потом влияет на xml\_id поля в `ir.model.fields`.
- Дальше в том же методе выставляются умолчания: для `compute` — `store=False`, `compute_sudo=store`, `readonly = not inverse`; для `related` — `compute_sudo` берётся из `related_sudo` (по умолчанию `True`), `copy=False`, `readonly=True`.

### 2.5. add\_field: защита от случайных полей

```python
def add_field(model_cls, name, field):
    is_class_field = any(
        isinstance(getattr(model, name, None), fields.Field)
        for model in [model_cls] + [model_cls.pool[inherit] for inherit in model_cls._inherits]
    )
    if not (is_class_field or model_cls.pool['ir.model.fields']._is_manual_name(None, name)):
        raise ValidationError(...)
    ...
    setattr(model_cls, name, field)
    field._toplevel = True
    field.__set_name__(model_cls, name)
    model_cls._fields__[name] = field
```

- Добавить можно только поле, которое уже есть как атрибут класса (в том числе на родителе из `_inherits`), либо поле с именем на `x_` (`_is_manual_name` в `ir_model.py` — это просто `name.startswith('x_')`).
- `_toplevel = True` ставится **до** `__set_name__`, поэтому новое поле сразу проходит `_setup_attrs__` (то есть `_get_attrs` со слиянием) и освобождает `_args__`. Поскольку `model_cls` — registry-класс (`pool` не None), в `_field_definitions` он не попадает.

### 2.6. \_setup: шаги 2–3 — ручные поля и \_inherits

```python
    # 2. add manual fields
    if model_cls.pool._init_modules:
        _add_manual_fields(model_cls, env)

    # 3. make sure that parent models determine their own fields, then add
    # inherited fields to model_cls
    _check_inherits(model_cls)
    for parent_name in model_cls._inherits:
        _setup(model_cls.pool[parent_name], env)
    _add_inherited_fields(model_cls)
```

Ручные поля добавляются **после** полей из кода и только если имени ещё нет в `_fields`: `if name not in model_cls._fields and field_data['state'] == 'manual'`. Ошибка создания ручного поля ловится и логируется (`"Failed to load field %s.%s: skipped"`), registry продолжает собираться.

Затем `_check_inherits` требует, чтобы для каждого `_inherits` было поле many2one с `delegate`, `required` и `ondelete` из `('cascade', 'restrict')`, иначе `TypeError`. Родитель настраивается рекурсивно (защита от повторной работы — флаг `_setup_done__`), и только потом:

```python
def _add_inherited_fields(model_cls):
    if model_cls._abstract or not model_cls._inherits:
        return
    to_inherit = {
        name: (parent_fname, field)
        for parent_model_name, parent_fname in model_cls._inherits.items()
        for name, field in model_cls.pool[parent_model_name]._fields.items()
    }
    for name, (parent_fname, field) in to_inherit.items():
        if name not in model_cls._fields:
            field_cls = type(field)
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

- Делегированное поле — это **related** того же типа с путём `partner_id.name`.
- `related_sudo=False`: чтение идёт с правами текущего пользователя, в отличие от обычного related (там по умолчанию sudo).
- Локально определённое поле **побеждает** (`if name not in model_cls._fields`) — так у `res.users` свои `id`, `create_date` и т.п., а не партнёрские.
- При нескольких родителях в `_inherits` одноимённые поля перезаписывают друг друга в dict-comprehension: побеждает **последний** родитель в порядке словаря.
- В `Field.setup_related` для `inherited`-поля дополнительно: `inverse` ставится всегда (`if self.inherited or not (...readonly)`), поэтому запись через делегированное поле работает; `required` копируется с исходного поля; `inherited_field` указывает на поле родителя, а свойство `base_field` проходит по цепочке до самого исходного.

### 2.7. Шаги 4–7 и окончательная настройка

После сбора полей `_setup` ставит `_setup_done__ = True`, вызывает `field.prepare_setup()` (сбрасывает `field._setup_done = False`), вычисляет `_rec_name` (явный, иначе `name`, для кастомных моделей `x_name`), `_active_name` (только `active` или `x_active`) и собирает `_table_objects` (Constraint/Index из всех классов-определений).

Полная настройка — в `_setup_fields`:

```python
for name, field in model_cls._fields.items():
    try:
        field.setup(model)
    except Exception:
        if field.base_field.manual:
            bad_fields.append(name)
            continue
        raise
...
for name in bad_fields:
    pop_field(model_cls, name)
```

Здесь и есть ответ на вопрос «почему битое поле из Studio не роняет сервер»: ошибка в ручном поле (например, related через ещё не загруженный many2one) приводит к `pop_field`, а ошибка в поле из кода пробрасывается дальше. `Field.setup` валидирует неизвестные параметры (`_extra_keys__` → предупреждение `unknown parameter`, если модель не разрешила их через `_valid_field_parameter`) и разветвляется на `setup_related` / `setup_nonrelated`.

### 2.8. Ручные модели

```python
env.cr.execute("SELECT *, name->>'en_US' AS name FROM ir_model WHERE state = 'manual'")
for model_data in env.cr.dictfetchall():
    attrs = env['ir.model']._instanciate_attrs(model_data)
    ...
    model_def = type('CustomDefinitionModel', (models.Model,), attrs)
    add_to_registry(env.registry, model_def)
```

Модель `x_` из Studio — это класс, созданный через `type()` на лету и пропущенный через тот же `add_to_registry` из прошлого урока. Перед этим все `_custom`-модели удаляются из registry и из `_inherit_children` родителей, так что при каждой полной настройке они пересоздаются из таблицы. Если таблица модели оказалась не обычной таблицей (например, view), ORM выключает `_auto` и определяет `_log_access` по реальным колонкам.

## 3. Коротко: ключевая механика

::: tip
1. Поля класса-определения регистрируются в `_field_definitions` через `__set_name__`.
2. `setup_model_classes`: `_prepare_setup` → `_setup` (набор полей) для всех → `_setup_fields` (полная настройка) для всех → `_post_model_setup__`.
3. Определения поля собираются по `reversed(MRO)`; единственное direct-поле своей модели шарится, остальные пересоздаются с `_base_fields__`.
4. `_get_attrs` сливает параметры по порядку; смена типа на несовместимый сбрасывает накопленное.
5. `add_field` пускает только существующие атрибуты класса (или родителей из `_inherits`) и имена `x_`.
6. `_inherits` = related-поля с `related_sudo=False`, inverse всегда, локальные поля приоритетнее.
7. Ручные поля и модели читаются из `ir_model*`; их ошибки глушатся, ошибки полей из кода — нет.
:::

## 4. Практика (локальный Odoo 19)

1. Модуль `lesson3_a`: модель `l3.base` с полем `code = fields.Char(string="Код", size=8, help="A")`. Модуль `lesson3_b` (зависит от a): `_inherit = 'l3.base'`, `code = fields.Char(required=True)`. Модуль `lesson3_c` (зависит от b): то же поле переопределить как `fields.Text()`.
2. В `odoo shell` после установки a+b, затем после c, выведите: `f = env['l3.base']._fields['code']; f.string, f.size, f.required, f.help, f._modules, type(f)`. Объясните каждое значение через `_get_attrs` (подсказка: проверьте, является ли `Text` подклассом `Char` в `odoo/orm/fields_textual.py`, прежде чем предсказывать).
3. Создайте `l3.child` с `_inherits = {'l3.base': 'base_id'}`, сначала **без** `ondelete`. Зафиксируйте текст ошибки и где она возникла. Затем исправьте и проверьте `env['l3.child']._fields['code'].related`, `.inherited`, `.compute_sudo`, `.base_field`.
4. Бонус: через UI добавьте на `l3.base` ручное поле `x_ref` как related через несуществующий путь (если UI не даст — вставьте строку в `ir_model_fields` на тестовой базе) и посмотрите в логе, что происходит при перезапуске.

## 5. Вопросы уровня эксперта

1. Модуль A определяет `amount = fields.Float(digits=(16, 2), help="X")`, модуль B (поверх A) — `amount = fields.Monetary()`. Какие параметры из A доживут до итогового поля и почему? Ответ обоснуйте строками `_get_attrs`.
2. Почему в `_setup` поле используется «как есть» только при условии `fields_[0].model_name == model_cls._name`? Что сломалось бы, если бы поле с абстрактного миксина шарилось между всеми моделями, которые его наследуют?
3. У модели два родителя в `_inherits`, и в обоих есть поле `name`, а на самой модели его нет. Чьё `name` получит модель? Что произойдёт при записи в него?
4. Пользователь без прав чтения на `res.partner` читает `user.email` на `res.users`. Какая строчка в `_add_inherited_fields` определяет, сработает ли проверка прав на партнёре, и чем это отличается от `email = fields.Char(related='partner_id.email')`?
5. Почему `setup_model_classes` делает отдельный проход `_setup` по всем моделям до `_setup_fields`, а не настраивает каждую модель целиком по очереди? Приведите конкретный пример поля, на котором однопроходная схема упала бы.

Исходники: [odoo/orm/model\_classes.py](https://github.com/odoo/odoo/blob/19.0/odoo/orm/model_classes.py), [odoo/orm/fields.py](https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py), [odoo/orm/models.py](https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py), [ir\_model.py](https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_model.py) (ветка 19.0).
