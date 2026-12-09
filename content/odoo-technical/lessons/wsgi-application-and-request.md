---
title: WSGI Application и Request — выбор базы и сессии
slug: wsgi-application-and-request
direction: odoo-technical
module: http
order: 10
level: advanced
kind: lesson
est_minutes: 22
summary: 'Что происходит между сокетом и контроллером: WSGI-приложение root, развилка статика, база или без базы, выбор базы, db_filter, объект Session и хранение сессий.'
outcomes:
- Как Application.__call__ выбирает между статикой, базой и режимом без базы
- Как _get_session_and_dbname, db_filter и db_list выбирают базу
- Как устроены Session, _save_session и ротация сессий
- Где лежат файлы сессий и как они проверяются
prerequisites: []
tags:
- http
- wsgi
- session
- db-filter
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/http.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/http.py
- title: odoo/service/server.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/service/server.py
- title: odoo/service/security.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/service/security.py
- title: odoo/service/db.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/service/db.py
- title: odoo/tools/config.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/config.py
- title: odoo/addons/base/models/ir_http.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_http.py
- title: odoo/addons/base/models/res_users.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/res_users.py
- title: addons/web/controllers/utils.py
  url: https://github.com/odoo/odoo/blob/19.0/addons/web/controllers/utils.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Первый урок модуля 6 «HTTP-слой и контроллеры». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/http.py`, `odoo/service/server.py`, `odoo/service/security.py`, `odoo/service/db.py`, `odoo/tools/config.py`, `odoo/addons/base/models/ir_http.py`, `odoo/addons/base/models/res_users.py` и `addons/web/controllers/utils.py`. Номера строк даны по состоянию ветки на момент подготовки урока (HEAD `bb6a7fe2`), поэтому они приблизительные (`~`). Многоточие `# ...` в коде означает, что я вырезал строки, не относящиеся к теме. Если что-то не проверено в коде, это сказано прямо.
:::

::: tip
Модуль 5 закончился тем, что мы смотрели на строку werkzeug и на `call_kw`. Теперь спускаемся на уровень ниже: что происходит между TCP-сокетом и вашим контроллером, как Odoo решает, **в какую базу** идёт запрос, и как живёт **сессия** — от cookie до файла на диске.
:::

## 1. Тема и зачем она нужна

Почти всё, что разработчик видит как «магию» HTTP-слоя, решается в двух местах `odoo/http.py`: в `Application.__call__` и в `Request._get_session_and_dbname`. Это знание нужно в реальных проектах:

- **Мультибазовый сервер.** Клиент открывает `erp.example.com` и попадает не в ту базу, или видит селектор баз. Почти всегда виноват `--db-filter` без якорей `^...$`.
- **«Меня выкидывает из Odoo».** Ротация сессии, смена `dbfilter`, смена пароля, несколько нод за балансировщиком без общего каталога сессий.
- **Интеграции без cookie.** Заголовок `X-Odoo-Database` делает запрос «stateless», и сессия не сохраняется.
- **Нагрузка на диск.** Каталог `sessions` с сотнями тысяч файлов и автоочистка по `mtime`.

## 2. Кто вызывает Odoo: WSGI-приложение `root`

В самом конце `odoo/http.py` (строка \~2977) создаётся единственный объект приложения:

```python
# odoo/http.py ~2977
root = Application()
```

А `request`, который вы импортируете в контроллерах, — это прокси на вершину стека запросов (строки \~1455–1456):

```python
# odoo/http.py ~1455
_request_stack = werkzeug.local.LocalStack()
request = _request_stack()
```

`LocalStack` хранит данные отдельно для каждого потока или гринлета. Поэтому `from odoo.http import request` в модуле — глобальное имя, но в каждом потоке за ним свой объект.

Сервер получает `root` как WSGI-callable в `odoo/service/server.py`, функция `start()` (\~1622):

```python
# odoo/service/server.py ~1631
    if odoo.evented:
        server = GeventServer(odoo.http.root)
    elif config['workers']:
        # ...
        server = PreforkServer(odoo.http.root)
    else:
        # ...
```

Для HTTP-слоя режим сервера (потоки, prefork, gevent) не важен: каждый процесс или поток просто вызывает `root(environ, start_response)` по PEP 3333. Сами режимы разберём в модуле 7.

