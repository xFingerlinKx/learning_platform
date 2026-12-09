---
title: 'Генераторы: send, throw, close и yield from'
slug: generators-send-throw-yield-from
direction: backend
module: functions-generators
order: 240
level: advanced
kind: lesson
est_minutes: 25
summary: 'Как работают генераторы: протокол next/send, throw и close, судьба finally, yield from, PEP 479, связь с корутинами.'
outcomes:
- Вызов генераторной функции ничего не исполняет
- Протокол send, throw и close
- yield from как делегирование
- Ловушки и генераторы в Odoo 19
prerequisites: []
tags:
- python
- generators
- yield
- iterators
applies_to:
- python-3.13
- odoo-19
sources:
- title: PEP 255 — Simple Generators
  url: https://peps.python.org/pep-0255/
- title: PEP 342 — Coroutines via Enhanced Generators
  url: https://peps.python.org/pep-0342/
- title: PEP 380 — Syntax for Delegating to a Subgenerator
  url: https://peps.python.org/pep-0380/
- title: PEP 479 — Change StopIteration handling inside generators
  url: https://peps.python.org/pep-0479/
- title: PEP 442 — Safe object finalization
  url: https://peps.python.org/pep-0442/
- title: 'Python Reference: Yield expressions'
  url: https://docs.python.org/3/reference/expressions.html#yield-expressions
status: published
updated: 2026-12-09
lang: ru
---

