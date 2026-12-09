---
title: 'functools и itertools: cache, cached_property, partial, singledispatch, groupby'
slug: functools-itertools
direction: backend
module: functions-generators
order: 250
level: advanced
kind: lesson
est_minutes: 25
summary: Механика lru_cache, cached_property, partial, singledispatch и itertools.groupby, batched, pairwise; ловушки каждого и связь с Odoo 19.
outcomes:
- Что лежит в кэше lru_cache и как строится ключ
- cached_property как non-data-дескриптор
- partial и singledispatch
- 'itertools: groupby, batched, pairwise'
prerequisites: []
tags:
- python
- functools
- itertools
- cache
applies_to:
- python-3.13
- odoo-19
sources:
- title: 'Python docs: functools'
  url: https://docs.python.org/3/library/functools.html
- title: 'Python docs: itertools'
  url: https://docs.python.org/3/library/itertools.html
- title: What's New In Python 3.14 (partial как method descriptor, Placeholder)
  url: https://docs.python.org/3/whatsnew/3.14.html
- title: PEP 443 — Single-dispatch generic functions
  url: https://peps.python.org/pep-0443/
- title: 'CPython 3.13.5: Modules/_functoolsmodule.c (partial_new, lru_cache_make_key, bounded_lru_cache_wrapper)'
  url: https://github.com/python/cpython/blob/v3.13.5/Modules/_functoolsmodule.c
- title: 'CPython 3.13.5: Lib/functools.py (cached_property, singledispatch, _make_key)'
  url: https://github.com/python/cpython/blob/v3.13.5/Lib/functools.py
status: published
updated: 2026-12-09
lang: ru
---