## 3. `Application.__call__`: развилка «статика / база / без базы»

```python
# odoo/http.py ~2888
    def __call__(self, environ, start_response):
        current_thread = threading.current_thread()
        current_thread.query_count = 0
        current_thread.query_time = 0
        current_thread.perf_t0 = real_time()
        current_thread.cursor_mode = None
        if hasattr(current_thread, 'dbname'):
            del current_thread.dbname
        if hasattr(current_thread, 'uid'):
            del current_thread.uid
        thread_local.rpc_model_method = ''

        if odoo.tools.config['proxy_mode'] and environ.get("HTTP_X_FORWARDED_HOST"):
            # ...
            ProxyFix(fake_app)(environ, fake_start_response)

        with HTTPRequest(environ) as httprequest:
            request = Request(httprequest)
            _request_stack.push(request)

            try:
                request._post_init()
                current_thread.url = httprequest.url

                if self.get_static_file(httprequest.path):
                    response = request._serve_static()
                elif request.db:
                    try:
                        with request._get_profiler_context_manager():
                            response = request._serve_db()
                    except RegistryError as e:
                        _logger.warning("Database or registry unusable, trying without", exc_info=e.__cause__)
                        request.db = None
                        request.session.logout()
                        # ... (для /odoo, /web, /web/login убирает ?db= и делает reroute)
                        response = request._serve_nodb()
                else:
                    response = request._serve_nodb()
                return response(environ, start_response)

            except Exception as exc:
                # ... логирование по типу исключения
                if not hasattr(exc, 'error_response'):
                    # ...
                    exc.error_response = request.dispatcher.handle_error(exc)
                return exc.error_response(environ, start_response)

            finally:
                _request_stack.pop()
```

Построчно:

1. **Сброс счётчиков потока.** `query_count`, `query_time`, `perf_t0` — те самые три числа строки werkzeug из урока 26. Их обнуляет именно `__call__`, поэтому они считаются на один HTTP-запрос. `dbname`/`uid` удаляются, чтобы лог не показал данные прошлого запроса этого потока.
2. **`proxy_mode`.** ProxyFix переписывает `environ` (хост, схему, IP) **только** если включён `--proxy-mode` **и** пришёл `X-Forwarded-Host`. Это важно для выбора базы: `dbfilter` смотрит на `HTTP_HOST`, и за nginx без `proxy_mode` хост может оказаться не тем, который видит пользователь (это зависит от конфигурации nginx, `proxy_set_header Host`).
3. **`HTTPRequest(environ)`** — обёртка над `werkzeug.wrappers.Request`. В её `__init__` (\~1542) читается cookie: `self._session_id__ = httprequest.cookies.get('session_id')` и ставятся лимиты (`DEFAULT_MAX_CONTENT_LENGTH` = 128 MiB).
4. **`Request(httprequest)`** и `push` в стек: с этого момента работает глобальный `request`.
5. **`_post_init()`** загружает сессию и выбирает базу (раздел 4). Обратите внимание: это происходит **до** проверки на статику, так что файл сессии читается даже для `/web/static/...`.
6. **Статика.** `get_static_file` разбирает путь как `/<module>/static/<resource>` и отдаёт файл с диска без базы и без ORM.
7. **`request.db` есть → `_serve_db()`** внутри контекста профайлера (урок 27). Если реестр не поднимается (`RegistryError`), Odoo **разлогинивает сессию** и пробует обслужить запрос без базы.
8. **Базы нет → `_serve_nodb()`**: маршрутизация только по `nodb_routing_map` — маршруты модулей из `server_wide_modules` (обычно `base`, `web`) с `nodb_only=True`. Сюда попадают селектор баз и менеджер баз.
9. **Ошибки.** Любое исключение превращается в ответ через `dispatcher.handle_error` текущего диспетчера: для `type='http'` это HTML/редирект, для `jsonrpc` — JSON с ошибкой. Диспетчеры — тема следующих уроков.

