---
title: '@api.depends, @api.depends_context и field_depends'
slug: api-depends-and-field-depends
direction: odoo-technical
module: fields
order: 20
level: advanced
kind: lesson
est_minutes: 20
summary: Как @api.depends и @api.depends_context хранятся на методах и в полях, как get_depends и resolve_mro собирают зависимости и как registry строит field_depends.
outcomes:
- Что именно делает декоратор @api.depends и чем depends_context отличается от триггера пересчёта
- Как get_depends выбирает между ветками и приоритетами
- Почему зависимости предка нельзя перебить новым @api.depends (resolve_mro)
- Как registry накапливает field_depends
prerequisites: []
tags:
- orm
- fields
- depends
- compute
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/orm/decorators.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/decorators.py
- title: odoo/api/__init__.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/api/__init__.py
- title: odoo/orm/fields.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py
- title: odoo/orm/registry.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py
- title: odoo/orm/model_classes.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/model_classes.py
- title: odoo/orm/environments.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/environments.py
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
- title: odoo/tools/misc.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/misc.py
- title: odoo/addons/base/models/res_partner.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/res_partner.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/orm/decorators.py`, `odoo/api/__init__.py`, `odoo/orm/fields.py`, `odoo/orm/registry.py`, `odoo/orm/model_classes.py`, `odoo/orm/environments.py`, `odoo/orm/models.py`, `odoo/tools/misc.py`, `odoo/addons/base/models/res_partner.py`. Номера строк — по состоянию ветки на момент подготовки урока (commit `40e9be2b`, ветка живая, могут сдвинуться).
:::

## 1. Тема и зачем она нужна

В уроке 13 мы увидели, что `related` — это обычный compute с готовыми `compute` / `inverse` / `search`. Следующий вопрос: **откуда ORM знает, когда пересчитывать поле?** Ответ начинается не с `modified` и не с дерева триггеров (это следующий урок), а с двух коллекций на registry:

- `registry.field_depends[field]` — кортеж строк-путей (`'partner_id.name'`), от которых зависит поле;
- `registry.field_depends_context[field]` — кортеж ключей контекста, от которых зависит **ключ кэша** нехранимого compute.

Их собирают из `@api.depends`, `@api.depends_context`, параметров `depends=` / `depends_context=` на поле и, для `related`, из самой цепочки. Пока эти структуры построены неправильно, триггеры уже не спасут: поле либо «не пересчитывается», либо пересчитывается слишком часто, либо в кэше сидит значение от другого контекста.

Где это стреляет в реальных проектах:

- Переопределили `_compute_*` в наследнике, указали узкий `@api.depends` — а зависимости **родителя никуда не делись**, stored-поле всё ещё дергается от чужих полей.
- Поставили `depends=` на поле, думая «добавить ещё одну зависимость» — и **затёрли** все `@api.depends` / `@api.depends_context` на compute-методах.
- Нехранимый compute читает `env.company` или `env.uid` без `@api.depends_context` — в одном `Environment` значение верное, в другом из кэша приезжает чужое.
- Два декоратора `@api.depends` подряд: второй **не дополняет** первый, а перезаписывает атрибут.
- Нехранимый compute с пустым `field_depends` не подтягивает зависимости при `fetch` (связь с уроками 9–10) и не встанет в дерево триггеров.

## 2. Декоратор ничего не «регистрирует»: он пишет атрибут на метод

В 19.0 пакет `odoo.api` — это тонкий реэкспорт, чтобы не конфликтовать в старом `odoo/api.py`. Сами декораторы живут в `odoo/orm/decorators.py` и попадают в `odoo.api` так (`odoo/api/__init__.py`):

```python
from odoo.orm.decorators import (
    autovacuum,
    constrains,
    depends,
    depends_context,
    ...
)
```

Хелпер `attrsetter` (\~73) — это и есть вся «магия»:

```python
def attrsetter(attr, value) -> Decorator:
    """ Return a function that sets ``attr`` on its argument and returns it. """
    def setter(method):
        setattr(method, attr, value)
        return method
    return setter
