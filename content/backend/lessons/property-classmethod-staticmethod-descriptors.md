---
title: property, classmethod, staticmethod и методы как дескрипторы
slug: property-classmethod-staticmethod-descriptors
direction: backend
module: python-data-model
order: 20
level: advanced
kind: lesson
est_minutes: 25
summary: Как функции становятся методами и почему property, classmethod, staticmethod и cached_property — это дескрипторы; роль __set_name__.
outcomes:
- Как функция превращается в связанный метод
- property как data-дескриптор
- cached_property как non-data-дескриптор
- '__set_name__: дескриптор узнаёт своё имя'
prerequisites: []
tags:
- python
- descriptors
- property
- data-model
applies_to:
- python-3.13
- odoo-19
sources:
- title: Descriptor HowTo Guide
  url: https://docs.python.org/3/howto/descriptor.html
- title: 'Python Language Reference: Implementing Descriptors'
  url: https://docs.python.org/3/reference/datamodel.html#implementing-descriptors
- title: PEP 487 — Simpler customisation of class creation
  url: https://peps.python.org/pep-0487/
- title: functools.cached_property
  url: https://docs.python.org/3/library/functools.html#functools.cached_property
status: published
updated: 2026-12-09
lang: ru
---

В предыдущем уроке мы разобрали алгоритм `obj.attr`: сначала ищем атрибут по `type(obj).__mro__`, data-дескриптор на типе побеждает `__dict__` экземпляра, а `__dict__` экземпляра побеждает non-data-дескриптор. Сегодня покажу, что почти вся «магия» классов в Python — методы, `property`, `classmethod`, `staticmethod`, `cached_property` — это просто дескрипторы, которые подключаются к этому алгоритму. Когда это видишь, многие вопросы на собеседовании решаются сами собой.

## 1. Как функция становится методом

В теле класса `def greet(self): ...` создаёт обычный объект `function` и кладёт его в `C.__dict__['greet']`. Никакого «метода» там нет. Но у типа `function` есть метод `__get__` (и нет `__set__`), то есть функция — **non-data-дескриптор**.

Когда ты пишешь `obj.greet`, срабатывает `object.__getattribute__`: находит функцию в классе, видит у неё `__get__`, проверяет `__dict__` экземпляра (там `greet` нет) и вызывает `function.__get__(obj, C)`. Тот возвращает новый объект `types.MethodType`, в котором хранятся `__func__` (сама функция) и `__self__` (экземпляр). При вызове связанный метод делает `func(self, *args)`. Вот откуда берётся `self`.

```py
class C:
    def greet(self):
        return f"hi from {self!r}"

c = C()
C.__dict__['greet']            # <function C.greet>   — просто функция
C.greet                        # <function C.greet>   — __get__(None, C) вернул саму функцию
c.greet                        # <bound method C.greet of ...>
c.greet.__func__ is C.__dict__['greet']   # True
c.greet.__self__ is c                     # True
c.greet is c.greet             # False! каждый доступ создаёт новый bound method
c.greet == c.greet             # True: сравниваются __func__ и __self__
```

Следствия, о которых спрашивают на собеседовании:

- Bound method создаётся **при каждом обращении**. В горячем цикле `append = lst.append` экономит поиск атрибута и создание объекта. (В CPython 3.7+ для прямого вызова `obj.m()` есть оптимизация опкодами `LOAD_METHOD`/`LOAD_ATTR` со специализацией, которая не создаёт промежуточный объект, но `f = obj.m` его создаёт.)
- Bound method держит сильную ссылку на `self`. Подписал `obj.handler` в глобальный реестр колбэков — объект не умрёт. Для таких случаев есть `weakref.WeakMethod`.
- Поскольку функция — non-data-дескриптор, её можно «перекрыть» на экземпляре: `c.greet = lambda: "patched"` положит лямбду в `c.__dict__`, и она победит. Это и есть monkey patching на уровне одного объекта (лямбда при этом не получит `self`).

## 2. property — data-дескриптор

`property` — класс, реализованный на C, но его поведение один в один описывается на чистом Python (так он и показан в официальном Descriptor HowTo Guide). Ключевой момент: у `property` **всегда** есть `__set__` и `__delete__`, даже если ты не задал сеттер. Поэтому это всегда data-дескриптор, и он побеждает `__dict__` экземпляра.