`_serve_db` коротко (подробно — в отдельном уроке модуля): берётся `Registry(self.db)`, открывается **read-only курсор**, `check_signaling`, создаётся `Environment(cr, self.session.uid, self.session.context)`, маршрут ищется через `ir.http._match`, и только для маршрута без `readonly` курсор меняется на read/write. Главное для этого урока: **`uid` и контекст окружения берутся из сессии**.

## 4. Выбор базы: `_get_session_and_dbname`

```python
# odoo/http.py ~1885
    def _post_init(self):
        self.session, self.db = self._get_session_and_dbname()
        self._post_init = None

    def _get_session_and_dbname(self):
        sid = self.httprequest._session_id__
        if not sid or not root.session_store.is_valid_key(sid):
            session = root.session_store.new()
        else:
            session = root.session_store.get(sid)
            session.sid = sid  # in case the session was not persisted

        for key, val in get_default_session().items():
            session.setdefault(key, val)
        if not session.context.get('lang'):
            session.context['lang'] = self.default_lang()

        dbname = None
        host = self.httprequest.environ['HTTP_HOST']
        header_dbname = self.httprequest.headers.get('X-Odoo-Database')
        if session.db and db_filter([session.db], host=host):
            dbname = session.db
            if header_dbname and header_dbname != dbname:
                e = ("Cannot use both the session_id cookie and the "
                     "x-odoo-database header.")
                raise werkzeug.exceptions.Forbidden(e)
        elif header_dbname:
            session.can_save = False  # stateless
            if db_filter([header_dbname], host=host):
                dbname = header_dbname
        else:
            all_dbs = db_list(force=True, host=host)
            if len(all_dbs) == 1:
                dbname = all_dbs[0]  # monodb

        if session.db != dbname:
            if session.db:
                _logger.warning("Logged into database %r, but dbfilter rejects it; logging session out.", session.db)
                session.logout(keep_db=False)
            session.db = dbname

        session.is_dirty = False
        return session, dbname
```

Разбор:

- **`self._post_init = None`** — защита от повторного вызова: метод заменяется на `None` в экземпляре, и второй вызов упадёт с `TypeError`.
- **Нет cookie или она «битая»** (не проходит регулярку base64url в `is_valid_key`) → `session_store.new()`: новая сессия с новым `sid`. Файл на диске при этом **не создаётся**.
- **Cookie есть** → `session_store.get(sid)`. Комментарий `# in case the session was not persisted` говорит, что сессия, которую так и не сохранили, всё равно получит этот `sid`. Как именно базовый `sessions.FilesystemSessionStore` (вендорный модуль `odoo/tools/_vendor/sessions.py`) обрабатывает отсутствующий файл, в этом уроке я не проверял построчно.
- **Значения по умолчанию** из `get_default_session()` (\~234): `context`, `create_time`, `db`, `debug`, `login`, `uid`, `session_token`, `_trace`. Язык берётся из `Accept-Language` (`default_lang()` → `best_lang` или `en_US`).
- **Приоритет выбора базы** — три ветки строго по порядку:
  1. **База из сессии**, если её пропускает `db_filter` для текущего хоста. Если при этом пришёл `X-Odoo-Database` с **другой** базой → `403 Forbidden`.
  2. **Заголовок `X-Odoo-Database`**. Сессия помечается `can_save = False` («stateless»): она не будет сохранена и cookie не придёт. Если заголовок не прошёл фильтр, `dbname` остаётся `None`, то есть запрос пойдёт в `_serve_nodb`.
  3. **Monodb**: `db_list(force=True)` вернул ровно одну базу — она и выбирается. Если баз 0 или больше одной, базы нет.
- **Сессия «уехала» из-под фильтра.** Если в сессии была база, а выбрано другое (в том числе `None`), пишется warning и выполняется `logout(keep_db=False)`. Так смена `dbfilter` на проде разлогинивает пользователей.
- **`session.is_dirty = False`** в конце: всё, что метод записал в сессию (`db`, язык, умолчания), **не считается изменением**. Поэтому анонимный посетитель, который ничего не поменял, не порождает файл сессии на каждый запрос. Исключение — `logout()` выше: он ставит `should_rotate = True`, и этот флаг сброс `is_dirty` не отменяет.

