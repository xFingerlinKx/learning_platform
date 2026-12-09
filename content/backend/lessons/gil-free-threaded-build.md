---
title: 'GIL: что он защищает и чего нет, free-threaded сборка'
slug: gil-free-threaded-build
direction: backend
module: cpython-internals
order: 200
level: advanced
kind: lesson
est_minutes: 25
summary: Что такое GIL, что он защищает и чего не защищает, когда потоки помогают, и free-threaded сборка по PEP 703 и PEP 779.
outcomes:
- Устройство GIL
- Что GIL защищает, а что нет
- Когда потоки помогают, а когда нет
- Free-threaded сборка PEP 703 и PEP 779
prerequisites: []
tags:
- cpython
- gil
- threads
- concurrency
applies_to:
- python-3.13
- odoo-19
sources:
- title: Thread State and the Global Interpreter Lock (C API, 3.13)
  url: https://docs.python.org/3.13/c-api/init.html#thread-state-and-the-global-interpreter-lock
- title: sys.setswitchinterval (3.13)
  url: https://docs.python.org/3.13/library/sys.html#sys.setswitchinterval
- title: Python/ceval_gil.c (v3.13.5)
  url: https://github.com/python/cpython/blob/v3.13.5/Python/ceval_gil.c
- title: PEP 703 – Making the Global Interpreter Lock Optional
  url: https://peps.python.org/pep-0703/
- title: PEP 779 – Criteria for supported status for free-threaded Python
  url: https://peps.python.org/pep-0779/
- title: 'What''s new in Python 3.14: free-threaded mode'
  url: https://docs.python.org/3.14/whatsnew/3.14.html#free-threaded-mode-improvements
status: published
updated: 2026-12-09
lang: ru
---

