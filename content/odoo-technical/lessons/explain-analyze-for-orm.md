---
title: EXPLAIN ANALYZE для запросов ORM — Query, SQL и план PostgreSQL
slug: explain-analyze-for-orm
direction: odoo-technical
module: performance
order: 30
level: advanced
kind: lesson
est_minutes: 20
summary: 'Как получить реальный SQL запроса ORM и разобрать его план: SQL и Query, путь search → _search → _fetch_query, EXPLAIN (ANALYZE, BUFFERS) и index= на полях.'
outcomes:
- Как устроены SQL (код, параметры, to_flush) и Query
- 'Как search доходит до SQL: _search, _fetch_query, execute_query и flush'
- Как получить реальный SQL и выполнить EXPLAIN (ANALYZE, BUFFERS) из odoo shell
- Как читать план PostgreSQL и какие индексы создаёт index=
prerequisites: []
tags:
- performance
- postgresql
- explain
- indexes
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/tools/query.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/query.py
- title: odoo/tools/sql.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/sql.py
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
- title: odoo/orm/environments.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/environments.py
- title: odoo/orm/fields.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py
- title: odoo/orm/registry.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py
- title: odoo/sql_db.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/sql_db.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Третий урок модуля 5 «Производительность и PostgreSQL». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/tools/query.py`, `odoo/tools/sql.py`, `odoo/orm/models.py`, `odoo/orm/environments.py`, `odoo/orm/fields.py`, `odoo/orm/registry.py`, `odoo/sql_db.py`. Номера строк даны по состоянию ветки на момент подготовки урока (HEAD `aaa26031`), поэтому они приблизительные (`~`). Всё, что касается самого `EXPLAIN` (узлы плана, `BUFFERS`), — это поведение PostgreSQL, а не код Odoo. Об этом сказано отдельно в разделе 7.
:::

::: tip
Урок 26 отвечал на вопрос «**сколько** запросов», урок 27 — «**откуда** они». Сегодняшний урок отвечает на вопрос «**почему** этот один запрос медленный»: берём SQL, который построил ORM, и смотрим его план в PostgreSQL.
:::

## 1. Тема и зачем она нужна

Типичный сценарий после профайлера: в speedscope видно, что из 1,9 секунды ответа 1,4 секунды уходят на **один** `sql(...)` под `web_search_read` или `web_read_group`. Число запросов в порядке, Python не виноват. Значит, проблема в самом запросе: нет индекса, сортировка по many2one тянет JOIN, `ilike` по `unaccent(...)` не попадает в индекс, record rule добавил подзапрос.

Ответить на это может только **план выполнения** PostgreSQL. А чтобы его получить, нужно знать, как ORM строит SQL:

- `search()` и `_read_group()` не пишут SQL строкой. Они собирают объект `Query` (`odoo/tools/query.py`) из кусков `SQL` (`odoo/tools/sql.py`);
- `Query` **ленивый**: `_search()` возвращает его, ещё ничего не выполнив;
- у `SQL` есть `code` и `params`. Курсор Odoo умеет `mogrify` объекта `SQL`, то есть подставить параметры и получить точный текст, который уйдёт в базу.

Отсюда сегодняшний рецепт: `_search()` → `query.select(...)` → `SQL("EXPLAIN (ANALYZE, BUFFERS) %s", ...)` → `env.cr.execute`. Дальше разберём каждый шаг по исходникам.

## 2. `SQL`: код + параметры + поля для flush

`odoo/tools/sql.py` (\~46–139), главное:

```python
class SQL:
    __slots__ = ('__code', '__params', '__to_flush')

    def __init__(self, code: (str | SQL) = "", /, *args, to_flush=None, **kwargs):
        ...
        code_list = []
        params_list = []
        to_flush_list = []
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

Построчно:

- Каждый аргумент `%s` — **либо** вложенный `SQL`, тогда его код вклеивается как есть, а параметры и `to_flush` дописываются в общий список, **либо** обычное значение. Тогда в код попадает плейсхолдер `%s`, а значение уходит в `params`. Так строится дерево из кусков без ручной склейки параметров.
- `code.replace('%%', '%%%%')`: литеральный `%` нужно экранировать как `%%` даже без параметров (`SQL("foo LIKE 'a%%'")` из docstring). После подстановки он должен остаться `%%` для psycopg2.
- `to_flush` — **метаданные**: поля, от которых зависит этот кусок SQL. Сам SQL они не меняют, но нужны перед выполнением (раздел 5).

Ещё три детали из того же файла:

```python
    @classmethod
    def identifier(cls, name: str, subname: (str | None) = None, to_flush=None) -> SQL:
        assert name.isidentifier() or IDENT_RE.match(name), f"{name!r} invalid for SQL.identifier()"
        if subname is None:
            return cls(f'"{name}"', to_flush=to_flush)
        ...
        return cls(f'"{name}"."{subname}"', to_flush=to_flush)

    def __iter__(self):
        warnings.warn("Deprecated since 19.0, use code and params properties directly", DeprecationWarning)
        yield self.code
        yield self.params
```

- `SQL.identifier('res_partner', 'name')` даёт `"res_partner"."name"`, имя проверяется регуляркой. Именно так ORM пишет все имена таблиц и колонок, поэтому в логах они всегда в кавычках.
- Старый приём `code, params = sql` в 19.0 **deprecated**, вместо него — `sql.code` / `sql.params`.

И курсор (`odoo/sql_db.py`, \~414–425):

```python
    def mogrify(self, query, params=None) -> bytes:
        if isinstance(query, SQL):
            assert params is None, "Unexpected parameters for SQL query object"
            query, params = query.code, query.params
        return self._obj.mogrify(query, params)

    def execute(self, query, params=None, log_exceptions: bool = True) -> None:
        ...
        if isinstance(query, SQL):
            assert params is None, "Unexpected parameters for SQL query object"
            query, params = query.code, query.params
```

`env.cr.mogrify(sql)` возвращает **bytes** с подставленными параметрами. Это тот же текст, что пишет `odoo.sql_db` в DEBUG (`_format` = `mogrify(...).decode(...)`, урок 26). Его можно скопировать в `psql`.

## 3. `Query`: FROM, JOIN, WHERE, ORDER, LIMIT

`odoo/tools/query.py` (\~56–79), состояние объекта:

```python
    def __init__(self, env, alias: str, table: (SQL | None) = None):
        self._env = env
        self._tables: dict[str, SQL] = {
            alias: table if table is not None else SQL.identifier(alias),
        }
        # joins {alias: (kind(SQL), table(SQL), condition(SQL))}
        self._joins: dict[str, tuple[SQL, SQL, SQL]] = {}
        self._where_clauses: list[SQL] = []
        self.groupby: SQL | None = None
        self._order_groupby: list[SQL] = []
        self.having: SQL | None = None
        self._order: SQL | None = None
        self.limit: int | None = None
        self.offset: int | None = None
        # memoized result
        self._ids: tuple[int, ...] | None = None
```

- Первый ключ `_tables` — главная таблица (`query.table`). Остальные таблицы приходят через `_joins`.
- `_where_clauses` — список `SQL`, который потом склеивается через `AND`.
- `_ids` — **мемоизированный результат**. Любой `add_where`/`add_join` сбрасывает его строкой `self._ids = self._ids and None`.

JOIN-ы и алиасы (\~112–129):

```python
    def join(self, lhs_alias, lhs_column, rhs_table, rhs_column, link) -> str:
        rhs_alias = self.make_alias(lhs_alias, link)
        condition = SQL("%s = %s", SQL.identifier(lhs_alias, lhs_column), SQL.identifier(rhs_alias, rhs_column))
        self.add_join('JOIN', rhs_alias, rhs_table, condition)
        return rhs_alias
```

Алиас строится как `f"{src_table_alias}__{link}"` через `make_identifier`, например `res_partner__parent_id`. Если имя длиннее 63 символов (лимит PostgreSQL), `make_identifier` обрезает его до 54 символов и дописывает `_` + crc32 (`odoo/tools/sql.py`, \~800–809). Поэтому в плане иногда встречаются алиасы вида `sale_order_line__order_id__partner_id_..._1a2b3c4d`. Повторный `add_join` с тем же алиасом не дублирует JOIN, он только проверяет `assert`, что условие то же.

