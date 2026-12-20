---
title: collections — defaultdict, Counter, deque, OrderedDict, ChainMap
slug: collections-defaultdict-counter-deque
direction: backend
module: stdlib-senior
order: 380
level: advanced
kind: lesson
est_minutes: 25
summary: 'Контейнеры модуля collections изнутри: defaultdict и __missing__, Counter, deque, OrderedDict против dict, ChainMap и где они встречаются в Odoo.'
outcomes:
- 'Карта: кто из пяти на чём построен'
- 'defaultdict: __missing__ вызывает не defaultdict, а сам dict'
- 'deque: двусвязный список блоков по 64 слота'
- 'ChainMap: список словарей, поиск по цепочке, запись в первый'
prerequisites: []
tags:
- python
- stdlib
- collections
applies_to:
- python-3.13
- odoo-19
sources:
- title: https://docs.python.org/3/library/collections.html
  url: https://docs.python.org/3/library/collections.html
- title: https://docs.python.org/3/library/stdtypes.html#dict
  url: https://docs.python.org/3/library/stdtypes.html#dict
- title: https://github.com/python/cpython/blob/3.14/Modules/_collectionsmodule.c
  url: https://github.com/python/cpython/blob/3.14/Modules/_collectionsmodule.c
- title: https://github.com/python/cpython/blob/3.14/Objects/odictobject.c
  url: https://github.com/python/cpython/blob/3.14/Objects/odictobject.c
- title: https://github.com/python/cpython/blob/3.14/Objects/dictobject.c
  url: https://github.com/python/cpython/blob/3.14/Objects/dictobject.c
- title: https://github.com/python/cpython/blob/3.14/Lib/collections/__init__.py
  url: https://github.com/python/cpython/blob/3.14/Lib/collections/__init__.py
- title: https://peps.python.org/pep-0372/
  url: https://peps.python.org/pep-0372/
- title: https://github.com/odoo/odoo/tree/19.0/odoo
  url: https://github.com/odoo/odoo/tree/19.0/odoo
status: published
updated: 2026-12-20
lang: ru
---

Модуль 1.6 · стандартная библиотека для senior, урок 1 из 7: пять контейнеров из `collections` не как «удобные обёртки», а как конкретные структуры в CPython: `defaultdict` и вызов `__missing__` из `dict_subscript`, `deque` как двусвязный список блоков по 64 слота, `Counter` — чистый Python поверх C-функции `_count_elements`, `OrderedDict` с собственным массивом `od_fast_nodes`, `ChainMap` как список словарей с записью только в `maps[0]`; цифры из реальных замеров; где всё это живёт в Odoo 19 (`orm/fields.py`, `orm/registry.py`, `tools/config.py`, `tools/lru.py`, `tools/misc.py`, `service/server.py`) · \~25 минут

