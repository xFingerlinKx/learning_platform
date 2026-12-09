---
title: Профайлер — Profiler, коллекторы, ir.profile и speedscope
slug: profiler-and-speedscope
direction: odoo-technical
module: performance
order: 20
level: advanced
kind: lesson
est_minutes: 20
summary: 'Как устроен профайлер Odoo: Collector, SQLCollector, PeriodicCollector, SyncCollector и QwebCollector, запись в ir.profile, включение через HTTP и speedscope.'
outcomes:
- Как устроены Collector и реестр коллекторов
- Что делают SQLCollector, PeriodicCollector, SyncCollector и QwebCollector
- Как Profiler запускается, останавливается и пишет в ir.profile
- Как включить профилирование в HTTP-сессии и открыть результат в speedscope
prerequisites: []
tags:
- performance
- profiler
- ir-profile
- speedscope
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/tools/profiler.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/profiler.py
- title: odoo/addons/base/models/ir_profile.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_profile.py
- title: odoo/http.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/http.py
- title: odoo/sql_db.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/sql_db.py
- title: odoo/tools/speedscope.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/speedscope.py
- title: odoo/addons/base/models/ir_qweb.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_qweb.py
- title: addons/web/controllers/profiling.py
  url: https://github.com/odoo/odoo/blob/19.0/addons/web/controllers/profiling.py
- title: odoo/tests/common.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tests/common.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Второй урок модуля 5 «Производительность и PostgreSQL». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/tools/profiler.py`, `odoo/addons/base/models/ir_profile.py`, `odoo/addons/base/security/ir.model.access.csv`, `odoo/http.py`, `odoo/sql_db.py`, `odoo/tools/speedscope.py`, `odoo/addons/base/models/ir_qweb.py`, `addons/web/controllers/profiling.py`, `odoo/tests/common.py`. Номера строк даны по состоянию ветки на момент подготовки урока (HEAD `086d20de`), поэтому они приблизительные (`~`).
:::

::: tip
В уроке 26 мы получили три числа из строки werkzeug и `sql_log_count`. Они отвечают на вопрос «**сколько**». Профайлер отвечает на вопрос «**откуда**»: из какого стека пришёл каждый запрос и в какой строке Python теряется время.
:::

## 1. Тема и зачем она нужна

Типичная ситуация в проекте: строка werkzeug показывает `"POST /web/dataset/call_kw/sale.order/web_read" 200 - 1840 0.720 4.900`. Понятно, что запросов слишком много и Python тоже медленный. Непонятно другое: **какой** compute, override или record rule их порождает. Включать `--log-sql` на проде нельзя, а на копии базы 1840 строк лога без стеков почти ничего не скажут.

Встроенный профайлер Odoo (`odoo/tools/profiler.py`) решает это так:

- для **каждого SQL-запроса** сохраняет полный Python-стек, текст запроса с параметрами и время;
- **каждую миллисекунду** снимает стек рабочего потока (сэмплирующий профайлер), чтобы было видно, где тратится время Python;
- результат пишет в модель `ir.profile` и показывает в **speedscope** как flame graph;
- включается **для одной сессии пользователя**, а не для всего сервера, и только пока не истёк срок `base.profiling_enabled_until`.

Это главный инструмент для ответа на вопрос «почему эта кнопка медленная на проде», и его стоит знать изнутри: у него есть артефакты, которые без чтения кода легко принять за реальные проблемы.

## 2. Каркас: `Collector` и реестр коллекторов

`odoo/tools/profiler.py` (\~83–107):

```python
class Collector:
    name = None                 # symbolic name of the collector
    _store = name
    _registry = {}              # map collector names to their class

    @classmethod
    def __init_subclass__(cls):
        if cls.name:
            cls._registry[cls.name] = cls
            cls._registry[cls.__name__] = cls

    @classmethod
    def make(cls, name, *args, **kwargs):
        """ Instantiate a collector corresponding to the given name. """
        return cls._registry[name](*args, **kwargs)
