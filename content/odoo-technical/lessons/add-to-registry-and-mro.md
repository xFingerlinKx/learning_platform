---
title: Как add_to_registry собирает класс модели и откуда берётся MRO
slug: add-to-registry-and-mro
direction: odoo-technical
module: registry
order: 20
level: intermediate
kind: lesson
est_minutes: 20
summary: 'Как из разбросанных по модулям классов с одним _inherit получается один класс реестра: add_to_registry, метакласс, порядок баз и итоговый MRO.'
outcomes:
- Различие model definitions и model classes в odoo/orm/model_classes.py
- Как add_to_registry расширяет существующий класс и создаёт новый для нового _name
- Как читать MRO модели и почему порядок модулей влияет на вызовы super()
- Откуда берутся ошибки про abstract и несуществующие родительские модели
prerequisites: []
tags:
- orm
- registry
- mro
- inheritance
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/orm/model_classes.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/model_classes.py
- title: odoo/orm/registry.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
- title: odoo/tools/misc.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/misc.py
status: published
updated: 2026-12-09
lang: ru
---

## Зачем это нужно

В прошлом уроке мы разобрали, в каком порядке загружаются модули и что `Registry.load(module)` вызывается по одному разу на каждый модуль графа. Сегодня смотрим, что происходит внутри этого вызова: как из десятка классов `class SaleOrder(models.Model): _inherit = 'sale.order'`, разбросанных по модулям, получается один класс `registry['sale.order']`, и почему его MRO выглядит именно так.

На практике это отвечает на вопросы, которые регулярно всплывают в больших проектах:

- почему переопределение метода в модуле A «не видно» или вызывается не в том порядке относительно модуля B;
- почему расширение `mail.thread` или `res.partner` «доезжает» до моделей, созданных через `_inherit` с новым `_name`;
- откуда ошибки вида «transforms the abstract model … into a non-abstract model» и «inherits from non-existing model»;
- какой `_description` и `_table` в итоге получит модель, если их задают несколько модулей.

## Разбор исходников

### 1. Два вида классов: определения и класс реестра

В Odoo 19 вся эта механика живёт в `odoo/orm/model_classes.py`. В начале файла есть большой комментарий, который стоит прочитать целиком. Ключевая мысль: есть **model definitions** (классы, которые вы пишете в модулях) и **model classes** (классы, которые создаются динамически при построении реестра). Recordset — это экземпляр класса реестра. Различаются они одним атрибутом:

```python
# odoo/orm/model_classes.py
def is_model_definition(cls: type) -> bool:
    """ Return whether ``cls`` is a model definition class. """
    return isinstance(cls, models.MetaModel) and getattr(cls, 'pool', None) is None


def is_model_class(cls: type) -> bool:
    """ Return whether ``cls`` is a model registry class. """
    return getattr(cls, 'pool', None) is not None
```

У класса реестра есть `pool` (ссылка на Registry), у определения — нет. Поэтому одно и то же определение может участвовать в нескольких реестрах (нескольких базах в одном процессе), а класс реестра всегда принадлежит одной базе.

### 2. MetaModel: что происходит при импорте Python-модуля

Ещё до всякого реестра, в момент импорта `odoo.addons.sale.models.sale_order`, срабатывает метакласс (`odoo/orm/models.py`, `MetaModel.__new__` и `__init__`):

```python
# odoo/orm/models.py, MetaModel.__new__
if attrs.get('_register', True):
    # determine '_module'
    if '_module' not in attrs:
        module = attrs['__module__']
        assert module.startswith('odoo.addons.'), \
            f"Invalid import of {module}.{name}, it should start with 'odoo.addons'."
        attrs['_module'] = module.split('.')[2]

    _inherit = attrs.get('_inherit')
    if _inherit and isinstance(_inherit, str):
        attrs.setdefault('_name', _inherit)
        attrs['_inherit'] = [_inherit]

    if not attrs.get('_name'):
        # add '.' before every uppercase letter preceded by any non-underscore char
        attrs['_name'] = re.sub(r"(?<=[^_])([A-Z])", r".\1", name).lower()
        _logger.warning("Class %s has no _name, please make it explicit: _name = %r", name, attrs['_name'])
```

Построчно:

