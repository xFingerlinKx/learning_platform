---
title: Декораторы классов, __init_subclass__, реестр вместо метакласса
slug: class-decorators-init-subclass-registry
direction: backend
module: metaclasses-imports
order: 100
level: advanced
kind: lesson
est_minutes: 30
summary: 'Когда метакласс не нужен: декораторы классов, __init_subclass__ и __set_name__ как замена; два варианта реестра с merge по _name/_inherit.'
outcomes:
- Когда метакласс — overkill
- Декораторы классов и __init_subclass__
- __set_name__ и таблица выбора инструмента
- Два варианта реестра для мини-ORM
prerequisites: []
tags:
- python
- metaclass
- init-subclass
- registry
applies_to:
- python-3.13
- odoo-19
sources:
- title: 'Data model: Customizing class creation ('
  url: https://docs.python.org/3/reference/datamodel.html#customizing-class-creation
- title: PEP 487 — Simpler customisation of class creation
  url: https://peps.python.org/pep-0487/
- title: dataclasses
  url: https://docs.python.org/3/library/dataclasses.html
- title: CPython
  url: https://github.com/python/cpython/blob/main/Objects/typeobject.c
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
status: published
updated: 2026-12-09
lang: ru
---

В уроках #8 и #9 мы разобрали «тяжёлую артиллерию»: как `type.__new__` собирает класс и как `type.__call__` рождает экземпляр. Сегодня — вопрос, который на senior-собеседовании отличает «я читал про метаклассы» от «я знаю, когда их **не** надо писать»: чем заменить метакласс, если задача — реестр, плагины или сбор полей. Три инструмента из data model: декоратор класса, `__init_subclass__` и `__set_name__`. В конце — практикум: два варианта реестра для мини-ORM (метакласс и `__init_subclass__`) с merge по `_name`/`_inherit`, как в Odoo.

## 1. Когда метакласс — overkill

Метакласс нужен, когда ты меняешь **сам процесс создания класса**: подменяешь namespace (`__prepare__`), фильтруешь атрибуты до `type.__new__`, контролируешь `Meta.__call__`, разрешаешь конфликт метаклассов. Если же тебе нужно только:

- зарегистрировать готовый класс в словаре;
- провалидировать, что у подкласса есть `_name`;
- собрать дескрипторы-поля;
- один раз обернуть класс (dataclass-style),

