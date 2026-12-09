---
title: 'Вариантность: ковариантность, контравариантность и инвариантность'
slug: variance-covariance-contravariance
direction: backend
module: typing-data-models
order: 320
level: advanced
kind: lesson
est_minutes: 25
summary: 'Три вида вариантности и правило позиций: почему list инвариантен, а Sequence ковариантен, Callable, Mapping, TypeVar и принцип Лисков.'
outcomes:
- Три вида вариантности
- list против Sequence
- Callable и Mapping
- Вариантность в TypeVar и PEP 695
prerequisites: []
tags:
- python
- typing
- variance
- generics
applies_to:
- python-3.13
- odoo-19
sources:
- title: 'PEP 483 — The Theory of Type Hints: Covariance and Contravariance'
  url: https://peps.python.org/pep-0483/#covariance-and-contravariance
- title: 'PEP 484 — Type Hints: Variance'
  url: https://peps.python.org/pep-0484/
- title: 'PEP 695 — Type Parameter Syntax: Variance Inference'
  url: https://peps.python.org/pep-0695/#variance-inference
- title: 'Typing spec: Generics — Variance, Variance Inference'
  url: https://typing.python.org/en/latest/spec/generics.html#variance
- title: 'Typing reference: Variance of generic types'
  url: https://typing.python.org/en/latest/reference/generics.html#variance-of-generic-types
- title: typing — TypeVar.
  url: https://docs.python.org/3/library/typing.html#typing.TypeVar
status: published
updated: 2026-12-09
lang: ru
---

