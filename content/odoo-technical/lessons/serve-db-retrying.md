---
title: _serve_db и retrying — RO/RW-курсор и повторы при конфликтах сериализации
slug: serve-db-retrying
direction: odoo-technical
module: http
order: 40
level: advanced
kind: lesson
est_minutes: 22
summary: Как _serve_db выбирает read-only или read-write курсор и как retrying повторяет запрос при конфликтах сериализации PostgreSQL.
outcomes:
- Карта вызовов из docstring odoo/http.py
- '_serve_db, часть 1: один RO-курсор на старт'
- '_serve_db, часть 2: RO, потом RW'
- Когда курсор действительно read-only
prerequisites: []
tags:
- http
- transactions
- postgresql
- retrying
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
status: published
updated: 2026-12-20
lang: ru
---

::: note
**Модуль 6 · Урок 35** · \~20 минут чтения · четвёртый урок модуля 6 «HTTP-слой и контроллеры». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/http.py`, `odoo/service/model.py`, `odoo/orm/registry.py`, `odoo/sql_db.py`, `odoo/netsvc.py`, `addons/web/controllers/dataset.py`. Номера строк даны по коммиту `d38891ae` (11.12.2026, 04:56 по Минску). Многоточие `# ...` означает вырезанные строки. Если что-то не проверено в коде, это сказано прямо.
:::

::: tip
Ответов на уроки 1–34 пока нет, поэтому идём дальше по плану. В уроке 34 мы разобрали, что происходит **внутри** `_serve_ir_http`: `_authenticate` → `_pre_dispatch` → `dispatch`. Сегодня поднимаемся на уровень выше: **кто** вызывает `_serve_ir_http`, на каком курсоре и сколько раз. Заодно связка с предыдущими темами: `flush` (урок 11) — `retrying` сам делает flush перед коммитом; модель воркеров (М7) — каждый повтор держит воркер и спит в нём.
:::

## 1. Тема и зачем она нужна

Каждый запрос к маршруту с базой идёт через две функции: `Request._serve_db` в `odoo/http.py` (выбирает курсор: только чтение или чтение/запись) и `retrying` в `odoo/service/model.py` (выполняет контроллер в цикле, пока транзакция не закоммитится без конфликта). Из-за них в реальных проектах бывает такое:

- В логе строки уровня INFO `SERIALIZATION_FAILURE, 4 tries left, try again in 1.3021 sec...`, а у пользователя кнопка «думает» несколько секунд.
- **Внешний API вызван дважды** (два платежа, два SMS), хотя в контроллере вызов один: контроллер выполнили повторно.
- `RuntimeError: Cannot retry request on input file 'file' after serialization failure` при загрузке файла.
- Предупреждение `..., retrying with a read/write cursor` у маршрута с `readonly=True`.
- Пользователь видит «The operation cannot be completed: ...» вместо трейса: это `IntegrityError`, превращённый в `ValidationError`.

## 2. Карта вызовов из docstring `odoo/http.py`

В начале `odoo/http.py` есть схема вызовов. Нас интересует ветка с базой:

```py
# odoo/http.py 35-51
        else:
            Request._serve_db
                env['ir.http']._match
                if not match:
                    model.retrying(Request._serve_ir_http_fallback)
                        env['ir.http']._serve_fallback
                        env['ir.http']._post_dispatch
                else:
                    model.retrying(Request._serve_ir_http)
                        env['ir.http']._authenticate
                        env['ir.http']._pre_dispatch
                        Dispatcher.pre_dispatch
                        Dispatcher.dispatch
                            env['ir.http']._dispatch
                                route_wrapper
                                    endpoint
                        env['ir.http']._post_dispatch
```

- Всё, что мы разбирали в уроках 33–34 (auth, pre\_dispatch, dispatch, ваш контроллер), выполняется **внутри** `retrying`. Значит, при повторе всё это выполняется заново, включая аутентификацию.
- `_match` (поиск маршрута) выполняется **один раз**, до `retrying`.
- Без базы (`_serve_nodb`) никакого `retrying` нет: там нет ни курсора, ни транзакции.

