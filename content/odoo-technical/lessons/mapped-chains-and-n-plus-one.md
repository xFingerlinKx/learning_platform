---
title: mapped по цепочке и поломки prefetch (N+1)
slug: mapped-chains-and-n-plus-one
direction: odoo-technical
module: orm-core
order: 50
level: advanced
kind: lesson
est_minutes: 20
summary: 'Почему mapped по цепочке полей работает пачками, а ручные циклы и индексация ломают prefetch: каталог типичных причин N+1 и способы их найти.'
outcomes:
- Как итерация сохраняет, а __getitem__ ломает prefetch
- Чем filtered отличается от sorted и grouped по влиянию на prefetch
- Как relational __get__ читает пачку на комодели и как работает mapped
- Каталог поломок prefetch и как их диагностировать
prerequisites: []
tags:
- orm
- prefetch
- n-plus-one
- performance
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
- title: odoo/orm/fields_relational.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields_relational.py
- title: odoo/orm/fields.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/orm/models.py`, `odoo/orm/fields_relational.py`, `odoo/orm/fields.py`.
:::

## 1. Тема и зачем она нужна

В уроках 6–9 мы разобрали, что у recordset есть `_ids` и `_prefetch_ids`, что при промахе кэша ORM через `_to_prefetch` → `_fetch_field` → `fetch` → `_fetch_query` читает **пачку** до `PREFETCH_MAX` (1000). Сегодня — следующий слой: **как relational-поля и `mapped` переносят prefetch на связанные модели**, и **какие привычные идиомы Python внезапно схлопывают пачку в одну запись** (классический N+1).

Где это больно в реальных проектах:

- List / kanban / отчёт: `for line in lines: use(line.product_id.name, line.order_id.partner_id.email)` — либо один-два SELECT на всю страницу, либо сотни.
- `records.mapped('partner_id.bank_ids')` vs цикл с `browse(id)` / индексацией — разница на порядки.
- `filtered(...)` и срез `records[i]` выглядят «безопасно», но создают новый recordset через `browse`, у которого `_prefetch_ids is _ids` уже **только** отфильтрованных / одной записи.
- `sorted` / `grouped` / `with_prefetch` / `__iter__` — наоборот, **сохраняют** исходный prefetch-объект.

`flush` / `invalidate` — следующий урок М2. `modified` / триггеры — модуль 3.

## 2. Напоминание: кто владеет prefetch

```python
# odoo/orm/models.py (~5890)
def __init__(self, env, ids, prefetch_ids):
    self.env = env
    self._ids = ids
    self._prefetch_ids = prefetch_ids

def browse(self, ids=()):
    ...
    return self.__class__(self.env, ids, ids)  # prefetch = сами ids!

def with_prefetch(self, prefetch_ids=None):
    if prefetch_ids is None:
        prefetch_ids = self._ids
    return self.__class__(self.env, self._ids, prefetch_ids)
```

Ключевые следствия (урок 6, коротко):

1. `search` / `browse(list)` → `_prefetch_ids is _ids` (один и тот же tuple) — пачка = весь набор.
2. `with_prefetch(other)` явно подменяет объект prefetch, не трогая `_ids`.
3. Любой путь, который внутри зовёт `browse(...)`, **сбрасывает** связь с большим prefetch-набором родителя.

## 3. `__iter__` сохраняет, `__getitem__` ломает

```python
# odoo/orm/models.py (~6502)
def __iter__(self):
    ids = self._ids
    size = len(ids)
    ...
    prefetch_ids = self._prefetch_ids
    if size > PREFETCH_MAX and prefetch_ids is ids:
        for sub_ids in split_every(PREFETCH_MAX, ids):
            for id_ in sub_ids:
                yield cls(env, (id_,), sub_ids)
    else:
        for id_ in ids:
            yield cls(env, (id_,), prefetch_ids)
```

При обычном `for rec in records:` каждый одиночный recordset несёт **тот же** `_prefetch_ids`, что и исходный набор. Поэтому первый `rec.name` через `_to_prefetch` подтянет имена соседей.

```python
# odoo/orm/models.py (~6693)
def __getitem__(self, key):
    if isinstance(key, str):
        return self._fields[key].__get__(self)
    elif isinstance(key, slice):
        return self.browse(self._ids[key])
    else:
        return self.browse((self._ids[key],))
```

`records[0]`, `records[10:20]` — это `browse` → новый prefetch только из выбранных id. Цикл `for i in range(len(rs)): rs[i].name` — учебный N+1: каждый индекс — своя пачка из одного id.

## 4. `filtered` vs `sorted` / `grouped`

```python
# filtered — через browse → prefetch = отфильтрованные ids
return self.browse(rec_id for rec_id, rec in zip(self._ids, self) if func(rec))

