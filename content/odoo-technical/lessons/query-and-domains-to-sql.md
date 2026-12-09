---
title: Query и domains — как домен превращается в SQL
slug: query-and-domains-to-sql
direction: odoo-technical
module: orm-core
order: 70
level: advanced
kind: lesson
est_minutes: 20
summary: 'Как домен становится SQL: Domain как AST, оптимизация, _search и Query, condition_to_sql, JOIN или подзапрос для реляционных полей и безопасная композиция SQL().'
outcomes:
- Domain как неизменяемое дерево и три уровня оптимизации
- Как _search собирает ленивый Query
- Как condition_to_sql превращает условие в SQL и когда нужен JOIN или подзапрос
- Как безопасно собирать запросы через SQL() и чем filtered_domain отличается от search
prerequisites: []
tags:
- orm
- domain
- sql
- query
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/orm/domains.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/domains.py
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
- title: odoo/orm/fields.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py
- title: odoo/orm/fields_relational.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields_relational.py
- title: odoo/orm/utils.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/utils.py
- title: odoo/tools/query.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/query.py
- title: odoo/tools/sql.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/sql.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/orm/domains.py`, `odoo/orm/models.py`, `odoo/orm/fields.py`, `odoo/orm/fields_relational.py`, `odoo/orm/utils.py`, `odoo/tools/query.py`, `odoo/tools/sql.py`. Номера строк — по состоянию ветки на момент подготовки урока (ветка живая, могут сдвинуться).
:::

## 1. Тема и зачем она нужна

Последний урок модуля 2 — путь **от списка-домена до текста SQL**:

```javascript
[('parent_id.name', 'ilike', 'acme')]
   → Domain (AST)  → optimize_full()  → _to_sql()  → Query  → SELECT ... WHERE ...
```

Зачем это эксперту:

- **Производительность.** Один и тот же «логически одинаковый» домен может дать `LEFT JOIN`, подзапрос `IN (SELECT ...)` или `NOT IN` — с разными планами в PostgreSQL. Понимая правила выбора, вы читаете `EXPLAIN` осмысленно (М5).
- **Корректность.** Где добавляется `active = True`, где — record rules, почему `('parent_id', 'any', ...)` **не** отбрасывает архивных родителей, как обрабатываются `NULL` и `False`.
- **Расширение.** `search=` у вычисляемого поля, `Domain.custom(to_sql=...)`, переопределение `_search` — всё это встраивается в конкретные точки конвейера.
- **Odoo 19 изменил API**: домен — это объект `Domain`, `expression.py` / `_where_calc` больше не центр. Если вы помните старый `expression.expression(...)` — сегодня видим, чем его заменили.

> Я проверил: в `odoo/orm/models.py` ветки `19.0` метода `_where_calc` **нет** (grep ничего не находит). Вся сборка WHERE — внутри `_search` через `Domain`.

## 2. Domain — неизменяемое дерево (AST)

`odoo/orm/domains.py`, docstring модуля (стр. 12–17):

```python
# odoo/orm/domains.py (1–50, docstring)
# The `Domain` is represented as an AST which is a predicate using boolean
# operators.
# - n-ary operators: AND, OR
# - unary operator: NOT
# - boolean constants: TRUE, FALSE
# - (simple) conditions: (expression, operator, value)
```

Классы-узлы:

| Класс | Что это | SQL (`_to_sql`) |
| --- | --- | --- |
| `DomainBool` | константы `TRUE`/`FALSE` (два синглтона) | `TRUE` / `FALSE` |
| `DomainNot` | `~child` | `(child) IS NOT TRUE` |
| `DomainAnd` / `DomainOr` (`DomainNary`) | n-арные AND / OR с ≥2 детьми | `(a AND b AND ...)` / `(a OR b ...)` |
| `DomainCondition` | `(field_expr, operator, value)` | `field.condition_to_sql(...)` |
| `DomainCustom` | готовый SQL от разработчика | `self._sql(model, alias, query)` |

Как список превращается в дерево — `Domain.__new__` (\~206):

```python
# odoo/orm/domains.py (Domain.__new__, ~248)
stack: list[Domain] = []
try:
    for item in reversed(arg):
        if isinstance(item, (tuple, list)) and len(item) == 3:
            op = item[1].lower()
            ...
            stack.append(Domain(*item))
        elif item == DomainAnd.OPERATOR:
            stack.append(stack.pop() & stack.pop())
        elif item == DomainOr.OPERATOR:
            stack.append(stack.pop() | stack.pop())
        elif item == DomainNot.OPERATOR:
            stack.append(~stack.pop())
        ...
    # keep the order and simplify already
    if len(stack) == 1:
        return stack[0]
    return Domain.AND(reversed(stack))
