---
title: 'Аллокатор pymalloc: арены, пулы и почему процесс не отдаёт память ОС'
slug: pymalloc-arenas-pools
direction: backend
module: cpython-internals
order: 160
level: advanced
kind: lesson
est_minutes: 30
summary: Слои аллокаторов CPython, арены, пулы и классы размеров pymalloc; почему процесс не возвращает память ОС и как это измерить.
outcomes:
- Слои аллокаторов CPython
- Арены, пулы и классы размеров
- Почему процесс не отдаёт память ОС
- 'Как измерять память: объект и процесс'
prerequisites: []
tags:
- cpython
- pymalloc
- memory
- allocator
applies_to:
- python-3.13
- odoo-19
sources:
- title: Memory Management (C API) — The pymalloc allocator
  url: https://docs.python.org/3/c-api/memory.html
- title: Include/internal/pycore_obmalloc.h (ветка 3.13)
  url: https://github.com/python/cpython/blob/3.13/Include/internal/pycore_obmalloc.h
- title: Objects/obmalloc.c (ветка 3.13)
  url: https://github.com/python/cpython/blob/3.13/Objects/obmalloc.c
- title: PYTHONMALLOC / PYTHONMALLOCSTATS
  url: https://docs.python.org/3/using/cmdline.html#envvar-PYTHONMALLOC
- title: odoo/tools/osutil.py (ветка 19.0) — memory_info
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/osutil.py
- title: odoo/service/server.py (ветка 19.0) — Worker.check_limits, set_limit_memory_hard, MALLOC_ARENA_MAX
  url: https://github.com/odoo/odoo/blob/19.0/odoo/service/server.py
status: published
updated: 2026-12-09
lang: ru
---