Сборка SELECT (\~181–194):

```python
    def select(self, *args: str | SQL) -> SQL:
        sql_args = map(SQL, args) if args else [SQL.identifier(self.table, 'id')]
        return SQL(
            "%s%s%s%s%s%s%s%s",
            SQL("SELECT %s", SQL(", ").join(sql_args)),
            SQL(" FROM %s", self.from_clause),
            SQL(" WHERE %s", self.where_clause) if self._where_clauses else SQL(),
            SQL(" GROUP BY %s", self.groupby) if self.groupby else SQL(),
            SQL(" HAVING %s", self.having) if self.having else SQL(),
            SQL(" ORDER BY %s", self._order) if self._order else SQL(),
            SQL(" LIMIT %s", self.limit) if self.limit else SQL(),
            SQL(" OFFSET %s", self.offset) if self.offset else SQL(),
        )
```

- Без аргументов выбирается только `"table"."id"`: это и есть SQL «голого» `search()`.
- `LIMIT`/`OFFSET` передаются **параметрами** (`%s`), а не вклеиваются в код.
- Условие `if self.limit` — **по истинности**. При `limit=0` строки `LIMIT` в SQL не будет вовсе.

Подзапрос (\~196–220):

```python
    def subselect(self, *args: str | SQL) -> SQL:
        if self._ids is not None and not args:
            if not self._ids:
                return SQL("(SELECT 1 WHERE FALSE)")
            return SQL("%s", self._ids)
        if self.limit or self.offset:
            return SQL("(%s)", self.select(*args))
        ...
        return SQL("(%s%s%s)", SQL("SELECT %s", ...), SQL(" FROM %s", ...), SQL(" WHERE %s", ...))
```

Если результат уже известен (`_ids`), вместо подзапроса подставляется кортеж id. Без LIMIT/OFFSET `ORDER BY` выбрасывается: внутри `IN (...)` порядок не важен. Это значит, что один и тот же домен с `('x_id', 'in', <Query>)` даст **разный** SQL (и разный план), смотря был ли Query уже выполнен.

Выполнение (\~222–276):

```python
    def get_result_ids(self) -> tuple[int, ...]:
        if self._ids is None:
            self._ids = tuple(id_ for id_, in self._env.execute_query(self.select()))
        return self._ids

    def __len__(self) -> int:
        if self._ids is None:
            if self.limit or self.offset:
                sql = SQL("SELECT COUNT(*) FROM (%s) t", self.select(""))
            else:
                sql = self.select('COUNT(*)')
            return self._env.execute_query(sql)[0][0]
        return len(self.get_result_ids())

    def __str__(self) -> str:
        sql = self.select()
        return f"<Query: {sql.code!r} with params: {sql.params!r}>"
```

- `bool(query)`, `iter(query)` и `len(query)` выполняют SQL. Простое `print(query)` — **нет**: оно только собирает `select()`, поэтому так удобно смотреть SQL в shell.
- `search_count(domain, limit=...)` = `len(self._search(domain, limit=limit))` (`models.py`, \~1371–1372). С `limit` получается `SELECT COUNT(*) FROM (SELECT  FROM ... LIMIT n) t`: `select("")` даёт пустой список колонок, и PostgreSQL это допускает. Так `COUNT` не сканирует больше `n` строк.

## 4. Как ORM доходит до SQL: `search` → `_search` → `_fetch_query`

`odoo/orm/models.py`, `search()` (\~1391) — это просто `search_fetch(domain, [], ...)`. А `search_fetch` (\~1420–1431):

```python
        query = self._search(domain, offset=offset, limit=limit, order=order or self._order)
        if query.is_empty():
            ...
            return self.browse()
        fields_to_fetch = self._determine_fields_to_fetch(field_names)
        return self._fetch_query(query, fields_to_fetch)
```

`_search` (\~5370–5413), ядро:

```python
        check_access = not (self.env.su or bypass_access)
        if check_access:
            self.browse().check_access('read')

        domain = Domain(domain)
        if (
            self._active_name
            and active_test
            and self.env.context.get('active_test', True)
            and not any(leaf.field_expr == self._active_name for leaf in domain.iter_conditions())
        ):
            domain &= Domain(self._active_name, '=', True)

        domain = domain.optimize_full(self)
        if domain.is_false():
            return self.browse()._as_query()
        query = Query(self.env, self._table, self._table_sql)
        if not domain.is_true():
            query.add_where(domain._to_sql(self, self._table, query))

        if check_access:
            self_sudo = self.sudo().with_context(active_test=False)
            sec_domain = self.env['ir.rule']._compute_domain(self._name, 'read')
            sec_domain = sec_domain.optimize_full(self_sudo)
            if sec_domain.is_false():
                return self.browse()._as_query()
            if not sec_domain.is_true():
                query.add_where(sec_domain._to_sql(self_sudo, self._table, query))

        if order:
            query.order = self._order_to_sql(order, query)
        if limit is not None and limit is not False:
            query.limit = limit
        if offset is not None:
            query.offset = offset
        return query
```

Что это значит для плана:

1. **`active = True` добавляется автоматически**, если в домене нет условия по `active`. Это отдельный предикат в `WHERE`, и планировщик должен его учесть.
2. Домен проходит `optimize_full` и только потом `_to_sql`. Оптимизатор доменов нормализует и упрощает условия, поэтому SQL может заметно отличаться от того, что написано в Python. Смотрите **итоговый** SQL, а не домен.
3. Домен record rules (урок 20) — **второе** условие в `WHERE`, построенное под `sudo()` и с `active_test=False`. Под `sudo()` (`env.su`) его нет совсем. Значит, **план под админом и под обычным пользователем — разные запросы**. Профилировать и делать `EXPLAIN` нужно под тем пользователем, у которого тормозит.
4. Ветка `domain.is_false()` возвращает пустой Query, и SQL не выполняется вообще.
5. `_search` **не** применяет `_order` по умолчанию (docstring: «No default order is applied»). Его подставляет `search_fetch` (`order or self._order`). Поэтому `print(Model._search(dom))` без `order=` покажет запрос **без ORDER BY**. План такого запроса может сильно отличаться от реального `search()`.

Сортировка, `_order_field_to_sql` (\~5280–5340), два важных случая:

```python
        if field.type == 'many2one':
            ...
            comodel = self.env[field.comodel_name]
            if property_name == 'id':
                coorder = 'id'
                ...
            else:
                coorder = comodel._order
            ...
            # LEFT JOIN the comodel table, in order to include NULL values, too
            _comodel, coalias = field.join(self, alias, query)
            reverse = direction.code == 'DESC'
            term = comodel._order_to_sql(coorder, query, alias=coalias, reverse=reverse)
        ...
        sql_field = self._field_to_sql(alias, field_name, query)
        if field.type == 'boolean':
            sql_field = SQL("COALESCE(%s, FALSE)", sql_field)
```

- `order='partner_id'` сортирует **не по числу `partner_id`**, а по `_order` модели `res.partner`, через `LEFT JOIN` на её таблицу (рекурсивно, с защитой от циклов через `__m2o_order_seen`). В плане это JOIN + Sort по колонкам чужой таблицы, и индекс по `partner_id` для сортировки не поможет. `order='partner_id.id'` (или `_order = 'id'` у comodel) сортирует по самой колонке.
- Boolean сортируется как `COALESCE(col, FALSE)`. Это выражение, а не колонка, поэтому обычный btree-индекс по колонке для такой сортировки не используется.

Чтение колонок, `_fetch_query` (\~3904–3923):

```python
        if column_fields:
            sql_terms = [SQL.identifier(self._table, 'id')]
            for field in column_fields:
                ...
                    sql = self._field_to_sql(self._table, field.name, query)
                    if not field.translate:
                        to_flush = (f for f in sql.to_flush if f != field)
                        sql = SQL("%s", sql, to_flush=to_flush)
                sql_terms.append(sql)
            rows = self.env.execute_query(query.select(*sql_terms))
```