```

Построчно:

1. Список читается **с конца** — классический разбор польской (префиксной) нотации стеком.
2. Тройка → `Domain(*item)` → `DomainCondition(...).checked()` (валидация оператора).
3. `'&'`, `'|'` снимают два элемента со стека, `'!'` — один.
4. Всё, что осталось на стеке, — неявный `AND` (поэтому `[a, b]` = `a & b`).
5. Сломанная нотация (`['&', a]`) → `IndexError` → `ValueError("Domain() malformed domain ...")`.

Неизменяемость (\~312):

```python
def __setattr__(self, name, value):
    raise TypeError("Domain objects are immutable")
```

Внутри сам `domains.py` обходит это через `object.__setattr__` (например, чтобы закэшировать поле в `_field_instance` или выставить `_opt_level`).

Ещё три детали, которые часто кусают:

- `DomainNary._flatten` (\~602): `TRUE` внутри `AND` выбрасывается, `FALSE` внутри `AND` **схлопывает всё** в `FALSE`; вложенные `AND` в `AND` расплющиваются.
- `Domain.__bool__` (\~359): `bool(Domain.TRUE) is False` — ради совместимости со старым `if domain:` для `[]`. В новом коде используйте `is_true()` / `is_false()`.
- `Domain + [...]` (\~338) возвращает **список**, а `Domain + Domain` — `&`. Комментарий в коде: `TODO deprecate this possibility`.

## 3. `checked()`: что отсекается сразу

```python
# odoo/orm/domains.py (DomainCondition.checked, ~814)
operator = self.operator.lower()
if operator != self.operator:
    warnings.warn(f"Deprecated since 19.0, ... should have a lower-case operator", ...)
    ...
if operator not in CONDITION_OPERATORS:
    self._raise("Invalid operator")
...
if value is None:
    value = False
elif isinstance(value, NewId):
    _logger.warning("Domains don't support NewId, use .ids instead, ...")
    operator = 'not in' if operator in NEGATIVE_CONDITION_OPERATORS else 'in'
    value = []
elif isinstance(value, BaseModel):
    _logger.warning("The domain condition %r should not have a value which is a model", ...)
    value = value.ids
```

- Оператор в верхнем регистре (`'IN'`) — `DeprecationWarning` с 19.0.
- `None` → `False` (единая семантика «не задано»).
- `NewId` в значении → условие превращается в `in []` / `not in []` (то есть в константу на этапе оптимизации) + warning. Это типичная ловушка в onchange.
- Recordset в значении → `.ids` + warning.

Обратите внимание на множества операторов (\~81):

```python
STANDARD_CONDITION_OPERATORS = frozenset([
    'any', 'not any',
    'any!', 'not any!',
    'in', 'not in',
    '<', '>', '<=', '>=',
    'like', 'not like',
    'ilike', 'not ilike',
    '=like', 'not =like',
    '=ilike', 'not =ilike',
])
```

**`=` и `!=` здесь нет.** Они допустимы на входе (регистрируются оптимизациями в `CONDITION_OPERATORS`), но до SQL доходят только «стандартные» операторы. `=` переписывается в `in`, `child_of` — в `in` по иерархии и т. д. В конце FULL-оптимизации нестандартный оператор = ошибка `"Not standard operator left"` (\~981).

## 4. Оптимизация: три уровня до неподвижной точки

```python
# odoo/orm/domains.py (~176)
class OptimizationLevel(enum.IntEnum):
    NONE = 0
    BASIC = enum.auto()
    DYNAMIC_VALUES = enum.auto()
    FULL = enum.auto()
```

```python
# odoo/orm/domains.py (Domain._optimize, ~449)
domain, previous, count = self, None, 0
while domain._opt_level < level:
    if (count := count + 1) > MAX_OPTIMIZE_ITERATIONS:
        raise RecursionError("Domain.optimize: too many loops")
    next_level = domain._opt_level.next_level
    previous, domain = domain, domain._optimize_step(model, next_level)
    if domain == previous and domain._opt_level < next_level:
        object.__setattr__(domain, '_opt_level', next_level)