::: warning
База, выбранная здесь, — это `request.db`. Параметр `?db=` в URL в этом методе **не участвует**. Его обрабатывает хелпер `ensure_db()` из `addons/web/controllers/utils.py` (\~50) в маршрутах веб-клиента: он проверяет `db` через `http.db_filter([db])`, пишет `request.session.db = db` (это меняет сессию, значит, она сохранится) и делает редирект 302 на тот же URL, чтобы следующий запрос уже шёл через `_serve_db`.
:::

## 5. `db_filter` и `db_list`

```python
# odoo/http.py ~388
def db_filter(dbs, host=None):
    if config['dbfilter']:
        # ...
        if host is None:
            host = request.httprequest.environ.get('HTTP_HOST', '')
        host = host.partition(':')[0]
        if host.startswith('www.'):
            host = host[4:]
        domain = host.partition('.')[0]

        dbfilter_re = re.compile(
            config["dbfilter"].replace("%h", re.escape(host))
                              .replace("%d", re.escape(domain)))
        return [db for db in dbs if dbfilter_re.match(db)]

    if config['db_name']:
        # ...
        return sorted(set(config['db_name']).intersection(dbs))

    return list(dbs)
```

- `%h` — хост без порта и без ведущего `www.`; `%d` — первая метка хоста. Для `www.erp.example.com:443` получится `%h = erp.example.com`, `%d = erp`. Оба подставляются через `re.escape`, так что точки в хосте не станут «любым символом».
- **`re.match` привязан только к началу строки**, не к концу. Фильтр `%d` для хоста `erp` пропустит и `erp`, и `erp_test`, и `erp2`. На проде пишите `^%d$`.
- **`dbfilter` важнее `-d`.** Список `-d/--database` (в 19 это список: опция `type='comma'` в `odoo/tools/config.py` \~377) работает как белый список **только если `dbfilter` пуст**.

```python
# odoo/http.py ~371
def db_list(force=False, host=None):
    try:
        dbs = odoo.service.db.list_dbs(force)
    except psycopg2.OperationalError:
        return []
    return db_filter(dbs, host)

# odoo/service/db.py ~446
def list_dbs(force=False):
    if not odoo.tools.config['list_db'] and not force:
        raise odoo.exceptions.AccessDenied()

    if not odoo.tools.config['dbfilter'] and odoo.tools.config['db_name']:
        # ...
        return sorted(odoo.tools.config['db_name'])
    # ... дальше запрос к базе postgres за списком баз
```

- `force=True` в `_get_session_and_dbname` обходит `list_db = False`: выключенный менеджер баз **не** ломает monodb-выбор.
- Если задан `-d` и нет `dbfilter`, Odoo даже не спрашивает PostgreSQL: список баз — это сам `-d`.
- Если PostgreSQL недоступен (`OperationalError`), список пуст → базы нет → `_serve_nodb`.

## 6. Объект сессии: `Session`

```python
# odoo/http.py ~1136
class Session(collections.abc.MutableMapping):
    """ Structure containing data persisted across requests. """
    __slots__ = ('can_save', '_Session__data', 'is_dirty', 'is_new',
                 'should_rotate', 'sid')

    def __init__(self, data, sid, new=False):
        self.can_save = True
        self.__data = {}
        self.update(data)
        self.is_dirty = False
        self.is_new = new
        self.should_rotate = False
        self.sid = sid

    def __setitem__(self, item, value):
        value = json.loads(json.dumps(value))
        if item not in self.__data or self.__data[item] != value:
            self.is_dirty = True
        self.__data[item] = value
```

- `__slots__` — у сессии нет произвольных атрибутов: `request.session.foo = 1` упадёт с `AttributeError`. Данные пишутся как в словарь: `request.session['foo'] = 1`.
- **`json.loads(json.dumps(value))`** — в сессию можно положить только JSON-совместимое; кортеж станет списком, а `datetime` или recordset вызовут `TypeError` прямо в момент присваивания.
- **`is_dirty` ставится только при реальном изменении значения.** Повторная запись того же значения сессию не «пачкает».
- `uid`, `db`, `login`, `context`, `debug`, `session_token` — свойства-обёртки над ключами словаря.
- **Ловушка:** `session.context['lang'] = 'ru_RU'` изменяет вложенный словарь **без** `__setitem__` сессии, поэтому `is_dirty` не станет `True`. Для сохранения нужно переприсвоить ключ или вызвать `session.touch()` (он просто ставит `is_dirty = True`).