Тот же `Query` из `_search`, только `select()` получает список колонок. Получается **один** запрос «найти + прочитать», а не `SELECT id` и потом отдельный `SELECT ... WHERE id IN`. Именно его вы увидите в профайлере под `web_search_read`. Обратите внимание: из `to_flush` убирается само читаемое поле (кроме переводимых). По комментариям в коде: flush нужен переводимым полям, чтобы получить значение `en_US`. Для остальных ожидающие записи можно не сбрасывать, потому что `_insert_cache` не перезаписывает значения, которые уже лежат в кэше.

`_read_group` (\~1908–1938) устроен так же:

```python
        query = self._search(domain)
        ...
        query.limit = limit
        query.offset = offset
        groupby_terms = {spec: self._read_group_groupby(self._table, spec, query) for spec in groupby}
        aggregates_terms = [self._read_group_select(spec, query) for spec in aggregates]
        select_args = [*[groupby_terms[spec] for spec in groupby], *aggregates_terms]
        if groupby_terms:
            query.order = self._read_group_orderby(order, groupby_terms, query)
            query.groupby = SQL(", ").join(groupby_terms.values())
            query.having = self._read_group_having(list(having), query)
        row_values = self.env.execute_query(query.select(*select_args))
```

- `_search(domain)` здесь вызван **без** `order`. Порядок групп задаёт `_read_group_orderby`: без явного `order` он сортирует по самим выражениям группировки (`order = ','.join(groupby_terms)`, \~2167–2171).
- Группировка по `date:month` даёт выражение `date_trunc(...)` прямо в `GROUP BY` (\~2115). Many2one без явного `order` группируется по самой колонке (`traverse_many2one = False`). С явным `order` по этому полю `_read_group_orderby` вызывает `_order_to_sql` (\~2199–2206): появляется `LEFT JOIN` на comodel, а его колонки сортировки дописываются в `GROUP BY`. В плане это HashAggregate или Sort + GroupAggregate.
- Готового метода, который вернул бы SQL `_read_group` без выполнения, **в коде нет**. SQL собирается и сразу выполняется. Чтобы его увидеть, включите `odoo.sql_db` на DEBUG (урок 26) или снимите профиль (урок 27) и скопируйте текст из лога.

## 5. Выполнение: `execute_query` и flush

`odoo/orm/environments.py` (\~515–535):

```python
    def flush_query(self, query: SQL) -> None:
        fields_to_flush = tuple(query.to_flush)
        if not fields_to_flush:
            return
        fnames_to_flush = defaultdict[str, OrderedSet[str]](OrderedSet)
        for field in fields_to_flush:
            fnames_to_flush[field.model_name].add(field.name)
        for model_name, field_names in fnames_to_flush.items():
            self[model_name].flush_model(field_names)

    def execute_query(self, query: SQL) -> list[tuple]:
        assert isinstance(query, SQL)
        self.flush_query(query)
        self.cr.execute(query)
        return [] if self.cr.description is None else self.cr.fetchall()
```

Важно для экспериментов: **flush выполняет не `cr.execute`, а `env.execute_query`**. Если вы руками делаете `env.cr.execute(SQL("EXPLAIN ... %s", query.select()))`, отложенные записи по полям из `to_flush` **не** уйдут в базу. Если перед этим вы меняли записи в том же shell, `EXPLAIN` увидит старые данные. Безопаснее либо вызвать `env.flush_all()`, либо `env.execute_query(SQL("EXPLAIN ...", ...))`: обёртка `SQL("... %s", inner)` сохраняет `to_flush` из `inner` (раздел 2).

## 6. Рецепт: реальный SQL и `EXPLAIN (ANALYZE, BUFFERS)` из `odoo shell`