```

Построчно:

- `name` — короткое имя коллектора. Оно же потом станет **именем колонки** в `ir_profile` (см. раздел 6): `sql`, `traces_async`, `traces_sync`, `qweb`.
- `_store = name` вычисляется **один раз** при создании базового класса, когда `name` ещё `None`. Значит, у подклассов `_store` остаётся `None`, если они его не переопределяют. Это важно в `Profiler.end()`: туда попадают только коллекторы с `_store == "others"`, а у четырёх штатных коллекторов `_store` не переопределён (проверил по файлу).
- `__init_subclass__` — автоматическая регистрация: любой подкласс с `name` попадает в `_registry` и под коротким именем, и под именем класса. Поэтому `collectors=['sql', 'PeriodicCollector']` — оба варианта валидны.
- `make` — фабрика по имени. Именно так строки из URL `?collectors=sql,traces_async` превращаются в объекты.

Базовые методы `add` и `progress` (\~120–142):

```python
    def add(self, entry=None, frame=None):
        """ Add an entry (dict) to this collector. """
        sample = {
            'stack': self._get_stack_trace(frame),
            'exec_context': getattr(self.profiler.init_thread, 'exec_context', ()),
            'start': real_time(),
            **(entry or {}),
        }
        self._entries.append(sample)
        return sample

    def progress(self, entry=None, frame=None):
        """ Checks if the limits were met and add to the entries"""
        exceeded_entry_count = bool(self.profiler.entry_count_limit) \
                                and self.profiler.counter >= self.profiler.entry_count_limit
        exceeded_time_limit = bool(self.profiler.time_limit) \
                              and self.profiler.time_limit < real_time() - self.profiler.start_time
        if exceeded_entry_count \
            or exceeded_time_limit:
            self.profiler.end()

        self.profiler.counter += 1
        return self.add(entry=entry, frame=frame)
```

- Каждая запись (entry) — это словарь: стек от **init\_frame** (точки, где профайлер был запущен) до текущего кадра, «контекст выполнения» и время начала. Ключи из `entry` перекрывают значения по умолчанию: например, `SQLCollector` передаёт свой `start`.
- `real_time` — это `time.time`, сохранённый при импорте модуля (\~23–26), чтобы `freezegun` в тестах не ломал замеры.
- `progress` — это `add` с проверкой лимитов `entry_count_limit` и `time_limit` из `params`. При превышении вызывается `profiler.end()`, то есть профайлер **сам останавливается и сохраняет** результат. Это защита от гигантских профилей на долгих операциях. Что именно происходит с записью, которая пришла в момент превышения, я на живом сервере не проверял, поэтому подробности здесь не утверждаю.

## 3. `SQLCollector`: стек для каждого запроса

`odoo/tools/profiler.py` (\~168–195):

```python
class SQLCollector(Collector):
    name = 'sql'

    def start(self):
        init_thread = self.profiler.init_thread
        if not hasattr(init_thread, 'query_hooks'):
            init_thread.query_hooks = []
        init_thread.query_hooks.append(self.hook)

    def stop(self):
        self.profiler.init_thread.query_hooks.remove(self.hook)

    def hook(self, cr, query, params, query_start, query_time):
        entry = {
            'query': str(query),
            'full_query': str(cr._format(query, params)),
            'start': query_start,
            'time': query_time,
        }
        sample = self.progress(entry)

        def update_sample(delay):
            sample['time'] = delay

        return update_sample
```

А вот вторая половина этого механизма, которую мы видели в уроке 26: `Cursor.execute` в `odoo/sql_db.py` (\~431–461):

```python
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
            ...
        # simple query count is always computed
        self.sql_log_count += 1
        ...
        # optional hooks for performance and tracing analysis
        for update_query_endtime_function in update_query_endtime_functions:
            update_query_endtime_function(delay)
