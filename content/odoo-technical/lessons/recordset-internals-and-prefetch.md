---
title: Recordset изнутри — _ids, _prefetch_ids, browse и где теряется prefetch
slug: recordset-internals-and-prefetch
direction: odoo-technical
module: orm-core
order: 10
level: advanced
kind: lesson
est_minutes: 20
summary: Из чего состоит recordset (env, _ids, _prefetch_ids), как browse и итерация делят prefetch и какие операции его сохраняют или сбрасывают.
outcomes:
- 'Три слота recordset: env, _ids и _prefetch_ids'
- Как browse, итерация и chunk по 1000 влияют на prefetch
- Какие операции сохраняют prefetch, а какие обнуляют его
- Семантика методов-«дандеров», NewId и _origin
prerequisites: []
tags:
- orm
- recordset
- prefetch
- performance
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
status: published
updated: 2026-12-09
lang: ru
---

::: note
Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0).
:::

## 1. Тема и зачем она нужна

Модуль 1 закончился на том, как registry превращает код в классы моделей и схему базы. С этого урока начинаем **модуль 2 — ядро ORM**. Первый шаг: из чего состоит recordset. Это объект ровно из трёх слотов: `env`, `_ids` и `_prefetch_ids`. От третьего слота зависит, сколько SQL-запросов сделает ваш код. Зачем это в реальных проектах:

- Цикл `for i in range(len(recs)): recs[i].name` и цикл `for rec in recs: rec.name` выглядят одинаково, но первый делает **N запросов**, а второй — один на каждые 1000 записей. Причина в одной строке `__getitem__`.
- После `filtered()`, `&`, `|`, `-` и `+` prefetch-множество «сбрасывается» до самого результата. Иногда это ускоряет код, иногда даёт N+1 во вложенных циклах.
- `order.partner_id.name` в цикле по 5000 заказам не делает 5000 запросов к `res_partner`. Это заслуга `PrefetchMany2one`, и полезно понимать, как он устроен.
- `rec == other` сравнивает **множества** id без учёта порядка, а запись, созданная через `new(origin=...)`, **не равна** своему оригиналу. На этом ломаются onchange-методы и тесты.
- `search()` не читает ни одного поля: он только получает id. Разница с `search_fetch()` видна в логе SQL.

## 2. Recordset — это три слота

Файл [`odoo/orm/models.py`](https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py), класс `BaseModel`:

```python
__slots__ = ['env', '_ids', '_prefetch_ids']
```

```python
def __init__(self, env: Environment, ids: tuple[IdType, ...], prefetch_ids: Reversible[IdType]):
    """ Create a recordset instance.

    :param env: an environment
    :param ids: a tuple of record ids
    :param prefetch_ids: a reversible iterable of record ids (for prefetching)
    """
    self.env = env
    self._ids = ids
    self._prefetch_ids = prefetch_ids
```

