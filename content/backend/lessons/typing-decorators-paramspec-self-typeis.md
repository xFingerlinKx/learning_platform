---
title: 'Типизация декораторов: ParamSpec, Concatenate, Self, Literal, Final, TypeIs'
slug: typing-decorators-paramspec-self-typeis
direction: backend
module: typing-data-models
order: 340
level: advanced
kind: lesson
est_minutes: 25
summary: Как типизировать декораторы без потери сигнатуры (ParamSpec, Concatenate) и где в работе нужны Self, Literal, Final, @override и TypeIs против TypeGuard.
outcomes:
- 'Проблема: декоратор стирает сигнатуру'
- ParamSpec изнутри
- 'Concatenate: добавить, убрать, заменить первые параметры'
- Self (PEP 673, Python 3.11)
prerequisites: []
tags:
- python
- typing
- paramspec
- decorators
applies_to:
- python-3.13
- odoo-19
sources:
- title: typing — ParamSpec, Concatenate, Self, Literal, Final, final, override, TypeGuard, TypeIs (docs.python.org)
  url: https://docs.python.org/3/library/typing.html
- title: 'Typing spec: Generics — ParamSpec (компоненты, допустимые места, Concatenate)'
  url: https://typing.python.org/en/latest/spec/generics.html#paramspec
- title: 'Typing spec: Type narrowing — TypeGuard, TypeIs'
  url: https://typing.python.org/en/latest/spec/narrowing.html
- title: 'Typing spec: Type qualifiers — Final'
  url: https://typing.python.org/en/latest/spec/qualifiers.html
- title: 'Typing spec: Literal'
  url: https://typing.python.org/en/latest/spec/literal.html
- title: 'Typing spec: Class type compatibility — @override'
  url: https://typing.python.org/en/latest/spec/class-compat.html#override
- title: PEP 612 — Parameter Specification Variables
  url: https://peps.python.org/pep-0612/
- title: PEP 673 — Self Type
  url: https://peps.python.org/pep-0673/
status: published
updated: 2026-12-20
lang: ru
---

Модуль 1.5 · типизация и модели данных, урок 6: как типизировать декоратор так, чтобы он не стирал сигнатуру (`Callable[..., Any]` → `TypeVar(bound=Callable)` → `ParamSpec`, PEP 612); что такое `P.args`/`P.kwargs` в рантайме и какие правила для них проверяет чекер; `Concatenate` — добавить, убрать или заменить первые параметры, и почему только в начале; `Self` (PEP 673) против `TypeVar` с bound; `Literal` (PEP 586) и `Final` (PEP 591) — сужение, исчерпывающий `match`, `@final`; `@override` (PEP 698, 3.12) и атрибут `__override__`; `TypeIs` (PEP 742, 3.13) против `TypeGuard` (PEP 647); и как всё это выглядит в реальном коде Odoo 19 — `api.depends`, `api.model`, `model_create_multi`, `ormcache`, `tools.func.synchronized`, рекордсеты с `-> Self` · \~25 минут

