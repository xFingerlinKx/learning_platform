---
title: 'Как рождается класс: метаклассы, __prepare__ и __init_subclass__'
slug: metaclasses-class-creation
direction: backend
module: metaclasses-imports
order: 80
level: advanced
kind: lesson
est_minutes: 30
summary: 'Что происходит при выполнении инструкции class: выбор метакласса, __prepare__, type.__new__, __classcell__ и Meta.__call__.'
outcomes:
- class как вызов, а не объявление
- Выбор метакласса и metaclass conflict
- __prepare__ и порядок хуков в type.__new__
- MetaModel и реестр моделей в Odoo
prerequisites: []
tags:
- python
- metaclass
- type
- odoo
applies_to:
- python-3.13
- odoo-19
sources:
- title: 'Data model: Customizing class creation и Metaclasses'
  url: https://docs.python.org/3/reference/datamodel.html#customizing-class-creation
- title: PEP 3115 — Metaclasses in Python 3000
  url: https://peps.python.org/pep-3115/
- title: PEP 487 — Simpler customisation of class creation
  url: https://peps.python.org/pep-0487/
- title: PEP 560 — Core support for typing module and generic types
  url: https://peps.python.org/pep-0560/
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
status: published
updated: 2026-12-09
lang: ru
---

Модуль 1.1 закрыт, и мини-ORM из предыдущего урока оставила висеть один вопрос: кто и когда вызывает `__set_name__`, и где в Odoo регистрируются модели, если в коде модуля ты просто пишешь `class SaleOrder(models.Model)`. Сегодня разбираем, что на самом деле делает интерпретатор на строчке `class`. Это одна из любимых тем на senior-собеседованиях («что такое метакласс и когда он нужен»), и хороший ответ на неё — это не определение из учебника, а точный порядок шагов и умение сказать, когда метакласс **не** нужен.

## 1. `class` — это вызов, а не объявление

В Python нет «объявления класса» на этапе компиляции. Инструкция `class` — обычный исполняемый код, который выполняется в момент импорта модуля и в итоге вызывает метакласс. Для

```py
class Partner(Base, model="res.partner"):
    name = Field()
```