1. `__slots__` — у recordset нет `__dict__`, поэтому нельзя «подвесить» на него произвольный атрибут, а создание объекта дешёвое. ORM создаёт recordset'ы миллионами (каждая итерация цикла — новый объект).
2. `env` — окружение (cursor, uid, context, su и общий кэш транзакции; подробно — в следующем уроке).
3. `_ids` — **кортеж** id. Тип `IdType` из [`odoo/orm/identifiers.py`](https://github.com/odoo/odoo/blob/19.0/odoo/orm/identifiers.py) — это `int | NewId | str`.
4. `_prefetch_ids` — любой **reversible iterable** id: кортеж, `OriginIds`, `PrefetchMany2one`, `ReversedIterable`… Важно, что это не обязательно кортеж и не обязательно материализованная коллекция.

Сами значения полей в recordset **не хранятся**. Комментарий прямо над `__init__`: *«the records themselves are represented by their cache dictionary … the global cache is only an index to "resolve" a record 'id'»*. Recordset — это «указатель» в кэш транзакции.

Откуда берётся первый, пустой recordset — [`odoo/orm/environments.py`](https://github.com/odoo/odoo/blob/19.0/odoo/orm/environments.py):

```python
def __getitem__(self, model_name: str) -> BaseModel:
    """ Return an empty recordset from the given model. """
    return self.registry[model_name](self, (), ())
```

`self.registry[model_name]` — это итоговый класс, собранный в уроке 2. `env['res.partner']` — просто экземпляр этого класса с пустыми `_ids` и `_prefetch_ids`.

## 3. `browse`: prefetch = сами id

```python
@api.private
def browse(self, ids: int | typing.Iterable[IdType] = ()) -> Self:
    if not ids:
        ids = ()
    elif ids.__class__ is int:
        ids = (ids,)
    else:
        ids = tuple(ids)
    return self.__class__(self.env, ids, ids)
```

1. Пустое значение → `()`.
2. `ids.__class__ is int` — проверка точного типа, а не `isinstance` (быстрее и не пропускает `bool`: `browse(True)` попадёт в ветку `tuple(True)` и упадёт с `TypeError`).
3. Любой iterable превращается в кортеж. Генератор, `OrderedSet` или объект `Query` здесь **материализуются**.
4. Главное: `self.__class__(self.env, ids, ids)` — **prefetch-множество = ровно эти id**, и это один и тот же объект кортежа. Эта идентичность пригодится в разделе 6.

Значит, `browse` всегда «забывает» прежний `_prefetch_ids`. Всё, что внутри ORM строит результат через `self.browse(...)`, сбрасывает prefetch.

### Как `search()` получает recordset

```python
def search(self, domain, offset=0, limit=None, order=None) -> Self:
    return self.search_fetch(domain, [], offset=offset, limit=limit, order=order)
```

`search` = `search_fetch` с **пустым** списком полей. В `search_fetch` вызывается `_search` (строит `Query`), затем `_fetch_query(query, fields_to_fetch)`. Для `field_names=[]` метод `_determine_fields_to_fetch` возвращает `[]`, и в `_fetch_query` срабатывает ветка:

```python
else:
    fetched = self.browse(query)
```

`browse(query)` делает `tuple(query)`, а `Query.__iter__` ([`odoo/tools/query.py`](https://github.com/odoo/odoo/blob/19.0/odoo/tools/query.py)) выполняет `SELECT id ...` через `get_result_ids()`. Итог: **`search()` = один запрос за id, в кэше ни одного поля**. `search_fetch(domain, ['name', 'email'])` в том же одном запросе читает колонки и кладёт их в кэш через `field._insert_cache(fetched, values)`.

## 4. Где `_prefetch_ids` реально используется

Файл [`odoo/orm/fields.py`](https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py), `Field.__get__` при промахе кэша для хранимого поля реальной записи:

```python
if self.store and record_id:
    # real record: fetch from database
    recs = self._to_prefetch(record)
    try:
        recs._fetch_field(self)
        fallback_single = False
    except AccessError:
        if len(recs) == 1:
            raise
        fallback_single = True
    if fallback_single:
        record._fetch_field(self)
```

```python
def _to_prefetch(self, record: ModelType) -> ModelType:
    """ Return a recordset including ``record`` to prefetch the field. """
    ids = expand_ids(record.id, record._prefetch_ids)
    field_cache = self._get_cache(record.env)
    prefetch_ids = (id_ for id_ in ids if id_ not in field_cache)
    return record.browse(itertools.islice(prefetch_ids, PREFETCH_MAX))
```

1. `expand_ids` ([`odoo/orm/utils.py`](https://github.com/odoo/odoo/blob/19.0/odoo/orm/utils.py)) отдаёт сначала саму запись, затем уникальные id из `_prefetch_ids` **того же вида** (все реальные или все `NewId`).
2. Отбрасываются id, у которых значение этого поля уже есть в кэше.
3. `islice(..., PREFETCH_MAX)` — не больше **1000** записей (`PREFETCH_MAX = 1000` в `odoo/tools/constants.py`).
4. `_fetch_field` читает не одно поле, а все поля модели с тем же значением `prefetch` (группа prefetch), доступные пользователю, если в контексте не `prefetch_fields=False`.
5. Если на prefetch-множестве случился `AccessError` (например, из-за record rules для соседних записей), ORM повторяет чтение **только для одной записи** — ошибка не «заражает» доступ к текущей записи.

То есть `_prefetch_ids` — это ответ на вопрос «**кого ещё** прочитать заодно, раз уж всё равно идём в базу».

## 5. Итерация и chunk по 1000

```python
def __iter__(self) -> Iterator[Self]:
    """ Return an iterator over ``self``. """
    ids = self._ids
    size = len(ids)
    if size <= 1:
        # detect and handle small recordsets (single `1f`)
        # early return if no records and avoid allocation if we have a one
        if size == 1:
            yield self
        return
    cls = self.__class__
    env = self.env
    prefetch_ids = self._prefetch_ids
    if size > PREFETCH_MAX and prefetch_ids is ids:
        for sub_ids in split_every(PREFETCH_MAX, ids):
            for id_ in sub_ids:
                yield cls(env, (id_,), sub_ids)
    else:
        for id_ in ids:
            yield cls(env, (id_,), prefetch_ids)
```

1. Для одной записи итератор отдаёт **сам `self`**, без нового объекта.
2. Каждая запись цикла — новый recordset из одной записи, но с **общим** `prefetch_ids`. Поэтому первое чтение `rec.name` в цикле подтянет `name` (и всю группу prefetch) сразу для пачки.
3. `prefetch_ids is ids` — проверка **идентичности**, а не равенства: она истинна, когда recordset пришёл из `browse`/`search` (раздел 3). Тогда большой набор режется на куски по 1000, и каждая запись получает prefetch = **свой кусок**. Без этого `expand_ids` для записи №4500 начинал бы обход с первых id и каждый раз пропускал уже прочитанные.
4. Если prefetch задан явно (`with_prefetch`, связанные записи), берётся общий `prefetch_ids`, а ограничение до 1000 делает уже `_to_prefetch`.

`__reversed__` — то же самое в обратном порядке, prefetch оборачивается в `ReversedIterable`.

## 6. Какие операции сохраняют prefetch, а какие сбрасывают

**Сохраняют** (`self.__class__(..., self._prefetch_ids)` или `with_env`):

```python
def with_env(self, env: Environment) -> Self:
    return self.__class__(env, self._ids, self._prefetch_ids)

def sorted(self, key=None, reverse=False) -> Self:
    ...
    ids = tuple(item.id for item in sorted(self, key=key, reverse=reverse))
    return self.__class__(self.env, ids, self._prefetch_ids)

def grouped(self, key) -> dict[typing.Any, Self]:
    ...
    browse = functools.partial(type(self), self.env, prefetch_ids=self._prefetch_ids)
    return {key: browse(tuple(ids)) for key, ids in collator.items()}
```

Сюда же относятся `sudo()`, `with_user()`, `with_context()`, `with_company()`: все они вызывают `with_env(self.env(...))`. В docstring прямо написано: *«The returned recordset has the same prefetch object as `self`»*.

**Сбрасывают** (результат строится через `self.browse(...)` → prefetch = сам результат):

```python
def __getitem__(self, key):
    if isinstance(key, str):
        # important: one must call the field's getter
        return self._fields[key].__get__(self)
    elif isinstance(key, slice):
        return self.browse(self._ids[key])
    else:
        return self.browse((self._ids[key],))
```

```python
def filtered(self, func) -> Self:
    ...
    return self.browse(rec_id for rec_id, rec in zip(self._ids, self) if func(rec))
```

| Операция | Что будет в `_prefetch_ids` |
| --- | --- |
| `for rec in recs` | общий prefetch `recs` (или кусок ≤1000 после `browse`) |
| `recs[i]`, `recs[a:b]` | **только** `(id,)` / срез |
| `filtered`, `filtered_domain` | только отфильтрованные id |
| `a & b`, `a \| b`, `a - b`, `a + b`, `concat`, `union` | только id результата |
| `sorted`, `grouped`, `with_env`, `sudo`, `with_context`, `with_user`, `with_company` | prefetch исходного набора |
| `with_prefetch(ids)` | заданный iterable; без аргумента — `self._ids` |

Отсюда главная ловушка урока: `recs[i].name` в цикле — **отдельный SELECT на каждую итерацию**, потому что у `recs[i]` prefetch-множество из одной записи. Исправление без переписывания цикла: `recs[i].with_prefetch(recs._ids)`, но правильнее итерироваться по `recs` или заранее вызвать `recs.fetch([...])`.

Сброс prefetch — **не всегда плохо**. Если из 50 000 записей `filtered` оставил 20, чтение поля на этих 20 не потащит из базы 1000 ненужных соседей.

```python
def with_prefetch(self, prefetch_ids: Reversible[IdType] | None = None) -> Self:
    if prefetch_ids is None:
        prefetch_ids = self._ids
    return self.__class__(self.env, self._ids, prefetch_ids)
```

## 7. Prefetch связанных записей: `PrefetchMany2one`

Файл [`odoo/orm/fields_relational.py`](https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields_relational.py):

```python
def convert_to_record(self, value, record):
    # use registry to avoid creating a recordset for the model
    ids = () if value is None else (value,)
    prefetch_ids = PrefetchMany2one(record, self)
    return record.pool[self.comodel_name](record.env, ids, prefetch_ids)
```

```python
class PrefetchMany2one(Reversible):
    """ Iterable for the values of a many2one field on the prefetch set of a given record. """
    __slots__ = ('field', 'record')

    def __init__(self, record: BaseModel, field: Many2one):
        self.record = record
        self.field = field

    def __iter__(self):
        field_cache = self.field._get_cache(self.record.env)
        return unique(
            coid for id_ in self.record._prefetch_ids
            if (coid := field_cache.get(id_)) is not None
        )
```

1. `order.partner_id` возвращает recordset `res.partner` из одной записи, но его `_prefetch_ids` — **ленивый** объект, а не список.
2. При итерации он обходит prefetch-множество **заказа** и берёт из кэша значения `partner_id` для каждого заказа. Получаются все партнёры «соседних» заказов, без дублей (`unique`).
3. Ленивость важна: в момент создания объекта кэш мог быть заполнен не для всех заказов, а к моменту чтения `partner.name` — уже заполнен.
4. Итог для `for o in orders: o.partner_id.name`: запрос за полями заказов (пачка до 1000), затем **один** запрос за полями партнёров всей пачки, а не N.

Для one2many / many2many то же самое делает `PrefetchX2many`: он разворачивает все id коллекции у каждого соседа.

## 8. Семантика «дандер»-методов

```python
def __bool__(self) -> bool:
    return True if self._ids else False  # fast version of bool(self._ids)

def __eq__(self, other):
    """ Test whether two recordsets are equivalent (up to reordering). """
    try:
        return self._name == other._name and set(self._ids) == set(other._ids)
    except AttributeError:
        if other:
            warnings.warn(f"unsupported operand type(s) for \"==\": '{self._name}()' == '{other!r}'", stacklevel=2)
    return NotImplemented

def __hash__(self):
    return hash((self._name, frozenset(self._ids)))
```

- `==` — равенство **множеств**: `recs == recs.sorted('name')` → `True`, и `recs == recs + recs` → тоже `True` (дубли исчезают в `set`). Сравнение не с recordset вернёт `NotImplemented`, а для «истинного» операнда (непустая строка, ненулевое число) ещё и выдаст warning.
- `+` / `concat` **сохраняет дубли и порядок**, `|` / `union` убирает дубли (`OrderedSet`), `&` сохраняет порядок первого вхождения.
- `ensure_one` — распаковка `_id, = self._ids` вместо `len()`: по комментарию в коде это быстрее в «счастливом» случае.
- `__contains__` принимает и запись, и **имя поля**: `'email' in partner` проверяет `self._fields`.
- `__int__` → `self.id or 0`, `__repr__` → `res.partner(7, 18)`.

## 9. NewId, `ids` и `_origin`

```python
class NewId:
    __slots__ = ('origin', 'ref', '__hash')

    def __init__(self, origin=None, ref=None):
        self.origin = origin
        self.ref = ref
        self.__hash = hash(origin or ref or id(self))

    def __bool__(self):
        return False
```

```python
@property
def ids(self) -> list[int]:
    if all(self._ids):
        return list(self._ids)  # already real records
    return list(OriginIds(self._ids))
```

1. `NewId` всегда **ложен**. Поэтому `all(self._ids)` — быстрая проверка «все записи настоящие».
2. Для новых записей `ids` возвращает id **оригиналов** (`OriginIds` отбрасывает `NewId` без origin). `_origin` строит recordset из origin-id и оборачивает prefetch в `OriginIds`.
3. `new(values, origin=rec)` → `self.browse((NewId(origin, ref),))` и запись значений сразу в кэш (`_update_cache(values, validate=False)`).
4. Хеш `NewId(origin=5)` совпадает с `hash(5)`, но `NewId.__eq__` возвращает `True` только для другого `NewId`. Поэтому `new_rec == rec` → `False`, а `new_rec._origin == rec` → `True`.

## 10. Коротко о главном

- Recordset = `env` + `_ids` (кортеж) + `_prefetch_ids` (reversible iterable). Значения полей лежат в кэше транзакции, не в recordset.
- `env[model]` → `registry[model](env, (), ())`; `browse(ids)` → prefetch = те же id (тот же объект).
- `search()` = `search_fetch(domain, [])`: только `SELECT id`, поля не читаются.
- Промах кэша → `_to_prefetch`: сама запись + соседи из `_prefetch_ids` без значения в кэше, максимум 1000 → `_fetch_field` читает всю группу prefetch.
- `__iter__` сохраняет prefetch; после `browse` режет большие наборы на куски по 1000 (`prefetch_ids is ids`).
- `recs[i]`, срезы, `filtered`, `&`, `|`, `-`, `+` сбрасывают prefetch; `sorted`, `grouped`, `sudo`, `with_context`, `with_user`, `with_company` сохраняют; `with_prefetch` задаёт явно.
- Many2one/x2many отдают связанные записи с ленивым `PrefetchMany2one` / `PrefetchX2many` по prefetch-множеству родителя.
- `==` — сравнение множеств id; `NewId` ложен и не равен реальному id.

## 11. Практика на локальном Odoo 19

Запустите `./odoo-bin shell -d <db>` на базе с demo-данными.

1. Подготовьте данные и счётчик запросов (атрибут `sql_log_count` у курсора, `odoo/sql_db.py`):

```python
Partner = env['res.partner']
Partner.create([{'name': f'Lesson6 #{i}', 'email': f'l6_{i}@example.com'} for i in range(2500)])
env.cr.commit()

def q(fn):
    env.invalidate_all()
    c0 = env.cr.sql_log_count
    fn()
    return env.cr.sql_log_count - c0

recs = Partner.search([('name', '=like', 'Lesson6 #%')])
print(len(recs), recs._prefetch_ids is recs._ids)
```

2. Измерьте и **объясните каждое число** ссылками на код урока:

```python
print('A iter   ', q(lambda: [r.email for r in recs]))
print('B index  ', q(lambda: [recs[i].email for i in range(200)]))
print('C fixed  ', q(lambda: [recs[i].with_prefetch(recs._ids).email for i in range(200)]))
print('D filter ', q(lambda: [r.email for r in recs.filtered(lambda r: r.id % 2)]))
print('E sorted ', q(lambda: [r.email for r in recs.sorted('id desc')[:300]]))
print('F sudo   ', q(lambda: [r.sudo().email for r in recs[:500]]))
```

Подсказки: в A посчитайте куски по 1000; в D подумайте, читает ли `lambda r: r.id % 2` хоть одно поле; в E — что делает срез после `sorted`.

3. Проверьте prefetch связанных записей на продажах или счетах (если установлен `sale` или `account`):

```python
orders = env['sale.order'].search([], limit=50)
p = orders[0].partner_id
print(type(p._prefetch_ids).__name__)
print(q(lambda: [o.partner_id.country_id.code for o in orders]))
```

4. Поиграйте с равенством: `recs[:3] == recs[:3].sorted('name')`, `recs[:3] + recs[:3] == recs[:3]`, `len(recs[:3] + recs[:3])`, `len(recs[:3] | recs[:3])`. Затем `n = Partner.new({'name': 'x'}, origin=recs[0])` и выведите `n.id`, `bool(n.id)`, `n.ids`, `n == recs[0]`, `n._origin == recs[0]`.
5. Включите лог SQL (`--log-sql` при запуске shell) и сравните `Partner.search([...], limit=5)` с `Partner.search_fetch([...], ['name', 'email'], limit=5)` и последующим чтением `name`.
6. В конце удалите тестовых партнёров (`recs.unlink()` и `env.cr.commit()`).

## 12. Вопросы уровня эксперта

1. Объясните построчно, почему `for i in range(len(recs)): recs[i].email` даёт N+1, а `for r in recs: r.email` — нет. Какие строки `__getitem__`, `browse`, `__iter__` и `_to_prefetch` за это отвечают? Предложите три способа исправить первый вариант и назовите плюсы и минусы каждого.
2. У вас 60 000 записей из `search()`. Вы итерируетесь по `recs.sorted('date')` и читаете поле `name`. Сколько примерно будет SELECT'ов (не забудьте, что сам `sorted` читает `date`)? Какие записи попадут в каждую пачку и сколько работы сделает `expand_ids` по сравнению с итерацией по исходному `recs`? (Подсказка: `prefetch_ids is ids` в `__iter__` и `islice` в `_to_prefetch`.) Что изменится, если перед циклом вызвать `recs.fetch(['date', 'name'])`?
3. Цикл по 5000 заказам читает `o.partner_id.country_id.code`. Опишите, какие объекты лежат в `_prefetch_ids` у `o`, у `o.partner_id` и у `o.partner_id.country_id`, и примерно сколько запросов получится. Почему важно, что `PrefetchMany2one` ленивый, а не список, построенный в `convert_to_record`?
4. Где сброс prefetch после `filtered()` полезен, а где вреден? Приведите пример из реального модуля (например, вычисление по строкам документа внутри цикла по документам), где `filtered()` внутри цикла создаёт N+1, и покажите исправление через `grouped()` или предварительный `fetch`.
5. `n = env['res.partner'].new({'name': 'x'}, origin=p)`. Чему равны `bool(n)`, `bool(n.id)`, `n.ids`, `n == p`, `n._origin == p`, `p in (n | p)` и `len(n | p)`? Обоснуйте каждый ответ кодом `NewId`, `__eq__`, `__hash__`, `union`, `__contains__`.
