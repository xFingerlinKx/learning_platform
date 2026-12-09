---
title: Диагностика медленного list view — от лога до исправления
slug: slow-list-view-diagnosis
direction: odoo-technical
module: performance
order: 60
level: advanced
kind: lesson
est_minutes: 22
summary: 'Сквозной кейс «список открывается 6 секунд»: от web_search_read и лога werkzeug через профайлер и EXPLAIN к исправлениям и тесту с assertQueryCount.'
outcomes:
- 'Какой путь проходит запрос списка: маршрут, web_search_read и web_read'
- Как по логу и счётчикам найти лишние запросы
- Как профайлер и EXPLAIN показывают источник запросов и причину медленного основного запроса
- Как исправить проблему и закрепить результат тестом assertQueryCount
prerequisites: []
tags:
- performance
- diagnostics
- list-view
- profiler
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: addons/web/controllers/dataset.py
  url: https://github.com/odoo/odoo/blob/19.0/addons/web/controllers/dataset.py
- title: addons/web/models/models.py
  url: https://github.com/odoo/odoo/blob/19.0/addons/web/models/models.py
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
- title: odoo/orm/fields.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py
- title: odoo/tools/query.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/query.py
- title: odoo/sql_db.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/sql_db.py
- title: odoo/netsvc.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/netsvc.py
- title: odoo/http.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/http.py
- title: odoo/tools/profiler.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/profiler.py
- title: addons/account/models/account_move_line.py
  url: https://github.com/odoo/odoo/blob/19.0/addons/account/models/account_move_line.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Шестой и последний урок модуля 5 «Производительность и PostgreSQL». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `addons/web/controllers/dataset.py`, `addons/web/models/models.py`, `odoo/orm/models.py`, `odoo/orm/fields.py`, `odoo/tools/query.py`, `odoo/sql_db.py`, `odoo/netsvc.py`, `odoo/http.py`, `odoo/tools/profiler.py` и `addons/account/models/account_move_line.py`. Номера строк даны по состоянию ветки на момент подготовки урока (HEAD `66f3047e`), поэтому они приблизительные (`~`). Если что-то не проверено в коде, это сказано прямо.
:::

::: tip
Это итоговый урок модуля: собираем инструменты уроков 26–30 (лог SQL, профайлер, `EXPLAIN`, индексы, `_read_group`/`search_fetch`) в **один сквозной кейс**: «список открывается 6 секунд». Пройдём путь от строки в логе до исправления и теста, который не даст проблеме вернуться.
:::

## 1. Тема и зачем она нужна

«Список тормозит» — самая частая жалоба на производительность в реальных проектах Odoo. Обычно она звучит так: «раньше открывалось сразу, а после доработки или когда записей стало 300 тысяч — 5–10 секунд». Причин немного, и почти все видны в коде одного RPC-метода — `web_search_read`:

- **N+1 в нехранимом compute** — колонка, которая на каждую строку делает `search_count()`/`search()`.
- **Дорогой `ORDER BY`** — сортировка по many2one превращается в `LEFT JOIN` и сортировку по `_order` чужой модели, и индекс на своей таблице уже не помогает.
- **Фильтр без индекса** — домен по умолчанию (`state`, даты, `company_id`) делает `Seq Scan` по всей таблице.
- **Подсчёт `length`** — второй запрос `COUNT(*)` по тому же домену; на больших таблицах он бывает дороже основного.
- **Сломанный prefetch** — compute обращается к записям по одной (`browse(id)` в цикле), и вместо одного запроса на 80 строк получается 80.

Алгоритм диагностики один и тот же: **лог → счётчик запросов → профайлер → `EXPLAIN` → исправление → `assertQueryCount`**. Ниже — по шагам, с кодом 19.0 на каждом.

### Учебный кейс

Модель из вашего тестового модуля (её вы напишете в практике):

```python
class RepairTicket(models.Model):
    _name = 'x.repair.ticket'
    _description = 'Repair ticket'
    _order = 'partner_id, id desc'          # сортировка по many2one!

    name = fields.Char(required=True)
    state = fields.Selection(
        [('new', 'New'), ('progress', 'In progress'), ('done', 'Done')],
        default='new')
    partner_id = fields.Many2one('res.partner')
    deadline = fields.Date()
    line_ids = fields.One2many('x.repair.line', 'ticket_id')
    tag_ids = fields.Many2many('x.repair.tag')
    partner_country_id = fields.Many2one(related='partner_id.country_id')
    line_count = fields.Integer(compute='_compute_line_count')

    def _compute_line_count(self):
        for ticket in self:                 # N+1
            ticket.line_count = self.env['x.repair.line'].search_count(
                [('ticket_id', '=', ticket.id)])
```