```

Что здесь происходит:

1. Хуки привязаны к **потоку** (`threading.current_thread()`), а не к курсору. Поэтому профайлер видит запросы **любого** курсора в этом потоке, в том числе `registry.cursor()`, открытого внутри запроса. `assertQueryCount` из урока 26 считает только один курсор, здесь картина полнее.
2. Хук вызывается **до** выполнения запроса. Стек снимается в этот момент (`progress` → `add` → `_get_stack_trace`), а время пока заглушка: `10` секунд.
3. `cr._format(query, params)` — это `mogrify`, то есть запрос с подставленными параметрами. Это значит, что **в `ir.profile` попадают реальные данные**: e-mail, телефоны, суммы. Профиль с прода — это персональные данные, с ним нужно обращаться соответственно.
4. Хук возвращает замыкание `update_sample`. После успешного запроса `Cursor.execute` передаёт туда настоящий `delay`.
5. Если запрос **упал**, `raise` в `except` выходит из функции раньше цикла `update_query_endtime_functions`. Запись в профиле останется с `time = 10`. В speedscope это выглядит как «запрос на 10 секунд», хотя на деле это ошибка (например, `IntegrityError` внутри savepoint). Это артефакт, а не медленный SQL.

## 4. `PeriodicCollector` (`traces_async`): сэмплирование стека

Базовый класс `_BasePeriodicCollector` (\~205–244):

```python
    _min_interval = 0.001  # minimum interval allowed
    _max_interval = 5    # maximum interval allowed
    _default_interval = 0.001
    ...
    def start(self):
        interval = self.profiler.params.get(f'{self.name}_interval')
        if interval:
            self.frame_interval = min(max(float(interval), self._min_interval), self._max_interval)
        init_thread = self.profiler.init_thread
        if not hasattr(init_thread, 'profile_hooks'):
            init_thread.profile_hooks = []
        init_thread.profile_hooks.append(self.progress)
        self.__thread.start()

    def run(self):
        self.active = True
        self.last_time = real_time()
        while self.active:  # maybe add a check on parent_thread state?
            self.progress()
            self._stop_event.wait(self.frame_interval)
```

- Коллектор запускает **отдельный поток**. Тот раз в `frame_interval` секунд (по умолчанию 1 мс) снимает стек **рабочего** потока через `sys._current_frames()[thread.ident]` (функция `get_current_frame`, \~38–45).
- Интервал можно задать параметром `traces_async_interval`, он ограничен диапазоном 0.001–5 с.
- `profile_hooks` нужны для `force_hook()` (\~71–80): код может вручную «снять кадр» перед долгим вызовом.

`PeriodicCollector.add` (\~258–281):

```python
    def add(self, entry=None, frame=None):
        if self.last_frame:
            duration = real_time() - self._last_time
            if duration > self.frame_interval * 10 and self.last_frame:
                # The profiler has unexpectedly slept for more than 10 frame intervals. ...
                self._entries[-1]['stack'].append(('profiling', 0, '⚠ Profiler freezed for %s s' % duration, ''))
            self.last_frame = None  # skip duplicate detection for the next frame.
        self._last_time = real_time()

        frame = frame or get_current_frame(self.profiler.init_thread)
        if frame == self.last_frame:
            return
        self.last_frame = frame
        if self._memory_profile:
            entry = {'memory': self._process.memory_info().rss, **(entry or {})}
        super().add(entry=entry, frame=frame)
```

- **GIL.** Поток-сэмплер — обычный Python-поток. Если рабочий поток надолго ушёл в C-код, который не отпускает GIL (тяжёлая сериализация, `lxml`, долгий regex), сэмплер просто не получит управление. Тогда к последней записи дописывается фиктивный кадр `⚠ Profiler freezed for N s`. В speedscope его видно как отдельный блок, и это сигнал: «время ушло в нативный вызов, который случился **после** этого кадра».
- **Дедупликация.** Если объект кадра тот же, что и в прошлый раз, запись не добавляется. Speedscope просто растягивает предыдущий интервал до следующей записи.
- **Память.** При `params['memory_profile']` к каждой записи добавляется RSS процесса (`psutil`). Отсюда же `ir.profile._has_memory_traces` и вкладка Memory в speedscope.
- Не забываем про накладные расходы: сэмплер, который каждую миллисекунду снимает полный стек, сам замедляет запрос. Абсолютные тайминги в профиле **выше**, чем без профайлера, поэтому смотреть нужно на пропорции.

## 5. `SyncCollector` и `QwebCollector`

`SyncCollector` (`traces_sync`, \~283–333):

```python
    def start(self):
        if sys.gettrace() is not None:
            _logger.error("Cannot start SyncCollector, settrace already set: %s", sys.gettrace())
        assert not self._processed, "You cannot start SyncCollector after accessing entries."
        sys.settrace(self.hook)  # todo test setprofile, but maybe not multithread safe

    def hook(self, _frame, event, _arg=None):
        if event == 'line':
            return
        entry = {'event': event, 'frame': _format_frame(_frame)}
        if event == 'call' and _frame.f_back:
            entry['parent_frame'] = _format_frame(_frame.f_back)
        self.progress(entry, frame=_frame)
        return self.hook
