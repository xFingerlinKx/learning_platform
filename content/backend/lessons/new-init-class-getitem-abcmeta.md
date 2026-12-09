---
title: __new__ и __init__, __class_getitem__, ABCMeta
slug: new-init-class-getitem-abcmeta
direction: backend
module: metaclasses-imports
order: 90
level: advanced
kind: lesson
est_minutes: 30
summary: 'Как рождается экземпляр: type.__call__, __new__ против __init__, __class_getitem__ и механика абстрактных классов ABCMeta.'
outcomes:
- Что делает type.__call__ при создании экземпляра
- Когда нужен __new__
- __class_getitem__ и Field[int]
- Как ABCMeta запрещает абстрактные классы
prerequisites: []
tags:
- python
- new
- init
- abc
applies_to:
- python-3.13
- odoo-19
sources:
- title: 'Data model:'
  url: https://docs.python.org/3/reference/datamodel.html#object.__new__
- title: abc
  url: https://docs.python.org/3/library/abc.html
- title: PEP 3119 — Introducing Abstract Base Classes
  url: https://peps.python.org/pep-3119/
- title: PEP 560 — Core support for typing module and generic types
  url: https://peps.python.org/pep-0560/
- title: CPython
  url: https://github.com/python/cpython/blob/main/Objects/typeobject.c
- title: odoo/orm/environments.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/environments.py
status: published
updated: 2026-12-09
lang: ru
---

В предыдущем уроке мы разобрали, как рождается **класс**. Сегодня спускаемся на уровень ниже: как рождается **экземпляр**. На собеседовании вопрос «чем `__new__` отличается от `__init__`» задают очень часто, и почти все отвечают «`__new__` создаёт, `__init__` инициализирует». Это правда, но senior-ответ — это точный алгоритм `type.__call__`, его ловушки и пример из реального кода. А реальный пример у тебя под рукой каждый день: `odoo.api.Environment`. Вторая половина урока — две вещи, которые тоже живут на стыке класса и метакласса: `Field[int]` в Odoo 19 (`__class_getitem__`) и абстрактные базовые классы (`ABCMeta`).

## 1. Что делает `Partner(1, 2)` на самом деле

Вызов класса — это вызов объекта, а значит `type(Partner).__call__(Partner, 1, 2)`. Для обычного класса метакласс — `type`, и его `__call__` (в CPython это `type_call` в `Objects/typeobject.c`) работает так:

```py
def type_call(cls, *args, **kwargs):          # упрощённо
    obj = cls.__new__(cls, *args, **kwargs)    # 1. создать
    if not isinstance(obj, cls):               # 2. чужой объект?
        return obj                             #    __init__ НЕ вызываем
    type(obj).__init__(obj, *args, **kwargs)   # 3. инициализировать
    return obj                                 #    результат __init__ игнорируется (должен быть None)
```

Отсюда пять фактов, которые стоит знать наизусть:

1. `__new__` — **статический метод** (неявно, его не нужно помечать `@staticmethod`), первым аргументом получает класс. Именно поэтому внутри пишут `super().__new__(cls)`.
2. `__new__` получает **те же аргументы**, что и `__init__`.
3. Если `__new__` вернул объект не того класса, `__init__` не вызывается вообще.
4. Если `__new__` вернул **уже существующий** объект нужного класса (кэш, синглтон), `__init__` вызовется **ещё раз** на старом объекте. Это главная ловушка.
5. `__init__` должен вернуть `None`, иначе `TypeError: __init__() should return None`.

```py
class Cached:
    _cache = {}
    def __new__(cls, key):
        if key in cls._cache:
            return cls._cache[key]
        obj = super().__new__(cls)
        cls._cache[key] = obj
        return obj

    def __init__(self, key):
        self.calls = getattr(self, "calls", 0) + 1   # состояние «затирается»

a, b = Cached(1), Cached(1)
print(a is b, a.calls)   # True 2  <- __init__ отработал дважды на одном объекте
```

## 2. Тонкость: кто ругается на лишние аргументы

`object.__new__` и `object.__init__` не принимают аргументов. Но тогда почему класс с одним только `__init__(self, x)` спокойно создаётся, хотя `object.__new__` получает `x`? В CPython (`object_new` и `object_init`) правило такое: базовый метод **прощает лишние аргументы, если «соседний» метод переопределён**, и ругается, если нет.

| Класс определяет | `Cls(1)` | Почему |
| --- | --- | --- |
| ничего | `TypeError: Cls() takes no arguments` | ни `__new__`, ни `__init__` не переопределены |
| только `__init__` | работает | `object.__new__` прощает аргументы |
| только `__new__` | работает | `object.__init__` прощает аргументы |
| `__new__`, который зовёт `super().__new__(cls, x)` | `TypeError: object.__new__() takes exactly one argument` | ты сам передал лишнее наверх |