В list view колонки: `name`, `partner_id`, `partner_country_id`, `state`, `deadline`, `line_count`, `tag_ids` (`many2many_tags`). Фильтр по умолчанию: `state != 'done'`.

## 2. Что вызывает список: маршрут и `web_search_read`

Веб-клиент 19 загружает строки списка RPC-вызовом `web_search_read`. Он идёт через общий маршрут `call_kw` — `addons/web/controllers/dataset.py` \~15–32:

```python
def _call_kw_readonly(self, rule, args):
    params = request.get_json_data()['params']
    ...
    method_name = params['method']
    for cls in model_class.mro():
        method = getattr(cls, method_name, None)
        if method is not None and hasattr(method, '_readonly'):
            return method._readonly
    return False

@http.route(['/web/dataset/call_kw', '/web/dataset/call_kw/<path:path>'],
            type='jsonrpc', auth="user", readonly=_call_kw_readonly)
def call_kw(self, model, method, args, kwargs, path=None):
    ...
    return call_kw(request.env[model], method, args, kwargs)
```

Построчно:

1. URL в логе выглядит как `/web/dataset/call_kw/x.repair.ticket/web_search_read` — по нему вы сразу находите в логе нужный запрос.
2. `readonly=_call_kw_readonly` — маршрут сам решает, можно ли выполнить метод на read-only курсоре: ищет по MRO атрибут `_readonly`, который ставит декоратор `@api.readonly`. У `web_search_read` он есть (см. ниже). Для такого маршрута `odoo/http.py` (\~2370–2386) оставляет read-only курсор (`cursor_mode = 'ro'`), а при `db_replica_host` этот курсор берётся из пула реплики (`odoo/orm/registry.py` \~280). Если ваше переопределение `web_search_read` что-то **пишет**, PostgreSQL бросит `ReadOnlySqlTransaction`, `http.py` запишет в лог предупреждение `... retrying with a read/write cursor` и выполнит **весь** запрос заново на read/write курсоре. Список молча станет вдвое дороже: в строке werkzeug при настроенной реплике появится режим `ro->rw`.

Сам метод — `addons/web/models/models.py` \~64–88:

```python
@api.model
@api.readonly
def web_search_read(self, domain, specification, offset=0, limit=None, order=None, count_limit=None):
    records = self.search_fetch(domain, specification.keys(), offset=offset, limit=limit, order=order)
    values_records = records.web_read(specification)
    return self._format_web_search_read_results(domain, values_records, offset, limit, count_limit)

def _format_web_search_read_results(self, domain, records, offset=0, limit=None, count_limit=None):
    if not records:
        return {'length': 0, 'records': []}
    current_length = len(records) + offset
    limit_reached = len(records) == limit
    force_search_count = self.env.context.get('force_search_count')
    count_limit_reached = count_limit and count_limit <= current_length
    if limit and ((limit_reached and not count_limit_reached) or force_search_count):
        length = self.search_count(domain, limit=count_limit)
    else:
        length = current_length
    return {'length': length, 'records': records}
```

Это **вся** серверная часть загрузки списка, три шага:

1. `search_fetch(domain, specification.keys(), ...)` — один `SELECT id, <колонки> ... WHERE ... ORDER BY ... LIMIT` (урок 30). `specification` — словарь «поле → под-спецификация», который строит веб-клиент по колонкам list view.
2. `records.web_read(specification)` — форматирование значений и чтение связанных моделей: `display_name` у many2one, теги у many2many и т. д.
3. `_format_web_search_read_results` — `length` для пейджера «1–80 / 312 000». Второй запрос `search_count` делается, **только если страница заполнена целиком** (`limit_reached`) и `count_limit` ещё не достигнут, или если в контексте есть `force_search_count`. Если строк меньше лимита, длина считается без запроса.

Как именно веб-клиент заполняет `specification` для скрытых optional-колонок и какой `count_limit` он передаёт, я в JS-коде 19.0 для этого урока **не проверял**. Посмотрите это в DevTools на вкладке Network (это шаг 1 практики).

### 2.1. `search_count` с `limit`

`odoo/orm/models.py` \~1360 и `odoo/tools/query.py` \~265:

```python
def search_count(self, domain, limit=None) -> int:
    query = self._search(domain, limit=limit)
    return len(query)

# Query.__len__
if self._ids is None:
    if self.limit or self.offset:
        # optimization: generate a SELECT FROM, and then count the rows
        sql = SQL("SELECT COUNT(*) FROM (%s) t", self.select(""))
    else:
        sql = self.select('COUNT(*)')
    return self._env.execute_query(sql)[0][0]
```

- `search_count` вызывает `_search` **без `order`**, поэтому в `COUNT` нет ни `ORDER BY`, ни `JOIN` для сортировки по many2one. Если `COUNT` медленный, виноват домен (`WHERE`), а не сортировка.
- С `limit` получается `SELECT COUNT(*) FROM (SELECT ... LIMIT n) t`: PostgreSQL останавливается после `n` строк. Без `limit` — полный `COUNT(*)` по всем подходящим строкам.

## 3. Где рождаются лишние запросы: `web_read` → `read` → `_read_format`

`addons/web/models/models.py` \~108–160 (сокращено):

```python
@api.readonly
def web_read(self, specification: dict[str, dict]) -> list[dict]:
    fields_to_read = list(specification) or ['id']
    if fields_to_read == ['id']:
        values_list = [{'id': id_} for id_ in self._ids]
    else:
        values_list: list[dict] = self.read(fields_to_read, load=None)
    ...
    for field_name, field_spec in specification.items():
        field = self._fields.get(field_name)
        ...
        if field.type == 'many2one':
            if 'fields' not in field_spec:
                ...
                continue
            co_records = self[field_name]
            ...
            extra_fields = dict(field_spec['fields'])
            extra_fields.pop('display_name', None)
            many2one_data = {
                vals['id']: cleanup(vals)
                for vals in co_records.web_read(extra_fields)
            }
            if 'display_name' in field_spec['fields']:
                for rec in co_records.sudo():
                    many2one_data[rec.id]['display_name'] = rec.display_name
```

Построчно:

1. `self.read(fields_to_read, load=None)` — `load=None` значит «не подтягивать `display_name` для many2one внутри `read`». Это делается ниже, отдельно и пакетом.
2. `co_records = self[field_name]` — **один** рекордсет всех партнёров страницы (уроки 6–8: many2one по рекордсету и prefetch). Поэтому `display_name` для 80 строк вычисляется пакетом, а не 80 раз.
3. `co_records.web_read(extra_fields)`: если кроме `display_name` ничего не запрошено, `extra_fields` пустой, и рекурсивный `web_read` уходит в ветку `['id']` — **без запроса**.
4. `display_name` считается под `sudo()`: имя связанной записи видно, даже если на её модель нет прав (это осознанное решение, см. урок 25 про утечки через related и compute). С точки зрения производительности важно другое: `_compute_display_name` целевой модели выполняется **на всех `co_records` сразу**. Тяжёлый `_compute_display_name` (с `search` внутри цикла) тормозит каждый список, где эта модель стоит в many2one-колонке.
5. Для `one2many`/`many2many` (дальше в методе, \~162–239) — ещё один `web_read` на рекордсет всех связанных записей страницы, то есть один пакет на колонку, а не на строку.

Теперь — что делает `read()` после `search_fetch`. `odoo/orm/models.py` \~3475:

```python
def read(self, fields=None, load='_classic_read'):
    if not fields:
        fields = list(self.fields_get(attributes=()))
    elif not self and not self.env.su:
        self._determine_fields_to_fetch(fields)
    self._origin.fetch(fields)
    return self._read_format(fnames=fields, load=load)
```

`fetch()` (\~3781) вызывает `_determine_fields_to_fetch(field_names, ignore_when_in_cache=True)`: хранимые поля, которые `search_fetch` уже положил в кэш, **пропускаются**. Повторного `SELECT` нет. Остаётся `_read_format` (\~3715):

```python
data = [(record, {'id': record.id}) for record in self]
use_display_name = (load == '_classic_read')
for name in fnames:
    field = self._fields[name]
    ...
    convert = field.convert_to_read
    for record, vals in data:
        ...
        vals[name] = convert(record[name], record, use_display_name)
```

Цикл «поле → запись» вызывает `record[name]`, то есть `Field.__get__`. Для **нехранимого compute** при промахе кэша работает эта ветка `odoo/orm/fields.py` \~1737:

```python
elif self.compute:
    # non-stored field or new record without origin: compute
    if env.is_protected(self, record):
        ...
    else:
        recs = record if self.recursive else self._to_prefetch(record)
        try:
            self.compute_value(recs)
```

