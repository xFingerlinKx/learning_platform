---
title: 'Устройство dict и list: компактный словарь и over-allocation'
slug: dict-list-internals
direction: backend
module: cpython-internals
order: 170
level: advanced
kind: lesson
est_minutes: 30
summary: Как устроен компактный dict (две таблицы, split table, shared keys) и list (over-allocation, амортизированный append).
outcomes:
- 'Компактный словарь: индексы и записи'
- Поиск, рост, удаление и DUMMY
- Split table и shared keys
- Over-allocation и амортизированный append
prerequisites: []
tags:
- cpython
- dict
- list
- data-structures
applies_to:
- python-3.13
- odoo-19
sources:
- title: What's New in Python 3.6 — New dict implementation
  url: https://docs.python.org/3/whatsnew/3.6.html#new-dict-implementation
- title: Raymond Hettinger, python-dev, December 2012
  url: https://mail.python.org/pipermail/python-dev/2012-December/123028.html
- title: PEP 412 — Key-Sharing Dictionary
  url: https://peps.python.org/pep-0412/
- title: Include/internal/pycore_dict.h (ветка 3.13)
  url: https://github.com/python/cpython/blob/3.13/Include/internal/pycore_dict.h
- title: Include/cpython/listobject.h
  url: https://github.com/python/cpython/blob/3.13/Include/cpython/listobject.h
- title: odoo/tools/misc.py (ветка 19.0) — frozendict
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/misc.py
status: published
updated: 2026-12-09
lang: ru
---