```

- Это **детерминированный** трассировщик: `sys.settrace` ловит каждый `call`/`return`/`exception` текущего потока. Пропускается только `line`.
- `sys.settrace` конфликтует с отладчиком (pdb, debugpy в IDE). Отсюда проверка `gettrace()` и ошибка в логе.
- Стек на каждом событии не снимается (`_get_stack_trace` возвращает `None`), он восстанавливается в `post_process` по парам call/return. В докстринге прямо сказано: `--limit-memory-hard may need to be increased`. Каждый вызов функции — отдельный словарь, поэтому на тяжёлом запросе памяти уходит очень много.
- Когда нужен: когда важна точная последовательность вызовов (порядок compute, сколько раз вызвался метод), а не статистика времени.

`QwebCollector` (`qweb`, \~392–486) работает через `QwebTracker`. Ключевой момент — в `odoo/addons/base/models/ir_qweb.py` (\~715–722):

```python
        # profiling code
        current_thread = threading.current_thread()
        execution_context_enabled = getattr(current_thread, 'profiler_params', {}).get('execution_context_qweb')
        qweb_hooks = getattr(current_thread, 'qweb_hooks', ())
        if execution_context_enabled or qweb_hooks:
            # To have the new compilation cached because the generated code will change.
            # Therefore 'profile' is a key to the cache.
            options['profile'] = True
```

- При активном профилировании QWeb шаблон **компилируется заново**, в отдельную версию с вызовами `enter_directive`/`leave_directive`. `profile` входит в ключ кэша (`_get_template_cache_keys`, \~952–954), поэтому обычная скомпилированная версия не портится.
- Трекер на каждой директиве (`t-foreach`, `t-if`, `t-call`, ...) передаёт хуку **`cr.sql_log_count`** и время. В `post_process` разница между событиями даёт «сколько запросов и миллисекунд ушло на эту директиву». Это тот же счётчик из урока 26, но в разрезе директив шаблона: идеально для медленных отчётов и страниц портала.
- Побочный эффект: первый профилируемый рендер включает время компиляции.

`ExecutionContext` (\~489–505) — контекстный менеджер, который кладёт в `thread.exec_context` пары `(глубина стека, словарь)`. Speedscope (`stack_to_ids`, \~197–221) вставляет этот словарь как **дополнительный кадр** на нужной глубине. Так в flame graph появляются строки вида `template=web.layout` или `t-foreach='lines' t-as='line'`.

## 6. `Profiler`: запуск, остановка, запись в `ir_profile`

Конструктор (\~513–567), главное:

```python
        if db is ...:
            # determine database from current thread
            db = getattr(threading.current_thread(), 'dbname', None)
            if not db:
                raise Exception('Database name cannot be defined automaticaly. ...')
        self.db = db

        # collectors
        if collectors is None:
            collectors = ['sql', 'traces_async']