а `_to_prefetch` (\~1589) — это «все записи из `_prefetch_ids`, которых ещё нет в кэше, но не больше `PREFETCH_MAX`»:

```python
ids = expand_ids(record.id, record._prefetch_ids)
field_cache = self._get_cache(record.env)
prefetch_ids = (id_ for id_ in ids if id_ not in field_cache)
return record.browse(itertools.islice(prefetch_ids, PREFETCH_MAX))
```

Отсюда главный вывод урока: **compute-метод вызывается один раз на всю страницу** (80 записей), и сколько будет запросов, зависит только от его тела. `_compute_line_count` из кейса делает `search_count` в цикле — это 80 запросов. Тот же метод через `_read_group` (урок 30) — 1 запрос.

### 3.1. Какие колонки `search_fetch` берёт для нехранимых полей

Напоминание из урока 30, `_determine_fields_to_fetch` \~3866:

```python
if field.store:
    fields_to_fetch.append(field)
else:
    # optimization: fetch field dependencies
    for dotname in self.pool.field_depends[field]:
        dep_field = self._fields[dotname.split('.', 1)[0]]
        ...
            fields_todo.append(dep_field)
```

Для `partner_country_id = related('partner_id.country_id')` в первый `SELECT` попадёт только колонка `partner_id`: берётся первая часть пути, `dotname.split('.', 1)[0]`. Значение `country_id` будет прочитано позже, в `_compute_related`, отдельным запросом к `res_partner` — но одним на всех партнёров страницы. Комментарий в `_compute_related` (\~675) объясняет, почему обход идёт «поле за полем для всех записей, а не запись за записью»: так каждый шаг пути читается одним пакетом.

### 3.2. Ожидаемый «бюджет» запросов для кейса

| Шаг | Что происходит | Запросы (ожидание) |
| --- | --- | --- |
| `search_fetch` | `SELECT id, name, state, partner_id, deadline ...`  • `LEFT JOIN res_partner` для `ORDER BY` | 1 |
| `search_fetch` → `tag_ids` | many2many без колонки: `field.read(fetched)` в `_fetch_query` | 1 |
| `_read_format` → `partner_country_id` | `_compute_related`: `country_id` по всем партнёрам (prefetch тянет все prefetch-поля `res.partner`) | 1 |
| `_read_format` → `line_count` | `search_count` в цикле | **80** |
| `web_read` many2one → `display_name` | партнёры (часто уже в кэше) и страны (`res.country`) | 0–2 |
| `web_read` → `tag_ids` | `display_name` тегов | 1 |
| `_format_web_search_read_results` | `search_count(domain, limit=count_limit)`, если страница полная | 1 |

Это **ожидание по коду**, а не измерение: запросы на проверку прав (`ir.rule`, ACL) обычно кэшируются через `ormcache`, а при наличии record rules `fetch()` может добавить проверку. Точное число вы получите в практике. Заметьте, что цифра «80» — ровно `limit`. Если число запросов растёт вместе с размером страницы, это N+1.

## 4. Шаг 1 — лог: строка werkzeug и счётчики

Каждый запрос через `Cursor.execute` увеличивает счётчики — `odoo/sql_db.py` \~420–457:

```python
start = real_time()
...
try:
    self._obj.execute(query, params)
...
finally:
    delay = real_time() - start
    if _logger.isEnabledFor(logging.DEBUG):
        _logger.debug("[%.3f ms] query: %s", 1000 * delay, self._format(query, params))

# simple query count is always computed
self.sql_log_count += 1
sql_counter += 1

if hasattr(current_thread, 'query_count'):
    current_thread.query_count += 1
if hasattr(current_thread, 'query_time'):
    current_thread.query_time += delay
```

- `--log-sql` (уровень DEBUG для `odoo.sql_db`) печатает каждый запрос с временем: `[0.412 ms] query: SELECT ...`.
- `cr.sql_log_count` — счётчик на курсоре. Он считается всегда, даже без отладочного лога, и его использует `assertQueryCount`.
- `query_count`/`query_time` — счётчики **потока**. Их обнуляет `Application.__call__` в `odoo/http.py` \~2899 в начале каждого HTTP-запроса (`current_thread.query_count = 0`, `query_time = 0`, `perf_t0 = real_time()`).

Выводит их `PerfFilter` — `odoo/netsvc.py` \~121–143:

```python
def filter(self, record):
    if hasattr(threading.current_thread(), "query_count"):
        query_count = threading.current_thread().query_count
        query_time = threading.current_thread().query_time
        perf_t0 = threading.current_thread().perf_t0
        remaining_time = tools.real_time() - perf_t0 - query_time
        record.perf_info = '%s %s %s' % self.format_perf(query_count, query_time, remaining_time)
        ...
        delattr(threading.current_thread(), "query_count")
```

и фильтр вешается **только на логгер `werkzeug`** (\~300: `logging.getLogger('werkzeug').addFilter(perf_filter)`). Поэтому в конце строки доступа есть три числа:

```text
... "POST /web/dataset/call_kw/x.repair.ticket/web_search_read HTTP/1.1" 200 - 86 0.912 4.870
                                                                                ^^  ^^^^^ ^^^^^
                                                     число SQL-запросов ─────────┘    │     │
                                                     время в PostgreSQL, с ───────────┘     │
                                                     остальное время (Python), с ───────────┘
```

Как читать (пороги подсветки взяты из `ColoredPerfFilter` \~146: запросы — жёлтый > 100, красный > 1000; SQL-время — > 0.1 / > 3 с; остальное — > 1 / > 5 с):

- **Много запросов, маленькое SQL-время** → N+1. Ищем цикл в профайлере (шаг 2).
- **Мало запросов, большое SQL-время** → один тяжёлый запрос. Идём в `EXPLAIN` (шаг 3).
- **Мало запросов, большое «остальное» время** → Python: тяжёлый compute, `_compute_display_name`, форматирование. Нужен профайлер с `traces_async`.

В нашем кейсе ожидаем \~86 запросов, поэтому первая гипотеза — N+1.

## 5. Шаг 2 — профайлер: откуда каждый запрос

Профайлер из урока 27 можно запускать не только из веба (`/web/set_profiling`), но и прямо в `odoo-bin shell`. `odoo/tools/profiler.py` \~508–560:

```python
class Profiler:
    def __init__(self, collectors=None, db=..., profile_session=None,
                 description=None, disable_gc=False, params=None, log=False):
        """
        :param db: database name to use to save results.
            Will try to define database automatically by default.
            Use value ``None`` to not save results in a database.
        ...
        if collectors is None:
            collectors = ['sql', 'traces_async']
```

а сборщик SQL (\~168–195) подключается через `query_hooks` того же `Cursor.execute`:

```python
class SQLCollector(Collector):
    name = 'sql'

    def start(self):
        init_thread = self.profiler.init_thread
        if not hasattr(init_thread, 'query_hooks'):
            init_thread.query_hooks = []
        init_thread.query_hooks.append(self.hook)

    def hook(self, cr, query, params, query_start, query_time):
        entry = {
            'query': str(query),
            'full_query': str(cr._format(query, params)),
            'start': query_start,
            'time': query_time,
        }
        sample = self.progress(entry)
```

`progress()` → `add()` (\~120) кладёт в каждую запись `'stack': self._get_stack_trace(frame)`. Значит, у **каждого** SQL-запроса есть стек вызовов. В speedscope (урок 27) 80 одинаковых `SELECT COUNT(*)` сложатся в одну широкую «башню» с вершиной `_compute_line_count`. Без сохранения в базу (`db=None`) и с `log=True` сводка печатается в лог — этого достаточно для быстрой проверки в shell:

```python
from odoo.tools.profiler import Profiler

T = env['x.repair.ticket']
spec = {'name': {}, 'partner_id': {'fields': {'display_name': {}}},
        'partner_country_id': {'fields': {'display_name': {}}},
        'state': {}, 'deadline': {}, 'line_count': {},
        'tag_ids': {'fields': {'display_name': {}}}}
env.invalidate_all()
with Profiler(db=None, collectors=['sql'], log=True) as p:
    T.web_search_read([('state', '!=', 'done')], spec, limit=80)
print(len(p.collectors[0]._entries))
```

Правило чтения: группируйте одинаковые `query` (без параметров). Если один шаблон повторяется \~`limit` раз — смотрите стек этого шаблона и ищите **первый кадр вашего модуля**. Это и есть место для исправления.

## 6. Шаг 3 — `EXPLAIN`: почему основной запрос медленный

Если запросов мало, но SQL-время большое, берём SQL основного запроса тем же путём, что строит `search_fetch` (урок 28): `_search()` → `Query` → `select()`. `odoo/tools/query.py` \~181:

```python
def select(self, *args: str | SQL) -> SQL:
    sql_args = map(SQL, args) if args else [SQL.identifier(self.table, 'id')]
    return SQL(
        "%s%s%s%s%s%s%s%s",
        SQL("SELECT %s", SQL(", ").join(sql_args)),
        SQL(" FROM %s", self.from_clause),
        SQL(" WHERE %s", self.where_clause) if self._where_clauses else SQL(),
        ...
        SQL(" ORDER BY %s", self._order) if self._order else SQL(),
        SQL(" LIMIT %s", self.limit) if self.limit else SQL(),
        ...
    )
```

```python
from odoo.tools import SQL
q = T._search([('state', '!=', 'done')], limit=80, order=T._order)
env.cr.execute(SQL("EXPLAIN (ANALYZE, BUFFERS) %s", q.select()))
print('\n'.join(r[0] for r in env.cr.fetchall()))
```

### 6.1. Ловушка: `ORDER BY` по many2one

`_order = 'partner_id, id desc'` выглядит безобидно. Но `_order_field_to_sql` — `odoo/orm/models.py` \~5281–5332:

```python
if field.type == 'many2one':
    ...
    comodel = self.env[field.comodel_name]
    if property_name == 'id':
        coorder = 'id'
        sql_field = self._field_to_sql(alias, fname, query)
    else:
        coorder = comodel._order
        sql_field = self._field_to_sql(alias, field_name, query)

    if coorder == 'id':
        query._order_groupby.append(sql_field)
        return SQL("%s %s %s", sql_field, direction, nulls)

    # instead of ordering by the field's raw value, use the comodel's
    # order on many2one values
    ...
    # LEFT JOIN the comodel table, in order to include NULL values, too
    _comodel, coalias = field.join(self, alias, query)

    # delegate the order to the comodel
    reverse = direction.code == 'DESC'
    term = comodel._order_to_sql(coorder, query, alias=coalias, reverse=reverse)
```

1. Сортировка по many2one — это сортировка **по `_order` чужой модели**. У `res.partner` в 19.0 `_order = "complete_name ASC, id DESC"` (`res_partner.py` \~188).
2. `field.join(...)` добавляет `LEFT JOIN res_partner`. PostgreSQL должен соединить **все** подходящие тикеты с партнёрами и отсортировать их по `complete_name`, и только потом взять первые 80. Индекс по `x_repair_ticket.partner_id` для `ORDER BY` здесь бесполезен: сортируем по колонке другой таблицы.
3. Особый случай `partner_id.id` (в `order` можно писать `'partner_id.id'`) даёт сортировку по сырому значению колонки, без `JOIN`.

В `EXPLAIN` это видно как `Sort` (часто `external merge Disk: ...`) над `Hash Join`/`Hash Left Join` с `Seq Scan` по обеим таблицам — при `LIMIT 80` вверху плана.

### 6.2. Нехранимые поля в `ORDER BY`

`Field.to_sql` (`odoo/orm/fields.py` \~1215) для нехранимого поля бросает `ValueError("Cannot convert ... because it is not stored")`. Исключение — нехранимый **related через many2one, вычисляемый под sudo** (у related `compute_sudo` по умолчанию `True`, \~456): `_field_to_sql` уходит в `_traverse_related_sql` (\~2895) и строит `JOIN` по пути. Значит, `order='partner_country_id'` в 19.0 работает, но это снова `JOIN` + сортировка по чужой таблице.

## 7. Шаг 4 — исправления

| Симптом | Что видно | Исправление |
| --- | --- | --- |
| N+1 в нехранимом compute | \~`limit` одинаковых запросов, стек ведёт в `_compute_*` | `_read_group` по всей странице (урок 30) или `store=True`  • корректный `@api.depends` |
| Колонку нужно фильтровать/сортировать, а она нехранимая | `ValueError ... not stored` или `JOIN` в плане | `store=True` (+ `index=True`); для простого `related='m2o.field'` — хранимый related |
| `ORDER BY` по many2one | `Sort`  • `Hash Join` при `LIMIT` | `_order` по своим колонкам + составной индекс под порядок |
| Фильтр по умолчанию без индекса | `Seq Scan`, `Rows Removed by Filter` большой | `index=` / `models.Index` (частичный) под домен (урок 29) |
| Медленный `length` | второй запрос `SELECT COUNT(*) FROM (...) t` | тот же индекс под `WHERE`; помнить, что `COUNT` идёт без `ORDER BY` |
| Prefetch сломан | \~`limit` запросов `SELECT ... WHERE id IN (одно значение)` | не `browse(id)` по одному, а работа с рекордсетом; `mapped`; `fetch()` заранее |

