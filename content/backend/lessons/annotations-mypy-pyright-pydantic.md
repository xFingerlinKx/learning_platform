---
title: 'Зачем аннотации: __annotations__, mypy и pyright, pydantic и FastAPI'
slug: annotations-mypy-pyright-pydantic
direction: backend
module: typing-data-models
order: 290
level: advanced
kind: lesson
est_minutes: 30
summary: Что интерпретатор делает с аннотациями, где они живут в байткоде, как работают mypy и pyright, pydantic v2 и FastAPI.
outcomes:
- Аннотации в рантайме и байткоде
- TYPE_CHECKING и режимы strict, stubs, typeshed
- Рантайм-валидация в pydantic v2
- 'FastAPI: сигнатура как контракт HTTP'
prerequisites: []
tags:
- python
- typing
- mypy
- pydantic
applies_to:
- python-3.13
- odoo-19
sources:
- title: Annotations Best Practices (HOWTO)
  url: https://docs.python.org/3/howto/annotations.html
- title: typing — Support for type hints (TYPE_CHECKING, get_type_hints, reveal_type, Any)
  url: https://docs.python.org/3/library/typing.html
- title: Specification for the Python type system (typing.python.org)
  url: https://typing.python.org/en/latest/spec/
- title: 'Typing spec: Distributing type information (stubs, py.typed)'
  url: https://typing.python.org/en/latest/spec/distributing.html
- title: PEP 3107 — Function Annotations
  url: https://peps.python.org/pep-3107/
- title: PEP 483 — The Theory of Type Hints (gradual typing, Any)
  url: https://peps.python.org/pep-0483/
status: published
updated: 2026-12-09
lang: ru
---

