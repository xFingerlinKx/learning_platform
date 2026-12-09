---
title: 'Обработка исключений: raise from, add_note, ExceptionGroup, except*, zero-cost'
slug: exception-handling-exception-groups
direction: backend
module: functions-generators
order: 280
level: advanced
kind: lesson
est_minutes: 30
summary: Иерархия исключений, сцепление __cause__ и __context__, add_note, ExceptionGroup и except*, zero-cost исключения и odoo.exceptions.
outcomes:
- Иерархия BaseException и Exception
- Сцепление __context__ и __cause__
- ExceptionGroup и except*
- Zero-cost исключения и правила на границах
prerequisites: []
tags:
- python
- exceptions
- exception-groups
- cpython
applies_to:
- python-3.13
- odoo-19
sources:
- title: 'Справочник языка: The try statement, The raise statement'
  url: https://docs.python.org/3/reference/compound_stmts.html#the-try-statement
- title: Built-in Exceptions — иерархия, exception context, add_note, ExceptionGroup
  url: https://docs.python.org/3/library/exceptions.html
- title: 'Tutorial: Errors and Exceptions (8.9 ExceptionGroup, 8.10 notes)'
  url: https://docs.python.org/3/tutorial/errors.html
- title: traceback — format_exception, TracebackException, clear_frames
  url: https://docs.python.org/3/library/traceback.html
- title: dis — PUSH_EXC_INFO, CHECK_EXC_MATCH, CHECK_EG_MATCH, POP_EXCEPT, RERAISE
  url: https://docs.python.org/3/library/dis.html
- title: PEP 3134 — Exception Chaining and Embedded Tracebacks
  url: https://peps.python.org/pep-3134/
status: published
updated: 2026-12-09
lang: ru
---

