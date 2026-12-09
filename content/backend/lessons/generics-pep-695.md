---
title: 'Дженерики PEP 695: class Box[T], def f[T] и оператор type'
slug: generics-pep-695
direction: backend
module: typing-data-models
order: 300
level: advanced
kind: lesson
est_minutes: 25
summary: 'Зачем нужны дженерики, как было с TypeVar и Generic и как стало по PEP 695: байткод, bound и constraints, вариантность, оператор type.'
outcomes:
- TypeVar и Generic против синтаксиса PEP 695
- Что CPython делает с class Box[T]
- Bound, constraints и ленивое вычисление
- Оператор type и TypeAliasType
prerequisites: []
tags:
- python
- typing
- generics
- pep-695
applies_to:
- python-3.13
- odoo-19
sources:
- title: PEP 695 — Type Parameter Syntax
  url: https://peps.python.org/pep-0695/
- title: PEP 696 — Type Defaults for Type Parameters
  url: https://peps.python.org/pep-0696/
- title: PEP 484 — Type Hints (generics, TypeVar)
  url: https://peps.python.org/pep-0484/
- title: 'What''s New In Python 3.12: PEP 695'
  url: https://docs.python.org/3/whatsnew/3.12.html
- title: 'Python Language Reference: Type parameter lists'
  url: https://docs.python.org/3/reference/compound_stmts.html#type-params
- title: 'Python Language Reference: The type statement'
  url: https://docs.python.org/3/reference/simple_stmts.html#the-type-statement
status: published
updated: 2026-12-09
lang: ru
---

