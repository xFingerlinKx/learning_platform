---
title: dataclass, attrs или pydantic — как dataclass генерирует __hash__
slug: dataclass-attrs-pydantic-hash
direction: backend
module: typing-data-models
order: 360
level: advanced
kind: lesson
est_minutes: 25
summary: Сравнение dataclass, attrs и pydantic, генерация методов dataclass и правила, по которым выбирается __hash__ (eq, frozen, unsafe_hash).
outcomes:
- 'Контракт хеширования: с чего всё начинается'
- Что на самом деле делает @dataclass
- 'Как генерируется __hash__: таблица _hash_action'
- Ловушки, которые любят на собеседованиях
prerequisites: []
tags:
- python
- dataclasses
- attrs
- pydantic
applies_to:
- python-3.13
- odoo-19
sources:
- title: https://docs.python.org/3/library/dataclasses.html
  url: https://docs.python.org/3/library/dataclasses.html
- title: https://peps.python.org/pep-0557/
  url: https://peps.python.org/pep-0557/
- title: https://docs.python.org/3/reference/datamodel.html#object.__hash__
  url: https://docs.python.org/3/reference/datamodel.html#object.__hash__
- title: https://www.attrs.org/en/stable/
  url: https://www.attrs.org/en/stable/
- title: https://docs.pydantic.dev/latest/concepts/models/
  url: https://docs.pydantic.dev/latest/concepts/models/
status: published
updated: 2026-12-20
lang: ru
---

Модуль 1.5 · типизация и модели данных, урок 8: контракт `__eq__`/`__hash__` и что делает `type`, когда ты определяешь только `__eq__`; как `@dataclass` собирает исходный код методов и выполняет его через `exec`; таблица `_hash_action` и правило выбора полей для хеша; ловушки `unsafe_hash`, `frozen` и `slots=True`; чем от этого отличаются attrs и pydantic v2; и как в Odoo 19 устроены `__hash__` у recordset, `AliasError` и `Procurement` · \~25 минут

