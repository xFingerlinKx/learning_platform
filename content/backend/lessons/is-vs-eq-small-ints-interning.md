---
title: is против ==, кэш малых целых и интернирование строк
slug: is-vs-eq-small-ints-interning
direction: backend
module: cpython-internals
order: 180
level: advanced
kind: lesson
est_minutes: 25
summary: Что на самом деле сравнивают is и ==, как работает кэш малых целых и интернирование строк и почему на это нельзя полагаться.
outcomes:
- Тождество объектов против равенства значений
- Кэш малых целых чисел
- Интернирование строк
- Где is уместен, а где опасен
prerequisites: []
tags:
- cpython
- identity
- interning
- equality
applies_to:
- python-3.13
- odoo-19
sources:
- title: The Python Language Reference — Expressions, literals (CPython implementation detail про малые целые)
  url: https://docs.python.org/3.13/reference/expressions.html
- title: 'Integer Objects / PyLong_FromLong (3.13): кэш −5…256'
  url: https://docs.python.org/3.13/c-api/long.html
- title: sys.intern
  url: https://docs.python.org/3.13/library/sys.html#sys.intern
- title: PEP 683 — Immortal Objects
  url: https://peps.python.org/pep-0683/
- title: Include/internal/pycore_global_objects.h (ветка 3.13)
  url: https://github.com/python/cpython/blob/3.13/Include/internal/pycore_global_objects.h
- title: 'gh-133059 / 3.15: кэш положительных целых расширен до 1024'
  url: https://github.com/python/cpython/issues/133059
status: published
updated: 2026-12-09
lang: ru
---