интерпретатор делает примерно следующее (см. раздел [Customizing class creation](https://docs.python.org/3/reference/datamodel.html#customizing-class-creation) в Data model):

1. **Разрешает базы.** Если среди баз есть не-класс с методом `__mro_entries__` (PEP 560, так работает `class X(list[int])` и `Generic[T]`), он подменяется настоящими классами.
2. **Выбирает метакласс.** Кандидаты: явный `metaclass=...` и `type(base)` для каждой базы. Побеждает самый «производный» из них.
3. **Готовит пространство имён:** `ns = meta.__prepare__(name, bases, **kwargs)`. По умолчанию это пустой `dict`.
4. **Выполняет тело класса** как функцию, в которой локальные переменные пишутся в `ns`. Туда же попадают `__module__`, `__qualname__` и, если в методах есть `super()` или `__class__`, служебный `__classcell__`.
5. **Вызывает метакласс:** `cls = meta(name, bases, ns, **kwargs)`. Это обычный вызов объекта, то есть `type(meta).__call__`, который зовёт `meta.__new__`, а потом `meta.__init__`.
6. **Применяет декораторы класса** (если есть) к уже готовому классу и связывает имя `Partner` с результатом.

Ключевая мысль: метакласс — это просто «класс класса». `type(Partner)` — это метакласс, точно так же как `type(p)` — это `Partner`. И всё, что делает `Partner()`, делает `type(Partner).__call__`.

## 2. Как выбирается метакласс и что такое metaclass conflict

Метакласс наследуется: если у базы метакласс `M`, то у подкласса тоже `M`, даже если ты его не указывал. Именно поэтому любой твой `class X(models.Model)` проходит через `MetaModel`, хотя слово «metaclass» ты в Odoo-модулях не писал никогда.

Если у баз разные метаклассы и ни один не является подклассом другого, Python не может выбрать и падает:

```py
class M1(type): pass
class M2(type): pass
class A(metaclass=M1): pass
class B(metaclass=M2): pass

class C(A, B): pass
# TypeError: metaclass conflict: the metaclass of a derived class must be
# a (non-strict) subclass of the metaclasses of all its bases
```

Лечится общим наследником `class M(M1, M2): pass` и `class C(A, B, metaclass=M)`. На практике конфликт ловят, когда смешивают `ABC` (метакласс `ABCMeta`) с классом, у которого свой метакласс, например с моделью SQLAlchemy или Django. Это одна из причин, почему авторы библиотек стараются обходиться без метаклассов: каждый метакласс в иерархии — потенциальный конфликт для пользователей.

## 3. `__prepare__`: своё пространство имён для тела класса

`__prepare__` — classmethod метакласса, который возвращает mapping, куда будет выполняться тело класса. До Python 3.6 его главный смысл был сохранить порядок атрибутов (через `OrderedDict`), но сейчас `dict` и так упорядочен. Сегодняшний живой сценарий — **перехват присваиваний в теле класса**. Так устроен `enum`: `EnumType.__prepare__` возвращает `_EnumDict`, который запрещает объявить один член дважды. Сделаем то же для полей:

```py
class NoDupNamespace(dict):
    def __setitem__(self, key, value):
        if key in self and isinstance(value, Field):
            raise TypeError(f"поле {key!r} объявлено дважды")
        super().__setitem__(key, value)

class Meta(type):
    @classmethod
    def __prepare__(mcls, name, bases, **kw):
        return NoDupNamespace()
```

Теперь класс с двумя `x = Field()` упадёт прямо во время выполнения тела, ещё до того, как класс будет создан. Обрати внимание: в `type.__new__` нужно передавать обычный `dict` (или его подкласс), а `type.__new__` в любом случае **копирует** пространство имён в новый `__dict__` класса — твой `NoDupNamespace` после создания класса уже никак не участвует.

## 4. Что происходит внутри `type.__new__`: порядок хуков

Самая ценная часть урока. Вот демо, которое печатает каждый шаг (запусти у себя, Python 3.13):

```py
class Field:
    def __set_name__(self, owner, name):
        print(f"3. __set_name__: {owner.__name__}.{name}")
        self.name = name

class Meta(type):
    @classmethod
    def __prepare__(mcls, name, bases, **kw):
        print(f"1. __prepare__({name!r}, kw={kw})")
        return {}
    def __new__(mcls, name, bases, ns, **kw):
        print("2. Meta.__new__: тело уже выполнено")
        cls = super().__new__(mcls, name, bases, ns, **kw)
        print(f"5. type.__new__ вернул {cls.__name__}")
        return cls
    def __init__(cls, name, bases, ns, **kw):
        print("6. Meta.__init__")
        super().__init__(name, bases, ns, **kw)

class Base(metaclass=Meta):
    def __init_subclass__(cls, /, model=None, **kw):
        super().__init_subclass__(**kw)
        print(f"4. Base.__init_subclass__({cls.__name__}, model={model!r})")
        cls._name = model

class Partner(Base, model="res.partner"):
    print("   тело класса выполняется")
    name = Field()
```

Вывод для `Partner`:

```text
1. __prepare__('Partner', kw={'model': 'res.partner'})
   тело класса выполняется
2. Meta.__new__: тело уже выполнено
3. __set_name__: Partner.name
4. Base.__init_subclass__(Partner, model='res.partner')
5. type.__new__ вернул Partner
6. Meta.__init__
```

Что из этого надо запомнить:

- `__set_name__` и `__init_subclass__` вызываются **внутри** `type.__new__` (PEP 487), то есть **до** того, как управление вернётся в твой `Meta.__new__`, и до `Meta.__init__`. Поэтому если метакласс хочет посмотреть на «уже настроенный» класс, это делается после `super().__new__`.
- `__set_name__` идёт раньше `__init_subclass__`. Значит, в `__init_subclass__` поля уже знают свои имена — мини-ORM из урока #7 могла бы собрать `_fields` именно там.
- `__init_subclass__` вызывается у **родителя** (через `super(cls, cls).__init_subclass__`), а не у самого создаваемого класса. Для `Base` он не сработал — только для его подклассов. Он неявно `classmethod`.
- Ключевые аргументы из строки `class Partner(Base, model=...)` доходят до `__prepare__`, `__new__`, `__init__` метакласса и до `__init_subclass__`.

**Ловушка, которую я сам поймал, пока готовил демо.** В первой версии `Meta.__new__` звал `super().__new__(mcls, name, bases, ns)` без `**kw`. Код не упал, но печатал `model=None`: `type.__new__` передаёт в `__init_subclass__` только те kwargs, которые получил сам. Метакласс, «глотающий» kwargs, тихо ломает `__init_subclass__` у всех классов ниже по иерархии. Хороший пример для собеседования, почему кооперативные `super()`-вызовы должны пробрасывать `**kwargs` (мы это видели в уроке #3).

## 5. `__classcell__`: откуда `super()` знает свой класс

В уроке #3 мы видели, что `super()` без аргументов берёт класс из ячейки замыкания `__class__`. Но класса ещё нет, когда компилируются методы. Поэтому компилятор кладёт в пространство имён пустую ячейку `__classcell__`, а `type.__new__` заполняет её созданным классом. Если метакласс «почистит» namespace и выбросит этот ключ, получишь:

```text
RuntimeError: __class__ not set defining 'D' as <class '__main__.D'>.
Was __classcell__ propagated to type.__new__?
```

Мораль: метакласс может добавлять и менять ключи в `ns`, но не должен выбрасывать служебные.

## 6. `Meta.__call__`: контроль создания экземпляров

`Partner()` — это `type(Partner).__call__(Partner)`. Реализация `type.__call__` делает две вещи: `obj = cls.__new__(cls, ...)` и, если `obj` — экземпляр `cls`, вызывает `obj.__init__(...)`. Отсюда знаменитое правило: если `__new__` вернул объект другого типа, `__init__` не вызывается.

Переопределив `__call__` в метаклассе, можно управлять созданием всех экземпляров: синглтон, кэш экземпляров по ключу, запрет прямого создания. Но в большинстве случаев то же самое проще и прозрачнее сделать фабричной функцией или `__new__` самого класса.

## 7. Мост в Odoo: `MetaModel` и реестр

Открой [`odoo/orm/models.py`](https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py) (ветка 19.0; в 17.0 то же самое лежит в `odoo/models.py`). Там `class MetaModel(type)`, и `BaseModel` объявлен с `metaclass=MetaModel`. Что он делает:

**`MetaModel.__new__`** (до создания класса, правит `attrs`):

- `attrs.setdefault('__slots__', ())` — каждый класс модели без `__dict__`, поэтому `record.foo = 1` для не-поля падает (урок #4).
- `attrs.setdefault('_field_definitions', [])` — отдельный список на каждый класс, куда `Field.__set_name__` складывает поля. Это ровно лечение ловушки «общего `_fields`» из урока #7, только сделанное на уровне метакласса.
- Вычисляет `_module` из `__module__`: модуль обязан называться `odoo.addons.<имя>`, иначе assert.
- Нормализует `_inherit = 'sale.order'` в список `['sale.order']` и подставляет его как `_name` по умолчанию. Если `_name` всё равно нет — генерирует из имени класса и пишет warning.

**`MetaModel.__init__`** (после создания класса):

- Добавляет класс в `MetaModel._module_to_models__[module]` — список «определений моделей» по аддонам.
- Если класс определяет новую модель (не abstract и `_name` не в `_inherit`), добавляет магические поля `create_uid`, `create_date`, `write_uid`, `write_date` и вызывает у них `__set_name__` вручную — ведь они появляются уже после `type.__new__`.

Важный архитектурный момент: класс в твоём модуле — это **определение** модели, а не сама модель. Настоящий класс модели строится при загрузке реестра: `Registry.load()` проходит по `_module_to_models__[module]` и для каждого определения вызывает `add_to_registry()` в [`odoo/orm/model_classes.py`](https://github.com/odoo/odoo/blob/19.0/odoo/orm/model_classes.py). Для новой модели там создаётся класс динамически:

```py
model_cls = type(name, (model_def,), {
    'pool': registry,          # это делает класс «классом реестра»
    '_name': name,
    '_register': False,
    ...
})
```

И вот здесь работает пункт 2 этого урока: `type(...)` с базой, у которой метакласс `MetaModel`, на самом деле создаёт класс через `MetaModel` (проверь: `type(model_cls) is MetaModel`). Поэтому в атрибутах стоит `_register: False` — чтобы `MetaModel.__init__` не зарегистрировал этот класс реестра второй раз как «определение». Дальше `add_to_registry` собирает `_base_classes__` из определений всех модулей (это MRO-магия `_inherit` из урока #3), и одна и та же модель в двух базах данных получает два разных класса реестра.

Почему Odoo нужен именно метакласс, а не `__init_subclass__`? Частично исторически (код старше Python 3.6 и PEP 487), но есть и настоящая причина: `MetaModel.__new__` меняет `attrs` **до** создания класса — подставляет `__slots__`. `__slots__` нужно знать в момент `type.__new__`, потом добавить их уже нельзя. `__init_subclass__` получает готовый класс и этого сделать не может.

## 8. Когда метакласс, а когда нет

Правило для собеседования: сначала проверь, хватит ли более простых средств.

- **Декоратор класса** — пост-обработка одного класса, не наследуется (`@dataclass`).
- **`__set_name__`** — дескриптору нужно знать своё имя и владельца.
- **`__init_subclass__`** — реакция на каждый подкласс: регистрация, проверка обязательных атрибутов, параметры через kwargs. Наследуется и не создаёт конфликтов метаклассов.
- **Метакласс** — только если нужно: изменить namespace **до** создания класса (`__prepare__`, `__slots__`), контролировать `__call__` для всех экземпляров, определить поведение **самого класса** как объекта (`__getitem__`, `__iter__`, `__len__` у класса — как `len(Color)` у `Enum`), или работать с `isinstance`/`issubclass` через `__instancecheck__`/`__subclasscheck__` (так сделан `ABCMeta`).

## Практическое задание

Возьми мини-ORM из урока #7.

1. Добавь `ModelMeta(type)` с реестром `registry: dict[str, type]`. В `__new__` подставляй `__slots__ = ()`, если его нет, и нормализуй `_inherit` из строки в список. В `__init__` регистрируй модель по `_name`.
2. Реализуй расширение по имени, как в Odoo: если `_name` уже есть в реестре и он в `_inherit`, создай новый класс через `type(name, (new_def, old_cls), {...})` и замени им запись в реестре, так чтобы `registry['res.partner']` видел поля из обоих определений, а `super()` в переопределённом методе шёл в старое определение.
3. Перепиши реестр на `__init_subclass__` без метакласса. Что из пункта 1 сделать не получилось и почему?
4. Бонус: добавь `__prepare__`, запрещающий объявить одно поле дважды в одном классе, и проверь, что переопределить поле в **наследнике** по-прежнему можно.

Решение не присылай целиком — достаточно ответа на пункт 3 и вывода `registry['res.partner'].__mro__`.

## Вопросы как на собеседовании

1. Опиши по шагам, что происходит при выполнении `class X(B, metaclass=M, flag=True): ...` — от выбора метакласса до декоратора класса. В какой момент вызываются `__set_name__` и `__init_subclass__`, и в каком порядке?
2. Когда хватит `__init_subclass__` или декоратора класса, а когда без метакласса не обойтись? Приведи пример из стандартной библиотеки или из Odoo для каждого случая.
3. Зачем Odoo метакласс `MetaModel`, если поля и так дескрипторы с `__set_name__`? Объясни, почему класс в модуле — это «определение», а не модель, и зачем при создании класса реестра стоит `_register=False`.

## Источники

- [Data model: Customizing class creation и Metaclasses](https://docs.python.org/3/reference/datamodel.html#customizing-class-creation)
- [PEP 3115 — Metaclasses in Python 3000](https://peps.python.org/pep-3115/) (`__prepare__`)
- [PEP 487 — Simpler customisation of class creation](https://peps.python.org/pep-0487/) (`__init_subclass__`, `__set_name__`)
- [PEP 560 — Core support for typing module and generic types](https://peps.python.org/pep-0560/) (`__mro_entries__`, `__class_getitem__`)
- [odoo/orm/models.py](https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py), [odoo/orm/model\_classes.py](https://github.com/odoo/odoo/blob/19.0/odoo/orm/model_classes.py), [odoo/orm/registry.py](https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py) (ветка 19.0)
- Fluent Python, 2-е изд., Лучано Рамальо — глава 24 «Class Metaprogramming»