В [Урок #35: ленивые аннотации в Python 3.14 — PEP 649, PEP 749 и annotationlib](/directions/backend/lessons/lazy-annotations-pep-649-annotationlib/) мы видели, что на 3.14 `dataclasses` читает аннотации класса через `annotationlib` в формате `FORWARDREF`. Сегодня разберём, что он делает с полями дальше. На собеседованиях здесь два классических вопроса: «dataclass, attrs или pydantic?» и «как dataclass генерирует `__hash__`?». Первый обычно задают, чтобы проверить инженерное мышление, второй — чтобы проверить, понимаешь ли ты контракт хеширования. Ответ «frozen делает объект хешируемым» засчитают наполовину. Полный ответ — это таблица из четырёх флагов и одна эвристика, и мы их сейчас разберём.

Окружение: CPython **3.12.16, 3.13.5, 3.14.10**, attrs **26.1.0**, pydantic **2.14.4**. Odoo — ветка 19.0, коммит `c647cc9`, поиск через `git grep` по всему дереву. Весь вывод ниже — из реальных прогонов.

## 1. Контракт хеширования: с чего всё начинается

`dict` и `set` — хеш-таблицы. Поиск ключа идёт в два шага: сначала `hash(key)` выбирает слот, потом кандидаты в слоте сравниваются через `is`, а затем через `==`. Отсюда два правила, которые должен соблюдать любой хешируемый объект:

1. **Если `a == b`, то `hash(a) == hash(b)`.** Иначе два равных ключа попадут в разные слоты, и `dict` их не найдёт. Обратное не требуется: коллизии хешей допустимы.
2. **Хеш не меняется, пока объект лежит в контейнере.** Таблица запомнила слот по старому хешу. Если поменять поле, от которого зависит хеш, объект «потеряется».

Поэтому у `object` по умолчанию `__eq__` — это сравнение identity, а `__hash__` считается от адреса: оба правила выполняются автоматически. Но стоит тебе определить в теле класса только `__eq__`, `type` при создании класса сам кладёт в его `__dict__` значение `__hash__ = None`. Объект становится нехешируемым — Python защищает тебя от нарушения правила 1:

```py
class Base:
    def __eq__(self, other):
        return True

print(Base.__dict__['__hash__'])   # None
hash(Base())                       # TypeError: unhashable type: 'Base'
```

Запомни эту деталь: `None` в `__dict__` рядом с `__eq__` — «неявный», его поставил интерпретатор. Ниже `dataclasses` будет отличать его от `__hash__ = None`, написанного руками.

## 2. Что на самом деле делает @dataclass

`@dataclass` — это не метакласс и не магия, а обычная функция, которая получает готовый класс и **дописывает в него методы**. Шаги `_process_class`:

1. Собрать поля: пройти по MRO и взять `__dataclass_fields__` баз, затем аннотации самого класса (на 3.14 — `annotationlib.get_annotations(cls, format=FORWARDREF)`, см. [Урок #35: ленивые аннотации в Python 3.14 — PEP 649, PEP 749 и annotationlib](/directions/backend/lessons/lazy-annotations-pep-649-annotationlib/)). `ClassVar` пропускаются, `InitVar` идут только в `__init__`.
2. Для каждого поля создать объект `Field` с атрибутами `default`, `default_factory`, `init`, `repr`, `compare`, `hash`, `kw_only`. Всё это сохраняется в `cls.__dataclass_fields__`, параметры декоратора — в `cls.__dataclass_params__`.
3. Сгенерировать **исходный текст** методов строками: `__init__`, `__repr__`, `__eq__`, при `order=True` — `__lt__` и компанию, при `frozen=True` — `__setattr__`/`__delattr__`, и, возможно, `__hash__`.
4. Выполнить этот текст через `exec` и положить функции в класс.

Шаг 4 менялся между версиями. В 3.12 функция `_create_fn` вызывала `exec` **на каждый метод**. В 3.13 появился `_FuncBuilder`: он копит тексты всех методов и делает **один** `exec` на класс — так класс создаётся быстрее, особенно когда датаклассов в модуле много. Упрощённо то, что выполняется, выглядит так (это комментарий прямо из `dataclasses.py` 3.14):

```py
def __create_fn__():
    def __init__(self, x, y):
        self.x = x
        self.y = y
    @recursive_repr
    def __repr__(self):
        return f"cls(x={self.x!r},y={self.y!r})"
    return __init__, __repr__
```

Практическое следствие: у сгенерированных методов **нет исходника в файле**. `inspect.getsource(F.__hash__)` на всех трёх версиях даёт `OSError: could not get source code`. Зато байткод обычный: у `F.__hash__.__code__.co_names` видно `('hash', 'a')`.

Мост к Odoo: `MetaModel` и `_build_model` тоже собирают класс во время выполнения, но не генерируют текст. Они собирают `type(...)` из готовых баз. `dataclasses` идёт другим путём — генерирует код, потому что так быстрее: сгенерированный `__init__` — это плоская функция с явными присваиваниями, без цикла по полям в рантайме.

## 3. Как генерируется `__hash__`: таблица \_hash\_action

Решение о `__hash__` принимается по ключу из четырёх булевых значений: `(unsafe_hash, eq, frozen, has_explicit_hash)`. Это буквально словарь `_hash_action` на 16 записей в `dataclasses.py`, одинаковый в 3.12, 3.13 и 3.14. Четвёртый флаг вычисляется так:

```py
class_hash = cls.__dict__.get('__hash__', MISSING)
has_explicit_hash = not (class_hash is MISSING or
                         (class_hash is None and '__eq__' in cls.__dict__))
```

То есть «свой `__hash__`» — это любой `__hash__` в `__dict__` класса, **кроме** `None`, стоящего рядом с `__eq__`: такой `None` считается неявным, поставленным `type` (раздел 1). Сами разработчики в комментарии называют это эвристикой: ручное `__hash__ = None` вместе с ручным `__eq__` не отличить от неявного.

Что выходит на практике (проверено на 3.12/3.13/3.14, результат одинаковый):

| Параметры `@dataclass` | Что лежит в `cls.__dict__['__hash__']` | Итог |
| --- | --- | --- |
| по умолчанию (`eq=True`) | `None` | нехешируемый: `hash()` даёт `TypeError` |
| `eq=False` | ничего, наследуется | хеш по identity от `object` |
| `frozen=True` | сгенерированная функция | хеш по полям |
| `unsafe_hash=True` | сгенерированная функция | хеш по полям, даже если класс изменяемый |
| свой `__hash__` в теле | твой метод | dataclass его не трогает |
| `unsafe_hash=True` и свой `__hash__` | — | `TypeError: Cannot overwrite attribute __hash__` |

Логика простая: если `dataclass` генерирует `__eq__` по полям, то хеш от identity нарушил бы правило 1, а хеш по полям у изменяемого объекта нарушил бы правило 2. Поэтому по умолчанию — `None`. Хеш по полям безопасен только тогда, когда поля не меняются (`frozen=True`), или когда ты явно сказал «я отвечаю за это сам» (`unsafe_hash=True`).

Сам метод генерирует `_hash_add`:

```py
def _hash_add(cls, fields, func_builder):
    flds = [f for f in fields if (f.compare if f.hash is None else f.hash)]
    self_tuple = _tuple_str('self', flds)
    func_builder.add_fn('__hash__', ('self',),
                        [f'  return hash({self_tuple})'],
                        unconditional_add=True)
```

Правило выбора полей: если у `field()` задан `hash`, берётся он, иначе — `compare`. Поле с `compare=False` автоматически выпадает и из `__eq__`, и из `__hash__`, и контракт сохраняется. А `hash=False` при `compare=True` выкидывает поле только из хеша — это тоже законно, потому что равные объекты всё равно получат равные хеши. Для класса ниже сгенерированное тело — `return hash((self.a,))`:

```py
@dataclass(frozen=True)
class F:
    a: int
    b: list = field(default_factory=list, hash=False)   # в eq, но не в хеше
    c: str = field(default='', compare=False)           # ни в eq, ни в хеше

hash(F(1, [1])) == hash((1,))   # True
```

Обрати внимание на `b: list`. Без `hash=False` `hash(F(1, [1]))` упал бы с `TypeError: unhashable type: 'list'` — не при создании класса, а при первом вызове `hash()`. `frozen` не делает поля хешируемыми.

## 4. Ловушки, которые любят на собеседованиях

### unsafe\_hash на изменяемом объекте

```py
@dataclass(unsafe_hash=True)
class U:
    x: int

u = U(1)
s = {u}
u.x = 2
print(u in s)      # False — ищем в слоте hash((2,)), а лежит в слоте hash((1,))
print(U(1) in s)   # False — слот тот, но u == U(1) уже ложно
```

Объект физически в множестве, но найти его нельзя никаким ключом. Это нарушение правила 2. `unsafe_hash=True` оправдан, только если объект «логически неизменяемый», но `frozen` по какой-то причине не подходит (например, поля дозаполняются один раз сразу после создания).

### frozen — не глубокая неизменяемость

`frozen=True` генерирует `__setattr__`/`__delattr__`, которые бросают `FrozenInstanceError` (подкласс `AttributeError`, сообщение `cannot assign to field 'a'`). Но:

- список внутри frozen-объекта по-прежнему меняется;
- `object.__setattr__(f, 'a', 99)` обходит защиту, и хеш тихо меняется. Именно так сам `__init__` frozen-класса присваивает поля: в сгенерированном коде стоит `__dataclass_builtins_object__.__setattr__(self, 'a', a)`. Этот же приём законно использовать в `__post_init__`;
- нельзя унаследовать frozen-класс от не-frozen и наоборот: `TypeError: cannot inherit frozen dataclass from a non-frozen one`.

### Изменяемые значения по умолчанию

С ловушкой изменяемого аргумента по умолчанию мы уже знакомы. `dataclass` защищает от неё, но проверка устроена интересно: с 3.11 он запрещает любой default, у класса которого `__hash__ is None`. Поэтому `x: list = []` даёт `ValueError: mutable default <class 'list'> for field x is not allowed: use default_factory`, и тот же `ValueError` получит экземпляр **любого** нехешируемого класса, в том числе обычного датакласса. Нехешируемость здесь используется как признак изменяемости.

### Равенство и подклассы

Сгенерированный `__eq__` начинается с `if other.__class__ is self.__class__:`. Поэтому для `class C(B): pass` получаем `B(1) == C(1)` → `False`, хотя хеши одинаковые. Контракт не нарушен, но объекты базового класса и подкласса с одними полями не схлопнутся в `set`.

### slots=True создаёт новый класс

`__slots__` нельзя добавить к уже созданному классу, поэтому `_add_slots` создаёт **новый** класс и возвращает его. Методы, использующие `super()` без аргументов или `__class__`, держат в ячейке `__class__` (урок #3 про `super`) **старый** класс. Мой прогон:

```txt
3.12.16  super().__repr__() в slots-датаклассе -> TypeError: super(type, obj): obj must be an instance or subtype of type
3.13.5   __class__ is type(self) -> False
3.14.10  __class__ is type(self) -> True, super() работает
```

В 3.14 добавили `_update_func_cell_for__class__`: после создания нового класса `dataclasses` переписывает ячейку `__class__` у функций и у `fget`/`fset`/`fdel` свойств. На 3.12–3.13 в slots-датаклассах используй `super(Cls, self)` явно.

## 5. attrs: «старший брат»

attrs появился в 2015 году, и PEP 557 прямо называет его источником вдохновения для `dataclasses`. Механизм тот же — генерация кода, — а правило для хеша совпадает: `@attrs.define` даёт `__hash__ = None`, `@attrs.frozen` — хеш по полям, `unsafe_hash=True` — хеш у изменяемого класса. Отличия, ради которых его выбирают:

- **slots по умолчанию.** У `@attrs.define` класс сразу получает `__slots__ = ('x', '__weakref__')`.
- **validators и converters:** `attrs.field(converter=int, validator=attrs.validators.ge(0))` → `A4('5')` даёт `A4(x=5)`, а `A4(-1)` — `ValueError: 'x' must be >= 0: -1`. Это проверки, которые ты пишешь сам, а не валидация по аннотациям.
- `eq=False` у поля работает как `compare=False` у dataclass: `hash(A2(1, [1])) == hash(A2(1, [2]))`.
- Это отдельная зависимость. Зато новые возможности появляются раньше, чем в stdlib, и не привязаны к версии Python.

## 6. pydantic v2: другая задача

pydantic решает другую задачу: **валидацию и приведение внешних данных к типам из аннотаций**. Ядро v2 — `pydantic-core` на Rust, который строит валидатор по схеме модели. Отсюда поведение:

```py
class P1(BaseModel):
    x: int

P1(x="7").x            # 7 — lax-режим приводит строку к int
P1(x="abc")             # ValidationError: 1 ошибка, type='int_parsing'
hash(P1(x=1))           # TypeError: unhashable type: 'P1'

class P2(BaseModel):
    model_config = ConfigDict(frozen=True)
    x: int

hash(P2(x=1)) == hash(P2(x=1))   # True
P2(x=1).x = 2                    # ValidationError, type='frozen_instance'
```

Логика хеша та же, что у dataclass: изменяемая модель нехешируема, `frozen=True` даёт хеш. А `@dataclass` типы не проверяет вообще: `D('oops')` спокойно создаёт `D(x='oops')`.

У валидации есть цена. Мой замер создания объекта с одним полем на 3.14.10 (минимум из 5 серий по 200 000 вызовов; порядок величин, а не бенчмарк):

```txt
dataclass          ~70 нс
dataclass slots    ~63 нс
attrs.define       ~64 нс
pydantic BaseModel ~461 нс
```

## 7. Что выбирать

| Задача | Выбор | Почему |
| --- | --- | --- |
| Внутренний value object в домене | `@dataclass(frozen=True, slots=True)` | stdlib, хеш, нет зависимостей, данные уже проверены |
| Нужны инварианты, конвертеры, slots на старых Python | attrs | валидаторы и конвертеры там, где они нужны, без цены на каждый объект |
| Граница системы: JSON вебхука, API, конфиги | pydantic | валидация, приведение типов, JSON Schema, понятные ошибки (FastAPI отдаёт 422, см. [Урок #29: зачем аннотации — \_\_annotations\_\_ в рантайме, mypy и pyright, рантайм-валидация в pydantic и FastAPI](/directions/backend/lessons/annotations-mypy-pyright-pydantic/)) |
| Горячий путь с миллионами объектов | dataclass или attrs со slots, либо кортеж | pydantic в разы дороже на создании |
| Неизменяемая запись, которую распаковывают как кортеж | `NamedTuple` | это настоящий `tuple`, но и `==` у него кортежный |

Взрослый ответ на собеседовании звучит так: **pydantic на границе, dataclass внутри**. Сырые данные валидируются один раз на входе и превращаются в доменные объекты, которые дальше никто не перепроверяет. А `Protocol` из [Урок #31: Protocol против ABC — структурная и номинальная типизация, ABCMeta изнутри и runtime_checkable](/directions/backend/lessons/protocol-vs-abc/) описывает, что домену нужно от этих объектов.

## 8. Мост к Odoo 19

**В ядре нет датаклассов.** `git grep '@dataclass'` по `odoo/` даёт ноль совпадений. Все пары `__eq__`/`__hash__` в ORM написаны руками: `orm/models.py`, `orm/domains.py` (шесть классов доменов), `orm/environments.py`, `orm/identifiers.py`, `orm/fields_properties.py`.

**Recordset** — хрестоматийный пример контракта:

```py
# odoo/orm/models.py, BaseModel
def __eq__(self, other):
    """ Test whether two recordsets are equivalent (up to reordering). """
    try:
        return self._name == other._name and set(self._ids) == set(other._ids)
    ...

def __hash__(self):
    return hash((self._name, frozenset(self._ids)))
```

Хеш строится ровно из того, что участвует в `__eq__`: модель и **множество** id. Порядок не важен ни там, ни там. `env` в равенство не входит, поэтому `rec == rec.with_context(lang='ru_RU')` даёт `True`, и это один ключ в `dict`. Правило 2 соблюдается, потому что recordset неизменяем по `_ids`: операции `|`, `-`, `filtered` возвращают новые recordset’ы. Если бы ты кешировал по recordset’у с учётом контекста, пришлось бы класть контекст в ключ самому.

**`AliasError`** в `addons/mail/tools/alias_error.py` — образцовый frozen-датакласс:

```py
@dataclass(frozen=True)
class AliasError:
    code: str
    message: str = field(default='', compare=False)
    is_config_error: bool = field(default=False, compare=False)
```

`message` — переведённый текст, и на разных языках он разный. `compare=False` убирает его и из `__eq__`, и, по правилу `_hash_add`, из `__hash__`. Две ошибки с одним `code` равны и одинаково хешируются, на каком бы языке ни было сообщение.

**`Procurement`** в `stock/models/stock_rule.py` — `NamedTuple` с последним полем `values: dict`. Кортеж хешируется по всем элементам, так что `hash(procurement)` упадёт с `TypeError: unhashable type: 'dict'`, а `==` сравнит и словари `values`. Если захочешь дедуплицировать закупки по «продукт, локация, компания», `NamedTuple` не поможет — нужен свой ключ. Это и есть практическое задание.

**`api_doc`** (`addons/api_doc/controllers/api_doc.py`) использует обычные `@dataclasses.dataclass` (`Signature` с полем `parameters: dict[str, Param]` и другие). Они нехешируемы, и это правильно: это изменяемые DTO для JSON, ключами они не служат.

## 9. Пример: всё в одном файле

```py
import dataclasses
from dataclasses import dataclass, field

@dataclass(frozen=True, slots=True)
class Money:
    amount_cents: int
    currency: str
    note: str = field(default='', compare=False)   # не в eq и не в hash

a = Money(1000, 'BYN', 'аванс')
b = Money(1000, 'BYN', 'остаток')
assert a == b and hash(a) == hash(b) and len({a, b}) == 1

try:
    a.amount_cents = 5
except dataclasses.FrozenInstanceError as e:
    print(e)                                     # cannot assign to field 'amount_cents'

print(Money.__dict__['__hash__'])                # <function Money.__hash__ ...>
print([(f.name, f.hash, f.compare) for f in dataclasses.fields(Money)])
print(Money.__dataclass_params__)
```

## 10. Практическое задание (40–60 минут)

Сделай хешируемую альтернативу `Procurement` из Odoo, которую можно дедуплицировать и суммировать. Файл `solution.py`:

1. `ProcKey` — frozen-датакласс со `slots` и полями `product_id`, `location_id`, `company_id` (`int`).
2. `Procurement` — frozen-датакласс с полями `key: ProcKey`, `qty: float`, `values: Mapping[str, Any]`. Равенство и хеш — **только по `key`**. `values` должен стать по-настоящему неизменяемым: подсказка — `__post_init__`, `object.__setattr__` и `types.MappingProxyType`.
3. `merge(procs) -> dict[ProcKey, float]` — суммирует `qty` по ключу.
4. Тесты должны пройти на 3.13 и 3.14:

```py
import dataclasses, pytest
from solution import ProcKey, Procurement, merge

def test_hash_eq():
    a = Procurement(ProcKey(1, 8, 1), 2.0, {"origin": "SO1"})
    b = Procurement(ProcKey(1, 8, 1), 5.0, {"origin": "SO2"})
    assert a == b and hash(a) == hash(b) and len({a, b}) == 1

def test_frozen_deep():
    a = Procurement(ProcKey(1, 8, 1), 2.0, {"x": 1})
    with pytest.raises(dataclasses.FrozenInstanceError):
        a.qty = 3
    with pytest.raises(TypeError):
        a.values["x"] = 2

def test_merge():
    k = ProcKey(1, 8, 1)
    r = merge([Procurement(k, 2.0), Procurement(k, 3.0), Procurement(ProcKey(2, 8, 1), 1.0)])
    assert r == {k: 5.0, ProcKey(2, 8, 1): 1.0}

def test_no_dict():
    assert not hasattr(ProcKey(1, 2, 3), "__dict__")
```

5. Бонус: напиши, какое тело `__hash__` сгенерировал `dataclasses` для `Procurement`. Проверь себя через `Procurement.__hash__.__code__.co_names` и `dis.dis(Procurement.__hash__)`.

## 11. Вопросы для самопроверки

1. В каких случаях `@dataclass` генерирует `__hash__`, когда ставит `None`, а когда ничего не трогает? Что такое `has_explicit_hash` и почему `__hash__ = None` рядом с `__eq__` не считается «своим» хешем?
2. Объясни на `set`, что ломается при `unsafe_hash=True` на изменяемом классе. Почему тогда Odoo может определить `__hash__` у recordset, и почему `rec` и `rec.with_context(...)` — один и тот же ключ в словаре?
3. dataclass, attrs или pydantic: что ты выберешь (а) для доменного value object, (б) для входящего JSON платёжного вебхука, (в) для горячего цикла на миллион объектов — и почему? Где бы ты провёл границу «pydantic → dataclass» в интеграции Odoo с внешним API?

## Шпаргалка

| Что | Как запомнить |
| --- | --- |
| Контракт | `a == b` ⇒ равные хеши; хеш не меняется, пока объект в контейнере |
| Только `__eq__` в теле | `type` ставит `__hash__ = None` |
| Ключ таблицы | `(unsafe_hash, eq, frozen, has_explicit_hash)` |
| По умолчанию | `__hash__ = None` |
| `frozen=True` или `unsafe_hash=True` | `return hash((self.a, ...))` |
| Поле в хеше | `f.hash`, а если `None`, то `f.compare` |
| Генерация кода | 3.12: exec на метод; 3.13+: один exec на класс |
| `slots=True` | новый класс; ячейка `__class__` чинится только с 3.14 |
| attrs | то же правило хеша, slots по умолчанию, validators и converters |
| pydantic v2 | валидация на Rust, нехешируем без `frozen=True`, в разы дороже на создании |
| Odoo recordset | `hash((_name, frozenset(_ids)))`, env не учитывается |

## Источники

- Документация `dataclasses`: [https://docs.python.org/3/library/dataclasses.html](https://docs.python.org/3/library/dataclasses.html)
- PEP 557 — Data Classes: [https://peps.python.org/pep-0557/](https://peps.python.org/pep-0557/)
- Модель данных, `object.__hash__`: [https://docs.python.org/3/reference/datamodel.html#object.\_\_hash\_\_](https://docs.python.org/3/reference/datamodel.html#object.__hash__)
- attrs: [https://www.attrs.org/en/stable/](https://www.attrs.org/en/stable/) (раздел «Why not…»)
- pydantic, модели и `frozen`: [https://docs.pydantic.dev/latest/concepts/models/](https://docs.pydantic.dev/latest/concepts/models/)
- Исходники: `Lib/dataclasses.py` в CPython 3.12–3.14; Odoo 19.0 — `odoo/orm/models.py`, `addons/mail/tools/alias_error.py`, `addons/stock/models/stock_rule.py`.