В [Урок #23: декораторы с параметрами, functools.wraps, декоратор-класс и \_\_get\_\_](/directions/backend/lessons/decorators-with-params-wraps/) мы разбирали декораторы как механизм: замыкание, фабрика с параметрами, `functools.wraps`, декоратор-класс и `__get__`. Тогда мы не говорили о типах, а у каждого декоратора с типами есть проблема: `wraps` копирует `__name__`, `__doc__` и `__wrapped__`, но **тип** обёртки для чекера — это тип функции `wrapper(*args, **kwargs)`. Если ничего не сделать, mypy видит вместо `name_search(self, name: str, limit: int = 100)` функцию «принимает что угодно, возвращает `Any`», и все проверки вызовов пропадают. Сегодня — инструменты, которые это чинят (`ParamSpec`, `Concatenate`), и соседние «мелкие» конструкции, без которых не типизируется ни один ORM: `Self`, `Literal`, `Final`, `@override`, `TypeIs`/`TypeGuard`. На собеседованиях здесь спрашивают «как типизировать декоратор, сохраняющий сигнатуру», «чем `Self` лучше `TypeVar`» и «чем `TypeIs` отличается от `TypeGuard`». После урока ты ответишь через механизм и покажешь это на коде Odoo.

Окружение: CPython **3.12.16, 3.13.5, 3.14.10**; mypy **2.4.1**, pyright **1.1.414** (проверка с `--python-version 3.13`). Odoo — ветка 19.0, коммит `c647cc9` (ядро `odoo/` и `odoo/addons/base`). Весь вывод ниже — из реальных прогонов, файлы экспериментов лежат рядом с уроком.

## 1. Проблема: декоратор стирает сигнатуру

Три способа типизировать один и тот же «прозрачный» декоратор:

```py
import functools
from collections.abc import Callable
from typing import Any, ParamSpec, TypeVar

# 1) «как получится»: тип теряется
def timed_old(f: Callable[..., Any]) -> Callable[..., Any]:
    @functools.wraps(f)
    def w(*args: Any, **kwargs: Any) -> Any:
        return f(*args, **kwargs)
    return w

# 2) TypeVar с bound=Callable: тип сохраняется, но только если вернуть тот же объект
C = TypeVar("C", bound=Callable[..., Any])
def mark(f: C) -> C:
    f._marked = True  # type: ignore[attr-defined]
    return f

# 3) ParamSpec (PEP 612, Python 3.10)
P = ParamSpec("P")
R = TypeVar("R")
def timed(f: Callable[P, R]) -> Callable[P, R]:
    @functools.wraps(f)
    def w(*args: P.args, **kwargs: P.kwargs) -> R:
        return f(*args, **kwargs)
    return w

@timed_old
def a(x: int, *, y: str = "") -> float: return 1.0
@timed
def b(x: int, *, y: str = "") -> float: return 1.0
```

Что видят чекеры:

```txt
reveal_type(a)   mypy:    def (*Any, **Any) -> Any
                 pyright: (...) -> Any
reveal_type(b)   mypy:    def (x: int, *, y: str =) -> float
                 pyright: (x: int, *, y: str = "") -> float
a("oops")        оба молчат
b("oops")        mypy:    Argument 1 to "b" has incompatible type "str"; expected "int"
b(1, z=2)        mypy:    Unexpected keyword argument "z" for "b"
                 pyright: No parameter named "z"
```

Вариант 2 — это ровно то, что делает Odoo (раздел 8): «декоратор возвращает ту же функцию, только с атрибутом». Он честен, пока ты действительно возвращаешь `f`. Как только декоратор возвращает **новую** функцию (обёртку), `-> C` становится ложью: обёртка — не `C`, и оба чекера это ловят (мы увидим это на `ormcache`). Чтобы честно сказать «обёртка принимает **те же параметры**, что и `f`», нужна переменная, которая хранит не тип, а **список параметров**. Это и есть `ParamSpec`.

## 2. `ParamSpec` изнутри

### В чекере: переменная для сигнатуры

`TypeVar` связывается с одним типом. `ParamSpec` связывается с целым списком параметров — позиционных, keyword-only, со значениями по умолчанию, `*args`, `**kwargs`. `Callable[P, R]` читается так: «вызываемый объект с параметрами P, возвращающий R». При вызове `timed(b)` чекер выводит `P = (x: int, *, y: str = "")`, `R = float` и подставляет их в возвращаемый `Callable[P, R]`.

Внутри обёртки к P можно обратиться только двумя «половинками»: `P.args` (тип кортежа позиционных аргументов) и `P.kwargs` (тип словаря именованных). Typing spec жёстко ограничивает, где они допустимы, потому что по отдельности они не имеют смысла: по одному `*args` нельзя понять, какие параметры пришли по имени. Проверим нарушения:

```py
def bad1(f: Callable[P, R]) -> Callable[P, R]:
    def w(*args: P.args) -> R:                 # только половина
        return f(*args)
    return w

def bad2(f: Callable[P, R]) -> Callable[P, R]:
    def w(*args: P.args, **kwargs: P.kwargs) -> R:
        return f(1, *args, **kwargs)           # лишний аргумент
    return w

def bad3(f: Callable[P, R]) -> Callable[P, R]:
    def w(x: int, *args: P.args, **kwargs: P.kwargs) -> R:
        return f(*args, **kwargs)
    return w                                   # это Callable[Concatenate[int, P], R]

def bad4(f: Callable[P, R]) -> Callable[P, R]:
    def w(*args: P.args, x: int, **kwargs: P.kwargs) -> R:   # параметр между ними
        return f(*args, **kwargs)
    return w
```

```txt
bad1  mypy:    ParamSpec must have "*args" typed as "P.args" and "**kwargs" typed as "P.kwargs"
      pyright: "args" and "kwargs" attributes of ParamSpec must both appear within a function signature
      + обе: вызов f(*args) — «Too few arguments» / «Arguments for ParamSpec "P@bad1" are missing»
bad2  mypy:    Argument 1 has incompatible type "int"; expected "P.args"
      pyright: Expected 0 positional arguments
bad3  mypy:    Incompatible return value type (got "Callable[[int, **P], R]", expected "Callable[P, R]")
bad4  mypy:    Arguments not allowed after ParamSpec.args
      pyright: Keyword parameter "x" cannot appear in signature after ParamSpec args parameter
```

Обрати внимание на `bad2`: чекер не знает, что внутри P, поэтому **никакой** конкретный аргумент к `*args: P.args` добавить нельзя — ни в начало, ни в конец. Это не придирка: если `f = b`, вызов `b(1, ...)` сдвинул бы все аргументы. `bad3` — законная функция, просто у неё другой тип; правильный способ сказать «плюс один параметр» — `Concatenate` (раздел 3).

### В рантайме: почти ничего

```py
from typing import ParamSpec, Concatenate, Callable
P = ParamSpec("P")
type(P.args), P.args, P.args.__origin__ is P
type(P.kwargs), P.kwargs
P.args == P.args, P.args is P.args
```

```txt
ParamSpecArgs P.args True
ParamSpecKwargs P.kwargs
True False
```

`P.args` — свойство, которое каждый раз создаёт новый маленький объект `typing.ParamSpecArgs` со ссылкой `__origin__` на P (сравнение идёт по `__origin__`: `P.args == P.args` истинно, `is` — ложно, а `.args` двух разных `ParamSpec("P")` с одинаковым именем не равны). Никакой проверки аргументов CPython не делает — как и с любыми аннотациями ([Урок #29: зачем аннотации — \_\_annotations\_\_ в рантайме, mypy и pyright, рантайм-валидация в pydantic и FastAPI](/directions/backend/lessons/annotations-mypy-pyright-pydantic/)). С 3.12 `TypeVar`/`ParamSpec` реализованы на C (`Objects/typevarobject.c`) и есть синтаксис PEP 695 ([Урок #30: дженерики PEP 695 — class Box[T], def f[T] и оператор type против TypeVar и Generic](/directions/backend/lessons/generics-pep-695/)): `**P` в списке параметров создаёт именно `ParamSpec`:

```py
def deco[**Q, R](f: Callable[Q, R]) -> Callable[Q, R]: return f
deco.__type_params__                    # (Q, R)  ->  ['ParamSpec', 'TypeVar']
```

С 3.13 у `ParamSpec` появился `__default__` (PEP 696): на 3.12 атрибута нет, на 3.13/3.14 — `typing.NoDefault`. Класс тоже может быть generic по `ParamSpec`; при подстановке список типов пишется в квадратных скобках, а для единственного `ParamSpec` скобки можно опустить:

```py
class Job(Generic[P]): ...
Job[[int, str]].__args__     # ((<class 'int'>, <class 'str'>),)
Job[int, str].__args__       # ((<class 'int'>, <class 'str'>),)  — то же самое
```

### Фабрики декораторов

Для декоратора с параметрами (`@retry(3)`) `ParamSpec` и `TypeVar` встречаются **только в возвращаемом типе** фабрики:

```py
def retry(times: int) -> Callable[[Callable[P, R]], Callable[P, R]]: ...
```

Это законно: чекер понимает возвращаемый `Callable` как **обобщённую функцию**, и P/R связываются в момент применения к конкретной функции, а не в момент вызова `retry(3)`. Именно так в Odoo 19 написан `odoo/tools/func.py: synchronized` (раздел 8).

## 3. `Concatenate`: добавить, убрать, заменить первые параметры

`Concatenate[X, Y, P]` по PEP 612 означает «параметры P, перед которыми добавлены два **positional-only** параметра типов X и Y». Три типичных сценария:

```py
from typing import Concatenate

class Conn: ...

# убрать первый параметр: внедрение зависимости
def with_conn(f: Callable[Concatenate[Conn, P], R]) -> Callable[P, R]:
    def w(*args: P.args, **kwargs: P.kwargs) -> R:
        return f(Conn(), *args, **kwargs)
    return w

@with_conn
def fetch(conn: Conn, uid: int, *, limit: int = 10) -> list[str]: return []

# добавить параметр
def add_retries(f: Callable[P, R]) -> Callable[Concatenate[int, P], R]:
    def w(retries: int, /, *args: P.args, **kwargs: P.kwargs) -> R:
        return f(*args, **kwargs)
    return w
```

```txt
reveal_type(fetch)               def (uid: int, *, limit: int =) -> list[str]
fetch(1, limit=5)                OK
fetch(Conn(), 1)                 mypy: Too many positional arguments for "fetch"
                                 pyright: Expected 1 positional argument
reveal_type(add_retries(fetch))  def (int, uid: int, *, limit: int =) -> list[str]
```

У добавленного параметра нет имени (`(int, uid: int, ...)`) — он positional-only, поэтому в обёртке мы написали `retries: int, /`.

### Почему только в начале

Рантайм это проверяет прямо в `typing.Concatenate` (`Lib/typing.py`, 3.14):

```py
if not (parameters[-1] is ... or isinstance(parameters[-1], ParamSpec)):
    raise TypeError("The last parameter to Concatenate should be a "
                    "ParamSpec variable or ellipsis.")
```

```txt
Concatenate[P, int]      TypeError: The last parameter to Concatenate should be a ParamSpec variable or ellipsis.
Concatenate[int]         тот же TypeError
Concatenate[int, ...]    typing.Concatenate[int, ...]   — разрешено: «любые параметры после int»
```

Чекеры тоже: mypy — `The last parameter to Concatenate needs to be a ParamSpec`, pyright — `Last type argument for "Concatenate" must be a ParamSpec or "..."`.

Причина — в устройстве сигнатур Python ([Урок #22: Аргументы функций — изменяемый default, / и *, inspect.signature](/directions/backend/lessons/function-arguments-defaults-signature/)). В P может оказаться что угодно: `*args`, keyword-only параметры, `**kwargs`. Добавить **позиционный** параметр *после* `*args` невозможно — он съестся `*args`. Добавить **именованный** параметр опасно — его имя может совпасть с именем внутри P. А вот добавить positional-only параметры *в начало* можно к любой сигнатуре, и результат всегда корректен. PEP 612 прямо пишет: «prepending positional-only parameters to a valid callable type always yields another valid callable type, the same cannot be said for adding keyword-only parameters» — и называет причину: «name collisions». Поэтому `Concatenate` умеет только префикс. Если тебе нужен дополнительный именованный параметр — придётся писать явный `Protocol` с `__call__` ([Урок #31: Protocol против ABC — структурная и номинальная типизация, ABCMeta изнутри и runtime_checkable](/directions/backend/lessons/protocol-vs-abc/)) без `ParamSpec`.

Обратная сторона: `Callable[Concatenate[int, P], R]` принимает только функции, которые можно вызвать с `int` **позиционно первым**. `def one(x: str)`, `def two(*, x: int)`, `def three(**kwargs: int)` не подходят, `def four(*args: int)` — подходит (примеры из PEP 612).

### Декораторы методов

Для метода первый параметр — `self`. Типовой приём: связать его отдельной `TypeVar`, а P оставить «хвостом»:

```py
S = TypeVar("S", bound=Model)
def with_cursor(method: Callable[Concatenate[S, Cursor, P], R]) -> Callable[Concatenate[S, P], R]:
    @functools.wraps(method)
    def wrapper(self: S, /, *args: P.args, **kwargs: P.kwargs) -> R:
        return method(self, self.env.cr, *args, **kwargs)
    return wrapper
```

Чекер «привязывает» `self` при обращении `record.method` так же, как CPython через `function.__get__` ([Урок #2: property, classmethod, staticmethod и методы как дескрипторы](/directions/backend/lessons/property-classmethod-staticmethod-descriptors/)): из `Callable[Concatenate[S, P], R]` первый параметр уходит, остаётся P. Это вариант практической задачи — проверь сам.

## 4. `Self` (PEP 673, Python 3.11)

До 3.11 «метод возвращает экземпляр того же класса, что и `self`» писали через `TypeVar` с bound:

```py
from typing import Self, TypeVar

TB = TypeVar("TB", bound="Builder")

class Builder:
    def __init__(self) -> None: self.parts: list[str] = []
    def add(self, p: str) -> Self:
        self.parts.append(p); return self
    def add_old(self: TB, p: str) -> TB:          # то же самое, по-старому
        self.parts.append(p); return self
    @classmethod
    def make(cls) -> Self:
        return cls()
    def clone(self) -> Self:
        return type(self)()
    def bad(self) -> Self:
        return Builder()                          # ошибка

class HtmlBuilder(Builder):
    def tag(self, t: str) -> Self: return self

HtmlBuilder().add("x").tag("p")                   # OK: add вернул HtmlBuilder
```

```txt
reveal_type(HtmlBuilder().add("x"))      HtmlBuilder   (оба чекера)
reveal_type(HtmlBuilder().add_old("x"))  HtmlBuilder
reveal_type(HtmlBuilder.make())          HtmlBuilder
bad:  mypy    Incompatible return value type (got "Builder", expected "Self")
      pyright Type "Builder" is not assignable to return type "Self@Builder"
```

**Механизм.** Для чекера `Self` — это и есть неявная `TypeVar`, привязанная к классу, в котором написан метод: PEP 673 описывает `def add(self) -> Self` как эквивалент `def add(self: TB) -> TB` с `TB = TypeVar(bound=Builder)`. Разница практическая:

- не надо объявлять `TypeVar` и аннотировать `self`/`cls` — меньше шума и меньше ошибок (забыл `self: TB` — и метод молча возвращает базовый класс);
- `Self` работает в атрибутах (`self.children: list[Self]`) и в `classmethod`;
- `Self` запрещён там, где нет «текущего экземпляра»: в `staticmethod` (mypy: `Static methods cannot use Self type`, pyright: `"Self" is not valid in this context`) и вне класса (`Self type is only allowed in annotations within class definition`);
- вернуть `Builder()` вместо `self`/`cls()`/`type(self)()` нельзя: подкласс получил бы объект базового класса.

Ловушка с LSP (мост к [Урок #32: вариантность — ковариантность, контравариантность и инвариантность list, Sequence, Callable и Mapping](/directions/backend/lessons/variance-covariance-contravariance/)): `Self` в **аргументе** — это сужение типа параметра в каждом подклассе, то есть контравариантная позиция. `def __eq__(self, other: Self)` оба чекера отвергают: в `object.__eq__` параметр `object`, а сужать параметр при переопределении нельзя. Для аргументов `Self` уместен только там, где базового метода с более широким типом нет.

**Рантайм.** `typing.Self` — специальная форма (`_SpecialForm`), а не класс: `Self()` → `TypeError: Cannot instantiate typing.Self`, `isinstance(x, Self)` → `TypeError: typing.Self cannot be used with isinstance()`. `get_type_hints(Builder.add)` возвращает `{'p': <class 'str'>, 'return': typing.Self}` — то есть в рантайме никакой подстановки класса нет, `Self` остаётся маркером.

## 5. `Literal` и `Final`

### `Literal` (PEP 586, Python 3.8)

`Literal["r", "w"]` — тип, у которого ровно два значения. Чекер сужает его по `==`, `is`, `in` и `match`, а `assert_never` превращает забытую ветку в ошибку:

```py
from typing import Literal, assert_never

Mode = Literal["r", "w", "a"]

def op(m: Mode) -> int:
    if m == "r":
        return 1          # m: Literal['r']
    elif m == "w":
        return 2
    else:
        return 3          # m: Literal['a']

def exhaustive(m: Mode) -> int:
    match m:
        case "r": return 1
        case "w": return 2
        case _:
            assert_never(m)
```

```txt
exhaustive:  mypy    Argument 1 to "assert_never" has incompatible type "Literal['a']"; expected "Never"
             pyright Argument of type "Literal['a']" cannot be assigned to parameter "arg" of type "Never"
```

Это тот же приём исчерпываемости, что и с `match` в [Урок #27: структурное сопоставление match/case — байткод, \_\_match_args\_\_ и ловушки паттернов](/directions/backend/lessons/structural-pattern-matching/), только теперь его проверяет чекер, а не тест.

Где mypy и pyright расходятся — **вывод типа переменной**:

```py
s: str = "r"
op(s)        # mypy: ошибка (str не Literal);  pyright: OK — сузил s до Literal['r'] при присваивании
x = "r"
op(x)        # mypy: ошибка (вывел str);        pyright: OK
a: Literal[1, 2] = 1
reveal_type(a + 1)   # mypy: int;  pyright: Literal[2]
```

pyright запоминает «суженный» тип после присваивания даже для объявленной `str` и умеет считать арифметику литералов; mypy расширяет литерал до `str`/`int`, если переменная не `Final`. Вывод для кода: если значение должно остаться литералом, объяви его как `Final` или явно как `Literal[...]` — тогда оба чекера согласны.

**Рантайм.** `Literal` не вызывает `_type_check` для аргументов (это значения, а не типы), а делает две вещи: «выпрямляет» вложенные `Literal` и удаляет дубликаты по паре **(значение, тип)**:

```txt
Literal[1, 2] == Literal[2, 1]           True      (сравнение как множеств)
get_args(Literal[1, 1, 2])               (1, 2)
get_args(Literal[Literal[1, 2], 3])      (1, 2, 3)
Literal[True] == Literal[1]              False     (True == 1, но типы разные)
isinstance(1, Literal[1])                TypeError: Subscripted generics cannot be used with class and instance checks
```

Пара «значение + тип» нужна именно из-за `True == 1` и `hash(True) == hash(1)`: без неё `Literal[1, True]` схлопнулся бы в один элемент.

### `Final` и `@final` (PEP 591, Python 3.8)

`Final` — **квалификатор имени**, а не типа: «этому имени нельзя присвоить новое значение и его нельзя переопределить в подклассе».

```py
from typing import Final, final

LIMIT: Final = 80
LIMIT = 81                      # mypy: Cannot assign to final name "LIMIT"
y: Final[list[int]] = [1]
y.append(2)                     # OK: Final не делает объект неизменяемым
MODE: Final = "w"
op(MODE)                        # OK в обоих: Final сохраняет литерал

class Base:
    TIMEOUT: Final = 10
    @final
    def run(self) -> None: ...

class Child(Base):
    TIMEOUT = 20                # ошибка в обоих
    def run(self) -> None: ...  # mypy: Cannot override final attribute "run"
```

`reveal_type(LIMIT)`: pyright — `Literal[80]`, mypy — `Literal[80]?`. Вопросительный знак в mypy означает «литерал, который при необходимости расширится до `int`»: в контексте, где ждут `Literal[80]`, он проходит, а где ждут `int` — тоже. Именно поэтому `Final`-константы годятся как значения `Literal`-параметров.

**Рантайм.** `Final` ничего не запрещает: `X: Final = 1; X = 2` выполняется. Декоратор `@final` с 3.11 ставит `__final__ = True` (код в `typing.py` — `try: f.__final__ = True except (AttributeError, TypeError): pass`), но наследоваться от `@final`-класса в рантайме можно:

```txt
F.__final__                         True
class Sub(F): pass                  OK, Sub.__mro__[1] is F
```

## 6. `@override` (PEP 698, Python 3.12)

Проблема, которую он решает: в базовом классе переименовали метод, а подкласс продолжает «переопределять» старое имя — теперь это просто новый метод, который никто не вызывает. С `@override` чекер проверяет, что метод с таким именем **есть** в базовом классе:

```py
from typing import override

class Base:
    def save(self) -> None: ...
    def load(self) -> int: return 1

class Child(Base):
    @override
    def save(self) -> None: ...
    @override
    def lod(self) -> int: return 2      # опечатка
    def load(self) -> int: return 3      # переопределение без @override
```

```txt
по умолчанию:
  mypy    Method "lod" is marked as an override, but no base method was found with this name  [misc]
  pyright Method "lod" is marked as override, but no base method of same name is present
строгий режим (mypy --enable-error-code explicit-override, pyright "reportImplicitOverride": "error"):
  mypy    Method "load" is not using @override but is overriding a method in class "override_.Base"  [explicit-override]
  pyright Method "load" is not marked as override but is overriding a method in class "Base" (reportImplicitOverride)
```

Строгий режим — это «явное лучше неявного» из PEP 698: каждое переопределение помечено, и удаление метода в базе сразу ломает проверку во всех наследниках.

**Рантайм.** Реализация в `Lib/typing.py` (3.14, без docstring и с сокращённым комментарием):

```py
def override[F: _Func](method: F, /) -> F:
    try:
        method.__override__ = True
    except (AttributeError, TypeError):
        # Skip the attribute silently if it is not writable.
        pass
    return method
```

Отсюда все свойства, которые мы проверили:

```txt
C.m.__override__                          True
C.nonexist.__override__                   True     — рантайм ничего не проверяет
override(B.m) is B.m                      True     — возвращает тот же объект
property(override(f)).fget.__override__   True
override(staticmethod(f)).__override__    True, но __func__.__override__ — None
override(obj со __slots__)                молча без атрибута
functools.wraps(...) поверх @override     __override__ скопирован (wraps обновляет __dict__)
```

Порядок декораторов важен для интроспекции: `@override` над `@staticmethod` ставит атрибут на объект `staticmethod` (с 3.10 у него есть `__dict__`), а не на функцию. Для чекеров порядок с `@staticmethod` не важен (оба принимают и `@override @staticmethod`, и `@staticmethod @override`), а вот с `@property` — важен: `@override` **над** `@property` pyright отвергает (`Argument of type "property" cannot be assigned to parameter "method"` — в typeshed `override` принимает только `Callable`), mypy пропускает. Правильно: `@property` сверху, `@override` прямо над функцией. А то, что `functools.wraps` переносит `__override__`, следует из [Урок #23: декораторы с параметрами, functools.wraps, декоратор-класс и \_\_get\_\_](/directions/backend/lessons/decorators-with-params-wraps/): `WRAPPER_UPDATES = ('__dict__',)`. Для Python \< 3.12 есть `typing_extensions.override` с тем же поведением.

## 7. `TypeIs` (PEP 742, 3.13) против `TypeGuard` (PEP 647, 3.10)

Обе формы аннотируют функцию-предикат «если вернула `True`, аргумент имеет такой-то тип». В рантайме обе — просто `bool`-функции (`get_type_hints` показывает `typing.TypeIs[int]`, результат — обычный `True`). Вся разница — в правилах сужения в чекере:

```py
from typing import TypeGuard, TypeIs

def is_str_g(x: object) -> TypeGuard[str]: return isinstance(x, str)
def is_str_i(x: object) -> TypeIs[str]:    return isinstance(x, str)

def use(v: int | str) -> None:
    if is_str_g(v): ...   # str
    else: ...             # int | str  — TypeGuard не сужает else
    if is_str_i(v): ...   # str
    else: ...             # int        — TypeIs сужает обе ветки
```

Оба чекера дали ровно эти типы. Typing spec формулирует так. **`TypeGuard[R]`**: в положительной ветке аргумент **заменяется** на R; отрицательная ветка не сужается; R не обязан быть подтипом входного типа. **`TypeIs[R]`**: положительная ветка — пересечение `A ∧ R` (A — тип аргумента до проверки), отрицательная — `A ∧ ¬R`; R **обязан** быть совместим (assignable) с типом параметра; на практике чекер должен вести себя «как с `isinstance()`».

Из этих правил — три следствия.

**1. `TypeIs` сохраняет то, что уже известно.**

```py
def g(x: object) -> TypeGuard[list[Any]]: ...
def i(x: object) -> TypeIs[list[Any]]: ...
def use(v: list[int] | None) -> None:
    if g(v): ...   # list[Any]                 — TypeGuard выбросил int
    if i(v): ...   # mypy: list[int]; pyright: list[Any] | list[int]
    else: ...      # None
```

**2. `TypeGuard` умеет «несовместимое» сужение, `TypeIs` — нет.** `list` инвариантен ([Урок #32: вариантность — ковариантность, контравариантность и инвариантность list, Sequence, Callable и Mapping](/directions/backend/lessons/variance-covariance-contravariance/)), поэтому `list[str]` не подтип `list[object]`:

```py
def all_str_g(xs: list[object]) -> TypeGuard[list[str]]: ...   # OK
def all_str_i(xs: list[object]) -> TypeIs[list[str]]: ...      # ошибка
```

```txt
mypy    Narrowed type "list[str]" is not a subtype of input type "list[object]"  [narrowed-type-not-subtype]
pyright Return type of TypeIs ("list[str]") is not consistent with value parameter type ("list[object]")
```

**3. `TypeIs` обязан говорить правду и про `False`.** Если функция возвращает `False` для части значений типа R, отрицательная ветка врёт:

```py
def is_small_int(x: int | str) -> TypeIs[int]:
    return isinstance(x, int) and x < 10

def trap(v: int | str) -> None:
    if not is_small_int(v):
        reveal_type(v)     # str — оба чекера; а на деле там может быть 42
```

Чекер это **не ловит** — тело предиката он не анализирует. Правило из документации CPython: `TypeIs` нельзя использовать, «when the function does not return True for all instances of the narrowed type». Для «проверок с условием» (`x < 10`, «список не пуст», «все элементы — `str`») — `TypeGuard`.

Ещё одна деталь: у метода сужается первый аргумент **после** `self`/`cls`. `def is_list(self, x: object) -> TypeIs[list[int]]` сужает `x` (проверено: `list[int]` в обоих чекерах).

Короткое правило: по умолчанию пиши `TypeIs` — он ведёт себя как `isinstance` и сужает обе ветки. `TypeGuard` — когда целевой тип несовместим с входным или предикат истинен лишь для части значений целевого типа.

## 8. Мост к Odoo 19

Odoo 19 поддерживает Python 3.10–3.14 (`odoo/release.py`: `MIN_PY_VERSION = (3, 10)`, `MAX_PY_VERSION = (3, 14)`). Отсюда граница: `ParamSpec`, `Concatenate`, `TypeGuard` и `Literal` доступны, `Self` (3.11) — только через `typing_extensions` или под `TYPE_CHECKING`, `@override` (3.12) и `TypeIs` (3.13) — нет. Поиск по ядру это подтверждает: `ParamSpec` — один раз (`odoo/tools/func.py`), `@typing.final` — два раза, `override`, `TypeGuard`, `TypeIs` — ноль.

### Декораторы `api.*`: старый приём «`C` bound `Callable`»

`odoo/orm/decorators.py`:

```py
if typing.TYPE_CHECKING:
    from collections.abc import Callable, Collection
    from .types import BaseModel, ValuesType

    T = typing.TypeVar('T')
    C = typing.TypeVar("C", bound=Callable)
    Decorator = Callable[[C], C]

def attrsetter(attr, value) -> Decorator:
    """ Return a function that sets ``attr`` on its argument and returns it. """
    def setter(method):
        setattr(method, attr, value)
        return method
    return setter

def model(method: C) -> C:
    if method.__name__ == 'create':
        return model_create_multi(method)  # type: ignore
    method._api_model = True  # type: ignore
    return method
```

Это вариант 2 из раздела 1, и для `api.model`, `api.private`, `api.readonly`, `api.autovacuum` он честен: декоратор возвращает **ту же** функцию с атрибутом, поэтому `-> C` правда. ParamSpec тут не нужен.

С `Decorator` тоньше. `Decorator = Callable[[C], C]` — обобщённый псевдоним, а в `-> Decorator` он использован **без параметра**. По правилам typing spec непараметризованный generic-псевдоним означает `C = Any`, то есть `api.depends(...)`, `api.constrains(...)`, `api.onchange(...)`, `api.ondelete(...)` возвращают `Callable[[Any], Any]`. Я скопировал сигнатуры Odoo в отдельный файл и проверил:

```txt
reveal_type(depends('name'))                mypy: def (Any) -> Any      pyright: (Unknown) -> Unknown
reveal_type(Partner._compute_display_name)  mypy: Any                   pyright: (self: Partner) -> None
p._compute_display_name(1, 2, 3)            mypy: молчит                pyright: Expected 0 positional arguments
```

mypy честно применяет `Callable[[Any], Any]`, и метод становится `Any` — все вызовы `@api.depends`-методов для mypy непроверяемы. pyright пользуется эвристикой: если декоратор возвращает `Unknown`, он считает, что декоратор вернул функцию без изменений. Починка — одна строка: `-> Callable[[C], C]` вместо `-> Decorator` (тогда `C` связывается при применении, как в фабриках из раздела 2). Это пункт 1 практической задачи.

`model_create_multi` меняет сигнатуру, и Odoo пишет её явно, без `ParamSpec`:

```py
def model_create_multi(method: Callable[[T, list[ValuesType]], T]) -> Callable[[T, list[ValuesType] | ValuesType], T]:
    @wraps(method)
    def create(self: T, vals_list: list[ValuesType] | ValuesType) -> T:
        if isinstance(vals_list, Mapping):
            vals_list = [vals_list]
        return method(self, vals_list)
```

```txt
reveal_type(Partner.create)   def (Partner, list[dict[str, Any]] | dict[str, Any]) -> Partner
```

Здесь `T` одновременно тип `self` и тип результата — по сути, ручной `Self` для декоратора. `ParamSpec` не нужен: сигнатура `create` фиксирована, меняется тип одного параметра (а «заменить тип параметра в середине» `Concatenate` и не умеет).

### `ormcache`: `-> C`, но возвращается обёртка

`odoo/tools/cache.py`:

```py
def __call__(self, method: C) -> C:
    assert not hasattr(self, 'method'), "ormcache is already bound to a method"
    self.method = method
    self.determine_key()
    ...
    @functools.wraps(method)
    def lookup(*args, **kwargs):
        return self.lookup(*args, **kwargs)
    lookup.__cache__ = self  # type: ignore
    return lookup
```

```txt
mypy    Incompatible return value type (got "_Wrapped[[VarArg(Any), KwArg(Any)], Any, [VarArg(Any), KwArg(Any)], Any]", expected "C")
pyright Type "_Wrapped[..., Unknown, ..., Unknown]" is not assignable to return type "C@__call__"
reveal_type(Partner._xmlid_lookup)   def (self: Partner, xml_id: str) -> tuple[str, int]   (для вызывающих всё хорошо)
p._xmlid_lookup(1)                   ошибка в обоих — сигнатура сохранилась
```

Тело с точки зрения обоих чекеров некорректно, но **для вызывающего кода** `-> C` работает отлично. Честная версия — `def __call__(self, method: Callable[P, R]) -> Callable[P, R]` и `lookup(*args: P.args, **kwargs: P.kwargs) -> R`. Цена: атрибут `lookup.__cache__` на `Callable` чекер уже не пропустит без `# type: ignore` или `Protocol` с `__call__` и атрибутом ([Урок #31: Protocol против ABC — структурная и номинальная типизация, ABCMeta изнутри и runtime_checkable](/directions/backend/lessons/protocol-vs-abc/)).

### `tools.func.synchronized`: единственный `ParamSpec` в ядре

```py
T = typing.TypeVar("T")
P = typing.ParamSpec("P")

def synchronized(lock_attr: str = '_lock') -> Callable[[Callable[P, T]], Callable[P, T]]:
    def synchronized_lock(func, /):
        @functools.wraps(func)
        def locked(inst, *args, **kwargs):
            with getattr(inst, lock_attr):
                return func(inst, *args, **kwargs)
        return locked
    return synchronized_lock

locked = synchronized()
```

Это фабрика из раздела 2: P и T — только в возвращаемом типе. `locked` применяется к classmethod-ам `Registry` (`new`, `delete`, `delete_all`, `_drop_idle` — `@locked` под `@classmethod`, то есть P включает `cls`) и к обычным методам пула соединений в `odoo/sql_db.py` (`borrow`, `give_back`, …), где P включает `self`. Внутренние функции не аннотированы, поэтому тело не проверяется, а снаружи сигнатура сохраняется:

```txt
reveal_type(Partner.reset)   def (self: Partner, hard: bool =) -> int
p.reset(hard="yes")          оба: "str" не "bool"
```

Строже было бы `def locked(inst: S, /, *args: P.args, **kwargs: P.kwargs) -> T` с `Callable[Concatenate[S, P], T]` — та самая форма «декоратор метода» из раздела 3.

### `Self` в рекордсетах

`odoo/orm/types.py`:

```py
try:
    # needed extensions for python<3.11
    from typing_extensions import Self
except ImportError:
    try:
        from typing import Self
    except ImportError:
        Self = typing.TypeVar("Self")  # type: ignore
```

а `odoo/orm/models.py` начинается с `from __future__ import annotations` и импортирует `Self` из `.types` только под `if typing.TYPE_CHECKING:` — аннотации не вычисляются в рантайме, поэтому на 3.10 без `typing_extensions` ничего не падает. Почти весь API рекордсета возвращает `Self`: `search`, `browse`, `create`, `copy`, `exists`, `ensure_one`, `sudo`, `with_user`, `with_company`, `with_context`, `with_env`, `with_prefetch`, `filtered`, `sorted`, `__add__`/`__or__`/`__and__`/`__sub__`, `union(*args: Self)`, `__iter__ -> Iterator[Self]`, а `__getitem__` перегружен: `int | slice -> Self`, `str -> Any`. Модель того же API:

```txt
reveal_type(p.sudo().with_context(lang="ru"))   ResPartner
for rec in p: reveal_type(rec)                  ResPartner
reveal_type(Env()["res.partner"].sudo())        BaseModel
```

Последняя строка — главная граница: `Environment.__getitem__(self, model_name: str) -> BaseModel`. Модели собираются в рантайме через `_inherit` ([Урок #3: MRO, C3-линеаризация и super() — основа _inherit в Odoo](/directions/backend/lessons/mro-c3-linearization-super/)), и по строке `'res.partner'` чекер класс не узнает — та же причина, по которой в [Урок #33: TypedDict, Required, NotRequired, ReadOnly — словари с фиксированными ключами, ReadOnly и ковариантность, Unpack для \*\*kwargs и vals в Odoo](/directions/backend/lessons/typeddict-required-readonly-unpack/) не получалось написать `TypedDict` для vals. `Self` работает внутри класса модели (`self.search(...)`, `self.sudo()`), а `self.env[...]` всегда даёт `BaseModel`.

### `Literal` и `Final` в ORM

- Соглашение Odoo «пустое значение — `False`» выражено литералом: `class Selection(Field[str | typing.Literal[False]])`, `class Id(Field[IdType | typing.Literal[False]])`, `BaseDate(Field[T | typing.Literal[False]], typing.Generic[T])`, `name_create(...) -> tuple[int, str] | typing.Literal[False]`.
- `write(self, vals: ValuesType) -> typing.Literal[True]` и `unlink(self) -> typing.Literal[True]`. Отсюда ловушка: если в своём модуле аннотируешь переопределение как `def write(self, vals) -> bool`, оба чекера сообщают о несовместимом переопределении (`"bool" is not assignable to type "Literal[True]"`) — возвращаемый тип сужать можно, расширять нельзя ([Урок #32: вариантность — ковариантность, контравариантность и инвариантность list, Sequence, Callable и Mapping](/directions/backend/lessons/variance-covariance-contravariance/)). Без аннотации — молчат.
- Параметры-«режимы»: `_has_field_access(self, field, operation: typing.Literal['read', 'write'])`, `Registry.descendants(self, model_names, *kinds: typing.Literal['_inherit', '_inherits'])`.
- `@typing.final` — на классе `Manifest(Mapping[str, typing.Any])` в `odoo/modules/module.py` и на методе `Domain._optimize` в `odoo/orm/domains.py` (точка фиксированного цикла оптимизации, которую подклассы не должны переопределять; переопределяют `_optimize_step`).

### Что бы ты добавил в свой модуль

`@override` в Odoo-коде особенно полезен: переопределения `create`/`write`/`_compute_*` через `_inherit` — главный источник «тихо отвалившихся» методов после апгрейда, когда базовый метод переименовали. Пока Odoo поддерживает 3.10, используй `typing_extensions.override` (рантайм-эффект тот же — только атрибут), а в CI включи `explicit-override`/`reportImplicitOverride` хотя бы для своих аддонов.

## Шпаргалка

| Конструкция | PEP / версия | Что проверяет чекер | Что в рантайме |
| --- | --- | --- | --- |
| `ParamSpec`, `P.args`, `P.kwargs` | 612 / 3.10 (`**P` — 3.12) | сохраняет сигнатуру; `*args: P.args` и `**kwargs: P.kwargs` только вместе и рядом | `ParamSpecArgs`/`ParamSpecKwargs` с `__origin__` |
| `Concatenate[X, P]` | 612 / 3.10 | добавить/убрать positional-only параметры в начале | последний аргумент не `ParamSpec`/`...` → `TypeError` |
| `TypeVar(bound=Callable)` | 484 | честно, только если возвращаешь тот же объект | — |
| `Self` | 673 / 3.11 | неявная `TypeVar`, привязанная к классу; не в `staticmethod`, не вне класса | `_SpecialForm`, нельзя инстанцировать и `isinstance` |
| `Literal[...]` | 586 / 3.8 | сужение по `==`/`is`/`in`/`match`, `assert_never` | дедупликация по (значение, тип), `Literal[1] != Literal[True]` |
| `Final` | 591 / 3.8 | нельзя переприсвоить и переопределить; сохраняет литерал | ничего не запрещает |
| `@final` | 591 / 3.8 | нельзя наследовать/переопределять | `__final__ = True` (3.11+), наследование работает |
| `@override` | 698 / 3.12 | базовый метод должен существовать; строгий режим — помечать все | `__override__ = True`, без проверки |
| `TypeGuard[R]` | 647 / 3.10 | if: заменяет на R; else: не сужает; R любой | просто `bool` |
| `TypeIs[R]` | 742 / 3.13 | if: `A ∧ R`; else: `A ∧ ¬R`; R совместим с параметром | просто `bool` |

## Практическое задание

Python 3.13+, venv с `mypy` и `pyright`. Odoo — только для чтения исходников. Сделай мини-модель (без импорта Odoo): `class Cursor`, `class Env` с атрибутом `cr`, `class Model` с `env`, `browse(self, ids: list[int]) -> Self` и `create(self, vals_list: list[dict[str, Any]]) -> Self`, и `class Partner(Model)`.

1. Напиши `depends(*fields: str)` так, чтобы `@depends("name")` **не стирал** тип метода (в отличие от Odoo: проверь `reveal_type` в mypy до и после).
2. Напиши `with_cursor`: метод `def _count_children(self, cr: Cursor, parent_id: int, *, active: bool = True) -> int` после декорирования вызывается как `partner._count_children(1, active=False)`, а курсор берётся из `self.env.cr`. Без `Any` и `# type: ignore`; `reveal_type(partner._count_children)` должен показать `(parent_id: int, *, active: bool = True) -> int`.
3. Переопредели `create` в `Partner` с `@override` и прогони оба чекера в строгом режиме (`--enable-error-code explicit-override` / `reportImplicitOverride`). Убедись, что `partner.create([{}]).browse([1])` — это `Partner`.
4. Напиши `is_partner(rec: Model) -> TypeIs[Partner]` и покажи типы `rec` в обеих ветках. Затем напиши предикат «рекордсет не пуст и это партнёр» и объясни, почему для него нужен `TypeGuard`, а не `TypeIs`.
5. **Odoo.** В `odoo/orm/decorators.py` найди все функции, которые возвращают `Decorator`, и для каждой реши: достаточно ли заменить `-> Decorator` на `-> Callable[[C], C]`, или декоратор меняет сигнатуру и нужен `ParamSpec`/явный `Callable`? Отдельно — `odoo/tools/cache.py: ormcache.__call__`: как бы ты типизировал его честно и что делать с `lookup.__cache__`?

Зафиксируй код, вывод обоих чекеров для пунктов 2–4 и таблицу по пункту 5.

## Вопросы для самопроверки

1. Как типизировать декоратор, который сохраняет сигнатуру функции? Чем `Callable[P, R]` лучше `TypeVar("C", bound=Callable)`, а в каком случае второй вариант честен (пример из Odoo)? Почему внутри обёртки нельзя вызвать `f(1, *args, **kwargs)` и почему `Concatenate` разрешает добавлять параметры только в начало?
2. Чем `Self` отличается от `TypeVar` с bound на класс? Почему `def __eq__(self, other: Self)` не проходит проверку, а `def sudo(self) -> Self` в Odoo проходит? Почему `self.env['res.partner'].sudo()` для чекера — `BaseModel`?
3. Чем `TypeIs` отличается от `TypeGuard` — в положительной ветке, в отрицательной и в требованиях к типу? Приведи предикат, для которого `TypeIs` даёт неверное сужение, хотя оба чекера молчат. Что `@override` и `@final` делают в рантайме и почему этого недостаточно без чекера?

## Источники

- [typing — ParamSpec, Concatenate, Self, Literal, Final, final, override, TypeGuard, TypeIs (docs.python.org)](https://docs.python.org/3/library/typing.html)
- [Typing spec: Generics — ParamSpec (компоненты, допустимые места, Concatenate)](https://typing.python.org/en/latest/spec/generics.html#paramspec)
- [Typing spec: Type narrowing — TypeGuard, TypeIs](https://typing.python.org/en/latest/spec/narrowing.html)
- [Typing spec: Type qualifiers — Final](https://typing.python.org/en/latest/spec/qualifiers.html)
- [Typing spec: Literal](https://typing.python.org/en/latest/spec/literal.html)
- [Typing spec: Class type compatibility — @override](https://typing.python.org/en/latest/spec/class-compat.html#override)
- [PEP 612 — Parameter Specification Variables](https://peps.python.org/pep-0612/)
- [PEP 673 — Self Type](https://peps.python.org/pep-0673/)
- [PEP 586 — Literal Types](https://peps.python.org/pep-0586/)
- [PEP 591 — Adding a final qualifier to typing](https://peps.python.org/pep-0591/)
- [PEP 698 — Override Decorator for Static Typing](https://peps.python.org/pep-0698/)
- [PEP 742 — Narrowing types with TypeIs](https://peps.python.org/pep-0742/)
- [PEP 647 — User-Defined Type Guards](https://peps.python.org/pep-0647/)
- [mypy: Declaring decorators](https://mypy.readthedocs.io/en/stable/generics.html#declaring-decorators)
- [mypy: Optional error codes (explicit-override)](https://mypy.readthedocs.io/en/stable/error_code_list2.html)
- [pyright: Configuration (reportImplicitOverride)](https://microsoft.github.io/pyright/#/configuration)
- [CPython Lib/typing.py (Concatenate, Literal, final, override)](https://github.com/python/cpython/blob/3.14/Lib/typing.py)
- [odoo/orm/decorators.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/orm/decorators.py)
- [odoo/tools/cache.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/tools/cache.py)
- [odoo/tools/func.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/tools/func.py)
- [odoo/orm/types.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/orm/types.py)
- [odoo/orm/models.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py)

Следующий урок #35: ленивые аннотации в Python 3.14 (PEP 649) и `annotationlib`.