В [Урок #29: зачем аннотации — \_\_annotations\_\_ в рантайме, mypy и pyright, рантайм-валидация в pydantic и FastAPI](/directions/backend/lessons/annotations-mypy-pyright-pydantic/) ты видел в `odoo/orm/fields.py` строку `class Field(typing.Generic[T])` и `Char` как `Field[str | Literal[False]]`. Сегодня разбираем, что такое дженерик по-настоящему: что он даёт чекеру, что лежит в рантайме, и что изменил синтаксис PEP 695 из Python 3.12. На собеседованиях senior часто спрашивают «что такое ковариантность и почему `list` инвариантен» и «чем `type X = ...` отличается от обычного присваивания». После урока ты ответишь на оба вопроса с опорой на байткод. Пригодятся [Урок #19: байткод, dis и специализирующий интерпретатор](/directions/backend/lessons/bytecode-dis-specializing-interpreter/) (байткод и `dis`) и [Урок #7: практикум — мини-ORM на дескрипторах](/directions/backend/lessons/mini-orm-on-descriptors/) (мини-ORM на дескрипторах).

Окружение: CPython **3.12.16, 3.13.5 и 3.14.10**; mypy **2.4.1**, pyright **1.1.414**, pydantic **2.14.4**, ruff **0.17.6**. Odoo — ветка 19.0, коммит `c647cc9`. Весь вывод ниже взят из реальных прогонов.

## 1. Зачем вообще дженерик

Функция без типовой переменной теряет информацию:

```py
def first_any(xs: list) -> object:      # что пришло — неважно, вернули object
    return xs[0]

def first[T](xs: Sequence[T]) -> T:      # T связывает вход и выход
    return xs[0]

reveal_type(first([1, 2]))               # mypy: "int", pyright: "int"
```

`T` — это **типовая переменная**. Она говорит чекеру: «какой тип элементов пришёл, такой и уйдёт». После `first_any(...)` любой вызов метода на результате будет ошибкой (у `object` нет `.upper()`). После `first(...)` чекер знает точный тип. То же для классов: `LRU[str, int]` — это не «какой-то словарь», а кэш, у которого ключи `str` и значения `int`.

Важно помнить из урока #29: **в рантайме это ничего не проверяет**. `Box[int](1)` создаёт обычный `Box`, а `Box[int]("abc")` пройдёт без ошибки. Дженерики — это прежде всего контракт для чекера, а рантайм хранит только метаданные (`__type_params__`, `__parameters__`, `__orig_bases__`). Ими пользуются pydantic и FastAPI.

## 2. Как было: `TypeVar` + `Generic[T]` (PEP 484)

Так написан весь Odoo 19. Пример из `odoo/tools/lru.py`:

```py
K = typing.TypeVar('K')
V = typing.TypeVar('V')

class LRU(MutableMapping[K, V], typing.Generic[K, V]):
    __slots__ = ('_count', '_lock', '_ordering', '_values')

    def __init__(self, count: int, pairs: Iterable[tuple[K, V]] = ()):
        ...
```

Что здесь неудобно:

1. **`K` и `V` — глобальные переменные модуля.** Одна и та же `T` используется в десятке несвязанных функций и классов модуля (`odoo/tools/misc.py` объявляет `K`, `T` и `P` на весь файл длиной больше 2000 строк). Чекер различает их по месту использования, но человеку читать тяжело.
2. **Имя повторяется дважды**: `T = TypeVar("T")` — строка обязана совпадать с именем переменной.
3. **Вариантность объявляется руками**: `TypeVar("T_co", covariant=True)`. Ошибся — чекер выдаст ошибку, но не подскажет правильный вариант.
4. **`Generic[K, V]` в `LRU` избыточен**: `MutableMapping[K, V]` уже параметризован теми же переменными, и `Generic` нужен, только чтобы явно задать порядок параметров. Odoo пишет его везде для явности.

Замечание по Odoo: в `odoo/tools/date_utils.py` есть `D = typing.TypeVar('D', date, datetime)` **внутри `if typing.TYPE_CHECKING:`**, и при этом `def start_of(value: D, ...) -> D`. В рантайме имени `D` нет. Это работает только потому, что файл начинается с `from __future__ import annotations` (аннотации — строки, их никто не вычисляет). Вызов `typing.get_type_hints(start_of)` упадёт с `NameError` — ровно та ловушка из урока #29.

## 3. Как стало: PEP 695 (Python 3.12+)

```py
class LRU[K, V](MutableMapping[K, V]):
    ...

def first[T](xs: Sequence[T]) -> T:
    return xs[0]

type Pair[K, V] = tuple[K, V]
```

Три новые конструкции: **список типовых параметров** в квадратных скобках после имени класса или функции и **оператор `type`** для псевдонимов. Реальный вывод на 3.14.10:

```text
Box.__type_params__ (T,) <class 'typing.TypeVar'>
Box.__mro__ (<class '__main__.Box'>, <class 'typing.Generic'>, <class 'object'>)
Box.__orig_bases__ (typing.Generic[T],)
first.__type_params__ (T,)
Box[int] __main__.Box[int] <class 'typing._GenericAlias'>
Pair Pair <class 'typing.TypeAliasType'> (K, V) tuple[K, V]
Box[int](1).item 1 <class '__main__.Box'>
```

Что видно:

- `T` — это **тот же объект `typing.TypeVar`**, что и раньше. Новый синтаксис не вводит новой модели типов, только новый способ её создать.
- **`Generic` попал в базы сам**: `__orig_bases__ == (Generic[T],)`, а в `__mro__` есть `typing.Generic`. Писать его руками не нужно. Более того, запрещено:

```text
class Bad[T](Generic[U]): pass   ->  TypeError: Cannot inherit from Generic[...] multiple times.
class Bad2[T](list[U]): pass     ->  TypeError: Some type variables (~U) are not listed in Generic[T]
```

- `Box[int]` — это `typing._GenericAlias`, а экземпляр `Box[int](1)` — обычный `Box`. В рантайме параметр «стирается» (как в Java, type erasure).
- Цена та же: `Box[int]` стоит около 400 нс и для старого, и для нового способа (3.14: 406.8 против 406.8 нс; 3.12: 420.8 против 376.6 нс), создание экземпляра около 35 нс. Совет из практики: не пиши `Box[int](...)` в горячем цикле, создавай алиас один раз.

## 4. Что CPython делает с `class Box[T]`: байткод

Это главная часть урока: механизм не очевиден. Дизассемблируем на 3.13.5:

```py
src = '''
class Box[T]:
    pass
type Alias[T: int] = list[T]
'''
dis.dis(compile(src, "<s>", "exec"))
```

```text
  2           LOAD_CONST               0 (<code object <generic parameters of Box> ...>)
              MAKE_FUNCTION
              PUSH_NULL
              CALL                     0
              STORE_NAME               0 (Box)

Disassembly of <code object <generic parameters of Box> ...>:
  --           MAKE_CELL                2 (.type_params)
   2           RESUME                   0
               LOAD_CONST               0 ('T')
               CALL_INTRINSIC_1         7 (INTRINSIC_TYPEVAR)
               COPY                     1
               STORE_FAST               0 (T)
               BUILD_TUPLE              1
               STORE_DEREF              2 (.type_params)
               LOAD_BUILD_CLASS
               PUSH_NULL
               LOAD_FAST                2 (.type_params)
               BUILD_TUPLE              1
               LOAD_CONST               1 (<code object Box ...>)
               MAKE_FUNCTION
               SET_FUNCTION_ATTRIBUTE   8 (closure)
               LOAD_CONST               2 ('Box')
               LOAD_DEREF               2 (.type_params)
               CALL_INTRINSIC_1        10 (INTRINSIC_SUBSCRIPT_GENERIC)
               STORE_FAST_LOAD_FAST    17 (.generic_base, .generic_base)
               CALL                     3
               RETURN_VALUE

Disassembly of <code object Box ...>:
               ...
               LOAD_LOCALS
               LOAD_FROM_DICT_OR_DEREF  0 (.type_params)
               STORE_NAME               4 (__type_params__)
```

Читаем по шагам:

1. Компилятор создаёт **скрытую функцию** `<generic parameters of Box>` и тут же вызывает её (`MAKE_FUNCTION` → `CALL 0`). Результат вызова — готовый класс, он попадает в `STORE_NAME Box`. Это и есть «annotation scope» из PEP 695: отдельная область видимости, как у функции.
2. Внутри `CALL_INTRINSIC_1 INTRINSIC_TYPEVAR` создаёт `TypeVar('T')` и кладёт в **локальную переменную** `T` этой скрытой функции. Поэтому `T` **не попадает в глобальное пространство модуля**: проверка `"T" in globals()` после `def f[T]` дала `False`.
3. Кортеж параметров кладётся в ячейку `.type_params` (cell, как у замыканий из [Урок #21: области видимости LEGB, замыкания и позднее связывание](/directions/backend/lessons/scopes-legb-closures-late-binding/)). Тело класса получает её через `closure` и записывает в `__type_params__` (`LOAD_FROM_DICT_OR_DEREF` → `STORE_NAME`).
4. `INTRINSIC_SUBSCRIPT_GENERIC` вычисляет `Generic[T]` и передаёт как **неявную базу** в `__build_class__` (`LOAD_BUILD_CLASS ... CALL 3`: функция тела, имя, база). Вот откуда `Generic` в `__mro__`.
5. Методы внутри класса видят `T`, потому что тело класса — вложенная функция скрытой функции, и `T` доступна как свободная переменная.

На 3.12 картина та же (те же интринсики), только `MAKE_FUNCTION` ещё принимал флаги аргументом, а не через `SET_FUNCTION_ATTRIBUTE`.

## 5. Bound, constraints и ленивое вычисление

```py
class C[T: Later]: ...                         # bound: T — Later или подтип
def longest[S: (str, bytes)](a: S, b: S) -> S:  # constraints: ровно str ИЛИ bytes
    return a if len(a) >= len(b) else b
```

- **Bound** (`T: Later`) — верхняя граница: подходит `Later` и любой его подкласс. Аналог старого `TypeVar("T", bound=Later)`. В Odoo: `M = typing.TypeVar("M", bound=BaseModel)` в `fields.py` и `environments.py`.
- **Constraints** (`S: (str, bytes)`) — тип обязан быть **ровно одним** из перечисленных, и оба аргумента должны совпадать. Аналог `TypeVar('D', date, datetime)` из `date_utils.py`.

Проверим чекерами вызов `longest("a", b"b")`:

```text
mypy:    error: Value of type variable "S" of "longest" cannot be "Sequence[object]"  [type-var]
pyright: error: Argument of type "Literal[b"b"]" cannot be assigned to parameter "b" of type "S@longest"
           "Literal[b"b"]" is not assignable to "str" (reportArgumentType)
```

Вторая важная деталь — **ленивость**. В байткоде для `type Alias[T: int]` видно отдельный code object `T`, который делает `LOAD_GLOBAL int` и `RETURN_VALUE`. Граница — это функция, её вызовут только при обращении к `__bound__`:

```py
class C[T: Later]:       # Later ещё не определён — и это не ошибка
    pass
TP = C.__type_params__[0]
class Later: pass
print(TP.__bound__)      # <class '__main__.Later'>
```

Старый `TypeVar("T", bound=Later)` упал бы с `NameError` (обходили кавычками: `bound="Later"`).

Ещё одно правило области видимости: annotation scope **видит имена из тела класса**, хотя обычная функция внутри класса их не видит (вспомни LEGB из #21):

```py
class Outer:
    X = int
    type In = list[X]
print(Outer.In.__value__)   # list[int]
```

## 6. Вариантность: теперь её выводит чекер

Это классический вопрос на собеседовании. Пусть `Cat` — подкласс `Animal`. Вопрос: является ли `Box[Cat]` подтипом `Box[Animal]`?

- **Ковариантность**: да, `Box[Cat]` можно передать туда, где ждут `Box[Animal]`. Безопасно, если из контейнера только **читают** (`Sequence`, `frozenset`, `tuple`).
- **Контравариантность**: наоборот, `Handler[Animal]` подходит туда, где ждут `Handler[Cat]`. Так ведут себя типы, которые только **принимают** значения: аргументы `Callable`.
- **Инвариантность**: ни то, ни другое. Так нужно, если контейнер и читают, и пишут. Поэтому `list` инвариантен: если бы `list[Cat]` был `list[Animal]`, функция могла бы добавить туда `Dog`, и у вызывающего в «списке кошек» появилась бы собака.

Раньше вариантность объявляли руками (`T_co = TypeVar("T_co", covariant=True)`). У параметров PEP 695 стоит `__infer_variance__ = True` (проверено: `infer_variance True cov False`): чекер **выводит** вариантность по тому, как `T` используется в классе.

```py
class Reader[T]:
    def __init__(self, v: T) -> None:
        self._v = v
    def get(self) -> T:           # T только «на выходе»
        return self._v

class Cell[T]:
    def __init__(self, v: T) -> None:
        self.v = v                # публичный изменяемый атрибут: T и читают, и пишут

def feed(r: Reader[Animal]) -> None: ...
def put(c: Cell[Animal]) -> None: ...

feed(Reader(Cat()))               # ok: Reader выведен ковариантным
rc: Cell[Cat] = Cell(Cat())
put(rc)                           # ошибка: Cell инвариантен
```

```text
mypy:    error: Argument 1 to "put" has incompatible type "Cell[Cat]"; expected "Cell[Animal]"  [arg-type]
pyright: error: Argument of type "Cell[Cat]" cannot be assigned to parameter "c" of type "Cell[Animal]"
           Type parameter "T@Cell" is invariant, but "Cat" is not the same as "Animal"
```

Тонкость, проверенная обоими чекерами: с атрибутом `self._v` класс `Reader` выведен ковариантным, а если переименовать его в публичный `self.v`, тот же `Reader` становится **инвариантным** (pyright: `Type parameter "T@Reader" is invariant`). Публичный атрибут можно перезаписать снаружи, значит `T` уже не только «на выходе». Как именно алгоритм вывода из typing spec обходится с атрибутами с подчёркиванием, найди в спецификации сам: это часть задания 3. Подробно вариантность разберём в уроке 4 этого модуля, сегодня важен механизм вывода.

Ещё из PEP 695: `def deco[**P, R](f)` создаёт `ParamSpec`, `class Arr[*Ts]` — `TypeVarTuple` (проверено: `['ParamSpec', 'TypeVar', 'TypeVarTuple']`). `ParamSpec` понадобится для типизации декораторов в уроке 6.

С **3.13** (PEP 696) у параметра может быть значение по умолчанию: `class Resp[T = dict]`. На 3.12 это `SyntaxError: invalid syntax`, на 3.13 — `__default__ == dict`, `has_default() == True`.

## 7. Оператор `type` и `TypeAliasType`

Раньше псевдоним типа был обычной переменной: `Domain: TypeAlias = list[tuple[str, str, object]]` (или просто `DomainType = Domain | list[...]`, как в `odoo/orm/types.py`). Теперь есть оператор:

```py
type Pair[K, V] = tuple[K, V]
type Json = dict[str, Json] | list[Json] | str | int | float | bool | None
```

Чем `type` отличается от присваивания:

1. **Значение вычисляется лениво**. В байткоде `INTRINSIC_TYPEALIAS` получает имя, параметры и **функцию**, которая вернёт значение. Отсюда:

```py
type A = Undefined1 | int
print("defined ok")           # печатается: ошибки нет
A.__value__                   # NameError: name 'Undefined1' is not defined
class Undefined1: pass
A.__value__                   # __main__.Undefined1 | int
```

2. **Рекурсия без кавычек.** `Json` ссылается сам на себя, потому что к моменту вычисления `__value__` имя уже существует. Раньше писали `Json = dict[str, "Json"] | ...`.
3. **Это не тот же объект, что значение.** `Pair` — это `typing.TypeAliasType`, а не `tuple[K, V]`. Поэтому:

```text
isinstance(1, Pair)  ->  TypeError: isinstance() arg 2 must be a type, a tuple of types, or a union
IntList([1])         ->  TypeError: 'typing.TypeAliasType' object is not callable
```

Со старым `Domain: TypeAlias = list[...]` вызов `Domain()` возвращал пустой список. Поэтому ruff помечает автозамену `TypeAlias` → `type` как **unsafe**: она меняет рантайм-поведение.

4. **Рантайм-библиотеки поддерживают `TypeAliasType`.** Проверка на pydantic 2.14.4:

```py
ta = TypeAdapter(Json)
ta.validate_python({"a": [1, {"b": None}]})   # {'a': [1, {'b': None}]}

class Page[T](BaseModel):
    items: list[T]
    total: int
Page[int](items=["1", 2], total=2)            # items=[1, 2] total=2
Page[int](items=["x"], total=1)               # ValidationError: 1 validation error for Page[int], items.0
```

Обрати внимание: `Page[int]` в pydantic — это **настоящий новый класс** (`Page[int].__name__ == 'Page[int]'`, кэшируется: `Page[int] is Page[int]` → `True`), и он валидирует элементы как `int`. Это отличие pydantic от стирания типов в обычном Python.

## 8. Мост к Odoo 19: почему всё ещё `TypeVar`

1. **Синтаксис нельзя «импортировать».** В `odoo/release.py`: `MIN_PY_VERSION = (3, 10)`. `class LRU[K, V]` на 3.10 и 3.11 — это `SyntaxError` при компиляции модуля, и `typing_extensions` тут не поможет: он бэкпортирует объекты (`TypeAliasType`, `TypeVar` с `default=`), но не грамматику. Пока Odoo поддерживает 3.10, в ядре будет `typing.TypeVar` + `typing.Generic`. В твоих модулях это тоже правило: синтаксис PEP 695 только если все сервера клиента на 3.12+.
2. **Что есть в ядре** (grep по `odoo/`): `TypeVar(` объявлен в `sql_db.py`, `orm/fields.py`, `orm/types.py`, `orm/models.py`, `orm/decorators.py`, `orm/environments.py`, `orm/domains.py`, `tools/lru.py`, `tools/misc.py`, `tools/date_utils.py` и других. `Generic[...]` наследуют `Field`, `LRU`, `frozendict`, `OrderedSet`, `StackMap`, `ReadonlyDict`, `classproperty`. Синтаксиса `class X[T]` и оператора `type` в ядре нет ни одного.
3. **Миграция одной командой — когда будет можно.** На копии кода в стиле `lru.py`:

```text
$ ruff check --select UP --target-version py310 oldstyle.py
All checks passed!

$ ruff check --select UP --target-version py312 oldstyle.py
UP040 Type alias `Domain` uses `TypeAlias` annotation instead of the `type` keyword
UP046 Generic class `LRU` uses `Generic` subclass instead of type parameters
UP047 Generic function `first` should use type parameters
Found 3 errors.
```

После `--fix --unsafe-fixes` получилось `class LRU[K, V](MutableMapping[K, V])` и `def first[V](xs: list[V]) -> V`. В рантайме у нового `LRU` `__type_params__ == (K, V)`, а `Generic` остался в `__mro__`. Но строки `K = typing.TypeVar('K')` ruff оставил в файле: теперь это **мёртвые глобальные переменные**, которые совпадают по имени с параметрами класса. Их надо удалять руками, иначе читатель решит, что класс их использует.

4. **Где это важно на практике:** если пишешь сервис рядом с Odoo (интеграция, воркер очереди) на 3.12+, `type` и `class Repo[M: Model]` — норма. Внутри аддона под Odoo 19 оставайся на `TypeVar` и аннотации под `from __future__ import annotations`, как ядро.

## Сводка

| Что | Старый способ | PEP 695 |
| --- | --- | --- |
| Функция | `T = TypeVar("T")`; `def f(x: T) -> T` | `def f[T](x: T) -> T` |
| Класс | `class Box(Generic[T])` | `class Box[T]`, `Generic` добавляется сам |
| Bound / constraints | `TypeVar("T", bound=X)` / `TypeVar("S", str, bytes)` | `[T: X]` / `[S: (str, bytes)]`, вычисляются лениво |
| Вариантность | руками: `covariant=True` | выводит чекер (`__infer_variance__`) |
| Область видимости T | глобальная переменная модуля | скрытая функция, в `globals` не попадает |
| Псевдоним | `X: TypeAlias = ...`, вычисляется сразу | `type X = ...`, `TypeAliasType`, лениво, рекурсия без кавычек |
| Дефолт параметра | `typing_extensions.TypeVar(default=...)` | `[T = dict]` с 3.13 (PEP 696) |
| Odoo 19 | везде | нигде: `MIN_PY_VERSION = (3, 10)` |

## Практическое задание

Python 3.12+ (лучше 3.13), venv с `mypy`, `pyright`, `ruff` и `pydantic`. Без Odoo.

1. **Перепиши кэш.** Возьми реальный `odoo/tools/lru.py` из ветки 19.0 и сделай `lru695.py`: `class LRU[K, V](MutableMapping[K, V])` без глобальных `TypeVar`. Добавь метод `def get_or[D](self, key: K, default: D) -> V | D`. Проверь через `reveal_type` в mypy и pyright, что `LRU[str, int](10).get_or("a", None)` даёт `int | None`.
2. **Байткод.** Выведи `dis` для своего класса и найди `INTRINSIC_TYPEVAR`, `INTRINSIC_SUBSCRIPT_GENERIC` и `.type_params`. Покажи `LRU.__type_params__`, `LRU.__orig_bases__` и `"K" in globals()`.
3. **Вариантность.** Напиши `class Snapshot[T]` только с чтением и `class Slot[T]` с публичным изменяемым атрибутом. Докажи через mypy и pyright, какой из них ковариантен. Затем сделай атрибут `Snapshot` публичным и объясни, что поменялось в выводе.
4. **Псевдоним.** Опиши домен Odoo через `type`: `type Leaf = tuple[str, str, object]` и рекурсивный `type Domain = list[Leaf | str | Domain]`. Прогони `TypeAdapter(Domain).validate_python([("name", "=", "x"), "|", [("id", ">", 1)]])` и один неверный вход. Отдельно покажи, что `isinstance(x, Domain)` падает, и предложи, как правильно проверять домен в рантайме.

Результат: `reveal_type` из пункта 1, вывод `dis` с тремя найденными местами, результат пункта 3 (какой класс какой вариантности и почему) и `errors()` из пункта 4.

## Вопросы для самопроверки

1. Что именно делает CPython, когда выполняет `class Box[T]: ...`? Опиши скрытую функцию, `INTRINSIC_TYPEVAR`, ячейку `.type_params`, откуда в `__mro__` берётся `Generic`, почему `T` не видна в `globals()` и почему bound `[T: Later]` можно ссылать на ещё не объявленный класс. Чем `Box[int](1)` отличается от `Box(1)` в рантайме, а чем `Page[int]` в pydantic?
2. Объясни ковариантность, контравариантность и инвариантность на примере `Sequence`, `list` и `Callable`. Почему `list[Cat]` нельзя передать в функцию, которая ждёт `list[Animal]`, а `Sequence[Cat]` можно? Как чекер выводит вариантность для параметра PEP 695, и почему переименование `self._v` в `self.v` её меняет?
3. Чем `type Domain = ...` отличается от `Domain: TypeAlias = ...` и от `DomainType = Domain | list[...]` в `odoo/orm/types.py`: когда вычисляется значение, что за объект получается, что сломается у кода, который делал `isinstance` или вызывал псевдоним? Твой тимлид предлагает «прогнать ruff UP046/UP047 по нашему Odoo-аддону»: что ответишь и при каком условии согласишься?

## Источники

- [PEP 695 — Type Parameter Syntax](https://peps.python.org/pep-0695/)
- [PEP 696 — Type Defaults for Type Parameters](https://peps.python.org/pep-0696/)
- [PEP 484 — Type Hints (generics, TypeVar)](https://peps.python.org/pep-0484/)
- [What's New In Python 3.12: PEP 695](https://docs.python.org/3/whatsnew/3.12.html)
- [Python Language Reference: Type parameter lists](https://docs.python.org/3/reference/compound_stmts.html#type-params)
- [Python Language Reference: The type statement](https://docs.python.org/3/reference/simple_stmts.html#the-type-statement)
- [Python Language Reference: Annotation scopes](https://docs.python.org/3/reference/executionmodel.html#annotation-scopes)
- [typing — TypeVar, TypeAliasType, Generic](https://docs.python.org/3/library/typing.html)
- [dis — CALL\_INTRINSIC\_1 / CALL\_INTRINSIC\_2](https://docs.python.org/3/library/dis.html)
- [Typing spec: Generics (variance inference)](https://typing.python.org/en/latest/spec/generics.html)
- [mypy: Generics](https://mypy.readthedocs.io/en/stable/generics.html)
- [Pydantic: Generic models](https://docs.pydantic.dev/latest/concepts/models/#generic-models)
- [Ruff: UP046 non-pep695-generic-class](https://docs.astral.sh/ruff/rules/non-pep695-generic-class/)
- [Ruff: UP040 non-pep695-type-alias](https://docs.astral.sh/ruff/rules/non-pep695-type-alias/)
- [odoo/tools/lru.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/tools/lru.py)
- [odoo/tools/date\_utils.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/tools/date_utils.py)
- [odoo/release.py (ветка 19.0): MIN\_PY\_VERSION](https://github.com/odoo/odoo/blob/19.0/odoo/release.py)
