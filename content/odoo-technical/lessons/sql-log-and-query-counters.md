---
title: Лог SQL и счётчики запросов — odoo.sql_db, --log-sql и sql_log_count
slug: sql-log-and-query-counters
direction: odoo-technical
module: performance
order: 10
level: advanced
kind: lesson
est_minutes: 20
summary: 'Как Odoo считает и логирует SQL-запросы: --log-sql и --log-level, Cursor.execute, три числа в строке werkzeug, sql_counter и assertQueryCount.'
outcomes:
- Какие флаги командной строки включают лог SQL
- Как Cursor.execute обслуживает все счётчики
- Как читать три числа в строке werkzeug и глобальный sql_counter
- Как assertQueryCount использует тот же счётчик в тестах
prerequisites: []
tags:
- performance
- sql
- logging
- testing
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/sql_db.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/sql_db.py
- title: odoo/netsvc.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/netsvc.py
- title: odoo/tools/config.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/config.py
- title: odoo/http.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/http.py
- title: odoo/service/server.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/service/server.py
- title: odoo/tests/common.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tests/common.py
- title: odoo/tests/test_cursor.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tests/test_cursor.py
- title: odoo/tools/profiler.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/profiler.py
- title: odoo/cli/shell.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/cli/shell.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Первый урок модуля 5 «Производительность и PostgreSQL». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/sql_db.py`, `odoo/netsvc.py`, `odoo/tools/config.py`, `odoo/http.py`, `odoo/service/server.py`, `odoo/tests/common.py`, `odoo/tests/test_cursor.py`, `odoo/tools/profiler.py`, `odoo/cli/shell.py`. Номера строк даны по состоянию ветки на момент подготовки урока (HEAD `c647cc92`), поэтому они приблизительные (`~`).
:::

::: tip
Модуль 4 закрыт. Сегодня открываем модуль 5 с самого базового инструмента производительности: как Odoo **считает и логирует каждый SQL-запрос**. Профайлер, `EXPLAIN` и индексы из следующих уроков опираются на эти же счётчики.
:::

## 1. Тема и зачем она нужна

Почти любая жалоба «Odoo тормозит» в реальном проекте сводится к одному из трёх вариантов:

- **слишком много запросов**: N+1 в цикле, `search` внутри compute, `browse` по одной записи;
- **несколько тяжёлых запросов**: нет индекса, `ilike` по большой таблице, тяжёлый подзапрос из record rule;
- **медленный Python**: запросов мало, но время уходит на обработку в цикле.

Чтобы понять, какой это вариант, профайлер не нужен. Хватает того, что Odoo и так собирает на каждом запросе:

- **строки werkzeug в логе**, где в конце стоят три числа: сколько запросов, сколько секунд в SQL и сколько всё остальное;
- **`--log-sql`**, который выводит каждый запрос с временем выполнения и уже подставленными параметрами;
- **`cr.sql_log_count`**, счётчик запросов курсора: на нём построен `assertQueryCount` в тестах, и его можно читать вручную в `odoo-bin shell`.

Ниже разберём, откуда берутся эти числа, что они считают и, главное, чего **не** считают.

## 2. Флаги командной строки: `--log-sql`, `--log-handler`, `--log-level`

### 2.1. Объявление опций

`odoo/tools/config.py` (\~329–349):

```python
group.add_option('--log-handler', action="append", type='comma', my_default=[':INFO'], metavar="MODULE:LEVEL",
                 help='setup a handler at LEVEL for a given MODULE. ...')
group.add_option('--log-web', action="append_const", dest="log_handler", const=("odoo.http:DEBUG",),
                 help='shortcut for --log-handler=odoo.http:DEBUG')
group.add_option('--log-sql', action="append_const", dest="log_handler", const=("odoo.sql_db:DEBUG",),
                 help='shortcut for --log-handler=odoo.sql_db:DEBUG')
...
levels = [
    'info', 'debug_rpc', 'warn', 'test', 'critical', 'runbot',
    'debug_sql', 'error', 'debug', 'debug_rpc_answer', 'notset'
]
group.add_option('--log-level', dest='log_level', type='choice',
                 choices=levels, my_default='info', ...)