return domain
```

- Шаг применяется, пока узел меняется; когда шаг вернул **равный** узел, уровень «засчитывается». Предел — `MAX_OPTIMIZE_ITERATIONS = 1000`.
- `optimize()` = до **BASIC**: по docstring (\~418) — «transaction-independent», зависит только от определений полей; результат можно переиспользовать (например, отдать клиенту).
- `optimize_full()` = до **FULL**: может вызывать переопределения модели (`search=` у полей), поэтому «semantic equivalence is only guaranteed at the given point in a transaction».
- `DYNAMIC_VALUES` — промежуточный уровень; по именам оптимизаций (`_optimize_type_date_relative`, `_optimize_type_datetime_relative`) он связан со значениями, вычисляемыми «сейчас» (относительные даты). Детально этот уровень я не разбирал.

Сердце — `DomainCondition._optimize_step` (\~922):

```python
if level == OptimizationLevel.BASIC:
    # optimize path
    field, property_name = self.__get_field(model)
    if property_name and field.relational:
        sub_domain = DomainCondition(property_name, self.operator, self.value)
        return DomainCondition(field.name, 'any', sub_domain)
...
if level == OptimizationLevel.FULL:
    # resolve inherited fields
    if field.inherited:
        parent_fname = field.related.split('.')[0]
        parent_domain = DomainCondition(self.field_expr, self.operator, self.value)
        return DomainCondition(parent_fname, 'any', parent_domain)

    # handle searchable fields
    if field.search and field.name == self.field_expr:
        ...
        domain = self._optimize_field_search_method(model)
        domain = domain.optimize(model)
        if domain != self:
            return domain

# apply optimizations of the level for operator and type
optimizations = _OPTIMIZATIONS_FOR[level]
for opt in optimizations.get(self.operator, ()):
    ...
for opt in optimizations.get(field.type, ()):
    ...
```

1. **BASIC: точечный путь → `any`.** `('parent_id.name', 'ilike', 'a')` становится `('parent_id', 'any', [('name', 'ilike', 'a')])`. Точка в домене — это просто сахар для `any`.
2. **FULL: `_inherits`-поля** (например, поля `res.partner` на `res.users`) становятся `(partner_id, 'any', ...)` — то есть фильтр уходит в таблицу родителя.
3. **FULL: поле с `search=`** — вызывается `field.determine_domain(...)`, т. е. ваш метод `_search_xxx`. Если он не поддерживает отрицательный оператор, код пробует **положительный** и инвертирует результат (`~Domain(...)`), а для `in`/`not in` — фолбэк через `=`/`!=` по каждому значению (\~1016–1043). Если ничего не вышло — `UserError("Unsupported operator ...")`.
4. Затем — **оптимизации по оператору и по типу поля**, зарегистрированные декораторами `@operator_optimization` / `@field_type_optimization` в словаре `_OPTIMIZATIONS_FOR[level]`.

Примеры реальных правил:

```python
# odoo/orm/domains.py (~1299)
@operator_optimization(['=', '!='])
def _operator_equal_as_in(condition, _):
    value = condition.value
    operator = 'in' if condition.operator == '=' else 'not in'
    ...
    else:
        value = OrderedSet((value,))
    return DomainCondition(condition.field_expr, operator, value)
```

```python
# odoo/orm/domains.py (~1323)
@operator_optimization(['in', 'not in'])
def _optimize_in_set(condition, _model):
    ...
    if not value:
        return _FALSE_DOMAIN if condition.operator == 'in' else _TRUE_DOMAIN
```

- `('state', '=', 'draft')` → `('state', 'in', OrderedSet(['draft']))`.
- `('id', 'in', [])` → `FALSE` **ещё до SQL**. Вместе с `_flatten` это значит: `AND` с пустым `in` → весь домен `FALSE` → `_search` вернёт пустой `Query` **без запроса к БД** (см. §6).
- `_optimize_in_required` (\~1343): для `required` / `id` поля, которое реально `NOT NULL` в БД (`registry.not_null_fields`), значение `False` выкидывается из множества.
- `_optimize_relational_name_search` (\~1437): `('partner_id', 'ilike', 'acme')` → `('partner_id', 'any', [('display_name', 'ilike', 'acme')])`. Строка против реляционного поля = поиск по `display_name` комодели.
- `_optimize_any_with_rights` (FULL, \~1858): если `env.su` **или** у поля `bypass_search_access`, `any` → `any!` (без record rules комодели).
- `_optimize_m2o_bypass_comodel_id_lookup` (FULL, \~1865): `partner_id any! [('id', 'in', X)]` → `partner_id in X` — подзапрос по комодели не нужен.

Слияние детей `AND`/`OR` — `DomainNary._optimize_step` (\~652): дети оптимизируются, **сортируются** ключом `_optimize_nary_sort_key` (поле, тип оператора, оператор), потом прогоняются merge-оптимизации. Пример — `_merge_set_conditions` (\~1907):

```python
#   a in {1} or a in {2}  <=>  a in {1, 2}
#   a in {1, 2} and a not in {2, 5}  =>  a in {1}
if cls.OPERATOR == '&':
    if in_sets:
        return [DomainCondition(field_expr, 'in', intersection(in_sets) - union(not_in_sets))]