## 3. \_serve\_db, часть 1: один RO-курсор на старт

```py
# odoo/http.py 2343-2372
    def _serve_db(self):
        """ Load the ORM and use it to process the request. """
        # reuse the same cursor for building, checking the registry, for
        # matching the controller endpoint and serving the data
        cr = None
        try:
            # get the registry and cursor (RO)
            try:
                registry = Registry(self.db)
                cr = registry.cursor(readonly=True)
                self.registry = registry.check_signaling(cr)
            except (AttributeError, psycopg2.OperationalError, psycopg2.ProgrammingError) as e:
                raise RegistryError(f"Cannot get registry {self.db}") from e
            threading.current_thread().dbname = self.registry.db_name

            # find the controller endpoint to use
            self.env = odoo.api.Environment(cr, self.session.uid, self.session.context)
            try:
                rule, args = self.registry['ir.http']._match(self.httprequest.path)
            except NotFound as not_found_exc:
                # no controller endpoint matched -> fallback or 404
                serve_func = functools.partial(self._serve_ir_http_fallback, not_found_exc)
                readonly = True
            else:
                # a controller endpoint matched -> dispatch it the request
                self._set_request_dispatcher(rule)
                serve_func = functools.partial(self._serve_ir_http, rule, args)
                readonly = rule.endpoint.routing['readonly']
                if callable(readonly):
                    readonly = readonly(rule.endpoint.func.__self__, rule, args)
```

Построчно:

- `registry.cursor(readonly=True)` — **просьба** о курсоре только для чтения. Получим ли мы его на самом деле, зависит от конфигурации (раздел 5).
- `check_signaling(cr)` — проверка, не поменялся ли реестр или кэши в другом процессе (через последовательности `orm_signaling_*`). Она выполняется **на этом же курсоре**, то есть это первый SQL-запрос транзакции. Это важно для раздела 4.
- `request.env` создаётся из сессии (урок 34), и `_match` ищет маршрут.
- Маршрут не найден → `serve_func` = fallback (вложения, страницы website и т. п.), и он **всегда** `readonly = True`.
- Маршрут найден → `readonly` берётся из `routing`. Он может быть функцией: её вызывают как `readonly(контроллер, rule, args)`. Обратите внимание, в docstring `@route` (`http.py` 795) тип описан как `Callable[[registry, request], bool]`, а реальный вызов передаёт экземпляр контроллера, `rule` и `args`. Верить нужно коду, а не docstring.
- Сам `serve_func` — это `functools.partial`: его можно вызвать ещё раз. На этом построен `retrying`.

## 4. \_serve\_db, часть 2: RO, потом RW

```py
# odoo/http.py 2374-2422
            # keep on using the RO cursor when a readonly route matched,
            # and for serve fallback
            if readonly and cr.readonly:
                threading.current_thread().cursor_mode = 'ro'
                try:
                    return service_model.retrying(serve_func, env=self.env)
                except psycopg2.errors.ReadOnlySqlTransaction as exc:
                    # although the controller is marked read-only, it
                    # attempted a write operation, try again using a
                    # read/write cursor
                    _logger.warning("%s, retrying with a read/write cursor", exc.args[0].rstrip(), exc_info=True)
                    threading.current_thread().cursor_mode = 'ro->rw'
                except Exception as exc:  # noqa: BLE001
                    raise self._update_served_exception(exc)
            else:
                threading.current_thread().cursor_mode = 'rw'

            # we must use a RW cursor when a read/write route matched, or
            # there was a ReadOnlySqlTransaction error
            if cr.readonly:
                cr.close()
                try:
                    cr = self.env.registry.cursor()
                except psycopg2.OperationalError:
                    _logger.warning("Cannot open a read/write cursor", exc_info=True)
                    werkzeug.exceptions.abort(Response(status=HTTPStatus.SERVICE_UNAVAILABLE))
            else:
                # the cursor is already a RW cursor, start a new transaction
                # that will avoid repeatable read serialization errors because
                # check signaling is not done in `retrying` and that function
                # would just succeed the second time
                cr.rollback()
            assert not cr.readonly
            self.env = self.env(cr=cr)
            try:
                return service_model.retrying(serve_func, env=self.env)
            except Exception as exc:  # noqa: BLE001
                raise self._update_served_exception(exc)
        # ...
        finally:
            self.env = None
            if cr is not None:
                cr.close()
```