В уроке [Урок #23: декораторы с параметрами, functools.wraps, декоратор-класс и \_\_get\_\_](/directions/backend/lessons/decorators-with-params-wraps/) мы коротко коснулись `lru_cache` на методах и того, что `partial` в 3.14 стал method descriptor, а в [Урок #24: генераторы — send, throw, close и yield from](/directions/backend/lessons/generators-send-throw-yield-from/) разобрали генераторы. Сегодня — инструменты, которые выглядят как «удобные мелочи», но внутри у каждого есть механизм и ловушка: из чего `lru_cache` собирает ключ и почему `f(True)` может вернуть результат `f(1.0)`; почему `cached_property` — это non-data дескриптор, который пишет в `__dict__` экземпляра и с 3.12 не держит лок; как `partial` склеивает вложенные `partial`; как `singledispatch` идёт по MRO; и почему `itertools.groupby` без сортировки — частый баг. Мост к Odoo 19: `reset_cached_properties` и `Environment`, `ormcache` как свой `lru_cache` с ключом из `eval`, `partial` в `http.py` и `grouped`, и два `groupby` с одним именем.

Все прогоны — **CPython 3.13.5**; где поведение отличается, я отдельно проверил на 3.12.16 и 3.14.10. Odoo — ветка 19.0, коммит `57f7508` (27.11.2026); номера строк — по нему.

## 1. `lru_cache` и `cache`: что на самом деле лежит в кэше

`functools.cache` (3.9) — это буквально `lru_cache(maxsize=None)`: `cache(f).cache_parameters()` даёт `{'maxsize': None, 'typed': False}`. Реализация — на C (`Modules/_functoolsmodule.c`), объект имеет тип `functools._lru_cache_wrapper`. В `lru_cache_new` выбирается одна из трёх функций-обёрток:

- `maxsize=None` → `infinite_lru_cache_wrapper`: просто `dict` ключ → результат, без порядка и вытеснения;
- `maxsize=0` → `uncached_lru_cache_wrapper`: только считает промахи;
- иначе → `bounded_lru_cache_wrapper`: `dict` ключ → **узел кольцевого двусвязного списка**. Попадание — узел вынимается и переставляется в конец (`lru_cache_extract_link` + `lru_cache_append_link`), переполнение — выбрасывается самый старый узел у корня. Все операции O(1).

### Ключ: `lru_cache_make_key`

Это и есть сердце кэша (C-версия, у Python-версии `_make_key` та же логика):

```py
# псевдокод lru_cache_make_key, CPython 3.13
if not typed and not kwargs:
    if len(args) == 1 and type(args[0]) in (int, str):   # именно точный тип!
        return args[0]           # ключ — сам аргумент, без кортежа
    return args                  # ключ — кортеж позиционных аргументов
key = args + (kwd_mark,) + (k1, v1, k2, v2, ...)   # kwd_mark — уникальный object()
if typed:
    key += tuple(type(v) for v in args) + tuple(type(v) for v in kwargs.values())
```

Отсюда следствия, которые я проверил на всех трёх версиях:

```py
@lru_cache
def h(x): return x

h(1)      # miss, ключ 1 (быстрый путь для точного int)
h(1.0)    # miss! ключ (1.0,) — кортеж, а 1 != (1.0,)
h(True)   # HIT: ключ (True,) == (1.0,), потому что True == 1.0 и hash равны
h(True)   # → 1.0   (вернулся результат для float!)
```

- **Ключи равны по `==` и `hash`, а не по типу.** `True == 1 == 1.0`, поэтому без `typed=True` они могут делить запись. А вот `1` и `1.0` в примере разошлись только из-за оптимизации «одиночный точный `int`/`str` без кортежа» — это деталь реализации, на неё нельзя опираться. С `typed=True` к ключу добавляются типы, и `g(1)`, `g(1.0)`, `g(True)` дают три промаха.
- **Порядок и форма аргументов входят в ключ.** `f(1)`, `f(1, y=0)` и `f(x=1)` — три разных записи, хотя результат одинаковый. `k(a=1, b=2)` и `k(b=2, a=1)` — тоже две записи: ключи берутся в порядке передачи (раньше сортировали, теперь нет — комментарий в `_make_key` объясняет, что так быстрее). Сигнатуру не нормализуют: `inspect.signature` на каждый вызов был бы слишком дорог.
- **Все аргументы должны быть хэшируемыми**: `f([1])` → `TypeError: unhashable type: 'list'` — до вызова функции.
- **В кэше живут сильные ссылки** и на аргументы, и на результат. `cache_info()` → `CacheInfo(hits, misses, maxsize, currsize)`, `cache_clear()`, `cache_parameters()`, `__wrapped__` — оригинал без кэша.

### Потокобезопасность

Документация: структура кэша остаётся согласованной при конкурентных обновлениях, но **функция может быть вызвана больше одного раза**, если второй поток пришёл до того, как первый положил результат. `lru_cache` — не механизм «выполнить ровно один раз»; для дорогой инициализации нужен свой лок.

### Ловушка: `lru_cache` на методе

```py
class Svc:
    @lru_cache(maxsize=None)
    def get(self, x): ...

s = Svc(); r = weakref.ref(s); s.get(1)
del s; gc.collect()
r() is not None          # True: экземпляр жив — self лежит в ключе кэша
Svc.get.cache_clear()    # только теперь объект умирает
```

Кэш — один на **функцию в классе**, общий для всех экземпляров, и `self` — первый элемент ключа. Поэтому: (1) экземпляры не умирают, пока запись не вытеснена (с `maxsize=None` — никогда); (2) `self` обязан быть хэшируемым, и его `__eq__` определяет, «тот же» ли это объект; (3) `cache_clear()` чистит кэш **всех** экземпляров. Варианты лечения: кэш на экземпляре (`cached_property` или словарь в `__dict__`), `lru_cache` на модульной функции, которой передаются только значения (не `self`), или явная инвалидация, как в `ormcache` (раздел 6).

## 2. `cached_property`: non-data дескриптор, который исчезает после первого вызова

Реализация целиком на Python (`Lib/functools.py`, класс `cached_property`), и она короткая:

```py
class cached_property:
    def __set_name__(self, owner, name):
        self.attrname = name          # имя берётся из класса (урок #10)

    def __get__(self, instance, owner=None):
        if instance is None:
            return self
        cache = instance.__dict__     # нет __dict__ → TypeError
        val = cache.get(self.attrname, _NOT_FOUND)
        if val is _NOT_FOUND:
            val = self.func(instance)
            cache[self.attrname] = val    # кладём в __dict__ ЭКЗЕМПЛЯРА
        return val
    # __set__ и __delete__ НЕТ
```

Почему это работает — вспоминаем алгоритм `obj.attr` из [Урок #1: что на самом деле происходит в obj.attr](/directions/backend/lessons/attribute-lookup-getattribute-descriptors/): data-дескриптор на типе побеждает `__dict__` экземпляра, а **non-data дескриптор проигрывает** ему. У `cached_property` нет `__set__` (`hasattr(cached_property, '__set__')` → `False`), значит:

1. Первый `a.heavy`: в `a.__dict__` ничего нет → вызывается `__get__` → функция → результат записан в `a.__dict__['heavy']`.
2. Второй `a.heavy`: `__dict__` экземпляра находит значение раньше, чем дескриптор. **`__get__` больше не вызывается вообще** — это просто чтение словаря, быстрее любого `property`.
3. `a.heavy = 7` — обычная запись в `__dict__` (у `property` без сеттера это был бы `AttributeError`).
4. `del a.heavy` — удаляет запись из `__dict__`, следующий доступ пересчитает значение. Это и есть «инвалидация».

Ограничения и ловушки:

- **Нужен `__dict__`.** Класс с `__slots__` без `'__dict__'` → `TypeError: No '__dict__' attribute on 'S' instance to cache 'p' property.` Добавь `'__dict__'` в `__slots__` — и всё работает (урок [Урок #4: \_\_slots\_\_ и почему специальные методы ищутся на типе](/directions/backend/lessons/slots-special-method-lookup/)).
- **Без лока с 3.12.** До 3.12 внутри был недокументированный `RLock`, но **один на свойство, а не на экземпляр** — все экземпляры класса стояли в одной очереди. В 3.12 его убрали. Я запустил 5 потоков на свежий экземпляр с медленным геттером: геттер выполнился 5 раз, в `__dict__` остался результат последнего. Геттер должен быть идемпотентным, иначе — свой лок.
- **Одно имя.** Тот же объект `cached_property` под двумя именами → `TypeError` в `__set_name__`. Присвоить его классу после создания (`A.x = cached_property(f)`) — `__set_name__` не вызовется, при доступе будет `TypeError ... without calling __set_name__`.
- **Нет зависимости от данных.** Значение не узнает, что поля, из которых оно посчитано, изменились. Инвалидация — только `del` или сброс `__dict__`.
- **Ссылка живёт столько же, сколько экземпляр** — в отличие от `lru_cache` на методе, утечки нет: экземпляр умер — значение ушло вместе с его `__dict__`.

## 3. `partial`: заморозка аргументов и склейка

`partial(func, *args, **kw)` — объект с полями `func`, `args`, `keywords`. При вызове — `func(*args, *call_args, **{**keywords, **call_kw})`: позиционные добавляются **справа**, именованные перекрываются вызовом.

**Склейка (flattening).** В `partial_new` (C): если `func` сам является `partial` (`PyObject_TypeCheck`, подклассы тоже) **и у него нет `__dict__`** (никто не ставил атрибуты), то новый объект берёт его `func` напрямую и сливает аргументы:

```py
p1 = partial(f, 1, d=5)
p2 = partial(p1, 2, d=6)
p2.func is f, p2.args, p2.keywords      # True, (1, 2), {'d': 6}

p = partial(f, 1); p.note = "x"         # появился __dict__
partial(p, 2).func is p                 # True — склейки уже нет, два уровня вызова
```

То есть цепочка `partial(partial(partial(f, ...)))` стоит один вызов, а не три — пока ты не повесил на промежуточный объект атрибуты. Это касается и `functools.update_wrapper(p, ...)`: он заполняет `p.__dict__`.

**`partial` и методы.** Коротко, как в уроке #23: до 3.13 у `partial` не было `__get__`, поэтому `partial`, положенный в класс атрибутом, не превращался в связанный метод — `self` не подставлялся. В 3.13 `__get__` появился, но пока только выдаёт `FutureWarning: functools.partial will be a method descriptor in future Python versions; wrap it in staticmethod()...`, в 3.14 `partial` — method descriptor: `C().m(2)` для `m = partial(f, 'X')` в 3.13 давал `('X', 2, ...)`, в 3.14 — `('X', <C object>, 2, ...)`. Код, которому нужно старое поведение, оборачивает в `staticmethod(partial(...))` — работает одинаково на всех трёх версиях.

**3.14: `Placeholder`.** Наконец можно заморозить не только левые аргументы: `partial(pow, Placeholder, 2)(5)` → `25`. Все `Placeholder` должны быть заполнены при вызове; как keyword `Placeholder` передавать нельзя.

`partial` против `lambda`: `partial` можно сериализовать `pickle`'ом (если `func` можно), у него есть интроспекция (`.func`, `.args`), и аргументы вычисляются **один раз при создании** — нет позднего связывания из урока [Урок #21: области видимости LEGB, замыкания и позднее связывание](/directions/backend/lessons/scopes-legb-closures-late-binding/). `[partial(print, i) for i in range(3)]` печатает 0, 1, 2, а лямбды — 2, 2, 2.

## 4. `singledispatch`: перегрузка по типу первого аргумента

```py
from collections.abc import Sequence

@singledispatch
def fmt(x): return "default"

@fmt.register                       # тип из аннотации (3.7+)
def _(x: int): return "int"

@fmt.register(Sequence)             # явный класс, в т.ч. ABC
def _(x): return "Sequence"

@fmt.register
def _(x: float | complex): return "number"   # union (3.11+)

fmt(True), fmt([1]), fmt("s"), fmt({})   # 'int', 'Sequence', 'Sequence', 'default'
```

Как устроено (`Lib/functools.py`, чистый Python):

- `registry` — `dict` класс → реализация; `object` → исходная функция.
- Обёртка вызывает `dispatch(args[0].__class__)`. **Только первый позиционный аргумент**: `fmt(x=1)` → `TypeError: fmt requires at least 1 positional argument`.
- `dispatch(cls)`: сначала `dispatch_cache` (`weakref.WeakKeyDictionary` — классы не удерживаются в памяти), потом точное совпадение в `registry`, потом `_find_impl`: строится MRO класса вместе с **подходящими ABC** (`_compose_mro`, учитывает и виртуальные подклассы через `register`/`__subclasshook__`), и берётся первый класс из MRO, для которого есть реализация. `bool` → `int` по MRO; `str` → `Sequence`, хотя `str` не наследует `Sequence` явно — он зарегистрирован в `collections.abc` как виртуальный подкласс.
- Если два ABC одинаково подходят и не упорядочены MRO — `RuntimeError: Ambiguous dispatch`.
- Регистрация ABC включает отслеживание `abc.get_cache_token()`: если кто-то потом сделает `SomeABC.register(cls)`, кэш диспетчеризации сбросится.
- При регистрации через аннотацию берётся **первая аннотация** из `get_type_hints(func)` — аннотируй именно первый параметр.

**`singledispatchmethod`** (3.8) — то же для методов: диспетчеризация по первому аргументу **после** `self`/`cls`. Можно комбинировать с `@classmethod` (`register` ставится над `@classmethod`):

```py
class Visitor:
    @singledispatchmethod
    def visit(self, node): return "generic"
    @visit.register
    def _(self, node: int): return "int"
    @visit.register
    @classmethod
    def _(cls, node: str): return "str-cls"
```

Зачем это senior'у: это открытая для расширения альтернатива цепочке `if isinstance(...)` — другой модуль может добавить реализацию для своего типа, не трогая исходную функцию (сериализаторы, форматтеры, visitor по AST). Цена — вызов через Python-обёртку и словарь; в горячем цикле по миллионам элементов `isinstance` бывает быстрее.

В ядре Odoo 19 (`odoo/orm`, `odoo/tools`, `odoo/http.py`, `base/models`) я `singledispatch` не нашёл — Odoo решает ту же задачу своим реестром и `_inherit`. Это не значит, что так и надо: во внешнем сервисе (FastAPI, конвертеры payload'ов) `singledispatch` — идиоматичный инструмент.

## 5. `itertools`: `groupby`, `batched`, `pairwise`

### `groupby` группирует только соседей

```py
data = [("a", 1), ("b", 2), ("a", 3)]
[(k, len(list(g))) for k, g in groupby(data, key=itemgetter(0))]
# [('a', 1), ('b', 1), ('a', 1)]   — 'a' дважды!
```

`groupby` — это не `GROUP BY`, а «разбей поток на **серии** одинаковых ключей». Он ленивый и однопроходный: держит текущий ключ и, когда ключ меняется, начинает новую группу. Нужна полная группировка — сначала `sorted(data, key=...)` **тем же ключом**, или `defaultdict(list)`.

Вторая ловушка — группа не самостоятельна: все группы читают **один и тот же нижележащий итератор**. Когда `groupby` продвигается к следующему ключу, предыдущая группа становится пустой («the previous group is no longer visible», документация):

```py
groups = list(groupby(sorted(data), key=itemgetter(0)))
[(k, list(g)) for k, g in groups]       # [('a', []), ('b', [])]   — всё потеряно

it = groupby("aaabbc")
k1, g1 = next(it); k2, g2 = next(it)
list(g1), list(g2)                      # [], ['b', 'b']
```

Правило: потребляй группу сразу или копируй: `{k: list(g) for k, g in groupby(...)}`.

### `batched` (3.12) и `strict` (3.13)

```py
list(batched("ABCDEFG", 3))          # [('A','B','C'), ('D','E','F'), ('G',)]
list(batched("ABCDEFG", 3, strict=True))
# 3.13+: ValueError: batched(): incomplete batch
# 3.12:  TypeError — параметра strict ещё нет
```

Элементы — кортежи, последний может быть короче. Это то же, что `split_every` в Odoo (урок #24), только в стандартной библиотеке и на C.

### `pairwise` (3.10)

`list(pairwise([1, 4, 9, 16]))` → `[(1, 4), (4, 9), (9, 16)]`; для одного элемента — пусто. Классика: разности соседних значений, проверка «интервалы не пересекаются» (`all(a.end <= b.start for a, b in pairwise(sorted_slots))`), переходы состояний. Работает на любом итераторе, не создавая срезов `lst[1:]`.

## 6. Odoo 19: где это живёт

### 6.1. `cached_property` вместо `lazy_property` и `reset_cached_properties`

`odoo/tools/func.py:32`: `lazy_property` теперь — подкласс `functools.cached_property`, который при создании выдаёт `DeprecationWarning: lazy_property is deprecated since Odoo 19, use functools.cached_property`. А инвалидация вынесена в функцию (строка 23):

```py
def reset_cached_properties(obj) -> None:
    """ Reset all cached properties on the instance `obj`. """
    cls = type(obj)
    obj_dict = vars(obj)
    for name in list(obj_dict):
        if isinstance(getattr(cls, name, None), functools.cached_property):
            del obj_dict[name]
```

Это ровно механика раздела 2: значения живут в `__dict__` экземпляра, «сброс» — удалить ключи, для которых на **классе** лежит `cached_property`. `list(obj_dict)` — чтобы не менять словарь во время итерации.

Где используется:

- `odoo/orm/environments.py:192–305`: у `Environment` через `@functools.cached_property` сделаны `registry`, `cache`, `user`, `company`, `companies`, `tz`, `lang` и др. У `Environment` нет `__slots__` — `__dict__` есть, всё работает. `Environment.clear()` (строка 354) вызывает `reset_cached_properties(self)`, а при записи `company_id`/`company_ids` в `res.users` (`res_users.py:630–638`) Odoo проходит по `self.env.transaction.envs` (тот самый `WeakSet` из урока #15) и сбрасывает их у всех `env` этого пользователя. Без этого `env.company` после смены компании вернул бы старое значение — классическая проблема «кэш без зависимостей».
- `odoo/orm/registry.py:555` и далее: `field_inverses`, `field_computed` — тяжёлые вычисления по всем моделям, а при перезагрузке моделей (`registry.py:416, 453, 544`) — `reset_cached_properties(self)`.
- `modules/module_graph.py`, `modules/module.py`, `orm/fields.py:780`, `http.py` (`Request`, строки 1376, 1385, 1984, 2000, 2833–2868).

Обрати внимание: и в Odoo, и в стандартной библиотеке лока нет — это нормально, потому что `Environment` и `Registry` при загрузке не делят между потоками неинициализированные значения, а повторный вызов геттера безвреден.

### 6.2. `ormcache`: свой `lru_cache` с явным ключом

`odoo/tools/cache.py:61` — `class ormcache`. Это ответ Odoo на ловушку «`lru_cache` на методе»:

- **Ключ задаётся явно** строками-выражениями: `@ormcache('model_name', 'mode')`. В `determine_key` (строка 123) по `signature(self.method)` собирается текст лямбды и превращается в функцию через `unsafe_eval` (строка 138):

```py
values = ['self._name', 'method', *self.args]
code = f"lambda {args}: ({''.join(a for arg in values for a in (arg, ','))})"
self.key = unsafe_eval(code, {'method': self.method})
# для @ormcache('model_name') получится примерно:
# lambda self, model_name, mode='read': (self._name, method, model_name,)
```

В ключе — `self._name` (строка), **а не `self`**: записи и окружение в кэш не попадают, поэтому утечки экземпляров, как у `lru_cache`, нет. Ключ — обычный кортеж, равенство по `==`, как в разделе 1. Генерация кода через `eval` один раз при декорировании — то же, что делает `dataclass`: быстрее, чем разбирать сигнатуру на каждый вызов.

- **Где хранится**: не в объекте-обёртке, а в реестре конкретной базы — `model.pool._Registry__caches[self.cache_name]`, это `LRU` фиксированного размера (`registry.py:52`, `_REGISTRY_CACHES`: `'default': 8192`, `'assets': 512`, `'groups': 64` и т.д.). Разные базы в одном процессе не делят кэш.
- **Инвалидация** — явная: `registry.clear_cache('default')` (строка 1021) очищает связанные контейнеры по `_CACHES_BY_KEY` и помечает `cache_invalidated`; в конце запроса реестр сигнализирует об этом через базу («Caches invalidated, signaling through the database», `registry.py:1179`), и другие воркеры сбрасывают свои копии.
- **Нехэшируемый ключ не роняет вызов**: `except TypeError` в `lookup` (строка 163) пишет warning `cache lookup error` и просто вызывает метод без кэша.
- Есть статистика — аналог `cache_info()`: `ormcache_counter` с `hit`/`miss`/`err`/`gen_time`, выводится по сигналу (`log_ormcache_stats`).
- В docstring предупреждение: метод под `ormcache` не должен возвращать recordset — курсор закроется. Это та же мысль: в кэше должны лежать значения, а не объекты, привязанные к транзакции.

Сам `lru_cache` в Odoo используется там, где ключ — простые значения и нет `self`: `misc.py:1334` `@lru_cache def babel_locale_parse(lang_code)`, `modules/module.py:278` `@staticmethod @functools.lru_cache(10_000) _get_manifest_from_addons(module)` (с комментарием «limit cache size because this may get called from any module with any input» — ограниченный размер против неограниченного роста). А `@functools.cache` на **локальной** функции внутри метода (`ir_attachment.py:553` `has_field_access`, `ir_ui_view.py:1353` `has_access`) — кэш живёт ровно один вызов внешнего метода и умирает вместе с замыканием: мемоизация без утечек и без инвалидации.

### 6.3. `partial` в ядре

- `http.py:190`: `ProxyFix = functools.partial(ProxyFix_, x_for=1, x_proto=1, x_host=1)` — «класс с настройками по умолчанию».
- `http.py:2364–2369`: `serve_func = functools.partial(self._serve_ir_http, rule, args)` — вызов собран заранее и передаётся в механизм повтора транзакции. То же в `service/model.py:150`: `retrying(partial(call_kw, recs, method, args, kw), env)` — `retrying` вызывает функцию без аргументов при каждой попытке.
- `http.py:947`: `endpoint = functools.partial(method)` + `functools.update_wrapper(endpoint, method)` — `partial` без аргументов как «копия функции» с собственным `__dict__`, чтобы повесить `routing`, не трогая оригинал. После `update_wrapper` у такого `partial` есть `__dict__` — и склейка из раздела 3 на нём уже не сработает.
- `orm/models.py:6267` в `grouped`: `browse = functools.partial(type(self), self.env, prefetch_ids=self._prefetch_ids)` — фабрика recordset'ов с общим prefetch.
- `orm/registry.py:738`: `post_init` кладёт `partial(func, *args, **kwargs)` в очередь отложенных вызовов.

### 6.4. Два `groupby` с одним именем

- `odoo.tools.groupby` (`misc.py:1206`) — **не** `itertools.groupby`: собирает `defaultdict(list)` и возвращает `groups.items()`; docstring прямо говорит: «aggregates all elements under the same key, not only consecutive elements». `BaseModel.grouped` (`models.py:6245`) — то же для recordset'ов, с пометкой «unlike itertools.groupby, does not care about input ordering, however the tradeoff is that it can not be lazy».
- `itertools.groupby` в Odoo используется **осознанно** для серий. `misc.py:845` в `stripped_sys_argv`: `longs, shorts = list(tuple(y) for _, y in itergroupby(strip_args, lambda x: x.startswith('--')))` — работает только потому, что выше `strip_args = sorted(...)`, а `'--...'` сортируется раньше `'-s'`: получаются ровно две серии. Убери `sorted` — распаковка в две переменные сломается.
- `ir_model.py:2598` при удалении данных модуля: `for model, items in itertools.groupby(unique(records_items), itemgetter(0))` — элементы идут в порядке `ir.model.data` по `id DESC`, без сортировки по модели. Одна модель может дать несколько пачек, и это нормально: важен порядок удаления (обратный порядку создания), а `groupby` только склеивает соседей в пакеты для `browse(ids).unlink()`. Здесь «группирует только соседей» — не баг, а свойство.

`batched` и `pairwise` в просмотренной части ядра 19.0 не используются — вместо `batched` исторически `split_every` (он принимает ещё `piece_maker`, например `list` или `set`).

## 7. Шпаргалка

| Инструмент | Механизм | Главная ловушка |
| --- | --- | --- |
| `lru_cache` / `cache` | C, `dict` и двусвязный список; ключ из `args`, `kwd_mark` и kwargs | `True`/`1.0` делят запись; порядок kwargs; `self` в ключе держит экземпляры |
| `cached_property` | non-data дескриптор, пишет в `instance.__dict__` | нет `__dict__` → `TypeError`; лока нет с 3.12; нет зависимостей |
| `partial` | `func`/`args`/`keywords`, склейка вложенных без `__dict__` | method descriptor в 3.14; `Placeholder` в 3.14 |
| `singledispatch` | `registry` и кэш `WeakKeyDictionary`, MRO с ABC | только первый позиционный аргумент; `Ambiguous dispatch` |
| `groupby` | серии одинаковых ключей, общий итератор | без сортировки — дубли групп; сохранённые группы пустые |
| `batched` | кортежи по `n` | `strict` только с 3.13 |
| `pairwise` | соседние пары | на коротком входе пусто |

## Практика

**Кэш с инвалидацией по экземпляру.** Напиши декоратор `per_instance_cache(maxsize=128)` для методов, который:

1. хранит отдельный `lru_cache` на каждый экземпляр (подсказка: создавай его лениво в `__get__` и клади в `instance.__dict__` под именем метода — тот же трюк, что у `cached_property`), чтобы после `del obj` объект реально умирал (проверь через `weakref.ref` + `gc.collect()`);
2. даёт `obj.method.cache_info()` и `obj.method.cache_clear()` только для этого экземпляра;
3. на классе со `__slots__` без `__dict__` падает с понятной ошибкой.

Затем сравни с `@lru_cache` на методе: покажи утечку, покажи, что `cache_clear()` у `lru_cache` чистит всё. В конце найди в своём Odoo-модуле одно место, где подходит `@ormcache`, и напиши ключ: какие аргументы туда идут, какие — нет, и в каком месте ты вызовешь `clear_cache`.

Результат: код, вывод проверок и ответ про `ormcache`.

## Вопросы для самопроверки

1. Из чего `lru_cache` собирает ключ? Почему `h(1)`, `h(1.0)`, `h(True)` дают два промаха и одно попадание, а `f(1)` и `f(x=1)` — разные записи? Что не так с `@lru_cache` на методе и как Odoo обходит это в `ormcache`?
2. Почему `cached_property` после первого обращения вообще не вызывает свой `__get__`? Что сломается со `__slots__` и в многопоточном коде с 3.12? Как устроен `reset_cached_properties` в Odoo 19 и зачем `Environment` его вызывает?
3. Чем `itertools.groupby` отличается от `odoo.tools.groupby` и от SQL `GROUP BY`? Почему `list(groupby(...))` теряет элементы? Как `singledispatch` выбирает реализацию для `bool`, если зарегистрированы `int` и `object`?

## Источники

- [Python docs: functools](https://docs.python.org/3/library/functools.html)
- [Python docs: itertools](https://docs.python.org/3/library/itertools.html)
- [What's New In Python 3.14 (partial как method descriptor, Placeholder)](https://docs.python.org/3/whatsnew/3.14.html)
- [PEP 443 — Single-dispatch generic functions](https://peps.python.org/pep-0443/)
- [CPython 3.13.5: Modules/\_functoolsmodule.c (partial\_new, lru\_cache\_make\_key, bounded\_lru\_cache\_wrapper)](https://github.com/python/cpython/blob/v3.13.5/Modules/_functoolsmodule.c)
- [CPython 3.13.5: Lib/functools.py (cached\_property, singledispatch, \_make\_key)](https://github.com/python/cpython/blob/v3.13.5/Lib/functools.py)
- [odoo/tools/func.py (ветка 19.0): reset\_cached\_properties, lazy\_property](https://github.com/odoo/odoo/blob/19.0/odoo/tools/func.py)
- [odoo/tools/cache.py (ветка 19.0): ormcache](https://github.com/odoo/odoo/blob/19.0/odoo/tools/cache.py)
- [odoo/tools/misc.py (ветка 19.0): groupby, stripped\_sys\_argv, babel\_locale\_parse](https://github.com/odoo/odoo/blob/19.0/odoo/tools/misc.py)
- [odoo/orm/environments.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/orm/environments.py)
- [odoo/orm/registry.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py)
- [odoo/http.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/http.py)
- [odoo/addons/base/models/ir\_model.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_model.py)