```

- `--log-sql` — это **ровно** `--log-handler=odoo.sql_db:DEBUG`. Опция пишет в тот же `dest="log_handler"`, что и `--log-handler`. Отдельного механизма «SQL-лога» нет: это обычный уровень DEBUG для одного логгера.
- Логгер называется `odoo.sql_db`, потому что в `odoo/sql_db.py` он создаётся как `_logger = logging.getLogger(__name__)` (\~61).
- `--log-level` — устаревший «псевдоуровень» (в коде прямо написано: *For backward-compatibility, map the old log levels…*). Ниже видно, во что он раскрывается.

`append_const` кладёт в список кортежи, а `--log-handler` с `type='comma'` кладёт списки. Поэтому после разбора их сплющивают (\~650–651):

```python
if opt.log_handler:
    self._cli_options['log_handler'] = [handler for comma in opt.log_handler for handler in comma]
```

Затем значения из умолчаний, файла конфига, переменных окружения и CLI склеиваются и проходят через `_deduplicate_loggers` (\~143–154, \~675–680):

```python
return (
    '{}:{}'.format(logger, level)
    for logger, level in dict(it.split(':') for it in loggers).items()
)
```

`dict(...)` оставляет для каждого логгера **последнее** значение. Порядок: defaults → файл → env → CLI. Поэтому `--log-handler=odoo.sql_db:INFO` в командной строке перебьёт `log_handler = odoo.sql_db:DEBUG` из `odoo.conf`.

### 2.2. Во что раскрывается `--log-level`

`odoo/netsvc.py` (\~330–345):

```python
DEFAULT_LOG_CONFIGURATION = [
    'odoo.http.rpc.request:INFO',
    'odoo.http.rpc.response:INFO',
    ':INFO',
]
PSEUDOCONFIG_MAPPER = {
    'debug_rpc_answer': ['odoo:DEBUG', 'odoo.sql_db:INFO', 'odoo.http.rpc:DEBUG'],
    'debug_rpc': ['odoo:DEBUG', 'odoo.sql_db:INFO', 'odoo.http.rpc.request:DEBUG'],
    'debug': ['odoo:DEBUG', 'odoo.sql_db:INFO'],
    'debug_sql': ['odoo.sql_db:DEBUG'],
    ...
}
```

И применение в `init_logger()` (\~315–324):

```python
pseudo_config = PSEUDOCONFIG_MAPPER.get(tools.config['log_level'], [])
logconfig = tools.config['log_handler']
logging_configurations = DEFAULT_LOG_CONFIGURATION + pseudo_config + logconfig
for logconfig_item in logging_configurations:
    loggername, level = logconfig_item.strip().split(':')
    level = getattr(logging, level, logging.INFO)
    logger = logging.getLogger(loggername)
    logger.setLevel(level)