```

Построчно:

1. `attrsetter('_depends', args)` возвращает функцию `setter`.
2. `setter` просто делает `method._depends = args` и возвращает **тот же** объект функции — обёртки нет.
3. Комментарий в начале файла (\~65): `method._depends` задаёт `@depends`, отдельно `_depends_context`, `_constrains`, `_onchange`.

Отсюда неприятный, но логичный эффект. Два декоратора пишут **один и тот же** атрибут:

```python
@api.depends('name')
@api.depends('email')   # применится первым
def _compute_foo(self):
    ...
```

В Python это `depends('name')(depends('email')(func))`: сначала `_depends = ('email',)`, потом значение **перезаписывается** на `('name',)`. Списки не сливаются. Все пути нужны в **одном** `@api.depends(...)`. С `@api.depends` и `@api.depends_context` конфликта нет: атрибуты разные.

## 3. `@api.depends`: строки, функция или запрет на `id`

`odoo/orm/decorators.py`, `depends` (\~248):

```python
def depends(*args) -> Decorator:
    """ Return a decorator that specifies the field dependencies of a "compute"
        method (for new-style function fields). Each argument must be a string
        that consists in a dot-separated sequence of field names::
        ...
        One may also pass a single function as argument. In that case, the
        dependencies are given by calling the function with the field's model.
    """
    if args and callable(args[0]):
        args = args[0]
    elif any('id' in arg.split('.') for arg in args):
        raise NotImplementedError("Compute method cannot depend on field 'id'.")
    return attrsetter('_depends', args)
```

Построчно:

1. Обычный случай: `@api.depends('partner_id.name', 'amount')` — в `_depends` попадает кортеж строк. Каждая строка — путь через точку, как его потом разберёт `resolve_depends`.
2. Если первый (и, по задумке, единственный) аргумент — вызываемый объект, в `_depends` кладётся **сама функция**. Живой пример — базовый `display_name` в `odoo/orm/models.py` (\~1437):

```python
@api.depends(lambda self: (self._rec_name,) if self._rec_name else ())
def _compute_display_name(self):
    ...
```

Функцию вызовут позже, уже с моделью, когда `_rec_name` известен (для `res.partner` его выставит setup в `'name'`, см. `odoo/orm/model_classes.py` \~435–439).

3. Зависимость от `id` запрещена на уровне декоратора: `'id' in arg.split('.')` ловит и `'id'`, и `'parent_id.id'`. Это не опечатка в проверке `partner_id` — компонент пути должен быть в точности `id`. Ошибка — `NotImplementedError` уже при **импорте** модуля, не при setup registry.

Зачем запрет: `id` есть у каждой записи и почти не «меняется» в смысле invalidation; зависимость от него ломает смысл пересчёта. Для новых записей (`NewId`) это ещё путанее.

## 4. `@api.depends_context`: ключ кэша, не триггер пересчёта

`depends_context` (\~273) ещё проще — без запретов, сразу `attrsetter`:

```python
def depends_context(*args: str) -> Decorator:
    """ Return a decorator that specifies the context dependencies of a
    non-stored "compute" method.  Each argument is a key in the context's
    dictionary::
    ...
    All dependencies must be hashable.  The following keys have special
    support:

    * `company` (value in context or current company id),
    * `uid` (current user id and superuser flag),
    * `active_test` (value in env.context or value in field.context).
    """
    return attrsetter('_depends_context', args)
```

Документация говорит «non-stored compute method»: stored-поле пишется в одну колонку и не может иметь разных значений в разных контекстах. `depends_context` влияет на **ключ кэша** (урок 8), а не на `modified`. Пока контекст не попал в `field_depends_context`, `Environment.cache_key` его не увидит — и два `with_context` будут делить одну ячейку кэша.

Специальные ключи реализованы не в декораторе, а в `Environment.cache_key` (`odoo/orm/environments.py`, \~471). К документу стоит добавить то, что в коде есть, а в docstring декоратора не перечислено:

```python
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
            ...  # TypeError, если значение не hashable
            return val

    return tuple(get(key) for key in self.registry.field_depends_context[field])