Модуль 1.4 закрыт, начинаем модуль 1.5 «Типизация и модели данных». Это мост между кодом Odoo, где почти нет аннотаций, и остальным Python-миром, где типизированный код — норма. На собеседовании спросят не «как написать `list[int]`», а «зачем аннотации, если Python их не проверяет», «чем mypy отличается от pydantic» и «что такое `Any`». Сегодня разбираем механику до уровня байткода и исходников. Пригодится многое из пройденного: [Урок #19: байткод, dis и специализирующий интерпретатор](/directions/backend/lessons/bytecode-dis-specializing-interpreter/) (байткод), [Урок #11: система импорта — sys.modules, finders/loaders, циклические импорты](/directions/backend/lessons/import-system-sys-modules/) (циклические импорты), [Урок #22: Аргументы функций — изменяемый default, / и \*, inspect.signature](/directions/backend/lessons/function-arguments-defaults-signature/) (`inspect.signature`) и [Урок #7: практикум — мини-ORM на дескрипторах](/directions/backend/lessons/mini-orm-on-descriptors/) (мини-ORM на дескрипторах; к нему вернёмся в практике модуля).

Окружение для всех прогонов: CPython **3.12.16, 3.13.5 и 3.14.10**; mypy **2.4.1**, pyright **1.1.414**, pydantic **2.14.4** (pydantic-core 2.50.5), FastAPI **0.165.0**, всё в venv на 3.13. Odoo — ветка 19.0, коммит `c647cc9` (30.11.2026). Весь вывод ниже — реальный, из этих прогонов.

## 1. Аннотация — это выражение, которое интерпретатор вычисляет и откладывает в сторону

Историю стоит помнить, потому что о ней спрашивают:

- **PEP 3107** (Python 3.0) — синтаксис аннотаций параметров и возврата функции. Семантики не было: «положи куда-нибудь, библиотеки разберутся».
- **PEP 484** (3.5) — договорённость, что аннотации — это **подсказки типов**, плюс модуль `typing`. Важная фраза из PEP: Python остаётся динамически типизированным языком, а проверка типов — дело **отдельных инструментов**.
- **PEP 526** (3.6) — аннотации переменных: `x: int = 0` и `name: str` в теле класса.

Главный факт: **CPython аннотации не проверяет**. Прогон (одинаково на 3.12, 3.13 и 3.14):

```py
def f(x: int, y: "Partner" = None) -> list[int]:
    z: str = 42          # локальная аннотация
    return z

print(f.__annotations__)
print(repr(f("abc")))
```

```text
{'x': <class 'int'>, 'y': 'Partner', 'return': list[int]}
42
```

Функция объявила `x: int`, получила строку, вернула `int` вместо `list[int]`, и ни одной ошибки. Что видно из этого примера:

1. Аннотации параметров и возврата лежат в словаре **`f.__annotations__`**. Ключ возврата — `'return'` (это слово не может быть именем параметра, поэтому коллизий нет).
2. Аннотация в кавычках (`"Partner"`) так и остаётся **строкой**. Это «forward reference»: имя, которое ещё не определено. Превратить строку в объект может `typing.get_type_hints(f)`: она вызывает `eval` в глобальном пространстве модуля. В нашем прогоне после объявления класса `Partner` она вернула `{'x': int, 'y': <class '__main__.Partner'>, 'return': list[int]}`.
3. Аннотация **локальной** переменной (`z: str`) **нигде не хранится**. Посмотрим на байткод тела функции (тот же код с `c: float = 1.0`):

```text
  2           LOAD_CONST               1 (1.0)
              STORE_FAST               2 (c)
```

От аннотации `float` не осталось ничего. Это сделано специально, PEP 526 это фиксирует: локальные аннотации нужны только чекеру, а хранить их на каждом вызове дорого.

Аннотация — это **произвольное выражение**, а не «тип»:

```py
def g(a: print("evaluated!") or 1 + 2) -> "anything at all": ...
print(g.__annotations__)    # {'a': 3, 'return': 'anything at all'}
```

На 3.12/3.13 `evaluated!` печатается **в момент выполнения `def`**: аннотация — обычный код, и он выполняется. Поэтому до 3.14 сломанная аннотация ломает импорт модуля.

Аннотации в теле класса и модуля тоже сохраняются, но с одной тонкостью:

```py
class Partner:
    name: str
    age: int = 0
    tags: "list[str]"

Partner.__annotations__     # {'name': str, 'age': int, 'tags': 'list[str]'}
"name" in Partner.__dict__  # False — атрибута НЕТ
Partner.age                 # 0
```

`name: str` без значения **не создаёт атрибут** класса, а только запись в `__annotations__`. Именно на этом построены `dataclass`, `NamedTuple`, `TypedDict` и модели pydantic: они читают `__annotations__` класса и **генерируют** по ним поля (`dataclass` и генерацию `__hash__` разберём в уроке 8 этого модуля).

Цена вызова — ноль. Аннотации живут в объекте функции и на вызов не влияют:

```text
python 3.12.16   plain 36 ns/call   ann 36 ns/call
python 3.13.5    plain 30 ns/call   ann 29 ns/call
python 3.14.10   plain 27 ns/call   ann 27 ns/call
```

(`timeit`, лучший из 5 прогонов по миллиону вызовов, вместе с `lambda`-обёрткой.) Платим только при **определении** функции или класса (собрать словарь), и на 3.14 эту цену тоже убрали — см. следующий раздел.

## 2. Где аннотации живут в байткоде: 3.12, 3.13 и 3.14

Скомпилируем модуль `def h(a: int, b: str) -> bool: ...` и посмотрим `dis` (навык из урока #19).

**3.12.16** — аннотации вычисляются **при выполнении `def`** и передаются в `MAKE_FUNCTION` кортежем пар:

```text
  1           2 LOAD_CONST               0 ('a')
              4 LOAD_NAME                0 (int)
              6 LOAD_CONST               1 ('b')
              8 LOAD_NAME                1 (str)
             10 LOAD_CONST               2 ('return')
             12 LOAD_NAME                2 (bool)
             14 BUILD_TUPLE              6
             16 LOAD_CONST               3 (<code object h ...>)
             18 MAKE_FUNCTION            4 (annotations)
             20 STORE_NAME               3 (h)
```

Флаг `4` у `MAKE_FUNCTION` значит «на стеке лежит кортеж аннотаций». Словарь `__annotations__` CPython соберёт из этого кортежа **лениво**, при первом обращении (до этого в `func_annotations` лежит плоский кортеж).

**3.13.5** — то же самое, но флаги вынесены в отдельную инструкцию: `MAKE_FUNCTION` без аргумента, затем `SET_FUNCTION_ATTRIBUTE 4 (annotations)`.

В **теле класса** на 3.13 аннотации кладутся в настоящий словарь сразу:

```text
              SETUP_ANNOTATIONS
  2           LOAD_NAME                4 (int)
              LOAD_NAME                5 (__annotations__)
              LOAD_CONST               2 ('a')
              STORE_SUBSCR
```

`SETUP_ANNOTATIONS` создаёт пустой `__annotations__` в пространстве имён класса, а каждая строка `a: int` превращается в `__annotations__['a'] = int`.

**3.14.10** — совсем другая картина (PEP 649 + PEP 749):

```text
  1           LOAD_CONST               0 (<code object __annotate__ ...>)
              MAKE_FUNCTION
              LOAD_CONST               1 (<code object h ...>)
              MAKE_FUNCTION
              SET_FUNCTION_ATTRIBUTE  16 (annotate)
              STORE_NAME               0 (h)

Disassembly of <code object __annotate__ ...>:
              LOAD_FAST_BORROW         0 (format)
              LOAD_SMALL_INT           2
              COMPARE_OP             132 (>)
              POP_JUMP_IF_FALSE        3 (to L1)
              LOAD_COMMON_CONSTANT     1 (NotImplementedError)
              RAISE_VARARGS            1
      L1:     LOAD_CONST               1 ('a')
              LOAD_GLOBAL              0 (int)
              ...
              BUILD_MAP                3
              RETURN_VALUE
```

Компилятор превращает аннотации в отдельную **функцию `__annotate__(format)`**, а при `def` вычисляется только она сама, без её тела. Словарь появляется, когда кто-то читает `h.__annotations__`. Проверим порядок:

```py
print("1) before def g")
def g(a: print("   [annotation evaluated]") or int) -> None: ...
print("2) after def g")
g.__annotations__
print("3) after access g.__annotations__")
```

```text
python 3.13.5                         python 3.14.10
1) before def g                       1) before def g
   [annotation evaluated]             2) after def g
2) after def g                           [annotation evaluated]
3) after access ...                   3) after access ...
```

Следствие: `def k(p: Undefined): ...` на 3.13 падает с `NameError` прямо на `def`, а на 3.14 определяется нормально и падает только при чтении `k.__annotations__`. Подробно про форматы `VALUE`/`FORWARDREF`/`STRING`, модуль `annotationlib` и то, зачем там `format > 2 → NotImplementedError`, поговорим в уроке 7 этого модуля. Сегодня достаточно картины: **аннотация = код, который CPython выполняет только для того, чтобы положить результат в словарь**, а когда он выполняется, зависит от версии.

### `from __future__ import annotations` (PEP 563)

До 3.14 стандартным способом уйти от вычисления был PEP 563: с этим импортом компилятор **не вычисляет** аннотации, а сохраняет их **исходный текст строкой**:

```py
from __future__ import annotations
def f(x: int, y: Partner) -> list[Partner]: ...
f.__annotations__
# {'x': 'int', 'y': 'Partner', 'return': 'list[Partner]'}  — на 3.12, 3.13 и 3.14
```

Плюсы: forward references без кавычек и импорт модуля без затрат на аннотации. Минус: всем, кто читает аннотации в рантайме (pydantic, FastAPI, `dataclass`), нужно делать `eval` строк, и это ломается, если имени нет в глобальном пространстве модуля. В 3.14 PEP 563 продолжает работать как раньше (проверено), а его будущее описано в PEP 749.

## 3. `TYPE_CHECKING`: импорт, которого нет в рантайме

```py
from __future__ import annotations
import typing
if typing.TYPE_CHECKING:
    from decimal import Decimal      # этот импорт видит только чекер

class Line:
    price: Decimal = 0
```

```text
TYPE_CHECKING at runtime: False
__annotations__: {'price': 'Decimal'}
get_type_hints -> NameError: name 'Decimal' is not defined     # 3.12, 3.13 и 3.14
```

`typing.TYPE_CHECKING` — просто константа `False`. Чекеры (mypy, pyright) считают её `True`, поэтому видят импорт, а интерпретатор его пропускает. Зачем это нужно:

1. **Разорвать циклический импорт** (урок #11): модуль A аннотирует параметр классом из B, а B импортирует A. Если импорт нужен только для аннотации, его можно убрать под `TYPE_CHECKING`, и цикла в рантайме не будет.
2. **Не платить за тяжёлый импорт** ради одной аннотации.

Цена: такие аннотации **нельзя вычислить в рантайме**. `get_type_hints` падает, и pydantic или FastAPI на такой модели или сигнатуре сломаются. Запомни это правило, ниже мы увидим его в Odoo: аннотации под `TYPE_CHECKING` — **только для чекера и IDE**.

## 4. Как работает статический чекер: mypy изнутри

Статический чекер — это **отдельная программа**, которая читает исходники (не импортирует и не исполняет их), строит модель типов и ищет противоречия. Конвейер mypy хорошо видно по модулям установленного пакета (`mypy/*.py`, каждый скомпилирован mypyc в `.so`, поэтому mypy быстрее, чем «чистый Python»):

```text
build.py        граф модулей по import, порядок обработки (SCC — сильно связные компоненты)
fastparse.py    исходник -> ast (стандартный парсер CPython) -> дерево mypy
semanal*.py     семантический анализ: какое имя на что ссылается, классы, MRO,
                TypeVar, NamedTuple/TypedDict/Enum; несколько проходов для forward refs
checker.py      проверка операторов: присваивания, return, переопределения методов
checkexpr.py    вывод типа каждого выражения, вызовы, перегрузки
binder.py       ConditionalTypeBinder — сужение типов по веткам
subtypes.py / join.py / meet.py / constraints.py / solve.py — алгебра типов
.mypy_cache/    инкрементальный кэш: неизменённые модули не перепроверяются
```

Три механизма, которые нужно понимать.

### 4.1. Вывод типов (inference)

Аннотировать всё подряд не нужно: тип переменной выводится из инициализатора. Демо-файл, `reveal_type` — специальная функция, которую чекер понимает (с 3.11 она есть в `typing` и в рантайме просто печатает тип):

```py
def price(qty: int, unit: float) -> float:
    return qty * unit

x = price(2, 3.5)
reveal_type(x)          # mypy: "float"
items = [1, 2, 3]
reveal_type(items)      # mypy: "list[int]"
empty = []              # mypy: error: Need type annotation for "empty"  [var-annotated]
price("2", 3.5)         # error: Argument 1 to "price" has incompatible type "str"; expected "int"
```

Пустой список — интересный случай. mypy не может понять тип элементов и **требует аннотацию**, а pyright выводит `list[Unknown]` и молчит (в strict-режиме сообщит). Вывод бывает и **двунаправленным**: в `xs: list[float] = [1, 2]` литерал проверяется с учётом ожидаемого типа, поэтому получается `list[float]`, а не `list[int]`.

### 4.2. Сужение типов (narrowing)

```py
def find(name: str) -> int | None:
    return None if not name else len(name)

r = find("a")
r + 1               # error: Unsupported operand types for + ("None" and "int")
                    # note: Left operand is of type "int | None"
if r is not None:
    reveal_type(r)  # "int"
    r + 1           # ок
```

Внутри `if r is not None` тип `r` сужается с `int | None` до `int`. Это делает `ConditionalTypeBinder` (`mypy/binder.py`): при входе в ветку он «накладывает» на переменную более узкий тип, при выходе из ветки объединяет типы всех веток. Сужают `is None`/`is not None`, `isinstance`, проверка на истинность, `==` с литералами, `callable()`, ранний `return`/`raise` и `match` (урок #27). Новое присваивание переменной сбрасывает сужение. Свои функции-сужатели (`TypeGuard`, `TypeIs`) разберём в уроке 6 модуля.

Это прямая параллель с Odoo: половина `AttributeError: 'bool' object has no attribute ...` в продакшене — это непроверенный `False` из `Many2one` или `Char`. Чекер с типом `str | Literal[False]` заставил бы сузить тип **до** обращения к значению.

### 4.3. Gradual typing и `Any`

Теория — **PEP 483**. Типизация бывает **постепенной**: типизированный и нетипизированный код живут вместе, а на границе стоит специальный тип **`Any`**. Его правила:

- `Any` **совместим с любым типом в обе стороны**: любое значение можно передать туда, где ждут `Any`, и `Any` можно передать куда угодно.
- У `Any` есть **любой атрибут** и любой метод, результат — снова `Any`.

Сравни с `object`: любое значение можно передать как `object`, но у `object` **нет** `.whatever()`, и передать `object` туда, где ждут `int`, нельзя. `object` — «что угодно, и я ничего о нём не знаю», `Any` — «выключи проверку».

```py
def bad(v: Any) -> int:
    return v.whatever()     # mypy по умолчанию: ок

def leak(v: Any) -> int:
    s: str = v              # ок: Any совместим со str
    return s                # error: Incompatible return value type (got "str", expected "int")
```

`Any` **заразен**: всё, что из него получено, тоже `Any`, и ошибки в этой цепочке не видны. Самая частая точка заражения — **функция без аннотаций**. Для mypy её параметры и возврат — `Any`, и по умолчанию mypy **даже не проверяет её тело**:

```py
def f():
    return 1 + "a"
```

```text
mypy (по умолчанию)          -> молчит
mypy --check-untyped-defs    -> error: Unsupported operand types for + ("int" and "str")  [operator]
pyright (по умолчанию)       -> error: Operator "+" not supported for types "Literal[1]" and "Literal['a']"
```

Здесь проявляется главная разница в философии. **mypy** исходит из того, что нетипизированный код «ещё не мигрирован», и не шумит. **pyright** проверяет всё, а тип возврата нетипизированной функции **выводит из её тела** (call-site return type inference):

```py
def total(lines):
    return sum(l["qty"] for l in lines)

reveal_type(total)
# mypy:    "def (lines: Any) -> Any"
# pyright: "(lines: Unknown) -> int"
```

У pyright есть отдельное имя **`Unknown`**: это `Any`, который получился **неявно** (не хватило аннотации), в отличие от явно написанного `Any`. Для проверки они ведут себя одинаково, но strict-режим pyright ругается именно на `Unknown` (`reportUnknownParameterType`, `reportUnknownVariableType` и т. д.).

## 5. Режимы strict, stubs, typeshed и `py.typed`

### Строгость

`mypy --strict` в установленной версии включает: `--disallow-any-generics`, `--disallow-subclassing-any`, `--disallow-untyped-calls`, `--disallow-untyped-defs`, `--disallow-incomplete-defs`, `--check-untyped-defs`, `--disallow-untyped-decorators`, `--warn-redundant-casts`, `--warn-unused-ignores`, `--warn-return-any`, `--no-implicit-reexport`, `--strict-equality`, `--extra-checks`. На том же демо-файле strict добавил две ошибки:

```text
tc/demo.py:3:  error: Function is missing a type annotation  [no-untyped-def]
tc/demo.py:26: error: Returning Any from function declared to return "int"  [no-any-return]
Found 6 errors in 1 file      # было 4 без --strict
```

У pyright режимы называются `off` / `basic` / `standard` (по умолчанию) / `strict`. Задаются в `pyrightconfig.json` или `[tool.pyright]` в `pyproject.toml` (`typeCheckingMode`), а для одного файла — комментарием `# pyright: strict`. На файле с нетипизированной `total(lines)` strict-режим дал 4 ошибки: `reportUnknownParameterType`, `reportMissingParameterType`, `reportUnknownArgumentType`, `reportUnknownVariableType`.

Практическое правило для новых проектов: **strict с первого дня**, потому что включить его потом в 50 000 строк очень больно. Для legacy-кода есть постепенная стратегия: per-module overrides, `--check-untyped-defs`, baseline. Это тема урока 9 модуля.

### Откуда чекер знает типы чужих библиотек

Чекер не исполняет код, поэтому про `psycopg2` или `requests` он знает только то, что найдёт **в файлах**. PEP 561 и спецификация «Distributing type information» задают порядок поиска:

1. **Stub-файлы `.pyi`**: тот же модуль, но вместо тел функций `...`, только сигнатуры. Пакеты с одними stubs называются `foo-stubs` или распространяются как `types-foo`.
2. **Inline-типы**: аннотации прямо в исходниках библиотеки. Они считаются только если в пакете лежит **файл-маркер `py.typed`**. Без маркера чекер считает пакет нетипизированным, даже если аннотации там есть.
3. **typeshed** — общий репозиторий stubs: `stdlib/` (вся стандартная библиотека) и `stubs/` (сторонние пакеты, публикуются в PyPI как `types-*`).

Что проверено на боксе:

- **mypy** включает в себя только `typeshed/stdlib` (в папке `mypy/typeshed/stubs/` всего два пакета: `mypy-extensions` и `librt`). Поэтому:

```text
$ mypy untyped.py          # import psycopg2
error: Library stubs not installed for "psycopg2"  [import-untyped]
note: Hint: "python3 -m pip install types-psycopg2"
note: Revealed type is "Any"                     # reveal_type(psycopg2.connect(...))

$ pip install types-psycopg2 && mypy untyped.py
note: Revealed type is "psycopg2._psycopg.connection"
Success: no issues found in 1 source file
```

Обрати внимание: без stubs mypy выдал **одну** ошибку на импорте, а всё, что пришло из `psycopg2`, стало `Any`, то есть проверки дальше нет.

- **pyright** включает в себя `typeshed-fallback` с **201** пакетом сторонних stubs, `psycopg2` среди них. Поэтому он сразу показал `Type of "conn" is "connection"`, а вместо ошибки дал предупреждение `reportMissingModuleSource`: «stub нашёл, исходник — нет».
- **requests 2.34.2** уже везёт `py.typed` и inline-аннотации, поэтому оба чекера видят полную сигнатуру `requests.get` (включая `**kwargs: Unpack[GetKwargs]` — типизированный `TypedDict` для `**kwargs`, урок 5 модуля).

Ошибка `import-untyped` на собеседовании — классический вопрос «что делать»: (1) поставить `types-X`; (2) если stubs нет — написать свой `.pyi` для нужного подмножества и указать `mypy_path`; (3) в крайнем случае отключить ошибку для этого модуля (`[[tool.mypy.overrides]] module = "X.*"`, `ignore_missing_imports = true`) и помнить, что дальше всё будет `Any`.

## 6. Рантайм-валидация: pydantic v2

Чекер проверяет **код**: «эта функция всегда вызывается со `str`». Но данные из HTTP-запроса, JSON вебхука или CSV в момент написания кода неизвестны. Их приходится проверять **в рантайме** на границе системы. pydantic берёт для этого **те же аннотации** и строит по ним валидатор.

```py
from decimal import Decimal
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field

class Line(BaseModel):
    product_id: int
    qty: Decimal = Field(gt=0)

class Order(BaseModel):
    partner: str
    state: Literal["draft", "sale"] = "draft"
    date: datetime
    lines: list[Line]

o = Order.model_validate({"partner": "Azure", "date": "2026-12-03T08:00:00",
                          "lines": [{"product_id": "7", "qty": "2.5"}]})
```

```text
Order(partner='Azure', state='draft', date=datetime.datetime(2026, 12, 3, 8, 0),
      lines=[Line(product_id=7, qty=Decimal('2.5'))])
type(lines[0].product_id) = int
```

### Что происходит при создании класса

Работа делается **один раз, при выполнении `class Order(BaseModel)`**, а не при каждой валидации. Пути в установленном пакете:

1. `ModelMetaclass.__new__` (`pydantic/_internal/_model_construction.py`, метакласс, урок #8) собирает поля: `collect_model_fields` (`_fields.py`) читает аннотации через `get_model_type_hints` (`_typing_extra.py`), то есть вычисляет строки и forward references.
2. `GenerateSchema` (`_generate_schema.py`) превращает каждый тип в узел **core schema**: обычный вложенный `dict`. В нашей модели встречаются узлы `model`, `model-fields`, `model-field`, `str`, `int`, `decimal`, `datetime`, `list`, `literal`, `default` (проверено обходом `Order.__pydantic_core_schema__`).
3. `complete_model_class` кладёт в класс `__pydantic_validator__` (строка 651 там же, через `create_schema_validator`) и `__pydantic_serializer__`. Проверка типа: `type(Order.__pydantic_validator__)` → `pydantic_core._pydantic_core.SchemaValidator`, класс из **скомпилированного Rust-модуля** (`_pydantic_core.cpython-313-x86_64-linux-gnu.so`).

Дальше `model_validate` — это вызов Rust-кода, который обходит дерево валидаторов. Python-код вызывается только для твоих `@field_validator`. Отсюда скорость: `Order.model_validate` с 10 строками заказа — **5.3 мкс** на 3.13.

### Ошибки, lax и strict

```text
errors: 5
   ('partner',) string_type | Input should be a valid string
   ('state',) literal_error | Input should be 'draft' or 'sale'
   ('date',) datetime_from_date_parsing | Input should be a valid datetime or date, invalid character in year
   ('lines', 0, 'product_id') int_parsing | Input should be a valid integer, unable to parse string as an integer
   ('lines', 0, 'qty') greater_than | Input should be greater than 0
```

- Валидация **не останавливается на первой ошибке**: собраны все 5 с точным путём `loc`. Для API это и нужно, чтобы клиент исправил всё за один раз.
- По умолчанию режим **lax**: `"7"` превращается в `7`, `"2.5"` в `Decimal`, ISO-строка в `datetime` (точные правила — в «Conversion Table» документации). В **strict** (`ConfigDict(strict=True)`) `"7"` для `int` — уже ошибка: `(('lines', 0, 'product_id'), 'int_type')`.
- pydantic — это **парсер**: на выходе другой объект с правильными типами, а не «да/нет».

### Чего pydantic не делает (ловушки)

```py
o.partner = 123                     # присваивание НЕ валидируется по умолчанию
o.partner                           # 123
Order.model_construct(partner=None, lines="garbage")   # без валидации вообще
```

Присваивание проверяется только с `validate_assignment=True`. `model_construct` — «я доверяю данным», для данных из своей же БД. Forward reference на ещё не объявленный класс даёт `PydanticUserError: 'Node' is not fully defined; you should define 'Leaf', then call 'Node.model_rebuild()'`: схема строится при создании класса, и ей нужны **настоящие** типы. Отсюда и ограничение из раздела 3: имя под `TYPE_CHECKING` pydantic не увидит никогда.

Для типа, который не модель, есть `TypeAdapter`: `TypeAdapter(list[int]).validate_python(['1', 2])` → `[1, 2]`, а `validate_json(b'[1,"2",3]')` → `[1, 2, 3]`. JSON разбирается прямо в Rust, без промежуточного `json.loads`.

## 7. FastAPI: сигнатура функции как контракт HTTP

FastAPI продолжает ту же идею: **аннотации параметров эндпоинта = схема запроса**.

```py
from typing import Annotated
from fastapi import FastAPI, Query
from pydantic import BaseModel, Field

class PaymentIn(BaseModel):
    order_ref: str
    amount: Annotated[int, Field(gt=0)]   # в копейках

app = FastAPI()

@app.post("/pay/{shop_id}")
def pay(shop_id: int, body: PaymentIn, dry: bool = False,
        limit: Annotated[int, Query(le=100)] = 10) -> dict[str, object]:
    return {"shop_id": shop_id, "body": body.model_dump(), "dry": dry, "limit": limit}
```

```text
POST /pay/42?dry=yes&limit=5  {"order_ref": "SO001", "amount": "1500"}
200 {'shop_id': 42, 'body': {'order_ref': 'SO001', 'amount': 1500}, 'dry': True, 'limit': 5}

POST /pay/abc?limit=500  {"order_ref": "SO001", "amount": 0}
422
   ['path', 'shop_id'] int_parsing
   ['query', 'limit'] less_than_equal
   ['body', 'amount'] greater_than

path: ['shop_id'] query: ['dry', 'limit'] body: ['body']
```

Как это устроено (`fastapi/dependencies/utils.py`):

1. `get_typed_signature` берёт `inspect.signature` функции (урок #22) и для строковых аннотаций делает `ForwardRef` + `evaluate_forwardref` в `__globals__` функции.
2. `get_dependant` → `analyze_param` раскладывает параметры: имя есть в пути — **path**; модель pydantic — **body**; простой тип — **query**. Метаданные из `Annotated[int, Query(le=100)]` превращаются в ограничения.
3. Для каждого параметра строится поле pydantic. При запросе `solve_dependencies` / `request_params_to_args` прогоняют сырые строки через валидатор: `"yes"` → `True`, `"1500"` → `1500`. Ошибки собираются в 422 с `loc`, где первым элементом указано место (`path`/`query`/`body`).
4. Из тех же аннотаций генерируется **OpenAPI-схема** (`app.openapi()`): параметры `shop_id` (path), `dry` и `limit` (query). Аннотация возврата `-> dict[str, object]` задаёт модель ответа.

Получается одна аннотация и три потребителя: **чекер** проверяет код, **pydantic** проверяет данные, **OpenAPI** документирует контракт. Это главный аргумент «зачем аннотации», и его стоит говорить на собеседовании.

## 8. Odoo 19: что там на самом деле с типами

Я прошёл по исходникам `odoo/` (ядро, ORM, `tools`, `addons/base/models`) и прогнал на них mypy и pyright. Картина честная: аннотаций мало, но в ORM появляется продуманный каркас, и сделан он **для IDE и чекера**, а не для рантайма.

### 8.1. Сколько аннотаций (подсчёт через `ast`, без тестов)

| Часть | Функций | С аннотацией возврата `->` |
| --- | --- | --- |
| `odoo/orm` | 970 | 419 (43%) |
| `odoo/tools` | 1133 | 251 (22%) |
| прочее ядро (`http`, `sql_db`, `service`, `modules`, …) | 489 | 109 (22%) |
| `odoo/addons/base` | 1543 | 50 (3%) |
| **итого** | 4135 | 829 (20%) |

В репозитории **нет** конфигурации mypy или pyright, нет `py.typed` и нет `.pyi`. Есть `ruff.toml` (сгенерирован runbot) с `target-version = "py310"` и правилами `TC` (flake8-type-checking: импорты только для аннотаций уносить под `TYPE_CHECKING`) и `FA` (flake8-future-annotations). Это **линтер**, а не проверка типов. `odoo/release.py`: `MIN_PY_VERSION = (3, 10)`, поэтому в коде можно писать `X | Y` в аннотациях, но нельзя `Self` из `typing` без запасного варианта (он появился в 3.11).

### 8.2. Каркас типов ORM: `odoo/orm/types.py`

```py
try:
    # needed extensions for python<3.11
    from typing_extensions import Self
except ImportError:
    try:
        from typing import Self
    except ImportError:
        Self = typing.TypeVar("Self")  # type: ignore

DomainType = Domain | list[str | tuple[str, str, typing.Any]]
ContextType = Mapping[str, typing.Any]
ValuesType = dict[str, typing.Any]
ModelType = typing.TypeVar("ModelType", bound=BaseModel)

if typing.TYPE_CHECKING:
    from .commands import CommandValue
```

Это алиасы типов для домена, контекста и `vals`. `odoo/api/__init__.py` (строка 21) реэкспортирует их для модулей: `from odoo.api import ValuesType, DomainType, Self`. Обрати внимание на тройной fallback для `Self`: на 3.10 без `typing_extensions` он превращается в обычный `TypeVar`, и это компромисс ради поддержки старого Python. При этом почти все модули ORM импортируют `.types` **только под `TYPE_CHECKING`** (`fields.py`, строки 27–35; `models.py`, строки 78–84 и т. д.). Причина — циклы: `types.py` импортирует `models` и `fields`, а те ссылаются на `types`. Это ровно приём из раздела 3, и поэтому в начале `fields.py` стоит `from __future__ import annotations`: аннотации со `Self`, `DomainType` и `BaseModel` остаются строками и в рантайме не вычисляются.

### 8.3. Поле как дженерик-дескриптор

`odoo/orm/fields.py`, строка 92: `class Field(typing.Generic[T])`, и дескриптор (урок #2, урок #7) аннотирован так:

```py
    def __get__(self, record: BaseModel, owner=None) -> T:
        """ return the value of field ``self`` on ``record`` """
        if record is None:
            return self         # the field is accessed through the owner class
```

Подклассы фиксируют `T`:

```py
class Integer(Field[int]): ...                              # fields_numeric.py:17
class Float(Field[float]): ...                              # fields_numeric.py:60
class Boolean(Field[bool]): ...                             # fields_misc.py:22
class BaseString(Field[str | typing.Literal[False]]): ...   # fields_textual.py:33 (Char, Text, Html)
class Selection(Field[str | typing.Literal[False]]): ...    # fields_selection.py:20
class Date(BaseDate[date]): ...                             # fields_temporal.py:106, BaseDate = Field[T | Literal[False]]
class _Relational(Field[BaseModel]): ...                    # fields_relational.py:33
```

Это и есть многолетняя боль Odoo-разработчика, записанная типами: **`Char` — это `str | Literal[False]`**, а не `str`. Чекер заставил бы сузить тип (раздел 4.2) перед `partner.name.upper()`. Есть и честная «ложь» ради удобства: при доступе через класс (`record is None`) `__get__` возвращает **сам `Field`**, а аннотация обещает `T`. Правильный вариант — `@typing.overload` по типу `record`, но для IDE хватает и такого.

Методы `BaseModel` (`odoo/orm/models.py`) аннотированы так, чтобы цепочки работали в IDE:

```py
def search(self, domain: DomainType, offset: int = 0, limit: int | None = None, order: str | None = None) -> Self:  # 1376
def write(self, vals: ValuesType) -> typing.Literal[True]:                                                        # 4340
def create(self, vals_list: list[ValuesType]) -> Self:                                                            # 4617
def browse(self, ids: int | typing.Iterable[IdType] = ()) -> Self:                                                # 5902

@typing.overload
def mapped(self, func: str) -> list[typing.Any] | BaseModel: ...                                                  # 6139
@typing.overload
def mapped(self, func: Callable[[Self], T]) -> list[T] | BaseModel: ...                                           # 6143
```

### 8.4. Аннотации полей в моделях: `res_partner.py`

`odoo/addons/base/models/res_partner.py` — единственный файл в `base/models`, где поля **аннотированы классами моделей**:

```py
from __future__ import annotations
...
if typing.TYPE_CHECKING:
    from .res_users import ResUsers
    from .res_bank import ResPartnerBank
    from .res_country import ResCountry, ResCountryState
    from .res_company import ResCompany

class ResPartner(models.Model):
    _name = 'res.partner'
    ...
    user_id: ResUsers = fields.Many2one('res.users', string='Salesperson', ...)    # 231
    country_id: ResCountry = fields.Many2one('res.country', string='Country', ondelete='restrict')  # 268
    company_id: ResCompany = fields.Many2one('res.company', 'Company', index=True)  # 285
```

18 полей с такой аннотацией против 750 полей без неё во всём `base/models`. Здесь сходится весь урок: `from __future__ import annotations` + импорт под `TYPE_CHECKING` = аннотация **для чекера и IDE**. В рантайме `ResPartner.__annotations__['user_id']` — строка `'ResUsers'`, и `get_type_hints` упадёт с `NameError`, как в разделе 3.

### 8.5. Эксперимент: что видят mypy и pyright в Odoo-модели

Я положил исходники Odoo 19 рядом (в Odoo 19 `odoo` — namespace-пакет без `__init__.py`, а `odoo.fields`, `odoo.models`, `odoo.api` — пакеты-фасады над `odoo/orm`) и проверил такой файл:

```py
from odoo import fields, models
from odoo.addons.base.models.res_partner import ResPartner

class SaleNote(models.Model):
    _name = "x.sale.note"
    name = fields.Char()
    qty = fields.Integer()
    partner_id: ResPartner = fields.Many2one("res.partner")
    other_id = fields.Many2one("res.partner")

    def action(self) -> None:
        reveal_type(self.name)
        reveal_type(self.qty)
        reveal_type(self.partner_id)
        reveal_type(self.other_id)
        reveal_type(self.partner_id.user_id)
        reveal_type(self.search([]))
        reveal_type(self.env["res.partner"])
        reveal_type(self.mapped(lambda r: r.qty))
        self.qty = "abc"
```

| Выражение | mypy 2.4.1 | pyright 1.1.414 |
| --- | --- | --- |
| `self.name` | `str \| Literal[False]` | `str \| Literal[False]` |
| `self.qty` | `int` | `int \| str` (вывод учёл присваивание `"abc"`) |
| `self.partner_id` (аннотирован) | `ResPartner` | `ResPartner` |
| `self.other_id` (без аннотации) | `Any` | `BaseModel \| Unknown` |
| `self.partner_id.user_id` | `ResUsers` | `ResUsers` |
| `self.search([])` | `SaleNote` | `Self@SaleNote` |
| `self.env["res.partner"]` | `BaseModel` | `BaseModel` |
| `self.mapped(lambda r: r.qty)` | `list[int] \| BaseModel` | `list[int \| str] \| BaseModel` |
| строка `partner_id: ResPartner = fields.Many2one(...)` | **error \[assignment\]**: `"Many2one"` vs `"ResPartner"` | **error reportAssignmentType** |
| `self.qty = "abc"` | молчит | молчит |

Выводы:

1. Базовые поля **уже типизированы** через `Field[T]`: `Char` → `str | Literal[False]`, `Integer` → `int`.
2. `Many2one` без аннотации теряет comodel: `_Relational.__get__` переопределён без аннотации возврата (`fields_relational.py`, строка 42), отсюда `Any` у mypy и `Unknown` у pyright. Аннотация `partner_id: ResPartner` даёт IDE точный тип и цепочку `partner_id.user_id` → `ResUsers`.
3. Но сама эта аннотация **формально неверна**: объявленный тип атрибута класса — `ResPartner`, а присваивается дескриптор `Many2one`. Оба чекера ругаются. В Odoo такие строки работают как подсказка для IDE, их никто не прогоняет через mypy.
4. `env["res.partner"]` → просто `BaseModel`: имя модели — строка, и чекер не знает реестр (для этого нужен плагин, как у Django — `django-stubs`).
5. `self.qty = "abc"` пропущено: `Field.__set__(self, records, value)` не аннотирует `value` (строка 1808).
6. Прогон обычного (не strict) mypy на `odoo/orm/fields.py`, `models.py`, `types.py` с зависимостями: **635 ошибок в 64 файлах**. Первые места: `attr-defined` (265, например `"BaseModel" has no attribute "_get_model_defaults"`), `arg-type` (83), `assignment` (73), `union-attr` (64). `attr-defined` лидирует из-за архитектуры: методы приходят в модель через `_inherit` из других модулей при сборке реестра (урок #3, урок #10), а статический чекер видит только класс в файле.

### 8.6. Что из этого брать в свой Odoo-код

- **Аннотации в Odoo — документация для IDE и чекера**, и только. Рантайм-проверку значений полей делает ORM (`convert_to_cache`/`convert_to_column` у каждого поля), а не аннотации.
- В своих модулях можно и нужно аннотировать **сервисный код**: клиенты внешних API, парсеры, мапперы, утилиты. Это обычный Python, и он типизируется полностью: `def _prepare_invoice_vals(self, order: SaleOrder) -> ValuesType`.
- Для входящих данных (JSON-RPC-контроллер вебхука) рантайм-валидация на границе — ровно то, что делает pydantic. Но **Odoo 19 не зависит от pydantic** (в `requirements.txt` его нет), так что это лишняя зависимость в деплое сервера. План, как это сделать аккуратно, и модель payload вебхука платёжки — в практике модуля.
- Если хочешь, чтобы pydantic или `get_type_hints` читали аннотации, **не используй для этих типов `TYPE_CHECKING`**.

## 9. Итоговая шпаргалка

| Вопрос | Ответ |
| --- | --- |
| Проверяет ли Python типы? | Нет. Аннотация — выражение, его результат кладётся в `__annotations__`; локальные аннотации не хранятся вовсе |
| Где хранятся | функция: `__annotations__` (3.14: генерируется `__annotate__`); класс и модуль: словарь `__annotations__`; `name: str` без значения не создаёт атрибут |
| Байткод | 3.12 `MAKE_FUNCTION 4`; 3.13 `SET_FUNCTION_ATTRIBUTE 4`; класс `SETUP_ANNOTATIONS`  • `STORE_SUBSCR`; 3.14 `SET_FUNCTION_ATTRIBUTE 16 (annotate)` |
| Когда вычисляются | до 3.14 — при `def`/`class` (NameError сразу); 3.14 — при первом доступе; PEP 563 — никогда, хранится строка |
| `TYPE_CHECKING` | `False` в рантайме: импорт только для чекера, против циклов; в рантайме такие аннотации не вычислить |
| mypy / pyright | граф модулей → parse → semanal → checker; вывод, двунаправленный контекст, сужение (`binder.py`) |
| `Any` vs `object` vs `Unknown` | `Any` выключает проверку в обе стороны; `object` — супертип без операций; `Unknown` — неявный `Any` в pyright |
| Нетипизированный `def` | mypy тело не проверяет (нужен `--check-untyped-defs`), pyright проверяет и выводит return |
| Stubs | `.pyi` > inline с `py.typed` (PEP 561) > typeshed; mypy везёт только stdlib, pyright — 201 пакет stubs |
| pydantic v2 | при создании класса: аннотации → core schema → `SchemaValidator` (Rust); lax/strict; все ошибки с `loc`; присваивание и `model_construct` не валидируются |
| FastAPI | `inspect.signature` → path/query/body → pydantic → 422; то же → OpenAPI |
| Odoo 19 | `Field(Generic[T])`, `Char` = `str \| Literal[False]`, `search` → `Self`, `orm/types.py`; аннотации под `TYPE_CHECKING` — для IDE; mypy: 635 ошибок в ORM |

## Практическое задание

Без Odoo, Python 3.12+ и venv с `mypy`, `pyright` и `pydantic`. Цель — своими руками увидеть три слоя: рантайм, статический чекер и рантайм-валидатор на одном и том же коде.

1. **Рантайм.** Напиши модуль `ledger.py`: обычный класс `Move` (без `@dataclass`) с аннотациями `ref: str`, `amount: Decimal`, `partner: "Partner | None"` (класс `Partner` объяви **ниже**), функцию `post(move: Move, journal: str) -> int` и модульную переменную `DEFAULT_JOURNAL: str = "MISC"`. Выведи `__annotations__` функции, класса и модуля, а также `typing.get_type_hints(Move)` на 3.13 и 3.14. Затем перенеси `from decimal import Decimal` под `if TYPE_CHECKING:` с `from __future__ import annotations` и покажи, что именно сломалось. Покажи `dis` для `def post` на 3.13 и 3.14 и найди инструкции из раздела 2.
2. **Чекер.** Добавь три ошибки, которые интерпретатор пропустит: вызов `post(move, 42)`, `return None` из функции `-> int` и обращение `move.partner.name` без проверки на `None`. Добавь ещё одну **нетипизированную** функцию с явной ошибкой внутри. Прогони `mypy`, `mypy --strict`, `pyright` и `pyright` со строкой `# pyright: strict`. Составь таблицу: какая ошибка найдена каким режимом и почему (Any, check-untyped-defs, Unknown). Исправь ошибку с `None` через сужение и покажи `reveal_type` до и после.
3. **Валидатор.** Сделай `MoveIn(BaseModel)` с теми же полями (плюс `amount: Decimal = Field(gt=0)`, `state: Literal["draft", "posted"]`) и прогони три входа: корректный JSON через `model_validate_json`, JSON с `"amount": "12.50"` и `"state": "done"`, тот же вход в `strict=True`. Распечатай `e.errors()` (`loc`, `type`). Проверь, что `obj.amount = "abc"` проходит без `validate_assignment` и падает с ним.

Результат: таблица из пункта 2, вывод `get_type_hints` / `NameError` из пункта 1 и `errors()` из пункта 3. Отдельной строкой ответь: какие из найденных ошибок стоило бы ловить чекером, а какие — только валидатором на границе, и почему.

## Вопросы для самопроверки

1. «Python же не проверяет типы — зачем аннотации?» Ответь как на собеседовании: где аннотации хранятся в рантайме (функция, класс, модуль, локальные переменные), когда вычисляются на 3.13 и 3.14 и что видно в `dis`, сколько стоят при вызове функции, кто их потребители (чекер, pydantic, FastAPI/OpenAPI, `dataclass`). Почему `typing.get_type_hints` падает на коде с `TYPE_CHECKING`, и как это связано с аннотациями в `res_partner.py` Odoo 19?
2. Чем `Any` отличается от `object`, а у pyright — от `Unknown`? Почему mypy по умолчанию не нашёл ошибку в теле функции без аннотаций, а pyright нашёл? Что включает `--strict`? Откуда mypy берёт типы `psycopg2` и `requests`, что означает ошибка `import-untyped`, какие есть три способа её устранить и чем каждый грозит?
3. Опиши путь от `class Order(BaseModel)` до `ValidationError`: что происходит при создании класса и что при `model_validate`, где работает Rust, что такое lax и strict, чего pydantic по умолчанию **не** проверяет. Как FastAPI решает, что параметр — path, query или body? И практический вопрос: в Odoo-контроллере вебхука платёжки ты бы валидировал payload через pydantic, `TypedDict` + ручные проверки или как-то ещё? Назови аргументы за и против с учётом того, что Odoo 19 не зависит от pydantic.

## Источники

- [Annotations Best Practices (HOWTO)](https://docs.python.org/3/howto/annotations.html)
- [typing — Support for type hints (TYPE\_CHECKING, get\_type\_hints, reveal\_type, Any)](https://docs.python.org/3/library/typing.html)
- [Specification for the Python type system (typing.python.org)](https://typing.python.org/en/latest/spec/)
- [Typing spec: Distributing type information (stubs, py.typed)](https://typing.python.org/en/latest/spec/distributing.html)
- [PEP 3107 — Function Annotations](https://peps.python.org/pep-3107/)
- [PEP 483 — The Theory of Type Hints (gradual typing, Any)](https://peps.python.org/pep-0483/)
- [PEP 484 — Type Hints](https://peps.python.org/pep-0484/)
- [PEP 526 — Syntax for Variable Annotations](https://peps.python.org/pep-0526/)
- [PEP 561 — Distributing and Packaging Type Information](https://peps.python.org/pep-0561/)
- [PEP 563 — Postponed Evaluation of Annotations](https://peps.python.org/pep-0563/)
- [PEP 649 — Deferred Evaluation Of Annotations Using Descriptors](https://peps.python.org/pep-0649/)
- [PEP 749 — Implementing PEP 649](https://peps.python.org/pep-0749/)
- [mypy: Type inference and type annotations](https://mypy.readthedocs.io/en/stable/type_inference_and_annotations.html)
- [mypy: Type narrowing](https://mypy.readthedocs.io/en/stable/type_narrowing.html)
- [mypy: Dynamically typed code (Any, untyped defs)](https://mypy.readthedocs.io/en/stable/dynamic_typing.html)
- [mypy: The mypy command line (--strict, --check-untyped-defs)](https://mypy.readthedocs.io/en/stable/command_line.html)
- [mypy: Running mypy and managing imports (missing imports, stubs)](https://mypy.readthedocs.io/en/stable/running_mypy.html)
- [mypy: Stub files](https://mypy.readthedocs.io/en/stable/stubs.html)
- [mypy: Annotation issues at runtime (TYPE\_CHECKING, future annotations)](https://mypy.readthedocs.io/en/stable/runtime_troubles.html)
- [mypy: Using mypy with an existing codebase](https://mypy.readthedocs.io/en/stable/existing_code.html)
- [Pyright: Configuration (typeCheckingMode)](https://microsoft.github.io/pyright/#/configuration)
- [Pyright: Type inference (Unknown, call-site return type inference)](https://microsoft.github.io/pyright/#/type-inference)
- [typeshed](https://github.com/python/typeshed)
- [Pydantic: Architecture (core schema, pydantic-core)](https://docs.pydantic.dev/latest/internals/architecture/)
- [Pydantic: Models](https://docs.pydantic.dev/latest/concepts/models/)
- [Pydantic: Strict Mode](https://docs.pydantic.dev/latest/concepts/strict_mode/)
- [Pydantic: Conversion Table](https://docs.pydantic.dev/latest/concepts/conversion_table/)
- [Pydantic: Type Adapter](https://docs.pydantic.dev/latest/concepts/type_adapter/)
- [FastAPI: Python Types Intro](https://fastapi.tiangolo.com/python-types/)
- [FastAPI: Query Parameters and String Validations (Annotated)](https://fastapi.tiangolo.com/tutorial/query-params-str-validations/)
- [odoo/orm/types.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/orm/types.py)
- [odoo/orm/fields.py (ветка 19.0): Field(Generic\[T\]), ](https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py)[**get**](https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py)
- [odoo/orm/models.py (ветка 19.0): search/create/browse -> Self, mapped overloads](https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py)
- [odoo/addons/base/models/res\_partner.py (ветка 19.0): аннотации полей под TYPE\_CHECKING](https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/res_partner.py)
- [ruff.toml в Odoo 19.0](https://github.com/odoo/odoo/blob/19.0/ruff.toml)