```py
class Property:
    def __init__(self, fget=None, fset=None, fdel=None, doc=None):
        self.fget, self.fset, self.fdel = fget, fset, fdel
        self.__doc__ = doc or (fget.__doc__ if fget else None)

    def __set_name__(self, owner, name):
        self._name = name

    def __get__(self, obj, objtype=None):
        if obj is None:               # доступ через класс: C.x
            return self
        if self.fget is None:
            raise AttributeError(f"property {self._name!r} has no getter")
        return self.fget(obj)

    def __set__(self, obj, value):    # есть ВСЕГДА ⇒ data-дескриптор
        if self.fset is None:
            raise AttributeError(f"property {self._name!r} has no setter")
        self.fset(obj, value)

    def __delete__(self, obj):
        if self.fdel is None:
            raise AttributeError(f"property {self._name!r} has no deleter")
        self.fdel(obj)

    def setter(self, fset):           # @x.setter возвращает НОВЫЙ объект
        return type(self)(self.fget, fset, self.fdel, self.__doc__)
```

Обрати внимание на `setter`: он не изменяет текущий property, а возвращает копию с добавленным сеттером. Поэтому в коде пишут одно и то же имя функции два раза — второе `def x` перезаписывает имя в пространстве класса уже новым объектом property.

Практическое следствие: даже `obj.__dict__['x'] = 42` не поможет — при чтении `obj.x` всё равно сработает getter, потому что data-дескриптор на типе проверяется раньше словаря экземпляра.

## 3. cached\_property — намеренно non-data

`functools.cached_property` (Python 3.8+) реализует только `__get__`. При первом обращении он вычисляет значение и **кладёт его в `obj.__dict__` под тем же именем**. При следующем обращении алгоритм lookup находит значение в словаре экземпляра раньше, чем non-data-дескриптор, и дескриптор больше вообще не вызывается. Кэш инвалидируется простым `del obj.x`.

- Не работает с классами на `__slots__` без `__dict__` — некуда писать кэш.
- До Python 3.12 внутри была блокировка на весь класс (а не на экземпляр), что давало конкуренцию между потоками; в 3.12 блокировку убрали, и теперь при гонке функция может посчитаться дважды.
- Его можно перезаписать присваиванием `obj.x = 5`, в отличие от property без сеттера.

## 4. classmethod и staticmethod

Оба — non-data-дескрипторы, обёртки над функцией, которые меняют лишь то, что возвращает `__get__`:

```py
import types

class ClassMethod:
    def __init__(self, f):
        self.f = f
    def __get__(self, obj, cls=None):
        if cls is None:
            cls = type(obj)
        return types.MethodType(self.f, cls)   # привязываем к КЛАССУ

class StaticMethod:
    def __init__(self, f):
        self.f = f
    def __get__(self, obj, objtype=None):
        return self.f                          # отдаём функцию как есть
    def __call__(self, *args, **kwargs):       # с 3.10 staticmethod вызываем напрямую
        return self.f(*args, **kwargs)
```

Почему `classmethod` хорош для альтернативных конструкторов (`dict.fromkeys`, `datetime.fromtimestamp`): `cls` — это фактический подкласс, через который вызвали метод, поэтому `MyDict.fromkeys(...)` вернёт `MyDict`, а не `dict`. С `staticmethod` так не получится.

Историческая ловушка: в 3.9 разрешили цепочку `@classmethod` поверх `@property` (класс-свойства), в 3.11 объявили устаревшей, а в 3.13 удалили. Если увидишь такой код — это повод для вопроса на ревью.

## 5. \_\_set\_name\_\_: дескриптор узнаёт своё имя

До Python 3.6 дескриптор не знал, под каким именем его положили в класс, и приходилось писать `name = Char('name')` или заводить метакласс, который обходит атрибуты и проставляет имена. PEP 487 добавил хук: **`type.__new__` при создании класса** обходит его пространство имён и для каждого объекта, у которого есть `__set_name__`, вызывает `attr.__set_name__(owner, name)`.

Важно, когда он **не** вызывается: если присвоить дескриптор классу после его создания (`C.x = Field()`), хука не будет, его нужно вызвать вручную. И один экземпляр дескриптора, положенный под двумя именами, получит два вызова — последний «победит».

