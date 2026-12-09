---
title: Свой контейнер и протоколы collections.abc
slug: custom-container-collections-abc
direction: backend
module: python-data-model
order: 60
level: advanced
kind: lesson
est_minutes: 25
summary: Протоколы Python как набор слотов, что добавляет collections.abc, как собрать свой Sequence и почему опасно наследоваться от dict.
outcomes:
- Протокол как набор слотов, а не интерфейс
- Mixin-методы collections.abc
- Свой Sequence на практике
- Ловушка наследования от dict
prerequisites: []
tags:
- python
- collections-abc
- protocols
- containers
applies_to:
- python-3.13
- odoo-19
sources:
- title: collections.abc — Abstract Base Classes for Containers
  url: https://docs.python.org/3/library/collections.abc.html
- title: abc — Abstract Base Classes
  url: https://docs.python.org/3/library/abc.html
- title: 'Data model: emulating container types'
  url: https://docs.python.org/3/reference/datamodel.html#emulating-container-types
- title: collections.UserDict
  url: https://docs.python.org/3/library/collections.html#collections.UserDict
- title: PEP 3119 — Introducing Abstract Base Classes
  url: https://peps.python.org/pep-3119/
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
status: published
updated: 2026-12-09
lang: ru
---

Это последняя тема модуля 1.1. В уроке #4 мы выяснили, что специальные методы ищутся на типе через C-слоты, в уроке #5 разобрали контракт `__hash__`/`__eq__`. Сегодня соберём из этих кирпичей **свой контейнер**: что именно интерпретатор вызывает, когда ты пишешь `for x in obj`, `x in obj`, `len(obj)`, `obj[i]`, и зачем нужен модуль `collections.abc`. Главный вопрос на собеседовании здесь звучит так: «чем протокол отличается от ABC и почему наследоваться от `dict` — плохая идея». В Odoo ответ на него лежит прямо в `odoo/tools/misc.py`.

## 1. Протокол — это набор слотов, а не интерфейс

В Python нет ключевого слова `interface`. Объект «является последовательностью», если у его **типа** заполнены нужные слоты. Что делает интерпретатор:

- `len(obj)` → слот `sq_length`/`mp_length`, то есть `type(obj).__len__`. Результат обязан быть целым `>= 0`, иначе `ValueError`/`TypeError`.
- `obj[k]` → `mp_subscript`, то есть `__getitem__(k)`. Ключ передаётся как есть: для `obj[1:3]` придёт объект `slice(1, 3, None)`, и разбирать его — твоя работа.
- `iter(obj)` → сначала `__iter__`. Если его нет, но есть `__getitem__`, CPython создаёт встроенный «итератор последовательности», который вызывает `obj[0]`, `obj[1]`, … до первого `IndexError`. Это **старый протокол последовательности**, он жив до сих пор.
- `x in obj` → `__contains__`; если его нет — линейный обход через итерацию (а значит, возможно, через тот же `__getitem__`).
- `bool(obj)` → `__bool__`; если нет — `__len__() != 0`; если нет и его — `True`.
- `reversed(obj)` → `__reversed__`; если нет — нужен `__len__` + `__getitem__`.

```py
class Old:
    def __getitem__(self, i):
        if i >= 3:
            raise IndexError(i)
        return i * 10

o = Old()
print(list(o))      # [0, 10, 20] — итерация через __getitem__
print(20 in o)      # True — __contains__ нет, линейный обход
```

Чтобы явно **запретить** такой откат, атрибуту ставят `None`: `__iter__ = None` делает класс неитерируемым, даже если у него есть `__getitem__` (`TypeError: 'X' object is not iterable`). Тот же приём, что `__hash__ = None` из урока #5.

## 2. Что добавляет `collections.abc`

ABC (abstract base class) — это класс с метаклассом `ABCMeta`. Он даёт три вещи.

**1) Абстрактные методы.** `ABCMeta` при создании класса собирает имена методов с `@abstractmethod`, которые ещё не реализованы, в `cls.__abstractmethods__`. `object.__new__` проверяет это множество и, если оно не пустое, бросает `TypeError: Can't instantiate abstract class ...`. Ошибка возникает **при создании экземпляра**, а не при определении класса.

**2) Mixin-методы.** Реализуешь несколько абстрактных — остальное получаешь даром:

| ABC | Обязан реализовать | Получаешь бесплатно |
| --- | --- | --- |
| `Sequence` | `__getitem__`, `__len__` | `__contains__`, `__iter__`, `__reversed__`, `index`, `count` |
| `Mapping` | `__getitem__`, `__iter__`, `__len__` | `__contains__`, `keys`, `items`, `values`, `get`, `__eq__`, `__ne__` |
| `MutableMapping` | • `__setitem__`, `__delitem__` | • `pop`, `popitem`, `clear`, `update`, `setdefault` |
| `Set` | `__contains__`, `__iter__`, `__len__` | сравнения, `&`, `\|`, `-`, `^`, `isdisjoint` |
| `MutableSet` | • `add`, `discard` | • `remove`, `pop`, `clear`, `\|=`, `&=`, `-=` |