Построчно:

- RO-путь работает, только если **оба** условия верны: маршрут `readonly` и курсор действительно read-only (`cr.readonly` — это `bool(self._cnx.readonly)`, `sql_db.py` 589-590).
- Контроллер с `readonly=True` всё же попытался писать → PostgreSQL ответил `ReadOnlySqlTransaction`. Запрос **не падает**: пишется WARNING с трейсом, режим помечается `'ro->rw'`, и выполнение идёт дальше вниз, к RW-пути. Пользователь получит ответ, но контроллер выполнится **дважды**.
- Любое другое исключение на RO-пути превращается в HTTP-ответ через `_update_served_exception` → `ir.http._handle_error` → `dispatcher.handle_error` (урок 34).
- RW-путь: если курсор был RO, его закрывают и берут новый RW-курсор с primary. Не удалось открыть → **503 Service Unavailable**.
- Если курсор **уже** RW (типичный случай без реплики), его не закрывают, а делают `cr.rollback()`. Комментарий объясняет зачем: в режиме REPEATABLE READ снимок данных фиксируется на первом запросе транзакции, а первым был `check_signaling`. Если тянуть старую транзакцию дальше, растёт шанс ошибки сериализации. Новая транзакция = свежий снимок.
- `self.env(cr=cr)` — тот же uid и контекст, новый курсор.
- `finally` закрывает курсор в любом случае, а `self.env = None` не даёт пользоваться env после ответа.

## 5. Когда курсор действительно read-only

```py
# odoo/orm/registry.py 278-281
        self._db: Connection = sql_db.db_connect(db_name, readonly=False)
        self._db_readonly: Connection | None = None
        self._db_readonly_failed_time: float | None = None
        if config['db_replica_host'] or config['test_enable'] or 'replica' in config['dev_mode']:  # by default, only use readonly pool if we have a db_replica_host defined.
            self._db_readonly = sql_db.db_connect(db_name, readonly=True)
```

```py
# odoo/orm/registry.py 1215-1236
    def cursor(self, /, readonly: bool = False) -> BaseCursor:
        # ... docstring
        if readonly and self._db_readonly is not None:
            if (
                self._db_readonly_failed_time is None
                or time.monotonic() > self._db_readonly_failed_time + _REPLICA_RETRY_TIME
            ):
                try:
                    cr = self._db_readonly.cursor()
                    self._db_readonly_failed_time = None
                    return cr
                except psycopg2.OperationalError:
                    self._db_readonly_failed_time = time.monotonic()
                    _logger.warning("Failed to open a readonly cursor, falling back to read-write cursor for %dmin %dsec", *divmod(_REPLICA_RETRY_TIME, 60))
            threading.current_thread().cursor_mode = 'ro->rw'
        return self._db.cursor()
```

- Пул только для чтения создаётся лишь при одном из трёх условий: задан `--db_replica_host`, запущены тесты (`test_enable`) или `--dev=replica`.
- **Вывод из кода:** на обычном сервере без реплики `registry.cursor(readonly=True)` возвращает **обычный RW-курсор** primary. Тогда в `_serve_db` условие `readonly and cr.readonly` ложно, и **все** запросы, даже к `readonly=True`-маршрутам, идут RW-путём. Флаг `readonly` начинает работать только с репликой.
- Реплика недоступна → WARNING и откат на primary на `_REPLICA_RETRY_TIME = 20 * 60` секунд (`registry.py` 74), без попыток каждый запрос.
- `--dev=replica` — это эмуляция реплики для разработки. В `config.py` (436) она описана как «simulate a deployment with readonly replica». Параметры соединения для пула берутся из `db_replica_*`, а если их нет — из обычных `db_*` (`sql_db.py` 806-809). То есть это **та же база**, но соединение в режиме только чтения:

