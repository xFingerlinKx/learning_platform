---
title: heapq и bisect — приоритетные очереди, top-K, бинарный поиск
slug: heapq-bisect-top-k
direction: backend
module: stdlib-senior
order: 390
level: advanced
kind: lesson
est_minutes: 25
summary: Двоичная куча heapq, приоритетные очереди и top-K, бинарный поиск bisect с key= и их сложность на практических задачах.
outcomes:
- Куча — это массив, а не дерево указателей
- 'Вставка и извлечение: _siftdown и _siftup'
- heapify за O(n), heappushpop против heapreplace
- 'Приоритетная очередь: кортежи, счётчик, ленивое удаление'
prerequisites: []
tags:
- python
- stdlib
- heapq
- bisect
- algorithms
applies_to:
- python-3.13
- odoo-19
sources:
- title: https://docs.python.org/3.14/library/heapq.html
  url: https://docs.python.org/3.14/library/heapq.html
- title: https://docs.python.org/3.14/library/bisect.html
  url: https://docs.python.org/3.14/library/bisect.html
- title: https://docs.python.org/3.14/library/queue.html
  url: https://docs.python.org/3.14/library/queue.html
- title: https://docs.python.org/3.14/library/asyncio-queue.html
  url: https://docs.python.org/3.14/library/asyncio-queue.html
- title: https://docs.python.org/3.14/whatsnew/3.14.html
  url: https://docs.python.org/3.14/whatsnew/3.14.html
- title: https://github.com/python/cpython/blob/3.14/Lib/heapq.py
  url: https://github.com/python/cpython/blob/3.14/Lib/heapq.py
- title: https://github.com/python/cpython/blob/3.14/Modules/_heapqmodule.c
  url: https://github.com/python/cpython/blob/3.14/Modules/_heapqmodule.c
- title: https://github.com/python/cpython/blob/3.14/Lib/bisect.py
  url: https://github.com/python/cpython/blob/3.14/Lib/bisect.py
status: published
updated: 2026-12-20
lang: ru
---

Модуль 1.6 · стандартная библиотека для senior, урок 2 из 7: `heapq` и `bisect` изнутри. Двоичная куча в обычном `list`, `_siftup` в CPython, который сначала спускается до листа, а потом поднимает элемент (комментарий со ссылкой на Кнута), `heapify` за O(n), `heappushpop` против `heapreplace`, отсутствие decrease-key и ленивое удаление, публичные max-heap функции в 3.14, `nlargest`/`nsmallest`, `merge`; `bisect_left`/`bisect_right`, `insort`, ловушка `key`, почему поиск O(log n), а вставка O(n); где это встречается в Odoo 19 (`stock_quant.py`, `bus/websocket.py`, `account_account.py`) · \~25–30 минут