то метакласс — лишний слой. У него цена: конфликт MRO метаклассов (урок #9: `MetaModel` + `ABCMeta`), сложнее отладка, хуже читаемость. PEP 487 («Simpler customisation of class creation») как раз и добавил `__init_subclass__` / `__set_name__`, чтобы обычные задачи решались без `metaclass=`.

Три лёгких хука:

| Хук | Когда срабатывает | Типичная задача |
| --- | --- | --- |
| декоратор класса | **после** создания класса | обёртка, dataclass, регистрация «снаружи» |
| `__init_subclass__` | на **базе**, при создании подкласса | реестр, валидация, kwargs из `class C(B, x=1)` |
| `__set_name__` | на **дескрипторе**, при создании owner-класса | узнать своё имя, собрать `_fields` |

## 2. Декораторы классов

Синтаксис `@deco` над `class` — это ровно то же, что для функций:

```py
@register
class Partner:
    _name = "res.partner"
# эквивалентно:
class Partner:
    _name = "res.partner"
Partner = register(Partner)
```

Важно по таймингу. Тело класса уже выполнено, `type(...)` (или метакласс) уже вернул объект-класс, `__set_name__` и `__init_subclass__` уже отработали. Декоратор получает **готовый** класс и может вернуть его же, другой класс или даже не-класс (редко, но допустимо).

```py
REGISTRY = {}

def register(cls):
    name = getattr(cls, "_name", cls.__name__)
    REGISTRY[name] = cls
    return cls

@register
class Partner:
    _name = "res.partner"

print(REGISTRY)   # {'res.partner': <class 'Partner'>}
```

**`dataclasses.dataclass`** — канонический пример: он читает аннотации, генерирует `__init__`/`__repr__`/`__eq__`, при необходимости зовёт `abc.update_abstractmethods`. Всё это возможно именно потому, что класс уже существует.

Порядок с метаклассом и несколькими декораторами:

```py
@deco2
@deco1
class C(Base, metaclass=Meta):
    ...
# 1) Meta.__prepare__ / Meta.__new__ / Meta.__init__
# 2) __set_name__ на дескрипторах, затем Base.__init_subclass__
# 3) C = deco1(C); C = deco2(C)   # снаружи внутрь по записи, как у функций
```

Ограничения декоратора:

- он **не видит** kwargs из заголовка `class Child(Base, flag=True)` — они уже «съедены» механизмом `__init_subclass__` / метакласса;
- он не участвует в создании класса (нельзя подменить namespace до выполнения тела);
- если декоратор возвращает другой тип, все, кто держал ссылку на исходный класс во время тела (редко), этого не увидят.

Вывод: декоратор идеален для «обработать уже готовый класс один раз». Для «каждый подкласс сам регистрируется» удобнее `__init_subclass__`.

## 3. `__init_subclass__(cls, **kwargs)`

С Python 3.6 у каждого класса есть `__init_subclass__` (по умолчанию — `object.__init_subclass__`, который принимает только `cls` и ругается на неизвестные kwargs). Когда создаётся подкласс, **после** `type.__new__` и **после** всех `__set_name__` интерпретатор вызывает `__init_subclass__` на **ближайшей базе** (по сути — на том, что указано в базах; кооперативно через `super()`).

```py
REGISTRY = {}

class Model:
    def __init_subclass__(cls, *, abstract=False, **kwargs):
        super().__init_subclass__(**kwargs)
        if abstract:
            return
        name = getattr(cls, "_name", None) or cls.__name__.lower()
        if name in REGISTRY and REGISTRY[name] is not cls:
            # упрощённый merge: новый класс «расширяет» старый
            REGISTRY[name] = type(name, (cls, REGISTRY[name]), dict(cls.__dict__))
        else:
            REGISTRY[name] = cls

class Partner(Model, abstract=False):
    _name = "res.partner"

class PartnerExt(Model):
    _name = "res.partner"          # тот же ключ — «_inherit»-стиль
    def hello(self): ...

print(REGISTRY["res.partner"].hello)  # метод из расширения
```

Ключевые факты:

1. Вызов идёт на **базе**, аргумент `cls` — **новый** подкласс. Это не метод экземпляра и не обычный `@classmethod` в синтаксисе, но ведёт себя как classmethod: первый аргумент — класс.
2. kwargs из `class Child(Base, flag=True)` **не** попадают в метакласс как попало: неспециальные keyword-аргументы зарезервированы для `__init_subclass__` (и для `__class_getitem__`-подобных сценариев не путать). `metaclass=` — единственный «служебный» kw в заголовке класса; остальные уходят в `__init_subclass__`.
3. Обязателен кооперативный `super().__init_subclass__(**kwargs)` — иначе сломаешь цепочку при множественном наследовании (та же идея, что с `super()` в уроке #3).
4. Срабатывает при **каждом** подклассе, включая промежуточные. Флаг вроде `abstract=True` / `_register=False` — обычный паттерн «не класть в реестр».

Сравнение с метаклассом по моменту: метакласс видит класс **во время** `Meta.__new__` (можно править `ns` до создания). `__init_subclass__` видит класс **уже созданным**. Для реестра этого достаточно; для «переименовать атрибуты в namespace до type» — нет.

## 4. `__set_name__(self, owner, name)`

Это хук **дескриптора**, не класса. Когда `type.__new__` закончил создавать класс `owner`, CPython проходит по `owner.__dict__` и для каждого объекта с `__set_name__` вызывает `descr.__set_name__(owner, name)` (урок #8: порядок `__set_name__` → `__init_subclass__`).

```py
class Field:
    def __set_name__(self, owner, name):
        self.name = name
        self.owner = owner
        owner._fields = {**getattr(owner, "_fields", {}), name: self}

    def __get__(self, obj, objtype=None):
        if obj is None:
            return self
        return obj.__dict__.get(self.name)

    def __set__(self, obj, value):
        obj.__dict__[self.name] = value

class Char(Field):
    pass

class Partner(Model):
    _name = "res.partner"
    name = Char()
    email = Char()

print(Partner._fields.keys())   # dict_keys(['name', 'email'])
print(Partner.name.name)        # 'name' — дескриптор узнал своё имя
```

Зачем это лучше, чем «потом просканировать `__dict__` в `__init_subclass__`»:

- имя присваивается **языком**, а не эвристикой;
- работает и для полей, объявленных в миксинах (каждый owner при создании своего класса зовёт `__set_name__` заново — осторожно с shared state!);
- то же API, что у `property`, enum members и т.д.

**Ловушка из урока #7.** Если на классе `Field` лежит изменяемый атрибут (`Field.cache = {}` или `self.validators = []` без копирования в `__init__`), все поля делят одно состояние. В `__set_name__` или в `__init__` дескриптора создавай **свой** контейнер на экземпляр:

```py
class Field:
    def __init__(self):
        self.validators = []     # per-instance, не на классе

    def __set_name__(self, owner, name):
        self.name = name
        fields = owner.__dict__.setdefault("_fields", {})
        fields[name] = self      # не мутировать чужой dict базы «на месте» без копии
```

В Odoo 19 `Field.__set_name__` (см. `odoo/orm/fields.py`) как раз привязывает имя поля к модели и участвует в сборке `_fields` — тот же протокол, только промышленный.

## 5. Таблица выбора

| Задача | Лучший инструмент | Почему |
| --- | --- | --- |
| Подменить namespace / фильтровать attrs до создания | **метакласс** (`__prepare__`, `Meta.__new__`) | хуки видят класс уже готовым |
| Запретить вызов класса / кэш на `Cls()` | **метакласс** (`Meta.__call__`) или `__new__` | это уровень type\_call |
| Реестр подклассов, валидация, plugin API | **`__init_subclass__`** | нет конфликта метаклассов, есть kwargs |
| Обернуть один конкретный класс | **декоратор** | просто и явно |
| Поле-дескриптор узнаёт имя | **`__set_name__`** | язык делает это сам |
| И то и другое: поля + реестр | `__set_name__`  • `__init_subclass__` | как в мини-ORM ниже |
| Сборка моделей по имени модуля, `_inherit`, порядок загрузки | **метакласс** (Odoo `MetaModel`) | нужен контроль в момент импорта и registry API |

Правило для интервью: «Начинаю с `__init_subclass__` / декоратора; метакласс — когда без вмешательства в создание класса не обойтись».

## 6. Мост в Odoo 19: почему MetaModel остаётся

В уроке #8 мы смотрели `MetaModel`: при создании класса модели он кладёт его в `_module_to_models`, учитывает `_register=False`, а позже `Registry` собирает финальный класс через `_inherit` / `_inherits`. Это **не** обычное наследование Python:

- `_name = "res.partner"` + `_inherit = "res.partner"` — расширение **той же** модели по строковому имени;
- `_inherit = ["mail.thread"]` без своего `_name` — миксин;
- порядок модулей в манифесте влияет на порядок баз в `_build_model` (урок #3 про MRO).

Почему одних хуков мало для ядра ORM:

1. Нужно вмешаться **в момент импорта модуля**, до того как пользовательский код начнёт трогать registry; `MetaModel.__new__` отрабатывает при выполнении `class Partner(models.Model)`.
2. `_inherit` требует найти **уже зарегистрированную** модель по строке и склеить классы — это состояние registry, не одного базового класса.
3. `_register=False` / `AbstractModel` решают, попадёт ли класс в registry; метакласс видит атрибуты в `ns` сразу.

Но вне «сборки моделей» Odoo и экосистема спокойно используют лёгкие хуки: `Field.__set_name__` для имени поля; во многих библиотеках (Pydantic v2 model hooks, plugin bases, pytest plugins) — `__init_subclass__`. Senior-вывод: **MetaModel оправдан сложностью registry; для своего плагина в бизнес-коде сначала пробуй `__init_subclass__`**.

## 7. Практическое задание

Возьми мини-ORM из уроков #7/#8 (дескрипторы + по желанию метакласс из ДЗ #8) и сделай **оба** варианта реестра в одном файле `lesson10.py`.

**(a) Метакласс-реестр**

```py
class MetaModel(type):
    registry: dict[str, type] = {}

    def __new__(mcls, name, bases, ns, **kwargs):
        cls = super().__new__(mcls, name, bases, ns)
        if not ns.get("_register", True):
            return cls
        key = ns.get("_name") or name
        inherit = ns.get("_inherit")
        if inherit:
            parent = MetaModel.registry[inherit if isinstance(inherit, str) else inherit[0]]
            # упрощённо: новый класс становится «верхушкой» по ключу parent._name
            key = getattr(parent, "_name", key)
        MetaModel.registry[key] = cls
        return cls
```

**(b) Реестр на `__init_subclass__`** без `metaclass=`

- Базовый `Model` с `__init_subclass__`, флагами `_register`, `_name`, `_inherit`.
- Merge: при `_inherit="res.partner"` новый класс должен оказаться тем, что лежит в `REGISTRY["res.partner"]` (достаточно `type(key, (cls, old), {})` или явного хранения цепочки — главное, объяснить выбор).
- Abstract: `_register=False` не попадает в registry.

**Поля:** `Char`/`Integer` с `__set_name__`, наполняющие `cls._fields`. Покажи, что поля из «расширения» видны на финальном классе.

**Сравнение:**

1. В каком варианте проще добавить kwargs `class X(Model, abstract=True)`?
2. Кто раньше «видит» класс — `Meta.__new__` или `__init_subclass__`?
3. Какой вариант легче подружить с `abc.ABCMeta` и почему?

## Вопросы как на собеседовании

1. Чем декоратор класса отличается от `__init_subclass__` по моменту вызова и по типичным задачам? Когда ты выберешь метакласс вместо обоих?
2. В каком порядке относительно друг друга выполняются `type.__new__`, `__set_name__` и `__init_subclass__`? Зачем это знать, собирая `_fields` и registry?
3. Почему в Odoo для моделей оставляют `MetaModel`, а не переписывают реестр на чистый `__init_subclass__`? Что в `_inherit` принципиально иного, чем в обычном `class Child(Parent)`?

## Источники

- [Data model: Customizing class creation (](https://docs.python.org/3/reference/datamodel.html#customizing-class-creation)[`__init_subclass__`](https://docs.python.org/3/reference/datamodel.html#customizing-class-creation)[, ](https://docs.python.org/3/reference/datamodel.html#customizing-class-creation)[`__set_name__`](https://docs.python.org/3/reference/datamodel.html#customizing-class-creation)[)](https://docs.python.org/3/reference/datamodel.html#customizing-class-creation)
- [PEP 487 — Simpler customisation of class creation](https://peps.python.org/pep-0487/)
- [`dataclasses`](https://docs.python.org/3/library/dataclasses.html)[ — module docs](https://docs.python.org/3/library/dataclasses.html)
- [CPython ](https://github.com/python/cpython/blob/main/Objects/typeobject.c)[`Objects/typeobject.c`](https://github.com/python/cpython/blob/main/Objects/typeobject.c) (вызовы `__set_name__` / `__init_subclass__` после `type_new`)
- [odoo/orm/models.py](https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py), [odoo/orm/fields.py](https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py), [odoo/orm/registry.py](https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py) (ветка 19.0)
- Fluent Python, 2-е изд., Лучано Рамальо — глава 24 «Class Metaprogramming»