Модуль 1.5 («Типизация») закончился [уроком #37](/directions/backend/lessons/gradual-typing-legacy-project/), и здесь начинается модуль 1.6 — «Стандартная библиотека для senior». Начинаем с `collections`, потому что на собеседовании на senior про него спрашивают не «что делает `Counter`», а «почему `d.get(k)` на `defaultdict` не создаёт ключ», «почему `list.pop(0)` — это O(n), а `deque.popleft()` — нет, и где в `deque` O(n)», «чем `OrderedDict` отличается от `dict`, если `dict` давно упорядочен». Ответы на все три лежат в исходниках CPython, и сегодня мы туда заглянем.

Окружение: CPython **3.14.10** (venv урока), исходники ветки `3.14` на GitHub (`Modules/_collectionsmodule.c`, `Objects/odictobject.c`, `Objects/dictobject.c`, `Lib/collections/__init__.py`). Odoo — ветка 19.0, коммит `c647cc9`. Все цифры и весь вывод ниже — из реальных прогонов на этой машине (разовые замеры `timeit`, порядок величин важнее третьего знака). Устройство самого `dict` (компактная таблица, over-allocation) мы разбирали в [Урок #17: устройство dict и list — компактный словарь и over-allocation](/directions/backend/lessons/dict-list-internals/), GIL — в [Урок #20: GIL — что он защищает и чего нет, free-threaded сборка](/directions/backend/lessons/gil-free-threaded-build/), протоколы контейнеров — в [Урок #6: свой контейнер и протоколы collections.abc](/directions/backend/lessons/custom-container-collections-abc/); сегодня на них опираемся и не повторяем.

## 1. Карта: кто из пяти на чём построен

| Класс | Где реализован | Родитель | Что добавляет |
| --- | --- | --- | --- |
| `defaultdict` | C, `_collectionsmodule.c` | `dict` | `default_factory` и `__missing__` |
| `deque` | C, `_collectionsmodule.c` | `object` (не `dict`, не `list`) | двусвязный список блоков, O(1) по краям |
| `Counter` | Python, `Lib/collections/__init__.py` (+ C-хелпер `_count_elements`) | `dict` | `__missing__` → 0, мультимножество, `most_common` |
| `OrderedDict` | C, `odictobject.c` (чисто-Python версия в `Lib/` остаётся как запасная) | `dict` | свой связный список ключей, `move_to_end`, `popitem(last=)`, порядко-зависимое `==` |
| `ChainMap` | Python, `Lib/collections/__init__.py` | `MutableMapping` | список `maps`, поиск по цепочке, запись в первый |

Проверка из интерпретатора: `defaultdict.__mro__` → `(defaultdict, dict, object)`, у `Counter` и `OrderedDict` — то же самое. Три из пяти — подклассы `dict`, и это важно: все они наследуют C-реализацию `dict` и работают поверх неё. `deque` и `ChainMap` — не словари.

## 2. defaultdict: `__missing__` вызывает не `defaultdict`, а сам `dict`

Начнём с мифа: «`defaultdict` перехватывает обращение к отсутствующему ключу». На самом деле весь механизм — это **хук в базовом `dict`**. Вот кусок `dict_subscript` из `Objects/dictobject.c` (3.14):

```c
if (!PyDict_CheckExact(mp)) {
    /* Look up __missing__ method if we're a subclass. */
    PyObject *missing, *res;
    missing = _PyObject_LookupSpecial(
            (PyObject *)mp, &_Py_ID(__missing__));
    if (missing != NULL) {
        res = PyObject_CallOneArg(missing, key);
        ...
```

Читай так: `d[key]` — это `mp_subscript` = `dict_subscript`. Если ключа нет **и** тип не точно `dict`, ищется специальный метод `__missing__` на типе (как все dunder-методы: на типе, не на экземпляре — см. [Урок #6: свой контейнер и протоколы collections.abc](/directions/backend/lessons/custom-container-collections-abc/) и #4). Поэтому:

- хук работает **только для `d[key]`**; `d.get(key)`, `key in d`, `d.setdefault`, `d.pop` его не вызывают — они вызывают другие C-функции;
- хук есть у **любого** подкласса `dict`, не только у `defaultdict` — достаточно определить метод `__missing__`.

Эксперимент (3.14.10):

```py
from collections import defaultdict
d = defaultdict(list)
print(d.get('a'), 'a' in d, len(d))     # None False 0
d['a']; print(dict(d))                  # {'a': []}

class D(dict):
    def __missing__(self, k): return f"miss:{k}"
x = D(); print(x['q'], x.get('q'), 'q' in x, len(x))
```

```txt
None False 0
after d[a]: {'a': []}
miss:q None False 0
```

`defaultdict.__missing__` — это C-функция `defdict_missing` в `_collectionsmodule.c`. Её логика в псевдокоде из docstring самого CPython:

```txt
__missing__(key):
  if self.default_factory is None: raise KeyError((key,))
  self[key] = value = self.default_factory()
  return value
```

В 3.14 вставка сделана через `PyDict_SetDefaultRef` — вызвали фабрику, положили значение, если ключа всё ещё нет, и вернули то, что в итоге лежит в словаре. `default_factory` вызывается **без аргументов** (поэтому `defaultdict(lambda: ...)`, а не `defaultdict(f)` с ключом: если нужна фабрика от ключа — пиши свой подкласс с `__missing__`). Если `default_factory=None`, `defaultdict` ведёт себя как `dict`: `d2['x']` → `KeyError('x')`.

**Три ловушки, которые спрашивают:**

1. **Чтение создаёт ключ.** `if d['k']: ...` вставит `'k'` со значением `[]`; проверка наличия — только через `in` / `get`. После `if d['k']: pass` результат `'k' in d` — `True` (проверено).
2. **Вложенность**: `tree = lambda: defaultdict(tree)` — автооживляемое дерево: `t['a']['b']['c'] = 1` работает (проверено). Цена — любая опечатка в ключе молча создаёт ветку.
3. **Печать и сериализация**: `repr` содержит фабрику (`defaultdict(<class 'list'>, {})`); `|` и `copy.copy` сохраняют тип `defaultdict`.

**Против `setdefault` и `if k not in d`** (1000 вставок в 10 корзин, 2000 повторов, лучший из 5):

| Способ | Время |
| --- | --- |
| `d.setdefault(k, []).append(i)` | 0,108 с |
| `if k not in d: d[k] = []`, затем `append` | 0,097 с |
| `defaultdict(list)`, затем `d[k].append(i)` | 0,081 с |

Выигрыш `defaultdict` не в магии, а в том, что `setdefault` **каждый раз** создаёт новый пустой список, даже когда ключ есть, а `defaultdict` зовёт фабрику только при промахе. Память: пустой `dict` — 64 байта, `defaultdict` — 72 (лишний указатель на фабрику), `Counter` — 80, `OrderedDict` — 128 (`sys.getsizeof`).

## 3. deque: двусвязный список блоков по 64 слота

`deque` — не `list` с хитростью и не классический двусвязный список «один элемент на узел». Из комментария в `_collectionsmodule.c`:

```c
#define BLOCKLEN 64
#define CENTER ((BLOCKLEN - 1) / 2)
#define MAXFREEBLOCKS 16

typedef struct BLOCK {
    struct BLOCK *leftlink;
    PyObject *data[BLOCKLEN];
    struct BLOCK *rightlink;
} block;
```

Автор (Raymond Hettinger) объясняет в комментарии: классический список с узлом на элемент даёт 200% накладных расходов (два указателя на один элемент) и `malloc` на каждый `append`. Блоки по 64 указателя делят эту цену на 64, дают локальность кэша и **никогда не вызывают `realloc`**, то есть `append`/`pop` не двигают чужие данные. Для `deque` хранятся: `leftblock`, `rightblock`, `leftindex`, `rightindex` (оба включительные), `maxlen` и `state` (счётчик мутаций для итераторов). Пустой `deque` стартует с индексов `CENTER + 1 = 32` и `CENTER = 31`: первый блок наполовину «доступен» в обе стороны, поэтому `append` и `appendleft` на свежем деке одинаково дёшевы.

```txt
leftblock                                           rightblock
┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│ [ . . . x x x│ ←→ │ x x x ... x x│ ←→ │x x x . . . . ]│
└──────────────┘    └──────────────┘    └──────────────┘
      ↑ leftindex                              ↑ rightindex
```

Мы это измеряем через `sys.getsizeof` (его формула в C: `blocks * sizeof(block)` плюс размер структуры; `sizeof(block)` = (64 + 2) · 8 = 528 байт). Пустой дек — **760** байт (232 структура + один блок 528). Растим `append`ом:

| Элементов | `getsizeof` | Блоков |
| --- | --- | --- |
| 31–32 | 760 | 1 |
| 33–96 | 1288 | 2 |
| 97 | 1816 | 3 |

Первый блок вмещает 32 элемента (старт с центра), каждый следующий — 64. `appendleft` даёт **те же** числа. Для сравнения, при 1000 элементов: `deque` — 8680 байт, `list` — 8056; при 10000: 83128 против 80056. Память одного порядка, но у `list` она одним куском, а у `deque` — россыпью блоков.

**Асимптотика, которую надо знать наизусть и понимать откуда она:**

- `append`, `appendleft`, `pop`, `popleft` — O(1): меняется индекс внутри крайнего блока; когда блок кончился или опустел, он присоединяется/освобождается (до `MAXFREEBLOCKS = 16` блоков кэшируются во «free list», чтобы не дёргать аллокатор — мы видели такой же приём в [Урок #16: аллокатор pymalloc — арены, пулы и почему процесс не отдаёт память ОС](/directions/backend/lessons/pymalloc-arenas-pools/)). Когда дек опустел, индексы пересчитываются на центр, а блок не освобождается.
- `d[i]` — O(n) в худшем случае: `deque_item` для `i == 0` и `i == len-1` берёт сразу первый/последний блок, иначе считает номер блока и идёт к нему по `rightlink` от левого конца (если `i` в левой половине) или по `leftlink` от правого — то есть до n/128 переходов по блокам. Края быстрые, середина самая медленная. Это не O(1) как у `list`.
- `rotate(n)` — O(min(n, len − n)) перекладываний указателей.

Замеры (1 000 000 элементов, 2000 вызовов; в цифры входит накладные расходы `lambda`, около 20 нс):

```txt
index left : deque 29 нс    list 22 нс
index mid  : deque 15 000 нс list 23 нс
index right: deque 31 нс    list 23 нс
```

Середина деки на миллионе элементов — **в \~650 раз медленнее** списка. Вывод: дек нужен для очередей и окон, а не для произвольного доступа.

Теперь то, ради чего он существует. Очередь на 100 000 элементов, вычитываем 20 000 с головы:

```txt
list.pop(0)      : 0,2795 с
deque.popleft()  : 0,0005 с    (≈ в 540 раз быстрее)
```

и BFS-подобный «выкачай очередь» на 50 000 элементов: `list.pop(0)` — 0,196 с, `deque.popleft()` — 0,0027 с. `list.pop(0)` — это `memmove` всех оставшихся указателей (O(n)); у `deque` просто `leftindex++`.

**`maxlen`** превращает дек в кольцевой буфер: при переполнении элемент с противоположного конца выбрасывается *в том же вызове*:

```py
dm = deque(maxlen=3)
for i in range(6): dm.append(i)
print(dm)            # deque([3, 4, 5], maxlen=3)
dm.appendleft(99)
print(dm)            # deque([99, 3, 4], maxlen=3)   <- справа вытолкнуло 5
r = deque(range(6)); r.rotate(2); print(r)   # deque([4, 5, 0, 1, 2, 3])
```

Крайний случай `maxlen=0`: `deque(range(5), maxlen=0)` — всегда пуст, но **итерирует всё**. Это идиома «потребить итератор целиком в C без накопления», и в Odoo она встречается буквально (см. раздел 9).

**Мутация во время итерации** ловится счётчиком `state`: `for x in q: q.append(x)` → `RuntimeError: deque mutated during iteration`.

**Потокобезопасность.** Документация говорит: `append`, `appendleft`, `pop`, `popleft`, `extend` — атомарны. Механика: это отдельные C-функции, которые целиком выполняются, пока поток держит GIL (см. [Урок #20: GIL — что он защищает и чего нет, free-threaded сборка](/directions/backend/lessons/gil-free-threaded-build/)), и внутри них нет вызовов в Python-код, который мог бы отдать GIL. В free-threaded сборке (3.13t/3.14t) тот же результат достигается критическими секциями: в исходнике `_collectionsmodule.c` методы обёрнуты в `Py_BEGIN_CRITICAL_SECTION(deque)`. Проверка: два потока по 200 000 `append` и один потребитель, спрашивающий `popleft` в цикле с перехватом `IndexError` — вычитано ровно 400 000, осталось 0.

Но **составные операции не атомарны**: `if q: q.popleft()` — это две операции, между ними другой поток успеет забрать последний элемент, и вы получите `IndexError`. Правильно — `try: q.popleft() except IndexError`. Для блокирующего ожидания есть `queue.Queue` (он как раз построен на `deque` + `Condition`).

## 4. Counter: словарь, который «знает», что отсутствующий ключ — это 0

`Counter` — **чистый Python**: класс `Counter(dict)` в `Lib/collections/__init__.py`. Его «магия» — один метод:

```py
def __missing__(self, key):
    'The count of elements not in the Counter is zero.'
    return 0
```

Это тот же хук из раздела 2, но, в отличие от `defaultdict`, **возвращает 0 и не вставляет ключ**: после `c['zzz']` ключа в счётчике нет, `len` не вырос, `'zzz' in c` — `False` (проверено). Потому `Counter.fromkeys` намеренно бросает `NotImplementedError` (семантика неоднозначна).

**Скорость подсчёта.** В `__init__.py` лежит и чисто-Python `_count_elements`:

```py
def _count_elements(mapping, iterable):
    mapping_get = mapping.get
    for elem in iterable:
        mapping[elem] = mapping_get(elem, 0) + 1

try:
    from _collections import _count_elements   # C-версия
except ImportError:
    pass
```

C-версия из `_collectionsmodule.c` имеет быстрый путь: если у `mapping` методы `get` и `__setitem__` — именно `dict.get`/`dict.__setitem__` (проверяется сравнением указателей) и это `dict`-подкласс, то она считает прямо через `dict`-API без создания bound-методов. Если вы переопределите `__setitem__` в подклассе `Counter`, быстрый путь выключится. Замер (200 000 элементов, 1000 разных):

```txt
Counter(data)         : 6,8 мс
цикл d[x] = d.get(x, 0) + 1 : 10,4 мс
```

`Counter.update` — не `dict.update`: он **складывает** (`update({'a': 10})` к `a: 2` даёт `a: 12`), но если счётчик пуст и приходит маппинг, берётся быстрый путь `super().update(...)` — это просто копия.

**Арифметика — мультимножество, и она молча выбрасывает не-положительное:**

```py
a = Counter(a=3, b=1, c=0); b = Counter(a=1, b=2, d=-1)
print(a + b)   # Counter({'a': 4, 'b': 3})
print(a - b)   # Counter({'a': 2, 'd': 1})   <- d: 0 - (-1) = 1
print(a | b)   # Counter({'a': 3, 'b': 2})   max
print(a & b)   # Counter({'a': 1, 'b': 1})   min
print(+a, -b)  # Counter({'a': 3, 'b': 1}) Counter({'d': 1})
```

Операторы `+ - | &` и унарные `+`/`-` оставляют **только положительные** счётчики (внутри `_keep_positive`). А вот методы `update` и `subtract` нули и отрицательные **сохраняют**: `s = Counter(a=3, b=1); s.subtract(Counter(a=5))` → `Counter({'b': 1, 'a': -2})`, и только `+s` вернёт `{'b': 1}`. Ловушка: `c['y'] += 1` на `x=-2` даёт `total()` равный −1: `total()` (3.10+) — просто `sum(self.values())`. Сравнения (3.10+) трактуют отсутствующий ключ как 0: `Counter(a=1, b=0) == Counter(a=1)` → `True`, `Counter(a=1) <= Counter(a=1, b=2)` → `True`.

**`most_common`.** Из исходника:

```py
def most_common(self, n=None):
    if n is None:
        return sorted(self.items(), key=_itemgetter(1), reverse=True)
    import heapq
    return heapq.nlargest(n, self.items(), key=_itemgetter(1))
```

То есть без `n` — полная сортировка O(k log k), с `n` — куча O(k log n) (подробно про `heapq` — в следующем уроке, #39). Замер: 1000 разных ключей — `most_common(10)` 48 мкс против `most_common()` 93 мкс; 393 388 разных ключей — 14,0 мс против 32,2 мс. Для топ-10 на больших данных — всегда с `n`. `elements()` — `chain.from_iterable(starmap(repeat, items))`, ленивый, игнорирует счётчики ≤ 0.

## 5. OrderedDict: зачем он нужен, если `dict` упорядочен с 3.7

Сначала про упорядоченность: порядок вставки у `dict` — деталь реализации CPython 3.6 и **гарантия языка с 3.7**. Первое, что все забывают: **эту гарантию не сопровождают «порядко-зависимые» операции**. Что остаётся у `OrderedDict` (проверено на 3.14.10):

```py
o1 = OrderedDict(a=1, b=2); o2 = OrderedDict(b=2, a=1)
print(o1 == o2)                         # False  (порядок учитывается)
print(dict(o1) == dict(o2))             # True
print(o1 == dict(o2))                   # True   (с обычным dict — без порядка!)
o = OrderedDict.fromkeys('abcd')
o.move_to_end('a');              print(list(o))   # ['b', 'c', 'd', 'a']
o.move_to_end('d', last=False);  print(list(o))   # ['d', 'b', 'c', 'a']
print(o.popitem(last=False), o.popitem())          # ('d', None) ('a', None)
```

1. **`==` между двумя `OrderedDict` чувствителен к порядку, а с обычным `dict` — нет.** Из docstring `__eq__`: «Comparison to another OD is order-sensitive while comparison to a regular mapping is order-insensitive». Следствие: отношение не транзитивно (`od1 == d`, `d == od2`, но `od1 != od2`).
2. **`move_to_end(key, last=True)`** — O(1) переставить ключ в любой конец.
3. **`popitem(last=False)`** — O(1) забрать с головы.
4. Реверс `reversed(od)` есть и у `dict` с 3.8, но `move_to_end` и `popitem(last=False)` — только у `OrderedDict`.

**Как это устроено внутри.** В `Objects/odictobject.c` описано, почему возможность O(1) для `move_to_end` не бесплатна. Порядок хранится в **двусвязном списке узлов**, где узел — указатель на ключ. Чтобы `del od[k]` и `move_to_end(k)` были O(1), надо быстро найти узел по ключу. Рассматривали четыре варианта (второй `dict` из ключа в узел, как в чисто-Python версии; зеркальная хэш-таблица; split-dict; пары `(значение, узел)`) и выбрали **№2**: массив `od_fast_nodes`, **зеркалящий таблицу самого `dict`** (структура `PyODictObject`: `od_first`, `od_last`, `od_fast_nodes`, `od_fast_nodes_size`, `od_resize_sentinel`). Индекс узла в массиве находится арифметикой указателей по позиции записи в `dk_entries`; при ресайзе базового `dict` массив перестраивается лениво — только перед следующим поиском узла (проверка `od_resize_sentinel`). Цена: память и время. Пустой `OrderedDict` — 128 байт против 64; 1000 int-ключей — **85 400** байт против **36 952** у `dict` (в 2,3 раза).

**Зачем он ещё нужен, если порядок есть у `dict`.** Тот самый `popitem(last=False)`. У `dict` «забрать самый старый» — это `d.pop(next(iter(d)))`, и тут ловушка: удалённые записи `dict` оставляют «дырки» (dummy) в начале массива записей, и каждый следующий `next(iter(d))` пропускает все предыдущие дыры → квадрат. Замер на реальных прогонах (выкидываем с головы все n ключей):

```txt
n = 2000  : dict pop(next(iter(d)))  0,0014 с   OrderedDict.popitem(last=False) 0,0002 с
n = 20000 : dict pop(next(iter(d)))  0,0747 с   OrderedDict.popitem(last=False) 0,0017 с
```

Рост ×10 по n дал у `dict` ×53 (≈ O(n²)), у `OrderedDict` ×8,5 (≈ линейно). Для `move_to_end` против `d[k] = d.pop(k)` (334 перестановки по 2000 повторов): 0,0235 с против 0,0352 с. Вывод: **LRU, FIFO-вытеснение и любые «окна по порядку вставки» — это `OrderedDict`, а не `dict`**; простой «упорядоченный словарь» — `dict`.

## 6. ChainMap: список словарей, поиск по цепочке, запись в первый

`ChainMap` — не копия и не слияние: объект хранит публичный список `maps` и ничего больше. Из `Lib/collections/__init__.py`:

```py
def __getitem__(self, key):
    for mapping in self.maps:
        try:
            return mapping[key]       # can't use 'key in mapping' with defaultdict
        except KeyError:
            pass
    return self.__missing__(key)

def __setitem__(self, key, value):
    self.maps[0][key] = value

def new_child(self, m=None, **kwargs):      # like Django's Context.push()
    ...
    return self.__class__(m, *self.maps)

@property
def parents(self):                          # like Django's Context.pop()
    return self.__class__(*self.maps[1:])
```

```py
base = {'a': 1, 'b': 2}; over = {'b': 20, 'c': 30}
cm = ChainMap(over, base)
print(cm['b'], cm['a'], dict(cm), len(cm), list(cm))
# 20 1 {'a': 1, 'b': 20, 'c': 30} 3 ['a', 'b', 'c']
cm['z'] = 1; print(over, base)       # {'b': 20, 'c': 30, 'z': 1} {'a': 1, 'b': 2}
del cm['a']   # KeyError: "Key not found in the first mapping: 'a'"
base['a'] = 100; print(cm['a'])      # 100  — это живой вид, не снимок
ch = cm.new_child({'x': 0}); print(ch.maps)   # [{'x': 0}, over, base]
```

Что здесь надо понять:

- **Запись, `del`, `pop`, `popitem` — только в `maps[0]`.** Нельзя удалить ключ из нижнего словаря через цепочку (`KeyError: Key not found in the first mapping`). Это сознательно: верхний слой — «локальная область», нижние — read-only для потребителя.
- **Живое представление**: изменения нижних словарей видны сразу (`base['a'] = 100` → `cm['a'] == 100`). `maps` — обычный список, его можно менять (`cm.maps.append({...})`).
- **`new_child()` / `parents`** дают стек областей видимости (как `Context.push/pop` в Django-шаблонах): `new_child` не копирует нижние словари, только создаёт ссылку на них.
- **`list(cm)` и `len(cm)`** строятся каждый раз (объединение ключей), то есть O(суммы размеров), а не O(1). Порядок итерации — по первому появлению в **обратном** порядке слоёв: `['a', 'b', 'c']` в примере выше, хотя `maps[0]` содержит `b`, `c`.
- **Ловушка с `defaultdict` внутри цепочки**: комментарий в исходнике «can't use 'key in mapping' with defaultdict» — именно об этом. `ChainMap(defaultdict(int), {'k': 5})['k']` вернёт **0**, а не 5: `defaultdict` отвечает первым (`mapping[key]` вызывает `__missing__` и создаёт ключ), и до второго словаря дело не доходит. Если `defaultdict` стоит последним — `cm3['zz']` вернёт 0 и **вставит `'zz'` в него**.
- **Цена поиска**: каждый промах слоя — это пойманный `KeyError`. Замер: ключ во втором слое — \~170 нс на `cm['a']`, на 10 слоях (ключ в последнем) — \~850 нс, у голого `dict` — \~25 нс (везде включены \~20 нс на `lambda` замера). Глубокие цепочки на горячем пути не нужны.

Типичное применение — конфиг с приоритетами: `ChainMap(cli_args, os.environ, file_config, defaults)`. Мы увидим ровно это в Odoo.

## 7. Как выбирать: шпаргалка по задачам

| Задача | Берём | Почему |
| --- | --- | --- |
| Группировка `key → [items]`, счётчик «по умолчанию 0» через `+=` | `defaultdict(list)` / `defaultdict(int)` | `__missing__` вызывается на `d[k]`; нет `setdefault` с лишней аллокацией |
| Сколько раз встречается каждый элемент, топ-N | `Counter` с `most_common(n)` | C-хелпер `_count_elements`, куча для топ-N |
| Очередь FIFO / BFS / скользящее окно / «последние N» | `deque` (`maxlen=N`) | O(1) на обоих концах |
| Очередь между потоками | `queue.Queue` (внутри `deque`) | блокировки и `task_done` |
| LRU, FIFO-кэш, «самый старый ключ» | `OrderedDict` (`move_to_end`, `popitem(last=False)`) | O(1) по порядку; `dict.pop(next(iter(d)))` деградирует |
| Просто упорядоченный словарь | `dict` | порядок с 3.7 |
| Слои настроек, области видимости | `ChainMap` | запись в верхний слой, живой вид нижних |
| Произвольный доступ по индексу | `list` | у `deque` середина O(n) |

## 8. Мост к Odoo 19 (всё из `grep` по `/workspace/odoo19git`)

Ниже — реальные места в `odoo/` (вне `odoo/addons`), номера строк — на коммите `c647cc9`. Для масштаба: слово `defaultdict` встречается 89 раз в 20 файлах, `deque` — 12 раз в 6 файлах, `ChainMap` — 2 раза, `Counter` — 1, `OrderedDict` — 1 (включая `import`; `OrderedDict` в ядре Odoo 19.0 почти не осталось: порядок обеспечивают обычный `dict` и `OrderedSet`).

**`defaultdict` — кэш транзакции и регистр полей** (`odoo/orm/environments.py`, класс `Transaction`):

```py
self.field_data = defaultdict["Field", typing.Any](dict)
self.field_dirty = defaultdict["Field", OrderedSet["IdType"]](OrderedSet)
self.field_data_patches = defaultdict["Field", defaultdict["IdType", list["IdType"]]](lambda: defaultdict(list))
self.tocompute = defaultdict["Field", OrderedSet["IdType"]](OrderedSet)
```

Строки 571–582. Это ровно разделы 2 и «вложенная лямбда» из раздела 2: `field_data[field]` создаёт словарь `{record_id: value}` при первом обращении, `field_dirty[field]` — `OrderedSet` грязных id. Рядом, на строке 521, `fnames_to_flush = defaultdict[str, OrderedSet[str]](OrderedSet)`. Также `odoo/tools/cache.py:57` — `_COUNTERS: defaultdict[tuple[str, Callable], ormcache_counter] = defaultdict(ormcache_counter)` (счётчики попаданий `ormcache` — фабрика это класс), `odoo/orm/models.py:568` (`methods = defaultdict(list)` для onchange-методов), `models.py:210` (`_module_to_models__: defaultdict[str, list[MetaModel]]`).

**`ChainMap` — «дешёвое слияние» кэшей полей** (`odoo/orm/fields.py:1569`):

```py
def _get_all_cache_ids(self, env):
    cache = env.transaction.field_data[self]
    if self in env._field_depends_context:
        # trick to cheaply "merge" the keys of the environment-specific dicts
        return collections.ChainMap(*cache.values())
    return cache
```

Для полей, зависящих от контекста, кэш — словарь «контекстный ключ → `{id: value}`». Чтобы получить все id по всем окружениям, не копируя данные, строят `ChainMap` поверх `cache.values()` — живой вид без копирования (раздел 6; обратная сторона — `len()` и итерация строятся заново при каждом вызове).

**`ChainMap` — приоритеты конфигурации** (`odoo/tools/config.py:164`):

```py
self.options = collections.ChainMap(
    self._runtime_options,
    self._cli_options,
    self._env_options,
    self._file_options,
    self._default_options,
)
```

Пять слоёв, самый приоритетный — первый: runtime > CLI > окружение > файл > умолчания. Запись `config['x'] = ...` попадёт в `_runtime_options`, не затрагивая остальные, ровно как в `maps[0]`.

**Ручной «ChainMap» в Odoo — `StackMap`** (`odoo/tools/misc.py:1021`): «A stack of mappings behaving as a single mapping, and used to implement nested scopes» — тот же замысел, но стек **растёт вправо**: `__getitem__` идёт по `reversed(self._maps)`, а запись — в `self._maps[-1]`, плюс `pushmap`/`popmap`. Это зеркало `ChainMap.new_child`/`parents` с обратным порядком. Используется как `self.protected = StackMap[...]()` в `Transaction` (`environments.py:580`), а `environments.py:420/433` — `protected.pushmap()` и `protected.popmap()` вокруг защищённого блока. Разница с `ChainMap`: у `StackMap` — `list` с `append/pop` вместо создания нового объекта на каждый `push`.

**`deque` как очередь — везде, где нужен FIFO:**

- `odoo/orm/registry.py:388` — обход зависимостей моделей в ширину (`descendants`): `queue = deque(model_names)`, `queue.popleft()`, `queue.extend(func(model))` — классический BFS из раздела 3.
- `odoo/orm/registry.py:795/812` — `self._post_init_queue: deque[Callable] = deque()`, отложенные вызовы `post_init`, потребляются `popleft()` в цикле.
- `odoo/tools/misc.py:1168` — класс `Callbacks`: `self._funcs: collections.deque[Callable] = collections.deque()`, `run()` делает `while self._funcs: func = self._funcs.popleft(); func()` (колбэки транзакции, которые можно добавлять и во время обработки).
- `odoo/service/server.py:909/931/979` — очередь сигналов многопроцессного сервера: обработчик сигнала делает `self.queue.append(sig)` (и ограничивает глубину вручную: `if len(self.queue) < 5 or sig == signal.SIGCHLD`), главный цикл — `popleft()`. Это как раз сценарий «атомарный `append` из обработчика сигнала», о котором шла речь в разделе 3. А `server.py:1419` — `self.db_queue: deque[str]` (очередь баз для cron-воркера).
- **`maxlen=0` как «съесть итератор в C»** — `odoo/orm/fields.py:1608`:

```py
collections.deque(map(field_cache.setdefault, records._ids, values), maxlen=0)
```

В комментарии рядом авторы пишут, что такой вызов `setdefault` «looping in C» \~15% быстрее эквивалентного цикла `for ... field_cache.setdefault(record, value)`. Это тот самый приём из раздела 3: `deque(..., maxlen=0)` ничего не хранит, но полностью исчерпывает `map`.

**`Counter` и `OrderedDict` в ядре — по одному месту, и оба скромные:** `odoo/tests/result.py:250` (`counts = collections.Counter()`; считает тесты по модулям в статистике прогона), `odoo/tools/mail.py:148` (`valid_styles = collections.OrderedDict()`; порядок CSS-свойств при очистке `style`; на 3.7+ тут хватило бы и обычного `dict`).

**Главное: ormcache-LRU написан не на `OrderedDict`** (`odoo/tools/lru.py`, кэши регистра — `odoo/orm/registry.py:52`/`265`, `_REGISTRY_CACHES = {'default': 8192, 'assets': 512, ...}` и `LRU(cache_size)`). Вместо одного `OrderedDict` — **два обычных `dict`**:

```py
self._values: dict[K, V] = {}
self._ordering: dict[K, None] = {}     # только порядок, самые свежие — последние

def __getitem__(self, key):
    val = self._values[key]
    # move key at the last position in self._ordering
    self._ordering[key] = self._ordering.pop(key, None)
    return val
```

В комментарии к классу: запись под `RLock`, **чтение без блокировки** («reading it is lock-free»), поэтому `_values` и `_ordering` могут расходиться, и инвариант записан явно: `self._values <= self._ordering | "keys being accessed"`; при переполнении LRU берёт `next(iter(ordering))`, а лишние ключи из `_ordering` вычищаются в `__setitem__`. Почему авторы не взяли `OrderedDict` — в коде не объяснено; я вижу два факта: структура «значения отдельно, порядок отдельно» разрешает безблокировочное чтение, а сам `OrderedDict` (`move_to_end` + `popitem`) такого расхождения не допускает. Цена измерена: я скопировал `lru.py` в рабочую папку (заменив один относительный импорт) и прогнал 200 000 операций «get, при промахе set» на 2000 ключах и ёмкости 1000 (попаданий 99 880 у обоих):

```txt
Odoo LRU            : 0,107 с
LRU на OrderedDict  : 0,057 с   (простая однопоточная реализация, без блокировок)
```

Потокобезопасное чтение стоит \~2× на этой нагрузке. Для кэша, из которого читают все воркеры, это нормальная цена; для однопоточной утилиты — нет. Вот тебе и практика: сегодняшняя задача — как раз такой LRU.

**`Collector` и `OrderedSet`** (`odoo/tools/misc.py:993` и `1062`) — родственники, а не `collections`: `Collector` — «a space optimization for `defaultdict(tuple)`»: `dict`-подкласс, у которого `__getitem__` возвращает `self.get(key, ())`, пустые значения не хранятся (то есть `__missing__`-идея без вставки, как у `Counter`); `OrderedSet` — `self._map: dict[T, None] = dict.fromkeys(elems)`, множество с порядком на обычном `dict` (а не на `OrderedDict`).

## 9. Практическое задание (40–60 минут)

Реализуй **`TTLCache(maxsize, ttl, clock=time.monotonic)`** — LRU-кэш с временем жизни записей **на `OrderedDict`**, без сторонних библиотек.

Требования:

1. `set(key, value)` и `get(key, default=None)`. `get` освежает порядок использования (запись становится «самой свежей»).
2. При переполнении `maxsize` вытесняется **самая давно использованная** запись — за O(1).
3. Запись живёт `ttl` секунд с момента `set`. Протухшую запись `get` не возвращает (и удаляет её). Часы передаются параметром, чтобы тест мог «перематывать время» без `sleep`.
4. Метод `purge()` — удалить все протухшие записи за один проход.
5. Falsy-значения (`0`, `''`, `None`, `[]`) должны кэшироваться корректно: промах и «значение `None`» не должны путаться (подсказка: отдельный sentinel-объект).
6. `len(cache)` — число записей, включая ещё не вычищенные протухшие (ленивая чистка — это нормально, но опиши в докстринге).

Напиши 5–6 тестов с подменой часов: вытеснение по LRU, освежение через `get`, протухание на границе `expires == now`, falsy-значения, `purge`. Бонус: в одном абзаце объясни, чем твоё решение отличается от `odoo/tools/lru.py` (блокировки, чтение без блокировки, два `dict`) и почему при многопоточности недостаточно «атомарных» операций `OrderedDict` на каждом шаге (подсказка: составные операции `get`+`move_to_end`, `set`+`popitem`).

## 10. Вопросы для самопроверки

1. Где именно в CPython вызывается `__missing__` и почему `defaultdict(list).get('a')` не создаёт ключ, а `d['a']` создаёт? Что произойдёт при `class D(dict): def __missing__(self, k): ...`, если сделать `'q' in D()` и `D()['q']`? Чем `Counter.__missing__` отличается от `defaultdict.__missing__`, и как это проявляется после `c['zzz']`? Что вернёт `ChainMap(defaultdict(int), {'k': 5})['k']` и почему?
2. Опиши устройство `deque` в CPython: что такое `BLOCKLEN`, зачем стартовые индексы `CENTER`, почему `append`/`popleft` — O(1), а `d[len(d)//2]` — O(n), и чем это отличается от `list.pop(0)`. Что делает `maxlen` при переполнении? Атомарна ли строка `if q: q.popleft()` в нескольких потоках и как её записать правильно?
3. `dict` упорядочен с 3.7 — зачем тогда `OrderedDict`? Назови минимум три отличия (равенство, `move_to_end`, `popitem(last=False)`, цена по памяти) и объясни, почему `d.pop(next(iter(d)))` в цикле деградирует. Если бы тебе поручили сделать ormcache-подобный LRU на `OrderedDict` — что именно потеряешь по сравнению с `odoo/tools/lru.py`?

## Шпаргалка

| Что | Как запомнить |
| --- | --- |
| `__missing__` | вызывается из `dict_subscript` только для `d[k]` и только у подклассов `dict`; не для `get`/`in` |
| `defaultdict` | `default_factory` без аргументов; чтение создаёт ключ; `None` → `KeyError` |
| `deque` | блоки по 64 слота, старт с центра (32), края O(1), середина O(n); `maxlen` — кольцо |
| `deque` и потоки | `append`/`popleft` атомарны, `if q: q.popleft()` — нет |
| `Counter` | Python-подкласс `dict`, `__missing__` → 0 без вставки; `_count_elements` на C |
| Арифметика `Counter` | арифметические операторы (сложение, вычитание, max, min) и унарные операции оставляют только > 0; `update`/`subtract` — нет |
| `most_common` | без `n` — `sorted`, с `n` — `heapq.nlargest` |
| `OrderedDict` | C-список + `od_fast_nodes`; `==` порядок-зависим только с другим OD; `move_to_end`, `popitem(last=False)` — O(1) |
| `ChainMap` | список `maps`; запись/удаление только в `maps[0]`; `new_child`/`parents`; `defaultdict` внутри — осторожно |
| Odoo | `Transaction.field_data` (`defaultdict`), `ChainMap` в `config.py` и `fields.py`, `deque` в `registry.py`/`misc.py`/`server.py`, LRU на двух `dict`, `StackMap` |

## Источники

- Python docs — `collections`: [https://docs.python.org/3/library/collections.html](https://docs.python.org/3/library/collections.html) (разделы `deque`, `defaultdict`, `Counter`, `OrderedDict`, `ChainMap`)
- Python docs — встроенный `dict`, гарантия порядка с 3.7: [https://docs.python.org/3/library/stdtypes.html#dict](https://docs.python.org/3/library/stdtypes.html#dict)
- CPython 3.14, `Modules/_collectionsmodule.c` (`BLOCKLEN`, `deque`, `defdict_missing`, `_count_elements`): [https://github.com/python/cpython/blob/3.14/Modules/\_collectionsmodule.c](https://github.com/python/cpython/blob/3.14/Modules/_collectionsmodule.c)
- CPython 3.14, `Objects/odictobject.c` (дизайн `od_fast_nodes`): [https://github.com/python/cpython/blob/3.14/Objects/odictobject.c](https://github.com/python/cpython/blob/3.14/Objects/odictobject.c)
- CPython 3.14, `Objects/dictobject.c` (`dict_subscript` и `__missing__`): [https://github.com/python/cpython/blob/3.14/Objects/dictobject.c](https://github.com/python/cpython/blob/3.14/Objects/dictobject.c)
- CPython 3.14, `Lib/collections/__init__.py` (`Counter`, `ChainMap`, чисто-Python `OrderedDict`): [https://github.com/python/cpython/blob/3.14/Lib/collections/\_\_init\_\_.py](https://github.com/python/cpython/blob/3.14/Lib/collections/__init__.py)
- PEP 372 — Adding an ordered dictionary to collections: [https://peps.python.org/pep-0372/](https://peps.python.org/pep-0372/)
- Odoo 19.0: `odoo/orm/environments.py`, `odoo/orm/fields.py`, `odoo/orm/registry.py`, `odoo/tools/config.py`, `odoo/tools/lru.py`, `odoo/tools/misc.py`, `odoo/service/server.py`: [https://github.com/odoo/odoo/tree/19.0/odoo](https://github.com/odoo/odoo/tree/19.0/odoo)