```python
from odoo.tools import SQL

Partner = env['res.partner'].with_user(env.ref('base.user_demo'))   # нужный пользователь (base.user_demo есть только с демо-данными)
query = Partner._search(
    [('name', 'ilike', 'deco'), ('is_company', '=', True)],
    order=Partner._order,          # как в search(): иначе ORDER BY не будет
    limit=80,
)
print(query)                                  # <Query: '...' with params: [...]>
sql = query.select()                          # SELECT "res_partner"."id" FROM ...
print(env.cr.mogrify(sql).decode())           # точный текст для psql

env.flush_all()
rows = env.execute_query(SQL("EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) %s", sql))
print("\n".join(r[0] for r in rows))
env.cr.rollback()                             # привычка: ANALYZE реально выполняет запрос
```

Комментарии:

- `with_user(...)` нужен, чтобы `_search` добавил record rules этого пользователя (раздел 4, п. 3). Под `env` в `odoo shell` (суперпользователь, `su=True`) их не будет.
- Если нужен запрос «найти + прочитать», как в списке, передайте колонки: `query.select(*[SQL.identifier(Partner._table, f) for f in ('name', 'email')])`. Это упрощение: настоящий `_fetch_query` строит выражения через `_field_to_sql`, и для переводимых или company-dependent полей они сложнее. Точный текст берите из лога DEBUG.
- `EXPLAIN ANALYZE` **реально выполняет** запрос. Для `SELECT` это безопасно. Для `UPDATE`/`DELETE` всегда делайте `rollback` и не запускайте это на проде.
- Тот же текст из `mogrify` можно прогнать в `psql` на копии базы: `EXPLAIN (ANALYZE, BUFFERS) <текст>;`. Удобно для экспериментов с `SET enable_seqscan = off` или `CREATE INDEX` на копии.

## 7. Как читать план (PostgreSQL, не Odoo)

::: warning
Этот раздел описывает поведение PostgreSQL по его документации, а не исходники Odoo. Конкретные числа в вашем плане будут другими.
:::

Пример формы плана для запроса из раздела 6 (схематично, числа условные):

```sql
Limit  (cost=0.42..512.30 rows=80 width=..) (actual time=0.09..48.7 rows=12 loops=1)
  Buffers: shared hit=9123 read=210
  ->  Index Scan using <индекс по колонке сортировки> on res_partner  (...)
        Filter: (active AND is_company AND (unaccent((name)::text) ~~* unaccent('%deco%')))
        Rows Removed by Filter: 41230
        Buffers: shared hit=9123 read=210
Planning Time: 0.6 ms
Execution Time: 48.9 ms
```

На что смотреть:

- **`cost=a..b`** — оценка планировщика в условных единицах: стоимость до первой строки и до последней. **`actual time=a..b`** — реальные миллисекунды на **один** `loop`. Итог по узлу = `actual time × loops`.
- **`rows` в оценке против `rows` в actual.** Расхождение в 10–1000 раз означает плохую статистику или коррелированные условия. Отсюда неверный выбор Nested Loop или Hash Join. Первое средство — `ANALYZE <таблица>`.
- **`Rows Removed by Filter`** — строки, которые прочитали и выбросили. Большое число при маленьком результате — главный признак, что условие не покрыто индексом.
- **`Buffers: shared hit/read`** — страницы по 8 КБ из кэша PostgreSQL и с диска. Это показатель объёма работы, который меньше зависит от «тёплого» кэша, чем время.
- **`Limit` над `Index Scan` по колонке сортировки** — PostgreSQL идёт по индексу в нужном порядке и фильтрует на лету, пока не наберёт 80 строк. Если подходящих строк мало, он прочитает почти всю таблицу. Это классическая ловушка `ORDER BY ... LIMIT` при редком фильтре.
- **`Sort` с `Sort Method: external merge Disk`** — сортировка не уместилась в `work_mem`.
- **`SubPlan` / `Hashed SubPlan`** — подзапросы из доменов вида `x_ids.y` или из record rules. `SubPlan` с `loops=N` выполняется на каждую строку.

## 8. Индексы, которые ORM создаёт сам: `index=`

Атрибут поля (`odoo/orm/fields.py`, docstring \~109–117): `True`/`'btree'` — обычный btree, `'btree_not_null'` — btree без NULL, `'trigram'` — GIN с триграммами. У company-dependent полей по умолчанию стоит `'btree_not_null'` (\~475).