# sorted — явно сохраняет self._prefetch_ids
ids = tuple(item.id for item in sorted(self, key=key, reverse=reverse))
return self.__class__(self.env, ids, self._prefetch_ids)

# grouped — тоже
browse = functools.partial(type(self), self.env, prefetch_ids=self._prefetch_ids)
return {key: browse(tuple(ids)) for key, ids in collator.items()}
```

`filtered` не «ломает мир»: внутри результата prefetch согласован с его `_ids`. Но он **отрезает** вас от исходной большой пачки. Если после `big.filtered(...)` вы ещё и индексируете по одному — снова синглтоны. Docstring `grouped` прямо обещает: *«All the resulting recordsets are guaranteed to be part of the same prefetch-set.»*

## 5. Relational `__get__`: пачка на комодели

У обычного `Field.__get__` на одной записи — путь урока 8–9. У relational на **нескольких** записях — свой быстрый путь:

```python
# odoo/orm/fields_relational.py (_Relational.__get__, ~42)
def __get__(self, records, owner=None):
    if records is None or len(records._ids) <= 1:
        return super().__get__(records, owner)
    ...
    vals = []
    for record_id in records._ids:
        try:
            vals.append(field_cache[record_id])
        except KeyError:
            if self.store and record_id and len(vals) < len(records) - PREFETCH_MAX:
                remaining = records[len(vals):]
                remaining.fetch([self.name])
                ...
            else:
                remaining = records.__class__(env, (record_id,), records._prefetch_ids)
                super().__get__(remaining, owner)
            vals.append(field_cache[record_id])
    return self.convert_to_record_multi(vals, records)
```

Смысл:

1. На multi-record ORM сначала собирает cache-значения (id / tuple id) для всех записей, при необходимости `fetch([self.name])` пачкой.
2. Потом **один** раз конвертирует список в recordset комодели через `convert_to_record_multi`.
3. Fallback на одну запись всё равно передаёт `records._prefetch_ids` — связь с пачкой родителя не теряется.

### 5.1. Many2one → `PrefetchMany2one`

```python
# odoo/orm/fields_relational.py (Many2one, ~354)
def convert_to_record(self, value, record):
    ids = () if value is None else (value,)
    prefetch_ids = PrefetchMany2one(record, self)
    return record.pool[self.comodel_name](record.env, ids, prefetch_ids)

def convert_to_record_multi(self, values, records):
    prefetch_ids = PrefetchMany2one(records, self)
    ids = tuple(unique(id_ for id_ in values if id_ is not None))
    return records.pool[self.comodel_name](records.env, ids, prefetch_ids)
```

```python
# PrefetchMany2one (~1748)
def __iter__(self):
    field_cache = self.field._get_cache(self.record.env)
    return unique(
        coid for id_ in self.record._prefetch_ids
        if (coid := field_cache.get(id_)) is not None
    )
```

Это ленивый reversible-iterable: «все id комодели, которые уже лежат в кэше поля `partner_id` (и т.п.) у записей из **родительского** `_prefetch_ids`». Поэтому `line.product_id` у одной строки заказа, если строки делят prefetch, даёт product-recordset, у которого `_prefetch_ids` при обходе развернётся во **все** product id соседних строк (уже известные в кэше). Первый доступ к `product_id.name` через `_to_prefetch` подтянет имена всей этой пачки.

### 5.2. One2many / Many2many → `PrefetchX2many`

```python
# _RelationalMulti.convert_to_record (~645)
prefetch_ids = PrefetchX2many(record, self)
corecords = Comodel(record.env, value, prefetch_ids)
...
corecords = corecords.filtered(Comodel._active_name).with_prefetch(prefetch_ids)
```

`PrefetchX2many` сплющивает все id из cache-кортежей x2many по родительскому prefetch. После `filtered(active)` снова `with_prefetch(prefetch_ids)` — чтобы active-фильтр **не** подменил prefetch через обычный `browse` внутри `filtered`.

## 6. `mapped`: цепочка полей без ручного цикла

```python
# odoo/orm/models.py (~6147)
def mapped(self, func):
    if not func:
        return self
    if isinstance(func, str):
        *rel_field_names, field_name = func.split('.')
        records = self
        for rel_field_name in rel_field_names:
            records = records[rel_field_name]   # = field.__get__(records)
        if len(records) > PREFETCH_MAX:
            # fetch fields for all recordset in case we have a recordset
            # that is larger than the prefetch
            records.fetch([field_name])
        field = records._fields[field_name]
        getter = field.__get__
        if field.relational:
            return getter(records)             # union recordset
        return [getter(record) for record in records]
    if self:
        vals = [func(rec) for rec in self]
        if isinstance(vals[0], BaseModel):
            return vals[0].union(*vals)
        return vals
    else:
        vals = func(self)
        return vals if isinstance(vals, BaseModel) else []