- `_module` берётся из пути импорта: `odoo.addons.sale.models...` → `'sale'`. Именно поэтому модели обязаны импортироваться через `odoo.addons.`, иначе assert.
- Строковый `_inherit` нормализуется в список, и если `_name` не задан, он становится равен `_inherit`. Это и есть «классическое расширение».
- Обратите внимание: `setdefault` срабатывает **только для строки**. Если `_inherit` — список, а `_name` не задан, имя будет выведено из имени Python-класса с предупреждением. Это мы обсудим в вопросах.

А в `__init__` класс запоминается за своим модулем:

```python
# odoo/orm/models.py, MetaModel.__init__
# Remember which models to instantiate for this module.
if self._module:
    self._module_to_models__[self._module].append(self)
```

`_module_to_models__` — словарь на уровне метакласса, общий для процесса. Порядок внутри списка — порядок импорта классов, то есть порядок в `__init__.py` модуля и в файлах.

### 3. Registry.load: мост между модулем и реестром

```python
# odoo/orm/registry.py, Registry.load
model_names = []
for model_def in models.MetaModel._module_to_models__.get(module.name, []):
    # models register themselves in self.models
    model_cls = model_classes.add_to_registry(self, model_def)
    model_names.append(model_cls._name)

return model_names
```

Здесь ничего хитрого: для каждого определения из модуля, в порядке их импорта, вызывается `add_to_registry`. Порядок модулей задаёт граф (урок 1), порядок классов внутри модуля — импорт. Вместе они дают итоговый порядок «наслоения».

### 4. add\_to\_registry: создать или достать класс

```python
# odoo/orm/model_classes.py, add_to_registry
# all models except 'base' implicitly inherit from 'base'
name = model_def._name
parent_names = list(model_def._inherit)
if name != 'base':
    parent_names.append('base')

# create or retrieve the model's class
if name in parent_names:
    if name not in registry:
        raise TypeError(f"Model {name!r} does not exist in registry.")
    model_cls = registry[name]
    _check_model_extension(model_cls, model_def)
else:
    model_cls = type(name, (model_def,), {
        'pool': registry,                       # this makes it a model class
        '_name': name,
        '_register': False,
        '_original_module': model_def._module,
        '_inherit_module': {},                  # map parent to introducing module
        '_inherit_children': OrderedSet(),      # names of children models
        '_inherits_children': set(),            # names of children models
        '_fields__': {},                        # populated in _setup()
        '_table_objects': frozendict(),         # populated in _setup()
    })
    model_cls._fields = MappingProxyType(model_cls._fields__)
```

- **Каждая модель неявно наследует `base`**: `'base'` дописывается в конец `parent_names`. Вот почему расширение `_inherit = 'base'` добавляет методы во все модели.
- Если `_name` есть среди родителей — это **расширение**: класс реестра достаётся из реестра, **тот же самый объект класса**, новый не создаётся. Перед этим `_check_model_extension` запрещает менять «тип» модели (abstract → обычная, обычная ↔ transient).
- Иначе — **новая модель**: `type(name, (model_def,), {...})`. Пока у класса только одна база, `pool` делает его классом реестра, `_register: False` не даёт метаклассу снова зарегистрировать его в `_module_to_models__`, а `_original_module` запоминает модуль, создавший модель.

### 5. Сборка списка баз — сердце MRO

```python
# odoo/orm/model_classes.py, add_to_registry
# determine all the classes the model should inherit from
bases = LastOrderedSet([model_def])
for parent_name in parent_names:
    if parent_name not in registry:
        raise TypeError(f"Model {name!r} inherits from non-existing model {parent_name!r}.")
    parent_cls = registry[parent_name]
    if parent_name == name:
        for base in parent_cls._base_classes__:
            bases.add(base)
    else:
        _check_model_parent_extension(model_cls, model_def, parent_cls)
        bases.add(parent_cls)
        model_cls._inherit_module[parent_name] = model_def._module
        parent_cls._inherit_children.add(name)

# model_cls.__bases__ must be assigned those classes; however, this
# operation is quite slow, so we do it once in method _prepare_setup()
model_cls._base_classes__ = tuple(bases)
```

И важная деталь из `odoo/tools/misc.py`:

```python
class LastOrderedSet(OrderedSet[T], typing.Generic[T]):
    """ A set collection that remembers the elements last insertion order. """
    def add(self, elem):
        self.discard(elem)
        super().add(elem)
```

Разбираем:

- Список баз начинается с **нового определения**. Поэтому последний загруженный модуль стоит в MRO первым, и его метод вызывается первым, а `super()` идёт к более ранним модулям.
- Для самого себя (`parent_name == name`) добавляется не класс реестра (это был бы цикл: класс наследует сам себя), а его прежние базы `_base_classes__`. То есть список «расплющивается»: `(A3, A2, A1, base_cls)`.
- Для чужого родителя добавляется **класс реестра** родителя целиком. Плюс модель записывается в `parent_cls._inherit_children`, и запоминается, какой модуль ввёл это наследование (`_inherit_module`).
- `LastOrderedSet.add` сначала удаляет элемент, потом добавляет его в конец. Поэтому повторное появление того же родителя не создаёт дубля, а **сдвигает его в конец**. Так `base`, добавляемый последним при каждом вызове, всегда оказывается последней базой.
- Сами `__bases__` здесь не меняются: присваивание `__bases__` в CPython дорогое (пересчёт MRO и сброс кэшей атрибутов), поэтому оно отложено до `_prepare_setup`.

Именно этот пример приведён в комментарии в начале файла:

```python
# To be more explicit, the parent classes of model 'a' are (A2, A1), and the
# ones of model 'b' are (B2, a, B1).  Consequently, the MRO of model 'a' is
# [a, A2, A1, Model] while the MRO of 'b' is [b, B2, a, A2, A1, B1, Model].
```

Здесь `B2` делает `_inherit = ['a', 'b']`, а `A2` загружается **после** `B2`. И всё равно `A2` попадает в MRO модели `b`, потому что `b` наследует не определения `a`, а **сам объект класса** `registry['a']`, у которого позже поменяются базы. (В комментарии ради краткости опущен неявный `base`.)

### 6. Атрибуты класса и пометка «надо пересобрать»

```python
# odoo/orm/model_classes.py, _init_model_class_attributes
model_cls._description = model_cls._name
model_cls._table = model_cls._name.replace('.', '_')
model_cls._log_access = model_cls._auto
inherits = {}
depends = {}

for base in reversed(model_cls._base_classes__):
    if is_model_definition(base):
        # the following attributes are not taken from registry classes
        if model_cls._name not in base._inherit and not base._description:
            _logger.warning("The model %s has no _description", model_cls._name)
        model_cls._description = base._description or model_cls._description
        model_cls._table = base._table or model_cls._table
        model_cls._log_access = getattr(base, '_log_access', model_cls._log_access)

    inherits.update(base._inherits)
    ...
# recompute attributes of _inherit_children models
for child_name in model_cls._inherit_children:
    _init_model_class_attributes(registry[child_name])
```

- Обход идёт `reversed`, то есть от самых старых баз к самым новым; каждое следующее значение перезаписывает предыдущее. Побеждает `_description`/`_table` из **последнего загруженного** определения, которое его задало.
- `_description`, `_table`, `_log_access` берутся **только из определений**, не из родительских классов реестра. Модель с новым `_name`, унаследованная от `a`, не получит таблицу `a`. А вот `_inherits` и `_depends` собираются со всех баз.
- Предупреждение про `_description` выдаётся только для определений, которые **создают** модель (её `_name` не в их `_inherit`).
- Изменение каскадно пересчитывает атрибуты у всех детей по `_inherit`.

И финал `add_to_registry`:

```python
# update the registry after all checks have passed
registry[name] = model_cls

# mark all impacted models for setup
for model_name in registry.descendants([name], '_inherit', '_inherits'):
    registry[model_name]._setup_done__ = False
```

`descendants` (в `registry.py`) — обход в ширину по `_inherit_children` и `_inherits_children`. Все модели, «зависящие» от изменённой, помечаются как требующие повторной настройки. Это та же функция, что в уроке 1 использовалась в `load_module_graph` для выбора моделей под `_auto_init`.

### 7. Где **bases** наконец присваиваются

```python
# odoo/orm/model_classes.py, _prepare_setup
if model_cls._setup_done__:
    assert model_cls.__bases__ == model_cls._base_classes__
    return

# changing base classes is costly, do it only when necessary
if model_cls.__bases__ != model_cls._base_classes__:
    model_cls.__bases__ = model_cls._base_classes__
```

`_prepare_setup` вызывается из `setup_model_classes`, а та — из `Registry._setup_models__`. В `load_module_graph` инкрементальный `_setup_models__(env.cr, [])` идёт сразу после `registry.load(package)` только когда модуль устанавливается или обновляется (`update_operation`), потому что сразу за ним следует `init_models`. При обычном старте без `-i`/`-u` модули просто загружаются один за другим, а полный `registry._setup_models__(cr)` выполняется один раз в конце `load_modules`. Только здесь Python пересчитывает настоящий MRO (C3-линеаризация). Затем `_setup` кэширует `_model_classes__` — все не-реестровые классы из `mro()`, которые потом используются для сборки полей из всех определений (`fields.resolve_mro`). Разбор полей — тема следующего урока.