```py
# odoo/sql_db.py 373-374  (Cursor.__init__)
        self.connection.set_isolation_level(ISOLATION_LEVEL_REPEATABLE_READ)
        self.connection.set_session(readonly=pool.readonly)
```

- Каждый курсор Odoo работает в **REPEATABLE READ**. Для пула реплики сессия ещё и `readonly=True`, и любая запись даёт ошибку PostgreSQL `ReadOnlySqlTransaction`.
- В 19.0 пустой `db_replica_host=` в конфиге — устаревший способ из 18.0. `config.py` (685-706) выдаёт DeprecationWarning и сам добавляет `replica` в `dev_mode`.  
Как увидеть режим курсора в логе: `PerfFilter` в `odoo/netsvc.py` (129-144) добавляет `cursor_mode` к строке werkzeug, только если задан `db_replica_host` или `--dev=replica`. В цветном логе `ro` зелёный, `rw` жёлтый, `ro->rw` красный (`netsvc.py` 160-167).

## 6. Кто помечает маршрут readonly

- По умолчанию (урок 33, `_check_and_complete_route_definition`, `http.py` 973): `readonly` = `auth == 'none'`. Наследник не может сделать маршрут readonly, если предок RW: будет WARNING и маршрут станет RW (`http.py` 976-983).
- Главный пример функции вместо bool — RPC веб-клиента:

```py
# addons/web/controllers/dataset.py 15-28
    def _call_kw_readonly(self, rule, args):
        params = request.get_json_data()['params']
        try:
            model_class = request.registry[params['model']]
        except KeyError as e:
            raise NotFound() from e
        method_name = params['method']
        for cls in model_class.mro():
            method = getattr(cls, method_name, None)
            if method is not None and hasattr(method, '_readonly'):
                return method._readonly
        return False

    @http.route(['/web/dataset/call_kw', '/web/dataset/call_kw/<path:path>'], type='jsonrpc', auth="user", readonly=_call_kw_readonly)
```

- Флаг `_readonly` ставит декоратор `@api.readonly` (`odoo/orm/decorators.py` 345-354: просто `method._readonly = True`). Так, `web_search_read` из урока 31 может пойти на реплику, а `write` — нет.
- Решение принимается до `_authenticate`: функция читает тело JSON и MRO модели, но ещё не знает пользователя.

## 7. retrying построчно

```py
# odoo/service/model.py 28-30
PG_CONCURRENCY_ERRORS_TO_RETRY = (errorcodes.LOCK_NOT_AVAILABLE, errorcodes.SERIALIZATION_FAILURE, errorcodes.DEADLOCK_DETECTED)
PG_CONCURRENCY_EXCEPTIONS_TO_RETRY = (errors.LockNotAvailable, errors.SerializationFailure, errors.DeadlockDetected)
MAX_TRIES_ON_CONCURRENCY_FAILURE = 5
```

```py
# odoo/service/model.py 184-241 (без docstring)
    try:
        for tryno in range(1, MAX_TRIES_ON_CONCURRENCY_FAILURE + 1):
            tryleft = MAX_TRIES_ON_CONCURRENCY_FAILURE - tryno
            try:
                result = func()
                if not env.cr._closed:
                    env.cr.flush()  # submit the changes to the database
                break
            except (IntegrityError, OperationalError, ConcurrencyError) as exc:
                if env.cr._closed:
                    raise
                env.cr.rollback()
                env.transaction.reset()
                env.registry.reset_changes()
                request = http.request
                if request:
                    request.session = request._get_session_and_dbname()[0]
                    # Rewind files in case of failure
                    for filename, file in request.httprequest.files.items():
                        if hasattr(file, "seekable") and file.seekable():
                            file.seek(0)
                        else:
                            raise RuntimeError(f"Cannot retry request on input file {filename!r} after serialization failure") from exc
                if isinstance(exc, IntegrityError):
                    model = env['base']
                    for rclass in env.registry.values():
                        if exc.diag.table_name == rclass._table:
                            model = env[rclass._name]
                            break
                    message = env._("The operation cannot be completed: %s", model._sql_error_to_message(exc))
                    raise ValidationError(message) from exc

                if isinstance(exc, PG_CONCURRENCY_EXCEPTIONS_TO_RETRY):
                    error = errorcodes.lookup(exc.pgcode)
                elif isinstance(exc, ConcurrencyError):
                    error = repr(exc)
                else:
                    raise
                if not tryleft:
                    _logger.info("%s, maximum number of tries reached!", error)
                    raise

                wait_time = random.uniform(0.0, 2 ** tryno)
                _logger.info("%s, %s tries left, try again in %.04f sec...", error, tryleft, wait_time)
                time.sleep(wait_time)
        else:
            # handled in the "if not tryleft" case
            raise RuntimeError("unreachable")

    except Exception:
        env.transaction.reset()
        env.registry.reset_changes()
        raise

    if not env.cr.closed:
        env.cr.commit()  # effectively commits and execute post-commits
    env.registry.signal_changes()
    return result
```