```

Построчно:

1. Сначала умолчания (корневой логгер на INFO), потом псевдоуровень, потом явные `log_handler`. Каждый следующий `setLevel` перезаписывает предыдущий, так что **явный `--log-handler` / `--log-sql` всегда сильнее `--log-level`**.
2. `--log-level=debug` включает DEBUG для всего `odoo`, но **явно опускает `odoo.sql_db` до INFO**. Это частая ловушка: включили debug и удивляетесь, что SQL не видно.
3. `--log-level=debug_sql` меняет только `odoo.sql_db` (на DEBUG), остальное остаётся на INFO. По эффекту это то же самое, что `--log-sql`.
4. `--log-level=debug --log-sql` даёт и общий DEBUG, и SQL: `log_handler` применяется последним.
5. `getattr(logging, level, logging.INFO)`: опечатка в уровне (`odoo.sql_db:DEBGU`) **молча** превращается в INFO.

Ещё один нюанс (\~240–251): если задан `--log-config` (JSON для `logging.config.dictConfig`), `init_logger` применяет его и делает `return` до всего кода выше, если в JSON нет `"keep_odoo_default": true`. В этом случае `--log-sql` и `--log-level` не действуют.

## 3. `Cursor.execute` — сердце всех счётчиков

`odoo/sql_db.py`. Сначала глобальный счётчик модуля (\~82):

```python
sql_counter: int = 0
```

У каждого курсора в `__init__` (\~355–356) есть свой счётчик:

```python
# default log level determined at cursor creation, could be
# overridden later for debugging purposes
self.sql_log_count = 0
```

Сам `execute` (\~420–476, сокращено):

```python
def execute(self, query, params=None, log_exceptions: bool = True) -> None:
    global sql_counter
    if isinstance(query, SQL):
        query, params = query.code, query.params
    ...
    start = real_time()
    update_query_endtime_functions = []
    current_thread = threading.current_thread()
    for hook in getattr(current_thread, 'query_hooks', ()):
        func = hook(self, query, params, start, 10)
        if func and callable(func):
            update_query_endtime_functions.append(func)

    try:
        self._obj.execute(query, params)
    except Exception as e:
        if log_exceptions:
            _logger.error("bad query: %s\nERROR: %s", self._obj.query or query, e)
        raise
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

    # optional hooks for performance and tracing analysis
    for update_query_endtime_function in update_query_endtime_functions:
        update_query_endtime_function(delay)

    # advanced stats
    if _logger.isEnabledFor(logging.DEBUG):
        ...
        query_type, table = categorize_query(query)
        ...
        log_target[table or ''] = (stat_count + 1, stat_time + delay * 1E6)
```

Что здесь происходит:

1. **`real_time()`** — функция из `odoo/tools/misc.py`. В `odoo/netsvc.py` рядом есть комментарий: *ensure we have a non patched time when using freezegun*. То есть время запросов честное даже в тестах с `freeze_time`.
2. **`query_hooks`** — крючки потока. Их ставит профайлер: `SQLCollector.start()` в `odoo/tools/profiler.py` (\~174–178) добавляет `self.hook` в `init_thread.query_hooks`. Пятый аргумент `10` — это заглушка времени: хук возвращает `update_sample`, и после запроса туда передаётся настоящий `delay`. Подробно разберём на следующем уроке.
3. **`self._obj.execute`** — реальный `psycopg2`-курсор. Замер `delay` охватывает только этот вызов. У обычного (не именованного) курсора `psycopg2` весь результат приходит с сервера уже внутри `execute`. Это поведение библиотеки, а не кода Odoo, но именно поэтому время передачи строк тоже попадает в `delay`.
4. **Строка DEBUG** `"[%.3f ms] query: %s"` формируется через `self._format` → `mogrify`. Это **SQL с уже подставленными параметрами**: email, телефоны, суммы. Поэтому `--log-sql` на проде — это и нагрузка на диск, и утечка персональных данных в лог.
5. **Упавший запрос**: исключение пробрасывается из `try`, и до строк со счётчиками выполнение не доходит. `finally` успевает залогировать его на DEBUG, но **в `sql_log_count`, `sql_counter` и `query_count` неудачный запрос не попадает**.
6. Простые счётчики (`sql_log_count`, `sql_counter`) считаются **всегда**, независимо от уровня логов (*simple query count is always computed*).
7. **Счётчики потока** (`query_count`, `query_time`) обновляются, только если у потока уже есть такие атрибуты. Их выставляет HTTP-слой (раздел 4). В cron и `odoo-bin shell` их нет, и там работают только счётчики курсора и глобальный.
8. **Статистика по таблицам** собирается только на DEBUG. `categorize_query` (\~68–79) ищет регуляркой `\binto\s+"?([a-zA-Z_0-9]+)` и, если не нашла, `\bfrom\s+...`. INSERT относится к категории `into`, SELECT/DELETE — к `from`. UPDATE без `FROM` не подходит ни под одну регулярку и в статистику не попадает. Время копится в микросекундах (`delay * 1E6`).

### 3.1. Что попадает в счётчик, а что нет