В уроке [Урок #17: устройство dict и list — компактный словарь и over-allocation](/directions/backend/lessons/dict-list-internals/) поиск в словаре начинается с `is`: «это тот же объект?». Только потом сравнивают хеш и `==`. В [Урок #5: контракт \_\_hash\_\_ и \_\_eq\_\_, неизменяемые объекты](/directions/backend/lessons/hash-eq-contract-immutable-objects/) мы разбирали контракт `__eq__`/`__hash__`. Сегодня — почему `is` и `==` вообще разные операции, почему `a is b` то внезапно True, то False для «одинаковых» чисел и строк, и почему в Odoo нельзя писать `if partner_id is 1001` или `if self.partner_id is None`.

Цифры и опыты ниже — **CPython 3.13.5, 64-bit**. Границы кэша — деталь реализации, не гарантия языка: в 3.14 они те же, в 3.15 кэш положительных целых расширили до 1024. На своей версии перепроверь.

## 1. Что на самом деле сравнивают `is` и `==`

`is` — это сравнение **идентичности**: один и тот же объект в памяти, те же указатели, `id(a) == id(b)`. В байткоде 3.13 это инструкция `IS_OP`. Никакой метод не вызывается, `__eq__` не участвует. Это дёшево и однозначно.

`==` — сравнение **равенства**. Интерпретатор идёт в `PyObject_RichCompare` / `tp_richcompare`, а в Python это `__eq__` (и при необходимости `__eq__` с другой стороны, если первая вернула `NotImplemented` — урок #5). Стоимость и смысл зависят от типа.

Следствия, которые путают даже опытных:

- `True == 1` и `False == 0` — True, потому что `bool` — подкласс `int`. Но `True is 1` — False: это разные синглтоны.
- Для большинства встроенных типов один и тот же объект равен сам себе. Исключение — NaN по IEEE 754: если `x = float('nan')`, то `x is x` истинно, а `x == x` — ложно. Идентичность не всегда влечёт равенство.
- `x is None` — правильная проверка. `x == None` можно переопределить своим `__eq__`, и тогда «сравнение с None» начнёт врать. `None`, `True`, `False`, `Ellipsis` (`...`) — синглтоны: у каждого из них в процессе ровно один объект, `is` здесь уместен и идиоматичен.
- Начиная с 3.8, конструкция вида `x is 256` или `x is "draft"` даёт `SyntaxWarning: "is" with a literal. Did you mean "=="?`. Компилятор намекает: литерал — про значение, не про идентичность.

Правило на собеседовании и в ревью одно: `is` — для синглтонов и явной проверки «это тот же объект» (например, тот же курсор). Для чисел, строк, id из базы и бизнес-значений — только `==`.

## 2. Кэш малых целых

Почему тогда `a = 256; b = 256; a is b` часто True? CPython при старте заранее создаёт массив малых целых и при любом `PyLong_FromLong` (а это почти любое появление `int` в этом диапазоне) возвращает **ссылку на уже существующий объект**, а не новый. В 3.13/3.14 это константы `_PY_NSMALLNEGINTS = 5` и `_PY_NSMALLPOSINTS = 257`: диапазон **от −5 до 256 включительно**. Массив лежит в `small_ints` у статических синглтонов рантайма (`Include/internal/pycore_global_objects.h` в 3.13). Эти объекты бессмертны ([Урок #13: PyObject и счётчик ссылок](/directions/backend/lessons/pyobject-reference-counting/)): их refcount не играет, copy-on-write после fork их не копирует.

Надёжная проверка — строить числа в рантайме, а не литералами:

```py
int("256") is int("256")   # True  — из кэша
int("257") is int("257")   # False — два разных PyLongObject
int("-5") is int("-5")     # True
int("-6") is int("-6")     # False
```

Литералы вводят в заблуждение. Компилятор складывает одинаковые константы в `co_consts` одного code object, а константные выражения ещё и сворачивает. Поэтому в одной функции `257 is 257` может быть True, и даже `(200 + 57) is (200 + 57)` — True: оба сложения уже стали константой 257 на этапе компиляции. Но:

```py
a = 200
(a + 57) is (a + 57)   # False: сложение в рантайме, 257 не из кэша
```

В REPL каждая строка — свой code object, поэтому `a = 257; b = 257; a is b` там часто False. В файле модуля это один code object, и может быть True. Ни то ни другое не обещано языком.

Документация C API прямо называет это «CPython implementation detail». В 3.15 `_PY_NSMALLPOSINTS` увеличили, и «малые» теперь до 1024: `int("1000") is int("1000")` там уже True. Диапазон −5…256, который все помнят по блогам, — не вечная константа. Писать `if uid is 1` нельзя даже когда «сегодня совпало».

## 3. Интернирование строк

Со строками та же идея, только таблица общая и пополняемая. `sys.intern(s)` кладёт строку в таблицу interned strings и возвращает канонический объект: либо `s` сам, либо уже лежавшую там копию. Если две строки интернированы, сравнение ключей после хеша сводится к сравнению указателей — ровно тот первый шаг `is`, который ты видел в `dictobject.c` в уроке #17.

Документация `sys.intern` говорит прямо: имена в программе интернируются автоматически, и словари атрибутов модуля, класса и экземпляра держат интернированные ключи. Поэтому `obj.company_id` и поиск в `__dict__` выигрывают от `is`.

Но интернируются не все строки, и не все совпадения `is` — следствие intern:

- **Литералы-ASCII-идентификаторы** (`company_id`, `_name`, `state`, `hello`) компилятор интернирует. Один и тот же объект даже в разных модулях: `m1.x is m2.x` для `"company_id"` — True.
- **Остальные строковые литералы** (`"hello world"`, `"res.partner"`) компилятор может слить внутри одного code object (два литерала в одном файле — один объект), но в глобальную таблицу их не кладёт. Между двумя модулями `"res.partner" is "res.partner"` — False, пока кто-то явно не вызовет `sys.intern`.
- На 3.13.5 кириллический идентификатор `"привет"` ведёт себя как обычная строка, не как interned name: не полагайся на «это же идентификатор» без проверки.
- Однобайтовые Latin-1 символы — отдельные синглтоны: для `c` от 0 до 255 `chr(c) is chr(c)` и `"A" is chr(65)` истинны. Их интернируют при старте (`_Py_LATIN1_CHR`). Похожий массив есть у однобайтовых `bytes`: `bytes([65]) is bytes([65])` — True. Пустой кортеж `()` тоже один на процесс. Всё это снова детали реализации.

Когда `sys.intern` полезен на практике: много повторяющихся строк, которые приходят извне (CSV, JSON, XML-RPC, ключи контекста не из литералов) и потом служат ключами словаря. Интернируешь один раз — дальше поиск идёт через `is`. Для случайных длинных строк выигрыша нет, а таблица intern растёт.

## 4. Мост в Odoo 19

В `Environment.__new__` (ветка 19.0, `odoo/orm/environments.py`) уже живой env переиспользуют так:

```py
if env.cr is cr and env.uid == uid and env.su == su and env.context == context:
    return env
```

`is` — только для курсора: нужен тот же объект. `uid`, `su` и `context` сравнивают через `==`. Контекст — `frozendict` из урока #17, и его как раз сравнивают по значению, не по идентичности. Чуть выше в том же файле: `if uid == SUPERUSER_ID`, не `is`. `SUPERUSER_ID` равен 1 (`odoo.api.SUPERUSER_ID`), и `uid is SUPERUSER_ID` «сработает» лишь потому, что 1 из кэша малых целых. Для `partner_id is 1001` этот трюк уже ломается: 1001 в 3.13/3.14 не кэшируется, это два разных `int`, условие почти всегда False, даже когда id равен 1001.

Вторая ловушка — пустая запись и `None`. Доступ к Many2one **всегда** возвращает recordset длины 0 или 1, никогда `None`. Это прямо сказано в документации ORM 19.0. Поэтому `if self.partner_id is None` не сработает: слева пустой recordset, справа синглтон `None`, это разные объекты, условие всегда ложно. Правильно: `if not self.partner_id` (у recordset есть `__bool__` через длину) или `if self.partner_id`.

Третья — идентичность самого recordset. `env['res.partner'].browse(1) is env['res.partner'].browse(1)` почти наверняка False: каждый вызов строит новый объект. Равенство по id и модели — это `==`, контракт из урока #5. Так же опасно `_name is "res.partner"`: в строке точка, литерал не интернируется автоматически, между модулями `is` может быть False при равных значениях.

## Практическое задание

Сохрани скрипт и запусти его своим CPython. Предупреждения `SyntaxWarning: "is" with a literal` — часть урока, не ошибка скрипта.

```py
import sys, types

print("=== кэш малых целых ===")
for n in (-6, -5, 0, 256, 257, 1000):
    a, b = int(str(n)), int(str(n))
    print(f"int({n!r}) is int({n!r}): {a is b}")

def same_code_object():
    return 257 is 257, (200 + 57) is (200 + 57)

a = 200
print("в одной функции, литералы/свёртка:", same_code_object())
print("рантайм (a+57) is (a+57):", (a + 57) is (a + 57))

print("=== intern vs слияние констант ===")
m1, m2 = types.ModuleType("m1"), types.ModuleType("m2")
for lit in ("company_id", "res.partner", "hello world"):
    exec(f"x = {lit!r}", m1.__dict__)
    exec(f"x = {lit!r}", m2.__dict__)
    fresh = (lit + ".")[:-1]
    print(f"{lit!r}: across modules is={m1.x is m2.x}; "
          f"literal is intern(fresh)={m1.x is sys.intern(fresh)}")

print("=== синглтоны ===")
print("chr(65) is 'A':", chr(65) is "A")
print("chr(256) is chr(256):", chr(256) is chr(256))
x = float("nan")
print("nan: x is x =", x is x, "; x == x =", x == x)
print("True == 1:", True == 1, "; True is 1:", True is 1)
```

Что нужно выяснить:

1. Какие n из кэша на твоей версии? Совпало ли с −5…256, или у тебя уже граница 3.15 (до 1024)?
2. Почему в одной функции `257 is 257` и `(200+57) is (200+57)` могут быть True, а `(a+57) is (a+57)` — False? Это гарантия языка?
3. Для каких из трёх строк `across modules is` оказался True, и почему `res.partner` ведёт себя иначе, чем `company_id`? Что изменит явный `sys.intern`?

## Вопросы для самопроверки

1. Чем `is` отличается от `==` на уровне CPython (указатель против `tp_richcompare`/`__eq__`)? Когда `is` уместен, почему `x is None` лучше, чем `x == None`, и как `float('nan')` ломает интуицию «один объект ⇒ равен себе»?
2. Как устроен кэш малых целых в CPython 3.13/3.14: диапазон, откуда берётся объект, почему `int('257') is int('257')` ложно, а `257 is 257` в одной функции может быть истинно? Почему на это нельзя опираться в коде (и что изменилось в 3.15)?
3. Что такое интернирование строк и зачем словарь сначала проверяет `is`? Почему `_name is "res.partner"` и `if partner_id is 1001` — плохие проверки в Odoo, а в `Environment.__new__` курсор сравнивают через `is`, а `uid` и `context` — через `==`? Чем `if self.partner_id is None` отличается от `if not self.partner_id`?

## Источники

- [The Python Language Reference — Expressions, literals (CPython implementation detail про малые целые)](https://docs.python.org/3.13/reference/expressions.html)
- [Integer Objects / PyLong\_FromLong (3.13): кэш −5…256](https://docs.python.org/3.13/c-api/long.html)
- [sys.intern](https://docs.python.org/3.13/library/sys.html#sys.intern)
- [PEP 683 — Immortal Objects](https://peps.python.org/pep-0683/)
- [Include/internal/pycore\_global\_objects.h (ветка 3.13)](https://github.com/python/cpython/blob/3.13/Include/internal/pycore_global_objects.h), [Objects/longobject.c](https://github.com/python/cpython/blob/3.13/Objects/longobject.c), [Objects/unicodeobject.c](https://github.com/python/cpython/blob/3.13/Objects/unicodeobject.c)
- [gh-133059 / 3.15: кэш положительных целых расширен до 1024](https://github.com/python/cpython/issues/133059)
- [Odoo 19.0 ORM: Many2one всегда recordset](https://www.odoo.com/documentation/19.0/developer/reference/backend/orm.html)
- [odoo/orm/environments.py (ветка 19.0) — Environment.](https://github.com/odoo/odoo/blob/19.0/odoo/orm/environments.py)[**new**](https://github.com/odoo/odoo/blob/19.0/odoo/orm/environments.py)[, сравнение cr/uid/context, SUPERUSER\_ID](https://github.com/odoo/odoo/blob/19.0/odoo/orm/environments.py)