```

- `db=...` (Ellipsis) означает «определить автоматически по потоку», `db=None` — «никуда не сохранять» (удобно в shell вместе с `log=True` или `profiler.json()`).
- По умолчанию коллекторы `sql` + `traces_async`. Неизвестное имя не роняет запрос: в лог пишется `Could not create collector`, и коллектор пропускается.

`__enter__` (\~570–599) запоминает `init_thread` и `init_frame`. Стеки всех записей обрезаются по этому кадру, поэтому в профиле нет werkzeug/WSGI-обвязки. `end()` (\~604–653):

```python
            for collector in self.collectors:
                collector.stop()
            self.duration = real_time() - self.start_time
            self.cpu_duration = real_cpu_time() - self.start_cpu_time
            ...
            if self.db:
                from odoo.sql_db import db_connect  # only import from odoo if/when needed.
                with db_connect(self.db).cursor() as cr:
                    values = {
                        "name": self.description,
                        "session": self.profile_session,
                        ...
                        "sql_count": sum(len(collector.entries) for collector in self.collectors if collector.name == 'sql')
                    }
                    ...
                    query = SQL(
                        "INSERT INTO ir_profile(%s) VALUES %s RETURNING id",
                        SQL(",").join(map(SQL.identifier, values)),
                        tuple(values.values()),
                    )
                    cr.execute(query)
```

Построчно:

- Коллекторы останавливаются **до** записи, поэтому `INSERT` самого профиля в профиль не попадает.
- `cpu_duration` — это `time.thread_time`, CPU **только этого потока**. Ожидание PostgreSQL сюда не входит. Если `duration` намного больше `cpu_duration`, время ушло на ожидание (SQL, сеть, блокировки), а не на Python.
- Запись идёт **отдельным курсором** `db_connect(...).cursor()`, который коммитится при выходе из `with`. Профиль сохраняется, даже если сам HTTP-запрос упал и откатил свою транзакцию. Это удобно: можно профилировать запросы, которые падают.
- Это **сырой SQL**, а не ORM: ни ACL, ни record rules, ни `create_uid`. Имена колонок берутся из `collector.name`, поэтому новый коллектор без своей колонки в `ir_profile` сломал бы `INSERT`. Для таких случаев и существует `_store = "others"` (JSON в колонке `others`).
- `OperationalError` при записи ловится и логируется, запрос пользователя от этого не падает.

## 7. Включение в HTTP: сессия, `base.profiling_enabled_until`, `/web/set_profiling`

Цепочка включения выглядит так.

**Шаг 1. Администратор разрешает профилирование в базе.** `odoo/addons/base/models/ir_profile.py` (\~166–172 и \~249–251):

```python
    def _enabled_until(self):
        limit = self.env['ir.config_parameter'].sudo().get_param('base.profiling_enabled_until', '')
        return limit if str(fields.Datetime.now()) < limit else None
    ...
    def submit(self):
        self.env['ir.config_parameter'].set_param('base.profiling_enabled_until', self.expiration)
```

Это системный параметр с датой окончания. Мастер `base.enable.profiling.wizard` предлагает 5 минут / 1 час / 1 день / 1 месяц. Сравнение идёт **строками** (`str(now) < limit`), и это работает только потому, что формат `YYYY-MM-DD HH:MM:SS` сортируется лексикографически. Время в UTC, как и всё в `fields.Datetime`.

**Шаг 2. Пользователь включает профилирование для своей сессии.** `addons/web/controllers/profiling.py`:

```python
    @route('/web/set_profiling', type='http', auth='public', sitemap=False)
    def profile(self, profile=None, collectors=None, **params):
        if collectors is not None:
            collectors = collectors.split(',')
        else:
            collectors = ['sql', 'traces_async']
        profile = profile and profile != '0'
        try:
            state = request.env['ir.profile'].set_profiling(profile, collectors=collectors, params=params)
