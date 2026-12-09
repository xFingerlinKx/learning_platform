---
title: 'Контекстные менеджеры: with изнутри, contextlib и ExitStack'
slug: context-managers-contextlib-exitstack
direction: backend
module: functions-generators
order: 260
level: advanced
kind: lesson
est_minutes: 25
summary: Что такое with по PEP 343, какой байткод он порождает, @contextmanager изнутри, небольшие менеджеры contextlib и ExitStack.
outcomes:
- with по спецификации PEP 343
- Байткод with в 3.13 и 3.14
- '@contextmanager изнутри'
- ExitStack как динамический with
prerequisites: []
tags:
- python
- context-managers
- contextlib
- with
applies_to:
- python-3.13
- odoo-19
sources:
- title: PEP 343 — The "with" Statement
  url: https://peps.python.org/pep-0343/
- title: 'Python docs: The with statement (справочник языка)'
  url: https://docs.python.org/3/reference/compound_stmts.html#the-with-statement
- title: 'Python docs: With Statement Context Managers (модель данных)'
  url: https://docs.python.org/3/reference/datamodel.html#with-statement-context-managers
- title: 'Python docs: contextlib'
  url: https://docs.python.org/3/library/contextlib.html
- title: 'Python docs: dis — BEFORE_WITH, LOAD_SPECIAL, WITH_EXCEPT_START'
  url: https://docs.python.org/3/library/dis.html
- title: What's New In Python 3.11 (TypeError вместо AttributeError)
  url: https://docs.python.org/3/whatsnew/3.11.html
status: published
updated: 2026-12-09
lang: ru
---