`logout` (\~1286):

```python
    def logout(self, keep_db=False):
        db = self.db if keep_db else get_default_session()['db']  # None
        debug = self.debug
        self.clear()
        self.update(get_default_session(), db=db, debug=debug)
        self.context['lang'] = request.default_lang() if request else DEFAULT_LANG
        self.should_rotate = True

        if request and request.env:
            request.env['ir.http']._post_logout()
```

Всё стирается, кроме `debug` и (по желанию) `db`, и ставится `should_rotate = True`: при сохранении будет **жёсткая ротация** — новый `sid`, старый файл удаляется.

## 7. Сохранение и ротация: `_save_session`

Сохранение вызывается из `Dispatcher.post_dispatch` (\~2530), то есть **после** того, как контроллер вернул ответ:

```python
# odoo/http.py ~2530
    def post_dispatch(self, response):
        self.request._save_session()
        self.request._inject_future_response(response)
        root.set_csp(response)
```

```python
# odoo/http.py ~2236
    def _save_session(self, env=None):
        sess = self.session
        if env is None:
            env = self.env

        if not sess.can_save:
            return

        if sess.should_rotate:
            root.session_store.rotate(sess, env)  # it saves
        elif (
            sess.uid
            and time.time() >= sess['create_time'] + SESSION_ROTATION_INTERVAL
            and request.httprequest.path not in SESSION_ROTATION_EXCLUDED_PATHS
            and not request.httprequest.headers.get(SESSION_ROTATION_INTERVAL_HEADER_SKIP)
        ):
            root.session_store.rotate(sess, env, True)
        elif sess.is_dirty:
            root.session_store.save(sess)

        cookie_sid = self.cookies.get('session_id')
        if sess.is_dirty or cookie_sid != sess.sid:
            self.future_response.set_cookie(
                'session_id',
                sess.sid,
                max_age=get_session_max_inactivity(env),
                httponly=True
            )
```

1. `can_save = False` (stateless-запрос с `X-Odoo-Database` или маршрут с `save_session=False` — его учитывает `Dispatcher.pre_dispatch`: `can_save &= routing.get('save_session', True)`) → ничего не пишется, cookie нет.
2. `should_rotate` (после `logout`, а также при входе: его ставит `Session.finalize` (\~1266), который превращает «пред-сессию» в залогиненную после проверки пароля/MFA; вход подробно разберём позже) → **жёсткая ротация**.
3. Пользователь залогинен и сессии больше `SESSION_ROTATION_INTERVAL` (3 часа, \~311) → **мягкая ротация**. Исключения — пути вебсокета (`SESSION_ROTATION_EXCLUDED_PATHS`) и заголовок `X-Odoo-Skip-Session-Rotation-Interval`.
4. Иначе пишем файл, только если сессия «грязная».
5. Cookie ставится, если сессия изменилась или `sid` в cookie не совпадает с текущим. `max_age` = `sessions.max_inactivity_seconds` из `ir.config_parameter` (по умолчанию `SESSION_LIFETIME` = 7 дней), `httponly` — JavaScript cookie не прочитает.

Ротация (\~1036):

```python
# odoo/http.py ~1036
    def rotate(self, session, env, soft=False):
        if soft:
            static = session.sid[:STORED_SESSION_BYTES]
            recent_session = self.get(session.sid)
            if 'next_sid' in recent_session:
                session.sid = recent_session['next_sid']
                return
            next_sid = static + self.generate_key()[STORED_SESSION_BYTES:]
            session['next_sid'] = next_sid
            session['deletion_time'] = time.time() + SESSION_DELETION_TIMER
            self.save(session)
            # Now prepare the new session
            session['gc_previous_sessions'] = True
            session.sid = next_sid
            del session['deletion_time']
            del session['next_sid']
        else:
            self.delete(session)
            session.sid = self.generate_key()
        if session.uid:
            assert env, "saving this session requires an environment"
            session.session_token = security.compute_session_token(session, env)
        session.should_rotate = False
        session['create_time'] = time.time()
        self.save(session)
```