```

То есть `?profile=1` — это параметр именно этого маршрута: `/web/set_profiling?profile=1&collectors=sql,traces_async,qweb&traces_async_interval=0.005`. Все прочие GET-параметры уходят в `params` профайлера. Отдельного глобального обработчика `?profile=1` на произвольных URL в `odoo/http.py` и `ir_http.py` ветки 19.0 я **не нашёл**. В интерфейсе то же самое делается из меню отладки (иконка жука → профилирование). Этот путь я по JS-коду не проверял.

`set_profiling` (\~174–221):

```python
        if profile:
            limit = self._enabled_until()
            _logger.info("User %s started profiling", self.env.user.name)
            if not limit:
                request.session['profile_session'] = None
                if self.env.user._is_system():
                    return { ... 'res_model': 'base.enable.profiling.wizard', ... }
                raise UserError(self.env._('Profiling is not enabled on this database. Please contact an administrator.'))
            if not request.session.get('profile_session'):
                request.session['profile_session'] = make_session(self.env.user.name)
                request.session['profile_expiration'] = limit
```

- Если окно не открыто, администратор получает мастер, а остальные `UserError`.
- Если открыто, в **HTTP-сессию** кладутся `profile_session` (метка вида `2026-12-01 08:30:00 admin`), срок, коллекторы и параметры. Комментарий в коде честно предупреждает: параметры приходят от клиента, то есть пользователь сам выбирает коллекторы, включая тяжёлый `traces_sync`.

**Шаг 3. Каждый HTTP-запрос оборачивается профайлером.** `odoo/http.py`, `Request._get_profiler_context_manager` (\~2090–2121):

```python
        if self.session.get('profile_session') and self.db:
            if self.session['profile_expiration'] < str(datetime.now()):
                self.session['profile_session'] = None
                _logger.warning("Profiling expiration reached, disabling profiling")
            elif 'set_profiling' in self.httprequest.path:
                _logger.debug("Profiling disabled on set_profiling route")
            elif self.httprequest.path.startswith('/websocket'):
                _logger.debug("Profiling disabled for websocket")
            elif odoo.evented:
                _logger.debug("Profiling disabled for evented server")
            else:
                try:
                    return profiler.Profiler(
                        db=self.db,
                        description=self.httprequest.full_path,
                        profile_session=self.session['profile_session'],
                        collectors=self.session['profile_collectors'],
                        params=self.session['profile_params'],
                    )._get_cm_proxy()
```

И в `Application.__call__` (\~2930): `with request._get_profiler_context_manager(): response = request._serve_db()`.

- Профилируется **каждый** запрос этой сессии (кроме перечисленных исключений), и каждый становится отдельной записью `ir.profile` с общим `session`. Описание записи — `full_path` запроса.
- Внимание: здесь `datetime.now()` — локальное время сервера, а `profile_expiration` пришёл из `fields.Datetime.now()` (UTC). На сервере в UTC (обычный случай для Odoo) разницы нет. Если же TZ процесса другой, срок отключения сдвинется. Это вывод по коду, на практике я его не проверял.
- Статика (`get_static_file`) обслуживается до этой ветки и не профилируется.

## 8. `ir.profile` и speedscope

Модель (`ir_profile.py`, \~21–58):

```python
class IrProfile(models.Model):
    _name = 'ir.profile'
    _log_access = False  # avoid useless foreign key on res_user
    _order = 'session desc, id desc'
    _allow_sudo_commands = False
    ...
    sql = fields.Text('Sql', prefetch=False)
    sql_count = fields.Integer('Queries Count')
    traces_async = fields.Text('Traces Async', prefetch=False)
    traces_sync = fields.Text('Traces Sync', prefetch=False)
    others = fields.Text('others', prefetch=False)
    qweb = fields.Text('Qweb', prefetch=False)
    ...
    @api.autovacuum
    def _gc_profile(self):
        # remove profiles older than 30 days