В уроке [Урок #24: генераторы — send, throw, close и yield from](/directions/backend/lessons/generators-send-throw-yield-from/) мы разобрали `throw` и `close` у генераторов, а в [Урок #4: \_\_slots\_\_ и почему специальные методы ищутся на типе](/directions/backend/lessons/slots-special-method-lookup/) — почему специальные методы ищутся на типе. Сегодня оба знания сходятся в `with`. Ты пишешь `with self.env.cr.savepoint():` годами, а сегодня посмотрим, что на этой строке на самом деле происходит: какие инструкции генерирует компилятор, как `__exit__` узнаёт об исключении и что значит его `return True`; почему `@contextmanager` без `try/finally` ничего не освобождает при ошибке; как `ExitStack` «передаёт владение» ресурсами через `pop_all()`. Мост к Odoo 19: `Cursor` и `Savepoint` как контекстные менеджеры, `ExitStack` в `Registry.new` и в `assertRaises` тестов, а ещё две реальные тонкости в исходниках: `disabling_gc` без `try/finally` и нереентерабельный `mute_logger`.

Все прогоны — **CPython 3.13.5**; где поведение отличается, я отдельно проверил на 3.12.16 и 3.14.10. Odoo — ветка 19.0, коммит `c647cc9` (30.11.2026); номера строк — по нему.

## 1. Что такое `with` по спецификации (PEP 343)

Справочник языка (раздел «The with statement») описывает `with EXPR as VAR: BLOCK` как эквивалент такого кода:

```py
manager = (EXPR)
enter = type(manager).__enter__      # ищется на ТИПЕ
exit = type(manager).__exit__        # и тоже на типе, ДО вызова __enter__
value = enter(manager)
hit_except = False

try:
    VAR = value
    BLOCK
except:
    hit_except = True
    if not exit(manager, *sys.exc_info()):
        raise                       # __exit__ вернул «ложь» — исключение летит дальше
finally:
    if not hit_except:
        exit(manager, None, None, None)
```

Из этой схемы следует почти всё, что спрашивают на собеседованиях:

- **`__enter__` и `__exit__` берутся у `type(manager)`**, а не у экземпляра.
- **`__exit__` вызывается всегда** — при нормальном выходе, при `return`/`break`/`continue` из блока и при исключении. Если `__enter__` упал, `__exit__` **не** вызывается: ресурс ещё не захвачен.
- **При нормальном выходе** аргументы — `(None, None, None)`, а возвращаемое значение `__exit__` игнорируется.
- **При исключении** аргументы — `(type(exc), exc, exc.__traceback__)`. Если `__exit__` вернул истинное значение (`True`, непустую строку — проверяется `bool`), исключение **подавлено**, и выполнение идёт к первой строке после `with`. Если вернул ложь (в том числе `None`, то есть «просто ничего не вернул») — исключение пробрасывается **само**, `__exit__` не должен делать `raise exc`.
- `VAR` присваивается **внутри** `try`: если присваивание упадёт (например, распаковка `as (a, b)`), `__exit__` всё равно вызовется.

## 2. Что генерирует компилятор: `dis` в 3.13 и 3.14

```py
def f(cm):
    with cm as x:
        body(x)
```

**CPython 3.13.5** (в 3.12.16 структура та же, но без `TO_BOOL`: `POP_JUMP_IF_TRUE` сам проверяет истинность):

```py
  4           LOAD_FAST                0 (cm)
              BEFORE_WITH
      L1:     STORE_FAST               1 (x)
  5           LOAD_GLOBAL              1 (body + NULL)
              LOAD_FAST                1 (x)
              CALL                     1
              POP_TOP
  4   L2:     LOAD_CONST               0 (None)
              LOAD_CONST               0 (None)
              LOAD_CONST               0 (None)
              CALL                     2
              POP_TOP                          # результат __exit__ выброшен
              RETURN_CONST             0 (None)
      L3:     PUSH_EXC_INFO
              WITH_EXCEPT_START
              TO_BOOL
              POP_JUMP_IF_TRUE         1 (to L4)
              RERAISE                  2
      L4:     POP_TOP
      L5:     POP_EXCEPT
              POP_TOP
              POP_TOP
              RETURN_CONST             0 (None)
  --  L6:     COPY                     3
              POP_EXCEPT
              RERAISE                  1
ExceptionTable:
  L1 to L2 -> L3 [1] lasti
  L3 to L5 -> L6 [3] lasti
```

Разбор:

- **`BEFORE_WITH`** (3.11–3.13) снимает менеджер со стека, через `_PyObject_LookupSpecial` находит `__enter__`, затем `__exit__`, кладёт на стек **связанный метод `__exit__`** и результат вызова `__enter__()`. Если чего-то нет — `TypeError` (см. раздел 3).
- **Блок `try` в байткоде не виден**: с 3.11 исключения обрабатываются через **таблицу исключений** (zero-cost exceptions). Строка `L1 to L2 -> L3 [1] lasti` значит: если в теле что-то упало, срезать стек до глубины 1 (там лежит `__exit__`), положить `lasti` и прыгнуть на `L3`.
- **Нормальный выход**: три `LOAD_CONST None` и `CALL 2`. Почему 2, а не 3? У `CALL` раскладка стека `callable, self_or_null, args[oparg]`; первый `None` попадает в слот `self_or_null`, а раз он не `NULL`, `_CALL` делает `total_args++` — получается вызов `__exit__(None, None, None)`. Затем `POP_TOP`: что бы `__exit__` ни вернул при нормальном выходе, это выбрасывается.
- **`WITH_EXCEPT_START`** — сердце обработки. Комментарий в `Python/bytecodes.c`: *«We call FOURTH(type(TOP), TOP, GetTraceback(TOP))»*. С 3.11 на стеке лежит одно исключение (а не тройка), поэтому тип берётся через `PyExceptionInstance_Class(val)`, а traceback — через `PyException_GetTraceback(val)` (или `None`). Тройку `(exc_type, exc, tb)` сохранили ради обратной совместимости протокола.
- **`TO_BOOL` + `POP_JUMP_IF_TRUE`**: результат `__exit__` приводится к `bool`. Истина — прыгаем на `L4`, снимаем исключение (`POP_EXCEPT`) и продолжаем после `with`: исключение подавлено. Ложь — `RERAISE 2` перевыбрасывает **исходное** исключение с исходным `lasti`, поэтому traceback указывает на строку в теле, а не на `with`.
- Вторая строка таблицы (`L3 to L5 -> L6`) покрывает случай, когда **сам `__exit__` упал**: новое исключение выйдет наружу, а исходное станет его `__context__`.

**CPython 3.14.10** — `BEFORE_WITH` удалён, вместо него общая инструкция `LOAD_SPECIAL`:

```py
  4           LOAD_FAST_BORROW         0 (cm)
              COPY                     1
              LOAD_SPECIAL             1 (__exit__)
              SWAP                     2
              SWAP                     3
              LOAD_SPECIAL             0 (__enter__)
              CALL                     0
      L1:     STORE_FAST               1 (x)
  ...
  4   L2:     LOAD_CONST               0 (None)
              LOAD_CONST               0 (None)
              LOAD_CONST               0 (None)
              CALL                     3
              POP_TOP
  ...
      L3:     PUSH_EXC_INFO
              WITH_EXCEPT_START
              TO_BOOL
              POP_JUMP_IF_TRUE         2 (to L4)
              NOT_TAKEN
              RERAISE                  2
```

Что изменилось и почему это важно:

- `LOAD_SPECIAL` = макрос `_INSERT_NULL + _LOAD_SPECIAL`: кладёт на стек **пару «функция + self»** через `_PyObject_LookupSpecialMethod` — без создания объекта связанного метода. Отсюда `CALL 0` для `__enter__` (self уже в слоте) и `CALL 3` для `__exit__`: `self` лежит в слоте `self_or_null`, три `None` — честные аргументы.
- **Порядок поиска поменялся**: 3.13 искал сначала `__enter__`, потом `__exit__`; 3.14 — сначала `__exit__`. Это видно по сообщениям об ошибках (раздел 3).
- `WITH_EXCEPT_START` в 3.14 получает `exit_func` и `exit_self` отдельно и вызывает через vectorcall `exit_func(exit_self, type, exc, tb)`.
- `NOT_TAKEN` — новая в 3.14 инструкция «ничего не делать», по которой `sys.monitoring` фиксирует события `BRANCH_LEFT`/`BRANCH_RIGHT`; на семантику `with` не влияет.

Вывод для собеседования: **«`with` = `try/finally` + специальный протокол»**, а на уровне байткода `__exit__` вызывается в двух местах — на нормальном пути с тремя `None` и в обработчике из таблицы исключений через `WITH_EXCEPT_START`.

## 3. Поиск на типе и `TypeError`

`_PyObject_LookupSpecial` в `Objects/typeobject.c` (3.13) — всего несколько строк: `_PyType_LookupRef(Py_TYPE(self), attr)` (поиск по MRO **типа**), и если найденное — дескриптор, вызвать его `tp_descr_get`. `__dict__` экземпляра, `__getattr__` и `__getattribute__` экземпляра не участвуют — ровно как мы видели в [Урок #4: \_\_slots\_\_ и почему специальные методы ищутся на типе](/directions/backend/lessons/slots-special-method-lookup/).

```py
class Inst: pass
i = Inst()
i.__enter__ = lambda: 1
i.__exit__ = lambda *a: None
with i: pass
# 3.13: TypeError: 'Inst' object does not support the context manager protocol
# 3.14: TypeError: 'Inst' object does not support the context manager protocol (missed __exit__ method)
```

Проверенные сообщения:

| Случай | 3.12 / 3.13 | 3.14 |
| --- | --- | --- |
| `with object():` | `... does not support the context manager protocol` | `... protocol (missed __exit__ method)` |
| только `__enter__` | `... protocol (missed __exit__ method)` | то же |
| класс с `__aenter__`/`__aexit__` в обычном `with` | общее сообщение | `... (missed __exit__ method) but it supports the asynchronous context manager protocol. Did you mean to use 'async with'?` |

- **До 3.11** вместо `TypeError` был `AttributeError` (What's New 3.11: *«A TypeError is now raised instead of an AttributeError in with statements and contextlib.ExitStack.enter\_context …»*). Если в старом коде есть `except AttributeError` вокруг `with` — на 3.11+ он больше не сработает.
- **Ресурс не захватывается частично**: оба метода ищутся до вызова `__enter__`, поэтому объект без `__exit__` упадёт раньше, чем что-то откроет.
- Тот же принцип в Python-коде stdlib: `ExitStack.enter_context` делает `cls = type(cm)`, `cls.__enter__`, `cls.__exit__` с комментарием *«We look up the special methods on the type to match the with statement»*.

## 4. Несколько менеджеров и скобки (3.10)

`with A() as a, B() as b:` — это **вложенные** `with`, а не «атомарная пара»:

```py
with (
    L("a"),
    L("b", fail=True),   # __enter__ бросает OSError
    L("c"),
):
    pass
# enter a
# enter FAIL b
# exit a <class 'OSError'>    <- a закрыт, c даже не создан
```

- Вход — слева направо, выход — справа налево (LIFO). Упал `__enter__` у `b` → `b.__exit__` не вызывается (не вошли), а `a.__exit__` получает `OSError`.
- **Внимание**: выражения создаются по очереди. В `with open(p1) as f1, open(p2) as f2:` второй `open` вызывается уже внутри первого `with` — это правильно. А вот `cms = [open(p) for p in paths]` до `with` — уже утечка: если третий `open` упадёт, первые два никто не закроет. Для динамического числа ресурсов нужен `ExitStack` (раздел 7).
- **Скобки** официально разрешены с 3.10 (What's New 3.10, «Parenthesized context managers»): стало возможно благодаря новому PEG-парсеру (PEP 617). Под 3.8 такой код — `SyntaxError`, а Odoo 19 требует минимум 3.10 (`MIN_PY_VERSION = (3, 10)` в `odoo/release.py`), так что в Odoo 19 скобки можно использовать — пример ниже в разделе 9.

## 5. `@contextmanager` изнутри

`contextlib.contextmanager` превращает генераторную функцию в фабрику объектов `_GeneratorContextManager`. MRO этого класса (проверено): `_GeneratorContextManager → _GeneratorContextManagerBase → AbstractContextManager → ABC → ContextDecorator → object`. Код `__enter__`/`__exit__` (Lib/[contextlib.py](http://contextlib.py), 3.13 и 3.14 совпадают):

```py
def __enter__(self):
    del self.args, self.kwds, self.func      # нужны были только для пересоздания
    try:
        return next(self.gen)                # значение из yield -> as VAR
    except StopIteration:
        raise RuntimeError("generator didn't yield") from None

def __exit__(self, typ, value, traceback):
    if typ is None:
        try:
            next(self.gen)                   # доработать код после yield
        except StopIteration:
            return False                     # нормальный случай: генератор закончился
        else:
            raise RuntimeError("generator didn't stop")   # второй yield
    else:
        ...
        self.gen.throw(value)                # исключение «возникает» на строке yield
        # если генератор поймал и завершился -> StopIteration -> return True (подавлено)
        # если выбросил то же исключение -> return False (пусть летит само)
        # если выбросил другое -> raise (замена исключения)
        # если поймал и снова сделал yield -> "generator didn't stop after throw()"
```

Отсюда **четыре ловушки**, все проверены на 3.12–3.14:

**1. Нет `try/finally` — нет освобождения при ошибке.**

```py
@contextmanager
def bad(log):
    log.append("acquire")
    yield
    log.append("release")        # при исключении сюда НЕ дойдём

log = []
try:
    with bad(log): raise ValueError
except ValueError: pass
log   # ['acquire']   — release потерян
```

`throw()` поднимает исключение **на строке `yield`** — дальше генератор просто разматывается, как обычная функция. Правильный шаблон:

```py
@contextmanager
def resource():
    r = acquire()
    try:
        yield r
    finally:
        release(r)
```

Если нужна разная логика для успеха и ошибки (как commit/rollback), используй `try/except/else`, и **обязательно** `raise` в `except`, иначе исключение будет проглочено.

**2. Проглатывание исключения.** Если генератор поймал исключение и завершился (`except ValueError: pass` без `raise`), `throw()` вернёт `StopIteration`, `__exit__` вернёт `True` — исключение подавлено, код идёт дальше после `with`. Иногда это нарочно (так пишется самодельный `suppress`), но чаще — баг.

**3. Два `yield` → `RuntimeError: generator didn't stop`**, ни одного → `generator didn't yield`. Типичная причина — `yield` внутри цикла или в обеих ветках `if`.

**4. Одноразовость.** `cm = resource(); with cm: ...; with cm: ...` — второй вход падает. В 3.12–3.14 падает он **с `AttributeError: '_GeneratorContextManager' object has no attribute 'args'`**, потому что `__enter__` первым делом делает `del self.args, ...`. Генератор не перезапускается — это закономерно.

### `ContextDecorator`: почему как декоратор — многоразово

`_GeneratorContextManager` наследует `ContextDecorator`. Его `__call__` оборачивает функцию так: `with self._recreate_cm(): return func(...)`. А у `_GeneratorContextManagerBase._recreate_cm` — `self.__class__(self.func, self.args, self.kwds)`: **на каждый вызов создаётся новый генератор**. Поэтому `@tag("x")` над функцией работает много раз, хотя сам объект `tag("x")` одноразовый.

Ловушка до 3.15: если задекорировать так **генераторную функцию**, `with` завершится в момент создания генератора, ещё до первой итерации:

```py
@tag("gen")
def gen():
    print(" gen body"); yield 1

g = gen()        # enter gen / exit gen   <- уже вышли!
list(g)          #  gen body              <- тело выполняется вне with
```

Документация `contextlib` помечает это как исправленное только в 3.15 (*«Previously the context manager exited as soon as the generator or coroutine object was created»*). На 3.13 и 3.14 я воспроизвёл именно старое поведение.

## 6. Небольшие менеджеры из `contextlib`

- **`suppress(*exceptions)`** (3.4) — `__exit__` возвращает `True`, если исключение — подкласс перечисленных. С 3.12 понимает `ExceptionGroup`: `with suppress(ValueError): raise ExceptionGroup("g", [ValueError(1), TypeError(2)])` выбросит `ExceptionGroup('g', [TypeError(2)])` — подходящая часть отрезана. Не подавляй широкое `Exception` — это тот же `except: pass`.
- **`closing(obj)`** — вызывает `obj.close()` на выходе, всегда. Для объектов, у которых есть `close()`, но нет протокола. В Odoo `Savepoint` прямо рекомендует его для **безусловного** отката (раздел 9).
- **`nullcontext(enter_result=None)`** (3.7) — «ничего не делающий» менеджер: `with (lock if threaded else nullcontext()):`. С 3.10 поддерживает и `async with`.
- **`redirect_stdout(new)` / `redirect_stderr`** — подменяет **глобальный** `sys.stdout`. Документация предупреждает: из-за глобального эффекта не подходит для библиотечного кода и большинства многопоточных приложений.
- **`chdir(path)`** (3.11) — меняет текущую директорию и возвращает старую на выходе. Документация называет его *«Non parallel-safe»*: рабочая директория — свойство процесса, а не потока; внутри не стоит делать `yield`/`await`.
- **`AbstractContextManager`** (3.6) — ABC с `__enter__`, возвращающим `self`, и абстрактным `__exit__`. Его `__subclasshook__` проверяет наличие обоих методов, поэтому `issubclass(AnyClassWithEnterExit, AbstractContextManager)` — `True` без наследования (структурная проверка, как в `collections.abc`).

## 7. `ExitStack`: динамический `with`

Реализация (`_BaseExitStack` в Lib/[contextlib.py](http://contextlib.py)) удивительно простая: `self._exit_callbacks = deque()`, а методы только кладут туда колбэки.

- **`enter_context(cm)`** — ищет `__enter__`/`__exit__` на типе (как `with`), вызывает `__enter__`, кладёт `MethodType(cm_exit, cm)`, возвращает результат `__enter__`.
- **`push(exit)`** — кладёт `__exit__`-подобный колбэк **без** вызова `__enter__`. Такой колбэк получает информацию об исключении и **может подавить** его, вернув истину.
- **`callback(fn, *args, **kwds)`** — обёртка `_exit_wrapper(exc_type, exc, tb)` вызывает `fn(*args, **kwds)` и ничего не возвращает, поэтому **подавить исключение не может**. `fn` возвращается — можно использовать как декоратор.
- **`close()`** = `__exit__(None, None, None)`.
- **Порядок — LIFO**: `for n in "abc": st.callback(out.append, n)` даёт `['c', 'b', 'a']`.

### Цепочка исключений

`__exit__` проходит колбэки с конца; если колбэк бросил новое исключение, оно становится текущим, а `_fix_exception_context` привязывает предыдущее как `__context__`. Проверка:

```py
with ExitStack() as st:
    st.callback(cb1)          # raise KeyError("cb1")
    st.callback(lambda: 1/0)
    raise ValueError("body")
# KeyError('cb1') <- ZeroDivisionError <- ValueError('body')   (по __context__)
```

Все колбэки отработали, ни одно исключение не потерялось — ровно так, как если бы это были три вложенных `with`. Писать такое вручную через `try/finally` очень трудно.

### `pop_all()`: передать владение

`pop_all()` создаёт новый стек того же типа и **переносит в него deque колбэков**, а текущий стек опустошает. Классический паттерн «захвати N ресурсов атомарно»:

```py
def open_all(paths):
    with ExitStack() as st:
        files = [st.enter_context(open(p)) for p in paths]
        validate(files)              # если упадёт — всё уже открытое закроется
        keep = st.pop_all()          # успех: владение уходит наружу
    return files, keep               # with вышел, но закрывать уже нечего

files, keep = open_all(paths)
with keep:                           # закроет вызывающий код
    ...
```

Проверено: при исключении до `pop_all` открытые ресурсы закрываются в обратном порядке; при успехе — не закрываются до `keep.close()`. Этот же приём использует Odoo в `assertRaises` (раздел 9).

## 8. `async with` — коротко

- Протокол: `__aenter__`/`__aexit__` — **корутины**; ищутся тоже на типе. Нет протокола — с 3.11 `TypeError`.
- `@asynccontextmanager` (3.7) — то же, что `@contextmanager`, но на асинхронном генераторе: `athrow` вместо `throw`. Правило `try/finally` действует так же; кроме того, при отмене задачи в `yield` прилетает `CancelledError`, и `finally` — единственное, что гарантирует очистку.
- `AsyncExitStack`: `await st.enter_async_context(cm)`, `push_async_callback`; обычные `enter_context`/`callback` тоже работают.
- Подробно — в фазе 3 (asyncio): там `TaskGroup` и `asyncio.timeout` сами являются асинхронными контекстными менеджерами.

## 9. Мост к Odoo 19

### `Cursor` как контекстный менеджер

`odoo/sql_db.py`, `BaseCursor` (строки 228–245):

```py
def __enter__(self):
    return self

def __exit__(self, exc_type, exc_value, traceback):
    try:
        if exc_type is None:
            self.commit()
    finally:
        self.close()
```

Обрати внимание: **`rollback()` здесь нет**. При ошибке `__exit__` просто закрывает курсор, а уже `Cursor._close` (строки 530–558) делает `self._obj.close()`, затем `self.rollback()` — с хуками `prerollback`/`postrollback` — и возвращает соединение в пул. Ещё одна деталь: `__exit__` возвращает `None`, то есть **никогда не подавляет** исключение. А если упадёт сам `commit()` (например, нарушение ограничения при финальном `flush()` или ошибка сериализации на `COMMIT`), `finally` всё равно закроет курсор с откатом, а исключение из `commit()` выйдет из `with` наружу.

Типичное использование — `odoo/service/model.py`, `dispatch` (строка 131):

```py
with registry.cursor() as cr:
    api.Environment(cr, api.SUPERUSER_ID, {})['res.users']._check_uid_passwd(uid, passwd)
    res = execute_cr(cr, uid, model, method_, args, kw)
registry.signal_changes()
```

`Registry.cursor()` (`odoo/orm/registry.py`, строка 1215) возвращает новый курсор; в docstring: *«The cursor itself may be used as a context manager to commit/rollback and close automatically»*. Хороший контраст — две соседние функции реестра: `signal_changes` (строки 1160–1190) пишет в таблицы `orm_signaling_*` через `with self.cursor() as cr:` — нужен коммит; а `reset_changes` (строка 1195) делает `with closing(self.cursor()) as cr:` — `closing` вызовет только `close()`, то есть **без коммита и с откатом**: курсор нужен лишь для чтения при повторной настройке моделей.

### `cr.savepoint()`: `Savepoint` и `_FlushingSavepoint`

`odoo/sql_db.py`, строки 87–151:

```py
class Savepoint:
    def __init__(self, cr):
        self.name = str(uuid.uuid1())
        self._cr = cr
        self.closed = False
        cr.execute('SAVEPOINT "%s"' % self.name)      # уже в конструкторе!

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close(rollback=exc_type is not None)

    def rollback(self):
        self._cr.execute('ROLLBACK TO SAVEPOINT "%s"' % self.name)

    def _close(self, rollback):
        if rollback:
            self.rollback()
        self._cr.execute('RELEASE SAVEPOINT "%s"' % self.name)
        self.closed = True
```

Что здесь интересно с точки зрения протокола:

- **`SAVEPOINT` выполняется в `__init__`, а не в `__enter__`.** Поэтому `sp = cr.savepoint()` без `with` — тоже рабочий вариант: так делает `BaseModel.load` (`odoo/orm/models.py`, строки 921 и далее): создаёт точку один раз, многократно вызывает `savepoint.rollback()` по ошибочным строкам импорта и в конце — `savepoint.close(rollback=False)`. Docstring класса прямо говорит: точку можно откатывать *«as many times as they want»*.
- **Ошибка → `ROLLBACK TO` + `RELEASE`, успех → только `RELEASE`.** Исключение не подавляется (`__exit__` возвращает `None`), то есть `with cr.savepoint():` откатывает часть транзакции, но ошибку всё равно надо ловить снаружи — отсюда привычный шаблон `try: with cr.savepoint(): ... except IntegrityError: ...`.
- **`closing(cr.savepoint())` — безусловный откат** (так написано в docstring): `closing` вызывает `close()` без аргументов, а у `close` по умолчанию `rollback=True`. Odoo использует это в тестовом декораторе `warmup` (`odoo/tests/common.py`, строка 2721): прогреть кэши и откатить всё, что изменилось.
- `cr.savepoint(flush=True)` (по умолчанию) возвращает **`_FlushingSavepoint`**: перед `SAVEPOINT` делает `cr.flush()` (ORM записывает накопленные изменения в SQL), при откате — `cr.clear()` (сбрасывает кэш ORM и precommit-хуки), при успешном закрытии — ещё один `flush()`. И тонкость: если этот финальный `flush()` упал, `except Exception: rollback = True; raise` + `finally: super()._close(rollback)` откатывают точку, — то есть «успешный» выход из `with` может превратиться в откат.

### `ExitStack` в ядре и одна тонкость `@contextmanager`

`Registry.new` (`odoo/orm/registry.py`, строки 202–221) отключает GC на время загрузки модулей при первом запуске:

```py
exit_stack = ExitStack()
try:
    ...
    if first_registry and not update_module:
        exit_stack.enter_context(gc.disabling_gc())
    with borrow_request():
        load_modules(...)
except Exception:
    reset_modules_state(db_name)
    raise
finally:
    exit_stack.close()
```

Здесь `ExitStack` нужен ради **условного** контекста: «войти, только если условие истинно» без дублирования тела. (Альтернатива — `with (gc.disabling_gc() if cond else nullcontext()):`.)

А теперь сам `disabling_gc` (`odoo/tools/gc.py`, строки 95–106):

```py
@contextlib.contextmanager
def disabling_gc():
    """Disable gc in the context manager."""
    if not gc.isenabled():
        yield False
        return
    gc.disable()
    _logger.debug('disabled, counts %s', gc.get_count())
    yield True
    counts = gc.get_count()
    gc.enable()
    _logger.debug('enabled, counts %s', counts)
```

**`try/finally` вокруг `yield` нет** — ловушка №1 из раздела 5. Я проверил на этом коде: `with disabling_gc(): raise ValueError` оставляет `gc.isenabled() == False`. Почему в Odoo это не баг на практике:

- в `Registry.new` выход идёт через `exit_stack.close()`, а это `__exit__(None, None, None)` — генератор получает `next()`, а не `throw()`, и доходит до `gc.enable()` даже когда `load_modules` упал (это тоже проверено);
- в `load_server_wide_modules` (`odoo/service/server.py`, строка 1519) тело `with` ловит `Exception` на каждый модуль сам.

То есть корректность держится на том, **как** его вызывают. Хороший пример для код-ревью: «почему это работает, и что сломается, если завтра кто-то напишет обычный `with`».

### Тесты: `enterContext`, `patch`, `assertRaises` с `pop_all`

- **`BaseCase.enterContext(cm)`** (`odoo/tests/common.py`, строки 450–461) и `_enter_context` (строки 265–277): ищет методы на типе (с тем же комментарием, что в `contextlib`), вызывает `__enter__` и регистрирует `addCleanup(exit, cm, None, None, None)`. В `unittest.TestCase` такой метод есть с 3.11, а Odoo 19 поддерживает 3.10 — вероятно, поэтому у Odoo своя реализация.
- **`self.patch(obj, key, val)`** (строка 426): `patch.object(...).start()` + `addCleanup(patcher.stop)` — контекстный менеджер `mock.patch`, разложенный на `__enter__` сейчас и `__exit__` в cleanup. Cleanup-и тоже выполняются в LIFO, как `ExitStack`.
- **`TransactionCase.setUp`** (строки 1143–1144): `savepoint = Savepoint(self.cr)` + `self.addCleanup(savepoint.close)` — каждый тест в своей точке сохранения, которая в конце **откатывается** (`close()` по умолчанию `rollback=True`).
- **`assertRaises` как контекстный менеджер** (`_assertRaises`, строки 501–529) — лучший учебный пример `pop_all` в Odoo:

```py
@contextmanager
def _assertRaises(self, exception, *, msg=None):
    with ExitStack() as init:
        if self.env:
            init.enter_context(self.env.cr.savepoint())
            ...
        with ExitStack() as inner:
            cm = inner.enter_context(super().assertRaises(exception, msg=msg))
            # *moves* the cleanups from init to inner, ...
            inner.push(init.pop_all())
            yield cm
```

Зачем такой «танец»: savepoint открывается **до** `assertRaises` — если упадёт сама подготовка (в `init`), это не будет принято за «ожидаемую» ошибку, а savepoint штатно закроет `init`. Но закрыться savepoint должен **раньше**, чем `assertRaises` проглотит исключение: останься он во внешнем `init`, он увидел бы уже подавленное исключение (`exc_type is None`) и сделал бы только `RELEASE` без отката — а после SQL-ошибки транзакция PostgreSQL находится в состоянии aborted, и следующий запрос теста упал бы. `inner.push(init.pop_all())` переносит закрытие savepoint во внутренний стек **поверх** `assertRaises`: по LIFO сначала savepoint получает исключение и делает `ROLLBACK TO`, потом `assertRaises` проверяет тип и подавляет его. Итог: ожидаемая ошибка проверена, а транзакция теста снова пригодна для работы.

Ещё пример со скобками 3.10: `_patchExecute` (строки 542–546):

```py
with (
    patch('odoo.sql_db.Cursor.execute', execute),
    patch.object(self.env.registry, 'unaccent', lambda x: x),
):
    yield actual_queries
```

### `mute_logger`: и менеджер, и декоратор

`odoo/tools/misc.py`, строки 746–783: класс-наследник `logging.Handler`. `__enter__` для каждого логгера сохраняет `(handlers, propagate)` в `self.old_params[logger_name]` и ставит себя единственным обработчиком; `__exit__` восстанавливает. `__call__` делает его декоратором (`with self: return func(...)`) — **без** `ContextDecorator`, вручную.

Тонкость: `__enter__` возвращает `None` (так что `with mute_logger(...) as m:` даст `m = None`), а главное — **экземпляр нереентерабелен**. В `TransactionCase` он лежит в атрибуте класса: `muted_registry_logger = mute_logger(odoo.orm.registry._logger.name)` (строка 1005). Если тот же экземпляр войти вложенно, внутренний `__enter__` перезапишет `old_params` уже заглушёнными значениями. Проверил на точной копии класса:

```py
m = mute_logger("x.y")
with m:
    with m:
        pass
# логгер после выхода: handlers=[<mute_logger>], propagate=False — заглушён навсегда
```

В ядре Odoo так не делают, но это ровно та разница между **reusable** (можно использовать много раз последовательно) и **reentrant** (можно вкладывать сам в себя), которую документация `contextlib` разбирает в разделе «Single use, reusable and reentrant context managers». Безопасный вариант — хранить сохранённое состояние в стеке (списке), а не в словаре по имени.

## 10. Итоговая шпаргалка

| Вопрос | Ответ |
| --- | --- |
| Где ищутся `__enter__`/`__exit__` | на `type(obj)` через `_PyObject_LookupSpecial` / `LOAD_SPECIAL`; экземпляр не смотрится |
| Нет протокола | `TypeError` с 3.11 (раньше `AttributeError`) |
| Аргументы `__exit__` | `(None, None, None)` или `(type(e), e, e.__traceback__)` |
| Подавить исключение | вернуть истину из `__exit__`; на нормальном пути результат игнорируется |
| Опкоды | 3.11–3.13: `BEFORE_WITH`; 3.14: `LOAD_SPECIAL`; везде `WITH_EXCEPT_START` и таблица исключений |
| `@contextmanager` | `next` на входе, `throw` при ошибке; нужен `try/finally`; одноразовый, как декоратор — многоразовый |
| `ExitStack` | deque колбэков, LIFO, цепочка `__context__`, `pop_all` = передача владения |
| Odoo | `Cursor`: commit при успехе, `close()` с rollback всегда; `Savepoint`: `ROLLBACK TO`, затем `RELEASE`, исключение не глотает |

## Практическое задание

Без Odoo, только stdlib (`sqlite3` умеет `SAVEPOINT`): `conn = sqlite3.connect(":memory:", isolation_level=None)`.

1. Напиши класс `Atomic(conn)` — аналог `cr.savepoint()`: `SAVEPOINT` при входе, `ROLLBACK TO` + `RELEASE` при исключении, `RELEASE` при успехе, исключение **не** подавляется. Сделай его вложенным (у каждой точки своё имя) и проверь: ошибка во внутреннем блоке откатывает только внутренние вставки.
2. Перепиши то же через `@contextmanager` с `try/except/else` и докажи тестом, что без `raise` в `except` исключение проглатывается.
3. Напиши `@contextmanager timer(name)`, который логирует время даже при исключении и не подавляет его; покажи, что его можно повесить декоратором на функцию и вызвать её дважды.
4. Функция `open_all(paths)` на `ExitStack` + `pop_all()`: если любой файл не открылся — уже открытые закрыты; при успехе возвращается стек, который закрывает вызывающий.
5. Тест на `unittest`: используй `self.enterContext(...)` и `self.addCleanup(...)` и выведи порядок закрытия. Объясни, почему он LIFO.

Результат: код, вывод и одна фраза: какой из менеджеров в Odoo-коде стоит переписать и почему.

## Вопросы для самопроверки

1. Что выполняет CPython на строке `with cm as x:` в 3.13 и в 3.14 (`BEFORE_WITH` против `LOAD_SPECIAL`)? Когда и с какими аргументами вызывается `__exit__`, что происходит с его возвращаемым значением на нормальном пути и при исключении? Почему `obj.__enter__ = ...` на экземпляре не работает и какое исключение будет?
2. Что происходит внутри `@contextmanager`, когда в теле `with` возникает исключение? Почему без `try/finally` ресурс не освобождается, откуда `generator didn't stop`, и почему объект нельзя использовать дважды, а декоратор — можно? Опасен ли `odoo.tools.gc.disabling_gc` и почему в `Registry.new` он всё же работает?
3. Объясни паттерн `ExitStack.pop_all()` и как его использует `_assertRaises` в `odoo/tests/common.py`: почему savepoint должен закрыться раньше, чем `assertRaises` проверит исключение? Чем `with cr.savepoint():` отличается от `with closing(cr.savepoint()):` и от `with registry.cursor() as cr:` по поведению при успехе и при ошибке?

## Источники

- [PEP 343 — The "with" Statement](https://peps.python.org/pep-0343/)
- [Python docs: The with statement (справочник языка)](https://docs.python.org/3/reference/compound_stmts.html#the-with-statement)
- [Python docs: With Statement Context Managers (модель данных)](https://docs.python.org/3/reference/datamodel.html#with-statement-context-managers)
- [Python docs: contextlib](https://docs.python.org/3/library/contextlib.html)
- [Python docs: dis — BEFORE\_WITH, LOAD\_SPECIAL, WITH\_EXCEPT\_START](https://docs.python.org/3/library/dis.html)
- [What's New In Python 3.11 (TypeError вместо AttributeError)](https://docs.python.org/3/whatsnew/3.11.html)
- [What's New In Python 3.10 (parenthesized context managers)](https://docs.python.org/3/whatsnew/3.10.html)
- [PEP 617 — New PEG parser for CPython](https://peps.python.org/pep-0617/)
- [CPython 3.13.5: Python/bytecodes.c (BEFORE\_WITH, WITH\_EXCEPT\_START, \_CALL)](https://github.com/python/cpython/blob/v3.13.5/Python/bytecodes.c)
- [CPython 3.14.0: Python/bytecodes.c (\_LOAD\_SPECIAL, WITH\_EXCEPT\_START)](https://github.com/python/cpython/blob/v3.14.0/Python/bytecodes.c)
- [CPython 3.14.0: Python/ceval.c (\_Py\_SpecialMethods, сообщения об ошибках)](https://github.com/python/cpython/blob/v3.14.0/Python/ceval.c)
- [CPython 3.13.5: Objects/typeobject.c (\_PyObject\_LookupSpecial)](https://github.com/python/cpython/blob/v3.13.5/Objects/typeobject.c)
- [CPython 3.14.0: Lib/contextlib.py](https://github.com/python/cpython/blob/v3.14.0/Lib/contextlib.py)
- [odoo/sql\_db.py (ветка 19.0): BaseCursor, Savepoint, \_FlushingSavepoint](https://github.com/odoo/odoo/blob/19.0/odoo/sql_db.py)
- [odoo/orm/registry.py (ветка 19.0): cursor(), new()](https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py)
- [odoo/tools/gc.py (ветка 19.0): disabling\_gc](https://github.com/odoo/odoo/blob/19.0/odoo/tools/gc.py)
- [odoo/tools/misc.py (ветка 19.0): mute\_logger](https://github.com/odoo/odoo/blob/19.0/odoo/tools/misc.py)
- [odoo/tests/common.py (ветка 19.0): enterContext, \_assertRaises, warmup](https://github.com/odoo/odoo/blob/19.0/odoo/tests/common.py)
- [odoo/service/model.py (ветка 19.0): dispatch](https://github.com/odoo/odoo/blob/19.0/odoo/service/model.py)
- [odoo/orm/models.py (ветка 19.0): BaseModel.load](https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py)
