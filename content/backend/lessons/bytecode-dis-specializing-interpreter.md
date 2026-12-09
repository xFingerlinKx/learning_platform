---
title: Байткод, dis и специализирующий интерпретатор
slug: bytecode-dis-specializing-interpreter
direction: backend
module: cpython-internals
order: 190
level: advanced
kind: lesson
est_minutes: 25
summary: Code object и wordcode, чтение вывода dis, почему counter += 1 — несколько инструкций, PEP 659 и экспериментальный JIT.
outcomes:
- Code object и wordcode
- Чтение вывода модуля dis
- Специализирующий интерпретатор PEP 659
- Экспериментальный JIT
prerequisites: []
tags:
- cpython
- bytecode
- dis
- interpreter
applies_to:
- python-3.13
- odoo-19
sources:
- title: PEP 659 – Specializing Adaptive Interpreter
  url: https://peps.python.org/pep-0659/
- title: dis — Disassembler for Python bytecode (3.13)
  url: https://docs.python.org/3.13/library/dis.html
- title: What's new in Python 3.13
  url: https://docs.python.org/3.13/whatsnew/3.13.html
- title: PEP 744 – JIT Compilation (Draft)
  url: https://peps.python.org/pep-0744/
- title: 'Include/internal/pycore_code.h (v3.13.5): ADAPTIVE_WARMUP_VALUE / ADAPTIVE_COOLDOWN_VALUE'
  url: https://github.com/python/cpython/blob/v3.13.5/Include/internal/pycore_code.h
- title: Python/specialize.c (ветка 3.13)
  url: https://github.com/python/cpython/blob/3.13/Python/specialize.c
status: published
updated: 2026-12-09
lang: ru
---