## Коротко о главном

::: tip
- Метакласс при импорте нормализует `_inherit`, вычисляет `_module` и складывает класс в `_module_to_models__[module]`.
- `Registry.load` вызывает `add_to_registry` для каждого определения модуля в порядке импорта.
- Расширение не создаёт новый класс: меняется список баз существующего класса реестра. Новая модель — это `type(name, (model_def,), {...})` с `pool`.
- Порядок баз: новое определение первым, затем прежние базы своей модели, затем классы реестра родителей, в конце `base`. `LastOrderedSet` убирает дубли, сдвигая повторы в конец.
- Наследование от чужой модели — это наследование от её класса реестра, поэтому последующие расширения родителя видны детям; `descendants` помечает их на повторный setup.
- `__bases__` присваиваются отложенно в `_prepare_setup`; до этого реальный MRO класса ещё старый.
:::

## Практика (локальный Odoo 19)

1. Создайте три модуля: `mro_a` (depends: `base`), `mro_b` (depends: `mro_a`), `mro_c` (depends: `base`). В `mro_a` объявите модель `mro.thing`. В `mro_b` и `mro_c` расширьте её через `_inherit = 'mro.thing'` и переопределите метод `whoami()`, который возвращает `[имя модуля] + super().whoami()`.
2. Добавьте в `mro_c` вторую модель `mro.child` с `_name = 'mro.child'` и `_inherit = 'mro.thing'`.

Установите все три и в `odoo-bin shell` выполните:

```python
for m in ('mro.thing', 'mro.child'):
    cls = type(env[m])
    print(m, [(c.__name__, getattr(c, '_module', None), 'pool' in c.__dict__) for c in cls.__mro__])
    print(env[m].whoami())
print(env.registry['mro.thing']._inherit_children)
print(env.registry['mro.child']._inherit_module)
```

4. Заранее, на бумаге, предскажите оба MRO и результат `whoami()`, опираясь на порядок загрузки из урока 1 и на код сборки баз. Затем сравните. Объясните, видит ли `mro.child` переопределение из `mro_b`, если `mro_b` загрузился после `mro_c`.
5. Бонус: в одном из расширений замените `_inherit = 'mro.thing'` на `_inherit = ['mro.thing']` без `_name` и посмотрите, что произойдёт при загрузке.

## Вопросы

1. Модуль `x` создаёт `x.order` через `_name = 'x.order'`, `_inherit = 'sale.order'`. Модуль `y` загружается позже и добавляет в `sale.order` метод `foo()`. Будет ли `env['x.order'].foo`? Объясните, какие именно строки `add_to_registry` и какой механизм Python это обеспечивают, и что заставляет `x.order` пересобраться.
2. Расширение делает `_inherit = ['sale.order', 'mail.activity.mixin']`, хотя `sale.order` уже наследует этот миксин. Как изменится список `_base_classes__`: появится ли дубль, где окажется класс миксина и где `base`? Может ли это изменить порядок `super()` для методов миксина?
3. Что будет с классом, у которого `_inherit = ['res.partner', 'mail.thread']`, но нет `_name`? Почему со строковым `_inherit` такой проблемы нет? Ответ подкрепите кодом `MetaModel.__new__`.
4. Почему `__bases__` не присваиваются прямо в `add_to_registry`? Каким будет реальный `type(env['a']).__mro__` в промежутке между `Registry.load(module)` и `_setup_models__`, и почему это не проблема для обычной загрузки?
5. Два модуля задают `_description` для одной модели, а третий модуль создаёт новую модель с `_inherit` от неё и без собственного `_description`. Какой `_description` и `_table` получит каждая модель, и будет ли предупреждение в логе? Почему?

Источники: ветка 19.0 репозитория odoo/odoo — [odoo/orm/model\_classes.py](https://github.com/odoo/odoo/blob/19.0/odoo/orm/model_classes.py), [odoo/orm/registry.py](https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py), [odoo/orm/models.py](https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py) (MetaModel), [odoo/tools/misc.py](https://github.com/odoo/odoo/blob/19.0/odoo/tools/misc.py) (LastOrderedSet).