### 7.1. N+1 → `_read_group`

```python
def _compute_line_count(self):
    counts = dict(self.env['x.repair.line']._read_group(
        [('ticket_id', 'in', self.ids)], ['ticket_id'], ['__count']))
    for ticket in self:
        ticket.line_count = counts.get(ticket, 0)
```

Ключи словаря — **записи** `x.repair.ticket` (урок 30: группы по many2one приходят рекордсетами), поэтому `counts.get(ticket, 0)`. Так как `_to_prefetch` подаёт в compute всю страницу, получается 1 запрос на 80 строк.

### 7.2. Хранимый related: дешевле, чем кажется

Если колонку страны нужно фильтровать и группировать, сделайте её хранимой: `partner_country_id = fields.Many2one(related='partner_id.country_id', store=True, index=True)`. При установке модуля для простого пути «many2one.поле» ORM не пересчитывает записи по одной, а заполняет колонку одним `UPDATE` — `odoo/orm/fields.py` \~1108–1126 и \~1188:

```python
# optimization for computing simple related fields like 'foo_id.bar'
if (
    not column
    and self.related and self.related.count('.') == 1
    and self.related_field.store and not self.related_field.compute
    ...
):
    ...
        model.pool.post_init(self.update_db_related, model)

def update_db_related(self, model):
    """ Compute a stored related field directly in SQL. """
    ...
    model.env.cr.execute(SQL(
        """ UPDATE %(model_table)s AS x
            SET %(model_field)s = y.%(comodel_field)s
            FROM %(comodel_table)s AS y
            WHERE x.%(join_field)s = y.id """, ...))
```

Условия: путь ровно из двух звеньев, первое — хранимый не-compute many2one, конечное поле — хранимое, не compute и не x2many. Для `partner_id.country_id` всё выполнено. Цена хранения — пересчёт при изменении `country_id` у партнёра (триггеры урока 15).

### 7.3. Сортировка: индекс под `_order`

Готовый образец из ядра — `addons/account/models/account_move_line.py` \~24 и \~505:

```python
_order = "date desc, move_name desc, id"
...
_date_name_id_idx = models.Index("(date desc, move_name desc, id)")
```

Индекс повторяет `_order` колонка в колонку и с теми же направлениями. Тогда PostgreSQL может читать индекс по порядку и остановиться после `LIMIT` строк (`Index Scan` + `Limit` без `Sort`). Для кейса: `_order = 'deadline, id desc'` и `_deadline_id_idx = models.Index("(deadline, id desc)")`. Если фильтр по умолчанию почти всегда `state != 'done'`, можно сделать индекс частичным, `... WHERE state != 'done'`. Но условие должно совпадать с тем SQL, который реально генерирует ORM (комментарий над `_unreconciled_index` там же: *«Match exactly how the ORM converts domains»*). Проверяйте `EXPLAIN` после изменения: использование индекса планировщиком я заранее не гарантирую, оно зависит от статистики и селективности.

### 7.4. Закрепить результат тестом

```python
def test_list_query_count(self):
    T = self.env['x.repair.ticket']
    spec = {...}  # как в разделе 5
    T.web_search_read([], spec, limit=80)    # прогрев ormcache
    self.env.invalidate_all()
    with self.assertQueryCount(8):  # число подберите по факту
        T.web_search_read([], spec, limit=80)
```

`assertQueryCount` (`odoo/tests/common.py` \~604) сравнивает разницу `cr.sql_log_count` до и после — тот же счётчик, что в разделе 4. Главное свойство теста: число **не зависит** от количества записей. Создайте 5 и 80 тикетов — счёт должен совпасть. Конкретное число `8` здесь — заглушка, а не проверенная цифра.

## 8. Краткое резюме механики

