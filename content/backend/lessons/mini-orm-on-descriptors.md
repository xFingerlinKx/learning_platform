---
title: 'Практикум: мини-ORM на дескрипторах'
slug: mini-orm-on-descriptors
direction: backend
module: python-data-model
order: 70
level: advanced
kind: practice
est_minutes: 30
summary: 'Практикум модуля 1.1: мини-ORM примерно на 150 строк, где поля — data-дескрипторы, а записи построены на __slots__ и Sequence.'
outcomes:
- Хранение значений вне объекта-поля
- Регистрация полей через __set_name__
- Конвертеры и валидация, Many2one
- Сравнение с odoo/orm/fields.py
prerequisites: []
tags:
- python
- descriptors
- orm
- practice
applies_to:
- python-3.13
- odoo-19
sources:
- title: Descriptor HowTo Guide
  url: https://docs.python.org/3/howto/descriptor.html
- title: 'Data model: implementing descriptors и'
  url: https://docs.python.org/3/reference/datamodel.html#implementing-descriptors
- title: PEP 487 — Simpler customisation of class creation
  url: https://peps.python.org/pep-0487/
- title: collections.abc
  url: https://docs.python.org/3/library/collections.abc.html
- title: odoo/orm/fields.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py
status: published
updated: 2026-12-09
lang: ru
---