```

Важные детали:

- **`company` — это `self.company.id`, а не `context['company']`.** Поэтому `with_context` в `odoo/orm/models.py` (\~6065) предупреждает: ключ `'company'` в контексте «not recommended, because of its special meaning in @depends\_context». Компанию меняют через `with_company`.
- **`uid` при `compute_sudo=True` — только `self.uid`**, без флага `su`. Иначе sudo/не-sudo плодили бы разные ключи, хотя compute и так идёт под суперпользователем.
- **`lang` отсутствует в docstring декоратора**, но в `cache_key` есть: берётся из контекста, иначе `None`.
- Прочие ключи читаются из `env.context` как есть; список превращается в кортеж, значение должно быть hashable.

`company_dependent` поле получает `_depends_context = ('company',)` уже в `_get_attrs` (`fields.py` \~466–477), даже без декоратора. Живой пример: `res.partner.barcode` (`company_dependent=True`, compute нет).

## 5. Параметры `depends=` и `depends_context=` на самом поле

В `_get_attrs` (`fields.py` \~478–483) конструкторные параметры переименовываются в приватные атрибуты:

```python
# parameters 'depends' and 'depends_context' are stored in attributes
# '_depends' and '_depends_context', respectively
if 'depends' in attrs:
    attrs['_depends'] = tuple(attrs.pop('depends'))
if 'depends_context' in attrs:
    attrs['_depends_context'] = tuple(attrs.pop('depends_context'))
```

Для `company_dependent` строка `_depends_context = ('company',)` идёт **выше**. Если на таком поле явно написать `depends_context=...`, явное значение **заменит** `('company',)`, а не дополнит его. Забыли `'company'` — ключ кэша больше не зависит от компании.

## 6. `get_depends`: три ветки и один приоритет, который всех подводит

Сборка зависимостей поля — `Field.get_depends` (`fields.py` \~561). Именно её результат попадёт в registry.

```python
def get_depends(self, model: BaseModel) -> tuple[Iterable[str], Iterable[str]]:
    """ Return the field's dependencies and cache dependencies. """
    if self._depends is not None:
        # the parameter 'depends' has priority over 'depends' on compute
        return self._depends, self._depends_context or ()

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

    if not self.compute:
        return (), self._depends_context or ()

    if isinstance(self.compute, str):
        funcs = resolve_mro(model, self.compute, callable)
    else:
        funcs = [self.compute]

    depends = []
    depends_context = list(self._depends_context or ())
    for func in funcs:
        deps = getattr(func, '_depends', ())
        depends.extend(deps(model) if callable(deps) else deps)
        depends_context.extend(getattr(func, '_depends_context', ()))

    return depends, depends_context
```

Читать сверху вниз:

1. **`depends=` на поле побеждает всё.** Если `_depends is not None` (даже пустой кортеж `depends=()`), метод сразу возвращает `self._depends` и `self._depends_context or ()`. Не смотрит на `@api.depends`, не смотрит на `@api.depends_context` compute-методов, не смотрит на `related`. Комментарий в исходнике прямо говорит: *the parameter 'depends' has priority over 'depends' on compute*. Это способ **заменить** (и в том числе обнулить) унаследованные зависимости, а не добавить к ним.
2. **`related` без явного `depends=`.** В `field_depends` попадает одна строка — весь путь (`'country_id.code'`), не разбитый на сегменты. Контекст: либо явный `_depends_context`, либо объединение `get_depends(...)[1]` по цепочке (например, если в середине `company_dependent` поле).
3. **Нет compute** — полевых зависимостей нет, остаются только `_depends_context` (случай `barcode`).
4. **Обычный compute.** Берутся **все** реализации метода по MRO (см. ниже). С каждого снимаются `_depends` (если это функция — вызывается с `model`) и `_depends_context`. К контексту заранее добавляется `self._depends_context`. Списки **не уникализируются**: один и тот же путь от родителя и ребёнка может встретиться дважды.

## 7. `resolve_mro`: зависимости предка нельзя «перебить» новым `@api.depends`

```python
def resolve_mro(model: BaseModel, name: str, predicate) -> list[typing.Any]:
    """ Return the list of successively overridden values of attribute ``name``
        in mro order on ``model`` that satisfy ``predicate``.  Model registry
        classes are ignored.
    """
    result = []
    for cls in model._model_classes__:
        value = cls.__dict__.get(name, SENTINEL)
        if value is SENTINEL:
            continue
        if not predicate(value):
            break
        result.append(value)
    return result