В уроках [Урок #13: PyObject и счётчик ссылок](/directions/backend/lessons/pyobject-reference-counting/)–[Урок #15: weakref — слабые ссылки и кэши без утечек](/directions/backend/lessons/weakref-weak-references-caches/) мы смотрели на жизнь **одного объекта**: счётчик ссылок, циклический GC, слабые ссылки. Сегодня другой масштаб. Объекты уже умерли, `gc.collect()` отработал, а RSS воркера всё ещё десятки мегабайт, как после тяжёлого отчёта. Это не обязательно утечка в смысле «где-то жива ссылка». Часто виноват аллокатор: он отдаёт память операционной системе не побайтно, а **аренами**.

## 1. Две шкалы: объект и процесс

`sys.getsizeof(obj)` отвечает на узкий вопрос: сколько байт занимает **сам** этот объект (заголовок + его непосредственные данные). Он не включает:

- объекты, на которые он ссылается (у списка — только «скелет», не элементы);
- округление до класса размера в пуле pymalloc (запрос 20 байт на 64-bit получит блок 32);
- остальные арены, которые процесс держит «про запас», код интерпретатора, стеки, расширения.

Поэтому сумма `getsizeof` по всем живым объектам почти никогда не равна памяти процесса. Нужны ещё два числа самого процесса:

- **RSS** (resident, в Linux — `VmRSS`) — сколько физических страниц сейчас в RAM;
- **VMS** / address space (`VmSize`) — всё зарезервированное виртуальное адресное пространство, включая страницы, которые ещё не трогали.

Это разные величины. `mmap` арены на 1 MiB сразу увеличивает VMS; RSS растёт по мере того, как страницы реально записываются. На Linux Odoo при проверке лимита смотрит именно **VMS**, не RSS — к этому вернёмся в §6.

Быстрая проверка на Linux:

```py
import sys

def vms_rss():
    out = {}
    with open("/proc/self/status") as f:
        for line in f:
            key, _, val = line.partition(":")
            if key in ("VmSize", "VmRSS"):
                out[key] = val.strip()
    return out

print("getsizeof(object()) =", sys.getsizeof(object()))
print(vms_rss())
sys._debugmallocstats()  # пишет в stderr
```

`sys._debugmallocstats()` — непубличный, но стабильно существующий способ увидеть внутренности pymalloc. На macOS не будет `/proc`; там смотри `resource.getrusage(resource.RUSAGE_SELF).ru_maxrss` (в байтах) и помни, что Odoo на Darwin берёт RSS, не VMS.

## 2. Слои аллокаторов CPython

В заголовке `Include/internal/pycore_obmalloc.h` CPython рисует стопку слоёв. Упрощённо, снизу вверх:

1. Виртуальная память ОС (страницы 4 KiB).
2. Системный аллокатор: `malloc` / `mmap` / `VirtualAlloc`. Это **raw**-домен: `PyMem_RawMalloc`. Ему не нужно состояние Python-потока.
3. **pymalloc** — специализированный аллокатор мелких блоков. В обычной сборке с GIL он стоит за доменами MEM (`PyMem_Malloc`, буферы) и OBJ (`PyObject_Malloc`, объекты).
4. Сверху могут быть объектные free lists (`int`, `dict`, `float` и т.д.) — ты уже видел их в хвосте `_debugmallocstats`.

Правило pymalloc простое: запрос **≤ 512 байт** обслуживается из пулов. Всё, что больше, сразу уходит в `PyMem_RawMalloc()` и дальше в систему. Порог 512 выбран так, чтобы типичный новый словарь на 64-bit ещё попадал в пулы.

Отключить pymalloc можно переменной окружения `PYTHONMALLOC=malloc` — тогда MEM и OBJ тоже идут в системный `malloc`. `PYTHONMALLOCSTATS=1` печатает статистику pymalloc каждый раз, когда создаётся новая арена, и при выходе. В Python 3.13 появился **mimalloc**; free-threaded сборка (PEP 703) часто использует его вместо pymalloc. Дальше в уроке — обычный CPython с GIL и pymalloc (3.12–3.14). Свой интерпретатор всегда стоит сверить через `_debugmallocstats()`.

Важный практический вывод уже здесь: «я удалил объект» означает «блок вернулся в free list **своего** слоя». До ОС дело доходит только если выполнены условия этого слоя.

## 3. Арены, пулы, классы размеров

На актуальном 64-bit CPython (константы из `pycore_obmalloc.h` 3.12/3.13, проверено на 3.13.5) картина такая:

- выравнивание `ALIGNMENT = 16` байт → **32 класса размеров**: 16, 32, 48, …, 512;
- на 32-bit выравнивание 8 байт и 64 класса (8, 16, …, 512);
- **пул** — 16 KiB (`USE_LARGE_POOLS`, радикс-дерево адресов включено по умолчанию). В более старых сборках и на 32-bit пул был 4 KiB, как в устаревшем комментарии в начале того же заголовка. Смотри на `#define` и на вывод `_debugmallocstats()`, не на вступительный комментарий исходника;
- **арена** — **1 MiB** на 64-bit (256 KiB на 32-bit). На Linux обычно выделяется через `mmap`, на Windows — `VirtualAlloc`, иначе `malloc`;
- в одной арене ровно 64 пула по 16 KiB (плюс возможные потери на выравнивание арены).

Каждый пул обслуживает **один** класс размера и держит односвязный free list свободных блоков. Массив `usedpools` — это «текущие» пулы по классам: аллокация 20 байт считает индекс класса (`(nbytes - 1) >> 4` на 64-bit) и берёт блок из головы соответствующего пула. Если пул исчерпан, берётся следующий пул того же класса или вырезается новый из арены.

Свободные пулы **общие**: полностью опустевший пул класса 64 байт может быть переинициализирован под класс 128. Это как раз защита от классической болезни segregated storage — «у каждого размера свой неприкасаемый запас».

Округление дорого обходится в сумме. Экземпляр

```py
class Blob:
    __slots__ = ("a", "b", "c")
    def __init__(self, i):
        self.a = self.b = self.c = i

import sys
print(sys.getsizeof(Blob(0)))  # 56 на CPython 3.13/64-bit
```

занимает 56 байт (`PyObject` + три слота + pre-header GC из урока #13), но pymalloc выдаст блок **64** байт. 8 байт на объект «съедает» квантизация; на 400 тысячах объектов это уже несколько мегабайт, которые `getsizeof` не показывает как «лишние».

## 4. Почему процесс не отдаёт память ОС

Жизненный цикл блока:

1. объект умер (`ob_refcnt` дошёл до нуля или циклический GC из урока #14 его собрал) → `tp_dealloc` → `PyObject_Free` → блок встаёт в free list пула;
2. когда в пуле не осталось занятых блоков, пул возвращается в список свободных пулов арены (`freepools`);
3. арену отдают ОС (`munmap` / `VirtualFree` / `free`) **только если свободны все её пулы**.

Следствие, из-за которого и написан этот урок: **один живой объект удерживает всю арену целиком — 1 MiB**. Если после большого отчёта ты освободил 99% объектов, но «хвосты» (кэш на одну запись, логгер, случайный список в модуле, `default_env`) размазаны по сорока аренам, текущее число арен почти не падает. `_debugmallocstats` тогда выглядит характерно: `bytes in allocated blocks` уже маленькое, а `arenas allocated current` всё ещё как на пике, зато выросло число `unused pools`.

Это **не** то же самое, что утечка ссылок из уроков #13–#15. Счётчик ссылок честный, циклов нет, слабые ссылки тут ни при чём. Просто аллокатор не может вернуть арену, пока в ней жив хотя бы один блок.

Два уточнения из `Objects/obmalloc.c`.

Первое: одну **полностью свободную** арену специально оставляют (bpo-37257). Иначе простой цикл «выделил пачку — освободил пачку» молотил бы `mmap`/`munmap` на каждой итерации. Поэтому даже в идеальном случае после полной очистки `arenas allocated current` не обязан быть нулём.

Второе: список `usable_arenas` (арены, в которых ещё есть свободные пулы) упорядочен по числу свободных пулов. Новый пул предпочитают брать из **более заполненной** арены. Так пустые арены копятся на другом конце и их можно отдать ОС. Это эвристика против фрагментации, не гарантия.

Объекты крупнее 512 байт (большие `bytes`, буфер CSV, массив) pymalloc не держит. Их судьба — у системного `malloc`. У glibc тоже есть свои арены, и он тоже не всегда возвращает страницы ядру; `malloc_trim` может помочь, но это уже другой аллокатор. Путать арены pymalloc (1 MiB) и арены glibc (на 64-bit по умолчанию до 64 MiB) нельзя — в §7 будет, почему это важно для Odoo.

## 5. Как смотреть и что должно получиться

Ключевая строка вывода `sys._debugmallocstats()` — это не таблица классов, а итог по аренам:

- `arenas allocated current` — сколько 1 MiB кусков сейчас у процесса;
- `arenas reclaimed` — сколько раз арены реально вернули системе;
- `bytes in allocated blocks` против `unused pools` — если первое уже мало, а арен много, это фрагментация, не «живые объекты».

`tracemalloc` полезен, чтобы найти *какие* объекты живы, но пустые пулы внутри арены он не показывает: для него эти байты уже «освобождены».

Ниже — опыт, который стоит прогнать у себя. Числа будут отличаться (у меня на 3.13.5/Linux в чистом процессе было 2 арены в начале, 39 на пике). Важна форма: пик → после «почти всё удалил» арены на месте → после удаления хвостов `reclaimed` растёт, RSS/VMS падают.

```py
import gc
import os
import sys

class Blob:
    __slots__ = ("a", "b", "c")
    def __init__(self, i):
        self.a = self.b = self.c = i

def vms_rss():
    out = {}
    with open("/proc/self/status") as f:
        for line in f:
            key, _, val = line.partition(":")
            if key in ("VmSize", "VmRSS"):
                out[key] = val.strip()
    return out

def arena_lines():
    # _debugmallocstats пишет в stderr; перехватим коротко
    r, w = os.pipe()
    old = os.dup(2)
    os.dup2(w, 2)
    os.close(w)
    sys._debugmallocstats()
    os.dup2(old, 2)
    os.close(old)
    os.set_blocking(r, False)
    data = b""
    try:
        while True:
            chunk = os.read(r, 65536)
            if not chunk:
                break
            data += chunk
    except BlockingIOError:
        pass
    os.close(r)
    keys = (
        "arenas allocated current",
        "arenas reclaimed",
        "bytes in allocated blocks",
        "unused pools",
    )
    return [ln.strip() for ln in data.decode().splitlines() if any(k in ln for k in keys)]

print("sizeof", sys.getsizeof(Blob(0)))
print("start", vms_rss())
print(*arena_lines(), sep="\n")

N = 400_000
objs = [Blob(i) for i in range(N)]
print("peak", vms_rss())
print(*arena_lines(), sep="\n")

keepers = objs[::2000]          # ~200 объектов, размазанных по аренам
del objs
gc.collect()
print("after del 99.95%", vms_rss(), "keepers", len(keepers))
print(*arena_lines(), sep="\n")

del keepers
gc.collect()
gc.collect()
print("after keepers gone", vms_rss())
print(*arena_lines(), sep="\n")
```

Ожидаемая картина (качественно, не как догму по цифрам):

1. На пике — десятки арен, RSS/VMS выросли примерно на размер этих арен.
2. После `del objs` `allocated blocks` резко падает, но `arenas allocated current` остаётся прежним: 200 «хвостов» держат почти все арены. RSS почти не снижается.
3. После `del keepers` появляется заметный `reclaimed`, текущих арен мало (не обязательно до стартового числа: часть арен делят с самим интерпретатором, плюс одну пустую оставляют специально), RSS возвращается близко к началу.

Если на шаге 2 арены уже схлопнулись — ты, скорее всего, собирал «хвосты» из одного конца, и они попали в одну-две арены. Тогда увеличь разброс или держи каждый N-й объект, как в скрипте.

## 6. Мост в Odoo 19: лимиты воркера считают VMS

В `odoo/tools/osutil.py` функция `memory_info` устроена так:

```py
def memory_info(process):
    pmem = process.memory_info()
    # MacOSX allocates very large vms to all processes so we only monitor the rss usage.
    if system_name == 'Darwin':
        return pmem.rss
    return pmem.vms
```

На Linux это **виртуальный размер**, не RSS. Prefork-воркер в `odoo/service/server.py` (`Worker.check_limits`) после порции работы сравнивает его с `limit_memory_soft` (по умолчанию 2048 MiB). Если лимит превышен, `self.alive = False`: воркер **доживает текущий запрос** и выходит, мастер поднимает нового. Комментарий в коде говорит «e.g. caused by a memory leak», но после тяжёлого prefetch, импорта или отчёта это часто не живая ссылка, а арены pymalloc, которые не смогли уйти в `munmap`.

`limit_memory_hard` (по умолчанию 2560 MiB) — другой механизм: `set_limit_memory_hard()` вызывает `resource.setrlimit(RLIMIT_AS, ...)` на Linux. Это потолок адресного пространства. Следующая аллокация, которая его превысит, упадёт. Soft — «перезапустись, когда удобно»; hard — «дальше памяти нет».

Практический вывод для работы с Odoo:

- перезапуск воркера по soft limit — **штатный предохранитель**, не всегда баг;
- прежде чем искать «утечку» в своём модуле, различи два случая. Настоящая утечка ссылок: объекты живы (их видно в `gc.get_objects`, `tracemalloc`, в кэшах `Registry` / `ormcache`, в незакрытом курсоре из урока #13). Фрагментация пулов: объектов уже почти нет, а VMS высокий, `arenas allocated current` на пике, много `unused pools`;
- не суммируй `getsizeof` recordset'ов и не сравнивай это с лимитом воркера — шкалы разные.

## 7. Арены glibc — другая история, и только для threaded-режима

В конце `odoo/service/server.py`, когда сервер стартует **не** в prefork (`--workers 0`, один процесс с потоками) на Linux 64-bit, Odoo делает такую подстраховку, если переменная `MALLOC_ARENA_MAX` ещё не задана:

```py
libc = ctypes.CDLL("libc.so.6")
M_ARENA_MAX = -8
libc.mallopt(ctypes.c_int(M_ARENA_MAX), ctypes.c_int(2))
```

Это про арены **glibc**, не pymalloc. У malloc glibc на 64-bit арена по умолчанию до **64 MiB**, и библиотека норовит завести по арене на ядро, чтобы потоки меньше конкурировали. Из-за GIL в обычном CPython этот выигрыш почти нулевой, а VMS раздувается: несколько таких арен, и threaded-процесс уже упирается в soft limit на 2 GiB. Поэтому Odoo ограничивает их числом 2. Явно заданный `MALLOC_ARENA_MAX=0` оставляет поведение glibc по умолчанию.

В prefork эта правка **не ставится** и не нужна: у каждого воркера свой процесс и свой аллокатор. Путать «воркер распух из-за pymalloc» и «threaded-процесс распух из-за арен glibc» — частая ошибка на собеседовании и в проде.

## 8. Практическое задание

Прогони скрипт из §5 в обычном CPython 3.12–3.14 с GIL (не free-threaded). Автосборку можно не выключать: у `Blob` без циклов хватит счётчика ссылок, `gc.collect()` нужен скорее для порядка.

Что нужно выяснить:

1. Свои числа: `getsizeof(Blob(0))`, сколько арен было на старте, на пике, после `del objs` и после `del keepers`. Как изменились `VmRSS`/`VmSize` (или аналог на твоей ОС) на каждом шаге?
2. Почему после удаления 99,95% объектов арены почти не вернулись, хотя `bytes in allocated blocks` уже упал? Что именно держало эти 1 MiB куски?
3. Одной-двумя фразами: если бы это был prefork-воркер Odoo после большого `search` с prefetch, что показал бы `limit_memory_soft`, и почему перезапуск воркера здесь не признак обязательной утечки в твоём модуле?

## Вопросы для самопроверки

1. Как в актуальном 64-bit CPython устроен pymalloc: порог 512 байт, размеры арены и пула, классы размеров? Куда идёт запрос больше 512 байт? Почему `sys.getsizeof` нельзя складывать и сравнивать с RSS/VMS процесса?
2. При каких условиях арена возвращается операционной системе? Почему один живой объект может удерживать 1 MiB, и зачем CPython оставляет одну полностью свободную арену (bpo-37257)?
3. Что именно меряет `limit_memory_soft` в Odoo 19 на Linux, и когда воркер из-за него завершается? Чем арены glibc (`MALLOC_ARENA_MAX`) отличаются от арен pymalloc, и в каком режиме сервера Odoo ограничивает первые?

## Источники

- [Memory Management (C API) — The pymalloc allocator](https://docs.python.org/3/c-api/memory.html)
- [Include/internal/pycore\_obmalloc.h (ветка 3.13)](https://github.com/python/cpython/blob/3.13/Include/internal/pycore_obmalloc.h) — константы `ALIGNMENT`, `ARENA_SIZE`, `POOL_SIZE`
- [Objects/obmalloc.c (ветка 3.13)](https://github.com/python/cpython/blob/3.13/Objects/obmalloc.c) — возврат арены и комментарий про bpo-37257
- [PYTHONMALLOC / PYTHONMALLOCSTATS](https://docs.python.org/3/using/cmdline.html#envvar-PYTHONMALLOC)
- [odoo/tools/osutil.py (ветка 19.0) — memory\_info](https://github.com/odoo/odoo/blob/19.0/odoo/tools/osutil.py)
- [odoo/service/server.py (ветка 19.0) — Worker.check\_limits, set\_limit\_memory\_hard, MALLOC\_ARENA\_MAX](https://github.com/odoo/odoo/blob/19.0/odoo/service/server.py)
- [glibc Malloc Internals: Arenas and Heaps](https://sourceware.org/glibc/wiki/MallocInternals#Arenas_and_Heaps)