Построчно:

- **flush внутри try.** ORM копит записи в кэше (урок 11), и `UPDATE` реально уходит в БД только на flush. Поэтому конфликт часто возникает не в вашем коде, а здесь, после того как контроллер уже вернул ответ. Явный `env.cr.flush()` нужен, чтобы ошибку поймал этот `except`, а не `commit()` снаружи цикла.
- Ловятся три типа: `IntegrityError`, `OperationalError` и `ConcurrencyError` из Odoo. Курсор уже закрыт → повторять не на чем, исключение летит дальше.
- Очистка перед повтором: `rollback()` (там же очищаются `postcommit`-колбэки, раздел 8), `transaction.reset()` (очищает кэш и пересоздаёт реестр на всех env, `orm/environments.py` 610-618), `registry.reset_changes()` (отменяет инвалидации реестра и кэшей, которые сделала неудачная попытка).
- **Сессия перечитывается** из хранилища (`_get_session_and_dbname`, урок 32). Всё, что неудачная попытка записала в `request.session`, теряется, и это правильно.
- **Файлы перематываются** на начало. Если поток нельзя перемотать, это `RuntimeError`, а не повтор.
- **IntegrityError не повторяется.** Нарушение `UNIQUE`/`NOT NULL`/`FK`/`CHECK` при повторе даст то же самое, поэтому модель ищется по `exc.diag.table_name`, а `_sql_error_to_message` (`orm/models.py` 3276) берёт текст ограничения из `ir.model.constraint` или из `models.Constraint` (урок 29). Наружу летит `ValidationError`.
- Повторяются только три кода PostgreSQL (`LockNotAvailable`, `SerializationFailure`, `DeadlockDetected`) и `ConcurrencyError`. Остальные `OperationalError` (например, обрыв соединения) пробрасываются сразу.
- Ожидание: `random.uniform(0, 2**tryno)`, то есть до 2, 4, 8 и 16 с после попыток 1–4. Пятая неудача — `maximum number of tries reached!` и `raise`. В худшем случае это до \~30 с сна плюс пять выполнений контроллера.
- `for ... else` с `RuntimeError("unreachable")` — защита: из цикла выходят только через `break` или `raise`.
- Внешний `except Exception` срабатывает на всё, что не повторили (включая `ValidationError` и ошибку 5-й попытки): ещё раз сбрасывает транзакцию и изменения реестра.
- Успех: `commit()` (он сам ещё раз делает flush и запускает `postcommit`), затем `signal_changes()` сообщает другим процессам, что реестр или кэши изменились.
- **ReadOnlySqlTransaction сюда не попадает.** В psycopg2 2.9 это подкласс `InternalError`, а не `OperationalError` (я проверил MRO в установленном psycopg2 2.9.13). Поэтому внутренний `except` его не ловит. Он проходит через внешний `except Exception` и долетает до `_serve_db`, где и переключает RO → RW (раздел 4).  
Что видит клиент `type='http'` (`HttpDispatcher.handle_error`, `http.py` 2585-2615): `ValidationError` — это `UserError` с `http_status = 422`, `LockError` — 409, а `SerializationFailure` после 5 попыток — **500**.

