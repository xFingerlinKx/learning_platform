---
title: Контракт __hash__ и __eq__, неизменяемые объекты
slug: hash-eq-contract-immutable-objects
direction: backend
module: python-data-model
order: 50
level: advanced
kind: lesson
est_minutes: 25
summary: Как dict ищет ключ, как правильно писать __eq__ и __hash__, чем опасен изменяемый ключ и как устроены неизменяемые объекты.
outcomes:
- Как dict ищет ключ и роль хешей
- Правила согласованности __eq__ и __hash__
- Ловушка изменяемого ключа
- Неизменяемые объекты и Environment в Odoo
prerequisites: []
tags:
- python
- hash
- eq
- immutability
applies_to:
- python-3.13
- odoo-19
sources:
- title: 'Data model: object.__hash__'
  url: https://docs.python.org/3/reference/datamodel.html#object.__hash__
- title: 'Data model: rich comparison methods'
  url: https://docs.python.org/3/reference/datamodel.html#object.__lt__
- title: dataclasses — frozen, eq, unsafe_hash
  url: https://docs.python.org/3/library/dataclasses.html
- title: Hashing of numeric types
  url: https://docs.python.org/3/library/stdtypes.html#hashing-of-numeric-types
- title: PEP 456 — Secure and interchangeable hash algorithm
  url: https://peps.python.org/pep-0456/
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
status: published
updated: 2026-12-09
lang: ru
---

В предыдущем уроке мы выяснили, что специальные методы ищутся на типе. Сегодня два самых «бытовых» из них: `__eq__` и `__hash__`. Они решают, может ли объект быть ключом словаря или элементом множества и найдётся ли он там потом. Ошибка в этой паре не падает с исключением, а тихо теряет данные, поэтому её так любят спрашивать на собеседованиях. Во второй половине разберём, как сделать объект неизменяемым и где у этого в Python границы. В Odoo ты пользуешься всем этим каждый день: `record in records`, `set(records)`, `env.context` и `ormcache` работают ровно на этом контракте.

## 1. Как dict на самом деле ищет ключ

`dict` и `set` в CPython — хеш-таблицы с открытой адресацией. Каждая запись хранит три вещи: **хеш ключа, сам ключ и значение**. Важная деталь: хеш считается один раз, при вставке, и дальше лежит в записи готовым.

Поиск `d[k]` идёт так:

1. Вычислить `hash(k)` (через C-слот `tp_hash` типа, урок #4).
2. По младшим битам хеша выбрать слот; если он занят — идти дальше по последовательности проб.
3. Для каждой непустой записи: если `entry.key is k` — нашли (самая дешёвая проверка).
4. Иначе если `entry.hash == hash(k)` и `entry.key == k` — нашли. `__eq__` зовётся только для записей с совпавшим хешем.
5. Пустой слот — ключа нет.

Отсюда следует контракт из документации (Data model, `object.__hash__`):

- **Если `a == b`, то обязательно `hash(a) == hash(b)`.** Иначе равный объект просто попадёт в другой слот, и шаг 4 до него не дойдёт.
- Обратное не нужно: одинаковые хеши у неравных объектов — это коллизия, она только замедляет поиск.
- Хеш объекта не должен меняться, пока объект лежит в `dict` или `set`. Таблица запомнила старый хеш и ищет по нему.

Практическое правило: **хеш считают только из тех полей, которые участвуют в `__eq__`**, и только из неизменяемых.

## 2. Что Python делает за тебя

- У `object` равенство — это идентичность (`a == b` значит `a is b`), а хеш выводится из адреса объекта. Контракт выполнен автоматически.
- Если в теле класса определить `__eq__`, но не определить `__hash__`, то `type.__new__` сам выставит `__hash__ = None`. Объект станет **unhashable**: `hash(obj)` и `{obj}` дадут `TypeError: unhashable type`. Это защита: Python не знает, как согласовать твой новый `__eq__` с хешем, и запрещает использовать объект как ключ.
- Это действует и при наследовании: подкласс, который переопределил только `__eq__`, теряет хеш родителя. Вернуть его можно явно: `__hash__ = Base.__hash__` в теле класса.
- Если объект не должен быть хешируемым (изменяемый контейнер), пиши `__hash__ = None` явно. Так сделаны `list`, `dict` и `set`.

```py
class A:
    def __eq__(self, other):
        return True

print(A.__hash__)   # None
hash(A())           # TypeError: unhashable type: 'A'
```

## 3. Хеши чисел и строк

- `hash(1) == hash(1.0) == hash(True) == 1`. Так требует контракт, ведь `1 == 1.0 == True`. Поэтому `{1: 'a', 1.0: 'b', True: 'c'}` — словарь из одного ключа.
- Для `int` на 64-битной сборке хеш — это остаток от деления на простое число `2**61 - 1` (см. `sys.hash_info.modulus`). Для `float`, `Fraction` и `Decimal` формула подобрана так, чтобы равные числа разных типов давали один хеш.
- `hash(-1) == -2`. В C-API `-1` из `tp_hash` означает «произошла ошибка», поэтому хеш `-1` никогда не возвращается.
- Строки и байты хешируются алгоритмом SipHash (в 3.11+ — SipHash-1-3, `sys.hash_info.algorithm`) со случайным ключом, который выбирается при старте процесса. Это защита от атаки hash flooding: без соли злоумышленник может прислать в JSON тысячи ключей с одним хешем, и разбор запроса станет квадратичным. Отсюда два следствия: порядок обхода `set` строк меняется между запусками, а хеш строки нельзя сохранять в БД или передавать между процессами (`PYTHONHASHSEED` фиксирует соль, но только для отладки).

## 4. Ловушка изменяемого ключа

Сломаем контракт по третьему пункту: хеш меняется, пока объект лежит в словаре.

```py
class K:
    def __init__(self, v):
        self.v = v
    def __eq__(self, other):
        return isinstance(other, K) and self.v == other.v
    def __hash__(self):
        return hash(self.v)

k = K(1)
d = {k: 'a'}
k.v = 2

print(k in d)      # False: ищем по хешу 2, а запись лежит в слоте хеша 1
print(K(1) in d)   # False: слот тот, хеш совпал, но K(1) != k (теперь v=2)
print(K(2) in d)   # False: хеш 2 ведёт не в тот слот
print(list(d))     # [<K object>] — ключ в словаре есть, но найти его нельзя
```

Это и есть «тихая потеря данных»: никакого исключения, просто запись становится недостижимой. Ровно поэтому `list` нельзя положить в `set`.

Обратный пример — шаг `is` из алгоритма поиска:

```py
nan = float('nan')
print(nan == nan)            # False
print(nan in {nan: 1})       # True: сработала проверка is
print(float('nan') in {nan: 1})  # False: другой объект, а == всегда False
```

## 5. Как правильно писать `__eq__` и `__hash__`

```py
class Money:
    __slots__ = ('_amount', '_currency')

    def __init__(self, amount, currency):
        object.__setattr__(self, '_amount', amount)
        object.__setattr__(self, '_currency', currency)

    def __setattr__(self, name, value):
        raise AttributeError('Money is immutable')

    def __eq__(self, other):
        if not isinstance(other, Money):
            return NotImplemented
        return (self._amount, self._currency) == (other._amount, other._currency)

    def __hash__(self):
        return hash((self._amount, self._currency))
```

Что здесь важно:

- Для чужого типа возвращаем `NotImplemented`, а не `False`. Тогда Python попробует отражённую операцию `other.__eq__(self)`, и только если оба вернут `NotImplemented`, сравнит по идентичности. `False` обрывает эту цепочку и ломает сравнение с типами, которые умеют сравниваться с твоим.
- `__ne__` писать не нужно: в Python 3 он по умолчанию инвертирует результат `__eq__`.
- Хеш — `hash` от кортежа тех же полей, что в `__eq__`. Кортеж сам аккуратно смешивает хеши элементов.
- `isinstance` против `type(self) is type(other)`: с `isinstance` подкласс считается равным родителю. Это нормально, пока подкласс не добавляет полей в сравнение; иначе получишь несимметричное равенство.

## 6. Неизменяемые объекты

Хешируемость почти всегда идёт вместе с неизменяемостью, потому что хеш не должен меняться. Варианты в Python:

- Встроенные: `tuple`, `frozenset`, `str`, `bytes`, числа. `types.MappingProxyType(d)` даёт read-only вид на словарь.
- `typing.NamedTuple` / `collections.namedtuple` — подкласс `tuple`, неизменяемость на уровне C.
- `@dataclass(frozen=True)` — генерирует `__setattr__` и `__delattr__`, которые бросают `FrozenInstanceError`. Свой `__init__` он при этом пишет через `object.__setattr__`, иначе не смог бы заполнить поля.
- Свой класс со `__slots__` и запрещающим `__setattr__`, как `Money` выше.

Правила хеша у dataclass стоит знать наизусть:

| Параметры | Что будет с `__hash__` |
| --- | --- |
| `eq=True` (по умолчанию), `frozen=False` | `__hash__ = None`: объект unhashable |
| `eq=True, frozen=True` | генерируется хеш из полей |
| `unsafe_hash=True` | хеш генерируется даже для изменяемого класса (на твой страх и риск) |
| `eq=False` | наследуется `object.__hash__` (по идентичности) |

Две границы, о которых спрашивают на собеседовании:

1. **Неизменяемость поверхностная.** `@dataclass(frozen=True) class F: tags: list` — поле нельзя переприсвоить, но `f.tags.append(...)` работает, а `hash(f)` падает с `TypeError: unhashable type: 'list'`, потому что сгенерированный хеш берёт `hash` от кортежа полей. Для настоящей неизменяемости поля тоже должны быть неизменяемыми (`tuple`, `frozenset`).
2. **В Python неизменяемость — соглашение.** `object.__setattr__(frozen_obj, 'x', 42)` обходит любой `__setattr__` на Python-уровне. Защищено только то, что неизменяемо на уровне C (`tuple`, `str`, `int`).

## 7. Мост к Odoo

Открой `odoo/orm/models.py` (ветка 19.0) и найди у `BaseModel` эти методы:

```py
def __eq__(self, other):
    """ Test whether two recordsets are equivalent (up to reordering). """
    try:
        return self._name == other._name and set(self._ids) == set(other._ids)
    except AttributeError:
        if other:
            warnings.warn(...)
    return NotImplemented

def __hash__(self):
    return hash((self._name, frozenset(self._ids)))
```

- Равенство recordset — по модели и **множеству** id: порядок и дубли не важны, `browse([1, 2]) == browse([2, 1, 1])`. Хеш построен из тех же данных (`frozenset`), поэтому контракт выполнен.
- Для «чужого» объекта возвращается `NotImplemented` — ровно правило из раздела 5.
- Recordset можно класть в `set` и делать ключом словаря, потому что `_ids` никогда не меняется после создания: `|`, `-`, `filtered`, `sorted` возвращают новый recordset. Это неизменяемость по соглашению плюс `__slots__` из урока #4.

`odoo/orm/environments.py`:

```py
class Environment(Mapping[str, "BaseModel"]):
    def __eq__(self, other):
        return self is other

    def __ne__(self, other):
        return self is not other

    def __hash__(self):
        return object.__hash__(self)
```

Хороший пример раздела 2: `collections.abc.Mapping` определяет `__eq__`, поэтому у него `__hash__ = None`, и любой наследник Mapping становится unhashable. Odoo явно возвращает равенство по идентичности и `object.__hash__`, чтобы окружения можно было использовать как ключи (например, в кэшах).

Ещё три места:

- `env.context` — это `odoo.tools.frozendict`: подкласс `dict` с `__slots__ = ()`, у которого `__setitem__`, `update`, `pop` и прочие бросают `NotImplementedError`, а `__hash__` считается через `frozenset` пар. Поэтому контекст меняют только через `with_context()`, которое создаёт новое окружение. Граница из раздела 6 здесь тоже видна: `dict.__setitem__(env.context, 'k', 1)` защиту обойдёт.
- `@tools.ormcache('param')` строит ключ кэша из аргументов, поэтому аргументы должны быть хешируемыми. Передашь список — получишь `TypeError: unhashable type`.
- `NewId` в `odoo/orm/identifiers.py` считает хеш один раз в `__init__` (`hash(origin or ref or id(self))`) и хранит его в слоте — так хеш гарантированно не изменится за время жизни объекта.

## 8. Практика

1. **Потеря ключа.** Воспроизведи пример `K` из раздела 4. Затем сделай класс `K` корректным двумя способами: через `@dataclass(frozen=True)` и через `__slots__` с запрещающим `__setattr__`. Проверь, что изменение после вставки теперь невозможно.
2. **Money.** Реализуй `Money(amount: Decimal, currency: str)` как frozen dataclass. Проверь: `Money(Decimal('1.0'), 'EUR') == Money(Decimal('1.00'), 'EUR')` и их хеши (почему они равны?). Добавь `__add__` с `NotImplemented` для разных валют. Затем унаследуй `TaxedMoney` с собственным `__eq__` и посмотри, что стало с `hash`.
3. **Odoo.** В `odoo-bin shell` выполни и объясни каждый результат: `P = env['res.partner']`, `{P.browse([1, 2]): 'x'}[P.browse([2, 1])]`, `P.browse(1) == 1`, `hash(env) == hash(env(context={}))`, `env.context['x'] = 1`.

## 9. Вопросы для самопроверки

1. Как `dict` использует `__hash__` и `__eq__` при поиске ключа? Сформулируй контракт между ними и объясни, что конкретно ломается, если его нарушить (и почему исключения при этом нет).
2. Почему класс, в котором определён только `__eq__`, становится unhashable? Как с этим столкнулся `Environment` в Odoo и как его починили?
3. Как сделать объект неизменяемым в Python? Назови минимум три способа и две границы этой неизменяемости.

## Источники

- [Data model: object.\_\_hash\_\_](https://docs.python.org/3/reference/datamodel.html#object.__hash__) (документация Python)
- [Data model: rich comparison methods](https://docs.python.org/3/reference/datamodel.html#object.__lt__) — про `NotImplemented` и `__ne__`
- [dataclasses — frozen, eq, unsafe\_hash](https://docs.python.org/3/library/dataclasses.html)
- [Hashing of numeric types](https://docs.python.org/3/library/stdtypes.html#hashing-of-numeric-types)
- [PEP 456 — Secure and interchangeable hash algorithm](https://peps.python.org/pep-0456/)
- [odoo/orm/models.py](https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py), [odoo/orm/environments.py](https://github.com/odoo/odoo/blob/19.0/odoo/orm/environments.py), [odoo/tools/misc.py](https://github.com/odoo/odoo/blob/19.0/odoo/tools/misc.py) (ветка 19.0)
- Fluent Python, 2-е изд., Лучано Рамальо — глава 3 «Dictionaries and Sets» (раздел о хешируемости) и глава 5 «Data Class Builders»