```

`_model_classes__` строится в `odoo/orm/model_classes.py` (\~358): это `mro()` модели **без registry-классов** (`pool is None`). Порядок — как в MRO, то есть сначала класс-наследник, потом предки.

Алгоритм:

- класс, который не определяет атрибут в своём `__dict__`, пропускается;
- если определил и `predicate` (здесь `callable`) истинно — метод попадает в список, обход продолжается;
- если определил, но это не callable — обход **останавливается**, дальше к предкам не идут.

Следствие для compute: вы переопределили `_compute_display_name` на `res.partner` и написали свой `@api.depends(...)`. Метод `BaseModel._compute_display_name` никуда не делся, он callable, и `get_depends` заберёт **и его** `lambda`, и декораторы партнёра. Для `res.partner.display_name` в `field_depends` окажутся и `'complete_name'`, `'email'`, `'vat'`, `'state_id'`, `'country_id'`, `'commercial_company_name'` (из `res_partner.py` \~1047), и `'name'` — результат лямбды базового класса, потому что к моменту `get_depends` `_rec_name` уже равен `'name'`. Плюс `field_depends_context` из `@api.depends_context('show_address', 'partner_show_db_id', 'show_email', 'show_vat', 'lang', 'formatted_display_name')` (\~1048).

Чтобы **выкинуть** зависимости предка, одного нового `@api.depends` мало. Нужен параметр `depends=` на самом поле (ветка 1 в §6).

## 8. Как registry складывает `field_depends`

`Registry.__init__` (`odoo/orm/registry.py` \~261) создаёт два `Collector`:

```python
# field dependencies
self.field_depends: Collector[Field, Field] = Collector()
self.field_depends_context: Collector[Field, str] = Collector()
```

`Collector` (`odoo/tools/misc.py` \~993) — словарь «ключ → кортеж». `__getitem__` для отсутствующего ключа возвращает `()`; запись пустого кортежа **удаляет** ключ. (Аннотация `Collector[Field, Field]` для `field_depends` в исходнике неточна: значения — кортежи **строк**-путей, не полей.)

Заполнение — в конце `setup_models` (\~511), уже после `setup_model_classes`:

```python
# determine field_depends and field_depends_context
for model_cls in self.models.values():
    if model_cls in models_field_depends_done:
        continue
    model = model_cls(env, (), ())
    for field in model._fields.values():
        depends, depends_context = field.get_depends(model)
        self.field_depends[field] = tuple(depends)
        self.field_depends_context[field] = tuple(depends_context)
```

На полном setup коллекции сначала `clear()`, на частичном — `pop` только у затронутых полей (`models_field_depends_done` позволяет не пересчитывать остальное). Результат `get_depends` замораживается в кортежи. Дальше `field_depends[field]` — источник и для триггеров, и для описания поля (`Field._description_depends` просто возвращает `env.registry.field_depends[self]`, \~902).

## 9. Зачем `field_depends` ещё до дерева триггеров

Даже без `modified` эти данные уже работают.

**Чтение нехранимого compute.** В `_determine_fields_to_fetch` (`models.py` \~3871) хранимое поле просто попадает в SELECT, а нехранимое тянет зависимости:

```python
if field.store:
    fields_to_fetch.append(field)