- **Мягкая ротация** сохраняет первые `STORED_SESSION_BYTES` = 42 символа `sid`. Комментарий в коде (\~330) объясняет: эта часть «остаётся статичной» и используется для CSRF-токена и хранится в базе. CSRF-токен действительно строится от `self.session.sid[:STORED_SESSION_BYTES]` (\~2027), поэтому формы, открытые до ротации, продолжают работать.
- **Гонка параллельных запросов.** Старый файл получает `next_sid` и `deletion_time` (+120 с, `SESSION_DELETION_TIMER`). Параллельный запрос со старой cookie находит `next_sid` и просто переходит на уже созданную сессию, а не делает ещё одну.
- Новая сессия помечена `gc_previous_sessions`; `delete_old_sessions` через 120 с удалит файлы с тем же 42-символьным префиксом. Вызывает его `security.check_session` (раздел 8).
- **Жёсткая ротация** удаляет файл и выдаёт полностью новый ключ.
- В обоих случаях для залогиненного пользователя пересчитывается `session_token`, и `create_time` обновляется — отсчёт трёх часов начинается заново.

## 8. Где лежат сессии и как они проверяются

```python
# odoo/http.py ~2845
    @functools.cached_property
    def session_store(self):
        path = odoo.tools.config.session_dir
        # ...
        return FilesystemSessionStore(path, session_class=Session, renew_missing=True)

# odoo/tools/config.py ~1024
    def session_dir(self):
        d = os.path.join(self['data_dir'], 'sessions')
        # ... makedirs(d, 0o700)
```

- Хранилище — **файлы на локальном диске** в `<data_dir>/sessions`. `get_session_filename` раскладывает их по подкаталогам по первым двум символам `sid` (до 64² = 4096 каталогов).
- `generate_key`: `sha512(str(time.time()) + os.urandom(64))` без последнего байта, в urlsafe-base64 → 84 символа. Комментарий в коде объясняет выбор длины энтропией.
- Очистка: `ir.http._gc_sessions` с `@api.autovacuum` (`ir_http.py` \~405) вызывает `vacuum`, который удаляет файлы со `mtime` старше `max_inactivity`. Переменная окружения `ODOO_SKIP_GC_SESSIONS` эту очистку отключает.
- Хранилище одно на процесс (`cached_property` у `root`) и **общее для всех баз** сервера: в сессии записано, к какой базе она относится (`session.db`).

Проверка сессии при каждом запросе в базу — в `ir.http._authenticate_explicit` (\~276):

```python
# odoo/addons/base/models/ir_http.py ~276
            if request.session.uid is not None:
                if not security.check_session(request.session, request.env, request):
                    request.session.logout(keep_db=True)
                    request.env = api.Environment(request.env.cr, None, request.session.context)
            getattr(cls, f'_auth_method_{auth}')()
```

`security.check_session` (`odoo/service/security.py`) сравнивает через `consteq` `session.session_token` с `res.users._compute_session_token(sid)`. В токен входят поля `_get_session_token_fields()` = `{'id', 'login', 'password', 'active'}` и `database.secret` из `ir_config_parameter` (`res_users.py` \~835–862). Отсюда практическое следствие: **смена пароля, логина, архивация пользователя или смена `database.secret` делают недействительными все его сессии** — при следующем запросе `logout(keep_db=True)`, и маршрут с `auth='user'` получит `SessionExpiredException`.

## 9. Коротко: ключевые механики

- Точка входа — `root = Application()`, вызываемый WSGI-сервером любого режима. `request` — прокси на `LocalStack`.
- `__call__`: сброс счётчиков потока → `_post_init` (сессия + база) → статика / `_serve_db` / `_serve_nodb`; при `RegistryError` — logout и попытка без базы.
- Приоритет базы: **сессия (если проходит фильтр) → `X-Odoo-Database` (stateless) → monodb**. Конфликт cookie и заголовка — 403.
- `dbfilter`: `%h`/`%d`, `re.match` без якоря в конце; `dbfilter` важнее `-d`.
- `is_dirty` сбрасывается после выбора базы; файл пишется только при реальных изменениях, в `post_dispatch`.
- Ротация: жёсткая после `logout` (`should_rotate`), мягкая каждые 3 часа с сохранением 42 символов `sid`.
- Хранилище — локальные файлы в `data_dir/sessions`, очистка autovacuum по `mtime`; валидность — `session_token` от полей пользователя и `database.secret`.

