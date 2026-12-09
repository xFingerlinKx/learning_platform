---
title: TypedDict, Required, NotRequired, ReadOnly и Unpack для **kwargs
slug: typeddict-required-readonly-unpack
direction: backend
module: typing-data-models
order: 330
level: advanced
kind: lesson
est_minutes: 25
summary: TypedDict изнутри CPython, total, Required и NotRequired, открытый мир, ReadOnly и вариантность, Unpack для **kwargs, closed и extra_items.
outcomes:
- Устройство TypedDict внутри CPython
- total, Required и NotRequired
- ReadOnly и вариантность
- Generic TypedDict и Unpack для **kwargs
prerequisites: []
tags:
- python
- typing
- typeddict
- pep-705
applies_to:
- python-3.13
- odoo-19
sources:
- title: typing — TypedDict, Required, NotRequired, ReadOnly, Unpack (docs.python.org)
  url: https://docs.python.org/3/library/typing.html#typing.TypedDict
- title: 'Typing spec: Typed dictionaries (наследование, assignability, Mapping/dict, ReadOnly, closed)'
  url: https://typing.python.org/en/latest/spec/typeddict.html
- title: 'PEP 589 — TypedDict: Type Hints for Dictionaries with a Fixed Set of Keys'
  url: https://peps.python.org/pep-0589/
- title: PEP 655 — Marking individual TypedDict items as required or potentially-missing
  url: https://peps.python.org/pep-0655/
- title: 'PEP 705 — TypedDict: Read-only items'
  url: https://peps.python.org/pep-0705/
- title: PEP 692 — Using TypedDict for more precise kwargs typing
  url: https://peps.python.org/pep-0692/
status: published
updated: 2026-12-09
lang: ru
---