Создание — `Registry.check_indexes` (`odoo/orm/registry.py`, \~881–939), ветки выражения:

```python
            if will_index:
                column_expression = f'"{field.name}"'
                if index == 'trigram':
                    if field.translate:
                        column_expression = f'''(jsonb_path_query_array({column_expression}, '$.*')::text)'''
                    if self.has_unaccent == FunctionStatus.INDEXABLE:
                        column_expression = self.unaccent(column_expression)
                    ...
                    expression = f'{column_expression} gin_trgm_ops'
                    method = 'gin'
                    where = ''
                elif index == 'btree_not_null' and field.company_dependent:
                    expression = f'({column_expression} IS NOT NULL)'
                    method = 'btree'
                    where = f'{column_expression} IS NOT NULL'
                else:  # index in ['btree', 'btree_not_null'， True]
                    expression = f'{column_expression}'
                    method = 'btree'
                    where = f'{column_expression} IS NOT NULL' if index == 'btree_not_null' else ''
```

И связь с SQL из домена (`odoo/orm/fields.py`, \~1315–1332): для `ilike` ORM оборачивает **обе стороны** в `registry.unaccent(...)`, а `registry.unaccent` равен функции `unaccent(...)` только если расширение есть (`registry.py`, \~322). Поэтому trigram-индекс строится **с тем же `unaccent`**, только если функция `INDEXABLE`. Иначе выражение в индексе и в `WHERE` не совпадут, и индекс не будет использоваться (на это указывает предупреждение в коде).

Детали, которые видны только в коде:

- Имя индекса — `make_index_name(table, field)` = `{table}__{field}_index` (`sql.py`, \~812–814). По нему его легко найти в `\d table` и в плане.
- «Устаревшим» индекс считается **только при другом методе доступа** (`existing[indexname][1] != expected_method`: `gin` против `btree`). Переход `btree` ↔ `btree_not_null` метод не меняет, и такой индекс **не пересоздаётся**.
- Если убрать `index=` из поля, индекс **не удаляется**: в лог пишется `Keep unexpected index ...` (\~941–942).
- Для переводимых полей допустим только `'trigram'`, остальные варианты игнорируются с предупреждением (\~885–887).

Составные индексы (`models.Index`, `UniqueIndex` в `odoo/orm/table_objects.py`) — тема следующего урока.

## 9. Краткое резюме механики

- `SQL` — дерево кусков: `code` + `params` + `to_flush`. `SQL.identifier` пишет имена в кавычках. `code, params = sql` в 19.0 deprecated.
- `Query` — ленивое описание SELECT: `_tables`, `_joins` (алиасы `a__link`, ≤ 63 символов), `_where_clauses`, `order`, `limit`/`offset` параметрами. `print(query)` не выполняет SQL, а `bool`/`len`/`iter` выполняют.
- `search` → `search_fetch` → `_search` (+ `active`, `optimize_full`, record rules при `not su`, `order`) → `_fetch_query` → **один** `SELECT id, колонки ...`. У `_read_group` тот же `_search`, плюс `GROUP BY`/`HAVING`/`ORDER BY` по группам.
- `_search` без `order=` не даёт `ORDER BY`. Сортировка по many2one = `LEFT JOIN` + `_order` comodel, по boolean = `COALESCE`.
- `env.execute_query` делает flush по `to_flush`, а сырой `cr.execute` — нет.
- Рецепт: `_search(..., order=Model._order)` под нужным пользователем → `query.select()` → `cr.mogrify` → `env.execute_query(SQL("EXPLAIN (ANALYZE, BUFFERS) %s", sql))` → `rollback`.
- `index=`: btree / `btree_not_null` (`WHERE col IS NOT NULL`) / trigram (GIN, `unaccent`, если `INDEXABLE`). Пересоздаётся только при смене метода, при удалении атрибута индекс остаётся.

## 10. Практическое задание (локальный Odoo 19)