else:
    # optimization: fetch field dependencies
    for dotname in self.pool.field_depends[field]:
        dep_field = self._fields[dotname.split('.', 1)[0]]
        if (not dep_field.store) or (
            dep_field.prefetch is True
            and self._has_field_access(dep_field, 'read')
        ):
            fields_todo.append(dep_field)
```

Берётся только **первый сегмент** пути: для `'partner_id.name'` в prefetch пойдёт `partner_id`. Нет записи в `field_depends` — оптимизация молча ничего не подтянет (само поле всё равно посчитается, но уже без пакетного fetch зависимостей).

**Подготовка триггеров.** `Field.resolve_depends` (\~807) разворачивает каждую строку из `field_depends` в кортежи объектов `Field`. Это вход для `get_trigger_tree` — тема следующего урока. Имеет смысл уже сейчас увидеть четыре правила:

- путь идёт слева направо; нет такого поля — `ValueError: Wrong @depends on '...'`;
- зависимость «с обычной модели на transient» обрывается: менять `res.partner` не должно пересчитывать поля wizard'а;
- если в середине пути встречается само поле и `index != 0`, ORM ставит `recursive=True` и предупреждает, что это надо объявить явно;
- у `one2many` дополнительно yield'ится **inverse** (`parent_id` для `child_ids`): изменение «родителя» на строке должно задеть compute, который зависит от `child_ids.foo`;
- сегмент `field is self` в начале пути (`line_ids` в зависимости `line_ids.foo`) в триггеры **не** кладётся — поле не должно триггерить само себя.

## 10. Коротко: ключевые механизмы

- `@api.depends` / `@api.depends_context` только пишут `_depends` / `_depends_context` на метод через `attrsetter`; повтор одноимённого декоратора перезаписывает атрибут, а не сливает его.
- Зависимость от `id` запрещена в `depends()` в момент импорта. В `_depends` может лежать не кортеж строк, а функция — её вызовут в `get_depends` с моделью.
- `@api.depends_context` кормит ключ кэша (`Environment.cache_key`), а не invalidation stored-полей. `company` — это `env.company.id`; `uid` при `compute_sudo` без флага `su`; список в контексте становится кортежем и должен быть hashable.
- `depends=` на поле имеет абсолютный приоритет: отбрасывает декораторы compute (включая `depends_context` методов) и related-путь. `depends=()` обнуляет зависимости предков. Явный `depends_context=` на `company_dependent` поле затирает автоматический `('company',)`.
- `resolve_mro` собирает **все** callable-реализации compute по `_model_classes__`; новый `@api.depends` в наследнике **добавляется** к родительскому, а не заменяет его.
- `registry.field_depends` / `field_depends_context` заполняются в `setup_models` из `get_depends`. Дальше их читают `cache_key`, `_determine_fields_to_fetch` и `resolve_depends` (вход в дерево триггеров).

## 11. Практическое задание (локальный Odoo 19, `odoo-bin shell`)

Часть пунктов можно сделать сразу в shell на стандартной базе, без своего модуля. Для пунктов 4–5 нужен короткий `_inherit`.

1. **Что уже собрано.** Выведите:

```python
Partner = env['res.partner']
reg = env.registry
f = Partner._fields['display_name']
print(reg.field_depends[f])
print(reg.field_depends_context[f])
print(f.get_depends(Partner))
```

Есть ли в `field_depends` и `'name'`, и `'complete_name'`? Откуда взялось каждое? Сравните с `vat_label` и с `barcode` (у `barcode` нет compute — откуда тогда контекст-зависимость?).

2. **`cache_key`.** Для `display_name` и `vat_label`:

```python
print(env.cache_key(f))
print(env['res.partner'].with_context(show_email=True).env.cache_key(f))
print(env['res.partner'].with_company(env.company).env.cache_key(Partner._fields['vat_label']))
```

Почему у `display_name` ключ меняется от `show_email`, а «просто» `with_context(company=...)` **не** обязан менять ключ `vat_label`? Сверьте с `cache_key` и предупреждением в `with_context`.

3. **`resolve_depends`.** Разверните зависимости `display_name` и, например, `main_user_id`:

```python
print(list(Partner._fields['display_name'].resolve_depends(reg)))
print(list(Partner._fields['main_user_id'].resolve_depends(reg)))
```

У `main_user_id` зависимости идут через `user_ids` (`one2many`). Появился ли в кортежах inverse (`user_ids` → поле на `res.users`, которое смотрит обратно на партнёра)? Свяжите это с кодом \~858–860.

4. **Приоритет `depends=` и объединение MRO.** В тестовом модуле `x_lesson14`:

```python
from odoo import api, fields, models