Практический вывод: в своём `__new__` передавай наверх только `cls` (для наследников `object`), а аргументы обрабатывай сам. Исключение — неизменяемые встроенные типы (`int`, `float`, `str`, `tuple`, `frozenset`): им значение нужно именно в `__new__`.

## 3. Когда `__new__` действительно нужен

**Неизменяемые типы.** Значение `float` или `tuple` фиксируется в момент создания, в `__init__` поменять его уже нельзя:

```py
class Money(float):
    def __new__(cls, value, currency):
        obj = super().__new__(cls, round(value, 2))   # значение задаётся только здесь
        obj.currency = currency
        return obj

class Upper(str):
    def __init__(self, value):
        value = value.upper()     # бесполезно: строка уже создана

print(Money(10.567, "BYN"), Upper("abc"))   # 10.57 abc
```

Так же устроены `NamedTuple` (через `tuple.__new__`), `Fraction`, `Decimal`, `pathlib.Path`.

**Кэширование и интернирование.** Вернуть уже существующий объект: так ведут себя `bool` (всегда `True`/`False`), члены `Enum` (`Color(1)` возвращает существующий член, а `EnumType.__call__` перехватывает вызов ещё на уровне метакласса), и Environment в Odoo (раздел 4).

**Фабрика подклассов.** `pathlib.Path(...)` исторически возвращал `PosixPath` или `WindowsPath` в зависимости от ОС — выбор подкласса в `__new__`.

**Создание без `__init__`.** `copy.copy` и `pickle` восстанавливают объект через `cls.__new__(cls)` (протокол `__reduce_ex__` и `copyreg.__newobj__`) и **не вызывают `__init__`**, а потом заливают `__dict__` или состояние из `__setstate__`. Если в `__init__` ты открываешь соединение или регистрируешь объект где-то, копия этого не сделает.

Альтернативы, о которых стоит сказать на интервью: синглтон и кэш часто чище сделать модульной переменной, `functools.cache` на фабричной функции или `classmethod`-конструктором (`Model.from_row(...)`), чем переопределять `__new__`. Если же нужен полный контроль над процессом (например, вообще запретить прямой вызов), это уровень метакласса: `Meta.__call__` из прошлого урока.

## 4. Мост в Odoo: `Environment.__new__` и `BaseModel.__init__`

В Odoo 19 (`odoo/orm/environments.py`) у `Environment` нет `__init__` — всё делается в `__new__`:

```py
class Environment(Mapping[str, "BaseModel"]):
    def __new__(cls, cr, uid, context, su=False):
        if uid == SUPERUSER_ID:
            su = True
        transaction = cr.transaction
        if transaction is None:
            transaction = cr.transaction = Transaction(Registry(cr.dbname))

        # if env already exists, return it
        for env in transaction.envs:
            if env.cr is cr and env.uid == uid and env.su == su and env.context == context:
                return env

        self = object.__new__(cls)
        self.cr, self.uid, self.su = cr, uid, su
        self.context = frozendict(context)
        self.transaction = transaction
        transaction.envs.add(self)
        ...
        return self

    def __setattr__(self, name, value):
        # once initialized, attributes are read-only
        if name in vars(self):
            raise AttributeError(f"Attribute {name!r} is read-only, call `env()` instead")
        return super().__setattr__(name, value)
```

Разберём, почему это сделано именно так, через пункты выше:

- `self.env(user=...)`, `with_context(...)`, `sudo()` в итоге создают `Environment(cr, uid, context, su)`. Если такой env уже есть в транзакции, возвращается **тот же объект**. Отсюда дешёвые переключения контекста и общий кэш записей внутри транзакции.
- **Почему нет `__init__`.** Если бы присвоения `self.cr = ...` стояли в `__init__`, то при возврате существующего env (факт 4 из раздела 1) `type.__call__` вызвал бы `__init__` повторно, и защитный `__setattr__` бросил бы `AttributeError: Attribute 'cr' is read-only`. Перенос всей инициализации в `__new__` — сознательное решение под кэш.
- **Почему не падает на лишних аргументах.** `__init__` не переопределён, но переопределён `__new__`, поэтому `object.__init__` прощает `cr, uid, context, su` (таблица из раздела 2).
- `Environment` наследует `collections.abc.Mapping` (урок #6), поэтому `type(Environment)` — это `ABCMeta`. Это пригодится в разделе 6.

А записи (recordset) — наоборот, создаются самым обычным путём: в `BaseModel` (`odoo/orm/models.py`) есть `__init__(self, env, ids, prefetch_ids)`, который просто кладёт три значения в слоты `env`, `_ids`, `_prefetch_ids` (урок #4 про `__slots__`), а `browse()` делает `self.__class__(self.env, ids, ids)`. Recordset — это дешёвый неизменяемый «указатель» на id, его не нужно кэшировать, поэтому `__new__` ему не нужен.

## 5. `__class_getitem__`: откуда берётся `Field[int]`

Выражение `X[int]` на **экземпляре** вызывает `type(x).__getitem__`. На **классе** это означало бы `__getitem__` метакласса, и до Python 3.7 модуль `typing` так и делал, со своим метаклассом `GenericMeta` — с конфликтами метаклассов и медленным импортом. PEP 560 добавил хук `__class_getitem__`: если у класса есть такой метод, `Cls[item]` вызывает `Cls.__class_getitem__(item)`. Он, как и `__init_subclass__`, неявно `classmethod`.

```py
class Box:
    def __class_getitem__(cls, item):
        return f"Box of {item!r}"

print(Box[int])                 # Box of <class 'int'>
print(type(list[int]))          # <class 'types.GenericAlias'>
print(list[int]())              # []  <- alias вызывается как сам list
```

Встроенные коллекции возвращают `types.GenericAlias`, `typing.Generic` возвращает `typing._GenericAlias`. Важно: **в рантайме параметр типа ни на что не влияет** — `list[int]()` создаёт обычный `list`, проверок нет. Это информация для mypy/pyright и для рантайм-библиотек вроде pydantic, которые читают её сами.

В Odoo 19 это видно прямо в определении полей (`odoo/orm/fields.py`, `fields_numeric.py`, `fields_relational.py`):

```py
T = typing.TypeVar("T")

class Field(typing.Generic[T]): ...
class Integer(Field[int]): ...
class Float(Field[float]): ...
class _Relational(Field[BaseModel]): ...
```

Но ведь `Field[int]` — не класс, а объект-alias. Как он может стоять в списке баз? Вот тут срабатывает шаг 1 из прошлого урока — `__mro_entries__` из того же PEP 560: alias подменяет себя настоящими классами, а исходную запись сохраняет в `__orig_bases__`:

```py
class Integer(Field[int]): pass
print(Integer.__mro__)        # (Integer, Field, Generic, object)
print(Integer.__orig_bases__) # (Field[int],)
```

То есть Odoo 19 типизирует значения полей (`record.age` — `int`) без единого метакласса и без влияния на скорость.

## 6. Абстрактные классы: как работает `ABCMeta`

`abc.ABC` — это просто класс с `metaclass=ABCMeta`. Механика (реализация на C в `_abc`, эталон на Python — `Lib/_py_abc.py`):

1. `@abstractmethod` лишь ставит атрибут `func.__isabstractmethod__ = True`. Работает и с `property`, `classmethod`, `staticmethod`, если `abstractmethod` стоит **внутри** (ближе к функции).
2. При создании класса `ABCMeta.__new__` собирает имена абстрактных атрибутов этого класса и всех унаследованных, которые не переопределены, в `cls.__abstractmethods__` (frozenset).
3. Запрет на создание делает **не** метакласс, а `object.__new__`: если у типа выставлен флаг `Py_TPFLAGS_IS_ABSTRACT` (его ставит присвоение `__abstractmethods__`), он бросает `TypeError`. Поэтому проверка происходит при **создании экземпляра**, а не при объявлении подкласса.

```py
import abc

class Repo(abc.ABC):
    @abc.abstractmethod
    def get(self, id): ...

class SqlRepo(Repo):
    pass

SqlRepo()  # TypeError: Can't instantiate abstract class SqlRepo
           #   without an implementation for abstract method 'get'
```

Следствия, о которых спрашивают:

- Абстрактность считается **один раз при создании класса**. Если потом дописать абстрактный метод в базу (monkey patching), уже созданные подклассы этого не заметят; для пересчёта есть `abc.update_abstractmethods(cls)` (3.10+), это нужно, например, декораторам классов вроде `dataclass`.
- Если твой класс переопределяет `__new__` и **не** зовёт `object.__new__`, проверка абстрактности пропадает.
- `ABCMeta` также перехватывает `isinstance`/`issubclass` (`__instancecheck__`/`__subclasscheck__`): виртуальные подклассы через `register()` и `__subclasshook__`, как мы видели в уроке #6 с `Sized`. Виртуальный подкласс **не** попадает в MRO, ничего не наследует и **не проверяется** на абстрактные методы.

**Конфликт метаклассов в Odoo.** У `BaseModel` метакласс `MetaModel`, у `Mapping`/`ABC` — `ABCMeta`. Они несравнимы, поэтому:

```py
class Report(models.AbstractModel, collections.abc.Sized):   # TypeError: metaclass conflict
    ...
```

Именно поэтому в Odoo «абстрактность» сделана своим механизмом: `models.AbstractModel` (`_auto = False`, нет таблицы) — это не `abc.ABC`, его можно наследовать через `_inherit`, и Python не помешает тебе вызвать его методы. А в `Environment(Mapping)` и `Registry(Mapping)` нет `MetaModel`, и `ABCMeta` там работает без проблем.

**ABC или `Protocol`?** ABC — номинальная типизация (нужно явно наследовать или `register`), даёт проверку при создании и готовые mixin-методы. `typing.Protocol` — структурная: подходит любой класс с нужными методами, проверяет mypy, а не рантайм (подробно в модуле 1.5).

## Практическое задание

Продолжаем мини-ORM из урока #7 (можно сразу в одном файле `lesson9.py`):

1. Сделай класс `Env(cr, uid, context)` с кэшем экземпляров **внутри `__new__`** (ключ: `uid` и `frozenset(context.items())`) и защитой атрибутов через `__setattr__`, как в Odoo. Проверь, что `Env(c, 1, {}) is Env(c, 1, {})`.
2. Перенеси присвоения атрибутов из `__new__` в `__init__` и покажи, что второй вызов падает с `AttributeError`. Объясни в двух предложениях, почему.
3. Сделай поле `Field` обобщённым (`class Field(Generic[T])`, `class Integer(Field[int])`) и выведи `Integer.__mro__` и `Integer.__orig_bases__`.
4. Сделай базовый `class Storage(abc.ABC)` с абстрактными `read(ids)` и `write(id, vals)`, а также реализацию `DictStorage`. Убедись, что подкласс без `write` не создаётся, и что класс, зарегистрированный через `Storage.register`, проходит `isinstance`, но падает при вызове `read`.
5. Бонус: попробуй унаследовать свою `Model` (с метаклассом из задания урока #8) и `collections.abc.Sized`, получи `metaclass conflict` и почини через `class ModelMeta(MyMeta, abc.ABCMeta)`.

## Вопросы как на собеседовании

1. Что происходит при вызове `Cls(*args)` с точки зрения `type.__call__`? В каком случае `__init__` не будет вызван, а в каком будет вызван повторно на уже существующем объекте? Как это учитывает `odoo.api.Environment`?
2. Когда без `__new__` действительно не обойтись? Назови минимум три случая, и почему для синглтона это часто не лучший выбор.
3. Как `ABCMeta` мешает создать экземпляр абстрактного класса: на каком шаге, каким кодом и почему виртуальный подкласс через `register()` эту проверку обходит? Почему в Odoo-модель нельзя просто подмешать `collections.abc.Sized`?

## Источники

- [Data model: ](https://docs.python.org/3/reference/datamodel.html#object.__new__)[`object.__new__`](https://docs.python.org/3/reference/datamodel.html#object.__new__)[, ](https://docs.python.org/3/reference/datamodel.html#object.__new__)[`object.__init__`](https://docs.python.org/3/reference/datamodel.html#object.__new__) и [Emulating generic types: ](https://docs.python.org/3/reference/datamodel.html#emulating-generic-types)[`__class_getitem__`](https://docs.python.org/3/reference/datamodel.html#emulating-generic-types)
- [`abc`](https://docs.python.org/3/library/abc.html)[ — Abstract Base Classes](https://docs.python.org/3/library/abc.html)
- [PEP 3119 — Introducing Abstract Base Classes](https://peps.python.org/pep-3119/)
- [PEP 560 — Core support for typing module and generic types](https://peps.python.org/pep-0560/)
- [CPython ](https://github.com/python/cpython/blob/main/Objects/typeobject.c)[`Objects/typeobject.c`](https://github.com/python/cpython/blob/main/Objects/typeobject.c) (`type_call`, `object_new`, `object_init`) и [`Lib/_py_abc.py`](https://github.com/python/cpython/blob/main/Lib/_py_abc.py)
- [odoo/orm/environments.py](https://github.com/odoo/odoo/blob/19.0/odoo/orm/environments.py), [odoo/orm/models.py](https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py), [odoo/orm/fields.py](https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py) (ветка 19.0)
- Fluent Python, 2-е изд., Лучано Рамальо — главы 13 «Interfaces, Protocols, and ABCs» и 24 «Class Metaprogramming»