```

Для x2many такое слияние **не делается** (`_optimize_merge_set_conditions_mono_value`, \~1960): `tag_ids in {1} AND tag_ids in {2}` ≠ `tag_ids in {}` — «есть тег 1 и есть тег 2» вполне выполнимо.

Побочный эффект сортировки (docstring \~1166): «The generated SQL will be ordered by field name so that database caching can be applied more frequently» — порядок условий в WHERE не совпадает с вашим.

## 5. Отрицание: `~` против `_negate`

```python
# odoo/orm/domains.py (DomainCondition.__invert__, ~848)
if "." not in self.field_expr and (neg_op := _INVERSE_OPERATOR.get(self.operator)):
    return DomainCondition(self.field_expr, neg_op, self.value)
return super().__invert__()
```

```python
# odoo/orm/domains.py (DomainCondition._negate, ~855)
if neg_op := _INVERSE_INEQUALITY.get(self.operator):
    condition = DomainCondition(self.field_expr, neg_op, self.value)
    if self._field(model).falsy_value is None:
        is_null = DomainCondition(self.field_expr, 'in', OrderedSet([False]))
        condition = is_null | condition
    return condition
```

- `~('a', 'in', X)` сразу даёт `('a', 'not in', X)`; `~DomainAnd` по де Моргану → `DomainOr` инвертированных детей.
- Неравенства так просто не инвертируются из-за `NULL`: `NOT (a < 5)` в SQL **не** включает `NULL`, а в Odoo «пусто» — тоже значение. Поэтому `_negate` строит `a >= 5 OR a IS NULL` (если у поля нет `falsy_value`). Это делается при оптимизации `DomainNot` (\~558: `self.child._optimize(...)._negate(model)`), поэтому `DomainNot` почти никогда не доживает до SQL; если доживёт — `(... ) IS NOT TRUE`, что тоже трактует `NULL` как «не выполнено → инверсия истинна».

## 6. `_search`: сборка Query

Высокоуровневые методы — тонкие обёртки (`models.py`):

```python
# odoo/orm/models.py (search, ~1376 / search_count, ~1360)
return self.search_fetch(domain, [], offset=offset, limit=limit, order=order)
...
query = self._search(domain, limit=limit)
return len(query)
```

```python
# odoo/orm/models.py (search_fetch, ~1421)
query = self._search(domain, offset=offset, limit=limit, order=order or self._order)
if query.is_empty():
    # optimization: don't execute the query at all
    ...
    return self.browse()
fields_to_fetch = self._determine_fields_to_fetch(field_names)
return self._fetch_query(query, fields_to_fetch)
```

Замкнулся круг с уроком 9: `search()` = `_search()` (строит `Query`) + `_fetch_query()` (один `SELECT id, поля...`). Отдельного «SELECT id» нет.

Сам `_search` (\~5343) — главный фрагмент урока:

```python
# odoo/orm/models.py (BaseModel._search, ~5370)
check_access = not (self.env.su or bypass_access)
if check_access:
    self.browse().check_access('read')

domain = Domain(domain)
# inactive records unless they were explicitly asked for
if (
    self._active_name
    and active_test
    and self.env.context.get('active_test', True)
    and not any(leaf.field_expr == self._active_name for leaf in domain.iter_conditions())
):
    domain &= Domain(self._active_name, '=', True)

# build the query
domain = domain.optimize_full(self)
if domain.is_false():
    return self.browse()._as_query()
query = Query(self.env, self._table, self._table_sql)
if not domain.is_true():
    query.add_where(domain._to_sql(self, self._table, query))

# security access domain
if check_access:
    self_sudo = self.sudo().with_context(active_test=False)
    sec_domain = self.env['ir.rule']._compute_domain(self._name, 'read')
    sec_domain = sec_domain.optimize_full(self_sudo)
    if sec_domain.is_false():
        return self.browse()._as_query()
    if not sec_domain.is_true():
        query.add_where(sec_domain._to_sql(self_sudo, self._table, query))