## 10. Практика (локальный Odoo 19, \~40 минут)

1. **Две базы.** Создайте `db1` и `db1_test`. Запустите Odoo **без** `--db-filter` и выполните `curl -si http://localhost:8069/web/login | head -20`. Куда редирект, есть ли `Set-Cookie`? Посмотрите, появился ли новый файл в `<data_dir>/sessions/` (`find <data_dir>/sessions -mmin -1`).
2. **`%d` без якорей.** Добавьте в `/etc/hosts` строку `127.0.0.1 db1.local` и запустите с `--db-filter=%d`. Откройте `http://db1.local:8069/web/login` — сколько баз видит фильтр и почему monodb не сработал? Повторите с `--db-filter='^%d$'`.
3. **Stateless.** `curl -si -H 'X-Odoo-Database: db1' http://localhost:8069/web/login` — есть ли `Set-Cookie: session_id`? Затем отправьте cookie сессии от `db1` вместе с `X-Odoo-Database: db1_test` и получите 403. Найдите строку кода, которая его вернула.
4. **Контроллер-наблюдатель.** В тестовом модуле напишите маршрут `/x/session` (`type='http'`, `auth='public'`), который возвращает `request.db`, `request.session.sid[:8]`, `request.session.is_dirty` и `len(request.session.sid)`. Добавьте параметр `?hit=1`, по которому делается `request.session['x_hits'] = request.session.get('x_hits', 0) + 1`. Сравните `Set-Cookie` и `mtime` файла сессии с `hit` и без него. Затем попробуйте `request.session.context['x'] = 1` и убедитесь, что файл **не** обновился.
5. **Мягкая ротация.** Залогиньтесь в браузере, в этом же контроллере (только локально!) по `?age=1` выполните `request.session['create_time'] = time.time() - 4 * 3600`. На **следующем** запросе сравните старую и новую cookie: первые 42 символа должны совпасть. Найдите в каталоге сессий оба файла и в старом — ключи `next_sid` и `deletion_time`.
6. **Инвалидация.** Залогиньтесь в двух браузерах одним пользователем, смените пароль в первом. Что произойдёт во втором при следующем RPC и через какой код (`check_session` → `logout(keep_db=True)` → `_auth_method_user`)?

## 11. Экспертные вопросы

1. Сервер обслуживает базы `erp`, `erp_test` и `shop`, задан `--db-filter=%d`, пользователь открывает `https://www.erp.example.com`. Какие базы пройдут фильтр и что увидит пользователь без cookie? Что изменится при `^%d$`? А если вместо `dbfilter` задан `-d erp,shop` — что вернёт `db_list(force=True)`, будет ли запрос к PostgreSQL за списком баз и выберется ли monodb?
2. Пользователь залогинен в `erp_test`. Админ меняет `dbfilter` на `^%d$` и перезапускает сервер. Пройдите построчно по `_get_session_and_dbname` и `_save_session`: что попадёт в лог, что станет с файлом старой сессии, какой будет `sid` в новой cookie и почему, хотя в конце метода стоит `session.is_dirty = False`?
3. Почему новый анонимный посетитель, открывший `/web/static/...` или публичную страницу, которая ничего не пишет в сессию, не порождает файл сессии на диске? Назовите все условия по коду, при которых файл **будет** создан, и объясните, почему `request.session.context['lang'] = ...` — частая причина бага «язык не запоминается».
4. Зачем мягкая ротация сохраняет первые 42 символа `sid`, а не меняет ключ целиком? Опишите, что сломалось бы при жёсткой ротации каждые 3 часа (минимум два сценария), и какую гонку закрывают `next_sid` и `SESSION_DELETION_TIMER`.
5. Odoo запущен на трёх нодах за балансировщиком без sticky-сессий, у каждой свой локальный `data_dir`. Какие симптомы увидят пользователи и почему, по коду хранилища и `_get_session_and_dbname`? Как это исправить без изменения кода Odoo, и что в таком исправлении нужно учесть про `_gc_sessions`/`vacuum` и производительность файловой системы?