Это последний урок модуля 1.4. В [Урок #19: байткод, dis и специализирующий интерпретатор](/directions/backend/lessons/bytecode-dis-specializing-interpreter/) мы научились читать байткод, в [Урок #14: циклический сборщик мусора](/directions/backend/lessons/cyclic-garbage-collector/) разобрали циклический сборщик, в [Урок #24: генераторы — send, throw, close и yield from](/directions/backend/lessons/generators-send-throw-yield-from/) — `throw`/`close` у генераторов, а в [Урок #26: контекстные менеджеры — with изнутри, contextlib и ExitStack](/directions/backend/lessons/context-managers-contextlib-exitstack/) — `with`, `WITH_EXCEPT_START` и `Savepoint`. Сегодня всё это сходится в исключениях. В Odoo `UserError` и `ValidationError` бросают тысячи раз, но обычно остаются вопросы: почему в логе бывает «During handling of the above exception, another exception occurred», а бывает «The above exception was the direct cause»; куда девается `e` после `except`; почему `try` в 3.11+ ничего не стоит, пока ничего не упало; почему сохранённое исключение держит в памяти чужие локальные переменные; что такое `except*`; и как именно `UserError` откатывает транзакцию, а serialization failure приводит к повтору запроса.

Все прогоны — **CPython 3.13.5**; где вывод отличается, я отдельно проверил на 3.12.16 и 3.14.10. Odoo — ветка 19.0, коммит `c647cc9` (30.11.2026); номера строк — по нему. Исходники CPython — теги v3.13.5 и v3.14.0.

## 1. Иерархия: `BaseException` против `Exception`

Корень всего — `BaseException`. У него в 3.13 пять прямых встроенных наследников (проверено через `BaseException.__subclasses__()`):

```text
BaseException
├── SystemExit            # sys.exit()
├── KeyboardInterrupt     # Ctrl+C
├── GeneratorExit         # gen.close() — урок #24
├── BaseExceptionGroup    # PEP 654, 3.11
│   └── ExceptionGroup    # наследует и BaseExceptionGroup, и Exception
└── Exception             # всё «обычное»: ValueError, KeyError, OSError, ...
```

Зачем такое разделение? `Exception` — это **ошибки программы**, которые разумно ловить. Наследники `BaseException` напрямую — это **сигналы управления**: «процесс завершается», «пользователь нажал Ctrl+C», «генератор закрывают». Если бы `KeyboardInterrupt` был подклассом `Exception`, то каждый `except Exception: log(...)` в цикле делал бы программу неубиваемой. Поэтому правило:

- `except Exception:` — допустимо на границе системы (обработчик запроса, воркер очереди), с логированием;
- голый `except:` (= `except BaseException:`) — почти всегда баг: он глотает `SystemExit` и `KeyboardInterrupt`. Если очень нужно — только с `raise` в конце, например для отката ресурсов;
- `asyncio.CancelledError` с 3.8 — тоже прямой наследник `BaseException` (проверено: `CancelledError.__base__` → `BaseException`) именно затем, чтобы `except Exception` в корутине не съедал отмену задачи.

Детали, которые всплывают на собеседованиях:

- `IOError` и `EnvironmentError` — просто алиасы `OSError` (`IOError is OSError` → `True`), это результат **PEP 3151** (3.3). Там же `OSError.__new__` научился подбирать подкласс по `errno`: `OSError(2, "x")` создаёт **`FileNotFoundError`** — проверено на 3.12–3.14.
- С 3.11 `asyncio.TimeoutError is TimeoutError` → `True`.
- `StopIteration` — наследник `Exception`, но выпустить его из генератора нельзя: по **PEP 479** он превращается в `RuntimeError("generator raised StopIteration")`, а исходный `StopIteration` лежит в `__cause__` — это мы видели в уроке #24.
- `KeyError` наследует `LookupError`, как и `IndexError`. Ловить `LookupError` — законный способ сказать «ключа или индекса нет».

## 2. Своя иерархия исключений для приложения или библиотеки

Иерархия исключений — это часть **публичного API**. Вызывающий код обрабатывает ошибки через `isinstance`-проверки, поэтому классы нужно проектировать под вопрос «**как отреагирует вызывающий?**», а не «где произошло».

```py
class PaymentError(Exception):
    """Корень библиотеки: `except PaymentError` ловит всё наше и ничего чужого."""

class PaymentConfigError(PaymentError):
    """Ошибка конфигурации: повтор не поможет, нужен администратор."""

class PaymentDeclined(PaymentError):
    """Банк отказал: показать пользователю, не ретраить."""
    def __init__(self, reason_code: str, message: str = "payment declined"):
        super().__init__(reason_code, message)   # ВСЕ аргументы — в args
        self.reason_code = reason_code

class PaymentTemporaryError(PaymentError):
    """Сеть или 5xx у провайдера: можно повторить с backoff."""

class PaymentNotFound(PaymentError, LookupError):
    """Микс со встроенным: ловится и `except PaymentError`, и `except LookupError`."""
```

Правила, которые я бы требовал на ревью:

1. **Один корень на пакет.** Пользователь библиотеки пишет `except PaymentError` и уверен, что не поймал чужой `KeyError` из-за бага.
2. **Ветки — по стратегии обработки**: повторяемые и неповторяемые, видимые пользователю и внутренние. Именно так устроен Odoo: `UserError` — «показать пользователю и откатить», `ConcurrencyError` — «повторить» (раздел 9).
3. **Микс со встроенным классом** (`PaymentNotFound(PaymentError, LookupError)`) позволяет существующему коду с `except LookupError` продолжать работать. Так делает и сама stdlib: `json.JSONDecodeError` — подкласс `ValueError`.
4. **Данные — в атрибутах**, а не в тексте сообщения. Парсить `str(e)` регулярным выражением — антипаттерн; `e.reason_code` — контракт.
5. **Свой `__init__` должен передавать все свои аргументы в `super().__init__`.** Это не стилистика: `BaseException.__reduce__` возвращает `(type(self), self.args)`, то есть при `pickle.loads` исключение пересоздаётся вызовом `cls(*args)`. Если `args` не совпадают с сигнатурой `__init__`, распаковка падает. Это важно для `multiprocessing`, `concurrent.futures.ProcessPoolExecutor` и очередей задач, которые передают исключения между процессами.

Живой пример из Odoo 19 — `CacheMiss` (`odoo/exceptions.py`, строка 87):

```py
class CacheMiss(KeyError):
    def __init__(self, record, field):
        super().__init__("%r.%s" % (record, field.name))
```

Я скопировал этот класс и `RedirectWarning` без Odoo и прогнал `pickle` на 3.12–3.14:

```text
CacheMiss pickle FAIL: TypeError CacheMiss.__init__() missing 1 required positional argument: 'field'
RedirectWarning pickle OK: ('m', 42, 'Go', None)
UserError pickle OK: ('x',)
reduce: (<class '__main__.CacheMiss'>, ("'r'.f",))
```

Для `CacheMiss` это не баг: он живёт только внутри одного процесса ORM. А вот `RedirectWarning` передаёт в `super()` все четыре аргумента — и пиклится. Для своей библиотеки бери второй вариант. Мелочь: `str(KeyError("x"))` возвращает `"'x'"` с кавычками (у `KeyError` свой `__str__` через `repr`), поэтому и `str(CacheMiss(...))` будет в кавычках.

## 3. Сцепление исключений: `__context__`, `__cause__`, `__suppress_context__`

**PEP 3134** (Python 3.0) дал каждому исключению три атрибута:

- `__context__` — исключение, которое **обрабатывалось** в момент, когда было брошено новое. Ставится **автоматически** (неявное сцепление);
- `__cause__` — явная причина из `raise X from Y`;
- `__suppress_context__` — флаг «не печатать `__context__`». `raise ... from` выставляет его в `True`.

Прогон на 3.13.5 (одинаково на 3.12 и 3.14):

```py
def explicit():
    try:
        {}["x"]
    except KeyError as e:
        raise ValueError("bad config") from e

def implicit():
    try:
        {}["x"]
    except KeyError:
        raise ValueError("bad config")

def from_none():
    try:
        {}["x"]
    except KeyError:
        raise ValueError("bad config") from None
```

```text
explicit  cause= KeyError('x') context= KeyError('x') suppress= True
implicit  cause= None          context= KeyError('x') suppress= False
from_none cause= None          context= KeyError('x') suppress= True
```

| Конструкция | `__cause__` | `__context__` | `__suppress_context__` | Что печатает traceback |
| --- | --- | --- | --- | --- |
| `raise X` внутри `except` | `None` | исходное | `False` | «During handling of the above exception, another exception occurred» |
| `raise X from E` | `E` | исходное | `True` | «The above exception was the direct cause of the following exception» |
| `raise X from None` | `None` | исходное | `True` | только `X` |

Что здесь важно:

- **`__context__` ставится всегда**, даже при `from None`. `from None` не удаляет контекст, а только прячет его при печати: объект `KeyError` по-прежнему доступен через `v.__context__` (проверено). Значит, и память он держит тоже.
- Правило печати в модуле `traceback`: если `__cause__` не `None` — печатается причина; иначе, если `__suppress_context__` ложно и `__context__` не `None` — печатается контекст.
- Смысл двух сообщений разный. «During handling…» обычно означает **баг в обработчике**: пока обрабатывали одно, упали на другом. «Direct cause» — осознанный перевод ошибки нижнего уровня в ошибку верхнего: `IntegrityError` → `ValidationError`.
- `raise X from E` работает и **вне** `except`: `raise RuntimeError("r") from KeyError("k")` даёт `__cause__=KeyError('k')`, `__context__=None`.
- `from KeyError` (класс, а не экземпляр) — класс будет вызван без аргументов: `__cause__ = KeyError()`. `from 42` → `TypeError: exception causes must derive from BaseException`.
- Исключение из `finally` получает в `__context__` то, которое летело через `finally`, а исходное **теряется** для `except` выше. `return` в `finally` вообще глотает исключение — с 3.14 на это есть `SyntaxWarning` (PEP 765).

### `raise` против `raise e`

```py
def bare():
    try: {}["x"]
    except KeyError: raise          # строка 60

def named():
    try: {}["x"]                    # строка 63
    except KeyError as e: raise e   # строка 64
```

```text
bare  [('<module>', 66), ('bare', 60)]
named [('<module>', 66), ('named', 64), ('named', 63)]
```

Голый `raise` компилируется в `RERAISE` и восстанавливает исходный трейсбек как есть. `raise e` — это новый `RAISE_VARARGS`: к уже существующему `__traceback__` добавляется ещё одна запись для текущей строки. Ошибки это не вызывает, но шумит в логах. Внутри `except` используй голый `raise`.

### Как это устроено в CPython

`raise X from Y` компилируется в `RAISE_VARARGS 2`, который вызывает `do_raise()` в `Python/ceval.c`. Там класс-причина инстанцируется, `None` превращается в `NULL`, а затем вызывается `PyException_SetCause` из `Objects/exceptions.c`:

```c
void
PyException_SetCause(PyObject *self, PyObject *cause)
{
    PyBaseExceptionObject *base_self = _PyBaseExceptionObject_cast(self);
    base_self->suppress_context = 1;      /* вот откуда True */
    Py_XSETREF(base_self->cause, cause);
}
```

Неявный `__context__` ставит `_PyErr_SetObject` в `Python/errors.c`. Он берёт **текущее обрабатываемое** исключение (`_PyErr_GetTopmostException(tstate)->exc_value` — то, что положил на стек `PUSH_EXC_INFO`, см. раздел 6) и записывает его в `__context__` нового. Перед этим он проходит по цепочке контекстов и **разрывает цикл**, если новое исключение уже встречается в ней. Для обнаружения уже существующих циклов используется алгоритм Флойда («черепаха и заяц») — это прямо написано в комментарии к коду. Поэтому повторный `raise a` внутри `except KeyError as a` не делает `a.__context__ = a` (проверено: `context is self? False`).

## 4. `add_note` и `__notes__` (PEP 678, Python 3.11)

Частая задача: внизу стека упал `int("abc")`, а наверху хочется знать, **какая строка CSV и какой партнёр**. Раньше было два плохих варианта: обернуть в новое исключение (меняется тип, ломаются `except ValueError` выше) или переписать `e.args` (хрупко). PEP 678 добавил заметки:

```py
try:
    try:
        int("abc")
    except ValueError as e:
        e.add_note("while parsing partner.ref for id=42")
        e.add_note("file: import.csv, row 17")
        raise
except ValueError as e:
    print(e.__notes__)
```

```text
['while parsing partner.ref for id=42', 'file: import.csv, row 17']
ValueError: invalid literal for int() with base 10: 'abc'
while parsing partner.ref for id=42
file: import.csv, row 17
```

Как это устроено (`BaseException_add_note` в `Objects/exceptions.c`):

- `__notes__` **не существует**, пока не добавлена первая заметка (`hasattr(ValueError(), "__notes__")` → `False`). `add_note` достаёт атрибут через `PyObject_GetOptionalAttr`, при отсутствии создаёт `list` и делает `append`.
- Заметка должна быть `str`: `add_note(42)` → `TypeError`. В 3.12/3.13 текст ошибки — `note must be a str, not 'int'`, в 3.14 — `add_note() argument must be str, not int`.
- Если кто-то положил в `__notes__` не список, `add_note` падает с `TypeError: Cannot add note: __notes__ is not a list`.
- Заметки печатает модуль `traceback` (и `traceback.format_exception`) после строки с сообщением.
- Тип и `args` не меняются, поэтому **все `except` выше продолжают работать** — это главное отличие от оборачивания.
- CPython сам пользуется этим механизмом: если исключение не удалось нормализовать, `_PyErr_SetObject` добавляет заметку через `_PyException_AddNote`.

Когда что выбирать:

| Ситуация | Инструмент |
| --- | --- |
| Добавить контекст, не меняя тип | `e.add_note(...)`  • `raise` |
| Перевести ошибку нижнего слоя в ошибку своего API | `raise MyError(...) from e` |
| Скрыть детали реализации (внутренний `KeyError`) | `raise MyError(...) from None` |
| Несколько независимых ошибок сразу | `ExceptionGroup` (раздел 5) |

## 5. `ExceptionGroup` и `except*` (PEP 654, Python 3.11)

Обычное исключение описывает **одну** ошибку. Но бывают ситуации, где одновременно происходит несколько независимых ошибок: `asyncio.TaskGroup` (упали три задачи из десяти), пакетная валидация, параллельные запросы к нескольким сервисам, ошибка в `__exit__` при уже летящем исключении. PEP 654 добавил контейнер-исключение и новый синтаксис для работы с ним.

### Конструирование

```py
eg = ExceptionGroup("batch", [
    ValueError(1),
    TypeError(2),
    ExceptionGroup("inner", [ValueError(3), KeyError(4)]),
])
```

Правила (проверено на 3.12–3.14, реализация — `BaseExceptionGroup_new` в `Objects/exceptions.c`):

- Список должен быть **непустым**: `ExceptionGroup("m", [])` → `ValueError: second argument (exceptions) must be a non-empty sequence`.
- `ExceptionGroup` может содержать только наследников `Exception`: `ExceptionGroup("m", [KeyboardInterrupt()])` → `TypeError: Cannot nest BaseExceptions in an ExceptionGroup`.
- `BaseExceptionGroup(...)` **сам выбирает класс**: если все вложенные — `Exception`, получится `ExceptionGroup`; если есть `KeyboardInterrupt` — останется `BaseExceptionGroup`.
- Группа — это дерево: вложенные группы сохраняются как есть, `eg.exceptions` — кортеж непосредственных детей (здесь их 3).

### `split` и `subgroup`

```text
eg.split(ValueError):
  match: ExceptionGroup('batch', [ValueError(1), ExceptionGroup('inner', [ValueError(3)])])
  rest:  ExceptionGroup('batch', [TypeError(2), ExceptionGroup('inner', [KeyError(4)])])
eg.subgroup(KeyError):
  ExceptionGroup('batch', [ExceptionGroup('inner', [KeyError(4)])])
```

- **Структура дерева сохраняется**: `KeyError(4)` остаётся внутри `inner`, а пустые ветви выбрасываются.
- Условие — тип, кортеж типов или предикат: `eg.subgroup(lambda e: isinstance(e, ValueError) and e.args[0] > 1)`.
- Новые узлы создаются методом `derive(excs)`, после чего `split` копирует в них `__traceback__`, `__cause__`, `__context__` и `__notes__` (проверено: у части после `split` остались и заметка, и `__cause__`).
- **Ловушка для своих подклассов**: если `derive` не переопределён, части становятся обычными `ExceptionGroup`, а не твоим `MyEG` (проверено). Хочешь сохранить тип — переопредели `derive`.

### `except*`

```py
def run(exc):
    try:
        raise exc
    except* ValueError as g:
        print("VE handler got", repr(g))
    except* KeyError as g:
        print("KE handler got", repr(g))

try:
    run(eg)
except* TypeError as g:
    print("outer got leftover", repr(g))
```

```text
VE handler got ExceptionGroup('batch', [ValueError(1), ExceptionGroup('inner', [ValueError(3)])])
KE handler got ExceptionGroup('batch', [ExceptionGroup('inner', [KeyError(4)])])
outer got leftover ExceptionGroup('batch', [TypeError(2)])
```

Семантика, которую надо знать наизусть:

1. В отличие от `except`, **может выполниться несколько** `except*`-веток: каждая забирает свою подгруппу через `split`, а остаток идёт к следующей.
2. Каждая ветка выполняется **не больше одного раза** и получает **группу**, а не отдельное исключение: `g` здесь — `ExceptionGroup`, даже если совпал один лист.
3. Всё, что не совпало ни с одной веткой, **бросается дальше** одной группой с исходной структурой.
4. **Голое исключение** оборачивается: `run(ValueError("naked"))` выдал `ExceptionGroup('', (ValueError('naked'),))`. Но если голое исключение не совпало ни с одной веткой, наружу летит **оно само**, без обёртки (проверено: `TypeError('naked2')`).
5. Если обработчик сам бросает исключение, итог — **новая** группа: `ExceptionGroup('', [RuntimeError('handler failed'), ExceptionGroup('g', [TypeError(2)])])`; у `RuntimeError` в `__context__` — обработанная подгруппа `ExceptionGroup('g', [ValueError(1)])`.
6. `return`, `break`, `continue` внутри `except*` — `SyntaxError: 'break', 'continue' and 'return' cannot appear in an except* block`. Причина: не определено, что делать с остальными ветками и остатком.
7. `except* ExceptionGroup` запрещён. Это проверяется **во время выполнения**, а не компиляции: `TypeError: catching ExceptionGroup with except* is not allowed. Use except instead.` Смешивать `except` и `except*` в одном `try` нельзя.
8. Обычный `except ExceptionGroup` по-прежнему работает — группа является обычным исключением.

## 6. Как это устроено внутри CPython: zero-cost исключения

### До 3.11: стек блоков

В 3.10 и раньше `try` компилировался в `SETUP_FINALLY`, который **во время выполнения** клал запись на стек блоков фрейма, и `POP_BLOCK` в конце тела. Это две инструкции на каждый вход в `try`, даже если ничего не упало. В цикле на миллион итераций — миллион лишних push/pop.

### С 3.11: таблица исключений

В 3.11 (bpo-40222, документ `Objects/exception_handling_notes.txt` в 3.13, в 3.14 — `InternalDocs/exception_handling.md`) блоки убрали. Вместо них компилятор строит **статическую таблицу** `co_exceptiontable`: «если инструкция с offset из диапазона `[start, end)` бросила исключение, прыгни на `target`, обрежь стек до `depth`, и (если `lasti`) положи offset упавшей инструкции». Счастливый путь не выполняет ни одной лишней инструкции — на месте `try:` стоит `NOP` (он нужен только для номера строки).

Возьмём функцию:

```py
def f():
    try:
        g()
    except ValueError as e:
        h(e)
    finally:
        k()
```

`dis` на **CPython 3.13.5** (полный вывод для трёх версий — в `out1-python3.1x.txt`; комментарии мои):

```py
   4            NOP                                  # try: — ничего не делает

   5    L1:     LOAD_GLOBAL              1 (g + NULL)
                CALL                     0
                POP_TOP

   9    L2:     LOAD_GLOBAL              7 (k + NULL)  # finally на счастливом пути — инлайн
                CALL                     0
                POP_TOP
                RETURN_CONST             0 (None)

  --    L3:     PUSH_EXC_INFO                        # сохранить прежнее «обрабатываемое», сделать текущим новое

   6            LOAD_GLOBAL              2 (ValueError)
                CHECK_EXC_MATCH                      # PyErr_GivenExceptionMatches = isinstance для исключений
                POP_JUMP_IF_FALSE       21 (to L7)
                STORE_FAST               0 (e)

   7    L4:     LOAD_GLOBAL              5 (h + NULL)
                LOAD_FAST                0 (e)
                CALL                     1
                POP_TOP
        L5:     POP_EXCEPT                           # восстановить прежнее обрабатываемое
                LOAD_CONST               0 (None)
                STORE_FAST               0 (e)       # e = None
                DELETE_FAST              0 (e)       # del e   (раздел 7)
                JUMP_BACKWARD_NO_INTERRUPT 37 (to L2)

  --    L6:     LOAD_CONST               0 (None)    # упали ВНУТРИ обработчика: всё равно e = None; del e
                STORE_FAST               0 (e)
                DELETE_FAST              0 (e)
                RERAISE                  1

   6    L7:     RERAISE                  0           # тип не подошёл — бросить дальше

  --    L8:     COPY                     3
                POP_EXCEPT
                RERAISE                  1
        L9:     PUSH_EXC_INFO                        # finally на пути с исключением — копия k()

   9            LOAD_GLOBAL              7 (k + NULL)
                CALL                     0
                POP_TOP
                RERAISE                  0

  --   L10:     COPY                     3
                POP_EXCEPT
                RERAISE                  1
ExceptionTable:
  L1 to L2 -> L3 [0]
  L3 to L4 -> L8 [1] lasti
  L4 to L5 -> L6 [1] lasti
  L5 to L6 -> L9 [0]
  L6 to L8 -> L8 [1] lasti
  L8 to L9 -> L9 [0]
  L9 to L10 -> L10 [1] lasti
```

Как читать:

- **`L1 to L2 -> L3 [0]`**: если упало тело `try`, стек обрезается до глубины 0, на него кладётся исключение, и выполнение продолжается с `L3`.
- **`PUSH_EXC_INFO`** (в `Python/bytecodes.c`): кладёт на стек **прежнее** обрабатываемое исключение (или `None`) и делает новое текущим в `tstate->exc_info`. Именно его вернёт `sys.exception()` (3.11+) или `sys.exc_info()`, и именно его `_PyErr_SetObject` запишет в `__context__` следующего исключения (раздел 3).
- **`CHECK_EXC_MATCH`**: проверяет, что справа класс исключения или кортеж классов (иначе `TypeError`), и вызывает `PyErr_GivenExceptionMatches` — по сути `isinstance` с обходом кортежа.
- **`POP_EXCEPT`**: возвращает прежнее обрабатываемое исключение в `exc_info`. Поэтому после `except` `sys.exception()` снова `None` (проверено: `after: None`).
- **`RERAISE oparg`**: при `oparg=1` со стека берётся сохранённый `lasti` и восстанавливается `instr_ptr` фрейма — чтобы номер строки в трейсбеке указывал на исходную инструкцию, а не на служебный код. Отсюда флаг `lasti` в строках таблицы.
- **`finally` компилируется дважды**: инлайн на нормальном пути (`L2`) и как обработчик (`L9`) на пути с исключением. Для `with` — то же самое, мы это видели в уроке #26.
- **Конец обработчика `as e`** защищён отдельной строкой таблицы (`L4 to L5 -> L6`): даже если `h(e)` упадёт, `e` будет удалена.

### Раскрутка: что делает интерпретатор при ошибке

Метка `exception_unwind` в `Python/ceval.c` (3.13.5):

1. `get_exception_handler(code, offset, ...)` ищет строку таблицы для offset упавшей инструкции. Таблица закодирована varint-ами по 7 бит со стартовым битом у каждой записи, поэтому по ней можно делать **двоичный поиск**: при размере больше `MAX_LINEAR_SEARCH = 40` байт — бинарный, дальше линейный.
2. Записи нет → снять всё со стека фрейма и выйти из него (`exit_unwind`): исключение летит в вызывающий фрейм, и там всё повторяется.
3. Запись есть → снять стек до `depth`; если `lasti` — положить offset упавшей инструкции; положить исключение; прыгнуть на `target`.

Перед этим, на метке `error`, вызывается `PyTraceBack_Here(frame)` — к `__traceback__` добавляется узел для текущего фрейма. Так трейсбек и растёт по мере подъёма по стеку.

### Отличия версий

|  | 3.12.16 | 3.13.5 | 3.14.10 |
| --- | --- | --- | --- |
| Таблица | байтовые offset-ы (`4 to 22 -> 46`) | метки `L1..L10` | метки |
| Возврат в `finally` из `except` | `JUMP_BACKWARD` | `JUMP_BACKWARD_NO_INTERRUPT` | `JUMP_BACKWARD_NO_INTERRUPT` |
| После `POP_JUMP_IF_FALSE` | — | — | `NOT_TAKEN` (для мониторинга веток) |
| `return None` | `RETURN_CONST` | `RETURN_CONST` | `LOAD_CONST`  • `RETURN_VALUE` |

Набор опкодов обработки исключений (`PUSH_EXC_INFO`, `CHECK_EXC_MATCH`, `POP_EXCEPT`, `RERAISE`, `COPY 3`) во всех трёх версиях одинаковый.

### `except*` в байткоде

```py
   6            BUILD_LIST               0            # сюда копятся «что бросить дальше»
                COPY                     2
                LOAD_GLOBAL              2 (ValueError)
                CHECK_EG_MATCH                        # split: на стек (rest, match) или (exc, None)
                COPY                     1
                POP_JUMP_IF_NONE        22 (to L7)
                STORE_FAST               0 (eg)
   7    L4:     ...                                   # тело обработчика
  ...
   8    L8:     LOAD_GLOBAL              6 (TypeError)
                CHECK_EG_MATCH                        # вторая ветка работает с остатком
  ...
  --   L13:     CALL_INTRINSIC_2         1 (INTRINSIC_PREP_RERAISE_STAR)
                COPY                     1
                POP_JUMP_IF_NOT_NONE     3 (to L15)   # есть что бросать → RERAISE
```

- `CHECK_EG_MATCH` сначала проверяет тип справа (`_PyEval_CheckExceptStarTypeValid` — отсюда `TypeError` на `except* ExceptionGroup` во время выполнения), затем вызывает `_PyEval_ExceptionGroupMatch`: для голого исключения — обёртка в `ExceptionGroup('', (e,))`, для группы — `split`.
- Исключения, брошенные из обработчиков, собираются в список через `LIST_APPEND` (строки таблицы с глубиной `[4]`), а в конце `INTRINSIC_PREP_RERAISE_STAR` склеивает остаток и новые исключения в итоговую группу. Этот набор одинаков в 3.12–3.14; в 3.14 добавлены только `NOT_TAKEN` после условных переходов.

### Сколько это стоит

`timeit`, лучший из 5 прогонов по 2 млн итераций, наносекунды на операцию:

| Операция | 3.12.16 | 3.13.5 | 3.14.10 |
| --- | --- | --- | --- |
| `d['a']` без `try` | 11.5 | 10.5 | 10.4 |
| `try: d['a']` (ключ есть) | 13.0 | 11.0 | 10.9 |
| `try: d['b'] except KeyError` (ключа нет) | 64.0 | 61.6 | 65.9 |
| `d.get('b')` | 14.4 | 13.7 | 14.5 |
| `'b' in d` | 10.6 | 9.9 | 10.4 |

Выводы:

- `try` без исключения стоит **меньше наносекунды** — это `NOP` и шум измерений. Не бойся оборачивать горячий код в `try`.
- **Брошенное и пойманное** исключение примерно в **5–6 раз дороже** `d.get`: создание объекта, трейсбек, поиск по таблице, `PUSH_EXC_INFO`/`POP_EXCEPT`. Поэтому EAFP («проще попросить прощения») хорош, когда исключение — **редкость**. Если ключ отсутствует в половине случаев, `get`/`in` быстрее.

## 7. Трейсбеки, фреймы и утечки: зачем `del e`

### Из чего состоит трейсбек

`e.__traceback__` — связный список объектов `traceback`: `tb_frame` (сам фрейм), `tb_lineno`, `tb_lasti`, `tb_next`. **Фрейм держит все свои локальные переменные.** Отсюда цикл:

```text
exc ─► exc.__traceback__ ─► tb.tb_frame ─► frame.f_locals ─► exc
```

Если бы имя `e` продолжало жить после `except`, каждый перехват создавал бы ссылочный цикл. Он не освобождается счётчиком ссылок (урок #13), его соберёт только циклический GC (урок #14), а до этого в памяти держится всё, на что ссылаются локальные переменные фрейма: курсоры, recordset-ы, мегабайтные строки. Поэтому с Python 3.0 (**PEP 3110**) компилятор превращает

```py
except E as e:
    body
```

в

```py
except E as e:
    try:
        body
    finally:
        e = None
        del e
```

Это ровно те `LOAD_CONST None; STORE_FAST e; DELETE_FAST e`, которые мы видели в `dis` — и на нормальном пути (`L5`), и на пути с исключением (`L6`). Побочный эффект — после блока `e` нет даже на уровне модуля: `NameError: name 'e' is not defined` (проверено). Если исключение нужно после `except`, присвой его другому имени — и прими ответственность за цикл.

### Утечка на практике

Прогон с выключенным GC (`gc.disable()`), чтобы увидеть циклы, которые обычно скрыты:

```py
def leaky():
    big = Big(); r = weakref.ref(big)
    try:
        1/0
    except ZeroDivisionError as exc:
        saved = exc          # saved -> exc -> tb -> frame -> locals(saved)
    return r
```

```text
leaky: big alive after return (gc off)? True     # цикл держит фрейм и big
after gc.collect(): False                         # только GC разорвал цикл
clean: big alive after return (gc off)? False     # с `del saved` в finally — сразу освобождён
returned exc keeps locals alive? True | frame locals keys: ['big', 'r']
after dropping tb: False                          # exc.__traceback__ = None
after clear_frames: False                         # traceback.clear_frames(tb)
TracebackException keeps locals alive? False      # traceback.TracebackException хранит строки, не фреймы
```

Заметь: в `f_locals` нет `exc` — компилятор его уже удалил, но **возвращённое** исключение всё равно держит фрейм через свой трейсбек, а с ним и `big`.

Как жить с этим:

- не сохраняй исключения в долгоживущих структурах: кэши, атрибуты модели, списки ошибок импорта на тысячу строк;
- если нужно сохранить — сохраняй `str(e)`, `repr(e)` или `traceback.TracebackException.from_exception(e)`: он хранит `FrameSummary` со строками, а не фреймы;
- если сохраняешь сам объект — `e.with_traceback(None)` или `traceback.clear_frames(e.__traceback__)`; цепочку `__context__`/`__cause__` тоже проверь, у них свои трейсбеки;
- в долгоживущих воркерах (cron, очереди задач) это реальная причина роста памяти: в цикле `except Exception as e: errors.append(e)` каждый элемент держит фрейм со всем батчем.

Odoo делает это намеренно в `AccessDenied.suppress_traceback()` (раздел 9): `with_traceback(None)`, `__context__ = None`, `__cause__ = None` — правда, ради безопасности, а не памяти.

## 8. Как обрабатывать на границах: краткие правила

- **Лови узко, бросай осмысленно.** `except (KeyError, IndexError)`, а не `except Exception`, везде, кроме границ системы.
- На границе (HTTP-обработчик, cron, воркер) — `except Exception` + `logger.exception(...)`: он сам добавит трейсбек со всей цепочкой и заметками.
- **Переводи ошибки на границе слоя**: `except psycopg2.IntegrityError as e: raise ValidationError(...) from e`. Пользователь видит понятное сообщение, а лог — первопричину.
- **Не оборачивай то, что кто-то выше обрабатывает по типу** (`ConcurrencyError`, `OperationalError`) — иначе логика повтора их не узнает (это ровно `_BUBBLEUP_EXCEPTIONS` в `safe_eval`, раздел 9).
- `contextlib.suppress(E)` — для «ожидаемого и неважного» (урок #26); в нём тоже работает `except*`-подобная логика для групп начиная с 3.12.

## 9. Мост к Odoo 19

### `odoo/exceptions.py` — полное дерево

Я прочитал файл целиком (137 строк). Вот всё, что в нём есть:

```text
Exception
├── UserError                 http_status = 422     (строка 9)
│   ├── AccessDenied          http_status = 403     (строка 39) + suppress_traceback()
│   ├── AccessError           http_status = 403     (строка 77)
│   ├── MissingError          http_status = 404     (строка 99)
│   ├── LockError             http_status = 409     (строка 109)
│   └── ValidationError       422 (унаследован)     (строка 119)
├── RedirectWarning(message, action, button_text, additional_context=None)   (строка 24)
└── ConcurrencyError          «повтори транзакцию»  (строка 128)
KeyError
└── CacheMiss(record, field)                         (строка 87)
```

Что из этого следует:

- **`RedirectWarning` — не `UserError`**. `except UserError` его не поймает, а `Json2Dispatcher.handle_error` (`odoo/http.py`, строка 2746) отдаст его со статусом 500, потому что проверяет `isinstance(exc, (UserError, SessionExpiredException))`. В веб-клиенте (JSON-RPC) он работает, потому что клиент выбирает диалог по имени класса (см. ниже).
- **`ConcurrencyError` — не `UserError`** и не ошибка БД. Это сигнал для `retrying`: «откати и повтори». Docstring прямо говорит, что это низкоуровневое исключение с очень малым числом сценариев.
- **`LockError`** (409) бросает `BaseModel.lock_for_update()` (`odoo/orm/models.py`, строка 5608), когда не удалось взять блокировку строк. Обрати внимание на комментарий там: используется `SKIP LOCKED`, а не `NOWAIT`, потому что `NOWAIT` **обрывает транзакцию**, а savepoint-ы здесь использовать не хотят. Почему это важно — ниже.
- **`CacheMiss(KeyError)`** — микс со встроенным классом из раздела 2: `except KeyError` в ORM ловит и промах кэша. Бросается в `odoo/orm/environments.py`, строка 712, как `raise CacheMiss(record, field) from None` — внутренний `KeyError` из словаря кэша скрыт, в логе не будет «During handling…».
- **`AccessDenied`** вызывает `suppress_traceback()` прямо в `__init__` (строки 52–75): `with_traceback(None)`, `__context__ = None`, `__cause__ = None`. Цель — не показать злоумышленнику, **где** именно не прошла проверка пароля. Комментарий: «must be called in `except`s too» — потому что трейсбек снова нарастёт, пока исключение летит вверх по стеку. Поэтому `odoo/http.py` вызывает `exc.suppress_traceback()` ещё раз перед формированием ответа (строки 2429 и 2968).
- Классов `Warning` и `except_orm` в Odoo 19 нет. Строка `"odoo.exceptions.Warning"` осталась только в JS-словаре заголовков.

### Как ошибка становится ответом клиенту

`serialize_exception` (`odoo/http.py`, строки 468–477):

```py
def serialize_exception(exception, *, message=None, arguments=None):
    name = type(exception).__name__
    module = type(exception).__module__
    return {
        'name': f'{module}.{name}' if module else name,
        'message': exception_to_unicode(exception) if message is None else message,
        'arguments': exception.args if arguments is None else arguments,
        'context': getattr(exception, 'context', {}),
        'debug': ''.join(traceback.format_exception(exception)),
    }
```

- `debug` — это `traceback.format_exception(exception)` с одним аргументом (форма 3.10+). Она печатает **всю цепочку** `__cause__`/`__context__` и **заметки** `__notes__`. То есть `e.add_note(...)` попадёт в «технические детали» диалога в браузере. Это удобно для отладки, но не клади в заметки секреты.
- `arguments` — это `exception.args`. Вот где проявляется правило «все аргументы в `super()`»: у `RedirectWarning` в `args` лежат `action` и `button_text`, и клиент строит из них кнопку.
- `name` — **полное имя класса**. Веб-клиент Odoo 19 (`addons/web/static/src/core/errors/error_dialogs.js`, ветка 19.0) выбирает компонент из реестра `error_dialogs` по **точному** имени: `odoo.exceptions.UserError`, `odoo.exceptions.ValidationError`, `odoo.exceptions.AccessError`, `odoo.exceptions.MissingError`, `odoo.exceptions.AccessDenied` → `WarningDialog`; `odoo.exceptions.RedirectWarning` → `RedirectWarningDialog`. Наследование там **не учитывается**.

Практическое следствие для своей иерархии в Odoo: `class PaymentDeclined(UserError)` в модуле `my_payment` получит имя `odoo.addons.my_payment.models.payment.PaymentDeclined`. Его нет в реестре, поэтому клиент покажет `RPCErrorDialog` с заголовком **«Odoo Server Error»** и трейсбеком, а не жёлтое предупреждение. Ядро само сталкивается с этим: `ServerActionWithWarningsError(UserError)` из `ir_actions.py` специально зарегистрирован в этом реестре. Варианты: бросать стандартные классы (а свою детализацию передавать атрибутами или заметками), зарегистрировать свой класс в `registry.category("error_dialogs")` в JS или задать `context = {'exception_class': ...}` — клиент проверяет и это поле. Для HTTP-маршрутов `type='http'` `HttpDispatcher.handle_error` (строки 2609–2613) использует `exc.http_status`, а он наследуется нормально.

### Ошибка = откат всей транзакции

Посмотрим на путь RPC-вызова `execute_kw` в `odoo/service/model.py`:

```py
def dispatch(method, params):                       # строка 109
    ...
    try:
        ...
        with registry.cursor() as cr:                # BaseCursor.__exit__: commit только если exc_type is None
            ...
            res = execute_cr(cr, uid, model, method_, args, kw)
        registry.signal_changes()
    except Exception:
        registry.reset_changes()
        raise                                        # голый raise — трейсбек не портится
    return res
```

`BaseCursor.__exit__` (`odoo/sql_db.py`, строки 240–245):

```py
def __exit__(self, exc_type, exc_value, traceback):
    try:
        if exc_type is None:
            self.commit()
    finally:
        self.close()        # Cursor._close() вызывает self.rollback() и возвращает соединение в пул
```

Это объясняет то, что ты знаешь по опыту: **любое** исключение, долетевшее до границы запроса, — `UserError`, `ValidationError`, `KeyError` из-за бага — откатывает **все** изменения запроса, включая `write`, сделанные до `raise`. `UserError` ничем не особенный для БД: он особенный только для UI (жёлтый диалог вместо красного). В HTTP-слое то же самое: `_serve_db` закрывает курсор в `finally`, а `retrying` делает `commit` только при успехе.

### Savepoint: откат части транзакции

Если ошибку нужно **поймать и продолжить**, есть проблема на уровне PostgreSQL: после любой ошибки SQL транзакция переходит в состояние *aborted*, и каждая следующая команда получает `InFailedSqlTransaction: current transaction is aborted, commands ignored until end of transaction block`. Поймать `psycopg2.Error` и пойти дальше нельзя — курсор бесполезен до `ROLLBACK`. Решение — `SAVEPOINT`, мы разбирали его в уроке #26:

```py
class Savepoint:                                     # odoo/sql_db.py, строка 87
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close(rollback=exc_type is not None)    # возвращает None → исключение летит дальше!

    def _close(self, rollback):
        if rollback:
            self.rollback()                          # ROLLBACK TO SAVEPOINT "<uuid>"
        self._cr.execute('RELEASE SAVEPOINT "%s"' % self.name)
```

Два вывода:

1. `with cr.savepoint():` **не глотает** исключение. Чтобы продолжить работу, нужен `try/except` **снаружи** `with`.
2. `_FlushingSavepoint._close` (строки 142–151) — учебный пример `try/except/finally`: если `flush()` при успешном выходе упал, `rollback = True`, исключение пробрасывается, а `finally` откатывает savepoint. Без этого запись, которая не прошла `flush`, осталась бы в транзакции наполовину.

Канонический паттерн из ядра — `BaseModel.load` (`odoo/orm/models.py`, строка 971): сначала попытаться загрузить весь батч в savepoint; если упало — откатить savepoint и повторить **по одной записи**, собирая сообщения об ошибках, а не исключения:

```py
try:
    with cr.savepoint():
        recs = self._load_records(data_list, mode == 'update')
        ids.extend(recs.ids)
    return
except psycopg2.InternalError as e:
    # broken transaction, exit and hope the source error was already logged
    ...
except UserError as e:
    global_error_message = dict(data_list[0]['info'], type='error', message=str(e))
except Exception:
    pass
```

### `retrying`: serialization failure и повтор запроса

Odoo работает с PostgreSQL на уровне изоляции `REPEATABLE READ`. Если две транзакции меняют одну строку, вторая получает `SerializationFailure` (SQLSTATE `40001`). Это не баг — это нормальный исход конкурентной работы, и правильная реакция — **повторить всю транзакцию с начала**. Это делает `retrying` (`odoo/service/model.py`, строки 160–241). Он оборачивает и RPC (`execute_cr`, строка 150), и HTTP-маршруты (`odoo/http.py`, строки 2379 и 2409):

```py
PG_CONCURRENCY_EXCEPTIONS_TO_RETRY = (errors.LockNotAvailable, errors.SerializationFailure, errors.DeadlockDetected)
MAX_TRIES_ON_CONCURRENCY_FAILURE = 5

def retrying(func, env):
    try:
        for tryno in range(1, MAX_TRIES_ON_CONCURRENCY_FAILURE + 1):
            tryleft = MAX_TRIES_ON_CONCURRENCY_FAILURE - tryno
            try:
                result = func()
                if not env.cr._closed:
                    env.cr.flush()  # submit the changes to the database
                break
            except (IntegrityError, OperationalError, ConcurrencyError) as exc:
                if env.cr._closed:
                    raise
                env.cr.rollback()
                env.transaction.reset()
                env.registry.reset_changes()
                ...  # перемотка загруженных файлов; если нельзя — RuntimeError(...) from exc
                if isinstance(exc, IntegrityError):
                    ...
                    message = env._("The operation cannot be completed: %s", model._sql_error_to_message(exc))
                    raise ValidationError(message) from exc
                if isinstance(exc, PG_CONCURRENCY_EXCEPTIONS_TO_RETRY):
                    error = errorcodes.lookup(exc.pgcode)
                elif isinstance(exc, ConcurrencyError):
                    error = repr(exc)
                else:
                    raise
                if not tryleft:
                    _logger.info("%s, maximum number of tries reached!", error)
                    raise
                wait_time = random.uniform(0.0, 2 ** tryno)
                _logger.info("%s, %s tries left, try again in %.04f sec...", error, tryleft, wait_time)
                time.sleep(wait_time)
        else:
            # handled in the "if not tryleft" case
            raise RuntimeError("unreachable")
    except Exception:
        env.transaction.reset()
        env.registry.reset_changes()
        raise
    if not env.cr.closed:
        env.cr.commit()  # effectively commits and execute post-commits
    env.registry.signal_changes()
    return result
```

Разберём как инженер:

- **Что ретраится**: `40001 serialization_failure`, `40P01 deadlock_detected`, `55P03 lock_not_available` (это и есть `errorcodes.SERIALIZATION_FAILURE`, `DEADLOCK_DETECTED`, `LOCK_NOT_AVAILABLE` в строке 28) и `odoo.exceptions.ConcurrencyError`. Остальные `OperationalError` (например, потеря соединения) уходят в `else: raise`.
- **`flush()` внутри `try`**: ORM откладывает запись в БД, поэтому конфликт часто проявляется не в `write`, а при сбросе в конце. `flush` — часть повторяемого блока.
- **Сначала `rollback`, потом всё остальное**: после ошибки транзакция в состоянии aborted, и даже `_sql_error_to_message` (он может читать метаданные) требует «валидного состояния курсора» — так написано в его docstring.
- **`IntegrityError` не ретраится, а переводится**: `raise ValidationError(message) from exc`. Пользователь видит «The operation cannot be completed: …», а в `debug` — исходное `UniqueViolation`/`NotNullViolation` как **direct cause**. Это эталонное применение `raise ... from`.
- **Backoff**: `random.uniform(0, 2 ** tryno)` — экспоненциальная задержка со случайностью (jitter): до 2, 4, 8, 16 секунд, итого не больше 5 попыток. Случайность нужна, чтобы два конфликтующих воркера не повторились синхронно и не столкнулись снова.
- **`for ... else: raise RuntimeError("unreachable")`**: `else` у `for` выполняется, если цикл не прерван `break`. Сюда нельзя попасть, потому что на последней попытке срабатывает `if not tryleft: raise` — это защитная сетка.
- **Внешний `except Exception: ... raise`** сбрасывает кэш транзакции и изменения реестра для **любой** ошибки, а голый `raise` сохраняет исходный трейсбек.
- **Следствие для твоего кода**: тело RPC-метода может выполниться **до 5 раз**. Всё, что не откатывается вместе с транзакцией (HTTP-запрос во внешний API, отправка письма мимо очереди, запись в файл), может случиться несколько раз. Комментарий в `call_kw` (строки 89–91) рассказывает о реальном баге: изменение `kwargs` на месте ломало повтор — «the retry is done without context!». Отсюда `kwargs = dict(kwargs)`.

### Почему `safe_eval` не оборачивает некоторые исключения

`odoo/tools/safe_eval.py`, строки 358–366 и 410–414:

```py
_BUBBLEUP_EXCEPTIONS = (
    odoo.exceptions.ConcurrencyError,  # let retrying handle this error
    odoo.exceptions.UserError,
    odoo.exceptions.RedirectWarning,
    psycopg2.OperationalError,  # let auto-replay of serialized transactions work its magic
    psycopg2.IntegrityError,  # let retrying handle this error
    werkzeug.exceptions.HTTPException,
    ZeroDivisionError,
)
...
    except _BUBBLEUP_EXCEPTIONS:
        raise
    except Exception as e:
        raise ValueError('%r while evaluating\n%r' % (e, expr))
```

Это иллюстрация правила из раздела 8. Всё прочее `safe_eval` переводит в `ValueError` (с неявным `__context__` — исходная ошибка видна в логе как «During handling…»). Но если бы `SerializationFailure` из серверного действия превратился в `ValueError`, `retrying` не узнал бы его по типу, и вместо незаметного повтора пользователь получил бы ошибку. Поэтому типы, которые **обрабатывают выше по типу**, пропускаются насквозь голым `raise`.

### Ещё три приёма из ядра

- **`raise ... from None` для чистого лога**: `MissingError(...) from None` в `Field.__get__` (`odoo/orm/fields.py`, строка 1711) и `CacheMiss(...) from None`.
- **Не делать работу внутри `except`**: в том же `__get__` (строки 1700–1709) при `AccessError` на пакетном чтении код только ставит флаг `fallback_single = True`, а повторное чтение одной записи выполняет **после** блока `except`. Заодно новое `AccessError` не получит в `__context__` предыдущее, и лог не превратится в «матрёшку».
- **Ручной `__context__`**: `_serve_ir_http_fallback` (`odoo/http.py`, строка 2448) пишет `no_fallback.__context__ = not_found`, чтобы в логе было видно, что 404 возник «во время обработки» исходного `NotFound`, хотя `raise` происходит не внутри `except`.

### `except*` и `add_note` в Odoo 19

В ядре Odoo 19 нет ни одного `except*`, `ExceptionGroup` или `add_note` (поиск по пакету `odoo/`: ORM, `service`, `http`, `tools`, `addons/base`, включая тесты). Причина — в `odoo/release.py`: `MIN_PY_VERSION = (3, 10)`, а всё это появилось в 3.11. В **своих** модулях это можно использовать, только если ваши серверы точно работают на 3.11+. Причём `ExceptionGroup` нельзя выпускать к RPC-слою: это не `UserError`, значит клиент увидит «Odoo Server Error». Пакетную валидацию в Odoo по-прежнему завершают одним `ValidationError` с объединённым текстом. `ExceptionGroup` уместен **внутри** твоего кода — например, при параллельных запросах к внешним API через `asyncio.TaskGroup` в отдельном сервисе — с переводом в `UserError` на границе.

## 10. Итоговая шпаргалка

| Вопрос | Ответ |
| --- | --- |
| `Exception` vs `BaseException` | ошибки программы против сигналов управления (`SystemExit`, `KeyboardInterrupt`, `GeneratorExit`, `CancelledError`) |
| Своя иерархия | один корень, ветки по стратегии обработки, миксы со встроенными, данные в атрибутах, все аргументы в `super().__init__` (pickle) |
| `__context__` | ставится неявно в `_PyErr_SetObject` из `exc_info`; циклы разрываются |
| `from E` / `from None` | `__cause__`  • `__suppress_context__=True`; контекст хранится, но не печатается |
| `raise` vs `raise e` | `RERAISE` сохраняет трейсбек; `raise e` добавляет строку |
| `add_note` | 3.11, `__notes__` — ленивый список строк, тип не меняется |
| `except*` | `split` по веткам, каждая — один раз, остаток дальше, голое исключение оборачивается, без `return`/`break` |
| Zero-cost | `co_exceptiontable` вместо `SETUP_FINALLY`; `PUSH_EXC_INFO`/`CHECK_EXC_MATCH`/`POP_EXCEPT`/`RERAISE`; `try` ≈ 0, raise+catch ≈ 60 нс |
| `del e` | PEP 3110: разрыв цикла exc → tb → frame → locals |
| Odoo: откат | любое исключение до границы → `close()` без `commit` → ROLLBACK; `savepoint` — частичный откат, исключение летит дальше |
| Odoo: retry | 40001/40P01/55P03 + `ConcurrencyError`, 5 попыток, `uniform(0, 2**n)`; `IntegrityError` → `ValidationError from exc` |
| Odoo: UI | клиент выбирает диалог по точному имени класса; свой подкласс `UserError` → «Odoo Server Error» |

## Практическое задание

Без Odoo, только stdlib, Python 3.11+ (лучше прогони на 3.12 и 3.13). Напиши мини-модуль импорта партнёров из CSV с правильной обработкой ошибок.

1. Иерархия: `ImportErrorBase(Exception)` → `RowError` (с атрибутами `row`, `field`), `DuplicateRef(RowError, LookupError)`, `RetryableError`. Проверь `pickle.loads(pickle.dumps(e))` для каждого класса и добейся, чтобы все пиклились с сохранением атрибутов.
2. Функция `parse_row(n, row)`: при ошибке `int()`/`float()` **не оборачивай**, а добавь `add_note(f"row {n}, field {name}")` и сделай голый `raise`. При дубликате `ref` — `raise DuplicateRef(...) from None`.
3. Функция `import_all(rows)`: обработай все строки, собери ошибки и в конце брось **одну** `ExceptionGroup("import failed", errors)`. Вызывающий код должен через `except* DuplicateRef` и `except* ValueError` вывести две разные сводки, а всё остальное пропустить дальше.
4. Декоратор `@retrying(max_tries=5)`: повторяет функцию только при `RetryableError` с `random.uniform(0, 2**n)` (для тестов подмени `time.sleep`), а на последней попытке бросает исходное исключение **голым** `raise`. Проверь трейсбек: в нём не должно быть лишних строк.
5. Утечка: сохрани ошибки в `errors.append(e)` для 10 000 строк, где у каждой строки в локальной переменной лежит `bytearray(100_000)`. Замерь `tracemalloc` до и после, затем перейди на `TracebackException.from_exception(e)` и сравни.
6. `dis.dis(import_all)`: найди `PUSH_EXC_INFO`, `CHECK_EXC_MATCH`, `POP_EXCEPT`, пару `STORE_FAST e`/`DELETE_FAST e` и строки `ExceptionTable`. Для вызывающего кода с `except*` найди `CHECK_EG_MATCH` и `INTRINSIC_PREP_RERAISE_STAR`.

Результат: код, вывод `traceback.print_exception` для итоговой группы (с заметками) и цифры `tracemalloc` из пункта 5.

## Вопросы для самопроверки

1. Объясни разницу между `raise X`, `raise X from e` и `raise X from None` внутри `except`: какие значения получат `__cause__`, `__context__` и `__suppress_context__`, что напечатает traceback, где в CPython ставится каждый атрибут? Почему `from None` не освобождает память исходного исключения? Почему внутри `except` лучше писать `raise`, а не `raise e`?
2. Что стало с `try` в 3.11: расскажи про `co_exceptiontable` и алгоритм раскрутки, что делают `PUSH_EXC_INFO`, `CHECK_EXC_MATCH`, `POP_EXCEPT` и `RERAISE 1`, и зачем компилятор вставляет `e = None; del e` в конце `except ... as e`. Приведи пример реальной утечки памяти через сохранённое исключение и два способа её устранить.
3. В Odoo 19 метод, вызванный через RPC, делает `write`, затем HTTP-запрос во внешний платёжный API, затем ещё один `write`, который падает с `SerializationFailure`. Что произойдёт по шагам в `retrying` и сколько раз уйдёт запрос в API? Как бы ты это исправил? Отдельно: почему `class PaymentDeclined(UserError)` в своём модуле покажет пользователю «Odoo Server Error», и почему `safe_eval` не оборачивает `ConcurrencyError` в `ValueError`?

## Источники

- [Справочник языка: The try statement, The raise statement](https://docs.python.org/3/reference/compound_stmts.html#the-try-statement)
- [Built-in Exceptions — иерархия, exception context, add\_note, ExceptionGroup](https://docs.python.org/3/library/exceptions.html)
- [Tutorial: Errors and Exceptions (8.9 ExceptionGroup, 8.10 notes)](https://docs.python.org/3/tutorial/errors.html)
- [traceback — format\_exception, TracebackException, clear\_frames](https://docs.python.org/3/library/traceback.html)
- [dis — PUSH\_EXC\_INFO, CHECK\_EXC\_MATCH, CHECK\_EG\_MATCH, POP\_EXCEPT, RERAISE](https://docs.python.org/3/library/dis.html)
- [PEP 3134 — Exception Chaining and Embedded Tracebacks](https://peps.python.org/pep-3134/)
- [PEP 3110 — Catching Exceptions in Python 3000 (удаление имени после except)](https://peps.python.org/pep-3110/)
- [PEP 415 — Implement context suppression with exception attributes (](https://peps.python.org/pep-0415/)[**suppress\_context**](https://peps.python.org/pep-0415/)[)](https://peps.python.org/pep-0415/)
- [PEP 654 — Exception Groups and except\*](https://peps.python.org/pep-0654/)
- [PEP 678 — Enriching Exceptions with Notes](https://peps.python.org/pep-0678/)
- [PEP 3151 — Reworking the OS and IO exception hierarchy](https://peps.python.org/pep-3151/)
- [PEP 479 — Change StopIteration handling inside generators](https://peps.python.org/pep-0479/)
- [PEP 765 — Disallow return/break/continue that exit a finally block](https://peps.python.org/pep-0765/)
- [CPython 3.13.5: Objects/exception\_handling\_notes.txt](https://github.com/python/cpython/blob/v3.13.5/Objects/exception_handling_notes.txt)
- [CPython 3.14.0: InternalDocs/exception\_handling.md](https://github.com/python/cpython/blob/v3.14.0/InternalDocs/exception_handling.md)
- [CPython 3.13.5: Python/bytecodes.c (PUSH\_EXC\_INFO, POP\_EXCEPT, RERAISE, CHECK\_EXC\_MATCH, CHECK\_EG\_MATCH)](https://github.com/python/cpython/blob/v3.13.5/Python/bytecodes.c)
- [CPython 3.13.5: Python/ceval.c (exception\_unwind, get\_exception\_handler, do\_raise)](https://github.com/python/cpython/blob/v3.13.5/Python/ceval.c)
- [CPython 3.13.5: Python/errors.c (\_PyErr\_SetObject — неявное сцепление)](https://github.com/python/cpython/blob/v3.13.5/Python/errors.c)
- [CPython 3.13.5: Objects/exceptions.c (PyException\_SetCause, add\_note, BaseExceptionGroup)](https://github.com/python/cpython/blob/v3.13.5/Objects/exceptions.c)
- [odoo/exceptions.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/exceptions.py)
- [odoo/service/model.py (ветка 19.0): dispatch, call\_kw, retrying](https://github.com/odoo/odoo/blob/19.0/odoo/service/model.py)
- [odoo/sql\_db.py (ветка 19.0): Savepoint, \_FlushingSavepoint, BaseCursor.](https://github.com/odoo/odoo/blob/19.0/odoo/sql_db.py)[**exit**](https://github.com/odoo/odoo/blob/19.0/odoo/sql_db.py)
- [odoo/http.py (ветка 19.0): serialize\_exception, handle\_error, \_update\_served\_exception](https://github.com/odoo/odoo/blob/19.0/odoo/http.py)
- [odoo/tools/safe\_eval.py (ветка 19.0): \_BUBBLEUP\_EXCEPTIONS](https://github.com/odoo/odoo/blob/19.0/odoo/tools/safe_eval.py)
- [odoo/orm/models.py (ветка 19.0): load, lock\_for\_update](https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py)
- [addons/web/static/src/core/errors/error\_dialogs.js (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/addons/web/static/src/core/errors/error_dialogs.js)
- [PostgreSQL: Transaction Isolation (serialization failure, 40001)](https://www.postgresql.org/docs/current/transaction-iso.html)