# add order and limits
if order:
    query.order = self._order_to_sql(order, query)
if limit is not None and limit is not False:
    query.limit = limit
if offset is not None:
    query.offset = offset
return query
```

Построчно:

1. **ACL модели** (`check_access('read')`) — до любой работы с доменом; `sudo()` / `bypass_access` пропускает.
2. **`active_test`**: `active = True` добавляется, только если в домене **нигде** (включая вложенные — `iter_conditions` обходит всё дерево, но **не заходит внутрь значения `any`**: значение там — `Domain`, а не дочерний узел) нет условия на `active`. Значит, `('active', 'in', [True, False])` отключает фильтр; FULL-оптимизация затем превращает его в `TRUE` (`_optimize_boolean_in_all`, \~1502).
3. **`optimize_full`** — всё из §4; при `FALSE` возвращается `browse()._as_query()` — `Query` с `set_result_ids(())`, т. е. `WHERE FALSE` и `_ids = ()`; `is_empty()` → `True`, запроса не будет.
4. **WHERE пользователя** — `domain._to_sql(self, self._table, query)`; `query` передаётся внутрь, чтобы условия могли **добавлять JOIN** в тот же запрос.
5. **Record rules** — отдельный домен, оптимизируется **в `sudo()` и с `active_test=False`**, и добавляется вторым `AND`-условием. Ваш домен и правила не смешиваются до SQL.
6. `order`, `limit`, `offset` — в атрибуты `Query`; SQL ещё **не выполнен**.

## 7. Query — ленивый SELECT

`odoo/tools/query.py`, `Query.__init__` (\~56):

```python
self._tables: dict[str, SQL] = {
    alias: table if table is not None else SQL.identifier(alias),
}
# joins {alias: (kind(SQL), table(SQL), condition(SQL))}
self._joins: dict[str, tuple[SQL, SQL, SQL]] = {}
# holds the list of WHERE conditions (to be joined with 'AND')
self._where_clauses: list[SQL] = []
...
# memoized result
self._ids: tuple[int, ...] | None = None
```

```python
# odoo/tools/query.py (Query.select, ~181)
sql_args = map(SQL, args) if args else [SQL.identifier(self.table, 'id')]
return SQL(
    "%s%s%s%s%s%s%s%s",
    SQL("SELECT %s", SQL(", ").join(sql_args)),
    SQL(" FROM %s", self.from_clause),
    SQL(" WHERE %s", self.where_clause) if self._where_clauses else SQL(),
    ...
    SQL(" ORDER BY %s", self._order) if self._order else SQL(),
    SQL(" LIMIT %s", self.limit) if self.limit else SQL(),
    SQL(" OFFSET %s", self.offset) if self.offset else SQL(),
)
```

```python
# odoo/tools/query.py (~196 и ~222)
def subselect(self, *args):
    if self._ids is not None and not args:
        # inject the known result instead of the subquery
        if not self._ids:
            return SQL("(SELECT 1 WHERE FALSE)")
        return SQL("%s", self._ids)
    if self.limit or self.offset:
        # in this case, the ORDER BY clause is necessary
        return SQL("(%s)", self.select(*args))
    ...  # (SELECT id FROM ... WHERE ...) без ORDER BY

def get_result_ids(self):
    if self._ids is None:
        self._ids = tuple(id_ for id_, in self._env.execute_query(self.select()))
    return self._ids
```

Ключевые свойства:

- **Ленивость.** `_search` возвращает `Query`, и его можно передать как значение в другой домен: `('partner_id', 'in', env['res.partner']._search([...]))` → `_optimize_in_set` превратит `in Query` в `any` (\~1330), а затем в подзапрос `IN (SELECT ...)`. Один SQL вместо двух.
- **Мемоизация.** `get_result_ids` выполняет запрос один раз; `bool(query)`, `len(query)`, `iter(query)` используют его. `len()` без известных ids делает `SELECT COUNT(*)` (\~265).
- **Известный результат подставляется литералом** в `subselect` — вот почему `_as_query()` удобен.
- **`add_where` / `add_join` сбрасывают `_ids`** (`self._ids = self._ids and None`) — мемоизация не протухает.
- Выполнение идёт через `env.execute_query` — а значит, с flush по `to_flush` (урок 11).
- Имена алиасов: `_generate_table_alias('res_users', link='parent_id')` → `'res_users__parent_id'` (docstring \~36); длинные режутся `make_identifier` под лимит PostgreSQL.

## 8. Условие → SQL: `condition_to_sql`

`DomainCondition._to_sql` (\~1107):

```python
assert operator in STANDARD_CONDITION_OPERATORS, ...
assert self._opt_level >= OptimizationLevel.FULL, \
    f"Must fully optimize before generating the query ..."