```py
class Integer:
    def __set_name__(self, owner, name):
        self.name = name
        self.storage = f"_{name}"          # где хранить значение на экземпляре

    def __get__(self, obj, objtype=None):
        if obj is None:
            return self
        return getattr(obj, self.storage, 0)

    def __set__(self, obj, value):
        if not isinstance(value, int):
            raise TypeError(f"{self.name} must be int, got {type(value).__name__}")
        setattr(obj, self.storage, value)

class SaleOrderLine:
    qty = Integer()          # здесь type.__new__ вызовет qty.__set_name__(SaleOrderLine, 'qty')

line = SaleOrderLine()
line.qty = 3
line.qty = "3"               # TypeError: qty must be int, got str
```

## 6. Мост к Odoo

- **Поля.** `fields.Field` в Odoo — data-дескриптор с `__get__` и `__set__`, и в современных версиях у него тоже есть `__set_name__`, где поле узнаёт своё имя и модель. Поэтому `record.partner_id` не лезет в `record.__dict__`, а идёт в кэш окружения (`env.cache`) и при промахе делает fetch из базы. Запись `record.name = 'x'` — это `Field.__set__`, который превращается в `write()`.
- **`@api.model` — не `classmethod`.** Это обычный метод, помеченный декоратором. Он вызывается на пустом recordset, потому что Odoo нужен `self.env` (пользователь, компания, контекст, курсор), а он живёт на экземпляре, не на классе. Классовый метод не смог бы знать, в какой транзакции и от чьего имени он работает.
- **Ленивые свойства.** В `odoo/tools/func.py` есть `lazy_property` — тот же приём, что у `cached_property`: non-data-дескриптор, который пишет результат в `__dict__` экземпляра. Загляни туда после урока, это 20 строк.
- **Monkey patching методов** в аддонах работает ровно потому, что функции в классе — non-data-дескрипторы, а классы — изменяемые объекты.

## 7. Практическое задание (40–60 минут)

1. Без использования встроенных `property`, `classmethod`, `staticmethod`, `cached_property` напиши свои `MyProperty` (с `setter` и `deleter`), `MyClassMethod`, `MyStaticMethod` и `MyCachedProperty`.
2. Напиши тесты (обычные `assert` или pytest), которые доказывают:
   - `obj.__dict__['x'] = 1` **не** перекрывает `MyProperty`, но перекрывает `MyCachedProperty`;
   - `MyClassMethod`, вызванный через подкласс, получает подкласс;
   - геттер `MyCachedProperty` вызывается ровно один раз, а после `del obj.x` — снова.
3. Начни мини-ORM из плана модуля: классы `Char` и `Integer` как data-дескрипторы с `__set_name__` и валидацией (размер `Char(size=...)`, тип у `Integer`). Ссылки на модели (`Many2one`) добавим позже.

## 8. Вопросы как на собеседовании

1. Есть класс с `@property def total(self)` без сеттера и с `@cached_property def taxes(self)`. Что произойдёт при `obj.total = 10` и при `obj.taxes = 10`, и почему поведение разное? Объясни через алгоритм поиска атрибута.
2. Почему `obj.method is obj.method` даёт `False`, а `id(obj.method) == id(obj.method)` на CPython часто даёт `True`? Какой практический риск несёт то, что bound method хранит ссылку на `self`?
3. Когда именно вызывается `__set_name__`, и в каком случае он не будет вызван? Почему в Odoo `@api.model` сделан обычным методом на пустом recordset, а не `classmethod`?

## Источники

- [Descriptor HowTo Guide](https://docs.python.org/3/howto/descriptor.html) — разделы про functions and methods, static/class methods, эталонные реализации на Python.
- [Python Language Reference: Implementing Descriptors](https://docs.python.org/3/reference/datamodel.html#implementing-descriptors) и [\_\_set\_name\_\_](https://docs.python.org/3/reference/datamodel.html#object.__set_name__).
- [PEP 487 — Simpler customisation of class creation](https://peps.python.org/pep-0487/).
- [functools.cached\_property](https://docs.python.org/3/library/functools.html#functools.cached_property) (обрати внимание на заметки про версии 3.12).
- Лучано Рамальо, «Fluent Python», 2-е изд., глава 23 «Attribute Descriptors».
