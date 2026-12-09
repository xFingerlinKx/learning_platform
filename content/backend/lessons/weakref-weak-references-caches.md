---
title: 'weakref: слабые ссылки и кэши без утечек'
slug: weakref-weak-references-caches
direction: backend
module: cpython-internals
order: 150
level: advanced
kind: lesson
est_minutes: 30
summary: 'Слабые ссылки в CPython: как они устроены, кому разрешены, callback и proxy, WeakValueDictionary, WeakMethod и finalize.'
outcomes:
- Ссылка, которая не держит объект
- Какие объекты поддерживают weakref
- WeakValueDictionary и WeakSet
- WeakMethod, finalize и кэши без утечек
prerequisites: []
tags:
- cpython
- weakref
- cache
- memory
applies_to:
- python-3.13
- odoo-19
sources:
- title: weakref — Weak references
  url: https://docs.python.org/3/library/weakref.html
- title: Weak Reference Objects (C API)
  url: https://docs.python.org/3/c-api/weakref.html
- title: Weak Reference Support в расширяемых типах
  url: https://docs.python.org/3/extending/newtypes.html#weak-reference-support
- title: PEP 442 – Safe Object Finalization
  url: https://peps.python.org/pep-0442/
- title: odoo/orm/environments.py (ветка 19.0)
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/environments.py
status: published
updated: 2026-12-09
lang: ru
---