- **Всё, что идёт через `Cursor.execute`**: ORM, `cr.execute(SQL(...))`, а также `execute_values` (\~478–487), который передаёт в `psycopg2.extras.execute_values` сам Odoo-курсор (`self`, а не `self._obj`). По docstring это сделано, чтобы он *can log all queries like execute*. Каждая «страница» `page_size` — отдельный `execute`.
- **SAVEPOINT** (`Savepoint.__init__`, \~107–111) делает `cr.execute('SAVEPOINT ...')`, `RELEASE` и `ROLLBACK TO` тоже. Значит, `cr.savepoint()` (\~217) добавляет к счётчику 2 запроса (`SAVEPOINT` + `RELEASE`), плюс запросы flush, если по умолчанию `flush=True` и есть отложенные изменения.
- **Не попадает то, что идёт напрямую в `cr._obj`.** Пример из `odoo/tests/test_cursor.py` (\~74):

```python
self._cursor._obj.execute('SET TRANSACTION READ ONLY')  # use _obj to avoid impacting query count and profiler.
```

Сами разработчики Odoo обходят `Cursor.execute`, чтобы не исказить счётчики.

- **Не попадают** `commit()`/`rollback()`: `Cursor.commit` и `Cursor.rollback` (\~560–575) вызывают `self._cnx.commit()` / `self._cnx.rollback()` у соединения psycopg2, а не `execute`. Проверьте это в практике.

### 3.2. Итоговая сводка при закрытии курсора

`Cursor._close` (\~530–537) вызывает `self.print_log()`. Он работает только на DEBUG (\~489–511):

```python
def process(log_type: str):
    ...
    if sqllog:
        _logger.debug("SQL LOG %s:", log_type)
        for table, (stat_count, stat_time) in sorted(sqllog.items(), key=lambda k: k[1]):
            delay = timedelta(microseconds=stat_time)
            _logger.debug("table: %s: %s/%s", table, delay, stat_count)
            total += stat_time
        sqllog.clear()
    total_delay = timedelta(microseconds=total)
    _logger.debug("SUM %s:%s/%d [%d]", log_type, total_delay, self.sql_log_count, sql_counter)

process('from')
process('into')
self.sql_log_count = 0
```

- Под `--log-sql` в конце каждого курсора (обычно в конце HTTP-запроса) вы увидите блоки `SQL LOG from:` / `SQL LOG into:` и строки `table: res_partner: 0:00:00.004213/12`, то есть суммарное время и число запросов по таблице.
- `sorted(..., key=lambda k: k[1])` сортирует по кортежу `(count, time)`, по возрастанию. **Самая «тяжёлая» по числу запросов таблица окажется последней.**
- `SUM ...:<время>/<sql_log_count> [<sql_counter>]`: в квадратных скобках — **глобальный** счётчик процесса с момента старта, а не этого курсора.
- Обнуление `self.sql_log_count = 0` стоит **после** `if not DEBUG: return`, поэтому без DEBUG оно не выполняется. На результат это не влияет: курсор всё равно закрывается.
- При DEBUG курсор ещё и запоминает место создания: `self.__caller = frame_codeinfo(currentframe(), 2)` (\~366–370). Тогда предупреждение `Cursor not closed explicitly` в `__del__` покажет файл и строку (*"Please enable sql debugging to trace the caller."* — подсказка как раз об этом).

## 4. Счётчик на HTTP-запрос: три числа в строке werkzeug

### 4.1. Обнуление в начале запроса

`odoo/http.py`, `Application.__call__` (\~2899–2903):

```python
current_thread = threading.current_thread()
current_thread.query_count = 0
current_thread.query_time = 0
current_thread.perf_t0 = real_time()
current_thread.cursor_mode = None
```

WSGI-вход создаёт на потоке те самые атрибуты, которые проверяет `Cursor.execute`. С этого момента любой курсор в этом потоке (а их за запрос может быть несколько) увеличивает общий `query_count`.

### 4.2. Вывод: `PerfFilter`

`odoo/netsvc.py`, формат строки лога (\~255):

```python
format = '%(asctime)s %(pid)s %(levelname)s %(dbname)s %(name)s: %(message)s %(perf_info)s'
```

Фильтр (\~121–143):