```

- Колонки называются так же, как `Collector.name`: это и есть контракт с сырым `INSERT`.
- Тяжёлые JSON-поля помечены `prefetch=False` (урок про prefetch): список профилей не тянет мегабайты стеков.
- `_log_access = False`: нет `create_uid`/`write_uid`, поэтому, **кто** профилировал, видно только по метке `session`.
- Доступ: в `ir.model.access.csv` модель открыта только `base.group_system`. Обычный пользователь может **создавать** профили (запись идёт сырым SQL), но открыть их в `/web/speedscope/<id>` не сможет.
- Автоочистка через 30 дней (`@api.autovacuum`).

Генерация speedscope (`_generate_speedscope`, \~127–145, и `odoo/tools/speedscope.py`):

- В профиле по умолчанию (`_default_profile_params`) при наличии и `sql`, и `traces_async` строится **Combined**: SQL-записи и сэмплы на одной временной шкале. Если есть только `sql` — **Sql (no gap)**: запросы встык, без пауз между ними.
- `Speedscope.add` (\~25–33) дописывает к стеку каждой SQL-записи «кадр» `sql(<сокращённый запрос>)`. Поэтому в flame graph запрос выглядит как самая глубокая функция под вызвавшим его методом.
- Параметры `constant_time` (каждая запись шириной 1, удобно для «сколько раз», а не «сколько времени») и `aggregate_sql` настраиваются на странице `/web/profile_config/<ids>`.
- Несколько профилей можно открыть вместе только при **одинаковом** `init_stack_trace`, иначе `UserError`.
- Сам speedscope грузится с CDN `cdn.jsdelivr.net` (параметр `speedscope_cdn`). В закрытом контуре без интернета страница не откроется, пока вы не поменяете этот параметр на свой адрес.

## 9. Профайлер в коде и тестах

В `odoo-bin shell` или в коде модуля:

```python
from odoo.tools.profiler import Profiler

with Profiler(db=env.cr.dbname, description='partners mapped'):
    env['res.partner'].search([]).mapped('parent_id.name')
```

После выхода в `ir_profile` появится запись, и её можно открыть в `/web/speedscope/<id>`. Одна деталь: shell работает в транзакции своего курсора, а профиль пишется отдельным курсором и коммитится сразу, так что `env.cr.commit()` для этого не нужен. `Profiler(db=None, log=True)` ничего не сохраняет в базу и печатает `summary()` в лог.

В тестах (`odoo/tests/common.py`, \~783–792):

```python
    def profile(self, description='', **kwargs):
        test_method = getattr(self, '_testMethodName', 'Unknown test method')
        if not hasattr(self, 'profile_session'):
            self.profile_session = profiler.make_session(test_method)
        if 'db' not in kwargs:
            kwargs['db'] = self.env.cr.dbname
        return profiler.Profiler(
            description='%s uid:%s %s %s' % (test_method, self.env.user.id, 'warm' if self.warm else 'cold', description),
            profile_session=self.profile_session,
            **kwargs)