В [Урок #32: вариантность — ковариантность, контравариантность и инвариантность list, Sequence, Callable и Mapping](/directions/backend/lessons/variance-covariance-contravariance/) мы выяснили, что `dict[K, V]` инвариантен, потому что его можно менять, а `Mapping` ковариантен по значению, потому что из него только читают. Сегодня — тип, который живёт ровно на этой границе: **`TypedDict`**, словарь с фиксированным набором строковых ключей, у каждого из которых свой тип. Это самый частый способ типизировать JSON, ответы API, `**kwargs` и — что важно для Odoo-разработчика — «словари значений» вроде `vals` в Odoo. На собеседованиях про него спрашивают «чем `TypedDict` отличается от dataclass», «почему его нельзя передать в `dict[str, Any]`» и «что делает `ReadOnly`». После урока ты ответишь на все три через механизм, а не по памяти.

Окружение: CPython **3.12.16, 3.13.5, 3.14.10** (и для проверки PEP 728 — **3.15.2**, скачан через `uv`); mypy **2.4.1**, pyright **1.1.414** (проверка с `--python-version 3.13`). Odoo — ветка 19.0, коммит `c647cc9` (ядро `odoo/` и `odoo/addons/base`). Весь вывод ниже — из реальных прогонов.

## 1. Зачем нужен `TypedDict`

Есть три способа описать «запись с полями»: класс (dataclass, pydantic-модель), `NamedTuple` и `TypedDict`. Первые два создают **новый тип объекта**: у экземпляра dataclass свой класс, атрибуты, `__eq__`. `TypedDict` ничего нового в рантайме не создаёт. Это **описание формы обычного `dict`** для статического чекера:

```py
from typing import TypedDict, NotRequired

class Movie(TypedDict):
    title: str
    year: NotRequired[int]

m: Movie = {"title": "Alien"}          # обычный литерал словаря
m2 = Movie(title="Blade Runner", year=1982)
print(type(m2))                        # <class 'dict'>
```

Когда это правильный выбор:

- данные **уже являются словарями** и должны остаться ими: JSON из `json.loads`, ответы HTTP-API, конфиги, `**kwargs`, vals в Odoo;
- нельзя (или дорого) менять рантайм: legacy-код, который делает `vals.get(...)`, `vals.pop(...)`, `dict(**vals)`;
- нужна **структурная** совместимость: любой словарь подходящей формы годится, неважно, кто его создал.

Когда нет: если нужна валидация в рантайме — это pydantic ([Урок #29: зачем аннотации — \_\_annotations\_\_ в рантайме, mypy и pyright, рантайм-валидация в pydantic и FastAPI](/directions/backend/lessons/annotations-mypy-pyright-pydantic/)); если нужны методы и инварианты — класс. `TypedDict` в рантайме не проверяет **ничего**: `Movie(title=1, extra="x")` спокойно возвращает `{'title': 1, 'extra': 'x'}` на всех трёх версиях.

## 2. Как `TypedDict` устроен внутри CPython

Код ниже — из `Lib/typing.py` в 3.14 (в 3.12/3.13 логика та же, отличается только работа с аннотациями).

### `TypedDict` — это функция, а класс создаёт метакласс

С Python 3.9 `TypedDict` — **функция** (функциональный синтаксис `TypedDict("Name", {...})`). Как же тогда работает `class Movie(TypedDict)`? Через `__mro_entries__` (PEP 560):

```py
TypedDict.__mro_entries__ = lambda bases: (_TypedDict,)
_TypedDict = type.__new__(_TypedDictMeta, 'TypedDict', (), {})
```

Когда интерпретатор видит в базах не класс, он вызывает `__mro_entries__` и подставляет `_TypedDict`. У `_TypedDict` метакласс `_TypedDictMeta`, поэтому создание `Movie` попадает в `_TypedDictMeta.__new__`. Что он делает:

1. **Проверяет базы**: каждая база должна иметь метакласс `_TypedDictMeta` или быть `Generic`. Иначе `TypeError: cannot inherit from both a TypedDict type and a non-TypedDict base class` (проверил `class Mixed(TypedDict, dict)`).
2. **Создаёт класс с подменёнными базами**: `type.__new__(_TypedDictMeta, name, (*generic_base, dict), ns)`. То есть реальные базы — только `dict` (и `Generic`, если класс generic). Настоящие «родители» сохраняются лишь в `__orig_bases__`.
3. **Считает ключи** (ниже) и пишет `__required_keys__`, `__optional_keys__`, `__readonly_keys__`, `__mutable_keys__` (последние две — с 3.13), `__total__`.
4. Подменяет вызов: `__call__ = dict`. Поэтому `Movie(title=...)` — это буквально `dict(title=...)`.
5. Запрещает проверки типов: `__subclasscheck__` и `__instancecheck__` бросают `TypeError('TypedDict does not support instance and class checks')`.

Пункт 2 даёт неожиданный эффект: **наследование `TypedDict` не видно в MRO**.

```text
class Base(TypedDict): a: int
class Child(Base, total=False): b: str
class GrandChild(Child): c: NotRequired[bytes]; d: float

GrandChild.__mro__        -> (GrandChild, dict, object)
GrandChild.__bases__      -> (<class 'dict'>,)
GrandChild.__orig_bases__ -> (<class 'Child'>,)
```

`Base` в MRO нет вообще. Наследование здесь — не механизм поиска атрибутов (как в [Урок #3: MRO, C3-линеаризация и super() — основа \_inherit в Odoo](/directions/backend/lessons/mro-c3-linearization-super/)), а **способ собрать набор ключей**. Поэтому и `isinstance` бессмыслен: экземпляр — обычный `dict`, у него нет никакой связи с `Movie`.

### Как считаются ключи

Это ядро механизма (3.14, сокращено):

```py
for base in bases:                       # сначала — ключи родителей
    base_required = base.__dict__.get('__required_keys__', set())
    required_keys |= base_required
    optional_keys -= base_required
    base_optional = base.__dict__.get('__optional_keys__', set())
    required_keys -= base_optional
    optional_keys |= base_optional
    readonly_keys.update(base.__dict__.get('__readonly_keys__', ()))
    mutable_keys.update(base.__dict__.get('__mutable_keys__', ()))

for key, tp in own_annotations.items():  # потом — свои аннотации
    qualifiers = set(_get_typeddict_qualifiers(tp))
    if Required in qualifiers:      is_required = True
    elif NotRequired in qualifiers: is_required = False
    else:                           is_required = total   # total — только для своих ключей!
    ...
    if ReadOnly in qualifiers:
        if key in mutable_keys:
            raise TypeError(f"Cannot override mutable key {key!r} with read-only key")
        readonly_keys.add(key)
    else:
        mutable_keys.add(key)
        readonly_keys.discard(key)
```

Три вывода, которые легко проверить:

- **`total` действует только на ключи, объявленные в этом классе.** Поэтому у `GrandChild` (по умолчанию `total=True`): `a` обязательный (из `Base`), `b` необязательный (из `Child`, `total=False`), `c` необязательный (`NotRequired`), `d` обязательный. Прогон: `GrandChild req/opt ['a', 'd'] ['b', 'c']`.
- **Квалификатор сильнее `total`**: в `class Draft(TypedDict, total=False)` поле `title: Required[str]` обязательное.
- **Рантайм почти ничего не запрещает при переопределении**: `class C(B): a: NotRequired[int]` (был обязательным) и `class D(B): a: str` (был `int`) создаются без ошибок. Единственная проверка — превращение изменяемого ключа в `ReadOnly`. При множественном наследовании с конфликтом `class XY(X, Y)` (`v: int` и `v: str`) в аннотациях молча побеждает последняя база: `{'v': <class 'str'>}`.

Чекеры строже. Для этих же примеров (`tc/inherit.py`):

```text
C:  mypy    Field "a" is required in base class "B"
    pyright TypedDict item "a" cannot be redefined as NotRequired
D:  mypy    Definition of field "a" incompatible with base class "B"
    pyright Variable is mutable so its type is invariant ... "str" is not the same as base type "int"
XY: mypy    Incompatible definitions of field "v" in base classes "Y" and "X"
    pyright Base classes for class "XY" define variable "v" in incompatible way
```

Обрати внимание на формулировку pyright: «variable is mutable so its type is invariant» — это ровно правило из #32, применённое к ключу словаря.

### Аннотации и `get_type_hints`

`Movie.__annotations__` хранит квалификаторы как есть: `{'title': str, 'year': NotRequired[int]}`. `typing.get_type_hints(Movie)` их **срезает** (`{'title': str, 'year': int}`), а `get_type_hints(Movie, include_extras=True)` оставляет. Так библиотеки сериализации и узнают про `NotRequired`. В 3.14 аннотации ленивые (PEP 649): вместо `__annotations__` в `__dict__` класса лежат `__annotate_func__` и `__annotations_cache__`, а `_TypedDictMeta` собирает собственную функцию `__annotate__`, которая объединяет аннотации баз и свои (подробно — в уроке про PEP 649 в этом модуле).

### Что ещё не проверяется в рантайме

- Метод в теле `TypedDict` (`def f(self)`) рантайм пропускает: `f` остаётся атрибутом класса, но у экземпляра (обычного `dict`) его нет. mypy: `Invalid statement in TypedDict definition`, pyright: `TypedDict classes can contain only type annotations`. Значения по умолчанию (`x: int = 0`) чекеры тоже запрещают.
- `ReadOnly` в рантайме — только метка: `r["id"] = 2` проходит, ключ просто попадает в `__readonly_keys__`.
- `typing.is_typeddict(Movie)` — правильный способ узнать, что класс — TypedDict (`isinstance` не годится).

## 3. `total`, `Required`, `NotRequired`

До PEP 655 (Python 3.11) единственным инструментом был `total=False` для **всего класса**, и чтобы смешать обязательные и необязательные ключи, приходилось строить иерархию из двух классов. Теперь:

```py
class Draft(TypedDict, total=False):
    title: Required[str]   # обязательный, несмотря на total=False
    rating: float          # необязательный
```

Что разрешают чекеры с необязательным ключом (`tc/basic.py`):

```text
m1: Movie = {"title": "Alien"}
y = m1["year"]          mypy: ошибки нет
                        pyright: "year" is not a required key in "Movie", so access may result
                                 in runtime exception (reportTypedDictNotRequiredAccess)
m1.get("year")          int | None — оба
if "year" in m1:
    m1["year"]          int — оба (сужение по `in`)
del m1["title"]         mypy: Key "title" of TypedDict "Movie" cannot be deleted
                        pyright: "title" is a required key and cannot be deleted
del m1["year"]          OK
m1[k]  (k: str)         mypy: TypedDict key must be a string literal
```

Первая строка — важное различие чекеров: **mypy по умолчанию не ругается на `m["year"]` для необязательного ключа**, pyright ругается. Если у тебя в CI mypy, `KeyError` на `NotRequired`-ключе он не поймает.

Ещё одна тонкость: ключ должен быть **литералом**. `m[k]` с `k: str` — ошибка, потому что чекер не знает, какой тип вернуть. Если ключ приходит переменной, тип нужно сузить до `Literal["title", "year"]`.

### Функциональный синтаксис

Нужен, когда ключи — не идентификаторы Python:

```py
F = TypedDict("F", {"class": str, "from-date": int}, total=False)
```

История изменений (проверено): keyword-синтаксис `TypedDict("X", a=int)` в 3.12 работает с `DeprecationWarning ... deprecated in Python 3.11, will be removed in Python 3.13`, а в 3.13/3.14 — `TypeError: TypedDict() got an unexpected keyword argument 'a'`. Вызов без полей `TypedDict("E")` в 3.13/3.14 даёт `DeprecationWarning ... will be disallowed in Python 3.15`, а в 3.15.2 — уже `TypeError: missing 1 required positional argument: 'fields'`.

## 4. Структурная совместимость: открытый мир

`TypedDict` — **структурный** тип, как `Protocol` из [Урок #31: Protocol против ABC — структурная и номинальная типизация, ABCMeta изнутри и runtime\_checkable](/directions/backend/lessons/protocol-vs-abc/): важна форма, а не имя класса. И он **открытый**: значение типа `Point2D` может содержать ключи, которых в `Point2D` нет. Typing spec формулирует это так: открытый `TypedDict` считается имеющим «read-only extra items of type object» — невидимые лишние ключи с неизвестными значениями.

Проверка (`tc/compat.py`; `Point3D` = `x, y, z: int`):

```py
p2: Point2D = p3                 # 1  OK: лишний z допустим
pf: PointF = p3                  # 2  x: int vs x: float
po: PointOpt = p3                # 3  y обязателен в Point3D, NotRequired в PointOpt
p2b: Point2D = po                # 4  обратное
d_any: dict[str, Any] = p3       # 5
d_obj: dict[str, object] = p3    # 6
m_obj: Mapping[str, object] = p3 # 7
m_int: Mapping[str, int] = p3    # 8
p: Point2D = raw                 # 9  raw: dict[str, Any]
take({"x": 1, "y": 2, "z": 3})   # 10 литерал с лишним ключом
```

```text
1  OK                        (оба чекера)
2  pyright: "x" is an incompatible type: "int" is not assignable to "float"
3  pyright: "y" is not required in "PointOpt"
4  pyright: "y" is required in "Point2D"
5  "Point3D" is not assignable to "dict[str, Any]"
6  "Point3D" is not assignable to "dict[str, object]"
7  OK                        (оба)
8  Type parameter "_VT_co@Mapping" is covariant, but "object" is not a subtype of "int"
9  "dict[str, Any]" is not assignable to "Point2D"
10 mypy: Extra key "z" for TypedDict "Point2D"
```

mypy выдаёт на те же строки ошибки `[assignment]`/`[arg-type]`. Разберём каждую.

**2 — инвариантность изменяемого ключа.** Ключ `x` можно и читать, и писать. Если бы `Point3D` (с `x: int`) подходил как `PointF` (`x: float`), функция, принявшая `PointF`, записала бы `p["x"] = 0.5` в словарь, который у вызывающего числится как `Point3D` с `int`. Это пример с `list` из #32, только для ключа: **изменяемый ключ инвариантен**.

**3 и 4 — обязательность тоже должна совпадать.** 4 очевиден: `po` может не иметь `y`, а `Point2D` обещает, что `y` есть. 3 менее очевиден: почему нельзя «обязательный» отдать как «необязательный»? Потому что у `PointOpt` разрешено `del p["y"]`. Функция `wipe(p: PointOpt)` удаляет `y`, и `Point3D` у вызывающего перестаёт быть `Point3D`. Мутирующая операция снова делает отношение инвариантным.

**5, 6 — почему `TypedDict` нельзя передать как `dict[str, Any]`.** Самая частая боль на практике. Спецификация объясняет: `dict` разрешает разрушающие операции (`clear()`, `popitem()`) и запись **произвольных** ключей. Если бы `Point3D` был подтипом `dict[str, Any]`, функция могла бы сделать `d.clear()` или `d["x"] = "строка"`, и типизированный словарь у вызывающего оказался бы сломан. Заметь: даже `Any` в значении не спасает — проблема не в типе значений, а в **наборе разрешённых операций**. (В #32 `Any` прятал инвариантность `list[dict[str, Any]]`, но здесь несовместимы сами типы `Point3D` и `dict`.)

**7, 8 — `Mapping` работает, но только с `object`.** `Mapping` только читает, поэтому мутации не страшны. Но из-за открытого мира в словаре могут быть невидимые ключи любого типа, поэтому все значения гарантированно имеют только тип `object`. Отсюда правило spec: **любой `TypedDict` подходит как `Mapping[str, object]`**, а `Mapping[str, int]` — только закрытый (раздел 8).

**9 — обратное направление тоже запрещено.** `dict[str, Any]` ничего не обещает про ключи, а ещё может быть экземпляром подкласса `dict` с переопределёнными методами. Из «просто словаря» `TypedDict` получают только через литерал, `cast` или валидацию.

**10 — литерал строже переменной.** Литерал с лишним ключом — ошибка (скорее всего опечатка), а та же форма через переменную `p3` — OK (строка 1). Это не противоречие: при создании литерала чекер видит **все** ключи и ловит ошибку; переменная же — структурный подтип.

Короткая формула: **`TypedDict` → `Mapping[str, object]` можно; `TypedDict` ↔ `dict[...]` нельзя ни в одну сторону.** Если функция только читает словарь, аннотируй её параметр `Mapping[str, Any]` — тогда в неё можно передать и `TypedDict`, и обычный `dict`.

## 5. `ReadOnly` (PEP 705) и вариантность

`ReadOnly` (в `typing` с 3.13; для 3.12 — `typing_extensions`) запрещает чекеру запись и удаление ключа. Проверка (`tc/readonly.py`):

```py
class Rec(TypedDict):
    id: ReadOnly[int]
    name: str

r["id"] = 2               # mypy: ReadOnly TypedDict key "id" TypedDict is mutated
                          # pyright: "id" is a read-only key in "Rec"
del r["id"]               # оба: ошибка
r.update({"name": "c"})   # OK
r.update({"id": 5})       # оба: ошибка (у pyright: update принимает Partial[Rec], где id: Never)
```

А теперь главное — связь с #32. Если ключ нельзя писать, он стоит **только в выходной позиции**, а значит может быть **ковариантным**:

```py
class Owner(TypedDict):
    pet: ReadOnly[Animal]
class MutOwner(TypedDict):
    pet: Animal
class CatOwner(TypedDict):
    pet: Cat

o: Owner = co      # OK: ReadOnly-ключ ковариантен
mo: MutOwner = co  # ошибка: "pet" is an incompatible type: "Cat" is not assignable to "Animal"
```

Ровно как `Sequence[Cat]` → `Sequence[Animal]` можно, а `list[Cat]` → `list[Animal]` нельзя. `ReadOnly` — это `Sequence` для отдельного ключа. Тем же способом ослабляется и обязательность: `ReadOnly[NotRequired[str]]` принимает словарь, где ключ обязательный (`mn: MaybeName = hn` — OK), потому что удалить ключ через read-only тип всё равно нельзя.

Правила наследования вытекают из того же:

```text
class Narrow(Base):  pet: Cat               # Base: pet: ReadOnly[Animal] -> OK, сужение ковариантного
class Narrow2(MutBase): pet: Cat            # MutBase: pet: Animal -> ошибка в обоих чекерах
class ToRO(MutBase): pet: ReadOnly[Animal]  # изменяемый -> read-only:
                                            #   pyright: TypedDict item "pet" cannot be redefined as ReadOnly
                                            #   mypy 2.4.1: ошибки нет
                                            #   CPython 3.13/3.14: TypeError: Cannot override mutable key 'pet' with read-only key
class RC(RB): a: Required[int]              # RB: a: ReadOnly[NotRequired[int]] -> OK в обоих
```

Почему `ToRO` запрещён? Подкласс `TypedDict` должен быть подтипом родителя. Родитель разрешает `p["pet"] = Animal()`, а `ToRO` — нет: подтип умеет **меньше**, чем родитель, это нарушение LSP. Здесь рантайм CPython строже mypy — редкий случай.

### Тонкость: «отсутствующий» ключ и открытый мир

Это хороший вопрос для собеседования. Есть `Src` с одним ключом `id: int`. Можно ли передать его туда, где ждут дополнительно необязательный `note`? (`tc/missing.py`)

```text
T1: note: NotRequired[str]             -> оба: ошибка ("note" is missing from "Src")
T2: note: ReadOnly[NotRequired[str]]   -> оба: ошибка (pyright: "object" is not assignable to "str")
T3: note: ReadOnly[NotRequired[object]]-> pyright: OK;  mypy 2.4.1: ошибка
```

Почему даже T2 нельзя? В `Src` нет ключа `note` в типе, но из-за открытого мира он может быть в объекте — с любым значением, например `int` (`Src` мог быть получен из более широкого `TypedDict`). Значит, через T2 можно прочитать `note` и получить не `str`. Безопасен только T3: прочитаешь `object`, и это правда. pyright реализует это правило spec полностью, mypy 2.4.1 — нет (он строже, чем нужно). Я наткнулся на это, когда писал эталон практического задания: добавил в «снимок» `note: NotRequired[str]`, и передача словаря без `note` сломалась.

## 6. Generic `TypedDict` и `Unpack` для `**kwargs`

С 3.11 `TypedDict` может быть generic; в 3.12+ — в синтаксисе PEP 695 ([Урок #30: дженерики PEP 695 — class Box\[T\], def f\[T\] и оператор type против TypeVar и Generic](/directions/backend/lessons/generics-pep-695/)):

```py
class Page[T](TypedDict):
    items: list[T]
    total: int

p: Page[int] = {"items": [1, 2], "total": 2}
q: Page[str] = {"items": [1], "total": 1}   # mypy: List item 0 has incompatible type "int"; expected "str"
```

В рантайме это работает на 3.12–3.14 (`G.__parameters__ == (T,)`): `_TypedDictMeta` добавляет `Generic` в базы, если он есть у родителей. Параметр `T` здесь pyright показывает как **инвариантный** (`Type parameter "T@Page" is invariant`), потому что `items` — изменяемый ключ.

**PEP 692 (Python 3.12): `**kwargs: Unpack[TD]`.** Раньше `**kwargs: int` означало «каждый именованный аргумент — `int`». Если аргументы разнотипные, приходилось писать `**kwargs: Any`. Теперь:

```py
class Opts(TypedDict):
    timeout: float
    retries: NotRequired[int]

def fetch(url: str, **kwargs: Unpack[Opts]) -> None:
    reveal_type(kwargs)          # pyright: Opts; mypy: TypedDict(Opts, {'timeout': float, 'retries'?: int})

fetch("u", timeout=1.0, retries=3)    # OK
fetch("u")                            # mypy: Missing named argument "timeout"; pyright: Argument missing for parameter "timeout"
fetch("u", timeout=1.0, verbose=True) # mypy: Unexpected keyword argument "verbose"; pyright: No parameter named "verbose"
fetch("u", **o)                       # OK, o: Opts
fetch("u", **d)                       # d: dict[str, Any] -> ни mypy, ни pyright не ругаются!
```

Последняя строка — дыра: распаковка `dict[str, Any]` проходит, потому что `Any` совместим с любым параметром. Типизированные `**kwargs` защищают только явные вызовы. Без `Unpack` (`**kwargs: Opts`) смысл совсем другой: каждый аргумент должен быть словарём `Opts` — `old("u", a={"timeout": 1.0})` проходит.

## 7. Сужение: `in` и дискриминатор

```py
def by_in(e: Movie | Book) -> None:      # Movie: name, director; Book: name, author
    if "author" in e:
        reveal_type(e)   # pyright: Book;   mypy: Movie | Book
```

Кто прав? Формально — mypy: из-за открытого мира у `Movie` тоже может быть ключ `author`, поэтому сужать по `in` небезопасно (именно этот пример приводит PEP 728 в мотивации). pyright выбирает практичность. Надёжный способ, который одинаково работает в обоих чекерах, — **дискриминатор** с `Literal`:

```py
class Created(TypedDict):
    kind: Literal["create"]
    vals: dict[str, object]
class Unlinked(TypedDict):
    kind: Literal["unlink"]
    ids: list[int]

def by_tag(ev: Created | Unlinked) -> None:
    if ev["kind"] == "create":
        reveal_type(ev)   # оба: Created
    else:
        reveal_type(ev)   # оба: Unlinked
```

## 8. `closed` и `extra_items` (PEP 728)

Проверил статус: PEP 728 — **Final** (решение 15.08.2025), Python-Version **3.15**; документация `typing` (3.15.3) пишет «Changed in version 3.15: Support for the closed and extra\_items class arguments was added». Идея: явно сказать, что лишних ключей нет (`closed=True`) или что они есть, но определённого типа (`extra_items=T`).

Рантайм:

```text
3.13 / 3.14: TypedDict("X", {...}, closed=True) -> TypeError: unexpected keyword argument 'closed'
3.15.2:      Strict.__closed__ = True, Strict.__extra_items__ = NoExtraItems
             Ctx (extra_items=Any): __closed__ = None, __extra_items__ = typing.Any
             Strict(a=1, b=2) -> {'a': 1, 'b': 2}   # проверки по-прежнему нет
```

Чекеры (`tc/closed.py`, `tc/closed2.py`):

```text
s: Strict = ab              # AB имеет лишний b: str
   pyright: Type of "b" is incompatible with type of "extra_items" in "Strict": "str" is not assignable to "Never"
   mypy:    Incompatible types in assignment            -> closed понимают оба
mi: Mapping[str, int] = s   # закрытый, все значения int
   pyright: OK
   mypy 2.4.1: ошибка                                   -> правило с Mapping не реализовано
class Extra(TypedDict, extra_items=str)
   pyright: OK
   mypy 2.4.1: Unexpected keyword argument "extra_items" for "__init_subclass__" of "TypedDict"
```

Итог на декабрь 2026: в pyright PEP 728 работает (поддержка с 1.1.386), в mypy 2.4.1 — частично (`closed` да, `extra_items` нет), в рантайме — только с 3.15. Зачем это нужно: закрытый `TypedDict` можно передать как `Mapping[str, int]`, у него точные `.values()`/`.items()`, и сужение по `in` становится честным. А `extra_items` — именно то, что нужно для контекста Odoo (следующий раздел).

## 9. Мост к Odoo 19

### Что есть в исходниках

В `odoo/orm/types.py` два псевдонима, через которые типизирован весь ORM:

```py
ContextType = Mapping[str, typing.Any]
ValuesType = dict[str, typing.Any]
```

`ValuesType` используется в `models.py` везде, где ходят «словари значений»: `write(self, vals: ValuesType)` (строка 4340), `create(self, vals_list: list[ValuesType])` (4617), `_prepare_create_values` (4775), `_add_missing_default_values` (1559), `default_get(...) -> ValuesType` (1271), `read(...) -> list[ValuesType]` (3475), `copy_data`, `new`, `update`, а также `Command.create(values: ValuesType)` в `orm/commands.py` и `model_create_multi` в `orm/decorators.py`. `Environment.context` объявлен как `frozendict` (`environments.py:55`), а `with_context(self, ctx: dict[str, typing.Any] | None = None, /, **overrides)` (`models.py:6040`) — `overrides` без аннотации.

`TypedDict` в ядре Odoo 19 встречается ровно в двух местах, и оба — служебные: `_JSOptions(TypedDict, total=False)` в `odoo/tools/babel/javascript_extractor.py:42` (`encoding`, `jsx`, `template_string`, `parse_template_string`) и `_PyOptions(TypedDict, total=False)` в `odoo/tools/babel/python_extractor.py:36`. Оба объявлены под `if TYPE_CHECKING:`, то есть в рантайме даже не создаются. `Required`/`NotRequired`/`ReadOnly`/`Unpack` в ядре нет. Одна из причин — `MIN_PY_VERSION = (3, 10)` в `odoo/release.py`: `Required`/`NotRequired` появились в `typing` только в 3.11, `ReadOnly` — в 3.13.

### Эксперимент: что было бы, если vals были `TypedDict`

Я описал `PartnerVals(TypedDict, total=False)` с полями `name`, `email: str | Literal[False]`, `parent_id: int | Literal[False]`, `website`, `company_name`, `lang` и прогнал через модель сигнатур Odoo (`tc/odoo_vals.py`):

```py
ValuesType = dict[str, Any]
def create(vals_list: list[ValuesType]) -> None: ...                 # как BaseModel.create
def create_ro(vals_list: Sequence[Mapping[str, Any]]) -> None: ...

create([pv])          # 1
create_ro([pv])       # 2
create_ro(pv_list)    # 3: pv_list: list[PartnerVals]
```

```text
1  mypy:    List item 0 has incompatible type "PartnerVals"; expected "dict[str, Any]"
   pyright: "PartnerVals" is not assignable to "dict[str, Any]"
2  OK
3  OK (Sequence ковариантна, Mapping ковариантен по значению — урок #32)
```

Это главный вывод моста: **типизированные vals нельзя передать в нынешний `create`/`write`**, потому что `ValuesType` — это `dict`, а не `Mapping` (раздел 4). Чтобы `TypedDict` «пролезал», сигнатуры ORM должны принимать `Sequence[Mapping[str, Any]]`. Но ORM **мутирует** vals (#32: `_prepare_create_values` делает `vals.pop(fname, None)` и `vals.setdefault('create_uid', ...)`), так что `Mapping` в сигнатуре был бы враньём — пришлось бы сначала копировать словарь.

Теперь код в стиле `res.partner.create` (`addons/base/models/res_partner.py:935–942`, там `vals['website'] = self._clean_website(vals['website'])` и `vals['company_name'] = False`):

```py
def partner_create(vals_list: list[PartnerVals]) -> None:
    for vals in vals_list:
        if vals.get("website"):
            vals["website"] = vals["website"].strip()
        if vals.get("parent_id"):
            vals["company_name"] = False
            vals["company_nmae"] = False      # опечатка
        vals["email"] = 42                    # не тот тип
```

```text
vals["website"] (после if vals.get(...))
        mypy: OK;  pyright: "website" is not a required key ... (reportTypedDictNotRequiredAccess)
company_nmae   mypy: TypedDict "PartnerVals" has no key "company_nmae"  + note: Did you mean "company_name"?
               pyright: "company_nmae" is not a defined key in "PartnerVals"
email = 42     оба: "Literal[42]" is not assignable to "str | Literal[False]"
```

Плюс очевиден: опечатки в именах полей и неверные типы значений — классические баги Odoo-кода, которые сейчас ловятся только тестами или в рантайме — чекер ловит сразу. Минус тоже виден: pyright не сужает `NotRequired`-ключ после `if vals.get("website")`, поэтому идиоматичный Odoo-код придётся переписать как `if website := vals.get("website"): vals["website"] = website.strip()`.

А вот как выглядит под `TypedDict` код ядра в духе `_prepare_create_values`:

```py
def prepare(vals: PartnerVals, bad_names: list[str]) -> None:
    for fname in bad_names:
        vals.pop(fname, None)               # mypy: Expected TypedDict key to be string literal; pyright: молчит
    vals.setdefault("create_uid", 1)        # оба: нет ключа "create_uid"
```

Ядро ORM работает с vals **обобщённо**: имена полей — переменные (`for fname, field in self._fields.items()`), а магические поля (`create_uid`, `write_date`) добавляются ко всем моделям. Для такого кода `dict[str, Any]` — честный тип.

### Почему per-model `TypedDict` в Odoo не получится «просто так»

1. **Набор полей модели не известен статически.** `_inherit` из любого установленного модуля добавляет поля в `res.partner`, а итоговый класс собирается в рантайме реестром ([Урок #3: MRO, C3-линеаризация и super() — основа \_inherit в Odoo](/directions/backend/lessons/mro-c3-linearization-super/)). `TypedDict` для `res.partner` зависел бы от списка установленных модулей — это задача для генератора стабов или плагина чекера (как делают django-stubs для моделей Django), а не для ручных аннотаций.
2. **Значения многолики.** В many2one можно писать id, `False` или recordset; в x2many — список команд `Command` (`CommandValue = tuple[Command, int, Literal[0] | ValuesType | Collection[int]]` в `orm/commands.py:130`). Типы значений получаются широкими юнионами.
3. **Нужен `dict`, а не `TypedDict`.** Пока `create`/`write` принимают `dict[str, Any]`, любые `TypedDict` придётся конвертировать на границе (`dict(vals)`), иначе — ошибка из эксперимента 1.

Практичный компромисс для своих модулей: `TypedDict` для **внутренних** структур (payload вебхука, результат парсинга импорта, параметры сервисного метода через `**kwargs: Unpack[...]`) и явная граница `to_values(vals) -> dict[str, Any]` перед вызовом ORM. `model_create_multi` при этом не мешает: он проверяет `isinstance(vals_list, Mapping)` — а `TypedDict` в рантайме и есть `dict` (но `isinstance(vals, PartnerVals)` написать нельзя — `TypeError`).

### Context: открытый словарь по определению

Context — идеальный пример открытого мира: есть «известные» ключи (по исходникам ядра чаще всего читаются `lang`, `active_id`, `active_test`, `tz`, `company_id`, `active_ids`, `active_model`), но любой модуль добавляет свои, а `default_<поле>` вообще генерируются по именам полей. Эксперимент:

```py
class KnownContext(TypedDict, total=False):
    lang: str
    tz: str
    active_test: bool
    allowed_company_ids: list[int]

def with_context(ctx: dict[str, Any] | None = None, /, **overrides: Unpack[KnownContext]) -> None: ...

with_context(lang="fr_FR", active_test=False)   # OK
with_context(active_test="no")                  # оба: "str" / "Literal['no']" не bool
with_context(default_name="Azure")              # оба: Unexpected keyword argument / No parameter named "default_name"
```

Обычный `TypedDict` с `Unpack` ломает главный сценарий — `default_*`. Решение из PEP 728:

```py
class Context(TypedDict, total=False, extra_items=Any):
    lang: str
    active_test: bool

with_context(lang="fr_FR", default_name="Azure")   # pyright: OK;  mypy 2.4.1: Unexpected keyword argument "default_name"
with_context(active_test="no")                      # оба: ошибка
```

То есть «известные ключи проверены, остальные — любые» сегодня работает в pyright, и в рантайме — только с 3.15. Для Odoo с `MIN_PY_VERSION = (3, 10)` это далёкое будущее, но для своего кода под pyright — уже реальность.

И последний штрих: `env.context` — это `frozendict`, его нельзя менять. Типом-«видом» для такого контекста был бы `TypedDict` с `ReadOnly`-ключами:

```py
class ContextView(TypedDict, total=False):
    lang: ReadOnly[str]
    allowed_company_ids: ReadOnly[Sequence[int]]

def read_ctx(c: ContextView) -> None:
    c["lang"] = "en_US"        # оба: ошибка, ключ read-only
read_ctx(kc)                   # kc: KnownContext с allowed_company_ids: list[int] -> OK
```

Последняя строка — ковариантность `ReadOnly` из раздела 5 в деле: изменяемый `list[int]` подходит под read-only `Sequence[int]`.

## Шпаргалка

| Что | Правило | Почему |
| --- | --- | --- |
| Рантайм | экземпляр — обычный `dict`, `Movie(...)` = `dict(...)` | `_TypedDictMeta.__call__ = dict` |
| MRO | `(Movie, dict, object)`, родители только в `__orig_bases__` | `_TypedDictMeta` подменяет базы |
| `isinstance` / `issubclass` | `TypeError` | `__instancecheck__` = `__subclasscheck__` бросает ошибку |
| `total` | действует только на ключи этого класса | `is_required = total` для своих аннотаций |
| `Required` / `NotRequired` | сильнее `total` | PEP 655, 3.11 |
| изменяемый ключ | инвариантен по типу и обязательности | запись и `del` |
| `ReadOnly` ключ | ковариантен; можно сузить в наследнике | только чтение, PEP 705, 3.13 |
| изменяемый → `ReadOnly` в наследнике | запрещено (pyright, CPython `TypeError`) | LSP |
| `TD` → `Mapping[str, object]` | можно | открытый мир: лишние ключи = `object` |
| `TD` ↔ `dict[str, Any]` | нельзя | `clear()`, произвольные ключи; подклассы `dict` |
| `**kwargs: Unpack[TD]` | проверка явных аргументов | PEP 692, 3.12; `**dict[str, Any]` не проверяется |
| `closed` / `extra_items` | лишних ключей нет / есть типа `T` | PEP 728, рантайм 3.15; pyright да, mypy частично |
| mypy vs pyright | pyright ругается на `td["not_required"]` и сужает по `in` | `reportTypedDictNotRequiredAccess` |

## Практическое задание

Python 3.13+, venv с `mypy` и `pyright`. Odoo — только для чтения исходников.

Задача: **типизированная граница между сервисным кодом и ORM** для модели «партнёр».

1. Опиши `PartnerCreateVals(TypedDict, total=False)` с обязательным `name` (через `Required`) и необязательными `email: str | Literal[False]`, `parent_id: int | Literal[False]`, `company_name: str | Literal[False]`, `website: str`.
2. Напиши `normalize(vals: PartnerCreateVals) -> PartnerCreateVals`, которая повторяет логику `res.partner.create` (`website` → обрезать и привести к нижнему регистру; если есть `parent_id` → `company_name = False`), но **не мутирует** входной словарь. Код должен проходить и mypy, и pyright без `# type: ignore` (подсказка: раздел 9, `:=`).
3. Напиши `to_values(vals: PartnerCreateVals) -> dict[str, Any]` — явную границу с ORM — и `create_partner(**kwargs: Unpack[PartnerCreateVals]) -> dict[str, Any]`.
4. Опиши `PartnerSnapshot` с `ReadOnly`-ключами `id: int`, `name: str`, `tags: Sequence[str]` и функцию `show(s: PartnerSnapshot) -> str`. Покажи, что в неё можно передать словарь типа `MutableRow` (`id: int`, `name: str`, `tags: list[str]`), а если убрать `ReadOnly` у `tags` — нельзя. Объясни через вариантность.
5. Добавь в `PartnerSnapshot` ключ `note: NotRequired[str]` и объясни, почему `show(row)` сломался. Какой тип `note` его починит и какой чекер с этим согласится?
6. **Odoo.** Найди в `odoo/orm/models.py` три метода, которые принимают или возвращают `ValuesType`, и для каждого реши: можно ли безопасно заменить `dict[str, Any]` на `Mapping[str, Any]`? Аргумент — мутирует ли метод словарь (смотри код, не docstring).

Результат: код, вывод обоих чекеров для пунктов 4–5 и таблица по пункту 6.

## Вопросы для самопроверки

1. Что происходит в CPython, когда ты пишешь `class Movie(TypedDict): ...` и `Movie(title="x")`? Почему `isinstance(d, Movie)` бросает `TypeError` и почему родительский `TypedDict` не попадает в `__mro__`? Как считается, какие ключи обязательные, если в иерархии смешаны `total=False` и `NotRequired`?
2. Почему `TypedDict` нельзя передать в функцию с параметром `dict[str, Any]`, а в `Mapping[str, object]` можно? Почему нельзя `Mapping[str, int]`, даже если все объявленные значения — `int`? Что для этого меняет `closed=True`?
3. Как `ReadOnly` связан с вариантностью из урока #32? Приведи пример, где `ReadOnly` позволяет передать словарь, который без него не проходит, и объясни, почему наследник не может сделать изменяемый ключ read-only. Как бы ты типизировал vals в своём Odoo-модуле, учитывая, что `create` принимает `list[dict[str, Any]]`?

## Источники

- [typing — TypedDict, Required, NotRequired, ReadOnly, Unpack (docs.python.org)](https://docs.python.org/3/library/typing.html#typing.TypedDict)
- [Typing spec: Typed dictionaries (наследование, assignability, Mapping/dict, ReadOnly, closed)](https://typing.python.org/en/latest/spec/typeddict.html)
- [PEP 589 — TypedDict: Type Hints for Dictionaries with a Fixed Set of Keys](https://peps.python.org/pep-0589/)
- [PEP 655 — Marking individual TypedDict items as required or potentially-missing](https://peps.python.org/pep-0655/)
- [PEP 705 — TypedDict: Read-only items](https://peps.python.org/pep-0705/)
- [PEP 692 — Using TypedDict for more precise \*\*kwargs typing](https://peps.python.org/pep-0692/)
- [PEP 728 — TypedDict with Typed Extra Items (Final, Python 3.15)](https://peps.python.org/pep-0728/)
- [mypy: TypedDict](https://mypy.readthedocs.io/en/stable/typed_dict.html)
- [pyright: Configuration (reportTypedDictNotRequiredAccess)](https://microsoft.github.io/pyright/#/configuration)
- [CPython Lib/typing.py (\_TypedDictMeta)](https://github.com/python/cpython/blob/3.14/Lib/typing.py)
- [odoo/orm/types.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/orm/types.py)
- [odoo/orm/models.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py)
- [odoo/tools/babel/javascript\_extractor.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/tools/babel/javascript_extractor.py)
- [odoo/addons/base/models/res\_partner.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/res_partner.py)