```

Разбор строкового пути `mapped('partner_id.bank_ids.name')`:

1. Split: rel = `['partner_id', 'bank_ids']`, final = `'name'`.
2. `records = self['partner_id']` → multi `__get__` → `convert_to_record_multi` + `PrefetchMany2one`.
3. `records = records['bank_ids']` → x2many multi → `PrefetchX2many` уже по партнёрам.
4. Если `|records| > PREFETCH_MAX`, явный `fetch(['name'])` на всём union (комментарий: recordset может быть больше, чем «естественный» prefetch-объект).
5. Для relational final — снова `getter(records)` (union). Для скаляра — list comprehension по `__iter__`, который **сохраняет** текущий `_prefetch_ids` (см. §3).

Callable-ветка (`mapped(lambda r: r.partner_id.name)`):

- Идёт через `for rec in self` → prefetch родителя жив.
- Каждый `rec.partner_id` на синглтоне: `super().__get__` → `_to_prefetch` по родительскому `_prefetch_ids` → пачка `partner_id` в кэш; `convert_to_record` вешает `PrefetchMany2one`.
- Затем `.name` на партнёре разворачивает `PrefetchMany2one` → пачка имён.
- Если lambda возвращает recordset — `union`; иначе обычный list.

Итого: и строковый `mapped`, и аккуратный lambda **умеют** держать prefetch. Ломает не `mapped`, а то, что вы делаете с recordset **до/внутри** (browse по одному id, индекс, новый search в цикле).

## 7. Каталог поломок N+1

| Идиома | Что с `_prefetch_ids` | Эффект |
| --- | --- | --- |
| `for rec in records:` | тот же объект / chunk ≤ PREFETCH\_MAX | ОК |
| `records.mapped('a.b.c')` | PrefetchMany2one / X2many по цепочке | ОК |
| `records.sorted(...)` / `grouped(...)` | явно `self._prefetch_ids` | ОК |
| `rec.with_prefetch(big._prefetch_ids)` | ручное восстановление | ОК |
| `records[i]` / `records[a:b]` | `browse` → prefetch = срез | N+1 риск |
| `for i in range(n): records[i].x` | каждый раз синглтон | N+1 |
| `env[model].browse(rec.id)` в цикле | prefetch = `(id,)` | N+1 |
| `filtered(...)` затем работа как с «тем же» большим набором | prefetch = только filtered ids | отрез от большой пачки |
| `for id in ids: browse(id).mapped(...)` | каждый browse сам по себе | N+1 |

Типичный антипаттерн в кастомных отчётах:

```python
# плохо: N партнёров × (1 SELECT partner_id? + 1 SELECT name?)
for order in orders:
    partner = order.partner_id          # ok, если orders делят prefetch
    print(partner.browse(partner.id).name)  # сломали: новый browse!
```

И «почти хорошо, но нет»:

```python
for i, order in enumerate(orders):
    o = orders[i]          # browse → prefetch=(id,)
    use(o.partner_id.name) # PrefetchMany2one видит только одного родителя
```

Правильные формы:

```python
# 1) итерация / mapped
names = orders.mapped('partner_id.name')

# 2) если нужен поштучный доступ — не индексировать
for order in orders:
    use(order.partner_id.name)