В уроках [Урок #13: PyObject и счётчик ссылок](/directions/backend/lessons/pyobject-reference-counting/) и [Урок #14: циклический сборщик мусора](/directions/backend/lessons/cyclic-garbage-collector/) объект жил, пока на него указывала хотя бы одна сильная ссылка — или пока его держал цикл, который циклический GC ещё не обошёл. Сегодня разберём ссылку, которая **смотрит на объект, но не мешает ему умереть**: `weakref`. Это и есть правильный способ держать кэш без утечки, и именно так Odoo 19 хранит набор `Environment` у транзакции.

## 1. Ссылка, которая не держит объект

Сильная ссылка — это обычное имя, элемент списка, значение в словаре, атрибут: она увеличивает счётчик ссылок. Слабая ссылка счётчик **не увеличивает**. Пока объект жив, вызов слабой ссылки возвращает его; когда объект уничтожен — `None`.

```py
import weakref

class Image:
    def __init__(self, name):
        self.name = name

img = Image("big.png")
wr = weakref.ref(img)
print(wr())          # <Image ...>  — объект ещё жив
del img
print(wr())          # None         — объекта уже нет
```

Документация называет объект, на который смотрит слабая ссылка, *referent*. Типичная задача: кэш «имя → большой объект». Обычный `dict` сам по себе удержит картинку в памяти, даже когда все остальные про неё забыли. `WeakValueDictionary` эту ссылку не считает.

Важно: слабая ссылка не «убивает» объект. Если где-то ещё есть сильная ссылка (в том числе цикл, который GC ещё не собрал), `wr()` вернёт объект. В практикуме урока #14 именно поэтому после `del a, b` слабая ссылка на узел цикла ещё была жива — пока не вызвали `gc.collect()`.

## 2. Как это устроено в CPython

Чтобы на объект можно было создать слабую ссылку, у его типа должен быть список слабых ссылок. Исторически это поле по смещению `tp_weaklistoffset` в экземпляре. Начиная с 3.12 обычные классы и рекомендуемый путь для C-типов используют флаг `Py_TPFLAGS_MANAGED_WEAKREF`: голова списка лежит в pre-header объекта (рядом с управляемым `__dict__`), а `tp_weaklistoffset` выставляется в служебное значение. Снаружи это выглядит как атрибут `__weakref__`.

Каждая слабая ссылка — это отдельный объект `PyWeakReference`. В нём хранятся:

- указатель на referent (после смерти объекта туда записывают `None`);
- необязательный callback;
- кэш хеша (чтобы мёртвую ссылку всё ещё можно было использовать как ключ словаря, если хеш уже считали при жизни);
- связи `wr_prev` / `wr_next` — двусвязный список всех слабых ссылок на этот же объект, якорь которого висит на самом объекте.

Поэтому найти все слабые ссылки на объект — это пройти список, а не искать по всей куче. Проверить снаружи можно через `weakref.getweakrefcount(obj)` и `weakref.getweakrefs(obj)`.

Тонкость, которую стоит помнить на собеседовании: `weakref.ref(obj)` без callback **не обязан** создавать новый объект. Если ссылка без callback уже есть, CPython может вернуть ту же самую. С callback всегда получается отдельный объект: каждому callback нужно своё место в списке.

Когда счётчик ссылок падает до нуля, `tp_dealloc` вызывает `PyObject_ClearWeakRefs`. Функция помечает все слабые ссылки как мёртвые и вызывает их callback — от самого свежего к самому старому. В callback передаётся **сама слабая ссылка**, а не объект: к этому моменту referent уже недоступен, `wr()` вернёт `None`. Исключение из callback печатается в stderr и проглатывается — как у `__del__`.

В циклическом GC (урок #14) порядок другой: сначала вызываются callback тех слабых ссылок, которые *сами достижимы снаружи*, и только потом идёт финализация. Callback, который принадлежит недостижимому циклу, может так и не вызваться — на него нельзя полагаться как на единственный деструктор.

## 3. Кому слабая ссылка разрешена

Поддерживают слабые ссылки, в частности, экземпляры пользовательских классов, функции, написанные на Python (но не на C), методы экземпляра, `set` / `frozenset`, объекты типов, генераторы, сокеты, `array`, `deque`, объекты кода. У `list` и `dict` слабых ссылок нет, но они появляются, если сделать подкласс:

```py
import weakref

class Dict(dict):
    pass

weakref.ref(Dict(a=1))   # ок
weakref.ref({})          # TypeError: cannot create weak reference to 'dict' object
```

У `tuple` и `int` слабая ссылка **не появится даже у подкласса** — это деталь реализации CPython, прямо указанная в документации.

Связь с уроком #4: если у класса заданы `__slots__` и в них нет строки `'__weakref__'`, поддержка слабых ссылок выключена. Пустые слоты `()` тоже не добавляют `__weakref__`. Это не мелочь: именно так устроены recordset'ы в Odoo — к этому вернёмся в разделе про фреймворк.

## 4. Callback, ловушка замыкания, proxy

У `ref` и `proxy` можно передать callback, который вызовут, когда объект умрёт. Классическая ошибка — случайно оставить сильную ссылку на объект в замыкании callback. Тогда объект не умрёт никогда, и callback не вызовется:

```py
import weakref, gc

class Node:
    def __init__(self, name):
        self.name = name

obj = Node("keep")

def bad(wr, trapped=obj):   # trapped — сильная ссылка
    print("never")

wr = weakref.ref(obj, bad)
del obj
gc.collect()
print(wr())                 # объект жив: его держит default-аргумент bad
```

Правильный callback принимает только слабую ссылку и не закрывает объект:

```py
def good(wr):
    print("dead", wr())     # None

obj = Node("ok")
wr = weakref.ref(obj, good)
del obj                     # печатает: dead None
```

`weakref.proxy(obj)` ведёт себя почти как сам объект: не нужно каждый раз писать `wr()`. После смерти referent обращение к атрибуту прокси поднимает `ReferenceError`. Прокси нельзя хешировать — даже если исходный объект хешируемый: у прокси «мутабельная природа» (жив/мёртв), и это нарочно закрывает использование в качестве ключа словаря.

Ещё два факта про `ref`, полезных на собеседовании. Слабая ссылка хешируема, если хешируем объект; хеш запоминается и переживает смерть объекта. Если же `hash(wr)` первый раз вызвали уже после смерти — будет `TypeError`. Сравнение: пока оба referent живы, ссылки сравниваются как их объекты (независимо от callback); если хотя бы один уже мёртв, ссылки равны, только если это один и тот же объект-ссылка.

## 5. WeakValueDictionary, WeakKeyDictionary, WeakSet

В большинстве прикладного кода руками `ref` не создают: хватает контейнеров и `finalize`.

`WeakValueDictionary` — словарь, который держит *значения* слабыми ссылками. Как только на значение не осталось сильных ссылок, запись исчезает. Внутри это обычный `dict` из `KeyedRef` (подкласс `ref` с полем `key`) плюс callback, который атомарно выбрасывает ключ. Callback держит сам словарь тоже слабой ссылкой (`selfref = ref(self)`), иначе словарь нельзя было бы собрать, пока в нём есть записи.

```py
import weakref

cache = weakref.WeakValueDictionary()
img = Image("big.png")
cache["big"] = img
print("big" in cache)    # True
del img
print("big" in cache)    # False — записи уже нет
```

`WeakKeyDictionary` держит слабыми *ключи*: так к чужому объекту можно привязать дополнительные данные, не добавляя ему атрибут и не продлевая ему жизнь. Нюанс из документации: если положить ключ, равный (`==`) уже лежащему, но с другой идентичностью, значение перезапишется, а ключ останется старым — и умрёт вместе со старым объектом.

`WeakSet` — множество со слабыми элементами. Итерация по таким контейнерам опасна тем, что GC может удалить элемент прямо во время обхода. Поэтому реализации обычно работают по копии. В 3.14 `WeakSet` при обходе копирует внутреннее хранилище — к этому мы вернёмся в Odoo.

## 6. WeakMethod и finalize

Связанный метод — одноразовый объект (уроки #2 и #13): `c.method` каждый раз создаёт новый `bound method`, который держит `c`. Поэтому так писать почти бессмысленно:

```py
wr = weakref.ref(c.method)
print(wr())    # уже None: временный bound method никто не сохранил
```

Если сохранить метод в переменную, слабая ссылка будет жить, но умрёт вместе с *самим объектом метода*, а не когда умрёт `c`. `weakref.WeakMethod` отдельно отслеживает экземпляр и функцию и заново собирает bound method, пока живы оба:

```py
wm = weakref.WeakMethod(c.method)
wm()()         # вызывает метод, пока жив c
del c
print(wm())    # None
```

`weakref.finalize(obj, func, *args, **kwargs)` — рекомендованная замена `__del__` (мы уже встречали PEP 442). Финализатор сам заботится о том, чтобы оставаться в живых до смерти объекта. `func` и аргументы **не должны** содержать сам объект, иначе получится та же ловушка, что с callback. В документации это показано на временной директории: в финализатор передают `shutil.rmtree` и имя пути, а не `self`. Финализатор можно вызвать руками (явный `remove()`), проверить `.alive`, отключить вызов на выходе процесса через `.atexit = False`. В отличие от `__del__`, он не даёт доступ ко всему состоянию объекта и не зависит от деталей конкретного GC так сильно, как финализатор экземпляра.

## 7. Мост к Odoo 19

В Odoo 19 транзакция хранит окружения так (`odoo/orm/environments.py`):

```py
from weakref import WeakSet

class Transaction:
    __slots__ = (
        '_Transaction__file_open_tmp_paths', 'cache',
        'default_env', 'envs', 'field_data', 'field_data_patches', 'field_dirty',
        'protected', 'registry', 'tocompute',
    )

    def __init__(self, registry):
        # weak OrderedSet of environments
        self.envs = WeakSet[Environment]()
        self.envs.data = OrderedSet()
        self.default_env = None
```

`Environment` — обычный класс без `__slots__`, у него есть `__weakref__`, поэтому его можно класть в `WeakSet`. `Environment.__new__` ищет в `transaction.envs` уже существующее окружение с теми же `cr`, `uid`, `su` и `context` и переиспользует его (это мы разбирали в уроке #9). Если подходящего нет — создаёт новое и добавляет в множество.

Зачем слабое множество. Вызовы `sudo()` и `with_context()` порождают дополнительные `Environment`. Если бы `envs` держал их сильными ссылками, каждое такое окружение жило бы до конца транзакции, даже когда им уже никто не пользуется. `WeakSet` этого не делает: как только внешние ссылки на конкретный env пропали, запись из множества исчезает сама. Порядок обхода при этом важен (flush должен быть предсказуемым), поэтому Odoo подменяет внутреннее поле `WeakSet.data` своим `OrderedSet`. Это опора на деталь реализации CPython, не на публичный контракт. В 3.14 `WeakSet` при итерации копирует `.data`, и без корректного атомарного `copy()` у `OrderedSet` можно было поймать `RuntimeError: dictionary changed size during iteration` — GC успевал выкинуть слабую ссылку прямо во время копирования.

Две оговорки, без которых картина неполная.

Первая: `default_env` — **сильная** ссылка на первое окружение с валидным `uid`. Она нужна, чтобы было кого flush'ить, даже если прикладной код уже отпустил свой `env`. Значит, как минимум одно окружение, курсор (`env.cr`) и `Transaction` образуют цикл сильных ссылок. Слабое множество спасает от лишних env, но не заменяет `close()` курсора и циклический GC из урока #14.

Вторая: `BaseModel.__slots__ = ['env', '_ids', '_prefetch_ids']` — без `'__weakref__'`. `MetaModel` ещё и делает `attrs.setdefault('__slots__', ())` у моделей. Recordset **нельзя** положить в `WeakValueDictionary` или `WeakSet`: будет `TypeError`. Кэш записей в Odoo живёт в `Transaction.field_data` и ключуется по id, а не слабыми ссылками на сами recordset'ы. Если пишешь свой кэш «последних документов» — кэшируй `(model, id)` или сам id, а recordset собирай заново из текущего `env`. У самого `Transaction` в слотах тоже нет `__weakref__`: слабую ссылку на транзакцию создать нельзя.

## 8. Практическое задание

Сделай в обычном CPython (подойдёт 3.13 или актуальный 3.14.5+). Автосборку на время опытов можно оставить включённой: у объектов без циклов счётчика достаточно.

```py
import gc
import weakref

class Image:
    def __init__(self, name):
        self.name = name
    def __repr__(self):
        return f"Image({self.name!r})"
    def show(self):
        return self.name

class SlotImage:
    __slots__ = ('name',)
    def __init__(self, name):
        self.name = name

# 1. кэш, который не удерживает объекты
cache = weakref.WeakValueDictionary()
img = Image("a.png")
cache["a"] = img
print("до del:", dict(cache))
del img
print("после del:", dict(cache))

# 2. слоты
try:
    weakref.ref(SlotImage("b.png"))
except TypeError as e:
    print("SlotImage:", e)

# 3. ловушка callback — поправь так, чтобы объект умер
obj = Image("trap.png")
def bad(wr, trapped=obj):
    print("callback", wr())
wr = weakref.ref(obj, bad)
del obj
gc.collect()
print("после del wr() =", wr())

# 4. bound method
img = Image("c.png")
print("ref(method) сразу:", weakref.ref(img.show)())
wm = weakref.WeakMethod(img.show)
print("WeakMethod пока жив:", wm()())
del img
print("WeakMethod после del:", wm())
```

Что должно получиться:

1. После `del img` ключ `"a"` исчезает из кэша без ручного `pop`. Сформулируй одной фразой, *кто* удаляет запись и в какой момент.
2. Почему `SlotImage` нельзя положить в тот же кэш? Что изменится, если добавить `'__weakref__'` в `__slots__`? Как это рифмуется с `BaseModel` в Odoo?
3. В пункте 3 объект не умирает, callback молчит. Исправь callback и объясни, почему исходный вариант держал объект. Для пункта 4: почему `weakref.ref(img.show)()` сразу даёт `None`, а `WeakMethod` — нет?

## Вопросы для самопроверки

1. Как в CPython устроена слабая ссылка? Что делает `PyObject_ClearWeakRefs` при уничтожении объекта, и что именно получает callback? Почему у `list` слабую ссылку сделать нельзя, а у подкласса `dict` — можно, но у подкласса `tuple` — снова нельзя?
2. Как `WeakValueDictionary` узнаёт, что значение умерло, и удаляет ключ? В чём классическая ловушка callback / `finalize`, из-за которой объект «вечный»?
3. Зачем в Odoo 19 `Transaction.envs` сделан как `WeakSet`, и почему `default_env` при этом обычная сильная ссылка? Почему recordset нельзя положить в `WeakValueDictionary`?

## Источники

- [weakref — Weak references](https://docs.python.org/3/library/weakref.html)
- [Weak Reference Objects (C API)](https://docs.python.org/3/c-api/weakref.html)
- [Weak Reference Support в расширяемых типах](https://docs.python.org/3/extending/newtypes.html#weak-reference-support)
- [PEP 442 – Safe Object Finalization](https://peps.python.org/pep-0442/)
- [odoo/orm/environments.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/orm/environments.py)