В уроке [Урок #23: декораторы с параметрами, functools.wraps, декоратор-класс и \_\_get\_\_](/directions/backend/lessons/decorators-with-params-wraps/) мы разобрали декораторы, а в [Урок #22: Аргументы функций — изменяемый default, / и \*, inspect.signature](/directions/backend/lessons/function-arguments-defaults-signature/) — как аргументы попадают в функцию. Сегодня — генераторы, причём не «функция с yield, которая экономит память», а механика: где живёт фрейм генератора, что именно делают `send`, `throw` и `close`, когда выполняется `finally` у брошенного на полпути генератора (связь с подсчётом ссылок и GC из уроков [Урок #14: циклический сборщик мусора](/directions/backend/lessons/cyclic-garbage-collector/) и [Урок #15: weakref — слабые ссылки и кэши без утечек](/directions/backend/lessons/weakref-weak-references-caches/)), как `yield from` отличается от цикла `for ... yield` на уровне байткода и почему `async def` — это та же самая машина. В конце — где генераторы встречаются в Odoo 19: `split_every`, обход дерева триггеров, трамплин `run` в тестах с браузером, компиляция QWeb.

Все прогоны — **CPython 3.13.5**; где поведение отличается, я отдельно проверил на 3.12.16 и 3.14.10. Odoo — ветка 19.0, коммит `836db16`; номера строк — по нему.

## 1. Вызов генераторной функции ничего не исполняет

```py
def g():
    print("body start")
    x = yield 1
    y = yield 2
    return "done"

it = g()          # ничего не напечатано: тело не начало выполняться
```

Признак «это генератор» — наличие `yield` в теле; он ставит флаг `CO_GENERATOR` на code object. Посмотрим на `dis.dis(g)` (3.13):

```text
  3           RETURN_GENERATOR
              POP_TOP
      L1:     RESUME                   0
  ...
  5           LOAD_CONST               2 (1)
              YIELD_VALUE              0
              RESUME                   5
              STORE_FAST               0 (x)
  ...
  9           RETURN_CONST             5 ('done')

  --   L2:     CALL_INTRINSIC_1         3 (INTRINSIC_STOPITERATION_ERROR)
               RERAISE                  1
ExceptionTable:
  L1 to L2 -> L2 [0] lasti
```

Что здесь важно:

- **`RETURN_GENERATOR`** — первая инструкция. Когда вызывается `g()`, интерпретатор создаёт обычный фрейм, исполняет только эту инструкцию, которая **копирует фрейм внутрь нового объекта-генератора** и возвращает его вызывающему. Это то самое «тело не исполняется»: исполнение остановлено на нулевой инструкции.
- Фрейм (локальные переменные, стек значений, указатель на текущую инструкцию) **живёт внутри объекта генератора**. Поэтому локали переживают `yield`, а пока генератор жив — живы и они: `g.gi_frame.f_locals`. Если в локали лежит `bytearray(10_000_000)`, он остаётся в памяти, пока генератор не завершится или не будет удалён.
- **`YIELD_VALUE` / `RESUME`** — выход и возвращение. После `YIELD_VALUE` управление уходит вызывающему, а при следующем `next`/`send` исполнение продолжается с `RESUME`.
- Хвост с **`INTRINSIC_STOPITERATION_ERROR`** — обёртка по PEP 479, о ней ниже.

Состояния видны через `inspect.getgeneratorstate`:

```text
GEN_CREATED   → создан, тело ещё не начиналось
GEN_RUNNING   → выполняется прямо сейчас (в том числе, когда он сам вызвал getgeneratorstate)
GEN_SUSPENDED → стоит на yield
GEN_CLOSED    → завершён: вернул значение, упал с исключением или закрыт
```

Размеры (3.13.5, `sys.getsizeof`): объект генератора — 208 байт (3.14.10: 216), генераторное выражение по `range(10**5)` — 192 байта (3.14.10: 200), а `list(range(10**5))` — 800 056 байт (без самих `int`). Это не «генератор маленький», а «генератор хранит состояние, а не данные».

## 2. Протокол: `next`, `send`, возвращаемое значение, PEP 479

`yield` — **выражение**, у него есть значение: то, что передали через `send`. `next(g)` — это `g.send(None)`.

```py
it = g()
it.send(5)
# TypeError: can't send non-None value to a just-started generator
next(it)            # печатает "body start", возвращает 1
it.send("a")        # x = "a", возвращает 2
it.send("b")        # y = "b", тело заканчивается → StopIteration
```

Правила, которые я проверил на всех трёх версиях и которые вшиты в `gen_send_ex2` (`Objects/genobject.c`):

- **Первый `send` — только `None`.** Генератор стоит *до* первого `yield`, ему некуда принять значение. Поэтому у корутин-«аккумуляторов» есть паттерн «праймер»: сразу делают `next()` (его удобно оформить декоратором — привет, урок #23).
- **Значение `return` уходит в `StopIteration.value`.** `StopIteration('done')` — штатный способ сказать «всё», вместе с результатом. `for` и `list()` исключение гасят и **значение теряют**: `list(h())` для `yield 1; return 99` даст `[1]`. Получить результат можно, ловя `StopIteration` руками или через `yield from` (раздел 4).
- **Повторный вход запрещён.** Если генератор из своего тела (прямо или через цепочку вызовов) вызывает `next` на самом себе: `ValueError: generator already executing`. Состояние `GEN_RUNNING` — не декорация.
- **Исчерпанный генератор остаётся исчерпанным.** Повторный `next` даёт `StopIteration` с `value=None`.

**PEP 479 (по умолчанию с 3.7).** Что будет, если `StopIteration` вылетит из тела генератора?

```py
def bad():
    yield 1
    raise StopIteration("x")

list(bad())
# RuntimeError: generator raised StopIteration     (__cause__ = StopIteration('x'))
```

Раньше такой `StopIteration` молча трактовался как конец итерации — и баг «терял хвост данных»: типичный пример — `next(it)` без default внутри генератора, когда внутренний итератор кончился. Теперь это `RuntimeError`, а `INTRINSIC_STOPITERATION_ERROR` в хвосте байткода — именно эта конвертация.

## 3. `throw`, `close` и судьба `finally`

### `throw(exc)`

`g.throw(exc)` возбуждает исключение **в точке `yield`**, на которой генератор приостановлен, как будто `yield` сам его бросил:

```py
def acc():
    total = 0
    try:
        while True:
            try:
                x = yield total
                total += x
            except ValueError:
                total = 0          # исключение пришло извне — «сброс»
    finally:
        print("cleanup", total)

a = acc(); next(a); a.send(2); a.send(3)
a.throw(ValueError("reset"))       # вернёт 0 — следующий yield после обработки
```

- Если генератор поймал исключение и дошёл до следующего `yield`, `throw` **возвращает это значение**.
- Если не поймал — исключение вылетает из `throw` наружу, генератор становится `GEN_CLOSED`.
- На **свежем** генераторе `throw` бросает исключение сразу (тело даже не начиналось), состояние — `GEN_CLOSED`.
- Трёхаргументная форма `throw(type, value, tb)` объявлена deprecated с 3.12: на 3.12, 3.13 и 3.14.10 она ещё работает, но с `DeprecationWarning` («the (type, exc, tb) signature of throw() is deprecated, use the single…»). Пиши `throw(exc)`.

### `close()`

`close()` — это `throw(GeneratorExit)` плюс правила вежливости (код `gen_close`, `Objects/genobject.c`, v3.13.5):

- Генератор в состоянии `GEN_CREATED`: `close()` просто помечает его завершённым, **тело не исполняется** — и `finally` там не выполнится (его просто не начинали).
- Генератор на `yield` внутри `try`: в точку `yield` приходит `GeneratorExit` (наследник `BaseException`, а не `Exception` — поэтому `except Exception` его не ловит), выполняются `finally`/`except GeneratorExit`, и `close()` молча возвращается.
- Если генератор в ответ на `GeneratorExit` сделал ещё один `yield` — `RuntimeError: generator ignored GeneratorExit`. Правило: на `GeneratorExit` либо пробросить его, либо вернуться, но не «продолжать работу».
- **3.13+:** если генератор при закрытии сделал `return value`, то `close()` вернёт это значение; в 3.12 — всегда `None` (проверено: `'bye'` против `None`).
- Оптимизация в 3.13: если генератор приостановлен на `yield` **вне каких-либо `try`/`with`** (в коде это проверяется по аргументу `RESUME` — «глубина обработчиков исключений 1», то есть только неявный try для PEP 479), `close()` вообще не бросает `GeneratorExit`, а сразу помечает его закрытым и чистит локали. Наблюдаемого поведения это не меняет, зато делает закрытие простых генераторов дешёвым.

### Финализация: когда выполнится `finally` у брошенного генератора

```py
def fin():
    try:
        yield 1
        yield 2
    finally:
        print("finally in generator")

f = fin(); next(f)
del f           # → сразу напечатает "finally in generator"
```

Когда счётчик ссылок генератора падает до нуля, `gen_dealloc` вызывает финализатор `_PyGen_Finalize`, а тот — `gen_close`. То есть **закрытие брошенного генератора — это неявный `close()` в момент деаллокации**. Из этого следуют три вещи:

1. В CPython при отсутствии циклов `finally` выполнится **сразу** после потери последней ссылки (детерминированно — тот же механизм подсчёта ссылок, что и для `__del__`), но это деталь реализации. На PyPy такого гарантированного момента нет.
2. Если генератор участвует в цикле ссылок (например, лежит в списке, на который он сам ссылается), `finally` выполнится только когда сборщик мусора разорвёт цикл (PEP 442 позволяет финализаторам работать для объектов в цикле) — я проверил: `finally` печатается в момент `gc.collect()`, не раньше.
3. Исключение внутри `finally` при такой неявной финализации некуда доставить — оно превращается в *unraisable exception* и печатается в stderr (`Exception ignored in: <generator ...>`), а не падает в твоём коде.

**Практический вывод:** если генератор держит ресурс (курсор, файл, лок) в `try/finally` или `with`, не рассчитывай на финализацию. Либо исчерпывай его целиком, либо закрывай явно (`contextlib.closing(gen)`, `gen.close()`), либо вообще не держи ресурс в «ленивой» части: открыл — прочитал — закрыл — потом отдавай.

## 4. `yield from`: делегирование, а не сокращение цикла

PEP 380 (3.3) добавил `yield from`. Распространённое объяснение «это `for x in sub: yield x`» верно только для самых простых случаев. Эксперимент:

```py
def sub():
    got = []
    try:
        while True:
            got.append((yield len(got)))
    except GeneratorExit:
        print("sub closed, got", got); raise

def loop_way():
    for v in sub(): yield v

def yf_way():
    yield from sub()

# g = loop_way(); next(g); g.send("A") → sub closed, got [None]    # "A" потерян
# g = yf_way();   next(g); g.send("A") → sub closed, got ['A']     # "A" дошёл до sub
```

Что делает `yield from` и чего не делает цикл:

- **Пробрасывает `send`** во вложенный генератор. В цикле `for v in sub()` внутренний генератор всегда получает `None` (это `next`).
- **Пробрасывает `throw` и `close`** во вложенный генератор (при `close()` внешнего сначала закрывается вложенный — это видно в `gen_close`: сначала `gen_close_iter(yf)`).
- **Результат выражения** `r = yield from inner()` — значение `return` вложенного генератора, то есть `StopIteration.value` разворачивается автоматически.
- **`gi_yieldfrom`** показывает, во что внешний генератор сейчас делегирует: `<generator object inner ...>`.

Байткод (3.13):

```text
LOAD_GLOBAL      inner
CALL             0
GET_YIELD_FROM_ITER
LOAD_CONST       None
L2: SEND                 (to L5)
L3: YIELD_VALUE
L4: RESUME
    JUMP_BACKWARD_NO_INTERRUPT (to L2)
L5: END_SEND
    STORE_FAST       r
...
L6: CLEANUP_THROW        # обрабатывает исключение, пришедшее через throw
```

`SEND` передаёт значение вложенному итератору; когда он закончился (`StopIteration`), значение `return` кладётся на стек, и исполнение идёт на `END_SEND`. `CLEANUP_THROW` — обработчик для случая, когда `throw` во вложенный завершился `StopIteration`. Эта конструкция делает делегирование частью самого интерпретатора, а не вызовом Python-кода.

Два нюанса:

- Вложенный итератор может быть **любым iterable**: `yield from [1, 2]` работает, но `send("x")` в такой генератор даёт `AttributeError: 'list_iterator' object has no attribute 'send'` — у обычных итераторов нет `send`.
- `list(total())` для генератора, где `r = yield from parts(); yield r`, даёт `[1, 2, 3]`: `parts` вернул 3 через `return`, и внешний этим значением воспользовался. А `list(parts())` — `[1, 2]`: значение return потеряно.

## 5. Генераторные выражения, итератор и iterable

**Итератор** — объект с `__next__` (и `__iter__`, возвращающим себя). **Iterable** — объект, у которого `__iter__` возвращает итератор. `list` — iterable, но не итератор: каждый `iter(lst)` даёт новый независимый итератор. Генератор — итератор: `iter(gen) is gen` (проверено), он **одноразовый**. Поэтому `sum(g) + sum(g)` второй раз получает ноль, а функция, принимающая «iterable» и проходящая по нему дважды, ломается на генераторах.

Генераторное выражение `(f(x) for x in it if cond(x))` — это синтаксический сахар над анонимной генераторной функцией, и есть два тонких места:

```py
g = (x for x in undefined_name)
# NameError сразу, при создании: самый внешний iterable вычисляется немедленно
g = (x for x in range(3) if x in undefined2)
# создался нормально; NameError будет на первом next — всё остальное лениво
```

И **позднее связывание** — то же, что в уроке про замыкания: `[(lambda: i) for i in range(3)]` и `list((lambda: i) for i in range(3))` оба дают `[2, 2, 2]` при вызове, потому что `i` — одна переменная в области генератора.

Когда что выбирать: список — если нужен случайный доступ, `len`, повторные проходы; генератор — если данных много и достаточно одного прохода. Но «ленивое» не значит «быстрее»: накладные расходы на `send`/`next` на элемент выше, чем у цикла по уже готовому списку.

## 6. Корутины — та же машина

`contextlib.contextmanager` — самый частый «скрытый» потребитель `throw`. В `Lib/contextlib.py` (v3.13.5) `_GeneratorContextManager.__enter__` делает `next(self.gen)`, а `__exit__` при исключении — `self.gen.throw(value)`; если генератор исключение проглотил (поймал и завершился), `with` его подавляет, и этот эксперимент я проверил:

```py
@contextmanager
def cm():
    print("enter")
    try: yield "res"
    except ZeroDivisionError as e: print("cm saw", e)
    finally: print("exit")

with cm():
    1/0          # → enter, cm saw division by zero, exit; исключение подавлено
```

А `async def` — это генераторы по сути. Корутина имеет те же `send`, `throw`, `close`, значение `return` возвращается через `StopIteration.value`, а `await` — это `yield from` для объектов с `__await__` (в байткоде `GET_AWAITABLE` + `SEND`). Отличия: нельзя итерировать корутину в `for`, повторный `send` в завершённую корутину — `RuntimeError: cannot reuse already awaited coroutine`, а если корутину создали и не дождались — при финализации придёт `RuntimeWarning: coroutine ... was never awaited` (это та же `_PyGen_Finalize`, там отдельная ветка для `CO_COROUTINE`). Это фундамент для фазы 3 (asyncio): event loop — по сути цикл, который вызывает `send` у корутин.

## 7. Ловушки

- **Генератор держит ресурс.** `while` по курсору внутри генератора, который потребитель не дочитал: курсор, файл или блокировка остаются открытыми до финализации. Явный `close()`/`closing()`.
- **Брошенный генератор держит свой фрейм.** Локальная переменная с большим объектом живёт, пока жив генератор.
- **`next()` без default внутри генератора** — после PEP 479 превращается в `RuntimeError`, а не в тихий конец.
- **Генератор не «перезапускается».** Для повторной итерации нужна новая инстанция.
- **Исключение в `finally` при финализации** уходит в stderr и не ловится.
- **Нельзя `send` ненулевое значение первым.** Забыл праймер — `TypeError`.

## 8. Odoo 19: где живут генераторы

### 8.1. `split_every` — ленивая нарезка

`odoo/tools/misc.py`, строка 684:

```py
def split_every(n, iterable, piece_maker=tuple):
    iterator = iter(iterable)
    piece = piece_maker(islice(iterator, n))
    while piece:
        yield piece
        piece = piece_maker(islice(iterator, n))
```

Это генераторная функция: тело не работает, пока не начнут итерировать; на каждый `next` она «откусывает» `n` элементов от общего итератора. Docstring честно предупреждает: `piece_maker` **«must consume the entire slice»** — иначе `islice` останется недоеденным и следующий кусок начнётся с середины предыдущего. Используется везде, где надо ограничить размер `IN (...)`: `for sub in split_every(cr.IN_MAX, ids)` (`ir_model.py:2385`, `ir_attachment.py:235`, `translate.py:1633`). Старый метод `cr.split_for_in_conditions` в 19.0 объявлен deprecated и делегирует `split_every` (`sql_db.py:268`).

### 8.2. Обход дерева триггеров — рекурсия через `yield from`

`odoo/orm/registry.py:1294`:

```py
def depth_first(self) -> Iterator[TriggerTree]:
    yield self
    for subtree in self.values():
        yield from subtree.depth_first()
```

и `Registry.get_dependent_fields` (строка \~619) — `for tree in ...depth_first(): yield from tree.root`. Здесь `yield from` делает именно то, что нужно: рекурсивный генератор отдаёт значения вложенных вызовов без промежуточных циклов. Обрати внимание на ранний `return` до `yield` в `get_dependent_fields`: функция всё равно остаётся генератором, потому что `yield` есть в теле, и `return` внутри просто означает `StopIteration`. Цена рекурсии — каждый уровень вложенности добавляет один делегирующий фрейм, так что для очень глубоких деревьев предел рекурсии остаётся лимитом.

Трюк из `ir_module.py:1005`: `_extract_resource_attachment_translations` содержит единственную строку `yield from ()`. Это способ объявить метод **генератором, который ничего не отдаёт** — чтобы наследники в других модулях могли делать `yield from super()...` и вызывающий код везде мог итерировать результат.

### 8.3. `odoo/tests/common.py: run` — трамплин на `send` и `throw`

```py
def run(gen_func):
    def done(f):
        try:
            try:
                r = f.result()
            except Exception as e:
                f = coro.throw(e)
            else:
                f = coro.send(r)
        except StopIteration:
            return

        assert isinstance(f, Future), f"coroutine must yield futures, got {f}"
        f.add_done_callback(done)

    coro = gen_func()
    try:
        next(coro).add_done_callback(done)
    except StopIteration:
        return
```

Это ровно протокол из разделов 2–3: генератор отдаёт `Future`, трамплин вешает на него колбэк; когда future готов — результат возвращается в генератор через **`send`**, а ошибка — через **`throw`** (так что в теле можно писать обычный `try/except`). Используется как декоратор `@run` в Chrome-тестах (строка \~1776): `d = yield self._websocket_send('DOM.getDocument', ..., with_future=True)` — читается как синхронный код, а исполняется асинхронно. Первый `next(coro)` — тот самый «праймер». Это в миниатюре идея `asyncio`, сделанная до его появления в языке.

### 8.4. QWeb: шаблон — это генератор

`odoo/addons/base/models/ir_qweb.py:1136`: компилятор генерирует Python-код, и функция шаблона заканчивается `yield from <def_name>_content(self, values)`. Каждый шаблон — генератор строк HTML; вложенные шаблоны делегируются через `yield from`, итоговый ответ склеивается из потока кусков, а не строится одной гигантской строкой через `+=`.

### 8.5. Что не генератор

`odoo.tools.groupby` (`misc.py:1206`) — в отличие от `itertools.groupby`, **не** ленивая: она собирает `defaultdict(list)` и возвращает `groups.items()`. Результат можно итерировать много раз, а ключи не обязаны идти подряд — но и память расходуется целиком. Не путай две функции с одним именем.

## 9. Шпаргалка

| Операция | Что происходит |
| --- | --- |
| `g = f()` | выполняется `RETURN_GENERATOR`, тело не работает, состояние `GEN_CREATED` |
| `next(g)` / `g.send(None)` | запуск до первого `yield` |
| `g.send(x)` | `x` становится значением выражения `yield`; на свежем — только `None` |
| `return v` | `StopIteration(v)`; `for`/`list` теряют `v`, `yield from` его возвращает |
| `g.throw(e)` | `e` возникает в точке `yield`; можно поймать |
| `g.close()` | `GeneratorExit` в точке `yield`; ответный `yield` — `RuntimeError`; в 3.13 возвращает значение `return` |
| `del g` | неявный `close()`; `finally` отработает сразу при отсутствии циклов |
| `yield from sub` | делегирует `send`/`throw`/`close`, результат — `return` sub |
| `StopIteration` в теле | `RuntimeError` (PEP 479) |

## Практика

1. **Аккумулятор-корутина.** Напиши генератор `averager()`: `send(x)` возвращает текущее среднее, `throw(ValueError)` сбрасывает состояние (и возвращает `None`), а `close()` печатает итог. Добавь декоратор `@primed`, который сам делает `next()` и сохраняет сигнатуру через `functools.wraps` (используй наработки урока #23). Проверь, что `send` на свежем без `@primed` падает.
2. **`flatten` на `yield from`.** Напиши `flatten(nested)` — рекурсивный генератор, разворачивающий вложенные списки, который **возвращает число элементов** через `return`, а внешний генератор получает его через `n = yield from flatten(...)`. Затем перепиши на `for ... yield` и покажи, что ломается. Объясни, почему `list(flatten(x))` не видит число.
3. **Odoo.** Напиши конвейер `read_csv_chunks(path, n)` на генераторах, который читает большой CSV кусками по `n` строк через `split_every` и ничего не держит целиком в памяти; в точке записи используй один `env.cr.savepoint()` на кусок. Проверь, что при исключении посередине файл закрывается (`with open` внутри генератора + `close()`), и покажи, что произойдёт, если потребитель просто перестанет итерировать.

Результат: код `averager`, `flatten`, вывод проверок и что получилось в пункте 3.

## Вопросы для самопроверки

1. Что происходит при вызове генераторной функции и что хранится внутри объекта генератора? Почему `send(5)` на свежем генераторе падает? Куда девается значение `return` в `for`, в `list()` и в `yield from`? Что делает PEP 479 и зачем?
2. Что делают `throw` и `close` на уровне байткода и состояния? Когда выполнится `finally` у брошенного генератора в CPython — и почему этому нельзя доверять для освобождения ресурсов? Что изменилось в `close()` и `throw()` в 3.12–3.13?
3. Чем `yield from sub()` отличается от `for x in sub(): yield x`? Как трамплин `run` из `odoo/tests/common.py` использует `send` и `throw`, и какая связь с `async def`?

## Источники

- [PEP 255 — Simple Generators](https://peps.python.org/pep-0255/)
- [PEP 342 — Coroutines via Enhanced Generators](https://peps.python.org/pep-0342/)
- [PEP 380 — Syntax for Delegating to a Subgenerator](https://peps.python.org/pep-0380/)
- [PEP 479 — Change StopIteration handling inside generators](https://peps.python.org/pep-0479/)
- [PEP 442 — Safe object finalization](https://peps.python.org/pep-0442/)
- [Python Reference: Yield expressions](https://docs.python.org/3/reference/expressions.html#yield-expressions)
- [inspect.getgeneratorstate](https://docs.python.org/3/library/inspect.html#inspect.getgeneratorstate)
- [CPython 3.13.5: Objects/genobject.c (gen\_send\_ex2, gen\_close, \_PyGen\_Finalize)](https://github.com/python/cpython/blob/v3.13.5/Objects/genobject.c)
- [CPython 3.13.5: Lib/contextlib.py (\_GeneratorContextManager)](https://github.com/python/cpython/blob/v3.13.5/Lib/contextlib.py)
- [odoo/tools/misc.py (ветка 19.0): split\_every, groupby](https://github.com/odoo/odoo/blob/19.0/odoo/tools/misc.py)
- [odoo/orm/registry.py (ветка 19.0): TriggerTree.depth\_first](https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py)
- [odoo/tests/common.py (ветка 19.0): run](https://github.com/odoo/odoo/blob/19.0/odoo/tests/common.py)
- [odoo/addons/base/models/ir\_qweb.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_qweb.py)