```python
class PerfFilter(logging.Filter):

    def format_perf(self, query_count, query_time, remaining_time):
        return (f"{query_count:d}", f"{query_time:.3f}", f"{remaining_time:.3f}")
    ...
    def filter(self, record):
        if hasattr(threading.current_thread(), "query_count"):
            query_count = threading.current_thread().query_count
            query_time = threading.current_thread().query_time
            perf_t0 = threading.current_thread().perf_t0
            remaining_time = tools.real_time() - perf_t0 - query_time
            record.perf_info = '%s %s %s' % self.format_perf(query_count, query_time, remaining_time)
            if tools.config['db_replica_host'] or 'replica' in tools.config['dev_mode']:
                cursor_mode = threading.current_thread().cursor_mode
                record.perf_info = f'{record.perf_info} {self.format_cursor_mode(cursor_mode)}'
            delattr(threading.current_thread(), "query_count")
        else:
            if tools.config['db_replica_host'] or 'replica' in tools.config['dev_mode']:
                record.perf_info = "- - - -"
            record.perf_info = "- - -"
        return True
```

И подключение (\~300): `logging.getLogger('werkzeug').addFilter(perf_filter)`. Фильтр висит **только на логгере `werkzeug`**.

Строку пишет `CommonRequestHandler.log_request` в `odoo/service/server.py` (\~134–162): `self.log("info", '"%s" %s %s', msg, code, size)`. К `msg` добавляется `#model/method` из `thread_local.rpc_model_method`, если запрос был RPC. В итоге получается примерно такое:

```text
2026-11-30 08:00:01,234 4242 INFO mydb werkzeug: "POST /web/dataset/call_kw/res.partner/web_search_read#res.partner/web_search_read HTTP/1.1" 200 - 37 0.052 0.118
```

Здесь (формат строки — по коду выше, сами числа условные):

- `37` — сколько раз `Cursor.execute` успешно выполнился в этом потоке за запрос;
- `0.052` — суммарное время SQL в секундах;
- `0.118` — всё остальное (Python, сериализация, ожидание блокировок вне SQL): `now - perf_t0 - query_time`.

Детали, которые легко пропустить:

- `delattr(..., "query_count")`: перф-информацию получает **первая** строка werkzeug после запроса, следующие получат `- - -`.
- `ColoredPerfFilter` (\~146–160) используется, когда вывод идёт в TTY или задан `ODOO_PY_COLORS` (\~291). Он красит числа: количество запросов жёлтым при >100 и красным при >1000, SQL-время при >0.1 с и >3 с, остальное время при >1 с и >5 с. Это и есть встроенные «пороги тревоги».
- При репликах (`db_replica_host` или `--dev=replica`) добавляется четвёртое поле `cursor_mode`: `ro`, `rw` или `ro->rw` (красным).
- В ветке `else` строка `"- - - -"` сразу перезаписывается на `"- - -"`, так как не хватает `else`. Похоже на недосмотр, и проявляется он только в режиме реплики.
- Для **других** логгеров (`odoo.models`, `odoo.sql_db`) `%(perf_info)s` подставляется из значения по умолчанию в `LogRecord` (\~180, `self.perf_info = ""`), то есть пусто.

## 5. Глобальный `sql_counter`

Глобальный счётчик процесса нужен в двух местах:

1. `[N]` в строке `SUM` у `print_log` (см. выше).
2. Итог пост-тестов в `odoo/service/server.py`, `preload_registries` (\~1597–1612):

```python
t0_sql = sql_db.sql_counter
...
_logger.info("%d post-tests in %.2fs, %s queries",
            registry._assertion_report.testsRun - tests_before,
            time.time() - t0,
            sql_db.sql_counter - t0_sql)
```

Это та самая строка `N post-tests in X s, Y queries` в конце прогона `--test-enable`. Счётчик **на процесс**: в prefork у каждого воркера свой, общего числа по серверу нет.

## 6. `assertQueryCount`: тот же счётчик в тестах

`odoo/tests/common.py`, `BaseCase.assertQueryCount` (\~604–655, сокращено):