В уроке [Урок #18: is против ==, кэш малых целых и интернирование строк](/directions/backend/lessons/is-vs-eq-small-ints-interning/) компилятор уже вмешивался в картину: одинаковые константы сливались в `co_consts`, `(200+57)` сворачивался в `257`, а `is` становился инструкцией `IS_OP`. Сегодня посмотрим, что такое этот байткод, как его читать через `dis`, почему `counter += 1` — это несколько инструкций, и как начиная с 3.11 интерпретатор на ходу подменяет общие инструкции узкими (PEP 659). В конце — коротко про экспериментальный JIT, который стоит на плечах этой специализации, и мост в Odoo 19: `safe_eval` буквально проверяет белый список опкодов.

Цифры и дампы ниже — **CPython 3.13.5, 64-bit**. Пороги специализации — деталь реализации: в исходниках 3.13.5 это `ADAPTIVE_WARMUP_VALUE = 1` и `ADAPTIVE_COOLDOWN_VALUE = 52`. На своей версии перепроверь через `dis`.

## 1. Code object и wordcode

Исходник ты не исполняешь. `compile()` (и определение функции) даёт **code object** — `types.CodeType`. У функции он лежит в `f.__code__`. Важные поля:

- `co_code` — байты инструкций (то, что принято показывать снаружи)
- `co_consts`, `co_names`, `co_varnames` — константы, глобальные и атрибутные имена, локальные переменные
- `co_stacksize` — максимальная глубина стека вычисления
- `co_exceptiontable` — с 3.11 таблица обработчиков исключений вместо старых `SETUP_FINALLY` / `POP_BLOCK`

С 3.6 инструкция занимает **2 байта**: 1 байт опкод + 1 байт аргумент (`oparg`). Это wordcode. Если аргумент не влезает в 8 бит, перед инструкцией ставят один или несколько `EXTENDED_ARG` (в сумме до 32 бит). Сразу за некоторыми опкодами зарезервированы слоты `CACHE` — тоже по 2 байта: это не «команды для тебя», а место под inline-cache специализирующего интерпретатора.

Исполняет всё стековая машина: цикл в `_PyEval_EvalFrameDefault` (в 3.13+ его генерируют из описания инструкций). Типичный танец: положить значения на стек (`LOAD_*`), выполнить операцию (`BINARY_OP`, `CALL`, …), убрать результат в переменную (`STORE_*`). В начале функции почти всегда стоит `RESUME` (появился в 3.11) — точка входа для отладчика и трассировщика.

Важный нюанс 3.11+: `co_code` — «официальная» копия байткода, в слотах кэша там нули. Интерпретатор исполняет **изменяемую** копию `_co_code_adaptive`. Именно её подменяют специализированные опкоды. `dis.dis(f)` показывает исходные инструкции; `dis.dis(f, adaptive=True, show_caches=True)` — то, что реально бежит после прогрева. Файл `.pyc` из [Урок #11: система импорта — sys.modules, finders/loaders, циклические импорты](/directions/backend/lessons/import-system-sys-modules/) — сериализованный code object (marshal), не машинный код.

## 2. Почему `counter += 1` — несколько инструкций

```py
def inc():
    global counter
    counter += 1
```

На 3.13.5 `dis.dis(inc)` выглядит так (слоты `CACHE` скрыты, это поведение `dis` по умолчанию):

```py
RESUME
LOAD_GLOBAL    counter
LOAD_CONST     1
BINARY_OP      13 (+=)
STORE_GLOBAL   counter
RETURN_CONST   None
```

`+=` в исходнике выглядит как одна операция, а в байткоде это «прочитать — изменить — записать». `BINARY_OP` с операндом 13 — inplace-сложение; для обычного `a + b` операнд будет 0 (`+`). Локальная переменная шла бы через `LOAD_FAST` / `STORE_FAST` (индекс в массиве быстрых локалов кадра, без поиска в словаре). Глобальная — через `LOAD_GLOBAL` / `STORE_GLOBAL`. На уровне модуля без функции это были бы `LOAD_NAME` / `STORE_NAME`.

Старый учебниковый вывод: «раз это несколько инструкций, между ними можно переключить поток, значит `+=` не атомарный». С ним нужно быть аккуратнее. В современном CPython, включая 3.13, **eval breaker** (проверка «не пора ли отдать GIL, обработать сигнал, отработать pending call») ставится не после каждой инструкции, а в основном **после вызовов** и на **обратных прыжках** цикла (`JUMP_BACKWARD`). В середине `LOAD_GLOBAL` → `BINARY_OP` → `STORE_GLOBAL` проверки нет. Поэтому плотный цикл `counter += 1` на 3.13.5 в эксперименте не теряет обновления: итерация цикла заканчивает `+=` целиком, и только потом `JUMP_BACKWARD` может отдать GIL.

Окно гонки открывается, если в середину read-modify-write попадает точка проверки — например, вызов Python-функции:

```py
def one():
    return 1

def inc_call():
    global counter
    counter += one()
```

Байткод такой: `LOAD_GLOBAL counter`, `LOAD_GLOBAL one`, `CALL`, `BINARY_OP +=`, `STORE_GLOBAL`. После `CALL` eval breaker может переключить поток, пока на стеке уже лежит старое значение `counter`. Другой поток успевает прочитать то же самое и оба делают `STORE` — потерянное обновление. Это не отменяет вывод «`+=` — не одна инструкция»; он уточняет, *когда* окно реально открыто. Сам GIL разберём в следующем уроке; сегодня важна карта инструкций.

Ещё одно отличие, которое путают со специализацией: в 3.13 компилятор иногда склеивает соседние загрузки в супер-инструкцию, например `LOAD_FAST_LOAD_FAST` для `return a + b`. Это решение **времени компиляции**, его видно в `co_code` сразу, без прогрева. Специализация PEP 659 — другое: она происходит в рантайме и живёт только в `_co_code_adaptive`.

## 3. Специализирующий интерпретатор (PEP 659)

Идея PEP 659 (с 3.11): инструкция, которая выиграет от знания типов, сначала работает в общем виде, а потом **специализируется** под то, что реально видит. В байткоде сразу зарезервирован inline-cache (`CACHE`). Первый слот кэша — счётчик; остальные — рабочие данные: версия типа, версия ключей словаря, смещение атрибута, версия функции.

На 3.13.5 (`Include/internal/pycore_code.h`):

- `ADAPTIVE_WARMUP_VALUE = 1` — попытка специализации на **втором** выполнении инструкции. Первый раз типы ещё могут быть «неустановившимися» (классический пример из комментария в CPython: `STORE_ATTR`, когда атрибута ещё нет в экземпляре).
- `ADAPTIVE_COOLDOWN_VALUE = 52` — после специализации сайт не бросает её от одного промаха. Переспециализация — на **53-м** промахе гарда. 53 взяли как простое число, чтобы не попадать в периодический паттерн «каждый n-й объект другого типа».

Проверка на 3.13.5:

```py
import dis

def add(a, b):
    return a + b

dis.dis(add, adaptive=True, show_caches=True)  # BINARY_OP (+)
add(1, 2)                                      # всё ещё BINARY_OP
add(1, 2)                                      # BINARY_OP_ADD_INT
```

После двух вызовов с `int` общий `BINARY_OP` становится `BINARY_OP_ADD_INT`, `RESUME` — `RESUME_CHECK`. Если дальше долго давать `float`, на 53-м промахе сайт переспециализируется в `BINARY_OP_ADD_FLOAT`.

Другие семейства, которые ты увидишь в реальном коде:

- `LOAD_ATTR_INSTANCE_VALUE` — атрибут из массива значений экземпляра. В кэше живут версия типа и `keys_version` — та самая форма shared keys из [Урок #17: устройство dict и list — компактный словарь и over-allocation](/directions/backend/lessons/dict-list-internals/). Добавил экземпляру новое поле, форма словаря сменилась — гард промахнулся.
- `LOAD_ATTR_METHOD_WITH_VALUES` + `CALL_PY_EXACT_ARGS` — типичный вызов метода с совпавшей сигнатурой.
- Есть варианты для слотов, модулей, встроенных функций и т.д.

Специализированные имена вроде `BINARY_OP_ADD_INT` **не** входят в публичный `opcode.opmap`. Их показывает только `dis` с `adaptive=True`. Полиморфный сайт (то `int`, то `str`, то `float`) будет то и дело промахиваться и переспециализироваться — поэтому мономорфные точки вызова быстрее не из «магии», а потому что гарды стабильно зелёные.

## 4. Экспериментальный JIT

Специализация — это всё ещё интерпретатор, только с узкими опкодами и кэшем. Следующий ярус, с 3.13, — экспериментальный JIT: горячие участки (обычно циклы, то есть обратные прыжки `JUMP_BACKWARD`) переводятся в цепочки микро-опкодов и затем в машинный код техникой **copy-and-patch**. Это описано в информационном [PEP 744](https://peps.python.org/pep-0744/) (статус Draft). Пороги, с которых собирается trace, выше, чем у специализации, и между ветками 3.13/3.14 они уже менялись — запоминать конкретное число нет смысла.

Включается при сборке (`--enable-experimental-jit`), в рантайме — переменной `PYTHON_JIT`. В типичном Linux-CPython 3.13 его может не быть: наш 3.13.5 собран без него. Официальные бинарники 3.14 для macOS и Windows включают экспериментальный JIT, но он по-прежнему экспериментальный и не часть конфигурации по умолчанию. Для продакшн-воркеров Odoo сегодня важна специализация PEP 659, которая работает «из коробки», а не JIT.

## 5. Мост в Odoo 19

В `odoo/tools/safe_eval.py` (ветка 19.0) песочница для серверных действий, автоматизаций и строковых выражений устроена так:

1. Готовый `CodeType` передавать нельзя: `safe_eval` принимает только строку (или bytes) и сам делает `compile()`.
2. `assert_valid_codeobj` берёт множество опкодов через `dis.get_instructions(code_obj)` и проверяет, что оно ⊆ `_SAFE_OPCODES`. В чёрном списке отдельно стоят `IMPORT_*`, `STORE_ATTR`, `DELETE_ATTR`, `STORE_GLOBAL`, `DELETE_GLOBAL`.
3. В `co_names` запрещены имена с `__` и явный список `_UNSAFE_ATTRIBUTES` — среди них `co_code` и `_co_code_adaptive`. То есть из выражения нельзя ни достать байткод, ни полезть в адаптивную копию, которую интерпретатор переписывает.
4. То же рекурсивно для code object внутри `co_consts` (лямбды).
5. По умолчанию `dis.get_instructions` **не показывает** слоты `CACHE` и не смотрит `adaptive=True`. Проверяется официальный результат `compile()`, а не то, во что инструкции превратятся после прогрева. Поэтому Odoo не обязан держать в белом списке `BINARY_OP_ADD_INT`: такого опкода в `co_code` нет. Зато в списке есть версии опкодов с 3.10 по 3.14, включая `BINARY_OP`, `RESUME`, `LOAD_FAST_LOAD_FAST`, `RETURN_CONST`.

Второй практический вывод — про prefork. Специализация живёт в `_co_code_adaptive` code object процесса. После `fork` воркер наследует эту память (copy-on-write). Если мастер только загрузил модули и не гонял горячие методы, воркер прогревается уже на живых запросах: первые вызовы идут по общим инструкциям, со второго — узкие. Это не баг и не то, что нужно «включать»: так устроен 3.11+.

## Практическое задание

Сохрани скрипт и запусти его своим CPython.

```py
import dis, threading

def add(a, b):
    return a + b

print("=== add, до вызовов ===")
dis.dis(add, adaptive=True, show_caches=True)
add(1, 2)
print("=== после 1 вызова ===")
dis.dis(add, adaptive=True, show_caches=True)
add(1, 2)
print("=== после 2 вызовов ===")
dis.dis(add, adaptive=True, show_caches=True)

def add2(a, b):
    return a + b
for _ in range(5):
    add2(1, 2)
n = 0
while True:
    n += 1
    add2(1.0, 2.0)
    ops = [i.opname for i in dis.get_instructions(add2, adaptive=True)
           if i.opname.startswith("BINARY")]
    if ops and ops[0] != "BINARY_OP_ADD_INT":
        print(f"переспециализация после {n} вызовов с float: {ops}")
        break

def one():
    return 1

def inc():
    global counter
    counter += 1

def inc_call():
    global counter
    counter += one()

print("=== inc ===")
dis.dis(inc)
print("=== inc_call ===")
dis.dis(inc_call)

N, T = 200_000, 8

def run(body):
    global counter
    counter = 0
    def worker():
        for _ in range(N):
            body()
    threads = [threading.Thread(target=worker) for _ in range(T)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return counter

print("+= 1:      ", run(inc), "ожидали", N * T)
print("+= one():  ", run(inc_call), "ожидали", N * T)

lock = threading.Lock()

def inc_locked():
    global counter
    with lock:
        counter += one()

print("Lock + one:", run(inc_locked), "ожидали", N * T)
```

Что нужно выяснить:

1. На какой попытке `add` стал `BINARY_OP_ADD_INT`? После скольких `float` у `add2` сменился опкод, и на какой?
2. Чем байткод `inc` отличается от `inc_call`? Где в `inc_call` появляется точка, которой нет в `inc`?
3. Какие значения `counter` получились в трёх прогонах? Почему плотный `+= 1` может совпасть с `N * T`, а `+= one()` — нет? Что меняет `Lock`?

## Вопросы для самопроверки

1. Что такое code object и wordcode? Чем `co_code` отличается от `_co_code_adaptive`, и почему `counter += 1` в байткоде — это несколько инструкций? Почему в современном CPython плотный цикл `+= 1` может не давать гонку, а `counter += one()` — даёт?
2. Как работает специализирующий интерпретатор PEP 659: зачем `CACHE`, когда происходит специализация и переспециализация в 3.13, что такое гард? Как это увидеть через `dis`, и чем runtime-специализация отличается от супер-инструкции вроде `LOAD_FAST_LOAD_FAST`?
3. Как `safe_eval` в Odoo 19 проверяет выражение на уровне байткода? Почему достаточно смотреть результат `compile()` (без `adaptive=True`), зачем в `_UNSAFE_ATTRIBUTES` стоят `co_code` и `_co_code_adaptive`, и что из этого следует для prefork-воркера?

## Источники

- [PEP 659 – Specializing Adaptive Interpreter](https://peps.python.org/pep-0659/)
- [dis — Disassembler for Python bytecode (3.13)](https://docs.python.org/3.13/library/dis.html)
- [What's new in Python 3.13](https://docs.python.org/3.13/whatsnew/3.13.html)
- [PEP 744 – JIT Compilation (Draft)](https://peps.python.org/pep-0744/)
- [Include/internal/pycore\_code.h (v3.13.5): ADAPTIVE\_WARMUP\_VALUE / ADAPTIVE\_COOLDOWN\_VALUE](https://github.com/python/cpython/blob/v3.13.5/Include/internal/pycore_code.h)
- [Python/specialize.c (ветка 3.13)](https://github.com/python/cpython/blob/3.13/Python/specialize.c)
- [odoo/tools/safe\_eval.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/tools/safe_eval.py)