- Список = `call_kw` → `web_search_read` (`@api.readonly`, может идти на реплику) = `search_fetch` + `web_read` + (иногда) `search_count`.
- `search_fetch` берёт хранимые колонки из `specification` и первые звенья `depends` нехранимых полей. x2many читаются отдельным запросом на поле.
- `web_read` → `read(load=None)` → `fetch` ничего не перечитывает → `_read_format` → `Field.__get__` → compute **один раз на страницу** (`_to_prefetch`, ≤ `PREFETCH_MAX`).
- many2one `display_name` — пакетом под `sudo()`; тяжёлый `_compute_display_name` целевой модели бьёт по всем спискам.
- `length`: `search_count(domain, limit=count_limit)` без `ORDER BY`, только при полной странице.
- Лог: `query_count query_time remaining_time` в строке werkzeug (`PerfFilter`) → тип проблемы: N+1, тяжёлый SQL или Python.
- Профайлер: у каждого SQL есть стек; повтор \~`limit` раз → N+1, первый кадр вашего модуля → место исправления.
- `EXPLAIN`: `ORDER BY` по many2one = `LEFT JOIN` + `_order` чужой модели; лекарство — `_order` по своим колонкам + `models.Index` в том же порядке.
- Исправление закрепляем `assertQueryCount`, проверяя, что число запросов не растёт с числом записей.

## 9. Практическое задание (локальный Odoo 19, \~60–90 минут)

Одно задание — полный цикл диагностики на своём модуле.

1. **Модуль и данные.** Создайте модели `x.repair.ticket`, `x.repair.line`, `x.repair.tag` из раздела 1 и list view с перечисленными колонками. Через `odoo-bin shell` создайте \~50 000 тикетов (партнёры — случайные из существующих, по 0–5 строк и 0–3 тега), сделайте `env.cr.commit()`.
2. **Лог.** Запустите сервер с `--log-level=info`, откройте список и выпишите три числа из строки `.../web_search_read`. В DevTools (Network) найдите тело запроса: какие ключи в `specification`, какие `limit`/`count_limit`? Есть ли в `specification` колонка, скрытая через `optional="hide"`?
3. **Профайлер.** Выполните код из раздела 5. Сгруппируйте `_entries` по `entry['query']`, найдите шаблон, который повторяется \~80 раз, и первый кадр вашего модуля в его `stack`.
4. **EXPLAIN.** Выполните код из раздела 6 для `_order = 'partner_id, id desc'`. Сохраните план и время. Отдельно получите план для запроса длины: `T._search(dom, limit=...)` и `SELECT COUNT(*) FROM (...) t`.
5. **Исправление.** (а) `_compute_line_count` через `_read_group`; (б) `partner_country_id` с `store=True, index=True` — посмотрите в `--log-sql` при обновлении модуля, был ли один `UPDATE ... FROM res_partner`; (в) `_order = 'deadline, id desc'` + `models.Index("(deadline, id desc)")`. После каждого шага повторите шаги 2 и 4 и запишите числа «до/после».
6. **Тест.** Напишите тест из 7.4 и проверьте, что для 5 и для 80 записей число запросов одинаковое.

## 10. Экспертные вопросы

1. В list view добавили колонку нехранимого compute `last_message_date`, который в цикле делает `self.env['mail.message'].search([...], limit=1, order='date desc')`. Сколько запросов это добавит при `limit=80` и почему не 1, хотя `compute_value` получает всю страницу сразу (`_to_prefetch`)? Перепишите так, чтобы был ровно 1 запрос, и объясните, почему `_read_group` с агрегатом `'date:max'` здесь подходит.
2. Сервер показывает в строке werkzeug `12 4.731 0.080`. Какой тип проблемы это означает и с какого инструмента вы начнёте? А при `640 0.410 0.950`? Объясните по `PerfFilter`, что именно означают три числа, когда обнуляются `query_count`/`query_time` и почему `remaining_time` — это не «время Python в compute», а всё, кроме SQL.
3. `_order = 'partner_id, id desc'`, в таблице 2 млн строк, есть `index=True` на `partner_id`. Почему `EXPLAIN` всё равно показывает `Sort` по всей выборке при `LIMIT 80`? Что изменится при `order='partner_id.id, id desc'` и почему такая сортировка может не устроить пользователей? Опирайтесь на `_order_field_to_sql`.
4. В `web_read` `display_name` many2one считается через `co_records.sudo()`. Приведите сценарий, где из-за этого «медленный список» на самом деле — медленный `_compute_display_name` **другой** модели. Как вы это докажете профайлером и что можно сделать, не переопределяя `web_read`?
5. Пейджер показывает `1-80 / 312000`, и основной запрос быстрый (`Index Scan` + `Limit`), а весь RPC — 3 секунды. Где по коду `_format_web_search_read_results` и `Query.__len__` может быть второй тяжёлый запрос, при каком условии он вообще не выполняется и почему индекс, построенный «под `_order`», ему не помогает?