# 3) после узкого browse — вернуть пачку
chunk = orders.browse(some_ids).with_prefetch(orders._prefetch_ids)
```

## 8. Связь с уроком 9

Цепочка при доступе к `rec.partner_id.name`, когда `rec` из большого prefetch:

1. `partner_id` (store m2o): miss → `_to_prefetch(rec)` по `rec._prefetch_ids` → `_fetch_field` → `fetch` → `_fetch_query` (колонка FK) → `_insert_cache`.
2. `convert_to_record` → recordset партнёра с `PrefetchMany2one`.
3. `.name` на партнёре: miss → `_to_prefetch` итерирует `PrefetchMany2one` (все partner id из кэша родителей) → один SELECT имён на пачку.

Если на шаге 0 `rec` уже синглтон с `_prefetch_ids=(rec.id,)`, шаг 1 читает FK только для одного id, шаг 3 — имя только одного партнёра. Повторите в цикле — получите N+1.

Для x2many на шаге 1 вместо колонки сработает `Field.read` / `search_fetch` (урок 9, §6.5), но идея та же: пачка родителей → пачка детей в кэше → `PrefetchX2many` для следующего уровня.

## 9. Коротко: ключевые механизмы

- Prefetch живёт в `_prefetch_ids`; `browse` всегда ставит его равным новым `_ids`.
- `__iter__`, `sorted`, `grouped`, `with_prefetch` сохраняют пачку; индекс/срез/`filtered` (через `browse`) — сужают или сбрасывают.
- Relational multi-`__get__` + `convert_to_record(_multi)` вешают на комодель `PrefetchMany2one` / `PrefetchX2many`, которые читают кэш поля по **родительскому** prefetch.
- Строковый `mapped('a.b.c')` = цепочка `records[field]` + финальный getter; при `|result|>PREFETCH_MAX` заранее `fetch` финального поля.
- N+1 почти всегда = «на каждой итерации оказался recordset, чей prefetch не видит соседей».

## 10. Практическое задание (локальный Odoo 19, `odoo-bin shell`)

Включите SQL-лог (`--log-sql` или `odoo.sql_db`) и считайте SELECT.

1. **Итерация vs индекс.** `orders = env['sale.order'].search([], limit=40)` (или `res.partner` с `parent_id` / `commercial_partner_id`, если sale нет). Сделайте `invalidate` / новый search. Вариант A: `for o in orders: o.partner_id.name`. Вариант B: `for i in range(len(orders)): orders[i].partner_id.name`. Сравните число SQL.
2. **`mapped` по цепочке.** На том же наборе: `orders.mapped('partner_id.name')` и `orders.mapped(lambda o: o.partner_id.name)`. Сколько SELECT на FK и на `name`? Совпадает ли порядок величины с вариантом A?
3. **`browse` в цикле.** `for o in orders: env['res.partner'].browse(o.partner_id.id).name` (после invalidate). Почему это хуже, чем `o.partner_id.name`?
4. **`filtered` vs `sorted`.** Возьмите большой `partners`, сделайте `f = partners.filtered(lambda p: p.is_company)` и `s = partners.sorted('name')`. Сравните `f._prefetch_ids is f._ids` / тип объекта у `s._prefetch_ids` и `id(s._prefetch_ids) == id(partners._prefetch_ids)` (или равенство содержимого через `list(...)` для Prefetch-объектов — у sorted это тот же объект). Прочитайте `.email` у первых записей обоих наборов после invalidate только поля email — ощутите ширину IN.
5. **Восстановление пачки.** `alone = orders[0]` (сломанный prefetch). Затем `fixed = alone.with_prefetch(orders._prefetch_ids)` и снова доступ к `fixed.partner_id.name` в контексте, где остальные `partner_id` уже в кэше / после общего invalidate — убедитесь, что `PrefetchMany2one` снова видит соседей: `list(fixed.partner_id._prefetch_ids)[:10]`.

Запишите числа SQL — они понадобятся в ответе.

## 11. Вопросы уровня эксперта

1. Почему `browse` намеренно делает `prefetch_ids=ids`, а не наследует prefetch вызывающего? В каких API это желательно, и почему тогда существуют `with_prefetch` и `PrefetchMany2one`?
2. В `mapped` при `len(records) > PREFETCH_MAX` вызывается `records.fetch([field_name])` до list comprehension. Разберите сценарий, где без этого вызова первая тысяча id обработается одной волной `_to_prefetch`, а остальные — следующими; зачем автору `mapped` прогреть кэш целиком заранее? Учтите ветку `__iter__` с `split_every`, когда `prefetch_ids is ids`.
3. `filtered` после x2many делает `.with_prefetch(prefetch_ids)` в `convert_to_record`, а обычный `records.filtered('active')` в бизнес-коде — нет. Что именно чинит этот `with_prefetch`? Что будет, если его убрать, при последующем `mapped('name')` на результате?
4. Сравните SQL для `lines.mapped('order_id.partner_id.email')` и для вложенного цикла `for line in lines: for ... line.order_id.partner_id.email` при общем prefetch у `lines`. В какой момент кэш `order_id` и кэш `partner_id` заполняются в каждом варианте? Где появится N+1, если заменить `for line in lines` на `for i in range(len(lines)): line = lines[i]`?
5. Разработчик пишет `partners.browse(partners.ids).mapped('category_id.name')` (many2many). Чем `_prefetch_ids` у результата `browse(partners.ids)` отличается от исходного `partners`, если у `partners` уже был кастомный prefetch (например, после `with_prefetch`)? Влияет ли это на `PrefetchX2many` внутри `category_id`?