field = self._field(model)
model._check_field_access(field, 'read')
return field.condition_to_sql(field_expr, operator, value, model, alias, query)
```

Два инварианта: только стандартные операторы и только FULL-оптимизированный узел. Плюс **проверка доступа к полю** (`groups=`) — прямо при генерации SQL (это М4).

Базовая реализация — `Field._condition_to_sql` (`odoo/orm/fields.py`, \~1262):

```python
sql_field = model._field_to_sql(alias, field_expr, query)
...
can_be_null = self not in model.env.registry.not_null_fields

if operator in ('in', 'not in'):
    params = tuple(_value_to_column(v) for v in value if v is not False and v is not None)
    null_in_condition = len(params) < len(value)
    if (null_value := self.falsy_value) is not None:
        ...
    sql = None
    if params:
        sql = SQL("%s%s%s", sql_field, SQL_OPERATORS[operator], params)

    if (operator == 'in') == null_in_condition:
        # field in {val, False} => field IN vals OR field IS NULL
        # field not in {val} => field NOT IN vals OR field IS NULL
        if not can_be_null:
            return sql or SQL("FALSE")
        sql_null = SQL("%s IS NULL", sql_field)
        return SQL("(%s OR %s)", sql, sql_null) if sql else sql_null
    ...
    return sql
```

Разбор:

- `_field_to_sql` → `field.to_sql(model, alias)` → `SQL.identifier(alias, self.name, to_flush=self)` (fields.py \~1217). Отсюда **метка `to_flush`**, по которой `execute_query` flush-ит поле перед запросом (урок 11).
- `False`/`None` из множества превращаются в `IS NULL`.
- **`not in` автоматически добавляет `OR field IS NULL`** (если колонка может быть NULL): в Odoo `('state', '!=', 'done')` находит и записи с пустым `state`, в отличие от «голого» SQL `state <> 'done'`.
- `falsy_value` (у `Boolean` это `False`): `('active', '=', False)` → `IN (false) OR IS NULL` — пустой boolean равен `False`.
- Для `NOT NULL`-колонок `OR IS NULL` не добавляется (`can_be_null`).
- Параметр — **кортеж**, psycopg2 разворачивает его в `IN ('a', 'b')`.

`like`: `need_wildcard = '=' not in operator` → `%value%`; для `ilike` обе стороны оборачиваются `registry.unaccent(...)` (активно, только если включён unaccent). Отрицательный `like` тоже получает `OR IS NULL`.

Неравенства: `OR IS NULL` добавляется, только если у поля есть `falsy_value` и сравнение «пропускает» его (например, `('amount', '<', 10)` для поля с `falsy_value = 0` — какие поля имеют `falsy_value`, кроме `Boolean`, я в этом уроке не проверял).

## 9. Реляционные поля: JOIN или подзапрос

`Many2one.condition_to_sql` (`odoo/orm/fields_relational.py`, \~480):

```python
if operator not in ('any', 'not any', 'any!', 'not any!') or field_expr != self.name:
    return super().condition_to_sql(field_expr, operator, value, model, alias, query)

comodel = model.env[self.comodel_name]
sql_field = model._field_to_sql(alias, field_expr, query)
can_be_null = self not in model.env.registry.not_null_fields
bypass_access = operator in ('any!', 'not any!') or self.bypass_search_access
positive = operator in ('any', 'any!')

# Decide whether to use a LEFT JOIN
left_join = bypass_access and isinstance(value, Domain)
...
if left_join:
    comodel, coalias = self.join(model, alias, query)
    ...
    sql = value._to_sql(comodel, coalias, query)
    if can_be_null:
        if positive:
            # PERF: Explicitly rejecting NULLs on the joined primary key allows PostgreSQL
            # to reduce the LEFT JOIN to an INNER JOIN and potentially choose a better plan.
            sql = SQL("(%s IS NOT NULL AND %s IS NOT NULL AND %s)", sql_field, SQL.identifier(coalias, 'id'), sql)
        ...
    return sql

if isinstance(value, Domain):
    value = comodel._search(value, active_test=False, bypass_access=bypass_access)