Теория модуля 1.1 закончилась, сегодня собираем её в одну работающую вещь. Мы напишем мини-ORM на \~150 строк, где каждая строчка опирается на прошлые уроки: поля — data-дескрипторы (#1, #2), регистрация полей — `__set_name__` (#2), наследование моделей — MRO (#3), записи без `__dict__` — `__slots__` (#4), равенство записей — контракт `__hash__`/`__eq__` (#5), recordset — свой `Sequence` (#6). А в конце положим рядом `odoo/orm/fields.py` и увидим, что Odoo устроен по той же схеме, только с кучей промышленных деталей. На собеседовании этот практикум превращается в вопрос «как бы ты реализовал ORM-поле с валидацией» — и после сегодняшнего урока у тебя есть ответ с кодом.

Полный код приведён ниже по частям. Запусти его у себя: сначала прочитай, потом поломай.

## 1. Главное архитектурное решение: значения живут не в объекте

Наивная версия поля хранит значение в `instance.__dict__[name]`. Odoo так не делает, и мы не будем. Запись в Odoo — это лёгкая тройка «окружение, модель, кортеж id», а сами значения лежат в **кэше окружения**: «поле → id записи → значение». Отсюда три следствия:

- Один и тот же объект записи можно создать хоть сто раз через `browse` — данные общие, потому что они в кэше, а не в объекте.
- Recordset из 1000 записей — это кортеж из 1000 чисел, а не 1000 объектов со своими словарями. Чтение поля для всех записей сразу (prefetch) — это одно заполнение кэша.
- Сам объект записи можно сделать на `__slots__` без `__dict__`: хранить в нём нечего, кроме `env` и `_ids`.

```py
class Env:
    def __init__(self):
        self.cache = {}          # {field: {id: value}}
        self._seq = {}           # счётчик id по моделям вместо БД

    def __getitem__(self, model_name):
        return REGISTRY[model_name](self, ())   # пустой recordset
```

Ключ кэша — сам объект поля. Это работает, потому что у `Field` не переопределён `__eq__`, а значит хеш берётся от идентичности объекта (урок #5).

## 2. Field: регистрация через `__set_name__`

`type.__new__` после создания класса проходит по его пространству имён и у каждого значения, у которого есть `__set_name__`, вызывает `value.__set_name__(owner, name)`. Это PEP 487: поле узнаёт своё имя и класс-владелец без всякого метакласса.

```py
class Field:
    def __init__(self, string=None, required=False):
        self.string, self.required = string, required

    def __set_name__(self, owner, name):
        self.name = name
        self.string = self.string or name.replace('_', ' ').title()
        if '_fields' not in owner.__dict__:           # свой словарь у каждого класса
            owner._fields = dict(getattr(owner, '_fields', {}))
        owner._fields[name] = self
```

Строчка с `'_fields' not in owner.__dict__` — это урок #1 в чистом виде, и первая ловушка практикума. Если написать просто `owner._fields = getattr(owner, '_fields', {})`, то `getattr` найдёт словарь **родителя** через MRO, и все подклассы начнут дописывать поля в один общий словарь:

```py
class Base:
    _fields = {}
class Partner(Base):
    name = Field()
class Order(Base):
    ref = Field()

print(Base._fields.keys())               # dict_keys(['name', 'ref'])
print(Partner._fields is Order._fields)  # True — у заказа «появилось» поле name
```

Проверка `owner.__dict__` смотрит только на собственный словарь класса, а `dict(...)` делает копию полей родителя, так что подкласс наследует поля, но не портит родителя. Порядок полей сохраняется, потому что пространство имён класса — обычный упорядоченный `dict`.

## 3. `__get__` и `__set__`: почему поле обязано быть data-дескриптором

```py
    def __get__(self, record, owner):
        if record is None:                      # Partner.name -> сам объект поля
            return self
        record.ensure_one()
        cache = record.env.cache.setdefault(self, {})
        try:
            value = cache[record._ids[0]]
        except KeyError:
            if self.required:
                raise ValueError(f'{owner._name}.{self.name} не заполнено')
            value = None
        return self.convert_to_record(value, record)

    def __set__(self, record, value):
        for rid in record._ids:                 # присваивание на весь recordset
            record.env.cache.setdefault(self, {})[rid] = self.convert_to_cache(value)
```

Разберём по алгоритму `obj.attr` из урока #1:

- `Partner.name` — доступ через класс, в `__get__` приходит `record=None`. Возвращаем сам дескриптор, иначе нельзя было бы сделать интроспекцию `Partner.name.string`. Так же поступает `property` и Odoo.
- `__set__` делает поле **data-дескриптором**, и он побеждает `__dict__` экземпляра. Здесь у экземпляра `__dict__` вообще нет (раздел 5), но в общем случае без `__set__` присваивание `rec.name = 'x'` просто положило бы строку в словарь записи, и следующее чтение пошло бы мимо кэша и мимо валидации.
- `ensure_one()` в `__get__`: читать скалярное значение у recordset из пяти записей бессмысленно — какое из пяти вернуть? Это та самая `Expected singleton` из Odoo. А `__set__` пишет во все записи, как `recordset.write`.

Упрощение нашей версии: «required» проверяется при чтении, а в настоящей ORM — при записи и на уровне БД (`NOT NULL`).

## 4. Конвертеры: где живёт валидация и как работает Many2one

Базовый `Field` делегирует два превращения подклассам:

- `convert_to_cache(value)` — то, что пришло от пользователя, превращаем в то, что храним (и валидируем).
- `convert_to_record(value, record)` — то, что храним, превращаем в то, что отдаём наружу.

```py
class Char(Field):
    def __init__(self, string=None, size=None, **kw):
        super().__init__(string, **kw)          # кооперативный super(), урок #3
        self.size = size

    def convert_to_cache(self, value):
        if value is None:
            return None
        if not isinstance(value, str):
            raise TypeError(f'{self.name}: ожидается str, пришло {type(value).__name__}')
        if self.size and len(value) > self.size:
            raise ValueError(f'{self.name}: длиннее {self.size}')
        return value

class Integer(Field):
    def convert_to_cache(self, value):
        if isinstance(value, bool) or not isinstance(value, int | None):
            raise TypeError(f'{self.name}: ожидается int')
        return value

class Many2one(Field):
    def __init__(self, comodel_name, string=None, **kw):
        super().__init__(string, **kw)
        self.comodel_name = comodel_name

    def convert_to_cache(self, value):          # храним только id
        if isinstance(value, Model):
            value.ensure_one()
            return value._ids[0]
        return value

    def convert_to_record(self, value, record): # отдаём recordset
        ids = () if value is None else (value,)
        return record.env[self.comodel_name].browse(ids)
```

Две детали, которые любят спрашивать:

- `isinstance(True, int)` — `True`, потому что `bool` — подкласс `int`. Без отдельной проверки `age = True` молча сохранится как `1`.
- Many2one хранит в кэше **id**, а не объект. Пустое значение — это пустой recordset, а не `None`: именно поэтому в Odoo можно писать `order.partner_id.name` без проверки на `None` — у пустого recordset поле вернёт `False`. Comodel ищется по имени через реестр **лениво**, в момент чтения: так модели можно объявлять в любом порядке, и `Order` может ссылаться на ещё не загруженный `res.partner`.

## 5. Model: `__slots__`, Sequence и равенство записей

```py
class Model(Sequence):
    __slots__ = ('env', '_ids')
    _name = None

    def __init__(self, env, ids):
        self.env, self._ids = env, tuple(ids)

    def __init_subclass__(cls, **kw):           # реестр моделей; подробно — модуль 1.2
        super().__init_subclass__(**kw)
        if cls._name:
            REGISTRY[cls._name] = cls

    def __len__(self):
        return len(self._ids)

    def __getitem__(self, i):
        if isinstance(i, slice):
            return self.browse(self._ids[i])    # срез -> recordset
        return self.browse((self._ids[i],))     # индекс -> запись

    def __contains__(self, rec):                # быстрее mixin-цикла Sequence
        return rec._name == self._name and rec._ids[0] in self._ids

    def __eq__(self, other):
        if not isinstance(other, Model):
            return NotImplemented
        return self._name == other._name and self._ids == other._ids

    def __hash__(self):
        return hash((self._name, frozenset(self._ids)))

    def browse(self, ids):
        return type(self)(self.env, ids)

    def ensure_one(self):
        if len(self._ids) != 1:
            raise ValueError(f'Expected singleton: {self!r}')

    def create(self, vals):
        rid = self.env._seq[self._name] = self.env._seq.get(self._name, 0) + 1
        rec = self.browse((rid,))
        for name, field in self._fields.items():
            field.__set__(rec, vals.get(name))
        return rec
```

Что здесь из прошлых уроков:

- `__slots__` у `Model` и **у каждого подкласса** (`__slots__ = ()`). Если в подклассе забыть `__slots__`, у экземпляров снова появится `__dict__` (урок #4). `Sequence` из `collections.abc` сам объявляет `__slots__ = ()`, поэтому не мешает. Бонус: опечатка `p.nmae = 'y'` падает с `AttributeError ... no __dict__ for setting new attributes`, а не создаёт молча новый атрибут.
- Наследование от `Sequence` даёт `__iter__`, `__reversed__`, `index`, `count` бесплатно; `__contains__` переопределён, потому что mixin-версия — линейный цикл (урок #6).
- `__eq__` возвращает `NotImplemented` для чужих типов, а `__hash__` определён **явно**: класс с `__eq__` без `__hash__` получил бы `__hash__ = None` и записи нельзя было бы класть в `set` (урок #5). Хеш согласован с равенством: равные записи дают равные хеши. Точно как в Odoo, хешировать можно, потому что `_ids` — неизменяемый кортеж.
- Записи можно сравнивать, но сама запись лишь «указатель»: `p == env['res.partner'].browse([1])` — `True`, хотя это два разных объекта.

## 6. Проверяем

```py
class Partner(Model):
    __slots__ = ()
    _name = 'res.partner'
    name = Char(size=20, required=True)
    age = Integer()

class Order(Model):
    __slots__ = ()
    _name = 'sale.order'
    ref = Char()
    partner_id = Many2one('res.partner')

env = Env()
p = env['res.partner'].create({'name': 'Artur', 'age': 33})
o = env['sale.order'].create({'ref': 'SO001', 'partner_id': p})

print(o.partner_id, o.partner_id.name)  # res.partner(1,) Artur
print(Partner.name, Order._fields.keys())  # Char('name') dict_keys(['ref', 'partner_id'])
print(env.cache[Order.partner_id])      # {1: 1} — в кэше id, не объект
p.age = '33'                            # TypeError: age: ожидается int
print(len({p, env['res.partner'].browse([1])}))  # 1 — хеш и eq согласованы
```

## 7. Мост к Odoo: открой `odoo/orm/fields.py`

Открой рядом класс `Field` (в 19.0 он в `odoo/orm/fields.py`, в старых версиях — `odoo/fields.py`) и найди наши кирпичи:

- **`__set_name__(self, owner, name)`** есть и у Odoo: поле запоминает `model_name` и `name`, а если `owner` — класс-определение из модуля (а не класс реестра), дописывает себя в `owner._field_definitions`. Настоящий `_fields` модели Odoo строит позже, при сборке класса в реестре (`_build_model`, урок #3, затем настройка полей): для каждой модели реестра создаются **свои** объекты полей, которые объединяют атрибуты всех определений поля по цепочке `_inherit`. Поэтому `string`, добавленный в твоём модуле к чужому полю, «доклеивается», а не заменяет поле целиком.
- **`Field.__get__(self, record, owner)`**: если `record is None` — возвращается само поле. Дальше то, чего у нас нет: проверка прав на поле (`_has_field_access`), затем для пустого recordset возвращается «нулевое» значение (`convert_to_cache(False, ...)`, отсюда `False`), для нескольких записей — `record.ensure_one()`. Потом значение берётся из кэша поля (`self._get_cache(env)` — словарь «id → значение»). На промахе: для хранимого поля `_fetch_field` с **prefetch** (одним SQL-запросом читаются значения для всех записей из `_prefetch_ids`), для вычисляемого — compute, иначе — значение по умолчанию.
- **`Field.__set__(self, records, value)`** делит записи на три группы: для сохранённых вызывает `records.write({name: value})` — с проверкой прав, триггерами пересчёта зависимых полей и откладыванием SQL до flush; для новых записей (onchange, `new()`) пишет прямо в кэш, как у нас; для записей, которые сейчас вычисляются, тоже пишет в кэш без бизнес-логики.
- **Конвертеры** — ровно та же идея, только их больше: `convert_to_column` (для SQL), `convert_to_cache`, `convert_to_record`, `convert_to_read`, `convert_to_write`. В 19.0 (`odoo/orm/fields_relational.py`) `Many2one.convert_to_cache` тоже хранит «id или None» и вдобавок проверяет, что запись из нужной модели и одна, а `convert_to_record` почти дословно совпадает с нашим: `ids = () if value is None else (value,)` и создание recordset comodel — только с ленивым набором id для prefetch (`PrefetchMany2one`).
- **Пустой Many2one** — пустой recordset; чтение скалярного поля у пустого recordset даёт `False`. Это прямое следствие того, что Many2one возвращает recordset, а не `None`.

Главное отличие нашей игрушки от Odoo: у нас кэш «вечный», а в Odoo он живёт в рамках транзакции, его инвалидируют `write`, `invalidate_model`/`invalidate_recordset` и `flush`. Ровно отсюда растут баги «прочитал старое значение после сырого `cr.execute`».

## 8. Практика

1. **Запусти и поломай.** Собери код выше в `mini_orm.py`. Удали `__set__` у `Field` и покажи, что сломалось (подсказка: у записи нет `__dict__`, ошибка будет не та, что у обычного класса). Затем верни `__set__`, но убери `__slots__ = ()` у `Partner` и объясни, почему `p.name = 'x'` всё равно идёт через дескриптор.
2. **One2many.** Добавь `One2many(comodel_name, inverse_name)`: в кэше ничего не храни, в `__get__` отбирай записи comodel, у которых inverse-поле указывает на текущую запись (для этого Env должен знать все id модели). Проверь `p.order_ids`.
3. **Compute со своим кэшем.** Добавь параметр `compute='_compute_display'` и `depends=('name', 'age')`: на промахе кэша поле вызывает метод модели и кладёт результат в кэш, а `__set__` у любого поля из `depends` инвалидирует кэш вычисляемого. Какая структура нужна, чтобы по полю быстро найти зависящие от него? (В Odoo для этого реестр строит `_field_triggers`.)
4. **Сравни с Odoo.** Прочитай `Field.__get__` и `Many2one.convert_to_record` в `odoo/orm/fields.py` и `odoo/orm/fields_relational.py` своей версии и выпиши три вещи, которые Odoo делает на промахе кэша, а наша мини-ORM — нет.

## 9. Вопросы для самопроверки

1. Почему ORM-поле должно быть именно data-дескриптором, а не non-data? Что пойдёт не так, если у поля будет только `__get__`, а у записи — обычный `__dict__`? Зачем `__get__` возвращает `self`, когда `record is None`?
2. В какой момент вызывается `__set_name__` и что он позволяет сделать без метакласса? Покажи, как неаккуратная реализация `_fields` через `getattr(owner, '_fields', {})` ломает наследование моделей и как это исправить.
3. Почему Odoo хранит значения полей в кэше окружения, а не в атрибутах объекта записи? Назови минимум три выгоды и одну типичную проблему такого решения на практике.

## Источники

- [Descriptor HowTo Guide](https://docs.python.org/3/howto/descriptor.html) — в конце разобран похожий пример валидирующих полей и ORM на дескрипторах
- [Data model: implementing descriptors и ](https://docs.python.org/3/reference/datamodel.html#implementing-descriptors)[`__set_name__`](https://docs.python.org/3/reference/datamodel.html#implementing-descriptors)
- [PEP 487 — Simpler customisation of class creation](https://peps.python.org/pep-0487/) (`__set_name__` и `__init_subclass__`)
- [collections.abc](https://docs.python.org/3/library/collections.abc.html)
- [odoo/orm/fields.py](https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py) и [odoo/orm/models.py](https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py) (ветка 19.0)
- Fluent Python, 2-е изд., Лучано Рамальо — глава 23 «Attribute Descriptors»
