---
title: 'Protocol против ABC: структурная и номинальная типизация'
slug: protocol-vs-abc
direction: backend
module: typing-data-models
order: 310
level: advanced
kind: lesson
est_minutes: 25
summary: 'Два способа сказать «подходит»: ABCMeta изнутри, register и __subclasshook__, typing.Protocol, runtime_checkable и цена isinstance.'
outcomes:
- 'ABC изнутри: abstractmethod и кэши issubclass'
- register() и __subclasshook__
- typing.Protocol для статического чекера
- runtime_checkable и стоимость isinstance
prerequisites: []
tags:
- python
- typing
- protocol
- abc
applies_to:
- python-3.13
- odoo-19
sources:
- title: PEP 3119 — Introducing Abstract Base Classes
  url: https://peps.python.org/pep-3119/
- title: 'PEP 544 — Protocols: Structural subtyping (static duck typing)'
  url: https://peps.python.org/pep-0544/
- title: abc — Abstract Base Classes
  url: https://docs.python.org/3/library/abc.html
- title: collections.abc — Abstract Base Classes for Containers
  url: https://docs.python.org/3/library/collections.abc.html
- title: typing — Protocol, runtime_checkable
  url: https://docs.python.org/3/library/typing.html#typing.Protocol
- title: 'What''s New In Python 3.12: typing (getattr_static, frozen protocol members)'
  url: https://docs.python.org/3/whatsnew/3.12.html#typing
status: published
updated: 2026-12-09
lang: ru
---

