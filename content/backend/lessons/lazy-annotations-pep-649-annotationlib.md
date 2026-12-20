---
title: Ленивые аннотации в Python 3.14 — PEP 649, PEP 749 и annotationlib
slug: lazy-annotations-pep-649-annotationlib
direction: backend
module: typing-data-models
order: 350
level: advanced
kind: lesson
est_minutes: 25
summary: 'Отложенное вычисление аннотаций в Python 3.14: PEP 649 и PEP 749, __annotate__, форматы annotationlib и что меняется для from __future__ import annotations.'
outcomes:
- Три эпохи аннотаций
- Что генерирует компилятор 3.14
- Форматы и «фейковые» globals
- API annotationlib против typing и inspect
prerequisites: []
tags:
- python
- typing
- annotations
- pep-649
applies_to:
- python-3.13
- odoo-19
sources:
- title: PEP 649 — Deferred Evaluation Of Annotations Using Descriptors
  url: https://peps.python.org/pep-0649/
- title: PEP 749 — Implementing PEP 649
  url: https://peps.python.org/pep-0749/
- title: PEP 563 — Postponed Evaluation of Annotations (Superseded)
  url: https://peps.python.org/pep-0563/
- title: annotationlib — Functionality for introspecting annotations (docs.python.org)
  url: https://docs.python.org/3/library/annotationlib.html
- title: Annotations Best Practices (docs.python.org HOWTO)
  url: https://docs.python.org/3/howto/annotations.html
- title: What's New In Python 3.14 — PEP 649 & PEP 749, Changes in annotations
  url: https://docs.python.org/3/whatsnew/3.14.html
- title: inspect — get_annotations, signature(annotation_format=...)
  url: https://docs.python.org/3/library/inspect.html
- title: typing — get_type_hints, ForwardRef
  url: https://docs.python.org/3/library/typing.html
status: published
updated: 2026-12-20
lang: ru
---

Модуль 1.5 · типизация и модели данных, урок 7: три эпохи аннотаций (eager → PEP 563 → PEP 649/749) и почему строки сломали pydantic, `dataclasses` и FastAPI; что компилятор CPython 3.14 генерирует вместо словаря (`__annotate__(format)`, `__annotate_func__`, `__classdict__`, `__conditional_annotations__`) и как `__annotations__` стал кэширующим дескриптором; форматы `VALUE`, `VALUE_WITH_FAKE_GLOBALS`, `FORWARDREF`, `STRING` и трюк с «фейковыми» globals; `annotationlib.get_annotations`, `ForwardRef.evaluate`, `call_annotate_function`, `get_annotate_from_class_namespace` против `typing.get_type_hints` и `inspect.get_annotations`; метаклассы и `cls.__dict__`; `from __future__ import annotations` в 3.14; и что из этого реально касается `MetaModel` и кода Odoo 19 · \~25 минут