...
sql = SQL("%s%s%s", sql_field, SQL(" IN ") if positive else SQL(" NOT IN "), subselect)
```

Правило выбора для many2one:

| Ситуация | SQL |
| --- | --- |
| `any!` (т. е. `sudo` или `bypass_search_access`) + значение `Domain`, положительный | `LEFT JOIN comodel AS alias__field`  • условия комодели в общем WHERE |
| `not any!` | по умолчанию `NOT IN (SELECT ...)`; LEFT JOIN — если в поддомене больше отрицательных условий или есть позитивное условие на `id` (\~500) |
| `any` с правами (обычный пользователь) | `field IN (SELECT id FROM comodel WHERE ... AND <record rules комодели>)` через `comodel._search(...)` |

`self.join(...)` (\~544) — именно `LEFT JOIN` с алиасом `query.make_alias(alias, self.name)`; при повторном JOIN по тому же пути `Query.add_join` проверяет, что он идентичен, и не дублирует его (query.py \~101).

**Важно:** в обоих путях комодель ищется с `active_test=False` (`comodel._search(value, active_test=False, ...)`, а при оптимизации `_optimize_any_domain_at_level` для many2one тоже `with_context(active_test=False)`, domains.py \~1396). То есть `('parent_id.name', 'ilike', 'x')` найдёт и записи с **архивным** родителем. Для x2many — наоборот, берётся `field.context` поля.

x2many (`One2many` / `Many2many`) реализуют `_condition_to_sql_relational` отдельно (fields\_relational.py \~841, \~1179, \~1719); их код я в этом уроке не разбирал — вернёмся в М3/М5.

## 10. `SQL` — композиция безопасного SQL

`odoo/tools/sql.py`, `class SQL` (\~46): обёртка «код + параметры + `to_flush`».

```python
# odoo/tools/sql.py (SQL.__init__, ~117)
for arg in args:
    if isinstance(arg, SQL):
        code_list.append(arg.__code)
        params_list.extend(arg.__params)
        to_flush_list.extend(arg.__to_flush)
    else:
        code_list.append("%s")
        params_list.append(arg)
...
self.__code = code.replace('%%', '%%%%') % tuple(code_list)
self.__params = tuple(params_list)
self.__to_flush = tuple(to_flush_list)
```

- Аргумент-`SQL` **вклеивается как код** и приносит свои параметры и `to_flush`; любой другой аргумент становится **параметром** `%s`. Так весь WHERE из сотни условий собирается без ручного склеивания строк и списков параметров.
- `SQL.identifier(name, subname)` (\~199) проверяет имя регуляркой/`isidentifier()` и квотирует `"name"."sub"`.
- Docstring: SQL безопасен, «if `code` is a string literal (not a dynamic string)». f-строка в `SQL(f"...")` — дыра.
- `Domain.custom(to_sql=lambda model, alias, query: SQL(...))` — официальный способ в 19.0 вставить свой SQL в домен; старый путь «`SQL` как значение у `=`/`like`» помечен `DeprecationWarning` (domains.py \~1429, fields.py \~1275).

## 11. Обратная сторона: `filtered_domain`

```python
# odoo/orm/models.py (filtered_domain, ~6271)
if not self or not domain:
    return self