```python
@contextmanager
def assertQueryCount(self, default=0, flush=True, **counters):
    if self.warm:
        # mock random in order to avoid random bus gc
        with patch('random.random', lambda: 1):
            login = self.env.user.login
            expected = counters.get(login, default)
            if flush:
                self.env.flush_all()
                self.env.cr.flush()
            count0 = self.cr.sql_log_count
            yield
            if flush:
                self.env.flush_all()
                self.env.cr.flush()
            count = self.cr.sql_log_count - count0
            if count != expected:
                ...
                if count > expected:
                    msg = "Query count more than expected for user %s: %d > %d in %s at %s:%s"
                    with self.subTest():
                        self.fail(msg % (login, count, expected, funcname, filename, linenum))
                else:
                    logger = logging.getLogger(type(self).__module__)
                    msg = "Query count less than expected for user %s: %d < %d in %s at %s:%s"
                    logger.info(msg, login, count, expected, funcname, filename, linenum)
    else:
        # flush before and after during warmup ...
```

Построчно:

1. **`self.cr.sql_log_count`** — разница счётчика того же курсора до и после блока. Отдельного механизма подсчёта нет.
2. **`flush` до блока** нужен, чтобы отложенные записи из `setUp` не попали в счёт. **`flush` после блока** нужен, чтобы отложенные `UPDATE`/`INSERT` и пересчёт stored compute, созданные внутри блока, **попали** в счёт. Иначе тест «выигрывал» бы, просто откладывая работу.
3. **`patch('random.random', lambda: 1)`**: комментарий объясняет — чтобы случайный GC шины не добавлял запросы.
4. **`**counters` по логину**: `assertQueryCount(admin=3, demo=5)` работает вместе с декоратором `@users('admin', 'demo')` (\~2672), который прогоняет тест под каждым пользователем. Record rules у разных пользователей разные, и запросов тоже разное число.
5. **Асимметрия**: «больше ожидаемого» — это провал (через `subTest`, чтобы тест продолжился), а «меньше» — только INFO-сообщение. Odoo считает уменьшение числа запросов улучшением, а не ошибкой.
6. **`self.warm`**: декоратор `@warmup` (\~2703–2728) сначала прогоняет тест «холодным» внутри savepoint, без проверок, чтобы прогреть ormcache, затем `invalidate_all()` и «тёплый» прогон уже с проверками.
7. **Только `self.cr`**: учитываются запросы этого курсора. В `HttpCase` запросы HTTP-обработчика тоже идут через `TestCursor`, а `TestCursor.execute` (\~76–79 в `odoo/tests/test_cursor.py`) делегирует их в `self._cursor.execute`, то есть в тот же реальный курсор теста. Запросы через **новый** курсор (`registry.cursor()`) в счёт не попадут.

Есть ещё `assertQueries`/`assertQueriesContain` (\~552–601). Они патчат `odoo.sql_db.Cursor.execute` и сравнивают **тексты** запросов. Их, `@warmup`, `@users` и тег `is_query_count` (\~896–904) подробно разберём в уроке про тесты производительности.

## 7. Краткое резюме механики

| Счётчик | Где живёт | Кто увеличивает | Кто читает |
| --- | --- | --- | --- |
| `cr.sql_log_count` | атрибут `Cursor` | `Cursor.execute`, всегда | `assertQueryCount`, `print_log`, `QwebTracker` (профайлер QWeb) |
| `sql_db.sql_counter` | глобальная переменная модуля | `Cursor.execute`, всегда | `print_log` (`[N]`), итог пост-тестов |
| `thread.query_count` / `query_time` | атрибуты потока | `Cursor.execute`, если атрибут есть | `PerfFilter` → строка werkzeug |
| `sql_from_log` / `sql_into_log` | атрибуты `Cursor` | `Cursor.execute`, только на DEBUG | `print_log` при закрытии курсора |

- `--log-sql` = `--log-handler=odoo.sql_db:DEBUG` = по эффекту `--log-level=debug_sql`. А вот `--log-level=debug` SQL **не** показывает.
- Явный `log_handler` применяется после `--log-level` и побеждает. `--log-config` без `keep_odoo_default` отключает оба.
- Упавшие запросы и запросы через `cr._obj` не считаются.
- В строке werkzeug три числа: запросы, секунды SQL, остальные секунды. Цвет показывает пороги 100/1000 запросов.