В уроке [Урок #19: байткод, dis и специализирующий интерпретатор](/directions/backend/lessons/bytecode-dis-specializing-interpreter/) мы уже касались eval breaker: в 3.13 проверка «не пора ли отдать GIL, обработать сигнал, отработать pending call» стоит в основном после `CALL` и на `JUMP_BACKWARD`, а не после каждой инструкции. Сегодня разберём сам замок: что такое GIL, *что* он защищает и *чего* не защищает, когда его отпускают, почему CPU-потоки не ускоряют чистый Python, и что изменилось со свободной многопоточностью (PEP 703) к 3.14–3.15. В конце — мост в Odoo 19: почему `start()` в проде почти всегда выбирает процессы, а не потоки.

Цифры и прогоны ниже — **CPython 3.13.5, обычная сборка с GIL** (как в уроке #19). Статус free-threaded сверен по документации 3.14 и 3.15.

## 1. Что такое GIL и как он устроен

GIL (global interpreter lock) — это **процессный mutex**. Байткод Python в одном интерпретаторе исполняет только тот поток, который сейчас держит замок. Это не «оптимизация для одноядерных машин» и не гарантия потокобезопасности твоего кода. Это инвариант объектной модели CPython.

Документация C API формулирует это прямо: интерпретатор не полностью потокобезопасен; без глобального замка даже простейшие операции ломаются. Классический пример — два потока одновременно делают `INCREF` одного объекта и теряют единицу счётчика ссылок. Отсюда правило: оперировать Python-объектами и вызывать Python/C API может только поток, захвативший GIL.

В 3.13.5 реализация лежит в `Python/ceval_gil.c`. Комментарий в начале файла описывает механику так:

- сам GIL — это булев флаг `locked`, доступ к которому защищён коротким мьютексом `gil_mutex`, а смену состояния сигналит condition variable `gil_cond`;
- поток, который хочет замок, сначала ждёт `interval` микросекунд и только потом выставляет `gil_drop_request`;
- `interval` доступен из Python как `sys.getswitchinterval()` / `sys.setswitchinterval()`. Типичное значение — **0.005 с (5 мс)**; на нашей 3.13.5 это и есть текущее значение по умолчанию;
- держатель проверяет запрос не «когда захочет», а через **eval breaker**. В `ceval_gil.c` ещё написано «на каждом обороте eval loop» — это упрощение. Как мы видели в уроке #19, в 3.13.5 breaker смотрят в основном после `CALL` и на `JUMP_BACKWARD`. Длинная последовательность инструкций без этих точек может держать GIL дольше «идеального» кванта;
- если замок отдают *по запросу другого потока*, включается **FORCE\_SWITCHING**: отпускающий поток ждёт, пока `last_holder` сменится. Иначе на многоядерной машине тот же поток мгновенно захватывает замок обратно, и «квант» растягивается далеко за 5 мс.

У каждого потока есть `PyThreadState`: свои кадры, исключение, `eval_breaker`. GIL как раз и защищает указатель на *текущий* thread state: прежде чем отдать замок, текущий указатель сохраняют (`PyEval_SaveThread`), а при захвате восстанавливают (`PyEval_RestoreThread`). Макросы `Py_BEGIN_ALLOW_THREADS` / `Py_END_ALLOW_THREADS` — это и есть эта пара.

Важно: квант — **идеальная** задержка, не гарантия. Докстринг `setswitchinterval` прямо говорит: фактическая частота переключения может быть ниже, если интерпретатор исполняет длинную неразрывную последовательность (это зависит от реализации и нагрузки). Кто победит в очереди после отпускания — решает планировщик ОС, у CPython своего шедулера потоков нет.

## 2. Что GIL защищает и чего не защищает

**Защищает**, пока замок удерживается:

- согласованность объектной модели: счётчики ссылок, аллокатор, внутреннее устройство builtins;
- операции, которые целиком выполняются в одной C-функции *без* отпускания GIL. На практике атомарны `list.append(x)` и `d[k] = v` для одного ключа: от начала до конца C-функции другой Python-поток объект не тронет.

**Не защищает:**

- инварианты приложения, которые занимают *несколько* инструкций. `d[k] += 1` — это прочитать, сложить, записать. Между ними может сработать eval breaker (в уроке #19 окно открывалось на `counter += one()`, а плотный `+= 1` на 3.13.5 мог пройти без гонки — не потому что `+=` «атомарный», а потому что в середине не было точки проверки);
- параллельный разгон CPU-bound Python-байткода по ядрам: в каждый момент байткод в этом интерпретаторе крутит один поток;
- данные C-расширения *после* `Py_BEGIN_ALLOW_THREADS`. Как только расширение отдало замок, другой поток может исполнять Python, а общее C-состояние нужно защищать уже своими примитивами.

GIL также **отдают** вокруг потенциально блокирующего I/O (чтение/запись файла, сокет) и в стандартной библиотеке на длинных вычислениях, которым Python-объекты не нужны: документация C API явно называет `zlib` и `hashlib`. `time.sleep` — тоже типичное место, где замок не держат, пока поток спит.

Коротко для собеседования: «GIL делает потокобезопасным *интерпретатор*, а не твою программу».

## 3. Когда потоки помогают, а когда нет

Следствие из устройства замка:

- **CPU-bound** чистый Python (длинный цикл, тяжёлый compute в ORM, сборка большого отчёта в Python) потоками почти не ускоряется. Четыре потока делают в четыре раза больше такой работы примерно за четырёхкратное время, плюс накладные расходы на борьбу за замок. На 3.13.5 в контрольном прогоне 4 потока с 4× CPU-работы заняли ≈ 4× времени одного потока.
- **I/O-bound** (ожидание сети, диска, ответа PostgreSQL, `time.sleep`) — другое дело: на время ожидания GIL обычно отпущен, и другие потоки могут работать. Четыре `time.sleep(0.3)` в четырёх потоках на той же 3.13.5 уложились примерно в 0.3 с, а не в 1.2 с.

Отдельный **процесс** — это отдельный интерпретатор и отдельный GIL. Поэтому классический способ загрузить несколько ядер CPU-bound Python — процессы (`multiprocessing`, prefork-воркеры), а не потоки. `asyncio` сюда не подмена: это кооперативная однопоточная модель, её разберём в модуле 3.2.

## 4. Free-threaded сборка (PEP 703 и PEP 779)

PEP 703 («Making the Global Interpreter Lock Optional») добавил конфигурацию сборки `--disable-gil`: тот же CPython, но без глобального замка и с перестройкой внутренностей, чтобы интерпретатор оставался потокобезопасным (biased / deferred reference counting из [Урок #13: PyObject и счётчик ссылок](/directions/backend/lessons/pyobject-reference-counting/), внутренние замки у контейнеров, stop-the-world для циклического GC). Бинарник обычно с суффиксом `t`: `python3.14t`, `python3.15t`.

Статус по официальным документам, без спекуляций про «когда станет default»:

- **3.13** — experimental free-threading build. Можно собирать и ставить, но это был этап I.
- **3.14** (7 октября 2025) — PEP 779: free-threaded Python **официально поддержан**, но сборка всё ещё **опциональна**, не умолчание. Специализирующий интерпретатор (PEP 659, урок #19) в этой сборке включён. What's New 3.14 оценивает штраф однопоточного кода примерно в **5–10%** в зависимости от платформы и компилятора. How-to «Python support for free threading» по suite pyperformance даёт более узкий диапазон: около **1%** на macOS aarch64 и **8%** на x86-64 Linux.
- **3.15** (9 октября 2026) — default по-прежнему обычная сборка с GIL. Что изменилось: официальные бинарники macOS **ставят поддержку free-threading по умолчанию** (как дополнительный бинарник, не вместо обычного `python3`); появился Stable ABI для free-threaded сборок (`abi3t`, PEP 803).

Две разные проверки, их путают:

```py
import sys, sysconfig

# Собрано ли это вообще как free-threaded build?
print(sysconfig.get_config_var("Py_GIL_DISABLED"))  # 1 или 0

# Держит ли *этот процесс* GIL прямо сейчас?
print(sys._is_gil_enabled())  # с 3.13; True / False
```

`python -VV` / `sys.version` у free-threaded сборки содержат фразу `free-threading build` (в 3.13 было `experimental free-threading build`).

Нюанс, который любят на собеседованиях. Даже на `python3.14t` импорт **C-расширения**, которое не объявило слот `Py_mod_gil` / `Py_MOD_GIL_NOT_USED`, может **включить GIL обратно и навсегда** — до конца жизни процесса. CPython печатает `RuntimeWarning` и называет первый такой модуль. Сборка при этом остаётся free-threaded (`Py_GIL_DISABLED == 1`), а `sys._is_gil_enabled()` уже вернёт `True`. Обойти проверку можно через `PYTHON_GIL=0` или `-X gil=0` — это сознательный риск: расширение не обещало быть безопасным без замка.

Цена свободной многопоточности не только в CPU. How-to прямо пишет: памяти обычно больше; интернированные через `sys.intern()` строки в этой сборке **бессмертны** (в обычной — нет, это мы разбирали в [Урок #18: is против ==, кэш малых целых и интернирование строк](/directions/backend/lessons/is-vs-eq-small-ints-interning/)). Встроенные `dict`, `list`, `set` защищены внутренними замками и стремятся вести себя «похоже на GIL», но документация советует не опираться на это и ставить `threading.Lock` на инварианты приложения. Итератор из нескольких потоков по-прежнему не контракт: можно увидеть дубли или пропуски.

Пока обычный CPython с GIL — это то, на чём крутится почти весь прод, включая Odoo. Free-threaded уже не эксперимент, но и не замена процессам: изоляцию по памяти и падениям он не даёт.

## 5. Мост в Odoo 19

В `odoo/service/server.py` функция `start()` выбирает сервер так:

- если включён `odoo.evented` — `GeventServer`;
- иначе если `config['workers']` истинно (`workers > 0`) — `PreforkServer`;
- иначе — `ThreadedServer`.

`ThreadedServer` поднимает `ThreadedWSGIServerReloadable`: на каждый HTTP-запрос — поток, плюс cron-потоки (`max_cron_threads`). Число HTTP-потоков ограничивает семафор: `ODOO_MAX_HTTP_THREADS` или, если его нет, `(db_maxconn - max_cron_threads) // 2`. Пока поток ждёт ответ PostgreSQL (блокирующий I/O в драйвере), GIL обычно отпущен, и другой запрос может работать. Как только несколько запросов одновременно уходят в тяжёлый Python-compute (пересчёт, отчёт, большой `mapped`), они снова выстраиваются за одним замком.

В том же `start()` для Linux x86-64 в threaded-режиме Odoo **явно** выставляет `MALLOC_ARENA_MAX=2` через `mallopt`, если переменная окружения не задана. Комментарий в исходнике стоит прочитать целиком: арены glibc полезны многопоточным C-программам, но «Due to the python's GIL, this optimization have no effect on multithreaded python programs», зато на 64-бит каждая арена по умолчанию 64 МиБ, и threaded-воркер быстро упирается в soft-лимит. Ты это уже видел в [Урок #16: аллокатор pymalloc — арены, пулы и почему процесс не отдаёт память ОС](/directions/backend/lessons/pymalloc-arenas-pools/): на Linux `memory_info` смотрит VMS, и раздутое виртуальное пространство убивает воркер даже без соответствующего RSS.

`PreforkServer` — другой контракт: `workers` HTTP-процессов плюс отдельные cron-процессы (`max_cron_threads`). У каждого процесса свой интерпретатор и свой GIL, поэтому CPU-bound Python реально идёт параллельно. Плюс то, чего потоки не дают: лимиты памяти на процесс, перезапуск упавшего воркера, изоляция курсоров и реестра. Даже если когда-нибудь Odoo будут гонять на free-threaded CPython, prefork останется осмысленным именно из-за изоляции, а не только из-за GIL.

Поэтому в продакшене Odoo почти всегда `workers > 0`. Threaded-режим удобен для разработки и Windows, но не для того, чтобы «накидать потоков и получить ядра».

## Практическое задание

Сохрани скрипт и запусти его своим CPython. Если есть `python3.14t` / `python3.15t` — прогони и на нём, сравнив `sys._is_gil_enabled()` и времена.

```py
import sys, sysconfig, time, threading

print("version:", sys.version)
print("Py_GIL_DISABLED:", sysconfig.get_config_var("Py_GIL_DISABLED"))
print("switchinterval:", sys.getswitchinterval())
print("gil_enabled:", getattr(sys, "_is_gil_enabled", lambda: "n/a")())

def cpu_bound(n):
    s = 0
    for i in range(n):
        s += i * i
    return s

def timed(fn):
    t0 = time.perf_counter()
    fn()
    return time.perf_counter() - t0

N, T = 8_000_000, 4

def run_cpu(threads):
    def one():
        cpu_bound(N)
    if threads == 1:
        one()
        return
    ts = [threading.Thread(target=one) for _ in range(threads)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()

print(f"cpu 1 thread:              {timed(lambda: run_cpu(1)):.3f} s")
print(f"cpu {T} threads ({T}x work):  {timed(lambda: run_cpu(T)):.3f} s")

def run_sleep(threads, delay=0.3):
    ts = [threading.Thread(target=time.sleep, args=(delay,)) for _ in range(threads)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()

print(f"sleep 1 x 0.3s:            {timed(lambda: run_sleep(1)):.3f} s")
print(f"sleep {T} x 0.3s:            {timed(lambda: run_sleep(T)):.3f} s")

def one():
    return 1

lock = threading.Lock()
N_RACE, T_RACE = 200_000, 8

def run(body):
    global counter
    counter = 0
    def worker():
        for _ in range(N_RACE):
            body()
    ts = [threading.Thread(target=worker) for _ in range(T_RACE)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    return counter

def inc_call():
    global counter
    counter += one()

def inc_locked():
    global counter
    with lock:
        counter += one()

expected = N_RACE * T_RACE
print("+= one(): ", run(inc_call), "ожидали", expected)
print("Lock:     ", run(inc_locked), "ожидали", expected)
```

Что нужно выяснить:

1. Какие значения `Py_GIL_DISABLED`, `sys._is_gil_enabled()` и `getswitchinterval()` у тебя? Какая версия CPython?
2. Во сколько раз 4 CPU-потока (4× работы) медленнее одного? Как соотносятся 4× `sleep(0.3)` и 0.3 с? Что из этого следует для GIL?
3. Какие `counter` получились без замка и с `Lock`? Свяжи это с eval breaker из урока #19.

## Вопросы для самопроверки

1. Что такое GIL и как он устроен в CPython (`locked`, `interval`, `gil_drop_request`, eval breaker, FORCE\_SWITCHING)? Что он защищает в объектной модели и чего не защищает? Почему `list.append` на практике атомарный, а `d[k] += 1` — нет, и когда замок отдают сами?
2. Почему CPU-bound Python-потоки не масштабируются по ядрам, а I/O-bound — масштабируются? Чем процесс в этом смысле отличается от потока?
3. Какой статус у free-threaded сборки в 3.13, 3.14 и 3.15? Чем `Py_GIL_DISABLED` отличается от `sys._is_gil_enabled()`, и почему импорт C-расширения может вернуть GIL? Как `start()` в Odoo 19 выбирает сервер и зачем в threaded-режиме ставят `MALLOC_ARENA_MAX=2`? Почему prefork в проде остаётся осмысленным даже без учёта GIL?

## Короткий итог модуля 1.3

Этим уроком закрываем карту модуля «CPython: объекты, память, сборщик мусора, GIL»:

- [Урок #13: PyObject и счётчик ссылок](/directions/backend/lessons/pyobject-reference-counting/)–[Урок #16: аллокатор pymalloc — арены, пулы и почему процесс не отдаёт память ОС](/directions/backend/lessons/pymalloc-arenas-pools/) — `PyObject` и refcount, циклический GC, `weakref`, pymalloc и почему процесс не отдаёт память ОС;
- [Урок #17: устройство dict и list — компактный словарь и over-allocation](/directions/backend/lessons/dict-list-internals/)–[Урок #18: is против ==, кэш малых целых и интернирование строк](/directions/backend/lessons/is-vs-eq-small-ints-interning/) — компактный `dict` и over-allocation у `list`, `is` против `==`, кэш малых целых и интернирование;
- [Урок #19: байткод, dis и специализирующий интерпретатор](/directions/backend/lessons/bytecode-dis-specializing-interpreter/)–#20 — байткод, специализирующий интерпретатор, GIL и free-threaded сборка.

Дальше — модуль 1.4: области видимости LEGB, замыкания и позднее связывание, декораторы, генераторы.

## Источники

- [Thread State and the Global Interpreter Lock (C API, 3.13)](https://docs.python.org/3.13/c-api/init.html#thread-state-and-the-global-interpreter-lock)
- [sys.setswitchinterval (3.13)](https://docs.python.org/3.13/library/sys.html#sys.setswitchinterval)
- [Python/ceval\_gil.c (v3.13.5)](https://github.com/python/cpython/blob/v3.13.5/Python/ceval_gil.c)
- [PEP 703 – Making the Global Interpreter Lock Optional](https://peps.python.org/pep-0703/)
- [PEP 779 – Criteria for supported status for free-threaded Python](https://peps.python.org/pep-0779/)
- [What's new in Python 3.14: free-threaded mode](https://docs.python.org/3.14/whatsnew/3.14.html#free-threaded-mode-improvements)
- [Python support for free threading (3.14)](https://docs.python.org/3.14/howto/free-threading-python.html)
- [sys.\_is\_gil\_enabled (3.14)](https://docs.python.org/3.14/library/sys.html#sys._is_gil_enabled)
- [What's new in Python 3.15](https://docs.python.org/3.15/whatsnew/3.15.html)
- [odoo/service/server.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/service/server.py)