В [Урок #30: дженерики PEP 695 — class Box\[T\], def f\[T\] и оператор type против TypeVar и Generic](/directions/backend/lessons/generics-pep-695/) мы писали `class LRU[K, V](MutableMapping[K, V])` и не задавались вопросом, почему `LRU` вообще «является» `MutableMapping`. Сегодня отвечаем: потому что он **унаследован** от него. Это номинальная типизация. Есть второй путь: тип подходит, если у него **есть** нужные методы. Это структурная типизация, и в Python у неё два механизма: `__subclasshook__` у ABC и `typing.Protocol`. Вопрос «ABC или Protocol» часто задают на собеседованиях. После урока ты ответишь на него с опорой на исходники `_abc.c` и `typing.py`. Пригодятся [Урок #9: new и init, class\_getitem, ABCMeta](/directions/backend/lessons/new-init-class-getitem-abcmeta/) (`ABCMeta` впервые), [Урок #6: свой контейнер и протоколы collections.abc](/directions/backend/lessons/custom-container-collections-abc/) (свой контейнер и `collections.abc`) и [Урок #27: структурное сопоставление match/case — байткод, \_\_match\_args\_\_ и ловушки паттернов](/directions/backend/lessons/structural-pattern-matching/) (`match`/`case`).

Окружение: CPython **3.12.16, 3.13.5 и 3.14.10**; mypy **2.4.1**, pyright **1.1.414**. Исходники CPython — `Lib/abc.py`, `Lib/_py_abc.py`, `Lib/typing.py` из установленного 3.14.10 и `Modules/_abc.c` тега v3.14.0. Odoo — ветка 19.0, коммит `c647cc9` (ядро `odoo/`). Весь вывод ниже взят из реальных прогонов.

## 1. Два способа сказать «подходит»

**Номинальная типизация**: тип `B` совместим с `A`, только если `B` **объявлен** наследником `A` (стоит в его MRO). Так работают Java, C#, и так работает обычный `isinstance(x, SomeClass)`.

**Структурная типизация**: `B` совместим с `A`, если у `B` **есть** все члены, которые требует `A`, с совместимыми типами. Имя и наследование не важны. Это формализованная «утиная типизация»: в рантайме Python всегда так и жил (`for x in obj` просто вызывает `type(obj).__iter__`), а PEP 544 дал способ описать это для статического чекера.

В Python оба мира перемешаны:

- `abc.ABC` — номинальный, но с двумя лазейками: `register()` (объявить подклассом без наследования) и `__subclasshook__` (решать по наличию методов).
- `typing.Protocol` — структурный для mypy/pyright, а в рантайме — тоже ABC (`_ProtocolMeta` наследует `ABCMeta`), и `isinstance` с ним работает только с `@runtime_checkable`.

## 2. ABC изнутри: `abstractmethod` и `__abstractmethods__`

```py
from abc import ABC, abstractmethod

class Repo(ABC):
    @abstractmethod
    def get(self, id: int): ...
    @property
    @abstractmethod
    def name(self) -> str: ...
    def describe(self):              # обычный метод-миксин
        return f"repo {self.name}"
```

Вывод на 3.14.10 (на 3.12 и 3.13 — то же):

```text
abc impl: abc _abc
Repo.__abstractmethods__ = ['get', 'name']
TypeError: Can't instantiate abstract class Repo without an implementation for abstract methods 'get', 'name'
Half.__abstractmethods__ = ['name']
Full() ok: repo pg
after patch still: Can't instantiate abstract class Late without an implementation for abstract methods 'get', 'name'
after update_abstractmethods: repo x
```

Как это работает:

1. `@abstractmethod` ничего не регистрирует. Он только ставит функции атрибут `__isabstractmethod__ = True`. `property`, `classmethod`, `staticmethod` пробрасывают этот флаг, поэтому `@property @abstractmethod` работает.
2. `ABCMeta.__new__` после создания класса вызывает `_abc_init(cls)` из C-модуля `_abc`. Он собирает имена: всё из `namespace` с `__isabstractmethod__`, плюс абстрактные имена баз, которые в новом классе всё ещё абстрактны. Результат записывается в `cls.__abstractmethods__` (frozenset).
3. Запись `__abstractmethods__` в C-коде типа ставит флаг `Py_TPFLAGS_IS_ABSTRACT`. **Проверку делает не `ABCMeta`, а `object.__new__`**: если флаг стоит, он бросает `TypeError: Can't instantiate abstract class ...`. Поэтому класс со своим `__new__`, который не вызывает `object.__new__`, обходит проверку. Odoo прямо об этом пишет в `odoo/orm/domains.py`: `Domain` — «abstract class (ABC), but not marked as such because we overwrite **new**».
4. Набор считается **один раз** при создании класса. Если дописать метод потом (`Late.get = ...`), класс всё ещё абстрактный. Для этого есть `abc.update_abstractmethods(cls)` (3.10+), его вызывают декораторы классов вроде `dataclass`.

Проверка только при создании экземпляра — и только для настоящих подклассов. Что такое «не настоящие», смотри в разделе 4.

## 3. `issubclass(C, ABC)`: алгоритм и три кэша

`Lib/abc.py` сначала пытается `from _abc import ...` (C-реализация), и только при `ImportError` берёт чистый Python из `Lib/_py_abc.py`. В CPython работает C-версия: у каждого ABC есть атрибут `_abc_impl` — объект `_abc._abc_data` (структура сокращена, комментарии мои):

```text
typedef struct {
    PyObject_HEAD
    PyObject *_abc_registry;          // WeakSet виртуальных подклассов (register)
    PyObject *_abc_cache;             // WeakSet «точно подкласс»
    PyObject *_abc_negative_cache;    // WeakSet «точно не подкласс»
    uint64_t _abc_negative_cache_version;
} _abc_data;
```

И один глобальный на модуль `abc_invalidation_counter`, его возвращает `abc.get_cache_token()`.

`_abc__abc_subclasscheck_impl` в `Modules/_abc.c` идёт так:

1. `subclass` в `_abc_cache` → `True`.
2. Если `_abc_negative_cache_version` меньше глобального счётчика — очистить отрицательный кэш и обновить версию. Иначе, если `subclass` в отрицательном кэше → `False`.
3. Вызвать `cls.__subclasshook__(subclass)`. `True` → в положительный кэш, `False` → в отрицательный, `NotImplemented` → дальше.
4. `PyType_IsSubtype` — `cls` есть в MRO `subclass` → `True` (в кэш).
5. Реестр: `subclass` лежит прямо в `_abc_registry` → `True` (быстрый путь, без кэша), иначе рекурсивно `issubclass(subclass, rcls)` для каждого зарегистрированного.
6. Рекурсивно по `cls.__subclasses__()`.
7. Ничего не подошло → в отрицательный кэш, `False`.

`isinstance(obj, ABC)` (`_abc_instancecheck`) берёт `obj.__class__`, сначала смотрит кэши, а потом вызывает `__subclasscheck__` для `obj.__class__` и, если он отличается, ещё и для `type(obj)`.

Почему отрицательный кэш нужно сбрасывать, а положительный нет: «был подклассом» навсегда остаётся правдой, а «не был» может измениться после любого `register()` где угодно в программе. Поэтому `register()` увеличивает **глобальный** счётчик, и при следующей проверке каждый ABC сам выкидывает свой отрицательный кэш. Реальный вывод `_dump_registry` после `Repo.register(Csv)` и проверки `issubclass(int, Repo)`:

```text
cache token 17 -> 18
Class: __main__.Repo
Inv. counter: 18
_abc_registry: {<weakref at 0x7f3170993f60; to 'type' at 0x3f2c9fc0 (Csv)>}
_abc_cache: set()
_abc_negative_cache: {<weakref at 0x7f3170993dd0; to 'type' at 0x142b940 (int)>}
_abc_negative_cache_version: 18
```

Обрати внимание: `Csv` нет в `_abc_cache`, хотя `isinstance(Csv(), Repo)` уже вызывали. Это быстрый путь шага 5 в C-версии. В `_py_abc.py` тот же класс попал бы в кэш: две реализации отличаются в деталях, контракт одинаковый. Все множества — **слабые** (как в [Урок #8: как рождается класс — метаклассы, prepare и init\_subclass](/directions/backend/lessons/metaclasses-class-creation/) и уроке про `weakref`), поэтому ABC не держит в памяти классы, которые через него проверяли.

## 4. `register()`: виртуальные подклассы

```py
class Csv:                           # ни от кого не наследуется
    def get(self, id): return id

Repo.register(Csv)
```

```text
issubclass(Csv, Repo): True | Repo in Csv.__mro__: False
hasattr(Csv(), 'describe'): False
Csv() instantiates despite no 'name': Csv
```

Три вывода, которые часто спрашивают:

- **В MRO `Repo` не появляется**, поэтому миксин-методы (`describe`) не наследуются, `super()` их тоже не найдёт.
- **Абстрактные методы не проверяются.** `Csv` не реализует `name`, но создаётся спокойно. `register()` — это обещание программиста, а не проверка.
- Регистрация наследуется: подклассы `Csv` тоже считаются подклассами `Repo` (шаг 5 рекурсивный).

Ещё одна деталь из `_abc.c`: у ABC может быть `__abc_tpflags__` (у `collections.abc.Sequence` и `Mapping`), и `register()` копирует флаги `Py_TPFLAGS_SEQUENCE`/`Py_TPFLAGS_MAPPING` на зарегистрированный класс. Именно эти флаги проверяют `MATCH_SEQUENCE`/`MATCH_MAPPING` из урока #27:

```text
before: not a sequence pattern
after Sequence.register: single 7 | many
Recs.__flags__ & SEQUENCE(1<<5): True
```

То есть `Sequence.register(X)` меняет поведение `match`/`case` для `X`. Запомни, это всплывёт в разделе про Odoo.

## 5. `__subclasshook__`: структурная проверка внутри ABC

Так работают «одноразовые» ABC из `collections.abc`. `Lib/_collections_abc.py`:

```py
def _check_methods(C, *methods):
    mro = C.__mro__
    for method in methods:
        for B in mro:
            if method in B.__dict__:
                if B.__dict__[method] is None:
                    return NotImplemented
                break
        else:
            return NotImplemented
    return True

class Iterable(metaclass=ABCMeta):
    ...
    @classmethod
    def __subclasshook__(cls, C):
        if cls is Iterable:
            return _check_methods(C, "__iter__")
        return NotImplemented
```

```text
Iterable: True Sized: True
NoIter Iterable: False
list Hashable: False (list.__hash__ is None: True )
Bag Container? False | Set hook own: False
before register: Set False Sequence False
after  register: Set True Sequence True
```

Что важно:

- Метод ищется **по `__dict__` классов в MRO**, а не через `getattr`. Атрибут экземпляра или `__getattr__` не считается, как и для настоящих dunder-методов (урок #4).
- `__iter__ = None` — официальный способ сказать «я НЕ iterable», даже если родитель iterable. Так `list` не `Hashable`: `list.__hash__ is None`.
- `if cls is Iterable` нужен, чтобы хук не наследовался: подкласс `Iterable` (например, `Sequence`) не должен проходить только по `__iter__`.
- Хук есть только у ABC «из одного-двух методов»: `Hashable`, `Iterable`, `Iterator`, `Sized`, `Container`, `Callable`, `Collection`, `Reversible`, `Awaitable`, `AsyncIterable` и т.д. У `Set`, `Sequence`, `Mapping` хука **нет**: по набору методов нельзя отличить последовательность от отображения (у обоих `__getitem__`, `__len__`, `__iter__`). Туда — только наследованием или `register()`.
- Результат хука попадает в кэши из раздела 3, поэтому повторная проверка — один поиск в WeakSet.

## 6. `typing.Protocol` для статического чекера (PEP 544)

Протокол — это класс, который описывает **интерфейс**, а совместимость с ним чекер вычисляет по структуре. Файл `tc/structural.py`:

```py
class SupportsClose(Protocol):
    def close(self) -> None: ...

class Conn:                       # ни от кого не наследуется
    def close(self) -> None: ...

class BadConn:
    def close(self, force: bool) -> None: ...   # лишний обязательный аргумент

def shutdown(x: SupportsClose) -> None:
    x.close()

shutdown(Conn())                  # OK: структурно совпадает
shutdown(BadConn())               # ошибка: сигнатура не совпала

class Closeable(ABC):             # номинальный вариант
    @abstractmethod
    def close(self) -> None: ...

def shutdown_abc(x: Closeable) -> None: ...
shutdown_abc(Conn())              # ошибка: Conn не наследник Closeable
```

```text
tc/structural.py:23: error: Argument 1 to "shutdown" has incompatible type "BadConn"; expected "SupportsClose"  [arg-type]
tc/structural.py:23: note: Following member(s) of "BadConn" have conflicts:
tc/structural.py:23: note:     Expected:
tc/structural.py:23: note:         def close(self) -> None
tc/structural.py:23: note:     Got:
tc/structural.py:23: note:         def close(self, force: bool) -> None
tc/structural.py:35: error: Argument 1 to "shutdown_abc" has incompatible type "Conn"; expected "Closeable"  [arg-type]
```

Чекер сверяет **сигнатуры и типы**, а не только имена. Это главное отличие от рантайма (раздел 7).

### Атрибуты и property

```py
class HasName(Protocol):
    name: str                     # читаемый И записываемый

class HasNameRO(Protocol):
    @property
    def name(self) -> str: ...    # только чтение

class Frozen:
    @property
    def name(self) -> str: return "x"

a: HasName = Frozen()             # ошибка
b: HasNameRO = Frozen()           # OK
```

```text
mypy:    Protocol member HasName.name expected settable variable, got read-only attribute
pyright: "name" is invariant because it is mutable
```

Правило: `name: str` в протоколе означает «можно читать и писать `str`», поэтому атрибут **инвариантен**. Если нужно только чтение — пиши `@property`, тогда подходит и атрибут, и property, и подтип (`Literal["x"]`). Это предмет урока #32 про вариантность.

### Generic-протоколы в синтаксисе PEP 695

```py
class SupportsRead[T](Protocol):
    def read(self, n: int = -1, /) -> T: ...

class BytesSrc:
    def read(self, n: int = -1, /) -> bytes: return b""

def slurp[T](src: SupportsRead[T]) -> T:
    return src.read()

reveal_type(slurp(BytesSrc()))    # mypy: "bytes", pyright: "bytes"
```

`T` выводится из структуры `BytesSrc.read`. Это ровно то, что делает typeshed: `_typeshed.SupportsRead[T_co]` — протокол, его использует и Odoo (раздел 9). В старом синтаксисе было `class SupportsRead(Protocol[T_co])` с ручным `covariant=True`; в PEP 695 вариантность выводится сама (урок #30).

### Callback-протоколы

`Callable[[dict, bool], bool]` не умеет выразить имена параметров, keyword-only, значения по умолчанию, `*args`, перегрузки. Для этого протокол с `__call__`:

```py
class OnWrite(Protocol):
    def __call__(self, vals: dict[str, object], *, check: bool = True) -> bool: ...

def good(vals: dict[str, object], *, check: bool = True) -> bool: return check
def bad(vals: dict[str, object], check: bool) -> bool: return check

hook: OnWrite = good              # OK
hook2: OnWrite = bad              # ошибка
```

```text
pyright: Type "(vals: dict[str, object], check: bool) -> bool" is not assignable to type "(vals: dict[str, object], *, check: bool = True) -> bool"
           Parameter "check" is missing default argument (reportAssignmentType)
```

### Явное наследование от протокола

Наследоваться от протокола можно и явно: `class Ids(Records)`. Тогда `Ids` становится **обычным номинальным** подклассом (не протоколом — для этого нужно ещё раз указать `Protocol` в базах), получает методы протокола с их телами как миксины, а чекер считает нереализованные члены абстрактными:

```text
mypy:    tc/structural.py:103: error: Cannot instantiate abstract class "Ids" with abstract attribute "__iter__"  [abstract]
pyright: Cannot instantiate abstract class "Ids"  "Records.__iter__" is not implemented (reportAbstractUsage)
```

А в рантайме тот же код работает: у протокольных методов нет `__isabstractmethod__`, `__abstractmethods__` пустой (`ExplicitFile() ok: None | abstract: frozenset()`). Если нужна рантайм-гарантия — пометь методы протокола `@abstractmethod` явно, это разрешено. Явное наследование выбирают, чтобы чекер проверил реализацию в месте объявления класса, а не там, где объект впервые передали.

## 7. Протокол в рантайме: `_ProtocolMeta` и `@runtime_checkable`

`class Protocol(Generic, metaclass=_ProtocolMeta)`, а `class _ProtocolMeta(ABCMeta)`. Значит, протокол — это ABC, и вся машинерия раздела 3 работает и для него. Что добавляет `typing.py` (3.14.10):

- `_ProtocolMeta.__new__`: если `Protocol` есть в базах, все остальные базы обязаны быть протоколами (или `object`/`Generic`, или из `_PROTO_ALLOWLIST` — это `collections.abc.Iterable`, `Callable`, `contextlib.AbstractContextManager` и др.). Иначе `TypeError: Protocols can only inherit from other protocols`.
- `_ProtocolMeta.__init__`: `cls.__protocol_attrs__ = _get_protocol_attrs(cls)` — набор имён считается **один раз** при создании класса.
- `@runtime_checkable` ставит `_is_runtime_protocol = True` и вычисляет `__non_callable_proto_members__`.
- `__subclasshook__` протокола — функция `_proto_hook`: та же идея, что `_check_methods`, по `__dict__` в MRO.

Без декоратора — ошибка, с декоратором — проверка **только наличия имён**:

```text
plain Protocol: Instance and class checks can only be used with @runtime_checkable protocols
File: True | Weird: True
issubclass(File, SupportsClose): True
type(SupportsClose): _ProtocolMeta | mro: ['_ProtocolMeta', 'ABCMeta', 'type', 'object']
__protocol_attrs__: {'close'}
```

`File.close(self, force, timeout) -> int` и даже `Weird.close = 42` проходят. Сигнатуры, типы, даже «вызываемость» не проверяются. Документация прямо говорит: «runtime\_checkable will check only the presence of the required methods or attributes, not their type signatures or types».

`__instancecheck__` у протокола: сначала обычный `_abc_instancecheck` (кэши + `_proto_hook` по классу), а если он сказал `False` — второй проход по **экземпляру**: `inspect.getattr_static(instance, attr)` для каждого имени из `__protocol_attrs__`. Второй проход нужен для атрибутов, которые появляются в `__init__`:

```text
Named (attr from __init__): True
issubclass data-protocol: Protocols with non-method members don't support issubclass(). Non-method members: 'name'.
Lazy (property): True
Dyn (__getattr__): False | hasattr: True
after Named.age=1 attrs: {'name'}
lambda is Handler: True
```

Что поменялось в **3.12** (What's New 3.12, typing):

- `hasattr()` заменили на `inspect.getattr_static()`. Поэтому property **не вычисляется** при `isinstance` (в выводе нет «property evaluated»), а `__getattr__` **не учитывается**: `Dyn` — `False`, хотя `hasattr` даёт `True`. Прокси-объекты на `__getattr__` перестали проходить проверку.
- Члены протокола **заморожены** при создании класса: `Named.age = 1` не меняет `__protocol_attrs__`.
- Это сделали ради скорости: «isinstance() checks against runtime-checkable protocols enjoy a speed up of between two and 20 times», но протоколы с большим числом членов могут стать медленнее, чем в 3.11.
- `issubclass()` с протоколом, у которого есть поля-данные, — `TypeError` (поле может появиться только у экземпляра). На 3.12 сообщение без списка полей, на 3.13+ со списком.
- `lambda is Handler: True` — callback-протокол в рантайме проверяет только наличие `__call__`, т.е. любой вызываемый объект.

И на будущее: в документации 3.15 объявлено устаревшим (удаление в 3.20) делать `isinstance` с подпротоколом, который сам **не** помечен `@runtime_checkable`, но наследует помеченный. На 3.14.10 это молча работает (`SubClose isinstance: False` без предупреждения). Правило: каждый протокол, который проверяешь в рантайме, помечай декоратором явно.

## 8. Сколько стоит `isinstance`

`exp4.py`, `timeit`, лучшее из 5 повторов по 200 000 вызовов:

| Проверка | 3.12.16 | 3.13.5 | 3.14.10 |
| --- | --- | --- | --- |
| `isinstance(i, Impl)` — обычный класс | 15 нс | 12 нс | 14 нс |
| `isinstance(i, Base)` — ABC, из кэша | 86 нс | 83 нс | 80 нс |
| `isinstance(p, Sized)` — ABC + hook, из кэша | 83 нс | 83 нс | 79 нс |
| `isinstance(o, Base)` — ABC, `False` | 89 нс | 94 нс | 83 нс |
| `hasattr(p, "close")` | 30 нс | 28 нс | 28 нс |
| `isinstance(p, P1)` — протокол, `True` | 174 нс | 141 нс | 139 нс |
| `isinstance(o, P1)` — протокол, `False` | 1518 нс | 1569 нс | 1405 нс |
| `isinstance(p, P8)` — протокол из 8 членов, `False` | 1480 нс | 1551 нс | 1488 нс |

Почему так: положительный ответ протокола попадает в ABC-кэш (`_proto_hook` вернул `True` по классу), и дальше это почти цена ABC. А **отрицательный** ответ каждый раз идёт во второй проход: Python-цикл с `getattr_static`, который обходит MRO вручную. Это в 17–18 раз дороже ABC. Документация советует: в горячем коде вместо `isinstance(x, SomeProto)` используй `hasattr`. ABC с хуком тоже структурный, но кэширует и «нет».

## 9. Мост к Odoo 19

### Модели: номинальная система поверх `type`

`class MetaModel(type)` и `class BaseModel(metaclass=MetaModel)` в `odoo/orm/models.py` — **не ABC**. Совместимость моделей строится номинально, но не через ручное наследование, а через `_inherit` и реестр: при загрузке registry собирает для каждой модели класс, у которого в `__bases__` стоят классы из всех модулей с этим `_name` (урок [Урок #3: MRO, C3-линеаризация и super() — основа \_inherit в Odoo](/directions/backend/lessons/mro-c3-linearization-super/) про MRO и `super()`). `_abstract = True` у `AbstractModel` — это флаг ORM «нет таблицы», с `abc.abstractmethod` он никак не связан.

А вот рекордсеты — чистая утиная типизация: `BaseModel` определяет `__len__`, `__iter__`, `__reversed__`, `__contains__`, `__getitem__`, `__and__`, `__or__`, `__sub__`, `__eq__`, `__lt__`, `__le__`, `__hash__`. И в конце `models.py`:

```py
collections.abc.Set.register(BaseModel)
# not exactly true as BaseModel doesn't have index or count
collections.abc.Sequence.register(BaseModel)
```

Реальный прогон на ядре Odoo 19 (`exp5.py`, 3.14.10):

```text
type(BaseModel) MRO: ['MetaModel', 'type', 'object']
issubclass Set/Sequence/Sized: True True True
Set in BaseModel.__mro__: False | isdisjoint: False | index: False
BaseModel Py_TPFLAGS_SEQUENCE (1<<5): True
```

Ровно то, что мы разобрали в разделе 4:

- рекордсет `isinstance(..., Set)` и `isinstance(..., Sequence)` — для кода вроде `isinstance(value, AbstractSet)` в `odoo/orm/fields.py` (оператор `in` в `filter_function`) и `isinstance(arg, Iterable)` в `freehash` из `odoo/tools/misc.py`;
- но миксины не пришли: `isdisjoint`, `index`, `count` нет, и сами разработчики Odoo пишут «not exactly true»;
- `Sized`/`Iterable` проходят и без регистрации — через `__subclasshook__`;
- из-за `register()` рекордсет получил флаг `Py_TPFLAGS_SEQUENCE`, значит `match records: case [rec]: ...` сработает как sequence-паттерн (флаг проверен, сам `match` на рекордсете с живой базой не запускался).

### `collections.abc` как базовые классы

В Odoo 19 много номинальных наследников ABC ради готовых миксинов: `Registry(Mapping[str, type["BaseModel"]])` в `odoo/orm/registry.py`, `Environment(Mapping[str, "BaseModel"])` в `odoo/orm/environments.py`, `RecordCache(Mapping[str, typing.Any])` в `models.py`, `Property(abc.Mapping)` в `fields_properties.py`, `LangProxyDict(collections.abc.MutableMapping)` в `fields_textual.py`, `PrefetchMany2one(Reversible)` в `fields_relational.py`, `Session(collections.abc.MutableMapping)` и `GeoIP(collections.abc.Mapping)` в `odoo/http.py`, и в `odoo/tools`: `LRU(MutableMapping[K, V], typing.Generic[K, V])`, `StackMap`, `OrderedSet(MutableSet[T], ...)`, `ReadonlyDict`, `ConstantMapping`, `ReversedIterable`. Пишешь `__getitem__`, `__iter__`, `__len__` — и получаешь `get`, `keys`, `items`, `__eq__`, `__contains__` бесплатно. Это главный практический довод за ABC.

### Собственные ABC

`from abc import ABC, abstractmethod` во всём ядре `odoo/` (без `tests`) — ровно в двух файлах:

- `odoo/http.py`: `class Dispatcher(ABC)` с `@classmethod @abstractmethod is_compatible_with`, `@abstractmethod dispatch` и `handle_error`. Плюс `__init_subclass__`, который кладёт подкласс в `_dispatchers[cls.routing_type]` (урок #10 про реестр без метакласса). ABC здесь — гарантия, что каждый тип роутинга (`http`, `jsonrpc`, `json2`) реализует все три метода.
- `odoo/tools/set_expression.py`: `class SetExpression(ABC)` — 12 абстрактных членов, включая `key` как `@property @abstractmethod`, `__and__`, `__eq__`, `__hash__`:

```text
SetExpression abstract: 12 ['__and__', '__eq__', '__hash__', '__invert__'] ...
TypeError: Can't instantiate abstract class SetExpression without an implementation for abstract meth ...
```

`ABCMeta`, `__subclasshook__` и `@runtime_checkable` в ядре Odoo 19 **не встречаются ни разу**.

### `Protocol` в Odoo 19

Ровно одно место: `odoo/tools/babel/javascript_extractor.py`, внутри `if TYPE_CHECKING:`:

```py
from _typeshed import SupportsRead, SupportsReadline   # тоже протоколы typeshed

class _FileObj(SupportsRead[bytes], SupportsReadline[bytes], Protocol):
    def seek(self, offset: int, whence: int = ..., /) -> int: ...
    def tell(self) -> int: ...
```

Это классическое применение: описать «файлоподобный объект» как сумму протоколов, чтобы чекер принял и `io.BytesIO`, и настоящий файл. В рантайме этого класса нет. Ещё один приём — в `odoo/sql_db.py`: `_CursorProtocol = psycopg2.extensions.cursor` при `TYPE_CHECKING`, иначе `object`, и `class BaseCursor(_CursorProtocol)`. Название «Protocol», но это не протокол, а трюк: для чекера `BaseCursor` — наследник курсора psycopg2 (видит `execute`, `fetchall`), в рантайме — обычный класс.

## Когда что выбирать

| Критерий | ABC (`abc.ABC`) | `Protocol` |
| --- | --- | --- |
| Модель | номинальная (+ `register`, `__subclasshook__`) | структурная |
| Кто проверяет | рантайм: `TypeError` при создании, `isinstance` | статический чекер; рантайм — только с `@runtime_checkable` |
| Что проверяется | наличие реализации `@abstractmethod` у наследника | для чекера — сигнатуры и типы; в рантайме — только имена |
| Нужно ли менять чужой класс | да: наследование или `register()` | нет |
| Общий код (миксины) | да: `Mapping` даёт `get`/`items` | только при явном наследовании |
| `isinstance` | \~80–90 нс, кэширует и «да», и «нет» | \~140 нс «да», \~1,5 мкс «нет» |
| Типичное применение | своя иерархия плагинов, `Dispatcher`, `SetExpression`, контейнеры на `collections.abc` | интерфейсы к чужому коду, файлоподобные объекты, колбэки, тестовые фейки, «порты» в гексагональной архитектуре |
| Odoo 19 | `Dispatcher`, `SetExpression`, `Registry(Mapping)`, `register(BaseModel)` | один `_FileObj` под `TYPE_CHECKING` |

Короткое правило: **ABC — когда ты владеешь иерархией и хочешь гарантий и общего кода; Protocol — когда описываешь, что тебе нужно от объекта, которым не владеешь.** А `@runtime_checkable` — для редких рантайм-диспатчей, не для валидации.

## Практическое задание

Python 3.12+ (лучше 3.14), venv с `mypy` и `pyright`. Odoo не нужен.

1. **Порт для платёжки.** Напиши `class PaymentGateway(Protocol)` с методами `def charge(self, amount: Decimal, currency: str, *, idempotency_key: str) -> str: ...` и `def refund(self, charge_id: str) -> None: ...`. Сделай два адаптера без наследования (`FakeGateway` для тестов и `StripeLikeGateway`), и функцию `checkout(gw: PaymentGateway, ...)`. Сломай `idempotency_key` в одном адаптере (сделай позиционным) и сравни ошибки mypy и pyright.
2. **Тот же порт через ABC.** Перепиши на `class PaymentGatewayABC(ABC)` с `@abstractmethod`. Покажи, что адаптер без `refund` падает с `TypeError` при создании, а `PaymentGatewayABC.register(Adapter)` без `refund` — нет. Выведи `_dump_registry()` до и после `register` и объясни, что поменялось в `Inv. counter`.
3. **Рантайм.** Добавь `@runtime_checkable` и покажи объект, который проходит `isinstance(x, PaymentGateway)`, но упадёт при первом вызове `charge`. Замерь `isinstance` для `True` и `False` и сравни с ABC из пункта 2.
4. **Odoo.** В исходнике `odoo/orm/models.py` (19.0) найди `Set.register(BaseModel)`. Объясни письменно: какие методы `Set`-миксина рекордсет НЕ получил, что вернёт `isinstance(env['res.partner'], collections.abc.Sequence)`, и предложи, как бы ты описал «рекордсет-подобный объект» протоколом для своей функции, принимающей и рекордсеты, и списки id.

Результат: ошибки чекеров из пункта 1, `_dump_registry` из пункта 2, замеры из пункта 3 и протокол из пункта 4.

## Вопросы для самопроверки

1. Опиши по шагам, что делает `issubclass(C, SomeABC)` в `Modules/_abc.c`: какие три WeakSet есть в `_abc_impl`, зачем глобальный `abc_invalidation_counter` и почему сбрасывается только отрицательный кэш. Чем виртуальный подкласс из `register()` отличается от настоящего (MRO, миксины, проверка `@abstractmethod`, флаги `Py_TPFLAGS_SEQUENCE`)?
2. Что именно проверяет `isinstance(obj, P)` для `@runtime_checkable` протокола, а что — mypy при передаче `obj` в функцию с параметром `P`? Приведи пример объекта, который проходит одно и не проходит другое. Что изменилось в 3.12 (`getattr_static`, заморозка `__protocol_attrs__`) и почему отрицательный ответ протокола в \~17 раз дороже, чем у ABC?
3. Тимлид предлагает ввести в вашем Odoo-проекте `class PaymentProvider(ABC)` и обязать все адаптеры наследоваться от него, а ты считаешь, что лучше `Protocol`. Аргументируй обе стороны (миксины, рантайм-гарантии, чужие классы, тесты, `register`), опираясь на то, как в Odoo 19 сделаны `Dispatcher(ABC)` и `Sequence.register(BaseModel)`, и предложи итоговое решение.

## Источники

- [PEP 3119 — Introducing Abstract Base Classes](https://peps.python.org/pep-3119/)
- [PEP 544 — Protocols: Structural subtyping (static duck typing)](https://peps.python.org/pep-0544/)
- [abc — Abstract Base Classes](https://docs.python.org/3/library/abc.html)
- [collections.abc — Abstract Base Classes for Containers](https://docs.python.org/3/library/collections.abc.html)
- [typing — Protocol, runtime\_checkable](https://docs.python.org/3/library/typing.html#typing.Protocol)
- [What's New In Python 3.12: typing (getattr\_static, frozen protocol members)](https://docs.python.org/3/whatsnew/3.12.html#typing)
- [Typing spec: Protocols](https://typing.python.org/en/latest/spec/protocol.html)
- [CPython Lib/abc.py](https://github.com/python/cpython/blob/main/Lib/abc.py)
- [CPython Lib/\_py\_abc.py](https://github.com/python/cpython/blob/main/Lib/_py_abc.py)
- [CPython Modules/\_abc.c](https://github.com/python/cpython/blob/main/Modules/_abc.c)
- [CPython Lib/\_collections\_abc.py](https://github.com/python/cpython/blob/main/Lib/_collections_abc.py)
- [CPython Lib/typing.py](https://github.com/python/cpython/blob/main/Lib/typing.py)
- [mypy: Protocols and structural subtyping](https://mypy.readthedocs.io/en/stable/protocols.html)
- [odoo/orm/models.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py)
- [odoo/http.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/http.py)
- [odoo/tools/set\_expression.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/tools/set_expression.py)
- [odoo/tools/babel/javascript\_extractor.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/tools/babel/javascript_extractor.py)