class ResPartner(models.Model):
    _inherit = 'res.partner'

    x_title = fields.Char(compute='_compute_x_title')
    x_title_narrow = fields.Char(compute='_compute_x_title', depends=['email'])

    @api.depends('name', 'is_company')
    def _compute_x_title(self):
        for rec in self:
            rec.x_title = (rec.name or '').upper() if rec.is_company else rec.name
            rec.x_title_narrow = rec.email or rec.x_title
```

После установки модуля сравните `registry.field_depends` для `x_title` и `x_title_narrow`. Почему у второго нет `'name'` и `'is_company'`, хотя метод один? Затем добавьте **второй** класс `_inherit = 'res.partner'` в том же (или другом) модуле с тем же именем метода и `@api.depends('vat')` — что станет с `field_depends` у `x_title`?

5. **Два декоратора и запрет `id`.** В shell или во временном файле объясните (можно не оставлять это в модуле), что произойдёт: (а) два `@api.depends` подряд с разными полями; (б) `@api.depends('id')` и `@api.depends('parent_id.id')`. На какой строке `decorators.py` возникнет ошибка и когда — при импорте или при чтении поля?

## 12. Вопросы уровня эксперта

1. Наследник переопределяет `_compute_foo` и пишет `@api.depends('bar')`. У предка на том же методе было `@api.depends('baz')` и `@api.depends_context('lang')`. Что окажется в `field_depends` и `field_depends_context`? Как оставить только `'bar'`, не трогая код предка? Что изменится, если на поле наследника написать только `depends=['bar']` без `depends_context=`?
2. Почему `@api.depends(lambda self: (self._rec_name,) if self._rec_name else ())` на `BaseModel._compute_display_name` в итоге даёт зависимость `'name'` у `res.partner.display_name`, хотя в определении `BaseModel` стоит `_rec_name = None`? В какой момент лямбда вызывается и кто успевает выставить `_rec_name`?
3. Нехранимое поле объявлено как `fields.Char(compute='_compute_price')` с `@api.depends_context('pricelist')`, compute читает `self.env.context['pricelist']` (там список id) и `self.env.company`. В каких случаях два чтения в одной транзакции вернут разное / одно и то же значение из кэша? Нужен ли здесь ещё `@api.depends_context('company')`, и что сломается, если в контекст положить неhashable значение?
4. Для нехранимого compute с `depends='partner_id.name'` опишите, какие колонки попадут в SELECT `_determine_fields_to_fetch`, если запросить только это compute-поле. Что будет, если зависимости задали как `'partner_id.country_id.code'`, а `depends=` на поле забыли и декоратора тоже нет?
5. `resolve_depends` для поля, зависящего от `line_ids.product_id.uom_id`. Какие кортежи полей он yield'ит и зачем среди них inverse к `line_ids`? Почему зависимость вида `line_ids` сама по себе не ставит триггер «поле зависит от своего one2many», и что произойдёт, если в пути повторно встретится само это compute-поле без `recursive=True`?