В уроке [Урок #16: аллокатор pymalloc — арены, пулы и почему процесс не отдаёт память ОС](/directions/backend/lessons/pymalloc-arenas-pools/) мы смотрели на аллокатор: арены и пулы, почему RSS/VMS не падают вместе с объектами. Сегодня — два контейнера, которые эти пулы заселяют чаще всего: `dict` и `list`. Ты встречаешь их в Odoo ежедневно: `env.context`, кэш полей, `mapped()`, `records.ids`. Устройство объясняет вещи, которые иначе выглядят как «магия языка»: почему словарь упорядочен, почему `append` дешёвый, а `insert(0, x)` — нет, почему тысяча экземпляров одного класса легче, чем тысяча одинаковых словарей, и почему `with_context` копирует контекст целиком.

Цифры ниже я мерил на **CPython 3.13.5, 64-bit**. На своей версии сверь `sys.getsizeof` и, если сомневаешься в константе, загляни в исходник той же ветки. Смысл устройства с 3.6/3.7 не менялся.

## 1. Компактный словарь: две таблицы вместо одной

До Python 3.6 словарь CPython был одной разреженной хеш-таблицей: в каждом слоте сразу `(hash, key, value)`, много пустых ячеек, порядок обхода — «как получится». В 3.6 INADA Naoki собрал в CPython **компактный** словарь по идее Raymond Hettinger (и по опыту PyPy). С 3.7 порядок вставки — уже **гарантия языка**, не деталь реализации.

У обычного (combined) словаря два массива внутри одного `PyDictKeysObject` (`Include/internal/pycore_dict.h`, `Objects/dictobject.c` ветки 3.13):

- `dk_indices` — разреженный **индекс**. В ячейке либо номер записи в `dk_entries`, либо `DKIX_EMPTY` (−1), либо `DKIX_DUMMY` (−2). Размер таблицы — степень двойки. Ширина индекса растёт со размером: 1, 2, 4 или 8 байт.
- `dk_entries` — **плотный** массив записей **в порядке вставки**. Длина — не полный `dk_size`, а `USABLE_FRACTION(dk_size) = 2/3`. Для произвольных ключей запись — `PyDictKeyEntry (me_hash, me_key, me_value)`. Если все ключи — `str`, используется более узкий `PyDictUnicodeEntry (me_key, me_value)`: хеш и так кэшируется в объекте unicode, дублировать его незачем.

Сам `PyDictObject` маленький:

```c
typedef struct {
    PyObject_HEAD
    Py_ssize_t ma_used;          // число живых пар
    uint64_t ma_version_tag;     // меняется при любой мутации
    PyDictKeysObject *ma_keys;
    PyDictValues *ma_values;     // NULL у combined-таблицы
} PyDictObject;
```

Пустой словарь на 3.13/64-bit занимает **64 байта** — только этот объект. Таблицу ключей он не держит свою: все пустые dict разделяют один immortal `empty_keys_struct`. Первая вставка создаёт настоящий `ma_keys`.

Минимальный размер таблицы — `PyDict_MINSIZE = 8`. При нагрузке два к трём в ней помещается **5** живых пар. Поэтому `getsizeof` прыгает так (снова 3.13/64-bit):

| живых ключей | sizeof | dk\_size |
| --- | --- | --- |
| 0 | 64 | общий empty keys |
| 1–5 | 224 | 8 |
| 6–10 | 352 | 16 |
| 11–21 | 632 | 32 |

Это не «Python вдруг стал тяжёлым». Это вырос `ma_keys`: индексы удвоились, и под entries заново выделили `2/3` новых слотов. Сам `PyDictObject` по-прежнему 64 байта. И, как в уроке #16, `getsizeof` — скелет контейнера, без размеров ключей и значений.

## 2. Поиск, рост, удаление и DUMMY

Поиск — открытая адресация. Стартовая ячейка `i = hash & mask`. Если она занята другим ключом, проба идёт по формуле из `dictobject.c`:

```c
perturb >>= PERTURB_SHIFT;           // 5
i = (i * 5 + perturb + 1) & mask;
```

Так устроена защита от кластеризации. Сравнение ключа — сначала `is` (тот же объект), затем совпадение хеша и `==`. Отсюда же сюрприз, который ты разбирал в [Урок #5: контракт \_\_hash\_\_ и \_\_eq\_\_, неизменяемые объекты](/directions/backend/lessons/hash-eq-contract-immutable-objects/): `{1: "a", 1.0: "b", True: "c"}` — **один** ключ, потому что `1 == 1.0 == True` и хеши совпадают.

Когда свободные entry-слоты кончаются (`dk_usable == 0`), словарь увеличивают. `GROWTH_RATE = ma_used * 3`, а новая `dk_size` — ближайшая степень двойки, не меньшая этого числа. Без удалений это простое **удвоение**: 8 → 16 → 32. Если перед ростом много ключей успели удалить, `ma_used` мало относительно «дыр», и таблица может остаться того же размера, только уплотнив entries (DUMMY исчезают). Удаление **само по себе** resize не делает — это прямо сказано в комментарии к `PyDict_Merge`.

Почему удалённый индекс нельзя просто сделать `EMPTY`. Проба останавливается на первом пустом слоте: «ключа нет». Если выбросить середину цепочки, ключ за дыркой станет невидим. Поэтому индекс помечают `DKIX_DUMMY` (−2): «здесь кто-то жил, иди дальше». Dummy занимает место в индексах, поэтому после серии `del` словарь иногда выглядит «больше, чем нужно», пока очередная вставка не вызовет уплотнение.

Мелочь, которая нравится на собеседованиях: `popitem()` снимает **последнюю** запись в `dk_entries` и уменьшает `dk_nentries` — амортизированный O(1). Порядок оставшихся ключей сохраняется. `ma_version_tag` при любой мутации меняется: поэтому `for k in d` с записью в тот же `d` бросает `RuntimeError: dictionary changed size during iteration`. Тот же тег смотрит специализирующий интерпретатор (PEP 659) — но это уже тема следующих уроков модуля.

## 3. Split table и shared keys

У словаря есть вторая форма — **split** (`ma_values != NULL`, PEP 412). Ключи лежат в `ma_keys`, значения — в отдельном `PyDictValues`. Ключи при этом только строки: иначе форма combined.

Именно так устроен `__dict__` экземпляра обычного Python-класса. Экземпляры одного класса, которым `__init__` выставляет **одни и те же** атрибуты в одном порядке, разделяют одну таблицу ключей (`dk_refcnt >= 1`). У каждого свой массив значений. В 3.13 общих ключей не больше `SHARED_KEYS_MAX_SIZE` — это **30**. Комментарий в начале `dictobject.c` ещё упоминает старый лимит 16 и упаковку порядка в 4 бита; актуальный код хранит порядок отдельным байтовым массивом у `PyDictValues`. Смотри заголовок, не вступительный комментарий.

Практический смысл. 50 тысяч экземпляров класса с пятью атрибутами заметно легче, чем 50 тысяч обычных `dict` с теми же пятью ключами: таблица ключей одна, а не 50 тысяч копий. Новый атрибут, который появился только на одном экземпляре, может **войти в общую схему ключей** — у остальных в этом слоте будет пустое значение. Это не утечка, но общая раскладка чуть раздувается.

С записью Odoo эта экономия **не работает**, и это важно не перепутать. У `BaseModel` в [Урок #4: \_\_slots\_\_ и почему специальные методы ищутся на типе](/directions/backend/lessons/slots-special-method-lookup/) мы видели `__slots__`: у recordset нет instance `__dict__`. Значения полей живут в `Cache` транзакции — это тоже словари, только устроенные иначе: сначала поле, потом id записи (для context-dependent полей ещё и ключ контекста). Shared keys здесь ни при чём. Зато shared keys работают для обычных Python-объектов вокруг ORM: парсеров, wizard'ов без слотов, собственных вспомогательных классов.

## 4. list: over-allocation и амортизированный append

Список устроен проще, и в этом его цена.

```c
typedef struct {
    PyObject_VAR_HEAD          // в том числе ob_size == len(a)
    PyObject **ob_item;        // массив указателей на элементы
    Py_ssize_t allocated;      // ёмкость, >= ob_size
} PyListObject;
```

Когда места не хватает, `list_resize` в `Objects/listobject.c` (3.13) считает новую ёмкость так:

```c
new_allocated = ((size_t)newsize + (newsize >> 3) + 6) & ~(size_t)3;
/* 0, 4, 8, 16, 24, 32, 40, 52, 64, 76, ... */
```

Это рост примерно на 12,5% плюс константа, округлённый вниз до кратного 4. На 64-bit `getsizeof([]) == 56` (заголовок с GC pre-header из урока [Урок #13: PyObject и счётчик ссылок](/directions/backend/lessons/pyobject-reference-counting/), без массива). Дальше `getsizeof(a) == 56 + 8 * allocated`. После серии `append` ёмкость прыгает: 0 → 4 → 8 → 16 → 24 → …

Сжатие симметричное не до байта: `realloc` вниз вызывается, только если `newsize < allocated / 2`. Поэтому `pop()` с конца часто оставляет запас.

Почему `append` называют амортизированным O(1). Один `append`, поймавший resize, копирует все указатели — это O(n). Но такие копирования редки и геометрически реже с ростом n. Суммарная стоимость n вставок в конец — O(n), средняя на одну — O(1).

`insert(0, x)` и `pop(0)` — другая история: это `memmove` **всех** указателей, всегда O(n), без амортизации. Для очереди с обоих концов нужен `collections.deque`, не list.

Ещё один сюрприз для `getsizeof`:

- `[0] * n` и `list(some_tuple)` идут через `list_preallocate_exact` и выделяют **ровно n** слотов.
- List comprehension использует опкод `LIST_APPEND`, то есть тот же overallocation, что и ручной `append`.

Поэтому `sys.getsizeof([0] * 10)` — 136, а `sys.getsizeof([0 for _ in range(10)])` — 184 (ёмкость 16). Оба списка длины 10; «лишние» 48 байт — запас под будущие `append`. И снова: это только скелет. Десять разных больших строк `getsizeof` списка не включает.

## 5. Мост в Odoo 19

Три места, где это устройство видно в коде, которым ты пользуешься каждый день.

**Контекст — frozendict.** В `odoo/orm/environments.py` `Environment.__new__` делает `self.context = frozendict(context)`. Класс в `odoo/tools/misc.py` наследует `dict`, обнуляет все мутирующие методы (`__setitem__`, `update`, `pop`, … бросают `NotImplementedError`) и задаёт

```py
def __hash__(self) -> int:
    return hash(frozenset((key, freehash(val)) for key, val in self.items()))
```

Неизменяемость нужна не для красоты. `Environment.__new__` ищет уже живой env в `transaction.envs` (это WeakSet из [Урок #15: weakref — слабые ссылки и кэши без утечек](/directions/backend/lessons/weakref-weak-references-caches/)) по равенству `cr`, `uid`, `su` и `context ==`. Если кто-то незаметно допишет ключ в «тот же» context, сравнение и переиспользование окружений сломаются; хеш тоже был бы нестабилен — ровно контракт из урока #5.

`with_context` в `odoo/orm/models.py` **всегда** копирует словарь:

```py
context = dict(ctx if ctx is not None else self.env.context, **overrides)
return self.with_env(self.env(context=context))
```

Это дешёвая копия скелета compact dict плюс новый `frozendict`. Но если в context лежит жирный список или целый рекордсет «на всякий случай», копируется не только указатель на него: сравнение `context ==` в цикле по `transaction.envs` начинает сравнивать эти структуры, и случайно изменённый список внутри (mutable value) даст хаотичное равенство. Практическое правило: в context — маленькие неизменяемые значения (id, флаги, tuple), не рабочие данные.

**ids и mapped.** `self._ids` — tuple в слотах recordset'а. Свойство `ids` делает `return list(self._ids)`: известная длина, точная аллокация, без запаса. А `mapped('name')` — это list comprehension:

```py
return [getter(record) for record in records]
```

значит, с overallocation. Для 10–100 тысяч имён это несколько лишних указателей, не проблема. Проблема — собирать id так:

```py
ids = []
for rec in records:
    ids.insert(0, rec.id)  # O(n²), так не надо
```

Пиши `append` и, если нужен обратный порядок, один `reverse()` в конце — или сразу иди от `records.ids`.

## 6. Практическое задание

Прогони скрипт в обычном CPython 3.12–3.14 с GIL (не free-threaded). Сформулируй три блока наблюдений из вопросов после скрипта.

```py
import sys, timeit, tracemalloc

def allocated(xs):
    empty = sys.getsizeof([])
    sz = sys.getsizeof(xs)
    return 0 if sz <= empty else (sz - empty) // 8

print("=== dict: прыжки getsizeof ===")
d, prev = {}, sys.getsizeof({})
print(f"n=0 sizeof={prev}")
for i in range(1, 23):
    d[i] = i
    sz = sys.getsizeof(d)
    if sz != prev:
        print(f"n={i} sizeof={sz}")
        prev = sz

print("=== list: append vs [0]*n vs comp ===")
print("n | append | star | comp")
built = []
for n in range(0, 25):
    if n:
        built.append(0)
    print(f"{n:2} | {allocated(built):6} | {allocated([0] * n):4} | {allocated([0 for _ in range(n)]):4}")

print("=== timing append vs insert(0), N=10_000, 20 прогонов ===")
N = 10_000
t_append = timeit.timeit(lambda: [i for i in range(N)], number=20)
t_insert = timeit.timeit(
    lambda: (xs := []) or [xs.insert(0, i) for i in range(N)] or xs,
    number=20,
)
print(f"list comp/append: {t_append:.3f}s")
print(f"insert(0):        {t_insert:.3f}s")

print("=== shared keys vs обычные dict, 50_000 штук ===")
class Rec:
    def __init__(self, a, b, c, d, e):
        self.a = self.b = self.c = self.d = self.e = a

K = 50_000
tracemalloc.start()
s0 = tracemalloc.take_snapshot()
recs = [Rec(i, i, i, i, i) for i in range(K)]
s1 = tracemalloc.take_snapshot()
dicts = [{"a": i, "b": i, "c": i, "d": i, "e": i} for i in range(K)]
s2 = tracemalloc.take_snapshot()

def added(a, b):
    return sum(s.size_diff for s in b.compare_to(a, "filename"))

print("экземпляры Rec, байт:", added(s0, s1))
print("обычные dict, байт:  ", added(s1, s2))
print("sizeof(__dict__) одного Rec:", sys.getsizeof(recs[0].__dict__))
print("sizeof одного dict:         ", sys.getsizeof(dicts[0]))
```

Что нужно выяснить:

1. В каких `n` прыгнул `getsizeof` у dict и какие ёмкости ты увидел у трёх способов собрать list? Совпадает ли это с таблицей и формулой из урока (если версия другая — приведи свои числа)?
2. Во сколько раз `insert(0)` медленнее сборки через append/comp на твоей машине? Почему разница должна расти с N, а не быть константой?
3. Какой след оставили 50 тыс. `Rec` и 50 тыс. dict в `tracemalloc`? Почему экземпляр легче набора из пяти пар, хотя «по смыслу» хранит те же пять значений?

## Вопросы для самопроверки

1. Как в CPython 3.6+ устроен компактный словарь: что лежит в `dk_indices` и `dk_entries`, почему словарь упорядочен, зачем удалённый слот помечают DUMMY, и когда таблица растёт?
2. Почему `list.append` — амортизированный O(1), а `list.insert(0, x)` — O(n)? Чем `[0] * n` отличается от list comprehension длины n по `sys.getsizeof`, и почему `getsizeof` всё равно нельзя складывать, чтобы оценить память процесса?
3. Что такое split table и shared keys у instance `__dict__`? Почему у записи Odoo (`BaseModel`) этой схемы нет, где тогда живут значения полей, и зачем `Environment.context` сделали `frozendict`, а `with_context` копирует словарь целиком?

## Источники

- [What's New in Python 3.6 — New dict implementation](https://docs.python.org/3/whatsnew/3.6.html#new-dict-implementation) и [What's New in Python 3.7 — порядок dict как гарантия языка](https://docs.python.org/3/whatsnew/3.7.html)
- [Raymond Hettinger, python-dev, December 2012](https://mail.python.org/pipermail/python-dev/2012-December/123028.html) — исходная идея компактного словаря
- [PEP 412 — Key-Sharing Dictionary](https://peps.python.org/pep-0412/)
- [Include/internal/pycore\_dict.h (ветка 3.13)](https://github.com/python/cpython/blob/3.13/Include/internal/pycore_dict.h), [Include/cpython/dictobject.h](https://github.com/python/cpython/blob/3.13/Include/cpython/dictobject.h), [Objects/dictobject.c](https://github.com/python/cpython/blob/3.13/Objects/dictobject.c)
- [Include/cpython/listobject.h](https://github.com/python/cpython/blob/3.13/Include/cpython/listobject.h) и [Objects/listobject.c — list\_resize](https://github.com/python/cpython/blob/3.13/Objects/listobject.c)
- [odoo/tools/misc.py (ветка 19.0) — frozendict](https://github.com/odoo/odoo/blob/19.0/odoo/tools/misc.py)
- [odoo/orm/environments.py (ветка 19.0) — Environment, context](https://github.com/odoo/odoo/blob/19.0/odoo/orm/environments.py)
- [odoo/orm/models.py (ветка 19.0) — with\_context, ids, mapped](https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py)