::: warning
**ConcurrencyError** в `odoo/exceptions.py` (128-137) описан как низкоуровневое исключение «с очень немногими сценариями». Его можно бросить самому, чтобы `retrying` повторил запрос. А вот `LockError` от `lock_for_update()` (`orm/models.py` 5583-5608, `SELECT ... FOR UPDATE SKIP LOCKED`) — это `UserError`, и он **не** повторяется. Где именно в ядре 19.0 бросается `ConcurrencyError`, я не искал по всему репозиторию — это не проверено.
:::

## 8. Откуда берётся SerializationFailure и что делать с побочными эффектами

Это поведение PostgreSQL, а не Odoo (по документации PostgreSQL о Repeatable Read). В транзакции REPEATABLE READ `UPDATE`/`DELETE` строки, которую после начала снимка изменила и закоммитила другая транзакция, падает с `could not serialize access due to concurrent update`. Если та транзакция ещё не закоммичена, наш `UPDATE` сначала ждёт её блокировку строки. Типичные случаи в Odoo: два пользователя одновременно подтверждают один заказ, счётчик или `sequence` в одной строке, `write` на общую запись (компания, склад) из многих запросов.  
Главный практический вывод — **контроллер должен быть идемпотентным до коммита**. Всё, что выходит за пределы транзакции БД, при повторе выполнится снова: HTTP-вызов во внешний API, запись файла на диск, глобальная переменная Python, `print`/метрики. Механизм Odoo для этого — `postcommit`:

```py
# odoo/sql_db.py 560-576
    def commit(self) -> None:
        """ Perform an SQL `COMMIT` """
        self.flush()
        self._cnx.commit()
        self.clear()
        self._now = None
        self.prerollback.clear()
        self.postrollback.clear()
        self.postcommit.run()

    def rollback(self) -> None:
        """ Perform an SQL `ROLLBACK` """
        self.clear()
        self.postcommit.clear()
        self.prerollback.run()
        self._cnx.rollback()
        self._now = None
        self.postrollback.run()
```

- `cr.postcommit.add(func)` выполнится **один раз и только после успешного COMMIT**. При rollback перед повтором очередь очищается, и новая попытка заново добавит колбэк.
- Обратная сторона: если колбэк в `postcommit` упадёт, транзакция уже закоммичена, откатывать нечего. Это компромисс «не больше одного раза», а не «ровно один раз».
- `call_kw` (`service/model.py` 89-93) копирует `kwargs` перед `pop('context')`. Комментарий прямо говорит, что изменение аргументов «ломает повтор»: вторая попытка шла без контекста. Правило для своего кода: не мутируйте то, что пришло в `partial`.
- **Мой вывод, не из кода:** `request.env.cr.commit()` внутри контроллера ломает атомарность повтора. Закоммиченная часть останется, а `retrying` выполнит контроллер заново целиком.
- Тот же `retrying` используется и во внешнем RPC: `/jsonrpc` → `service/model.py` `dispatch` → `execute_cr` (141-157) → `retrying(partial(call_kw, ...), env)`. Там сразу RW-курсор, без RO-этапа.
- Связь с воркерами (М7): в prefork-режиме `limit_time_real` (по умолчанию 120 с, `config.py` 492) становится таймаутом воркера (`PreforkServer.__init__`, `server.py` 900). `time.sleep` в `retrying` тратит это время и держит воркер, который не может принять другой запрос.

## 9. Сводка механики

| Ситуация | Что делает код | Итог |
| --- | --- | --- |
| Маршрут `readonly`, реплика есть | `retrying` на RO-курсоре, `cursor_mode='ro'` | читаем с реплики |
| Маршрут `readonly`, но пишет | `ReadOnlySqlTransaction` → WARNING → RW-курсор → `retrying` снова | контроллер выполнен 2 раза, `ro->rw` |
| Реплики нет | `cursor(readonly=True)` = RW primary, `cr.rollback()` | всегда RW-путь |
| Serialization / Deadlock / LockNotAvailable / ConcurrencyError | rollback, reset, перечитать сессию, перемотать файлы, сон `uniform(0, 2**n)` | до 5 попыток, потом 500 |
| IntegrityError | rollback, `ValidationError` с текстом ограничения | без повтора, 422 |
| Прочие ошибки | reset и проброс в `_update_served_exception` | ответ от `handle_error` |