predicate = Domain(domain)._as_predicate(self)
return self.browse(rec_id for rec_id, rec in zip(self._ids, self) if predicate(rec))
```

Тот же AST, но **в Python**: `_as_predicate` оптимизирует до `DYNAMIC_VALUES` (не FULL, \~1061) и строит функцию через `field.filter_function(...)`. Для `Query`/`SQL`-значений и `DomainCustom` без `predicate` он всё равно идёт в БД (`_search(... 'id' in records.ids ...)`). Семантика `NULL`/`False` должна совпадать с SQL-путём — проверим в практике.

## 12. Коротко: ключевые механизмы

- **Домен = неизменяемый AST** (`DomainBool`, `DomainNot`, `DomainAnd/Or`, `DomainCondition`, `DomainCustom`); список разбирается стеком с конца, остаток — неявный `AND`.
- **Оптимизация до неподвижной точки** по уровням `BASIC → DYNAMIC_VALUES → FULL`: путь с точкой → `any`, `=`→`in`, пустой `in` → `FALSE`, строка против m2o → `display_name`, `_inherits` → `any` по родителю, `search=` → ваш метод, слияние `in`-множеств (кроме x2many), сортировка детей.
- **`_search`**: ACL → `active = True` (если в домене нет `active`) → `optimize_full` → `FALSE` = пустой Query без SQL → WHERE → record rules (в sudo, без `active_test`) отдельным `AND` → order/limit/offset.
- **Query ленивый и мемоизирует ids**; как значение домена превращается в подзапрос; известный результат подставляется литералом.
- **`condition_to_sql`**: `not in`/`!=`/отрицательный `like` добавляют `OR IS NULL`; `False` ↔ `IS NULL`; `to_flush` на каждой колонке.
- **Many2one `any`**: sudo/`bypass_search_access` → `LEFT JOIN`; иначе `IN (SELECT ...)` с правилами комодели; архивные комодели **не** отфильтрованы.
- **`SQL`** склеивает код, параметры и `to_flush`; свой SQL в домен — через `Domain.custom`.
- `_where_calc` в 19.0 нет.

## 13. Практическое задание (локальный Odoo 19, `odoo-bin shell`)

Включите лог SQL (`--log-level=debug_sql`). Импорт: `from odoo.fields import Domain` (в 19.0 `odoo/fields/__init__.py` реэкспортирует `odoo.orm.domains.Domain`). Помните: в shell `env` создан от суперпользователя, а `Environment.__new__` при `uid == SUPERUSER_ID` ставит `su = True`.

1. **AST.** `d = Domain(['|', ('name', 'ilike', 'a'), ('parent_id.name', 'ilike', 'b'), ('id', '!=', 1)])`. Выведите `type(d)`, `d.children`, `repr(d)`. Затем `P = env['res.partner']`; `d.optimize(P)` и `d.optimize_full(P)` — что стало с `parent_id.name`, с `!=`? В каком порядке оказались дети?
2. **Константы.** `Domain([('id', 'in', [])]) & Domain('name', 'ilike', 'x')` → `.optimize(P)`. Затем `P.search([('id', 'in', []), ('name', 'ilike', 'x')])` — сколько SQL-запросов в логе?
3. **Query без выполнения.** `q = P._search([('parent_id.name', 'ilike', 'a')], limit=5)`; `print(q)` (там `__str__` с кодом и параметрами). Есть ли `LEFT JOIN` и `active`? Теперь то же через `P.with_user(env.ref('base.user_demo'))._search(...)` (нужен demo-пользователь) — что изменилось: JOIN или `IN (SELECT ...)`? Где record rules?
4. **`!=` и NULL.** Найдите партнёров с пустым `ref`. Сравните `P.search_count([('ref', '!=', 'X')])` и `env.cr.execute("SELECT count(*) FROM res_partner WHERE ref <> 'X' AND active")`. Объясните разницу через `condition_to_sql`.
5. **Вложенный Query.** `sub = env['res.country']._search([('code', 'in', ['BY', 'PL'])])`; `print(P._search([('country_id', 'in', sub)]))`. Сколько SQL выполнилось до `print`? Как выглядит условие на `country_id`?
6. **`active`.** `print(P._search([]))` и `print(P._search([('active', 'in', [True, False])]))` — есть ли условие на `active` во втором случае?

Запишите `print(q)` и количество SQL — пригодятся в ответе.

## 14. Вопросы уровня эксперта

1. Почему `optimize()` (BASIC) можно безопасно кэшировать/отдавать клиенту, а `optimize_full()` — нет? Приведите два конкретных правила из кода, которые делают FULL зависимым от транзакции/пользователя.
2. `_search` добавляет `active = True`, только если в домене нет условия на `active`. Домен `[('child_ids', 'any', [('active', '=', False)])]` на `res.partner` — будет ли добавлен фильтр `active = True` на сами партнёры, и почему (опирайтесь на `iter_conditions` и на то, где хранится поддомен `any`)?
3. Пользователь без sudo ищет `account.move` по `('partner_id.name', 'ilike', 'acme')`. Опишите путь условия через оптимизации и `Many2one.condition_to_sql`: JOIN или подзапрос, где окажутся record rules `res.partner`, отфильтруются ли архивные партнёры. Что изменится под `sudo()`?
4. Почему `('tag_ids', 'in', [1]) AND ('tag_ids', 'in', [2])` не сливается в одно условие, а для many2one `('partner_id', 'in', [1]) AND ('partner_id', 'in', [2])` превращается в `FALSE`? Какой запрос к БД будет во втором случае?
5. Вы пишете вычисляемое поле `is_overdue` с `search='_search_is_overdue'`, который поддерживает только `('in', [True])`. Что сделает ORM для `('is_overdue', '=', False)` и для `('is_overdue', 'not in', [True])` — по коду `_optimize_boolean_in` и `_optimize_field_search_method`? Когда пользователь увидит `UserError`?