1. **SQL поиска.** В `odoo shell` постройте `env['res.partner']._search([('name', 'ilike', 'a')], limit=80)` и выведите `print(query)`. Потом то же с `order=env['res.partner']._order`. Сравните тексты: что добавилось в `ORDER BY` и какие JOIN-ы появились, если `_order` модели ссылается на many2one? Найдите в SQL условие `active`, которое вы не писали.
2. **Админ против пользователя.** Повторите `_search` для `sale.order` (или любой модели с record rules) через `env['sale.order']` и через `env['sale.order'].with_user(<обычный пользователь>)`. Сравните `WHERE`, затем сравните два `EXPLAIN (ANALYZE, BUFFERS)`: `Execution Time`, `Rows Removed by Filter`, `Buffers`.
3. **Ловушка `ORDER BY ... LIMIT`.** Создайте (на тестовой базе) \~200 000 партнёров через `INSERT ... SELECT generate_series(...)` в `psql` и выполните `ANALYZE res_partner`. Получите план поиска `[('name', 'ilike', '<редкая подстрока>')]` с `order='name'` и `limit=80`. Если `pg_trgm` установлен, добавьте в своём модуле `index='trigram'` на подходящее поле, обновите модуль, найдите индекс `res_partner__<поле>_index` в `\d res_partner` и сравните планы до и после.
4. **`_read_group`.** Включите `logging.getLogger('odoo.sql_db').setLevel(logging.DEBUG)` в shell, выполните `env['sale.order.line']._read_group([], ['order_partner_id', 'create_date:month'], ['price_subtotal:sum'])`, возьмите SQL из лога и прогоните `EXPLAIN (ANALYZE, BUFFERS)` в `psql`. Какой узел агрегации выбрал PostgreSQL? Повторите с `order='order_partner_id'`: появился ли JOIN и что добавилось в `GROUP BY`? Объясните по `_read_group_orderby`.
5. **Flush.** Измените `name` одного партнёра без `flush`, затем сравните результат `env.cr.execute(SQL("SELECT name FROM res_partner WHERE id = %s", pid))` и `env.execute_query(SQL("SELECT %s FROM res_partner WHERE id = %s", SQL.identifier('res_partner', 'name', to_flush=env['res.partner']._fields['name']), pid))`. Объясните разницу по коду раздела 5.

## 11. Экспертные вопросы

1. `print(env['res.partner']._search(dom))` и `env['res.partner'].search(dom)` под одним и тем же пользователем отправляют в базу разный SQL. Назовите все отличия по коду `search_fetch`/`_search`/`_fetch_query`, а не только `ORDER BY`. Почему `EXPLAIN` «голого» `_search` может показать быстрый план, а реальный список всё равно тормозит?
2. Список `account.move.line` с `order='partner_id'` и `limit=80` выполняется 3 секунды, хотя на `partner_id` есть индекс. Объясните по `_order_field_to_sql`, какой SQL получается и почему индекс по `partner_id` не помогает. Предложите два исправления: одно на уровне ORM (`order=...`), другое — на уровне PostgreSQL (какой индекс и на какой таблице) — и их цену.
3. Разработчик поменял `index=True` на `index='btree_not_null'` у поля, в котором 95 % NULL, обновил модуль, а размер индекса не изменился. Почему, по коду `check_indexes`? Что нужно сделать, чтобы получить частичный индекс, и почему ORM не удаляет индекс, если убрать `index=` совсем?
4. `index='trigram'` на `name` есть, `pg_trgm` установлен, но `ilike` всё равно идёт через Seq Scan. Назовите причины по коду `check_indexes` и `_condition_to_sql` (`unaccent`, `FunctionStatus.INDEXABLE`, переводимое поле и `jsonb_path_query_array`) и по PostgreSQL (длина шаблона, селективность, статистика). Как проверить, что выражение в индексе совпадает с выражением в `WHERE`?
5. Вы переопределяете `_search` своей модели и после `super()` делаете `query.add_where(SQL("EXISTS (SELECT 1 FROM my_table m WHERE m.res_id = %s)", SQL.identifier(self._table, 'id')))`. Какие последствия это имеет для мемоизации `_ids`, для `subselect()` (когда этот Query подставят в домен другой модели), для flush (нет `to_flush`) и для плана (`SubPlan` против semi-join)? Как переписать условие безопаснее?