- `_match` выполняется один раз, а `_authenticate` → контроллер → `_post_dispatch` — на каждой попытке.
- Все курсоры работают в REPEATABLE READ; `cr.rollback()` перед RW-путём даёт свежий снимок.
- Побочные эффекты вне БД — только в `cr.postcommit`.

## 10. Практическое задание (локальный Odoo 19)

1. Создайте модуль `x_retry_lab` с моделью `x.retry.counter` (`value = fields.Integer()`) и одной записью.
2. Контроллер `/x/retry/inc`, `type='http'`, `auth='user'`: прочитать запись, сделать `_logger.info("attempt")`, `time.sleep(3)`, записать `value + 1`, добавить `request.env.cr.postcommit.add(lambda: _logger.info("postcommit"))`, вернуть строку с новым значением.
3. Запустите Odoo в обычном (многопоточном) режиме и вызовите маршрут двумя `curl` одновременно с cookie сессии. Найдите в логе `SERIALIZATION_FAILURE, 4 tries left, try again in ...`. Посчитайте строки `attempt` и `postcommit` и проверьте, что итоговое значение выросло ровно на 2.
4. Оставьте `time.sleep`, но перед чтением вызовите `record.lock_for_update()` (внутри `SELECT ... FOR UPDATE SKIP LOCKED`). Повторите опыт с двумя `curl` и объясните разницу: есть ли повторы, ждёт ли второй запрос и какой HTTP-код он получает.
5. Добавьте маршрут `/x/retry/ro` с `readonly=True`, который делает `write`. Вызовите его без реплики, а потом с `--dev=replica`. Сравните строки werkzeug (после трёх чисел производительности появится режим `ro`/`rw`/`ro->rw`) и найдите WARNING `retrying with a read/write cursor`.
6. Добавьте `_value_uniq = models.Constraint('UNIQUE(value)', '...')` и маршрут, который создаёт вторую запись с уже существующим `value`. Проверьте, что повтора нет (одна строка `attempt`), а клиент получает 422 с вашим текстом ограничения.
7. Бонус: бросьте `ConcurrencyError` на первых двух попытках (счётчик в глобальном словаре модуля) и посмотрите, как этот «грязный» глобальный счётчик переживает повторы, а значение в БД — нет.

## 11. Вопросы экспертного уровня

1. На сервере **без реплики** маршрут с `readonly=True` пишет в БД. Что произойдёт и сколько раз выполнится контроллер? Что изменится при `--db_replica_host`? Пройдите по коду: `registry.cursor`, `cr.readonly`, класс исключения и какой `except` его поймает.
2. Зачем в RW-ветке `_serve_db` делается `cr.rollback()`, если курсор уже RW? Свяжите ответ со снимком REPEATABLE READ, `check_signaling` и с тем, почему комментарий говорит, что `retrying` «просто прошёл бы со второго раза».
3. Контроллер создаёт `payment.transaction` и затем синхронно вызывает API банка через `requests`. Изредка клиент получает два списания. Объясните механику по `retrying` и предложите исправление на механизмах Odoo. Какие гарантии даёт `postcommit`, а какие нет?
4. Почему `IntegrityError` превращается в `ValidationError` без повтора, а `SerializationFailure` повторяется? Почему `LockError` от `lock_for_update()` не повторяется? Когда оправдано бросить `ConcurrencyError` самому?
5. Оцените худшее время запроса при постоянных конфликтах (5 попыток, сон, время контроллера) и как это сочетается с `limit_time_real` и числом prefork-воркеров. Что увидит пользователь веб-клиента (`type='jsonrpc'`) после пятой неудачи?

::: tip
Отвечайте своими словами, со ссылками на функции и строки из урока. Следующая тема (М6): `Json2Dispatcher` и `/json/2/{model}/{method}` (`addons/rpc/controllers/json2.py`) — внешний JSON-API 19.0: `auth='bearer'`, `readonly` через `@api.readonly`, отличие от `/jsonrpc` и `/web/dataset/call_kw`.
:::