В [Урок #30: дженерики PEP 695 — class Box\[T\], def f\[T\] и оператор type против TypeVar и Generic](/directions/backend/lessons/generics-pep-695/) мы мельком увидели, что параметр PEP 695 «выводится» ковариантным или инвариантным, и что переименование `self._v` в `self.v` меняет результат. В [Урок #31: Protocol против ABC — структурная и номинальная типизация, ABCMeta изнутри и runtime\_checkable](/directions/backend/lessons/protocol-vs-abc/) правило «атрибут в протоколе инвариантен, property — ковариантен» осталось без объяснения. Сегодня закрываем обе темы: **вариантность** — это ответ на вопрос, как отношение «подтип» между элементами `Cat` и `Animal` переносится на контейнеры и функции `C[Cat]` и `C[Animal]`. Это один из самых частых вопросов на senior-собеседованиях по типизации, и он напрямую связан с принципом подстановки Лисков (LSP) из SOLID. Пригодится [Урок #3: MRO, C3-линеаризация и super() — основа \_inherit в Odoo](/directions/backend/lessons/mro-c3-linearization-super/) (MRO и `super()` — основа `_inherit`).

Окружение: CPython **3.12.16, 3.13.5 и 3.14.10**; mypy **2.4.1**, pyright **1.1.414**. Odoo — ветка 19.0, коммит `c647cc9` (ядро `odoo/` и `odoo/addons/base`). Весь вывод ниже взят из реальных прогонов; Java на этой машине не установлена, поэтому пример с `ArrayStoreException` приведён по спецификации JLS, без запуска.

## 1. Три вида вариантности

Пусть `Cat` — подтип `Animal`. Возьмём generic-тип `C[T]`. Есть три варианта:

- **Ковариантность**: `C[Cat]` — подтип `C[Animal]`. Отношение «подтип» **сохраняется**. Так ведут себя типы, из которых `T` только **читают**: `Sequence`, `tuple`, `frozenset`, `Iterable`.
- **Контравариантность**: наоборот, `C[Animal]` — подтип `C[Cat]`. Отношение **переворачивается**. Так ведут себя типы, в которые `T` только **передают**: аргументы `Callable`, `send` у `Generator`.
- **Инвариантность**: ни то, ни другое. `C[Cat]` и `C[Animal]` несовместимы в обе стороны. Так ведут себя типы, которые и читают, и пишут `T`: `list`, `dict`, `set`.

Полезное мнемоническое правило из теории типов — **позиции**: параметр в позиции **выхода** (результат функции, чтение) ковариантен, в позиции **входа** (аргумент функции, запись) контравариантен, а если он и там и там — инвариантен. Дальше мы увидим, что алгоритм вывода вариантности из PEP 695 формализует ровно эту идею.

Важно: вариантность — понятие **статическое**. Это правило для чекера (mypy/pyright), в рантайме CPython его не проверяет вообще (раздел 8).

## 2. `list` инвариантен, `Sequence` ковариантен

Классическая ловушка: `int` совместим с `float` (числовая башня PEP 484), но `list[int]` **не** совместим с `list[float]`.

```py
def total(xs: list[float]) -> float:
    return sum(xs)

ints: list[int] = [1, 2, 3]
total(ints)                     # 1

def count(xs: Sequence[float]) -> int:
    return len(xs)

count(ints)                     # 2
```

mypy 2.4.1:

```text
tc/basic.py:11: error: Argument 1 to "total" has incompatible type "list[int]"; expected "list[float]"  [arg-type]
tc/basic.py:11: note: "list" is invariant -- see https://mypy.readthedocs.io/en/stable/common_issues.html#variance
tc/basic.py:11: note: Consider using "Sequence" instead, which is covariant
```

pyright 1.1.414 говорит то же самое: `Type parameter "_T@list" is invariant, but "int" is not the same as "float"`. Вызов 2 оба чекера пропускают.

Почему так? Потому что `list` **можно менять**. Если бы `list[Cat]` считался `list[Animal]`, получилось бы вот что (рантайм, 3.14.10; на 3.12 и 3.13 результат тот же):

```py
def add_dog(animals: list[Animal]) -> None:
    animals.append(Dog("Бобик"))

cats: list[Cat] = [Cat("Буся")]
add_dog(cats)                      # чекер запрещает, рантайм — нет
```

```text
cats: [Буся, Бобик] | типы: ['Cat', 'Dog']
```

`cats` и параметр `animals` — **один и тот же объект**. Функция положила в «список животных» собаку, и у вызывающего в «списке кошек» оказался `Dog`. Это не ошибка рантайма: Python списки не типизирует. Ошибку поймает только тот, кто потом вызовет у элемента метод, которого у `Dog` нет, — и далеко от места, где список «расширили». Инвариантность `list` — способ запретить такую ситуацию **на этапе проверки типов**.

`Sequence[T]` — интерфейс **только для чтения**: у него нет `append`, `insert`, `__setitem__`. Оба чекера на `animals.append(Dog())` внутри функции с параметром `Sequence[Animal]` отвечают `"Sequence[Animal]" has no attribute "append"`. Раз записать в него нельзя, читать `Cat` как `Animal` безопасно, и `Sequence[Cat]` можно передать туда, где ждут `Sequence[Animal]`.

Откуда чекер это знает? Из стабов typeshed (`stdlib/builtins.pyi`, `stdlib/typing.pyi`):

```text
class tuple(Sequence[_T_co]):
class list(MutableSequence[_T]):
class dict(MutableMapping[_KT, _VT]):
class set(MutableSet[_T]):
class frozenset(AbstractSet[_T_co]):
class Sequence(Reversible[_T_co], Collection[_T_co]):
class MutableSequence(Sequence[_T]):
```

Суффикс `_co` — договорённость об имени ковариантного `TypeVar`. Обрати внимание на `MutableSequence(Sequence[_T])`: подкласс может **сузить** вариантность базы (ковариантный → инвариантный), но не наоборот (раздел 5).

И проверь себя на `tuple`: он неизменяемый, поэтому ковариантен — `a: tuple[float, ...] = (1, 2)` оба чекера принимают.

## 3. `Callable`: аргументы контравариантны, результат ковариантен

Функция — это «контейнер», который **принимает** аргументы и **отдаёт** результат. Поэтому по правилу позиций:

- по аргументам `Callable` **контравариантен**: туда, где нужна функция для `Cat`, можно дать функцию, которая умеет работать с любым `Animal`;
- по результату **ковариантен**: туда, где ждут результат `Animal`, можно дать функцию, возвращающую `Cat`.

```py
def feed_cat(f: Callable[[Cat], Animal]) -> Animal:
    return f(Cat())

def animal_to_cat(a: Animal) -> Cat:
    return Cat()

def cat_to_object(c: Cat) -> object:
    return c

feed_cat(animal_to_cat)   # 1: аргумент шире (Animal), результат уже (Cat) -> OK
feed_cat(cat_to_object)   # 2: результат шире (object) -> ошибка

def use_animal_fn(f: Callable[[Animal], None]) -> None:
    f(Animal())

def handle_cat(c: Cat) -> None: ...
def handle_animal(a: Animal) -> None: ...
use_animal_fn(handle_cat)     # 3: обработчик только кошек -> ошибка
use_animal_fn(handle_animal)  # 4: OK
```

mypy:

```text
tc/callable.py:16: error: Argument 1 to "feed_cat" has incompatible type "Callable[[Cat], object]"; expected "Callable[[Cat], Animal]"  [arg-type]
tc/callable.py:23: error: Argument 1 to "use_animal_fn" has incompatible type "Callable[[Cat], None]"; expected "Callable[[Animal], None]"  [arg-type]
```

Логика вызова 3: `use_animal_fn` внутри передаёт в `f` объект `Animal()`. Если `f` — `handle_cat`, которая рассчитывает на методы `Cat`, получим `AttributeError` в рантайме. А `animal_to_cat` (вызов 1) принимает `Animal`, значит, точно справится с `Cat`, и возвращает `Cat`, который является `Animal`. Безопасно с обеих сторон.

Пример из PEP 483: `Callable[[float], None]` — подтип `Callable[[int], None]`. Функция, умеющая работать с любым `float`, справится и с `int`.

**`Generator` — классический пример контравариантного параметра в стандартной библиотеке.** В typeshed:

```text
_YieldT_co = TypeVar("_YieldT_co", covariant=True)
_SendT_contra = TypeVar("_SendT_contra", contravariant=True, default=None)
_ReturnT_co = TypeVar("_ReturnT_co", covariant=True, default=None)
class Generator(Iterator[_YieldT_co], Protocol[_YieldT_co, _SendT_contra, _ReturnT_co]):
```

`yield` отдаёт значения наружу (выход → ковариантно), а `send(value)` принимает значения внутрь (вход → контравариантно). Проверено: `g1: Generator[int, Cat, None] = gen()`, где `gen()` возвращает `Generator[int, Animal, None]`, проходит, а `g2: Generator[int, object, None] = gen()` — ошибка обоих чекеров (pyright: `Type parameter "_SendT_contra@Generator" is contravariant, but "Animal" is not a supertype of "object"`). Генератор, который через `send` принимает `Animal`, можно отдать туда, где будут слать только `Cat`, но не туда, где будут слать любой `object`.

## 4. `Mapping`: значение ковариантно, ключ инвариантен

```py
d: dict[str, int] = {"a": 1}
m1: Mapping[str, object] = d      # 1: значение
m2: Mapping[object, int] = d      # 2: ключ
m3: MutableMapping[str, object] = d  # 3
```

mypy:

```text
tc/containers.py:12: error: Incompatible types in assignment (expression has type "dict[str, int]", variable has type "Mapping[object, int]")  [assignment]
tc/containers.py:13: error: Incompatible types in assignment (expression has type "dict[str, int]", variable has type "MutableMapping[str, object]")  [assignment]
```

Вызов 1 проходит. В typeshed: `class Mapping(Collection[_KT], Generic[_KT, _VT_co])` и `class MutableMapping(Mapping[_KT, _VT])`. Почему значение ковариантно — понятно: `Mapping` только читает значения. Но почему **ключ** инвариантен, хотя `Mapping` его тоже не меняет?

В самом стабе есть комментарий: «We wish the key type could also be covariant, but that doesn't work, see discussion in python/typing#273». Там Иван Левкивский привёл контрпример (сокращённо):

```py
def fun(m: Mapping[float, Any]):
    return m[0.1]

class StrangeMap(Mapping[int, Any]):
    def __getitem__(self, item):
        return item << 5        # рассчитывает, что ключ — int
```

Если бы `Mapping` был ковариантен по ключу, то `StrangeMap` (ключи `int`) был бы подтипом `Mapping[float, Any]`, вызов `fun(StrangeMap())` прошёл бы проверку, а в рантайме упал бы на `0.1 << 5`. Причина глубже: **индексация — это передача ключа внутрь**, то есть входная позиция, контравариантная. А `keys()` отдаёт ключи наружу — выходная позиция, ковариантная. Один параметр стоит в обеих позициях, поэтому инвариантен. Ковариантность по значению тоже не идеальна (`get(key, default)` принимает default типа значения), и в стабе у этой перегрузки стоит `# type: ignore[misc] ... Covariant type as parameter`.

Практика: `dict[str, int]` нельзя передать как `dict[str, object]`, и `Mapping[str, int]` тоже нельзя передать как `Mapping[object, int]`. Если ключи — строки, а нужен более широкий тип ключа, придётся копировать словарь.

## 5. Объявляем вариантность руками: `TypeVar`

В старом синтаксисе (до PEP 695, и в Odoo 19 — см. раздел 9) вариантность задаёт автор класса:

```py
from typing import TypeVar, Generic

T_co = TypeVar("T_co", covariant=True)
class LegacyCov(Generic[T_co]):
    def get(self) -> T_co: raise NotImplementedError

T = TypeVar("T")                       # по умолчанию инвариантен
class LegacyReader(Generic[T]):
    def get(self) -> T: raise NotImplementedError
```

`lc: LegacyCov[Animal] = lc_cat` — OK, а `l: LegacyReader[Animal] = l_cat` — ошибка у обоих чекеров (`Type parameter "T@LegacyReader" is invariant`). Хотя оба класса **только читают** `T`: без `covariant=True` старый `TypeVar` инвариантен.

Если объявленная вариантность противоречит использованию, чекер ругается. Пример: попытка сделать значение `Mapping` контравариантным.

```py
T_contra = TypeVar("T_contra", contravariant=True)
class Bad(Mapping[str, T_contra]):
    def __getitem__(self, key: str) -> T_contra: raise NotImplementedError
    ...
```

```text
mypy:    Variance of TypeVar "T_contra" incompatible with variance in parent type  [type-var]
mypy:    Cannot use a contravariant type variable as return type  [misc]
pyright: Variance of type argument "T_contra@Bad" is incompatible with base class "Mapping"
```

В рантайме у `TypeVar` есть три флага, которые описаны в документации `typing`: `__covariant__`, `__contravariant__` и `__infer_variance__` (последний — с 3.12). Атрибута `__variance__` **нет**. Вывод `exp1.py` (3.12.16, 3.13.5, 3.14.10 — одинаково):

```text
TypeVar(covariant=True): co=True contra=False infer=False
TypeVar(contravariant=True): co=False contra=True infer=False
TypeVar(): co=False contra=False infer=False
TypeVar(infer_variance=True): co=False contra=False infer=True
class Box[T] (PEP 695): co=False contra=False infer=True
covariant+contravariant -> ValueError: Bivariant types are not supported.
```

Параметры PEP 695 всегда создаются с `__infer_variance__ = True`: их вариантность не записана в объекте, её вычисляет чекер. Флаг `infer_variance=True` позволяет включить такой же вывод и для старого `TypeVar`. Но есть деталь: **mypy 2.4.1 этот аргумент не принимает** (`Unexpected argument to "TypeVar()": "infer_variance"`), хотя в typeshed он есть. pyright принимает.

## 6. PEP 695: как чекер выводит вариантность

Алгоритм из typing spec (раздел «Variance Inference», изначально PEP 695). Для каждого параметра `T` класса строятся две специализации: `upper` — класс с `T = object`, `lower` — класс с `T = сам T`. Затем:

1. если `lower` можно присвоить в `upper` → **ковариантен**;
2. иначе, если `upper` можно присвоить в `lower` → **контравариантен**;
3. иначе → **инвариантен**.

Интуиция: «можно ли заменить узкий тип широким, не сломав ни один член класса». Если `T` встречается только в результатах методов, то `Reader[T]` присваивается в `Reader[object]` — ковариантно. Если только в аргументах, всё наоборот.

Проверка (`tc/infer.py`; важно: исходные переменные **явно аннотированы**, иначе чекер может сам подобрать `T` из ожидаемого типа и спрятать инвариантность — на этом я сначала ошибся):

```py
class Reader[T]:                      # T только на выходе, хранится в _v
    def __init__(self, v: T) -> None:
        self._v = v
    def get(self) -> T:
        return self._v

class ReaderPublic[T]:                # то же, но атрибут публичный: v
    def __init__(self, v: T) -> None:
        self.v = v

class Sink[T]:                        # T только на входе
    def put(self, v: T) -> None:
        raise NotImplementedError

class Cell[T]:                        # и вход, и выход
    def __init__(self, v: T) -> None:
        self._v = v
    def get(self) -> T:
        return self._v
    def set(self, v: T) -> None:
        self._v = v

r: Reader[Animal] = r_cat                  # 1
rp: ReaderPublic[Animal] = rp_cat          # 2
s: Sink[Cat] = s_animal                    # 3
c: Cell[Animal] = c_cat                    # 4
```

Оба чекера:

```text
tc/infer.py:46: ... "ReaderPublic[Cat]" ... "ReaderPublic[Animal]"  Type parameter "T@ReaderPublic" is invariant
tc/infer.py:48: ... "Cell[Cat]" ... "Cell[Animal]"                  Type parameter "T@Cell" is invariant
```

Итог: 1 (ковариантен) и 3 (контравариантен) — OK; 2 и 4 — ошибки.

**Загадка из #30: `self._v` против `self.v`.** Публичный атрибут `v` можно и читать, и **перезаписать снаружи** (`rp.v = Animal()`), поэтому он стоит и во входной, и в выходной позиции. Атрибут с подчёркиванием чекеры считают приватным и **исключают** из вывода вариантности. Отдельно проверил property (`tc/underscore.py`): класс с `_v` и `@property v` без сеттера оба чекера выводят ковариантным, а если добавить `@v.setter` — инвариантным. Эта оговорка **не записана** ни в PEP 695, ни в typing spec: её добавили в mypy (PR #17782, 2024) ради теста из conformance suite, pyright делает так же, и на [discuss.python.org](http://discuss.python.org) в 2025 обсуждали, стоит ли внести её в спецификацию. Тонкость: исключение касается только **атрибутов** с подчёркиванием, не методов.

## 7. Принцип Лисков и переопределение методов

Метод — это функция, поэтому для переопределения действуют те же правила, что для `Callable`: **аргументы можно расширять, результат — сужать**. Это и есть часть принципа подстановки Лисков (LSP): если код работает с объектом базового класса, подмена на объект подкласса не должна его сломать.

```py
class Shelter:
    def adopt(self, a: Cat) -> Animal:
        return a
    def count(self, n: int = 0) -> int:
        return n

class WiderArg(Shelter):
    def adopt(self, a: Animal) -> Animal:      # аргумент шире: OK
        return a

class NarrowerReturn(Shelter):
    def adopt(self, a: Cat) -> Cat:            # результат уже: OK
        return a

class WiderReturn(Shelter):
    def adopt(self, a: Cat) -> object:         # результат шире: ошибка
        return a

class ExtraOptional(Shelter):
    def count(self, n: int = 0, tag: str = "") -> int:   # доп. параметр с default: OK
        return n

class Base:
    def f(self, x: Animal) -> None: ...
class NarrowerArg(Base):
    def f(self, x: Cat) -> None: ...           # аргумент уже: ошибка
```

mypy:

```text
tc/lsp.py:21: error: Return type "object" of "adopt" incompatible with return type "Animal" in supertype "Shelter"  [override]
tc/lsp.py:31: error: Argument 1 of "f" is incompatible with supertype "Base"; supertype defines the argument type as "Animal"  [override]
tc/lsp.py:31: note: This violates the Liskov substitution principle
```

Почему сужать аргумент нельзя: вызывающий код знает только `Base` и имеет право передать любой `Animal`. Если `NarrowerArg.f` принимает только `Cat`, при `b: Base = NarrowerArg(); b.f(Dog())` будет ошибка внутри переопределения. Почему нельзя расширять результат: вызывающий ждёт `Animal` и может вызвать `speak()`, а `object` такого метода не обещает.

Дополнительный параметр с default безопасен: старые вызовы `count(5)` продолжают работать.

## 8. Рантайм: Java-массивы против CPython

### Java: ковариантные массивы и `ArrayStoreException`

Java выбрала для массивов ковариантность: если `S` — подтип `T`, то `S[]` — подтип `T[]`. За это она платит проверкой **при каждой записи** в массив ссылочного типа. JLS §10.5: для массива типа `A[]`, где `A` — ссылочный тип, присваивание элементу проверяется в рантайме, и если значение несовместимо с типом элемента, бросается `ArrayStoreException`. Пример в духе JLS (сокращённо):

```java
ColoredPoint[] cpa = new ColoredPoint[10];
Point[] pa = cpa;            // ок: массивы ковариантны
pa[0] = new Point();         // компилируется, в рантайме ArrayStoreException
```

Так можно, потому что массив в Java **помнит** тип своих элементов в рантайме (reified). А вот дженерики Java (`List<T>`) инвариантны и стираются (type erasure) — поэтому для них нет рантайм-проверки, и ошибку ловят на этапе компиляции. Python пошёл по третьему пути: `list[T]` инвариантен **для чекера**, а в рантайме параметр `T` тоже стирается и ничего не проверяется.

### CPython вариантность не проверяет

`exp1.py`, все три версии одинаково:

```text
isinstance([], list[int]) -> TypeError: isinstance() argument 2 cannot be a parameterized generic
isinstance([], Sequence[int]) -> TypeError: isinstance() argument 2 cannot be a parameterized generic
issubclass(list, Sequence) -> True
issubclass(list, Sequence[int]) -> TypeError: issubclass() argument 2 cannot be a parameterized generic
ints is objs: True | ints: [1, 2, 'строка']
type([1]) == type([1.0]): True | list[int] == list[float]: False
repr(list[int]): list[int]
```

Что здесь видно:

- `list[int]` — объект-«дженерик-алиас», он хранит аргумент (поэтому `list[int] == list[float]` даёт `False`), но экземпляры списка (`[1]`) про свой параметр ничего не знают: `type([1]) is type([1.0])`.
- `isinstance` с параметризованным дженериком — `TypeError`, причём не только для `list`, но и для `Sequence` из `collections.abc`. Без параметра `issubclass(list, Sequence)` работает.
- Через «широкую» ссылку в список можно положить что угодно: `objs: list[object] = ints; objs.append("строка")` меняет тот же объект.

Вывод для практики: аннотации защищают только при запуске чекера (и в CI). Если нужна гарантия в рантайме — это валидация (pydantic, ручные проверки), как в [Урок #29: зачем аннотации — \_\_annotations\_\_ в рантайме, mypy и pyright, рантайм-валидация в pydantic и FastAPI](/directions/backend/lessons/annotations-mypy-pyright-pydantic/).

## 9. Мост к Odoo 19

Odoo 19 поддерживает Python от 3.10 (`MIN_PY_VERSION = (3, 10)`), поэтому generic-код написан в старом синтаксисе: `T = typing.TypeVar("T")` **без** `covariant=True` (классов и функций с параметрами в скобках PEP 695 в `odoo/` нет). Значит, все собственные generic-классы Odoo для чекера **инвариантны**, даже если по смыслу они «только для чтения». Файла `py.typed` в Odoo нет, поэтому без `--follow-untyped-imports` mypy вообще не анализирует `odoo.*` (получил `Skipping analyzing "odoo.tools.misc": module is installed, but missing library stubs or py.typed marker`).

### `Field[T]` — дескриптор с несимметричным чтением и записью

`odoo/orm/fields.py`:

```py
class Field(typing.Generic[T]):          # строка 92, T = typing.TypeVar("T")
    ...
    def __get__(self, record: BaseModel, owner=None) -> T:      # 1643
        ...
    def __set__(self, records: BaseModel, value) -> None:      # 1808, value без типа
```

Подклассы подставляют `T`: `Integer(Field[int])`, `Float(Field[float])`, `Boolean(Field[bool])`, `BaseString(Field[str | typing.Literal[False]])`, `_Relational(Field[BaseModel])`, `BaseDate(Field[T | typing.Literal[False]], typing.Generic[T])`.

Я смоделировал этот дескриптор (`tc/field.py`) и сравнил с вариантом, где `__set__` принимает `value: T`:

```text
r.f = "строка"   # Field.__set__ без аннотации value -> ошибки нет
r.s = "строка"   # StrictField.__set__(value: T)     -> ошибка: "Literal['строка']" is not assignable to "int"
fo: Field[object] = fi   # сам объект-дескриптор -> ошибка: Type parameter "T@Field" is invariant
```

Два вывода. Первый: сам `Field[T]` инвариантен, потому что `T` — обычный `TypeVar`. Второй, важнее: **через экземпляр записи** `record.field = ...` тип записываемого значения в Odoo не проверяется, потому что `value` в `__set__` не аннотирован (это `Any`). Чтение `record.field` даёт `T`. На практике это удобно: в поле часто присваивают не только значение типа `T`, но и id, команду или recordset, и ORM сам конвертирует. Но для чекера это дыра: записать строку в `Integer`-поле он не запретит.

### `vals_list: list[ValuesType]` в `create`

`odoo/orm/types.py`:

```py
ContextType = Mapping[str, typing.Any]
ValuesType = dict[str, typing.Any]
```

А `create` объявлен как `def create(self, vals_list: list[ValuesType]) -> Self:` (`models.py:4617`). Казалось бы, `list` и `dict` инвариантны, и `list[dict[str, int]]` не должен пройти. Проверил (`tc/odoo_ctx.py`):

```py
def by_mapping(context: Mapping[str, object]) -> None: ...
def by_dict(vals_list: list[dict[str, object]]) -> None: ...
def by_dict_any(vals_list: list[dict[str, Any]]) -> None: ...   # как ValuesType в Odoo

by_mapping(ctx)       # 1: ctx: dict[str, int]
by_dict(vals)         # 2: vals: list[dict[str, int]]
by_dict_any(vals)     # 3
```

Оба чекера ругаются только на 2: `Type parameter "_T@list" is invariant, but "dict[str, int]" is not the same as "dict[str, object]"`. 1 проходит, потому что `Mapping` ковариантен по значению; 3 проходит, потому что `Any` совместим с чем угодно в обе стороны. **`Any` в `ValuesType` прячет инвариантность.** Это удобно для legacy-кода Odoo, но означает, что чекер не заметит, если в словарь значений попадёт неожиданный тип.

И ещё про мутацию: `list` инвариантен именно потому, что его можно менять, и в Odoo значения действительно меняются. `_prepare_create_values` (`models.py:4775`) делает `vals.pop(fname, None)` и `vals.setdefault(...)`, а `_add_missing_default_values` в ветке «нет пропущенных defaults» возвращает `defaults = values` — **тот же словарь**. Переопределения тоже мутируют: в `addons/base/models/res_partner.py` (строки 940–942) `vals['website'] = self._clean_website(vals['website'])` и `vals['company_name'] = False`. То есть словарь, который передал вызывающий, может измениться. Это ровно та ситуация, из-за которой `list`/`dict` нельзя считать ковариантными.

### Переопределение `create` и LSP

В `odoo/addons` 38 переопределений вида `def create(self, vals_list):` — **все без аннотаций**, например `res.partner` с `@api.model_create_multi`. Для чекера неаннотированный параметр — `Any`, поэтому нарушение LSP в сигнатуре он не увидит. В Odoo `_inherit` собирает цепочку классов через MRO ([Урок #3: MRO, C3-линеаризация и super() — основа \_inherit в Odoo](/directions/backend/lessons/mro-c3-linearization-super/)), и каждый следующий `create` вызывает `super().create(vals_list)`. Если переопределение сузит аргумент (например, потребует `dict` вместо `list` — хотя базовая реализация допускает и `tuple` через `assert isinstance(vals_list, (list, tuple))`) или перестанет вызывать `super()`, сломается вся цепочка. Правило LSP здесь — контракт, который держится на дисциплине, а не на чекере.

### `frozendict` и `ReadonlyDict`

`odoo/tools/misc.py`:

```py
class frozendict(dict[K, T], typing.Generic[K, T]):          # 964
class ReadonlyDict(Mapping[K, T], typing.Generic[K, T]):     # 1676
```

Оба задуманы как неизменяемые: `frozendict` переопределяет `__setitem__`, `pop`, `update` и т. п., чтобы они бросали `NotImplementedError`, а `ReadonlyDict` просто не наследует `dict` и не даёт методов записи. Но оба объявлены со старым инвариантным `T` (`K = typing.TypeVar('K')`, `T = typing.TypeVar('T')`). Проверка (`tc/odoo_frozen.py`, mypy с `--follow-untyped-imports`):

```text
"frozendict[str, int]" is not assignable to "frozendict[str, object]"   Type parameter "T@frozendict" is invariant
"ReadonlyDict[str, int]" is not assignable to "ReadonlyDict[str, object]"   Type parameter "T@ReadonlyDict" is invariant
```

При этом `m_obj: Mapping[str, object] = ro_int` проходит: если смотреть на `ReadonlyDict` **как на** `Mapping`, работает ковариантность `Mapping` по значению. Урок: вариантность — свойство **объявленного типа переменной**, а не объекта.

## Шпаргалка

| Тип | Вариантность | Почему |
| --- | --- | --- |
| `list[T]`, `set[T]`, `dict[K, V]` | инвариантны | можно и читать, и писать |
| `Sequence[T]`, `tuple[T, ...]`, `frozenset[T]`, `Iterable[T]` | ковариантны | только чтение |
| `Mapping[K, V]` | `K` инвариантен, `V` ковариантен | ключ передаётся внутрь в `__getitem__` и отдаётся в `keys()` |
| `MutableMapping[K, V]`, `MutableSequence[T]` | инвариантны | есть запись |
| `Callable[[P], R]` | `P` контравариантен, `R` ковариантен | аргумент — вход, результат — выход |
| `Generator[Y, S, R]` | `Y`, `R` ковариантны, `S` контравариантен | `yield` отдаёт, `send` принимает |
| переопределение метода | аргументы шире, результат уже | LSP |
| свой класс со старым `TypeVar` | инвариантен по умолчанию | нужно `covariant=True` |
| свой класс PEP 695 | выводится чекером | `_private` атрибуты не учитываются |

Короткое правило: **producer — ковариантен, consumer — контравариантен, и то и другое — инвариантен** (PECS в Java: Producer Extends, Consumer Super).

## Практическое задание

Python 3.12+, venv с `mypy` и `pyright`. Odoo нужен только для чтения исходников.

Напиши мини-библиотеку «шина событий» с тремя generic-классами в синтаксисе PEP 695:

1. `EventSource[T]` — только отдаёт события: метод `def latest(self) -> T`. Добейся, чтобы чекер вывел **ковариантность**.
2. `EventHandler[T]` — только принимает: `def handle(self, event: T) -> None`. Добейся **контравариантности**.
3. `EventBus[T]` — и то и другое (хранит список обработчиков и последнее событие). Покажи, что он **инвариантен**.

Затем:

- Для каждого класса получи вывод mypy и pyright на присваиваниях `src_animal: EventSource[Animal] = src_cat`, `h_cat: EventHandler[Cat] = h_animal`, `bus_animal: EventBus[Animal] = bus_cat` (исходные переменные аннотируй явно!).
- Перепиши `EventSource` в старом синтаксисе `class EventSource(Generic[T])` с `T = TypeVar("T")` и покажи, что он стал инвариантным. Исправь через `covariant=True`.
- Добавь в `EventSource` публичный атрибут `self.last: T` и посмотри, что стало с вариантностью; потом переименуй в `self._last`. Объясни результат.
- **Odoo.** Открой `odoo/tools/misc.py` и найди `ReadonlyDict`. Предложи минимальное изменение, после которого `ReadonlyDict[str, int]` можно присвоить в `ReadonlyDict[str, object]`, и проверь его обоими чекерами. Подумай, не сломает ли это что-нибудь (подсказка: раздел 4, ключ `Mapping`).

Результат: таблица «класс → вариантность» по обоим чекерам, результат с подчёркиванием и своё изменение для `ReadonlyDict`.

## Вопросы для самопроверки

1. Объясни, почему `list[int]` нельзя передать в параметр `list[float]`, а `Sequence[int]` в `Sequence[float]` можно. Покажи на примере с мутацией, что сломалось бы, если бы `list` был ковариантен. Почему `Mapping` ковариантен по значению, но инвариантен по ключу?
2. Почему `Callable` контравариантен по аргументам? Как это связано с переопределением методов и принципом Лисков? Приведи пример переопределения в Odoo (`create(self, vals_list)`), где нарушение LSP чекер не заметит, и объясни почему.
3. Опиши алгоритм вывода вариантности из typing spec (upper/lower) на примере `class Sink[T]` с методом `put(self, v: T)`. Почему `self._v` и `self.v` дают разный результат, и почему эта оговорка спорна? Что из этого проверяет рантайм CPython?

## Источники

- [PEP 483 — The Theory of Type Hints: Covariance and Contravariance](https://peps.python.org/pep-0483/#covariance-and-contravariance)
- [PEP 484 — Type Hints: Variance](https://peps.python.org/pep-0484/)
- [PEP 695 — Type Parameter Syntax: Variance Inference](https://peps.python.org/pep-0695/#variance-inference)
- [Typing spec: Generics — Variance, Variance Inference](https://typing.python.org/en/latest/spec/generics.html#variance)
- [Typing reference: Variance of generic types](https://typing.python.org/en/latest/reference/generics.html#variance-of-generic-types)
- [typing — TypeVar.](https://docs.python.org/3/library/typing.html#typing.TypeVar)[**covariant**](https://docs.python.org/3/library/typing.html#typing.TypeVar)[, ](https://docs.python.org/3/library/typing.html#typing.TypeVar)[**contravariant**](https://docs.python.org/3/library/typing.html#typing.TypeVar)[, ](https://docs.python.org/3/library/typing.html#typing.TypeVar)[**infer\_variance**](https://docs.python.org/3/library/typing.html#typing.TypeVar)
- [mypy: Variance of generic types](https://mypy.readthedocs.io/en/stable/generics.html#variance-of-generic-types)
- [mypy: Common issues — Incompatible overrides](https://mypy.readthedocs.io/en/stable/common_issues.html#incompatible-overrides)
- [python/typing#273 — Make Mapping covariant in keys (too)](https://github.com/python/typing/pull/273)
- [mypy PR #17782 — Allow covariance with attribute that has "\_" name prefix](https://github.com/python/mypy/pull/17782)
- [Java Language Specification, ch. 10 Arrays (§10.5 ArrayStoreException)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-10.html)
- [odoo/orm/fields.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py)
- [odoo/orm/types.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/orm/types.py)
- [odoo/orm/models.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py)
- [odoo/tools/misc.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/tools/misc.py)