Продолжаем модуль 1.6 после [Урок #38: collections — defaultdict, Counter, deque, OrderedDict, ChainMap](/directions/backend/lessons/collections-defaultdict-counter-deque/) (`collections`). Там `Counter.most_common(n)` оказался вызовом `heapq.nlargest`, и я обещал разобрать кучу отдельно. Сегодня как раз этот урок, и к нему относится вопрос uproger №82 «Когда использовать heapq и bisect». На senior-собеседовании его редко задают в лоб. Обычно он всплывает внутри задачи: «найди top-10 за один проход», «сделай планировщик с отменой задач», «почему вставка в отсортированный список через `insort` тормозит». Поэтому сегодня разбираем не API, а устройство и цену операций.

Окружение: CPython **3.14.10** (venv урока), исходники ветки `3.14` на GitHub (`Modules/_heapqmodule.c`, `Lib/heapq.py`, `Modules/_bisectmodule.c`, `Lib/bisect.py`, `Lib/queue.py`, `Lib/asyncio/queues.py`). Odoo — ветка 19.0, коммит `c647cc92`. Все цифры и весь вывод ниже взяты из реальных прогонов на этой машине (разовые замеры `timeit`, важен порядок величин, а не третий знак). Про `list` и его over-allocation мы говорили в [Урок #17: устройство dict и list — компактный словарь и over-allocation](/directions/backend/lessons/dict-list-internals/), про GIL и free-threaded сборку в [Урок #20: GIL — что он защищает и чего нет, free-threaded сборка](/directions/backend/lessons/gil-free-threaded-build/).

## 1. Куча — это массив, а не дерево указателей

Двоичная куча (min-heap) хранится в обычном `list`, и дети элемента `k` лежат по индексам `2k + 1` и `2k + 2`, а родитель находится как `(k - 1) // 2`. Инвариант из docstring `heapq`: `a[k] <= a[2*k+1]` и `a[k] <= a[2*k+2]` для всех `k`. Отсюда главное свойство: **`a[0]` всегда минимальный элемент**. Никаких указателей, никакой отдельной структуры: куча — это список, в котором поддерживается порядок.

```py
import heapq, random
random.seed(1)
data = random.sample(range(100), 10)
h = data[:]; heapq.heapify(h)
print(data)
print(h)
```

```txt
data : [17, 72, 97, 8, 32, 15, 63, 57, 60, 83]
heap : [8, 17, 15, 57, 32, 97, 63, 72, 60, 83]
invariant heap[k] <= heap[2k+1], heap[2k+2]: ok
```

Проверь глазами: у `8` дети `17` и `15`, у `17` дети `57` и `32`, у `15` дети `97` и `63`. Список **не отсортирован** (после `15` идёт `57`), он лишь «частично упорядочен». Это важно для собеседования: `heap[1]` — не второй по величине элемент, гарантирован только минимум в корне. Второй минимум — один из двух детей корня, но какой именно, заранее не известно.

Два следствия устройства:

- памяти сверх самого списка нет: никаких узлов и указателей;
- индексация с нуля — сознательное отличие от учебников, где корень обычно имеет индекс 1. В `heapq.py` прямо сказано, что благодаря этому «heap\[0\] is the smallest item, and heap.sort() maintains the heap invariant».

## 2. Вставка и извлечение: `_siftdown` и `_siftup`

**`heappush`** кладёт элемент в конец списка и поднимает его вверх, пока он меньше родителя (`_siftdown`, в Python-версии это строки 221–233 `Lib/heapq.py`). Каждый шаг — одно сравнение с родителем, высота дерева log n, значит O(log n).

**`heappop`** запоминает `heap[0]`, переносит последний элемент на место корня и восстанавливает инвариант (`_siftup`). И вот здесь CPython делает неочевидную вещь. Учебниковый вариант спускает элемент вниз, меняя его с меньшим из детей, и **останавливается**, как только элемент не больше обоих детей. CPython поступает иначе: он спускает *меньшего ребёнка* вверх до самого листа, вообще не сравнивая с перемещаемым элементом, кладёт элемент в освободившийся лист и поднимает его обратно через `_siftdown`. Вот Python-версия (`Lib/heapq.py`, строки 274–292):

```py
def _siftup(heap, pos):
    endpos = len(heap)
    startpos = pos
    newitem = heap[pos]
    # Bubble up the smaller child until hitting a leaf.
    childpos = 2*pos + 1    # leftmost child position
    while childpos < endpos:
        # Set childpos to index of smaller child.
        rightpos = childpos + 1
        if rightpos < endpos and not heap[childpos] < heap[rightpos]:
            childpos = rightpos
        # Move the smaller child up.
        heap[pos] = heap[childpos]
        pos = childpos
        childpos = 2*pos + 1
    # The leaf at pos is empty now.  Put newitem there, and bubble it up
    # to its final resting place (by sifting its parents down).
    heap[pos] = newitem
    _siftdown(heap, startpos, pos)
```

Почему так? Комментарий прямо над функцией (строки 240–252) объясняет: при извлечении на место корня попадает **последний** элемент массива, а он, как правило, большой и всё равно провалится почти до дна. Поэтому ранняя проверка «уже на месте?» почти никогда не срабатывает, зато стоит сравнений на каждом уровне. Комментарий ссылается на Кнута: «See Knuth, Volume 3, where this is explained and quantified in an exercise» (D. Knuth, *The Art of Computer Programming*, vol. 3, *Sorting and Searching*). Там же сказано, зачем экономить сравнения: «извлечь приоритет» из элемента `heapq` не умеет, поэтому сравнение может быть дорогим пользовательским `__lt__` или сравнением кортежей.

Я воспроизвёл замер из этого комментария. Обёртка `C` считает вызовы `__lt__`; «classic» — мой учебниковый `_siftup` с ранней остановкой, «cpython» — `heapq._siftup`:

```txt
n=1000: heapify compares classic 1855 vs cpython 1646; exhaustive heappop classic 14956 vs cpython 8671
n=10000: heapify compares classic 18851 vs cpython 16465; exhaustive heappop classic 216624 vs cpython 120205
n=1000: pure-python _siftup heapify 1646, heappops 8671
```

На тысяче элементов вышло 1855 против 1646 при построении кучи и 14956 против 8671 при полном вычерпывании. В комментарии CPython для трёх прогонов указаны 1837/1855/1847 → 1663/1659/1660 и 14996/14966/15024 → 8680/8678/8703, то есть порядок тот же. Полное вычерпывание кучи обходится почти **вдвое дешевле** по сравнениям. Обрати внимание, что `heapq._siftup` доступен и из Python: в 3.14 `from _heapq import *` перекрывает Python-функции, но приватные `_siftup`/`_siftdown` остаются питоновскими.

В C-версии (`_heapqmodule.c`) та же логика, плюс две детали:

- после каждого сравнения проверяется, не изменился ли размер списка, и если изменился, поднимается `RuntimeError: list changed size during iteration`. Такое бывает, если пользовательский `__lt__` сам меняет кучу;
- для free-threaded сборки записи в массив идут через `FT_ATOMIC_STORE_PTR_RELAXED`, а сами функции помечены `@critical_section heap` (об этом в разделе 5).

## 3. `heapify` за O(n), `heappushpop` против `heapreplace`

**`heapify`** строит кучу снизу вверх: вызывает `_siftup` для всех узлов, у которых есть дети, от `n//2 - 1` до `0`. Почему O(n), а не O(n log n)? Половина узлов — листья, им делать нечего. Четверть узлов спускается максимум на 1 уровень, восьмая часть — на 2 и так далее. Сумма n/4·1 + n/8·2 + n/16·3 + … сходится к O(n).

В C-версии есть ещё оптимизация: при `n > 2500` (`_heapqmodule.c`, строка 374) включается `cache_friendly_heapify`. Комментарий объясняет, что при обратном проходе дети успевают уйти из кэша к моменту обработки родителя, поэтому после обработки пары братьев сразу обрабатывается их родитель. Число сравнений и итоговая куча те же, меняется только порядок обхода.

Замеры:

```txt
n=10000: compares by 10000 heappush: 22476
n=10000: compares by heapify     : 16557
n=   10,000: heapify     0.24 ms | n heappush     0.55 ms | sorted     1.28 ms
n=  100,000: heapify     5.61 ms | n heappush     8.88 ms | sorted    21.22 ms
n=1,000,000: heapify    28.47 ms | n heappush    60.83 ms | sorted   228.08 ms
```

Если данные уже лежат в списке, `heapify` примерно вдвое быстрее, чем n вызовов `heappush`, и заметно быстрее полной сортировки. Правило: **есть готовый список — `heapify`, элементы приходят по одному — `heappush`**.

**`heappushpop` и `heapreplace`** часто путают. Обе операции сохраняют размер кучи, но делают разное:

- `heapreplace(heap, item)` — сначала извлечь минимум, потом вставить `item`. Возвращённое значение **может быть больше `item`**: новый элемент кладётся в корень и просеивается вниз, даже если он меньше всех;
- `heappushpop(heap, item)` — сначала вставить, потом извлечь. Если `item` меньше `heap[0]`, он возвращается сразу, а куча не меняется (строки 164–169 `heapq.py`). Поэтому результат никогда не больше `item`.

```txt
heap [1, 3, 5]
heappushpop(h, 0) -> 0 heap [1, 3, 5]
heapreplace(h, 0) -> 1 heap [0, 3, 5]
```

Для top-K нужна именно `heapreplace`, но только **после** проверки `if x > h[0]`. В docstring `heapreplace` этот приём записан так: `if item > heap[0]: item = heapreplace(heap, item)`.

## 4. Приоритетная очередь: кортежи, счётчик, ленивое удаление

Типичная запись — кортеж `(priority, task)`. Проблема в том, что при равных приоритетах Python начинает сравнивать `task`, а объекты часто не поддерживают `<`:

```txt
TypeError: '<' not supported between instances of 'Job' and 'Job'
```

Документация `heapq` (раздел «Priority Queue Implementation Notes») перечисляет четыре проблемы приоритетной очереди: стабильность при равных приоритетах, несравнимые задачи, смена приоритета и удаление из середины. Первые две решаются тройкой `(priority, count, task)`, где `count` — уникальный счётчик из `itertools.count()`. Он служит tie-breaker'ом (FIFO при равных приоритетах), и сравнение никогда не доходит до `task`:

```txt
stable order: ['x', 'y', 'b', 'c', 'd']
```

**Операции decrease-key в `heapq` нет**: нельзя найти элемент и изменить его приоритет на месте, потому что поиск в куче — O(n). Стандартное решение — **ленивое удаление**. Запись хранится как изменяемый список `[priority, count, task]`, а словарь `entry_finder` указывает с задачи на её запись. «Удалить» значит вынуть запись из словаря и заменить в ней задачу маркером `REMOVED`. «Изменить приоритет» значит пометить старую запись и добавить новую. Устаревшие записи всплывут наверх позже, и `pop_task` их просто пропустит:

```py
def remove_task(task):
    entry = entry_finder.pop(task)
    entry[-1] = REMOVED

def pop_task():
    while pq:
        priority, count, task = heappop(pq)
        if task is not REMOVED:
            del entry_finder[task]
            return task
    raise KeyError('pop from an empty priority queue')
```

Прогон рецепта из документации: `send_mail` перенесён с приоритета 5 на 0, `report` отменён.

```txt
heap entries: [(0, 'send_mail'), (1, 'recompute'), (3, '<removed>'), (5, '<removed>')]
len(pq) = 4 live tasks = 2
pop order: ['send_mail', 'recompute'] | len(pq) after = 2
```

Цена подхода: в куче копится мусор, памяти нужно O(число операций), а не O(число живых задач). Если отмен много, периодически делай `heap[:] = [e for e in heap if e[-1] is not REMOVED]; heapify(heap)` за O(n). Почему запись именно `list`, а не `tuple`? Маркер пишется в саму запись (`entry[-1] = REMOVED`), а кортеж неизменяем. Ещё одна деталь из моего прогона: после выдачи всех живых задач в куче остались 2 помеченные записи. `len(pq)` — это не число живых задач, живые считает `len(entry_finder)`.

**Max-heap.** Раньше для максимума клали отрицательные приоритеты. В **3.14** появились публичные `heappush_max`, `heappop_max`, `heapify_max`, `heapreplace_max`, `heappushpop_max` (в документации у каждой стоит «Added in version 3.14»). До этого max-heap варианты существовали только как приватные `_heapify_max`, `_heappop_max`, `_heapreplace_max`: я проверил исходники 3.13, публичных `heappush_max`/`heappushpop_max` там не было. В 3.14 на них переведены `nlargest` и `merge(reverse=True)`. Odoo 19 поддерживает Python от 3.10, поэтому в коде, который должен работать и на старых версиях, эти функции использовать нельзя. В документации 3.14 есть пример «бегущей медианы» на двух кучах: max-heap для нижней половины и min-heap для верхней.

```txt
max-heap (3.14 heappush_max): [9, 3, 5, 1] top: 9
```

## 5. top-K: `nlargest`/`nsmallest`, `sorted`, `min`/`max`

`nlargest(k, iterable)` держит **min-кучу размера k** из лучших кандидатов. Вершина такой кучи — худший из текущих k, и новый элемент сравнивается только с ней: если он не лучше, куча не трогается (одно сравнение). Симметрично `nsmallest` держит max-кучу размера k, поэтому внутри вызывает `heapify_max`. Кроме того, в обеих функциях есть два коротких пути (`heapq.py`, строки 483–497): при `n == 1` вызывается `min()`/`max()`, а если `n >= len(iterable)`, результат даёт `sorted()`. Элементы хранятся как `(elem, i)`, а с `key` как `(key, i, elem)`, поэтому ничьи разрешаются по порядку появления, а сами элементы не сравниваются между собой.

Замер на 1 000 000 случайных float:

```txt
n = 1,000,000, случайные float
k=      1: nlargest      9.1 ms | sorted[:k]    203.9 ms | своя куча k     18.2 ms | max      9.0 ms
k=     10: nlargest      9.2 ms | sorted[:k]    201.0 ms | своя куча k     18.2 ms
k=  1,000: nlargest     12.3 ms | sorted[:k]    201.9 ms | своя куча k     19.9 ms
k=100,000: nlargest    305.1 ms | sorted[:k]    203.1 ms | своя куча k    146.7 ms
k=900,000: nlargest    771.9 ms | sorted[:k]    212.1 ms | своя куча k    278.4 ms
generator n=1,000,000, k=100: nlargest 42.9 ms | sorted 254.6 ms
nsmallest(100): random 10.2 ms | reverse-sorted input 201.1 ms
```

«Своя куча k» — это `heapify(data[:k])`, затем цикл `if x > h[0]: heapreplace(h, x)`, затем сортировка результата. Выводы:

- при **k = 1** бери `min`/`max`: `nlargest(1)` внутри и так вызывает `max`, отсюда одинаковые 9,1 и 9,0 мс;
- при **маленьком k** `nlargest` в \~20 раз быстрее полной сортировки (9–12 мс против \~202 мс);
- при **k, сравнимом с n** (здесь k = 100 000 и 900 000), `sorted` выигрывает: он делает O(n log n) в C, а куча на каждый подходящий элемент выполняет `heapreplace` с log k. Документация так и говорит: «For larger values, it is more efficient to use the sorted() function»;
- если данные — **поток или генератор**, `sorted` обязан материализовать всё, а `nlargest` хранит только k элементов: 42,9 против 254,6 мс;
- худший случай для кучи — вход, где каждый новый элемент лучше текущего порога. На обратно отсортированном входе `nsmallest(100)` занял 201 мс против 10 мс на случайном.

Сложность top-K через кучу — O(n log k) в худшем случае и около O(n) на случайных данных, память O(k).

**`merge`** сливает несколько уже отсортированных потоков лениво, через генератор, и держит в куче по одному текущему элементу из каждого источника (куча размера числа источников). Внутри записи вида `[value, order, next]`, где `order` — номер источника, поэтому равные элементы выходят в порядке источников (слияние стабильно).

```txt
merge 3x300k sorted: heapq.merge 160.6 ms | sorted(a+b+c) 67.4 ms
merge is lazy: generator first 3: [38, 53, 62]
```

Если все данные уже в памяти, `sorted(a + b + c)` быстрее: `merge` реализован на Python и выдаёт элементы по одному. Сила `merge` в другом: он ленивый, работает с потоками и файлами, которые не помещаются в память, и умеет отдавать первые k элементов слияния, не дочитывая остальное.

## 6. Потоки: GIL, free-threaded и `PriorityQueue`

Один вызов `heappush` или `heappop` в сборке с GIL не прерывается посередине байткодом другого потока, пока не вызовет пользовательский `__lt__`. Но составные действия вроде «посмотреть `heap[0]`, решить, извлечь ли» состоят из нескольких операций. В C-модуле 3.14 все публичные функции помечены `@critical_section heap`: в free-threaded сборке это блокировка на сам список-кучу на время одного вызова. Инвариант внутри вызова сохраняется, но несколько вызовов подряд атомарными не становятся.

```txt
3.14.10 | GIL enabled: True
4 threads x 20000 push/pop: exceptions = 0 | heap invariant ok: True | len = 1268
RuntimeError: list changed size during iteration
```

Первая строка результата: 4 потока делали случайные `heappush`/`heappop`, исключений нет, инвариант цел. Вторая строка: `__lt__` элемента очистил саму кучу во время просеивания, и C-код это поймал. Для многопоточной очереди берут `queue.PriorityQueue` (`Lib/queue.py`, строка 280): внутри обычный `list`, `_put` вызывает `heappush`, `_get` вызывает `heappop`, а `Queue` добавляет мьютекс, блокирующее ожидание, `maxsize` и `task_done`/`join`. У `asyncio.PriorityQueue` (`Lib/asyncio/queues.py`, строка 283) та же идея для корутин одного event loop. Помни, что сравниваются сами элементы очереди, поэтому правило `(priority, count, item)` действует и здесь.

```txt
PriorityQueue order: [(1, 'a'), (2, 'b'), (3, 'c')]
get_nowait on empty -> queue.Empty
asyncio.PriorityQueue order: [(1, 'a'), (2, 'b'), (3, 'c')]
```

## 7. `bisect`: точка вставки за O(log n)

`bisect` ищет в **отсортированной** последовательности не элемент, а **место для вставки**. Документация подчёркивает, что `__eq__` не вызывается никогда, только `<`. Отсюда две функции:

- `bisect_left(a, x)` — первая позиция, где можно вставить `x` **перед** равными элементами: слева всё `< x`, справа всё `>= x`;
- `bisect_right(a, x)` (он же `bisect`) — позиция **после** равных: слева всё `<= x`, справа всё `> x`.

Разница `bisect_right - bisect_left` даёт число вхождений `x`. `insort_left`/`insort_right` (`insort` = `insort_right`) находят позицию и вызывают `a.insert`.

```txt
bisect_left(a, 3) = 1 | bisect_right(a, 3) = 4 | count of 3 = 3
bisect is bisect_right: True | insort is insort_right: True
lo/hi: bisect_left(a, 3, 2, 4) = 2
```

Цикл в `bisect_left` (Python-версия, строки 93–99 `bisect.py`) делит отрезок пополам, поэтому нужно \~log2(n) сравнений, и функции работают с любой последовательностью с индексацией, не только со списком (в замере ниже использован `range`):

```txt
n=      1,000: bisect_left     416 ns
n=  1,000,000: bisect_left     787 ns
n=100,000,000: bisect_left    1035 ns
```

В 100 000 раз больше элементов — и всего примерно в 2,5 раза больше времени, большую часть которого составляет сам вызов функции. Параметры `lo`/`hi` ограничивают отрезок поиска. Ими удобно искать в «окне» или вставлять подряд возрастающие элементы, начиная с прошлой позиции.

**Ловушка `key` (с 3.10).** Проверь себя: в `bisect_left(a, x, key=f)` функция `f` применяется **к элементам `a`, но не к `x`**. Документация говорит прямо: «To support searching complex records, the key function is not applied to the x value», то есть `x` передаётся уже как ключ. А в `insort` наоборот: «the key function (if any) is applied to x for the search step but not for the insertion step». В исходнике это видно в строках 69–71 `insort_left`: `bisect_left(a, key(x), lo, hi, key=key)`.

```txt
bisect_left(rows, 20, key=lambda r: r[1]) = 1
bisect_left(rows, ('bob', 20), key=...): TypeError: '<' not supported between instances of 'int' and 'tuple'
after insort(rows, ('abe', 15), key=...): [('ann', 10), ('abe', 15), ('bob', 20), ('cid', 30)]
insort(rows, 25, key=...): TypeError: 'int' object is not subscriptable
len=524,288: key() calls in one bisect_left = 19 (log2 = 19)
```

Правило: **в `bisect_*` передавай ключ, в `insort_*` — сам элемент**. Последняя строка показывает ещё одну особенность: результат `key` нигде не кэшируется, и один поиск вызывает `key` 19 раз. Если `key` дорогой, документация советует `functools.cache` или отдельный список заранее вычисленных ключей.

**Поиск O(log n), вставка O(n).** `insort` находит место быстро, но `list.insert(i, x)` сдвигает хвост списка через `memmove`. Документация пишет: «the O(log n) search is dominated by the slow O(n) insertion step». Сравним с `SortedList` из стороннего пакета `sortedcontainers` 2.4.0 (список отсортированных блоков):

```txt
n=   10,000 inserts: bisect.insort       5.6 ms | SortedList.add      4.4 ms
n=  100,000 inserts: bisect.insort     477.4 ms | SortedList.add     55.1 ms
n=1,000,000 inserts: bisect.insort   64564.1 ms | SortedList.add    975.8 ms
n=   100,000: list.insert(0)     35.5 us | SortedList add+remove    1.3 us
n=10,000,000: list.insert(0)   6283.8 us | SortedList add+remove    1.5 us
```

Построение отсортированного списка миллионом вызовов `insort` заняло 64,6 с против 1,0 с у `SortedList`. Если нужно один раз получить отсортированный список, дешевле набрать элементы и один раз вызвать `sort()`. `insort` хорош, когда список **поддерживается** отсортированным, вставок немного или список маленький.

**Потокобезопасность.** В отличие от `heapq`, документация `bisect` прямо предупреждает: функции модуля не потокобезопасны, и параллельный `insort_left` из нескольких потоков может оставить список неотсортированным.

**Когда `bisect` уместен:**

- поиск диапазона: тарифные сетки и пороги («какая ставка для суммы x»), границы интервалов, грейды. Хранится отсортированный список границ, `bisect_right(limits, x)` даёт номер диапазона;
- поиск по отсортированным временным меткам: «все события между t1 и t2» — это срез `a[bisect_left(ts, t1):bisect_right(ts, t2)]`;
- проверка вхождения, когда данные уже отсортированы и меняются редко;
- для точного поиска по ключу документация прямо рекомендует `dict`: «For locating specific values, dictionaries are more performant».

## 8. Мост к Odoo 19

Я прогнал `grep` по словам `heapq` и `bisect` по всем `.py` файлам Odoo 19.0 (`c647cc92`). Нашлось **четыре файла**, и в `odoo/` (ядро) нет ни одного совпадения:

| Файл и строки | Что делает |
| --- | --- |
| `addons/stock/models/stock_quant.py:2, 675, 678` | `heapq` в A\*-поиске стратегии изъятия `least_packages` |
| `addons/bus/websocket.py:2, 782` | `bisect.insort(..., key=...)` для истории отправленных уведомлений |
| `addons/bus/websocket.py:19, 140, 741` | `queue.PriorityQueue` для управляющих команд websocket |
| `addons/account/models/account_account.py:1, 645` | `bisect_left` ищет ближайший предыдущий код счёта |
| `addons/sale_edi_ubl/models/product_product.py:3, 26, 28` | `bisect.insort` вставляет домены поиска товара по приоритету |

**1. A\* на куче в `stock`.** `_run_least_packages_removal_strategy_astar` (`stock_quant.py`, строка 638) подбирает набор упаковок, чтобы выдать нужное количество, открыв как можно меньше упаковок. Внутри объявлен свой класс `PriorityQueue` (строки 667–678):

```py
        class PriorityQueue:
            def __init__(self):
                self.elements = []

            def empty(self) -> bool:
                return not self.elements

            def put(self, item, priority):
                heapq.heappush(self.elements, (priority, item))

            def get(self):
                return heapq.heappop(self.elements)[1]
```

Фронтир A\* (строка 702) всегда отдаёт узел с наименьшей эвристикой `len(taken_packages) + count_remaining / qty_by_package[next_index][1]`. Записи здесь — пары `(priority, item)` **без счётчика**. Узел — это `namedtuple("Node", "count_remaining taken_packages next_index")`, и он сравним, поэтому при равных приоритетах сравнение просто переходит ко второму элементу кортежа, и порядок между равными определяется содержимым узлов, а не порядком добавления. Для алгоритма это не важно: ему нужен любой узел с минимальной оценкой. Код оборачивает цикл в `except MemoryError`: фронтир A\* может разрастись.

**2. `bisect` с `key` в `bus`.** У websocket-соединения есть `_notif_history` — «history of last sent notifications in the format (notif\_id, send\_time) always sorted by notif\_id ASC» (строки 327–328). Уведомления могут прийти не по порядку id, потому что транзакции коммитятся в разное время. Поэтому каждое новое кладётся на своё место:

```py
            bisect.insort(self._notif_history, (notif["id"], time.time()), key=lambda x: x[0])
```

Обрати внимание на `key=lambda x: x[0]`: это `insort`, поэтому `key` применяется и к вставляемому кортежу. Если бы здесь стоял `bisect_left` с тем же `key`, пришлось бы передавать сам id. Дальше история обрезается только **с начала**, по возрастанию id (строки 795–802), а порог `MAX_NOTIFICATION_HISTORY_SEC = 10`. Комментарий в коде (строки 783–793) объясняет почему: если выкинуть из середины просроченный id, следующий запрос `id > last AND id NOT IN (...)` пришлёт его снова. Это хороший пример «отсортированный список поддерживаем вставками, читаем срезом с головы». Список короткий (окно в 10 секунд), так что O(n) на вставку не страшен.

**3. `queue.PriorityQueue` в `bus`.** `PollablePriorityQueue(PriorityQueue)` (строка 140) — это `queue.PriorityQueue` с парой сокетов, чтобы очередь можно было ждать через `select`. Команды кладутся так (строка 741):

```py
        self.__cmd_queue.put((command, next(_command_uid), data))
```

Это ровно рецепт из раздела 4. `command` — `IntEnum` `ControlCommand` (`CLOSE = 0`, `SEND = 1`, `DISPATCH = 2`), поэтому закрытие обгоняет отправку. `_command_uid = count(0)` (строка 214) сохраняет порядок между командами одного типа и не даёт сравнению дойти до `data`, который бывает словарём. Модель этого порядка:

```txt
command order: [(0, 3), (1, 1), (1, 4), (2, 0), (2, 2)]
```

**4. Предшественник через `bisect_left` в `account`.** `_get_closest_parent_account` (`account_account.py`, строки 623–646) подставляет тип или теги счёта от «ближайшего родителя по коду»:

```py
        for account in accounts_to_process:
            codes_list = list(accounts_with_codes.keys())
            closest_index = bisect_left(codes_list, account.code) - 1
            account[field_name] = accounts_with_codes[codes_list[closest_index]] if closest_index != -1 else default_value
```

`bisect_left` даёт позицию, куда встал бы код, а минус один — ближайший код **строго меньше** него. Словарь собран из `search_read(..., order='code')`, поэтому ключи идут по возрастанию. Мой прогон на игрушечных кодах:

```txt
code 0999: bisect_left-1 = -1 -> default
code 1000: bisect_left-1 = -1 -> default
code 4050: bisect_left-1 =  1 -> income
code 4100: bisect_left-1 =  1 -> income
code 9999: bisect_left-1 =  3 -> expense
```

Заметь две вещи. Код `1000`, который сам есть в списке, получает не себя, а предшественника: `bisect_left` ставит его перед равным элементом. И `codes_list` пересоздаётся на каждой итерации цикла, хотя не меняется: мелочь, но на тысячах счетов это лишние копии.

**5. `insort` по приоритету в `sale_edi_ubl`.** `_get_product_domain_search_order` вставляет домены вариантов с приоритетами 12 и 14 в список, где базовые приоритеты 5, 10 и 15:

```py
            bisect.insort(domains, (12, Domain('default_code', '=', variant_default_code)))
```

Здесь `key` нет: кортежи сравниваются по первому элементу. Вызывающих этот метод в community-коде 19.0 я не нашёл, так что это скорее иллюстрация приёма «вставить в упорядоченный список приоритетов».

**Чего в Odoo нет.** `heapq` в планировщике `ir.cron` не используется: готовые задачи выбираются SQL-запросом `ORDER BY failure_count, priority, id` (`odoo/addons/base/models/ir_cron.py`, строка 303), а конкретная задача захватывается через `FOR NO KEY UPDATE SKIP LOCKED` (строка 365). Это правильное решение: очередь лежит в базе, её делят несколько процессов-воркеров, и она должна переживать перезапуск. Куча в памяти процесса такого не умеет.

**Top-K: Python или PostgreSQL?** Если строки уже оказались в Python (например, результат `search_read` или агрегации), `nlargest` действительно дешевле полной сортировки:

```txt
1M rows already in Python: sorted[:10] 503.9 ms | nlargest(10) 27.5 ms
```

Но если данные лежат в таблице, тащить миллион строк в Python ради десяти — значит платить за передачу и память всех строк. `ORDER BY ... LIMIT k` позволяет базе отдать только k строк, а при подходящем индексе — прочитать только нужную часть индекса. Поэтому правило такое: top-K в SQL, если данные в базе; `heapq.nlargest` или куча размера k, если данные уже в памяти или приходят потоком (лог, генератор, внешний API).

## 9. Как выбирать

| Задача | Инструмент | Почему |
| --- | --- | --- |
| Следующий по приоритету, элементы приходят и уходят | `heapq`, push/pop O(log n) | минимум всегда в `heap[0]` |
| Построить кучу из готового списка | `heapify` | O(n), быстрее n вызовов `heappush` |
| Top-K, k намного меньше n, или поток | `nlargest`/`nsmallest`, куча размера k | память O(k) |
| Top-K, k близко к n | `sorted(...)[:k]` | замер: при k = 100 000 из 1 млн быстрее |
| Один минимум или максимум | `min`/`max` | один проход, без кучи |
| Отмена или смена приоритета | ленивое удаление и `(priority, count, item)` | decrease-key нет |
| Слияние отсортированных потоков | `heapq.merge` | ленивое, память по числу источников |
| Диапазон, порог, окно по времени | `bisect_left`/`bisect_right` | O(log n) |
| Много вставок в отсортированную структуру | `SortedList` или `sort` один раз | `insort` вставляет за O(n) |
| Очередь между потоками | `queue.PriorityQueue` | мьютекс и ожидание |
| Очередь в БД между процессами | таблица, `ORDER BY`, `SKIP LOCKED` | как `ir.cron` |

## 10. Практическое задание (40–60 минут)

Реализуй **планировщик задач с приоритетами и отменой** на `heapq` с ленивым удалением, без сторонних библиотек.

Класс `Scheduler`:

1. `schedule(task_id, run_at, priority=0)` — добавить задачу. Если задача с таким `task_id` уже есть, это **перенос**: старая запись считается отменённой, новая добавляется.
2. `cancel(task_id)` — отменить задачу; вернуть `True`, если она была живой, иначе `False`. Отмена не должна искать запись перебором кучи.
3. `pop_due(now)` — снять и вернуть все живые задачи с `run_at <= now` в порядке `(run_at, priority, порядок добавления)`.
4. `peek_time()` — `run_at` ближайшей живой задачи или `None`.
5. `len(scheduler)` — число **живых** задач, а не длина кучи.
6. `compact()` — выбросить отменённые записи из кучи и вернуть их количество.
7. `task_id` может быть любым хешируемым объектом, в том числе без поддержки `<`.

Напиши 6–7 тестов: порядок по времени и приоритету, стабильность, задача ещё не наступила, отмена, перенос, несравнимые id с проверкой, что мусор остаётся в куче до `pop_due`, `compact`.

## 11. Вопросы для самопроверки

1. Почему `_siftup` в CPython сначала спускается до листа, а потом поднимает элемент, вместо того чтобы остановиться, когда элемент уже на месте? Что кладётся в корень при `heappop` и почему это важно? Почему `heapify` работает за O(n), а n вызовов `heappush` — за O(n log n)? Чем `heappushpop(h, x)` отличается от `heapreplace(h, x)`, если `x` меньше `h[0]`?
2. В `heapq` нет decrease-key. Как реализовать отмену задачи и смену её приоритета в приоритетной очереди? Зачем нужен счётчик в `(priority, count, task)` и почему запись в рецепте документации — список, а не кортеж? Что лежит в `heapq.nlargest` внутри кучи и почему для top-1 лучше `max`, а для k, близкого к n, — `sorted`?
3. Что вернут `bisect_left` и `bisect_right` для `a = [1, 3, 3, 3, 5]` и `x = 3`? Почему поиск — O(log n), а `insort` — O(n)? Как работает `key` в `bisect_left(rows, x, key=f)` и в `insort(rows, x, key=f)`, и чем они отличаются? Как в `addons/bus/websocket.py` используется `bisect.insort(..., key=lambda x: x[0])` и почему история уведомлений обрезается только с начала?

## Шпаргалка

| Что | Как запомнить |
| --- | --- |
| Куча | `list`; дети `2k+1`, `2k+2`; `heap[0]` — минимум; список не отсортирован |
| `_siftup` | до листа по меньшим детям, потом `_siftdown` вверх: меньше сравнений (Кнут, т. 3) |
| `heapify` | снизу вверх, O(n); в C при n > 2500 — cache-friendly обход |
| `heappushpop` | push, потом pop; результат не больше `x` |
| `heapreplace` | pop, потом push; результат может быть больше `x`; для top-K после проверки |
| Очередь с приоритетами | `(priority, count, item)`; ленивое удаление через пометку записи |
| max-heap | `*_max` публичны с 3.14; иначе отрицательные ключи |
| `nlargest` | min-куча размера k; k = 1 → `max`; k близко к n → `sorted` |
| `bisect_left/right` | точка вставки до / после равных; только `<` |
| `key` | в `bisect` применяется к элементам, `x` уже ключ; в `insort` применяется и к `x` |
| `insort` | поиск O(log n), вставка O(n); `bisect` не потокобезопасен |
| Odoo 19 | A\* в `stock_quant.py`, `insort` и `PriorityQueue` в `bus/websocket.py`, `bisect_left` в `account_account.py` |

## Источники

- Python docs — `heapq`: [https://docs.python.org/3.14/library/heapq.html](https://docs.python.org/3.14/library/heapq.html) (в том числе «Priority Queue Implementation Notes» и «Other Applications»)
- Python docs — `bisect`: [https://docs.python.org/3.14/library/bisect.html](https://docs.python.org/3.14/library/bisect.html) (параметр `key` с 3.10, «Performance Notes», потокобезопасность)
- Python docs — `queue.PriorityQueue`: [https://docs.python.org/3.14/library/queue.html](https://docs.python.org/3.14/library/queue.html); `asyncio.PriorityQueue`: [https://docs.python.org/3.14/library/asyncio-queue.html](https://docs.python.org/3.14/library/asyncio-queue.html)
- Python docs — What's New in Python 3.14: [https://docs.python.org/3.14/whatsnew/3.14.html](https://docs.python.org/3.14/whatsnew/3.14.html)
- CPython 3.14, `Lib/heapq.py` (комментарий про `_siftup` и Кнута, `nlargest`): [https://github.com/python/cpython/blob/3.14/Lib/heapq.py](https://github.com/python/cpython/blob/3.14/Lib/heapq.py)
- CPython 3.14, `Modules/_heapqmodule.c` (`siftdown`, `siftup`, `cache_friendly_heapify`, `@critical_section`): [https://github.com/python/cpython/blob/3.14/Modules/\_heapqmodule.c](https://github.com/python/cpython/blob/3.14/Modules/_heapqmodule.c)
- CPython 3.14, `Lib/bisect.py` и `Modules/_bisectmodule.c`: [https://github.com/python/cpython/blob/3.14/Lib/bisect.py](https://github.com/python/cpython/blob/3.14/Lib/bisect.py)
- D. Knuth, *The Art of Computer Programming*, vol. 3: *Sorting and Searching* (Addison-Wesley), heapsort и просеивание
- sortedcontainers, `SortedList`: [https://grantjenks.com/docs/sortedcontainers/](https://grantjenks.com/docs/sortedcontainers/)
- Odoo 19.0 (`c647cc92`): `addons/stock/models/stock_quant.py`, `addons/bus/websocket.py`, `addons/account/models/account_account.py`, `addons/sale_edi_ubl/models/product_product.py`, `odoo/addons/base/models/ir_cron.py`: [https://github.com/odoo/odoo/tree/19.0](https://github.com/odoo/odoo/tree/19.0)