```

`with self.profile(): ...` в `TransactionCase` даёт описание с методом, uid и признаком `warm`/`cold` (тот же `warmup` из урока 26). В `HttpCase.profile` (\~2620–2630) дополнительно патчится `Request._get_profiler_context_manager`, и каждый HTTP-запрос тура становится **под-профайлером** (`sub_profilers`).

## 10. Краткое резюме механики

- `Profiler` — контекстный менеджер. На `__enter__` он фиксирует поток и кадр, запускает коллекторы, на `end()` останавливает их и **сырым SQL отдельным курсором** пишет JSON в `ir_profile`.
- Коллекторы регистрируются по `name`, и `name` = колонка в `ir_profile`. По умолчанию это `sql` + `traces_async`.
- `sql` — хук в `thread.query_hooks`, вызывается из `Cursor.execute` **до** запроса со стеком и заглушкой `time=10`. Настоящее время приходит после успешного запроса, у упавших остаётся 10.
- `traces_async` — отдельный поток, раз в 1 мс снимает стек через `sys._current_frames()`. Под GIL-блокирующим C-кодом появляется `⚠ Profiler freezed`.
- `traces_sync` — `sys.settrace`: точно, но дорого по памяти и несовместимо с отладчиком. `qweb` — перекомпиляция шаблона с трекером директив и дельтами `sql_log_count`.
- Включение: `base.profiling_enabled_until` (окно для базы) → `/web/set_profiling?profile=1&collectors=...` (сессия) → `Request._get_profiler_context_manager` оборачивает каждый запрос сессии.
- `ir.profile`: только `group_system`, `prefetch=False` на JSON, автоочистка 30 дней, просмотр через `/web/profile_config` и `/web/speedscope`.

## 11. Практическое задание (локальный Odoo 19)

1. **Окно профилирования.** Под администратором в режиме отладки откройте `/web/set_profiling?profile=1`. Пока окно не открыто, посмотрите, что вернулось. По коду администратор должен получить JSON с action мастера `base.enable.profiling.wizard` (маршрут `type='http'`, поэтому сам мастер не откроется), а обычный пользователь — ответ 500 с текстом `UserError`. Проверьте оба случая. Установите `base.profiling_enabled_until` через мастер из меню отладки или вручную в системных параметрах, повторите запрос и посмотрите JSON с `session`, `collectors`, `params`.
2. **Профиль списка.** Включите `/web/set_profiling?profile=1&collectors=sql,traces_async`, откройте список контактов, затем выключите `/web/set_profiling?profile=0`. В меню Profiling раздела Technical (`base.menu_ir_profile`, группировка по сессии включена по умолчанию) или `env['ir.profile'].search([])` в shell найдите запись для `web_search_read`. Сравните `sql_count` с первым числом в строке werkzeug для того же запроса (урок 26). Совпадает? Если нет — почему?
3. **Speedscope.** Откройте профиль в режиме Combined и найдите самый глубокий кадр `sql(...)`. Из какого метода ORM он вызван? Переключитесь на `constant_time` и сравните картину.
4. **Артефакт `time=10`.** В shell выполните под профайлером запрос, который заведомо упадёт внутри savepoint:

```python
from odoo.tools.profiler import Profiler
with Profiler(db=env.cr.dbname, description='failing query'):
    try:
        with env.cr.savepoint():
            env.cr.execute("SELECT 1/0")
    except Exception:
        pass
```

Найдите запись в `ir.profile` и посмотрите поле `sql` (JSON): какое `time` у запроса `SELECT 1/0`? Сопоставьте с разделом 3.\
5. **QWeb.** Сделайте профиль с `collectors=sql,qweb` при печати PDF любого отчёта (например, счёта) и найдите директиву `t-foreach` с наибольшим числом запросов.

## 12. Экспертные вопросы

1. В профиле Combined видно, что 40 % времени запроса занимает один блок `⚠ Profiler freezed for 0.8 s` над вызовом в `lxml`. Объясните по коду `PeriodicCollector.add`, откуда он берётся, какому коду на самом деле принадлежит это время и как `force_hook()` помог бы уточнить картину.
2. `sql_count` в `ir.profile` у HTTP-запроса не совпал с первым числом в строке werkzeug для того же запроса. Оба счётчика привязаны к потоку, так откуда разница? Объясните, из-за чего `sql_count` может оказаться **больше** (подсказка: когда вызывается хук и когда увеличивается `query_count`) и из-за чего **меньше** (подсказка: что именно оборачивает `_get_profiler_context_manager`, а с какого момента считает `query_count`; и `entry_count_limit`). Какие запросы не попадут ни туда, ни туда?
3. Почему `Profiler.end()` пишет в `ir_profile` сырым `INSERT` через **новый** курсор `db_connect(...).cursor()`, а не через `env['ir.profile'].create()` в курсоре запроса? Назовите три последствия этого решения: для упавших запросов, для прав доступа и для расширения набора коллекторов.
4. Клиент просит «включить профайлер на проде на день для всех пользователей, чтобы поймать медленную операцию». Какие риски видны по коду: персональные данные в `full_query`, параметры сессии от клиента (`traces_sync`), накладные расходы сэмплера, рост `ir_profile`, `speedscope_cdn`? Как бы вы организовали сбор безопаснее: `entry_count_limit`/`time_limit`, конкретный пользователь, интервал?
5. Вы хотите написать свой коллектор, например считать вызовы `flush_model` по моделям. Как его зарегистрировать, чтобы он работал через `?collectors=...`, где будут храниться его данные (`_store`) и какой класс `Collector` для этого нужен? Почему без `_store = 'others'` и без своей колонки профиль не сохранится?