Важно: mixin-методы **общие и медленные**. `Sequence.__contains__` — это цикл по `__iter__`, а `Sequence.__iter__` — цикл `self[i]` до `IndexError`. Если у тебя есть быстрый способ (индекс, хеш-таблица) — переопредели.

**3) Проверка `isinstance`/`issubclass`.** И вот здесь главный подвох. Есть два механизма:

- **Структурная проверка через `__subclasshook__`.** Она есть только у «однометодных» ABC: `Iterable`, `Iterator`, `Sized`, `Container`, `Hashable`, `Callable`, `Reversible`, `Collection`, `Awaitable` и т.п. Хук проходит по MRO класса и ищет нужный метод в `__dict__`; если нашёл `None` — ответ «нет». Поэтому любой класс с `__len__` — это `Sized`, без всякого наследования.
- **Номинальная проверка.** У `Sequence`, `Mapping`, `Set` хука нет. `isinstance(x, Sequence)` истинно, только если класс **унаследован** от `Sequence` или **зарегистрирован** через `Sequence.register(cls)` (так модуль сам регистрирует встроенные типы: `tuple`, `str`, `range` — как `Sequence`, `list` — как `MutableSequence`, `dict` — как `MutableMapping`). Почему так: одинаковые имена методов не гарантируют одинаковую семантику — `__getitem__` у словаря и у списка значат разное.

Два неочевидных следствия:

- Класс `Old` выше **итерируется**, но `isinstance(Old(), Iterable)` — `False`: хук ищет `__iter__`, а `iter()` умеет откатываться к `__getitem__`. Документация прямо говорит: единственный надёжный способ проверить итерируемость — вызвать `iter(obj)`.
- `register()` создаёт **виртуальный подкласс**: `isinstance` вернёт `True`, но никаких mixin-методов класс не получит и ABC не проверит, что абстрактные методы вообще есть. Результаты проверок `ABCMeta` кэширует в слабых множествах (`_abc_cache`, `_abc_negative_cache`); вызов `register` инвалидирует отрицательный кэш.

## 3. Свой Sequence на практике

```py
from collections.abc import Sequence

class Ids(Sequence):
    __slots__ = ('_ids',)

    def __init__(self, ids):
        self._ids = tuple(ids)

    def __len__(self):
        return len(self._ids)

    def __getitem__(self, i):
        if isinstance(i, slice):
            return type(self)(self._ids[i])   # срез — тот же тип, как у recordset
        return self._ids[i]                   # int, отрицательные индексы, IndexError — от tuple

s = Ids([5, 7, 9])
print(7 in s, list(reversed(s)), s.index(9), s.count(5))  # True [9, 7, 5] 2 1
print(list(s[1:]))                                        # [7, 9]
print(Ids([1]) == Ids([1]))                               # False!
```

Последняя строка — связь с уроком #5. `Sequence` **не** определяет `__eq__`, поэтому сравнение идёт по идентичности, а хеш остаётся `object.__hash__`. Хочешь равенство по значению — пиши `__eq__` и `__hash__` сам. А вот `Mapping` и `Set` определяют `__eq__`, поэтому у твоего наследника `Mapping` сразу `__hash__ = None` — ровно та история с `Environment` из прошлого урока.

Ещё два правила для `__getitem__`: при выходе за границы бросай **`IndexError`** (по нему останавливается старый протокол итерации и mixin `__iter__`), а для отсутствующего ключа маппинга — **`KeyError`** (на нём построены `get` и `__contains__` из `Mapping`). Для разбора среза с шагом и отрицательными границами есть `slice.indices(len(self))`.

## 4. Ловушка: наследование от `dict`

```py
class Lower(dict):
    def __setitem__(self, k, v):
        super().__setitem__(k.lower(), v)

d = Lower(A=1)          # __init__ не вызвал наш __setitem__
d['B'] = 2
d.update(C=3)           # и update тоже
d.setdefault('D', 4)    # и setdefault
print(d)                # {'A': 1, 'b': 2, 'C': 3, 'D': 4}
```

Почему: методы `dict` написаны на C и работают с хеш-таблицей напрямую, без поиска `__setitem__` по MRO — так быстрее, и это осознанное решение CPython. Переопределённый метод видят только операции, которые идут через слот типа (`d[k] = v`). Аналогично `dict.get` не вызывает твой `__getitem__`. Единственный хук, который `dict` честно вызывает у подкласса, — `__missing__` (из `dict.__getitem__`; на нём построен `defaultdict`).

Правильные варианты:

- `collections.abc.MutableMapping` поверх внутреннего `dict`: реализуешь пять методов, а `update`, `setdefault`, `pop` из mixin-ов вызывают **твои** `__setitem__`/`__getitem__`.
- `collections.UserDict` — то же самое, но уже готовое, данные лежат в `self.data`.
- Наследоваться от `dict` стоит, только если нужна скорость C-словаря и ты переопределяешь **все** нужные методы или только `__missing__`.

## 5. Мост к Odoo

**Recordset — это контейнер, собранный руками.** Открой `odoo/orm/models.py` (ветка 19.0), класс `BaseModel`:

- `__len__` → `len(self._ids)`; `__bool__` → `True if self._ids else False` (быстрая версия; без него сработал бы откат на `__len__`).
- `__iter__` и `__reversed__` — генераторы, которые отдают записи по одной и для больших наборов режут `ids` пачками по `PREFETCH_MAX`, сохраняя общий набор для prefetch.
- `__getitem__` разбирает тип ключа: `str` → значение поля через `self._fields[key].__get__(self)` (дескриптор из уроков #1–#2), `slice` → `self.browse(self._ids[key])` (новый recordset, как наш `Ids`), `int` → одна запись.
- `__contains__` перегружен двумя смыслами: запись той же модели → `item.id in self._ids`, строка → `item in self._fields` («есть ли такое поле»), запись другой модели → `TypeError`.

`BaseModel` не наследуется от `collections.abc.Sequence`: протокол реализован вручную, потому что семантика другая (срез возвращает recordset, строковый ключ читает поле, `+` — конкатенация, `|` — объединение без дублей).

**Маппинги в ядре сделаны через ABC.** `Registry(Mapping[str, type[BaseModel]])` в `odoo/orm/registry.py` реализует только `__len__`, `__iter__`, `__getitem__` — а `registry.get(...)`, `'res.partner' in registry`, `registry.items()` дают mixin-ы. Так же сделаны `Environment(Mapping)` (урок #5) и `RecordCache(Mapping)` в `models.py`, а `OrderedSet(MutableSet)` в `odoo/tools/misc.py` хранит элементы в `dict.fromkeys(...)` и получает `|`, `&`, `-`, `remove`, `pop` из mixin-ов.

**А вот `frozendict` наследуется от `dict`** — и это иллюстрация раздела 4. Раз C-методы не ходят через `__setitem__`, Odoo запрещает **каждый** изменяющий метод по отдельности: `__setitem__`, `__delitem__`, `clear`, `pop`, `popitem`, `setdefault`, `update`. Забыть один — и контекст стал бы изменяемым. Обратная сторона той же медали: `frozendict(a=1)` вообще удаётся создать именно потому, что `dict.__init__` не вызывает переопределённый `__setitem__`. Рядом лежит `Collector(dict)` — переопределяет только `__getitem__` (`self.get(key, ())`), и это работает, потому что ему нужно поведение лишь операции `c[key]`.

## 6. Практика

1. **Ловушка dict.** Повтори пример `Lower` и убедись, что `update`/`setdefault`/`__init__` обходят `__setitem__`. Перепиши его как `LowerDict(MutableMapping)` и проверь, что все пути ведут через твой `__setitem__`. Почему у `LowerDict` `hash()` падает?
2. **Свой Sequence.** Доработай `Ids`: срез с шагом (`s[::-1]`), `__eq__` и `__hash__` по значению (контракт урока #5), быстрый `__contains__` через `frozenset`. Сравни `timeit` для `x in s` до и после на 100 000 элементов.
3. **Odoo shell.** Выполни и объясни каждый результат: `import collections.abc as abc`; `isinstance(env.registry, abc.Mapping)`; `isinstance(env['res.partner'], abc.Sequence)`; `isinstance(env['res.partner'], abc.Sized)`; `'name' in env['res.partner']`; `env['res.partner'].search([], limit=5)[1:3]`.

## 7. Вопросы для самопроверки

1. Какой минимум нужно реализовать, чтобы объект поддерживал `for`, `in` и `len`? Опиши, как Python откатывается, если `__iter__` или `__contains__` нет, и почему `isinstance(obj, Iterable)` может вернуть `False` для итерируемого объекта.
2. Чем отличается наследование от `collections.abc.Sequence`, `Sequence.register(cls)` и просто реализация нужных методов? Почему `isinstance(x, Sized)` структурный, а `isinstance(x, Mapping)` — нет?
3. Почему переопределить `__setitem__` в подклассе `dict` недостаточно, чтобы контролировать все записи? Что выбрать вместо этого и как с этой проблемой справился `frozendict` в Odoo?

## Источники

- [collections.abc — Abstract Base Classes for Containers](https://docs.python.org/3/library/collections.abc.html) (таблица mixin-методов и замечание про `iter()`)
- [abc — Abstract Base Classes](https://docs.python.org/3/library/abc.html) (`register`, `__subclasshook__`, `__abstractmethods__`)
- [Data model: emulating container types](https://docs.python.org/3/reference/datamodel.html#emulating-container-types)
- [collections.UserDict](https://docs.python.org/3/library/collections.html#collections.UserDict)
- [PEP 3119 — Introducing Abstract Base Classes](https://peps.python.org/pep-3119/)
- [odoo/orm/models.py](https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py), [odoo/orm/registry.py](https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py), [odoo/tools/misc.py](https://github.com/odoo/odoo/blob/19.0/odoo/tools/misc.py) (ветка 19.0)
- Fluent Python, 2-е изд., Лучано Рамальо — глава 12 «Special Methods for Sequences» и глава 13 «Interfaces, Protocols, and ABCs»