В [Урок #29: зачем аннотации — \_\_annotations\_\_ в рантайме, mypy и pyright, рантайм-валидация в pydantic и FastAPI](/directions/backend/lessons/annotations-mypy-pyright-pydantic/) мы увидели в `dis`, что на 3.14 аннотации функции превращаются в отдельную функцию `__annotate__`, и что `TYPE_CHECKING` + `from __future__ import annotations` дают аннотации «только для чекера», на которых `get_type_hints` падает с `NameError`. Тогда я обещал вернуться к форматам и `annotationlib`, и сегодня мы разберём механизм до конца: что именно лежит в пространстве имён класса, когда и с какими globals выполняется `__annotate__`, откуда берутся `ForwardRef`, почему метакласс, написанный «как в учебнике» (наш мини-ORM из [Урок #7: практикум — мини-ORM на дескрипторах](/directions/backend/lessons/mini-orm-on-descriptors/) и метаклассы из [Урок #8: как рождается класс — метаклассы, prepare и init_subclass](/directions/backend/lessons/metaclasses-class-creation/)), на 3.14 молча видит ноль полей, и что это значит для Odoo, у которого `MAX_PY_VERSION = (3, 14)`. На собеседованиях здесь спрашивают: «что такое PEP 649 и чем он лучше PEP 563», «как прочитать аннотации класса правильно» и «почему `from __future__ import annotations` ломал pydantic». После урока ты ответишь через механизм, а не через лозунги.

Окружение: CPython **3.12.16, 3.13.5, 3.14.10**. Odoo — ветка 19.0, коммит `c647cc9`: `git grep` по всему дереву (ядро и `addons/`), а рантайм-проверки — импортом `odoo.orm.models` на 3.14. Весь вывод ниже — из реальных прогонов, файлы экспериментов лежат рядом с уроком.

## 1. Три эпохи аннотаций

### Eager: аннотация — обычный код, выполняемый на `def`

До 3.14 (без future-импорта) аннотации вычисляются **сразу**: при выполнении `def` или тела класса. Один и тот же файл на трёх версиях:

```py
class Node:
    next: Node | None = None        # ссылка на ещё не созданный класс

def f(x: Undefined) -> int: ...     # имени нет вообще

calls = []
def side(n): calls.append(n); return int
def g(x: side("g")): pass
print("after def g, calls =", calls)
g.__annotations__; g.__annotations__
print("after 2x access, calls =", calls)
```

```txt
3.12.16 / 3.13.5                          3.14.10
NameError: name 'Node' is not defined     class Node ok {'next': __main__.Node | None}
NameError: name 'Undefined' is not ...    def f ok;  f.__annotations__ -> NameError
after def g, calls = ['g']                after def g, calls = []
after 2x access, calls = ['g']            after 2x access, calls = ['g']
```

Три следствия eager-модели: forward reference требует кавычек (`next: "Node | None"`), сломанная аннотация ломает **импорт модуля**, а цена вычисления платится при каждом импорте, даже если аннотации никто не читает. На 3.14 всё наоборот: `def` проходит, ошибка всплывает только при чтении, а вычисление происходит **один раз** — второе чтение берёт кэш (`calls` не вырос).

### PEP 563: аннотации-строки

PEP 563 (Python 3.7, `from __future__ import annotations`) решил первые две проблемы радикально: компилятор вообще не вычисляет аннотации, а кладёт в `__annotations__` их **исходный текст**. Чекерам это идеально, рантайм-потребителям — нет: строку надо `eval`-ить, а для `eval` нужны правильные globals и locals. Проверим на трёх версиях (вывод одинаковый):

```py
from __future__ import annotations
import dataclasses, typing

def make():
    class Local: pass
    def h(a: Local) -> Local: ...
    return h
h = make()
print(h.__annotations__)
typing.get_type_hints(h)

@dataclasses.dataclass
class D:
    x: int
    y: typing.ClassVar[int] = 0
    z: dataclasses.InitVar[int] = 0
    w: ClassVar[int] = 0            # ClassVar не импортирован по имени!
print([(f.name, f.type) for f in dataclasses.fields(D)])
```

```txt
{'a': 'Local', 'return': 'Local'}
get_type_hints NameError: name 'Local' is not defined
[('x', 'int'), ('w', 'ClassVar[int]')]
```

Здесь видны обе болезни PEP 563:

- **Локальные имена потеряны.** Строка `'Local'` не помнит, что `Local` жил в замыкании `make()`. `get_type_hints` берёт globals модуля — и падает. Ровно так ломались pydantic-модели и FastAPI-зависимости, объявленные внутри функций (фабрики, тесты): по строке тип не восстановить. В PEP 649 это сформулировано прямо: строковые аннотации не позволяют ссылаться на локальные и свободные переменные, а объект класса **не хранит ссылку на свои globals** — их приходится искать через `sys.modules[cls.__module__]`.
- **Обёртки вынуждены угадывать по тексту.** `dataclass` не может вычислять аннотации (это медленно и может упасть), поэтому для строк он распознаёт `ClassVar` и `InitVar` **регуляркой по тексту** с проверкой, что имя в модуле действительно ссылается на `typing`/`dataclasses`. `typing.ClassVar[int]` и `dataclasses.InitVar[int]` распознаны, а `ClassVar[int]` без импорта имени — нет, и `w` молча стал полем `__init__`. Без future-импорта тот же класс просто упал бы с `NameError` на `ClassVar`.

История выбора: PEP 563 планировался как будущее поведение по умолчанию, но именно из-за рантайм-потребителей этого так и не случилось — в разделе Resolution PEP 563 теперь написано, что он «never became the default behaviour» и заменён отложенным вычислением по PEP 649 и PEP 749 (статус PEP 563 — **Superseded**). PEP 649 (Larry Hastings) предложил третий путь: не вычислять сразу, но и не превращать в строку, а **сохранить код**, который вычислит аннотации, когда они понадобятся. PEP 749 (Jelle Zijlstra) уточнил реализацию: модуль `annotationlib`, формат `VALUE_WITH_FAKE_GLOBALS`, поведение метаклассов, обёрток и условных аннотаций, план для future-импорта. Оба PEP — **Final**, Python-Version 3.14.

## 2. Что генерирует компилятор 3.14

Скомпилируем модуль из трёх аннотированных объектов и посмотрим `dis` (сокращено, но инструкции реальные):

```py
x: int = 1
def f(a: int, b: "str") -> list[int]: ...
class C:
    y: Undefined
```

```txt
  2   LOAD_CONST   (<code object __annotate__ ... line 2>)   # модуль
      MAKE_FUNCTION
      STORE_NAME   __annotate__
      BUILD_SET 0
      STORE_NAME   __conditional_annotations__
      ...
  3   LOAD_CONST   (<code object __annotate__ ... line 3>)   # функция f
      MAKE_FUNCTION
      LOAD_CONST   (<code object f ...>)
      MAKE_FUNCTION
      SET_FUNCTION_ATTRIBUTE  16 (annotate)

Disassembly of <code object __annotate__ ... line 3>:
      LOAD_FAST_BORROW  0 (format)
      LOAD_SMALL_INT    2
      COMPARE_OP        132 (>)
      POP_JUMP_IF_FALSE L1
      LOAD_COMMON_CONSTANT 1 (NotImplementedError)
      RAISE_VARARGS 1
  L1: LOAD_CONST 'a'; LOAD_GLOBAL int; LOAD_CONST 'b'; LOAD_CONST 'str'
      LOAD_CONST 'return'; LOAD_GLOBAL list; LOAD_GLOBAL int; BINARY_OP 26 ([])
      BUILD_MAP 3
      RETURN_VALUE

Disassembly of <code object C ...>:            # тело класса
      LOAD_LOCALS
      STORE_DEREF   0 (__classdict__)
      LOAD_FAST_BORROW 0 (__classdict__); BUILD_TUPLE 1
      LOAD_CONST    (<code object __annotate__ ... line 4>)
      MAKE_FUNCTION
      SET_FUNCTION_ATTRIBUTE 8 (closure)
      STORE_NAME    4 (__annotate_func__)

Disassembly of <code object __annotate__ ... line 4>:
      ... тот же пролог format > 2 ...
      LOAD_DEREF    1 (__classdict__)
      LOAD_FROM_DICT_OR_GLOBALS 0 (Undefined)
```

Что из этого важно:

- **Для функции** при `def` создаются два объекта-функции, но выполняется только `MAKE_FUNCTION`: тело `__annotate__` не запускается. `SET_FUNCTION_ATTRIBUTE 16` кладёт его в `f.__annotate__`. Строковая аннотация `"str"` так и остаётся константой-строкой — PEP 649 кавычки не снимает.
- **Пролог `format > 2 → NotImplementedError`.** Сгенерированная функция поддерживает только форматы `1` (`VALUE`) и `2` (`VALUE_WITH_FAKE_GLOBALS`); на `FORWARDREF` (3) и `STRING` (4) она честно отвечает `NotImplementedError`. Остальное делает `annotationlib` (раздел 3).
- **Для класса** функция замыкается на ячейку `__classdict__` и ищет имена инструкцией `LOAD_FROM_DICT_OR_GLOBALS`: сначала в словаре класса, потом в globals модуля — та же семантика, что у eager-аннотаций в теле класса ([Урок #21: области видимости LEGB, замыкания и позднее связывание](/directions/backend/lessons/scopes-legb-closures-late-binding/): тело класса — не замыкающая область, но `__annotate__` получает к нему доступ через специальную ячейку). И кладётся она в namespace под именем **`__annotate_func__`**, а не `__annotate__` — к этому вернёмся в разделе 5.
- **Для модуля** появляются `__annotate__` и множество `__conditional_annotations__`: каждая аннотация, выполнившаяся в `if`/`try`, добавляет в него свой индекс, а `__annotate__` перед каждой аннотацией проверяет `CONTAINS_OP`. Это решение PEP 749 для паттерна SQLAlchemy `if TYPE_CHECKING: attr: SpecialType` — в `__annotations__` попадают только реально «выполненные» ветки:

```py
class Cond:
    if sys.platform == "win32":
        w: int
    else:
        l: str
# Cond.__annotations__ -> {'l': <class 'str'>}
```

### Ловушка «живого» словаря класса

`__classdict__` — это словарь **созданного класса**, и читается он в момент вычисления, а не в момент строки с аннотацией. Это меняет семантику:

```py
from datetime import date
class Event:
    start: date               # аннотация без значения
    date = "2026-12-11"       # ниже в теле класса появилось имя date
```

```txt
3.12.16 Event.__annotations__: {'start': <class 'datetime.date'>}
3.13.5  Event.__annotations__: {'start': <class 'datetime.date'>}
3.14.10 Event.__annotations__: {'start': '2026-12-11'}
```

Ещё глубже: подменим namespace в метаклассе и присвоим атрибут классу после создания.

```py
class Meta(type):
    def __new__(mcs, name, bases, ns):
        ns["Tag"] = "from-metaclass-ns"         # подмена в ns ДО type.__new__
        cls = super().__new__(mcs, name, bases, ns)
        ns["Late"] = "ns-after-new"             # ns после создания класса
        return cls
Tag, Late = int, float
class M(metaclass=Meta):
    a: Tag
    b: Late
M.Late = "setattr-on-class"
# get_annotations(M) -> {'a': 'from-metaclass-ns', 'b': 'setattr-on-class'}
```

`type.__new__` копирует namespace в новый `__dict__` и перенаправляет ячейку `__classdict__` на него. Поэтому `__annotate__` видит всё, что метакласс положил в `ns` до `super().__new__`, и всё, что потом сделали через `setattr` на классе, но не изменения старого `ns`. Для ORM, который в метаклассе заменяет атрибуты дескрипторами или потом добавляет поля через `setattr` (Odoo делает именно это для `create_uid`/`write_date`), это значит: если имя поля совпадает с именем типа из аннотации, ленивая аннотация вычислится **в дескриптор**.

### `__annotations__` — кэширующий дескриптор

```txt
f.__annotations__            -> NameError (Missing)        # ошибка не кэшируется
class Missing: pass
a1 = f.__annotations__; a2 = f.__annotations__
cached: True                                                # a1 is a2
f.__annotations__ = {"z": int}  -> f.__annotate__ is None   # присваивание сбрасывает annotate
del g.__annotations__           -> g.__annotate__ is None, g.__annotations__ == {}
```

У функции и модуля результат кэшируется во внутреннем поле; у класса — в словаре класса под внутренним именем `__annotations_cache__` (увидим в разделе 5). Отсюда практическое правило: `__annotations__` — это **результат** вызова `__annotate__(VALUE)`, а первоисточник теперь `__annotate__`. Если ты пишешь обёртку, которая подменяет аннотации, подменяй `__annotate__` (или присваивай `__annotations__` целиком — тогда `__annotate__` станет `None`, и `FORWARDREF`/`STRING` будут работать уже от готового словаря).

Ещё два следствия ленивости, которые ловят на ревью:

```txt
class U:
    z: Nope
hasattr(U, '__annotations__')   -> NameError! (hasattr ловит только AttributeError)
P().__annotations__             3.12/3.13: {'name': <class 'str'>}   3.14: AttributeError
```

Доступ к аннотациям класса через **экземпляр** работал случайно и в 3.14 убран (What's New прямо называет это «undocumented and accidental»).

## 3. Форматы и «фейковые» globals

`annotationlib.Format` — `IntEnum` из четырёх значений:

| Формат | Значение | Что возвращает | Кто реализует |
| --- | --- | --- | --- |
| `VALUE` | 1 | настоящие объекты; неизвестное имя → `NameError` | сам `__annotate__` |
| `VALUE_WITH_FAKE_GLOBALS` | 2 | то же, но функция обещает работать с подменёнными globals | сам `__annotate__`; только для внутреннего использования |
| `FORWARDREF` | 3 | настоящие объекты, а вместо неизвестных имён — `ForwardRef` | `annotationlib` поверх формата 2 |
| `STRING` | 4 | строки, похожие на исходник | `annotationlib` поверх формата 2 |

Вызовем сгенерированный `__annotate__` напрямую:

```py
def f(a: int, b: Undefined, c: list[Missing] | None = None) -> "str": ...
```

```txt
f.__annotate__(VALUE)                      -> NameError name 'Undefined' is not defined
f.__annotate__(VALUE_WITH_FAKE_GLOBALS)    -> NameError name 'Undefined' is not defined
f.__annotate__(FORWARDREF)                 -> NotImplementedError
f.__annotate__(STRING)                     -> NotImplementedError
get_annotations(f, format=FORWARDREF) -> {'a': <class 'int'>,
    'b': ForwardRef('Undefined', owner=<function f>),
    'c': list[ForwardRef('Missing', owner=<function f>)] | None, 'return': 'str'}
get_annotations(f, format=STRING)     -> {'a': 'int', 'b': 'Undefined',
    'c': 'list[Missing] | None', 'return': 'str'}
```

Как `annotationlib` получает `FORWARDREF` и `STRING` у функции, которая их не умеет? Это видно в `Lib/annotationlib.py`, функция `call_annotate_function`:

1. Сначала честно вызывает `annotate(format)`. Если не `NotImplementedError` — возвращает результат (так работают «рукописные» `__annotate__`, которые сами умеют все форматы).
2. Для **STRING** создаёт **новую функцию из того же байткода**: `types.FunctionType(annotate.__code__, globals, closure=...)`, где `globals` — пустой `_StringifierDict`. На любое имя он возвращает объект `_Stringifier`, который переопределяет все dunder-операции (`__getitem__`, `__or__`, `__getattr__`, `__call__` …) и запоминает выражение. Ячейки замыкания (в том числе `__classdict__`) тоже подменяются на `_Stringifier`. Функция вызывается с форматом `VALUE_WITH_FAKE_GLOBALS`, и из «записанных» выражений собираются строки.
3. Для **FORWARDREF** namespace — это `{**builtins, **globals}` модуля: известные имена дают настоящие объекты, неизвестные — `_Stringifier`, а в конце все созданные `_Stringifier` «превращаются» в `ForwardRef` присваиванием `__class__` (метод `transmogrify`: у классов одинаковые слоты именно для этого). Если вычисление всё равно упало (например, `int + _Stringifier`), делается второй проход вообще без globals.

Отсюда понятен смысл формата 2. Сгенерированный компилятором код безопасно выполнять с чужими globals, а рукописный `__annotate__` — нет (он может делать что угодно). PEP 649 хотел пометить «безопасный» код флагом в `co_flags`; PEP 749 вместо флага ввёл формат `VALUE_WITH_FAKE_GLOBALS`: функция, которая его не поддерживает, бросает `NotImplementedError`, и `annotationlib` откатывается на `VALUE` (для `STRING` — `annotations_to_string(annotate(VALUE))`, проверка добавлена по gh-138764):

```py
def custom(format, /):
    if format == Format.VALUE: return {"x": int}
    raise NotImplementedError
call_annotate_function(custom, Format.STRING)      # {'x': 'int'}
call_annotate_function(custom, Format.FORWARDREF)  # {'x': <class 'int'>}
```

Две детали, которые легко не заметить:

- **`STRING` — это реконструкция, а не исходник.** Строка собирается из того, что реально выполнил байткод, после оптимизатора:

```txt
def s(a: list[  int ]|None, b: 1+2, c: f"x{1}" if True else 0): ...
get_annotations(s, format=STRING) -> {'a': 'list[int] | None', 'b': '3', 'c': 'x1'}
```

Пробелы нормализованы, `1+2` свёрнуто в `3`, ветка `if True` выбрана компилятором. Для документации и сообщений об ошибках этого достаточно, для «исходного текста» — нет.

- **Замыкания работают.** Там, где PEP 563 терял локальные имена, `__annotate__` — настоящее замыкание:

```py
def make():
    T = int
    def f(x: T, y: U) -> T: ...
    return f
# FORWARDREF: {'x': <class 'int'>, 'y': ForwardRef('U', owner=<function make.<locals>.f>), 'return': <class 'int'>}
# STRING:     {'x': 'T', 'y': 'U', 'return': 'T'}
# f.__annotate__.__code__.co_freevars == ('T',)
```

## 4. API `annotationlib` против `typing` и `inspect`

### `get_annotations(obj, *, globals=None, locals=None, eval_str=False, format=Format.VALUE)`

Единственный правильный способ прочитать аннотации функции, класса или модуля в 3.14. Он берёт **собственные** аннотации объекта (без MRO), не путается с метаклассами (раздел 5), для `format=VALUE` использует кэш `__annotations__`, для остальных форматов зовёт `__annotate__` через `call_annotate_function`. `eval_str=True` вычисляет строки — то есть аннотации из PEP 563 и строки в кавычках — в globals модуля объекта; на не-аннотируемом объекте — `TypeError: 42 does not have annotations`.

### `ForwardRef` и `ForwardRef.evaluate`

```txt
ref = get_annotations(f, format=FORWARDREF)["b"]
type(ref)                -> <class 'annotationlib.ForwardRef'>
ref.__forward_arg__      -> 'Undefined'
ref.evaluate()           -> NameError: name 'Undefined' is not defined
class Undefined: pass
ref.evaluate()           -> <class '__main__.Undefined'>          # owner запомнил globals f
ForwardRef("Q").evaluate(locals={"Q": int})            -> <class 'int'>
ForwardRef("list[T]").evaluate(globals={"T": str})     -> list[str]
ForwardRef("Nope").evaluate(format=Format.FORWARDREF)  -> ForwardRef('Nope')
typing.ForwardRef is annotationlib.ForwardRef          -> True
```

`ForwardRef` хранит **owner** (функцию, класс или модуль, откуда он пришёл) и флаг `is_class`, поэтому `evaluate()` без аргументов знает, где искать имя. Это прямое лекарство от болезни PEP 563 «строка не помнит свой контекст». У `evaluate` есть `globals`, `locals`, `type_params`, `owner` и `format` — с `format=FORWARDREF` он возвращает сам себя вместо исключения.

Обрати внимание на гранулярность: в `c: list[Missing] | None` настоящий `list` вычислился, и `ForwardRef` получил только `Missing`; а в классе, где **оба** имени неизвестны (`parent: Partner | None` внутри тела `Partner`), получается один `ForwardRef('Partner | None')` на всё выражение — операция `|` над двумя `_Stringifier` даёт новый `_Stringifier`.

### Остальное

- `call_annotate_function(annotate, format, *, owner=None)` — вызвать «голую» annotate-функцию в любом формате (её используют `get_annotations`, `dataclasses` и метаклассы). `VALUE_WITH_FAKE_GLOBALS` снаружи запрещён: `ValueError: ... for internal use only`.
- `get_annotate_from_class_namespace(ns)` — достать annotate-функцию из **namespace строящегося класса** в метаклассе. Внутри — `ns["__annotate__"]`, а если ключа нет, то `ns.get("__annotate_func__")`. Сегодня компилятор кладёт второе, но читать ключ руками не надо: имя внутреннее.
- `annotations_to_string(d)` и `type_repr(obj)` — превратить готовые объекты в строки (`{'a': 'list[int]', 'b': 'int | None'}`).

### `typing.get_type_hints` и `inspect.get_annotations`

```py
class Base:
    a: int
class Sub(Base):
    b: Annotated[str, "meta"]
def g(x: "int", y: int = None) -> None: ...
```

```txt
get_annotations(Sub)                         {'b': typing.Annotated[str, 'meta']}
get_type_hints(Sub)                          {'a': <class 'int'>, 'b': <class 'str'>}
get_type_hints(Sub, include_extras=True)     {'a': <class 'int'>, 'b': typing.Annotated[str, 'meta']}
get_annotations(g)                           {'x': 'int', 'y': <class 'int'>, 'return': None}
get_type_hints(g)                            {'x': <class 'int'>, 'y': <class 'int'>, 'return': <class 'NoneType'>}
get_annotations(g, eval_str=True)            {'x': <class 'int'>, 'y': <class 'int'>, 'return': None}
inspect.get_annotations is annotationlib.get_annotations   True
get_type_hints(U, format=Format.FORWARDREF)  {'z': ForwardRef('Nope', is_class=True, owner=<class 'U'>)}
```

- `get_annotations` — «сырые» аннотации **одного** объекта, ничего не нормализует.
- `get_type_hints` — интерпретация для типизации: сливает аннотации по **MRO**, вычисляет все строки, `None` превращает в `NoneType`, срезает `Annotated` без `include_extras=True`. В 3.14 у неё появился параметр `format`, а `typing.ForwardRef` стал тем же классом, что и в `annotationlib`.
- `inspect.get_annotations` в 3.14 — это **тот же объект**, что `annotationlib.get_annotations` (появился в 3.10 как «правильный» способ чтения из Annotations HOWTO).
- `inspect.signature(obj, annotation_format=Format.VALUE)` ([Урок #22: Аргументы функций — изменяемый default, / и *, inspect.signature](/directions/backend/lessons/function-arguments-defaults-signature/)) по умолчанию **вычисляет** аннотации: даже если тебе нужны только `.parameters`, неразрешимая аннотация даст `NameError`. Это понадобится в разделе 7.

## 5. Метаклассы и `cls.__dict__`

### Старая утечка: аннотации метакласса

«Annotations best practices» для Python 3.9 и старше советует для классов читать `cls.__dict__.get('__annotations__', None)`, а не `cls.__annotations__`, и этот совет по инерции живёт во многих библиотеках и метаклассах. Причина — поиск атрибута на классе идёт и через его метакласс, и на 3.10–3.13 это всё ещё бьёт:

```py
class Meta(type):
    registry: dict        # аннотация НА МЕТАКЛАССЕ (как MetaModel в Odoo)
class Model(metaclass=Meta):
    pass                  # своих аннотаций нет
```

```txt
                           3.12.16 / 3.13.5            3.14.10
Model.__annotations__      {'registry': <class 'dict'>}  {}
Model.__dict__ annot keys  []                          []
Field(Model): name: str
Field.__dict__ annot keys  ['__annotations__']         ['__annotate_func__']
Field.__dict__.get('__annotations__')  {'name': str}   None
Field.__annotations__      {'name': <class 'str'>}     {'name': <class 'str'>}
```

На 3.12/3.13 `Model.__annotations__` вернул **аннотации метакласса**: `type.__getattribute__` нашёл обычный словарь `Meta.__dict__['__annotations__']` раньше, чем дескриптор `type.__dict__['__annotations__']` (не-данные из метакласса проигрывают только атрибутам самого класса и его MRO, а их нет). PEP 749 в разделе «Pre-existing bugs» разбирает именно этот класс ошибок и в 3.14 решает его так: и annotate-функция, и кэш хранятся в словаре класса под **внутренними** именами (`__annotate_func__`, `__annotations_cache__`), которые не мешают дескрипторам на `type`.

Но цена — старый совет «читай `cls.__dict__`» в 3.14 больше не работает:

```txt
class Y: a: int
Y.__dict__ keys:  ['__annotate_func__']
Y.__dict__['__annotations__'] -> KeyError
Y.__annotations__
after access:     ['__annotate_func__', '__annotations_cache__']
```

В HOWTO для 3.14 так и написано: `cls.__dict__.get('__annotations__', None)` «may therefore return None even when the class has annotations». What's New 3.14 формулирует правило явно: не читать аннотации из словаря пространства имён типа, а использовать `annotationlib.get_annotate_from_class_namespace()` во время построения класса и `annotationlib.get_annotations()` после.

### Метакласс, написанный «как раньше», молча видит ноль полей

Это главный практический удар по мини-ORM из [Урок #7: практикум — мини-ORM на дескрипторах](/directions/backend/lessons/mini-orm-on-descriptors/) и любым «моделям на аннотациях»:

```py
class Meta(type):
    def __new__(mcs, name, bases, ns):
        keys = [k for k in ns if 'annot' in k]
        old_style = ns.get('__annotations__', {})
        ...
class Model(metaclass=Meta):
    name: str
    age: int = 0
```

```txt
3.12.16 / 3.13.5  ns keys: ['__annotations__']   ns.get('__annotations__'): {'name': str, 'age': int}
3.14.10           ns keys: ['__annotate_func__'] ns.get('__annotations__'): {}
```

Ни ошибки, ни предупреждения: на 3.14 такой метакласс просто не найдёт ни одного поля. Правильный вариант — достать annotate-функцию и вызвать её в формате, который не падает на ещё не созданных классах:

```py
from annotationlib import Format, get_annotate_from_class_namespace, call_annotate_function

class Meta2(type):
    def __new__(mcs, name, bases, ns):
        ann = get_annotate_from_class_namespace(ns)
        ns['_fields'] = call_annotate_function(ann, Format.FORWARDREF) if ann else {}
        return super().__new__(mcs, name, bases, ns)

class Partner(metaclass=Meta2):
    parent: Partner | None      # без кавычек: класса Partner ещё нет
    company: Company            # Company объявлен ниже
```

```txt
Meta2 fields (FORWARDREF): {'parent': ForwardRef('Partner | None'), 'company': ForwardRef('Company')}
class Company: pass
later VALUE: {'parent': __main__.Partner | None, 'company': <class '__main__.Company'>}
```

В `__new__` нельзя звать `VALUE`: класса ещё нет, и ссылка на самого себя гарантированно упадёт. Типичный паттерн для ORM: в `__new__` брать **имена** (`FORWARDREF` или `STRING`), а типы разрешать лениво — при первом использовании или в отдельной фазе «setup» (как `_setup_fields` в `odoo/orm/model_classes.py`, который Odoo вызывает, когда все классы модели уже собраны).

И обратный случай — метакласс, который сам кладёт `ns['__annotations__']`, создаёт противоречие:

```txt
X.__annotations__            {'injected': <class 'int'>}
X.__annotate__(VALUE)        {'real': <class 'str'>}
get_annotations(X)           {'injected': <class 'int'>}
get_annotations(X, STRING)   {'real': 'str'}
```

Если подменяешь аннотации в метаклассе — подменяй и `__annotate__` (или удаляй его), иначе разные форматы вернут разные данные.

## 6. `from __future__ import annotations` в 3.14, `dataclasses`, `functools.wraps`

### Future-импорт: работает как раньше

```py
from __future__ import annotations
def q(a: int, b: Undefined): pass
class K:
    x: int
```

```txt
q.__annotate__(1)                          {'a': 'int', 'b': 'Undefined'}
get_annotations(q, format=FORWARDREF)      {'a': 'int', 'b': 'Undefined'}
K.__dict__ annot keys                      ['__annotations__']
dis q.__annotate__:  ... LOAD_CONST 'a'; LOAD_CONST 'int'; LOAD_CONST 'b'; LOAD_CONST 'Undefined'; BUILD_MAP 2
python3.14 -W error::DeprecationWarning    no DeprecationWarning
```

С future-импортом у функции **всё равно** есть `__annotate__` (тот же пролог `format > 2`), но он возвращает строки при любом формате. А в namespace класса лежит готовый словарь `__annotations__` со строками, а не `__annotate_func__` — поэтому старые метаклассы, читающие `ns['__annotations__']`, на 3.14 под future-импортом продолжают работать. Это сознательное решение PEP 749: сделать импорт no-op уже в 3.14 отвергли, потому что сломался бы код, который под future-импортом использует forward references и **сразу** вычисляет аннотации в метаклассе или декораторе (пример из PEP — тогдашний `typing_extensions.TypedDict`).

План из PEP 749 и What's New 3.14: в 3.14 поведение не меняется; после окончания поддержки 3.13 (последней версии без PEP 649; What's New называет 2029 год) импорт начнёт давать `DeprecationWarning` при компиляции, а не раньше чем через два релиза после этого — `SyntaxError`, как у любого неизвестного future. What's New уже называет его deprecated, но предупреждения пока нет (проверено выше).

### `dataclasses` на 3.14

```py
@dataclasses.dataclass
class Order:
    lines: list[Line]            # Line и Partner объявлены НИЖЕ, без кавычек
    partner: Partner | None = None
```

```txt
fields: [('lines', list[ForwardRef('Line', is_class=True, owner=<class 'Order'>)]),
         ('partner', ForwardRef('Partner | None', is_class=True, owner=<class 'Order'>))]
get_annotations(Order.__init__, format=STRING)  {'lines': 'list[Line]', 'partner': 'Partner | None', 'return': 'None'}
get_annotations(Order.__init__)                 NameError: name 'Line' is not defined
class Line: pass; class Partner: pass
get_annotations(Order.__init__)                 {'lines': list[__main__.Line], 'partner': __main__.Partner | None, 'return': None}
get_type_hints(Order)                           {'lines': list[__main__.Line], 'partner': __main__.Partner | None}
Order(lines=[])                                 Order(lines=[], partner=None)
```

`dataclass` читает аннотации через `get_annotations(cls, format=FORWARDREF)` (в `Lib/dataclasses.py` прямо так), поэтому forward references без кавычек работают. Цена, описанная в PEP 749 («Behavior of dataclass field types»): `Field.type` навсегда остаётся тем, что было на момент декорирования, — `ForwardRef` внутри. Повторно вычислить можно `ForwardRef.evaluate()` или `get_type_hints(Order)`. Сгенерированный `__init__` получает собственный `__annotate__`, поэтому его аннотации тоже ленивые.

### `functools.wraps` копирует `__annotate__`

```txt
3.12/3.13 WRAPPER_ASSIGNMENTS: ('__module__', '__name__', '__qualname__', '__doc__', '__annotations__', '__type_params__')
3.14      WRAPPER_ASSIGNMENTS: ('__module__', '__name__', '__qualname__', '__doc__', '__annotate__', '__type_params__')
```

Декоратор из [Урок #23: декораторы с параметрами, functools.wraps, декоратор-класс и \_\_get\_\_](/directions/backend/lessons/decorators-with-params-wraps/) на 3.14 больше не вычисляет аннотации обёрнутой функции в момент декорирования: копируется функция, а словарь `wrapper.__annotations__` строится из неё при первом чтении. Если твой декоратор раньше писал `wrapper.__annotations__ = {...f.__annotations__, ...}`, на 3.14 это и вычисление «раньше времени», и сброс `__annotate__`.

## 7. Мост к Odoo 19

### Что реально есть в коде

Поиск `git grep` по коммиту `c647cc9` (всё дерево, включая `addons/`):

```txt
__annotations__        0 файлов
get_type_hints         0 файлов
get_annotations        0 файлов
annotationlib          0 файлов
__annotate__           0 файлов
from __future__ import annotations   54 файла (44 в odoo/ вне odoo/addons, 5 в odoo/addons, 5 в addons/)
TYPE_CHECKING                        44 файла
TYPE_CHECKING без future-импорта:    только odoo/orm/types.py
odoo/release.py:  MIN_PY_VERSION = (3, 10)   MAX_PY_VERSION = (3, 14)
```

Ни ядро, ни аддоны **не читают аннотации как данные**: поля ORM объявляются присваиванием (`name = fields.Char()`), и `MetaModel` собирает их через `Field.__set_name__` в `_field_definitions` (`odoo/orm/models.py`, `MetaModel.__new__`, строки 225–253), а не через аннотации. Поэтому переход на 3.14 **не ломает создание моделей**: `MetaModel.__new__` не трогает ни `__annotations__`, ни `__annotate_func__` и только делает `attrs.setdefault('__slots__', ())`. Аннотации в ORM — для чекера и IDE ([Урок #29: зачем аннотации — \_\_annotations\_\_ в рантайме, mypy и pyright, рантайм-валидация в pydantic и FastAPI](/directions/backend/lessons/annotations-mypy-pyright-pydantic/), [Урок #34: типизация декораторов — ParamSpec, Concatenate; Self, Literal, Final, @override, TypeIs против TypeGuard](/directions/backend/lessons/typing-decorators-paramspec-self-typeis/)), и почти все они живут под `from __future__ import annotations` + `if typing.TYPE_CHECKING:` (`models.py`, строки 22 и 78–84: `Registry`, `Self`, `DomainType`, …). Единственное исключение, `odoo/orm/types.py`, импортирует под `TYPE_CHECKING` только `CommandValue` для реэкспорта и в аннотациях его не использует.

### Утечка аннотаций — уже сегодня, на любой версии

`MetaModel` сам аннотирован (строки 210–223: `pool: Registry | None`, `_name: str`, `_inherit: list[str] | None`, …), и модуль под future-импортом, поэтому в `MetaModel.__dict__` лежит обычный словарь `__annotations__` — ровно условие утечки из раздела 5. Реальный импорт `odoo.orm.models` на 3.14:

```py
class MyModel(Model):            # как модель в аддоне: только присваивания
    _register = False
    _description = "demo"
class Abstract(metaclass=MetaModel):
    _register = False
```

```txt
MetaModel.__dict__ has __annotations__: True | __annotate_func__: False
Model.__dict__ annot keys:   ['__annotations__']
MyModel.__dict__ annot keys: []
MyModel.__annotations__ (чужие!): {'_auto': 'bool', '_register': 'bool', '_abstract': 'typing.Literal[False]'}  is Model's: True
bare MetaModel class __annotations__ (from metaclass!): [('_module_to_models__', 'defaultdict[str, list[MetaModel]]'), ('pool', 'Registry | None'), ('_field_definitions', 'list[Field]')]
get_annotations(MyModel):  {}
get_annotations(Abstract): {}
get_annotations(BaseModel, eval_str=True) -> NameError: name 'Registry' is not defined
```

`MyModel.__annotations__` — это словарь класса `Model` (строки 7079–7081: `_auto`, `_register`, `_abstract`), а у класса с `metaclass=MetaModel` без своих аннотаций — аннотации **метакласса**. Модель той же структуры (`exp9_odoo_leak.py`) показывает одинаковый результат на 3.12, 3.13 и 3.14: пока используется future-импорт, исправление PEP 749 сюда не дотягивается. Odoo сам этого не читает, но если ты пишешь аддон-интроспекцию (генератор схем, сериализатор, API-документацию по моделям), читай через `annotationlib.get_annotations` (или `inspect.get_annotations` на 3.10–3.13), а не `cls.__annotations__`. И не используй `eval_str=True`/`get_type_hints` на моделях: имена под `TYPE_CHECKING` в рантайме не существуют.

### Где Odoo вычисляет аннотации неявно: `inspect.signature`

Рантайм-код, который строит сигнатуры (и, значит, по умолчанию вычисляет аннотации, раздел 4):

- `addons/rpc/controllers/json2.py:80` — `inspect.signature(func)` для **каждого** вызова JSON-2 RPC (`signature.bind(records, **kwargs)`);
- `addons/api_doc/controllers/api_doc.py:367` — `parse_signature`, причём код уже готов к обоим мирам: `isign.return_annotation in (Self, 'Self', models.BaseModel, 'models.BaseModel', ...)`;
- `odoo/orm/models.py:258` — `inspect.signature(attrs['__init__']).parameters` в `MetaModel.__init__`; `odoo/modules/migration.py:242` — проверка `migrate(cr, version)`;
- `odoo/addons/test_lint/tests/test_override_signatures.py:88–94` сравнивает `param.annotation` родителя и наследника и прямо оговаривает «typing can be a str or the class».

Пока модули под future-импортом, `inspect.signature` получает строки и ничего не вычисляет. Что будет, если убрать future-импорт, а `TYPE_CHECKING` оставить, — модель той же структуры, что `models.py`:

```txt
                                3.12.16 / 3.13.5                      3.14.10
models_future: import            ok; ns keys ['__annotations__']      ok; ns keys ['__annotations__']
  signature(sudo)                (self, flag: 'bool' = True) -> 'Self'  то же
models_lazy (без future): import NameError: name 'Registry' ...       ok; ns keys ['__annotate_func__']
  __annotations__                —                                    NameError: name 'Registry' ...
  signature(sudo)                —                                    NameError: name 'Self' is not defined
  signature(..., annotation_format=FORWARDREF)  —                     (self, flag: bool = True) -> Self
```

Вывод для Odoo: пока `MIN_PY_VERSION = (3, 10)`, future-импорт в файлах с `TYPE_CHECKING` **обязателен** (без него 3.10–3.13 падают на импорте). На 3.14 без future-импорта модуль импортировался бы, но `/json/2` упал бы на `inspect.signature` любого публичного метода с аннотацией из-под `TYPE_CHECKING`. Это новый режим отказа: «импорт работает, ломается интроспекция». Для своих аддонов правило простое: если файл использует `TYPE_CHECKING`, держи в нём `from __future__ import annotations` (это и требуют правила ruff `TC`/`FA`, которые мы видели в #29), пока не уйдёшь на 3.14+ целиком.

## Шпаргалка

| Что | 3.12 / 3.13 | 3.14 | Как правильно |
| --- | --- | --- | --- |
| Когда вычисляются | на `def` / в теле класса | при первом чтении, затем кэш | — |
| Forward ref без кавычек | `NameError` на импорте | работает | `FORWARDREF` в метаклассах |
| Namespace класса в `__new__` | `ns['__annotations__']` | `__annotate_func__` (`ns.get('__annotations__')` → `{}`) | `get_annotate_from_class_namespace`, затем `call_annotate_function` |
| `cls.__dict__['__annotations__']` | есть, если есть аннотации | `KeyError`, кэш в `__annotations_cache__` | `annotationlib.get_annotations(cls)` |
| `cls.__annotations__` без своих аннотаций | аннотации метакласса | `{}` (без future-импорта) | `get_annotations` |
| Форматы | — | `VALUE`=1, `VALUE_WITH_FAKE_GLOBALS`=2, `FORWARDREF`=3, `STRING`=4 | сгенерированный `__annotate__`: `format > 2` → `NotImplementedError` |
| `STRING` | — | реконструкция по байткоду (`1+2` → `'3'`) | не путать с исходником |
| `from __future__ import annotations` | строки | строки, без предупреждения | убрать после отказа от ≤3.13 |
| `dataclass` | eager (или строки + regex для `ClassVar`) | `FORWARDREF`, `Field.type` может быть `ForwardRef` | `ForwardRef.evaluate()` / `get_type_hints` |
| `functools.wraps` | копирует `__annotations__` | копирует `__annotate__` | не собирать `__annotations__` руками |
| `get_type_hints` | MRO, `eval`, `NoneType`, без `Annotated` | то же + `format=` | для типизации, не для «сырых» данных |
| `inspect.signature` | — | `annotation_format=VALUE` по умолчанию | `annotation_format=FORWARDREF/STRING` для интроспекции |

## Практическое задание

Python 3.12, 3.13 и 3.14; ничего не ставить. Odoo — только для чтения исходников.

Напиши мини-ORM, где поля объявляются **аннотациями** (развитие [Урок #7: практикум — мини-ORM на дескрипторах](/directions/backend/lessons/mini-orm-on-descriptors/)):

1. `own_annotated_names(ns) -> list[str]` — имена аннотированных атрибутов **строящегося** класса, вызываемая в `ModelMeta.__new__`. Требования: не вычисляет ни одной аннотации; работает на 3.12–3.14, с future-импортом в модуле моделей и без; не видит аннотаций метакласса и родителей.
2. `ModelMeta.__new__` заменяет каждое публичное аннотированное имя дескриптором `Typed` (значение по умолчанию берётся из namespace, если было), а имена с `_` пропускает. У самого `ModelMeta` должна быть аннотация `registry: dict[str, type]` — как у `MetaModel` в Odoo, — и класс без своих аннотаций должен иметь **ноль** полей.
3. `Typed.__set__` проверяет тип значения, а тип разрешает **лениво** при первой записи, один раз, только по аннотациям класса-владельца (поддержи `X | None` и `list[int]` → `list`). Неразрешимая аннотация → понятный `TypeError` с именем поля.
4. Модели: `Partner(name: str, parent: Partner | None = None, company: Company | None = None, _cache: dict)`, `Customer(Partner)` без своих аннотаций, `Company(name: str)` объявлен **после** `Partner`. На 3.14 — версия файла моделей без кавычек и без future-импорта; на всех версиях — с future-импортом.
5. **Odoo.** Объясни по коду `odoo/orm/models.py` (строки 206–253 и 7068–7081), почему `ResPartner.__annotations__` в Odoo 19 возвращает аннотации `Model`, и что изменится, если когда-нибудь убрать `from __future__ import annotations` из `models.py` при `MIN_PY_VERSION = (3, 14)`.

Зафиксируй код, вывод на трёх версиях (правильные значения и три `TypeError` на неверных типах) и ответ по пункту 5.

## Вопросы для самопроверки

1. Чем PEP 649 отличается от PEP 563 и от eager-аннотаций — по моменту вычисления, по тому, что хранится в объекте, и по доступу к локальным именам? Почему PEP 563 ломал pydantic, FastAPI и `dataclasses` и почему future-импорт не стал no-op в 3.14?
2. Что лежит в `__annotate__` функции и класса на 3.14, что означает пролог `format > 2 → NotImplementedError` и как `annotationlib` получает `FORWARDREF` и `STRING` из функции, которая их не поддерживает? Зачем понадобился `VALUE_WITH_FAKE_GLOBALS`?
3. Как правильно прочитать аннотации класса в метаклассе и после создания класса на 3.14 и почему `cls.__dict__.get('__annotations__')` и `cls.__annotations__` дают неверный ответ (покажи на `MetaModel`)? Где в Odoo 19 аннотации вычисляются неявно и что сломается без future-импорта?

## Источники

- [PEP 649 — Deferred Evaluation Of Annotations Using Descriptors](https://peps.python.org/pep-0649/)
- [PEP 749 — Implementing PEP 649](https://peps.python.org/pep-0749/)
- [PEP 563 — Postponed Evaluation of Annotations (Superseded)](https://peps.python.org/pep-0563/)
- [annotationlib — Functionality for introspecting annotations (docs.python.org)](https://docs.python.org/3/library/annotationlib.html)
- [Annotations Best Practices (docs.python.org HOWTO)](https://docs.python.org/3/howto/annotations.html)
- [What's New In Python 3.14 — PEP 649 & PEP 749, Changes in annotations](https://docs.python.org/3/whatsnew/3.14.html)
- [inspect — get\_annotations, signature(annotation\_format=...)](https://docs.python.org/3/library/inspect.html)
- [typing — get\_type\_hints, ForwardRef](https://docs.python.org/3/library/typing.html)
- [dataclasses](https://docs.python.org/3/library/dataclasses.html)
- [CPython Lib/annotationlib.py (call\_annotate\_function, \_Stringifier)](https://github.com/python/cpython/blob/3.14/Lib/annotationlib.py)
- [CPython gh-138764 (VALUE\_WITH\_FAKE\_GLOBALS fallback)](https://github.com/python/cpython/issues/138764)
- [odoo/orm/models.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py)
- [addons/api\_doc/controllers/api\_doc.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/addons/api_doc/controllers/api_doc.py)
- [addons/rpc/controllers/json2.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/addons/rpc/controllers/json2.py)
- [odoo/release.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/release.py)

Следующий урок #36: dataclass, attrs или pydantic; как `dataclass` генерирует `__hash__`.