## 8. Практическое задание (локальный Odoo 19)

1. **Ручной счётчик в shell.** Запустите `odoo-bin shell -d <db>` (`env.cr` там — обычный `Cursor` из `registry.cursor()`, см. `odoo/cli/shell.py` \~138). Выполните:

```python
c0 = env.cr.sql_log_count
partners = env['res.partner'].search([], limit=80)
names = [p.name for p in partners]
c1 = env.cr.sql_log_count
parents = [p.parent_id.name for p in partners]
c2 = env.cr.sql_log_count
with env.cr.savepoint():
    pass
c3 = env.cr.sql_log_count
env.cr.commit()
c4 = env.cr.sql_log_count
print(c1 - c0, c2 - c1, c3 - c2, c4 - c3)
```

Объясните каждое число (prefetch из урока 9–10 и раздел 3.1). Затем повторите первый шаг, вызвав перед ним `env.invalidate_all()`, и сравните.

2. **Ловушка `--log-level`.** Запустите сервер трижды: (а) `--log-level=debug`, (б) `--log-level=debug_sql`, (в) `--log-level=debug --log-sql`. Откройте список контактов. Где видны строки `[x.xxx ms] query:` и блоки `SQL LOG from:`? Сверьте с `PSEUDOCONFIG_MAPPER`.
3. **Три числа werkzeug.** В режиме (б) найдите строку `web_search_read` для `res.partner` и запишите три числа. Добавьте в список представления поле `parent_id` и, если оно уже есть, ещё одно related-поле через `parent_id`. Сравните количество запросов. По `SQL LOG from:` определите, на какую таблицу ушло больше всего запросов.
4. **Тест.** В своём модуле напишите `TransactionCase` с `with self.assertQueryCount(N):` вокруг `partners.mapped('parent_id.name')` для 50 заранее созданных партнёров. Подберите `N` так, чтобы тест прошёл. Потом намеренно сломайте prefetch (`for p in partners: p.browse(p.id).parent_id.name` или `with_prefetch` с одиночными id) и посмотрите на текст ошибки `Query count more than expected ... at <file>:<line>`. Отдельно сделайте `partners[0].write({'comment': 'x'})` внутри блока и сравните счёт при `flush=True` (по умолчанию) и `flush=False`.

## 9. Экспертные вопросы

1. В `odoo.conf` стоит `log_level = debug`, а SQL в логе не видно. Объясните по `init_logger` и `PSEUDOCONFIG_MAPPER` почему и предложите **две** разные правки (CLI и `odoo.conf`), которые включат SQL-лог, не трогая `log_level`. Что произойдёт, если в `odoo.conf` указан `log_config` с JSON без `keep_odoo_default`?
2. Пользователь жалуется на медленную форму. В логе строка `"POST /web/dataset/call_kw/sale.order/web_read ..." 200 - 1840 0.720 4.900`. Какие из трёх гипотез раздела 1 подтверждаются, какие отпадают, и куда вы посмотрите дальше? Как изменится вывод, если в этом потоке за время запроса открывался второй курсор (например, через `registry.cursor()`)?
3. Почему `assertQueryCount` делает `flush` **после** блока? Приведите пример кода, который без этого flush давал бы заниженное число запросов, и объясните, почему «меньше ожидаемого» — это только INFO, а не провал.
4. Код в модуле при ошибке ловит `psycopg2.IntegrityError` в цикле и пробует вставить запись ещё раз. Как такие неудачные запросы отразятся на `sql_log_count`, на `query_count` в строке werkzeug и на `--log-sql`? Чем это опасно при диагностике по одним только числам?
5. Почему включать `--log-sql` на проде на постоянной основе — плохая идея? Назовите минимум три причины по коду (`mogrify`, `print_log`, `frame_codeinfo` в `__init__`, `isEnabledFor`). Как бы вы собрали статистику запросов на проде без этого флага?
