---
title: 'Bus и WebSocket изнутри: bus.bus, NOTIFY imbus, ImDispatch и gevent'
slug: bus-websocket-internals
direction: odoo-technical
module: processes
order: 30
level: advanced
kind: lesson
est_minutes: 22
summary: 'Шина уведомлений Odoo: bus.bus, NOTIFY imbus, поток ImDispatch, класс Websocket и почему для websocket нужен отдельный gevent-процесс.'
outcomes:
- 'Шаг 1. Запись в шину: _bus_send, _sendone, precommit и postcommit'
- 'Шаг 2. ImDispatch: один поток-слушатель LISTEN imbus на весь процесс'
- 'Шаг 3. Event loop внутри Websocket: PollablePriorityQueue и PollSelector'
- 'Шаг 4. Вычитка bus_bus: acquire_cursor, батчи _poll_batch и загадка _notif_history'
prerequisites: []
tags:
- processes
- bus
- websocket
- gevent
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
**Модуль 7 · Урок 40 (финал теории М7)** · \~20–25 минут чтения · модуль 7 «Процессная модель: воркеры, cron, очереди, bus». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `addons/bus/models/bus.py`, `addons/bus/models/bus_listener_mixin.py`, `addons/bus/models/ir_websocket.py`, `addons/bus/controllers/websocket.py`, `addons/bus/websocket.py`, `odoo/service/server.py`. Номера строк даны по коммиту `362579f7` (18.12.2026, 03:16 по Минску). Если что-то выведено только из чтения кода и не проверено запуском, это сказано прямо.
:::

::: tip
Ответов на уроки 1–39 пока нет, поэтому закрываем теорию модуля 7 по плану. В уроке 38 мы разобрали три сервера (`ThreadedServer`, `PreforkServer`, `GeventServer`), в уроке 39 — как `ir.cron` использует PostgreSQL `SKIP LOCKED` и `NOTIFY cron_trigger`. Сегодня смотрим на второй механизм межпроцессного общения через PostgreSQL — **шину `bus.bus` и WebSocket** — и закрываем вопрос, зачем в prefork-деплое обязательно нужен отдельный процесс `GeventServer` на `--gevent-port` (8072).
:::

## Зачем это знать в реальных проектах

В Odoo почти любой real-time — Discuss/чат, всплывающие уведомления (`simple_notification`), статусы присутствия, POS-дисплеи, Livechat, обновление счётчиков и кастомные OWL-виджеты — построен поверх `bus.bus` и `/websocket`. Пока всё работает локально в `ThreadedServer`, шина кажется «магией». В продакшене же без понимания внутренностей регулярно вылезают пять типовых проблем:

1. **После деплоя с `--workers > 0` чат и уведомления «молчат»**, а в логе: `RuntimeError: Couldn't bind the websocket. Is the connection opened on the evented port (8072)?` — reverse proxy отправил `/websocket` на порт HTTP-воркеров вместо `gevent_port`.
2. **«Я вызвал `_sendone` в начале долгого метода, но клиент увидел уведомление только через 30 секунд»** — потому что запись и `NOTIFY` живут в `precommit`/`postcommit`, а не выполняются мгновенно.
3. **Утечка данных через строковые каналы** — разработчики подписывают клиентов на предсказуемые строки вроде `f"order_{id}"` вместо серверной авторизации каналов в `ir.websocket._build_bus_channel_list`.
4. **Массовая рассылка (`broadcast` или тысячи пользователей) кладёт пул соединений `GeventServer`** (`PoolError` → закрытие сокетов с кодом `1013 TRY_LATER`) или бьёт в лимит PostgreSQL `NOTIFY` 8000 байт.
5. **Гонка конкурентных транзакций**: без понимания `_notif_history` и `MAX_NOTIFICATION_HISTORY_SEC` непонятно, почему Odoo не сдвигает `last_id` сразу на максимальный `id`.

---

## Шаг 1. Запись в шину: `_bus_send`, `_sendone`, `precommit` и `postcommit`

Рекомендуемая точка входа для моделей — миксин `bus.listener.mixin` (`addons/bus/models/bus_listener_mixin.py:15–30`):

```py
class BusListenerMixin(models.AbstractModel):
    _name = 'bus.listener.mixin'

    def _bus_send(self, notification_type, message, /, *, subchannel=None):
        """Send a notification to the webclient."""
        for record in self:
            main_channel = record
            while (new_main_channel := main_channel._bus_channel()) != main_channel:
                main_channel = new_main_channel
            assert isinstance(main_channel, models.Model)
            if not main_channel:
                continue
            main_channel.ensure_one()
            channel = main_channel if subchannel is None else (main_channel, subchannel)
            # _sendone: channel is safe (record or tuple with record)
            self.env["bus.bus"]._sendone(channel, notification_type, message)

    def _bus_channel(self):
        return self
```

Обратите внимание на цикл `while`: модель может делегировать свой канал другой модели (например, `res.users._bus_channel()` возвращает `self.partner_id`), а `subchannel` позволяет делить канал одной записи на подканалы (например, права или категории событий).

Дальше всё уходит в `BusBus._sendone` и `_ensure_hooks` (`addons/bus/models/bus.py:61–68, 113–172`):

```py
def channel_with_db(dbname, channel):
    if isinstance(channel, models.Model):
        return (dbname, channel._name, channel.id)
    if isinstance(channel, tuple) and len(channel) == 2 and isinstance(channel[0], models.Model):
        return (dbname, channel[0]._name, channel[0].id, channel[1])
    if isinstance(channel, str):
        return (dbname, channel)
    return channel
```

```py
    @api.model
    def _sendone(self, target, notification_type, message):
        self._ensure_hooks()
        channel = channel_with_db(self.env.cr.dbname, target)
        self.env.cr.precommit.data["bus.bus.values"].append(
            {
                "channel": json_dump(channel),
                "message": json_dump(
                    {
                        "type": notification_type,
                        "payload": message,
                    }
                ),
            }
        )
        self.env.cr.postcommit.data["bus.bus.channels"].add(channel)

    def _ensure_hooks(self):
        if "bus.bus.values" not in self.env.cr.precommit.data:
            self.env.cr.precommit.data["bus.bus.values"] = []

            @self.env.cr.precommit.add
            def create_bus():
                self.sudo().create(self.env.cr.precommit.data.pop("bus.bus.values"))

        if "bus.bus.channels" not in self.env.cr.postcommit.data:
            self.env.cr.postcommit.data["bus.bus.channels"] = OrderedSet()

            @self.env.cr.postcommit.add
            def notify():
                payloads = get_notify_payloads(
                    list(self.env.cr.postcommit.data.pop("bus.bus.channels"))
                )
                if len(payloads) > 1:
                    _logger.info(
                        "The imbus notification payload was too large, it's been split into %d payloads.",
                        len(payloads),
                    )
                with odoo.sql_db.db_connect("postgres").cursor() as cr:
                    for payload in payloads:
                        cr.execute(
                            SQL(
                                "SELECT %s('imbus', %s)",
                                SQL.identifier(ODOO_NOTIFY_FUNCTION),
                                payload,
                            )
                        )
```

Здесь сразу пять архитектурных решений, которые важно видеть в коде:

1. **Зачем `dbname` внутри канала (`channel_with_db`)?**  
`NOTIFY` посылается **не в рабочую базу**, а в служебную базу `postgres` (`db_connect("postgres")`, строка 163). Так один-единственный `LISTEN imbus` в `GeventServer` обслуживает все базы мультибазового инстанса без открытия отдельного LISTEN-соединения на каждую БД. Чтобы каналы разных баз не перемешались, имя БД зашито первым элементом кортежа.
2. **Почему `INSERT` делается в `precommit`, а не сразу в `_sendone`?**  
Во-первых, все вызовы `_sendone` за транзакцию схлопываются в один батчевый `self.sudo().create(...)` прямо перед коммитом. Во-вторых, если транзакция откатится (`rollback`), `precommit` не выполнится вообще (или откатится вместе с БД), и «фантомных» записей в `bus_bus` не будет.
3. **Почему `NOTIFY` делается в `postcommit`, а не в `precommit`?**  
В комментарии прямо в исходнике (строки 149–152) объяснено: `GeventServer` после получения `NOTIFY imbus` сразу идёт делать `SELECT` из `bus_bus` в другой транзакции. При уровне изоляции PostgreSQL `READ COMMITTED` незакоммиченные строки невидимы — если послать `NOTIFY` до `COMMIT`, WebSocket проснётся впустую и пропустит событие.
4. **Лимит PostgreSQL `NOTIFY` 8000 байт (`get_notify_payloads`, строки 71–88)**:  
Если транзакция отправила сообщения в сотни каналов, JSON-список каналов превысит `NOTIFY_PAYLOAD_MAX_LENGTH` (по умолчанию 8000 байт, настраивается через `ODOO_NOTIFY_PAYLOAD_MAX_LENGTH`). Функция рекурсивно делит список пополам, пока каждый кусок не станет короче лимита, и отправляет несколько `pg_notify`. Саму функцию `pg_notify` можно переопределить через переменную окружения `ODOO_NOTIFY_FUNCTION` (строка 29) — например, для кастомной репликации уведомлений между узлами.
5. **Очистка таблицы `bus_bus` (`_gc_messages`, строки 100–111)**:  
Помечена `@api.autovacuum` и удаляет строки старше `bus.gc_retention_seconds` (по умолчанию `86400` с = 24 часа) прямым SQL `DELETE FROM bus_bus WHERE create_date < %s` без ORM-накладных расходов (на `create_date` стоит B-tree индекс, строка 98).

---

## Шаг 2. `ImDispatch`: один поток-слушатель `LISTEN imbus` на весь процесс

Как процесс, в котором открыты WebSocket-соединения, узнаёт о новом `NOTIFY`? За это отвечает синглтон `dispatch = ImDispatch()` в `addons/bus/models/bus.py:256–328`:

```py
class ImDispatch(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True, name=f'{__name__}.Bus')
        self._channels_to_ws = {}

    def subscribe(self, channels, last, db, websocket):
        channels = {hashable(channel_with_db(db, c)) for c in channels}
        for channel in channels:
            self._channels_to_ws.setdefault(channel, set()).add(websocket)
        outdated_channels = websocket._channels - channels
        self._clear_outdated_channels(websocket, outdated_channels)
        websocket.subscribe(channels, last)
        with contextlib.suppress(RuntimeError):
            if not self.is_alive():
                self.start()

    def loop(self):
        _logger.info("Bus.loop listen imbus on db postgres")
        with odoo.sql_db.db_connect('postgres').cursor() as cr, \
             selectors.DefaultSelector() as sel:
            cr.execute("listen imbus")
            cr.commit()
            conn = cr._cnx
            sel.register(conn, selectors.EVENT_READ)
            while not stop_event.is_set():
                if sel.select(TIMEOUT):
                    conn.poll()
                    websockets = set()
                    while conn.notifies:
                        payload = conn.notifies.pop().payload
                        try:
                            for channel in orjson.loads(payload):
                                websockets.update(self._channels_to_ws.get(hashable(channel), []))
                        except (ValueError, TypeError):
                            _logger.warning("Bus.loop ignored malformed imbus payload: %r", payload)
                    for websocket in websockets:
                        websocket.trigger_notification_dispatching()
```

Разберём ключевые детали:

- **Ленивый старт**: поток создаётся при импорте модуля (строка 325), но запускается только при первом `subscribe()` (строки 273–275). То есть в `WorkerHTTP` и `WorkerCron`, куда WebSocket-соединения не приходят, поток `ImDispatch` вообще не тратит соединение к базе `postgres`.
- **Один `LISTEN imbus` на процесс**: `cr.execute("listen imbus")` + `cr.commit()` (без коммита `LISTEN` не вступит в силу), затем `sel.select(TIMEOUT)` (50 секунд) — поток спит, не нагружая CPU. При остановке сервера срабатывает `CommonServer.on_stop(stop_event.set)` (строка 327).
- **Дедупликация и нулевая блокировка**: если за один `conn.poll()` пришло 10 уведомлений по разным каналам одного и того же клиента, `websockets` — это `set()`, поэтому `websocket.trigger_notification_dispatching()` вызовется **один раз**. Сам `ImDispatch` **никогда** не ходит в рабочую БД и не пишет в сокет клиента — он только «пинает» event loop нужных WebSocket'ов.

---

## Шаг 3. Event loop внутри `Websocket`: `PollablePriorityQueue` и `PollSelector`

Каждый открытый WebSocket обслуживается своим циклом `Websocket.get_messages()` (в `ThreadedServer` это отдельный поток, в `GeventServer` — отдельный гринлет). Но цикл должен одновременно ждать **две вещи**: входящие TCP-фреймы от браузера и команды извне (например, `DISPATCH` от потока `ImDispatch` или `CLOSE` при остановке сервера).

Для этого в `addons/bus/websocket.py:140–160, 217–220` сделана `PollablePriorityQueue` (идея из Python Cookbook):

```py
class PollablePriorityQueue(PriorityQueue):
    """A custom PriorityQueue than can be polled"""

    def __init__(self, maxsize=0):
        super().__init__(maxsize)
        self._putsocket, self._getsocket = socket.socketpair()

    def fileno(self):
        return self._getsocket.fileno()

    def put(self, item, *args, **kwargs):
        super().put(item, *args, **kwargs)
        self._putsocket.send(b'.')

    def get(self, *args, **kwargs):
        self._getsocket.recv(1)
        return super().get(*args, **kwargs)
```

```py
class ControlCommand(IntEnum):
    CLOSE = 0
    SEND = 1
    DISPATCH = 2
```

Как это работает:

- Обычную `queue.PriorityQueue` нельзя передать в `select()/poll()` — у неё нет файлового дескриптора. Пара локальных сокетов `socket.socketpair()` даёт `fileno()`: каждый `put()` записывает 1 байт `b'.'`, мгновенно пробуждая `selector.select()`.
- Приоритеты `IntEnum` гарантируют, что команда `CLOSE (0)` выполнится раньше `SEND (1)` и `DISPATCH (2)`. В кортеж очереди кладётся `(command, next(_command_uid), data)` (строка 741), чтобы при равном приоритете сохранялся порядок FIFO.
- В `Websocket.__init__` (`websocket.py:331–337`) регистрируются оба дескриптора:

```py
        self.__selector = (
            selectors.PollSelector()
            if odoo.evented and hasattr(selectors, 'PollSelector')
            else selectors.DefaultSelector()
        )
        self.__selector.register(self.__socket, selectors.EVENT_READ)
        self.__selector.register(self.__cmd_queue, selectors.EVENT_READ)
```

Почему `PollSelector()` при `odoo.evented`? Потому что `gevent` monkey-патчит `select.poll`, а системный `epoll`/`kqueue` внутри `DefaultSelector` при смешивании с кооперативным циклом gevent может блокировать весь процесс. В `get_messages()` (строки 346–375) цикл проверяет таймауты `TimeoutManager` (keep-alive, ответ на ping/close, отправка ping), обрабатывает команду из `__cmd_queue` (`DISPATCH` / `SEND` / `CLOSE`) и читает входящие WebSocket-фреймы из `__socket`.

Обратите внимание на флаг `self._waiting_for_dispatch` в `trigger_notification_dispatching()` (`websocket.py:403–414`): если команда `DISPATCH` уже стоит в очереди, повторные `NOTIFY` не засоряют очередь — пока цикл не начнёт вычитку (строка 771: `self._waiting_for_dispatch = False`), новые пинки игнорируются.

---

## Шаг 4. Вычитка `bus_bus`: `acquire_cursor`, батчи `_poll_batch` и загадка `_notif_history`

Когда `get_messages()` достаёт из `__cmd_queue` команду `ControlCommand.DISPATCH`, вызывается `_dispatch_bus_notifications()` (`addons/bus/websocket.py:757–805`):

```py
    def _dispatch_bus_notifications(self):
        session = root.session_store.get(self._session.sid)
        if not session:
            raise SessionExpiredException()
        if 'next_sid' in session:
            self._session = root.session_store.get(session['next_sid'])
            return self._dispatch_bus_notifications()
        self._waiting_for_dispatch = False
        with acquire_cursor(session.db) as cr:
            env = self.new_env(cr, session)
            if session.uid is not None and not check_session(session, env):
                raise SessionExpiredException()
            notifications, has_more_notifications = env["bus.bus"]._poll_batch(
                self._channels, self._last_notif_sent_id, [n[0] for n in self._notif_history]
            )
        if not notifications:
            return
        for notif in notifications:
            bisect.insort(self._notif_history, (notif["id"], time.time()), key=lambda x: x[0])
        last_index = -1
        for i, notif in enumerate(self._notif_history):
            if time.time() - notif[1] > self.MAX_NOTIFICATION_HISTORY_SEC:
                last_index = i
            else:
                break
        if last_index != -1:
            self._last_notif_sent_id = self._notif_history[last_index][0]
            self._notif_history = self._notif_history[last_index + 1 :]
        self._send(notifications)
        if has_more_notifications:
            self.trigger_notification_dispatching()
```

Разберём три критически важные механики в этом блоке:

### 4.1. `acquire_cursor(db)` и кооперативный `time.sleep(0)` (`websocket.py:41–64`)

```py
@contextmanager
def acquire_cursor(db):
    """ Try to acquire a cursor up to MAX_TRY_ON_POOL_ERROR """
    delay = DELAY_ON_POOL_ERROR
    try:
        for _ in range(MAX_TRY_ON_POOL_ERROR):
            time.sleep(0)
            with suppress(PoolError), Registry(db).cursor() as cr:
                yield cr
                return
            time.sleep(delay + random.uniform(0, JITTER_ON_POOL_ERROR))
            delay *= 1.5
        raise PoolError('Failed to acquire cursor after %s retries' % MAX_TRY_ON_POOL_ERROR)
    finally:
        time.sleep(0)
```

В `GeventServer` тысяча открытых WebSocket'ов делит один пул PostgreSQL-соединений (`db_maxconn`, по умолчанию 64). Соединение берётся **только на миллисекунды вычитки**, а не на время жизни сокета!

- `time.sleep(0)` до и после захвата — это добровольный `yield` планировщику `gevent`, чтобы другие гринлеты успели отпустить или подхватить свободный курсор.
- Если пул временно полон (`PoolError` — например, пришёл `broadcast` на 1000 клиентов одновременно), гринлет делает до 10 попыток с экспоненциальным backoff (0.15 с × 1.5\^k + случайный jitter до 0.3 с). Если и после 10 попыток курсор не выдан — соединение закрывается с кодом `CloseCode.TRY_LATER` (`1013`), и клиент переподключится сам.

### 4.2. Ограничение батча в `_poll_batch` (`bus.py:178–239`)

```sql
WITH bus_with_size AS (
    SELECT id,
           message,
           SUM(octet_length(message)) OVER (ORDER BY id) AS size,
           ROW_NUMBER() OVER (ORDER BY id) AS position,
           LEAD(id) OVER (ORDER BY id) AS next_id
      FROM bus_bus
     WHERE %(where)s
  ORDER BY id
     LIMIT %(max_rows)s
)
SELECT id,
       message,
       next_id IS NOT NULL AS has_more_notifications
  FROM bus_with_size
 WHERE %(max_size)s IS NULL OR size <= %(max_size)s OR position = 1
ORDER BY id ASC
```

- Один запрос забирает не больше `FETCH_MAX_BYTES = 1_048_576` (1 MiB) и `FETCH_MAX_ROWS = 2000` строк, чтобы один «проснувшийся» клиент с тысячами старых сообщений не раздул память `GeventServer`.
- Условие `OR position = 1` гарантирует, что если самое первое сообщение само весит > 1 MiB, оно всё равно будет доставлено, а не заблокирует очередь навсегда.
- Поле `LEAD(id) OVER (ORDER BY id) IS NOT NULL` точно говорит, остались ли ещё строки — если да, в строке 805 снова вызывается `self.trigger_notification_dispatching()` для следующего батча.
- Если клиент пришёл с `last == 0`, берётся окно только за последние `TIMEOUT = 50` секунд (`create_date > timeout_ago`, строки 201–203).

### 4.3. Зачем `_notif_history` и `MAX_NOTIFICATION_HISTORY_SEC = 10`?

Казалось бы: отправили уведомления с `id` `[3, 6, 7]` — ставим `_last_notif_sent_id = 7` и всё! **Нет — в PostgreSQL это приведёт к потере сообщений.**

Sequence для `bus_bus.id` выдаёт числа **до коммита**, а транзакции коммитятся в произвольном порядке:

1. Транзакция A вставила строку `id = 4`, но ещё не закоммитила.
2. Транзакция B вставила `id = 6` и **уже закоммитила** → ушёл `NOTIFY imbus`.
3. WebSocket сделал `SELECT ... WHERE id > 2` → увидел только `id = 6`.
4. Если бы сервер сдвинул `_last_notif_sent_id = 6`, то через секунду после коммита A запрос `WHERE id > 6` **навсегда пропустил бы `id = 4`**!

Поэтому Odoo хранит скользящий список `self._notif_history = [(notif_id, send_time), ...]` (отсортированный по `notif_id`) и передаёт его в `WHERE id > last AND id NOT IN (history_ids)`. Выбрасывать элемент из `_notif_history` и двигать `_last_notif_sent_id` вперёд можно **только непрерывным префиксом с самого начала списка**, когда запись старше 10 секунд (цикл `for ... else: break` в строках 795–799). Пока «младшая» запись (например, `3`) не состарилась до 10 с, более старшая (`6`) тоже остаётся в истории — иначе `6` ушла бы клиенту повторно.

---

## Шаг 5. Контроллер `/websocket`, безопасность каналов и жизненный цикл `WebsocketRequest`

Точка входа — `addons/bus/controllers/websocket.py:10–49`:

```py
class WebsocketController(Controller):
    @route('/websocket', type="http", auth="public", cors='*', websocket=True)
    def websocket(self, version=None):
        return WebsocketConnectionHandler.open_connection(request, version)

    @route('/websocket/peek_notifications', type='jsonrpc', auth='public', cors='*')
    def peek_notifications(self, channels, last, is_first_poll=False):
        ...
```

- `/websocket` принимает upgrade-запрос и передаёт управление в `WebsocketConnectionHandler.open_connection`.
- `/websocket/peek_notifications` — HTTP JSON-RPC fallback, который вызывает те же `ir.websocket._prepare_subscribe_data` и `bus.bus._poll_batch` (используется, например, когда WebSocket недоступен или в инфраструктуре [Odoo.sh](http://Odoo.sh)).
- В юнит-тестах WebSocket отключён (`WebsocketConnectionHandler.websocket_allowed`, `websocket.py:998–1004`: `return not modules.module.current_test`), чтобы поток WebSocket и тест не устроили гонку на одном курсоре (а в browser-турах включается за счёт блокируемого `TestCursor`).

Когда клиент по уже открытому WebSocket присылает JSON-сообщение (например, `{"event_name": "subscribe", "data": {"channels": [...], "last": 123}}`), цикл `_serve_forever` (`websocket.py:1138–1153`) создаёт короткоживущий `WebsocketRequest`:

```py
        for message in websocket.get_messages():
            if message == PING_PONG_MESSAGE:
                websocket._send_control_command(ControlCommand.SEND, PING_PONG_MESSAGE)
                continue
            with WebsocketRequest(db, httprequest, websocket) as req:
                try:
                    req.serve_websocket_message(message)
                except SessionExpiredException:
                    websocket.close(CloseCode.SESSION_EXPIRED)
                except PoolError:
                    websocket.close(CloseCode.TRY_LATER)
                except Exception:
                    _logger.exception("Exception occurred during websocket request handling")
                # Free the request object to avoid keeping a reference to the env / registry
                # while waiting for the next message. Useful for registry GC.
                del req
```

Обратите внимание на `del req` в строке 1153: цикл `for message in websocket.get_messages()` может ждать следующего сообщения от браузера часами. Если бы локальная переменная `req` осталась жить до следующей итерации, она держала бы ссылку на `self.registry` и `self.env`, не давая сборщику мусора удалить старый `Registry` после перезагрузки модулей!

А внутри `serve_websocket_message` (`websocket.py:928–950`):

1. Проверяется свежесть реестра: `self.registry.check_signaling()`.
2. Берётся курсор через `acquire_cursor(self.db)` и строится `env`.
3. Выполнение обёрнуто в знакомый нам из урока 35 `service_model.retrying(...)` (повторы при конфликтах сериализации).
4. Вызывается `ir.websocket._authenticate()` (`ir_websocket.py:76–83` — проверяет `security.check_session`, при невалидной сессии разлогинивает и кидает `SessionExpiredException`; для анонима переключает `env` на `base.public_user`).
5. Для `event_name == "subscribe"` вызывается `ir.websocket._subscribe(data)` → `_prepare_subscribe_data` (`ir_websocket.py:15–28, 56–60`):

```py
    def _build_bus_channel_list(self, channels):
        req = request or wsrequest
        channels.append('broadcast')
        channels.extend(self.env.user.all_group_ids)
        if req.session.uid:
            channels.append(self.env.user.partner_id)
        return channels

    def _prepare_subscribe_data(self, channels, last):
        if not all(isinstance(c, str) for c in channels):
            raise ValueError("bus.Bus only string channels are allowed.")
        # sudo - bus.bus: reading non-sensitive last bus id.
        last = 0 if last > self.env["bus.bus"].sudo()._bus_last_id() else last
        return {"channels": OrderedSet(self._build_bus_channel_list(list(channels))), "last": last}
```

**Главное правило безопасности каналов**:

- От клиента принимаются **только строки** (`isinstance(c, str)`). Клиент не может передать кортеж `(dbname, 'res.partner', 7)` и подслушать чужой канал.
- Каналы на основе моделей (`res.partner`, `res.groups`, в `mail` — `discuss.channel` с проверкой прав доступа) добавляет **только сервер** в `_build_bus_channel_list`.
- Строка 59: если клиент прислал `last` больше текущего максимального `id` в `bus_bus` (например, базу восстановили из бэкапа), `last` автоматически сбрасывается в `0`.

---

## Шаг 6. Зачем в prefork нужен отдельный `GeventServer` (`--gevent-port 8072`)

Теперь посмотрим на самую частую продовую ошибку Odoo — прямо в `WebsocketConnectionHandler.open_connection` (`addons/bus/websocket.py:1019–1037`):

```py
        try:
            response = cls._get_handshake_response(request.httprequest.headers)
            socket = request.httprequest._HTTPRequest__environ['socket']
            session, db, httprequest = (public_session or request.session), request.db, request.httprequest
            response.call_on_close(lambda: cls._serve_forever(
                Websocket(socket, session, httprequest.cookies),
                db,
                httprequest,
                version
            ))
            if request.session.can_save:
                root.session_store.save(request.session)
            return response
        except KeyError as exc:
            raise RuntimeError(
                f"Couldn't bind the websocket. Is the connection opened on the evented port ({config['gevent_port']})?"
            ) from exc
```

Смотрите, как изящно Odoo делает upgrade HTTP → WebSocket внутри WSGI:

1. `_get_handshake_response` возвращает стандартный `Response(status=101, headers={'Upgrade': 'websocket', 'Connection': 'Upgrade', 'Sec-WebSocket-Accept': ...})`.
2. После того как WSGI-сервер отправил заголовки `101 Switching Protocols` и закрыл итератор ответа, Werkzeug вызывает `response.call_on_close(...)` — и прямо на том же TCP-сокете (`environ['socket']`) запускается бесконечный цикл `cls._serve_forever(...)`!

А теперь сравним, **кто именно кладёт `environ['socket']`** в `odoo/service/server.py`:

| Сервер | Класс обработчика в `odoo/service/server.py` | Кладёт `environ['socket']`? | Как держит WebSocket |
| --- | --- | --- | --- |
| `ThreadedServer` (`--workers=0`, порт 8069) | `RequestHandler` (строки 207–217, 270) | **Да** (`environ['socket'] = self.connection`) | 1 OS-поток на каждое соединение. Удобно локально, но дорого при тысячах вкладок. |
| `PreforkServer` → `WorkerHTTP` (`--workers > 0`, порт 8069) | `BaseWSGIServerNoBind` → `CommonRequestHandler` (строки 119, 1411) | **Нет!** (намеренно) | Падает с `KeyError` → `RuntimeError("Couldn't bind the websocket...")`. Иначе синхронный воркер повис бы на одном клиенте и был бы убит по `limit_time_real` (60 с). |
| `GeventServer` (`--gevent-port`, по умолчанию 8072) | `ProxyHandler(WSGIHandler)` (строки 810–855) | **Да** (`environ['socket'] = self.socket`) + отключает chunked при 101 | 1 кооперативный greenlet на соединение. Тысячи idle-соединений в одном процессе, без `limit_time_real`. |

Именно поэтому в продакшене с `--workers > 0` reverse proxy (Nginx / HAProxy / Caddy) обязан разделять трафик:

- `/websocket` → на `127.0.0.1:8072` (`GeventServer`) с заголовками `Upgrade` и `Connection: upgrade`;
- всё остальное → на `127.0.0.1:8069` (`PreforkServer` / `WorkerHTTP`).

---

## Короткая выжимка ключевых механик

- **Запись в шину транзакционна**: `_bus_send` → `bus.bus._sendone` складывает строки в `cr.precommit` (один `sudo().create` до коммита) и каналы в `cr.postcommit` (`SELECT pg_notify('imbus', json)` на БД `postgres` *после* коммита).
- **Лимит 8000 байт на `NOTIFY`**: `get_notify_payloads` рекурсивно делит слишком большой список каналов пополам.
- **`ImDispatch`**: один ленивый daemon-поток на процесс, слушает `LISTEN imbus` в БД `postgres`, сам в БД/сокет не ходит — только будит нужные `Websocket` через `PollablePriorityQueue` (`socketpair` + приоритеты `CLOSE < SEND < DISPATCH`).
- **Батчи и защита от гонки `id`**: `_poll_batch` режет выдачу по 1 MiB / 2000 строк, а `_notif_history` (10 с) не даёт сдвинуть `_last_notif_sent_id` раньше, чем завершатся конкурентные транзакции с меньшими `id`.
- **Безопасность**: клиент шлёт только `str`-каналы; каналы моделей (`partner_id`, `all_group_ids`, записи) добавляет только сервер в `ir.websocket._build_bus_channel_list`.
- **Почему отдельный `GeventServer` на 8072**: `WorkerHTTP` (`CommonRequestHandler`) намеренно не отдаёт `environ['socket']` и не рассчитан на долгие соединения; `GeventServer` держит тысячи WS-соединений в гринлетах и берёт курсор к PostgreSQL через `acquire_cursor` только на время вычитки.

---

## Практическое задание (локальный Odoo 19)

1. **Наблюдаем `precommit`/`postcommit` и `NOTIFY imbus` вживую**:
   - В одном терминале подключитесь к служебной базе `postgres` через `psql -d postgres` и выполните:
     ```sql
     LISTEN imbus;
     ```
   - В браузере откройте Odoo 19 и DevTools → **Network → WS → `/websocket` → Messages**.
   - В другом терминале запустите `odoo-bin shell -d <ваша_бд>` и выполните:
     ```py
     env.user.partner_id._bus_send("simple_notification", {"title": "Lab 40", "message": "rollback test"})
     env.cr.rollback()
     ```

     Убедитесь, что в `psql` (после `SELECT 1;` для прокрутки уведомлений) ничего не пришло и в браузере пусто.
   - Теперь выполните то же самое с `env.cr.commit()`:
     ```py
     env.user.partner_id._bus_send("simple_notification", {"title": "Lab 40", "message": "commit test"})
     env.cr.commit()
     ```

     Зафиксируйте: (а) какой JSON-payload пришёл в `psql` по каналу `imbus`; (б) какой фрейм появился в DevTools → WS и какое всплывающее уведомление показалось в UI; (в) какая строка появилась в `SELECT id, channel, message FROM bus_bus ORDER BY id DESC LIMIT 3;`.
2. **Проверяем разбиение `get_notify_payloads`**:  
В том же `odoo-bin shell` вызовите:
   ```py
   from odoo.addons.bus.models.bus import get_notify_payloads
   chans = [(env.cr.dbname, "res.partner", i) for i in range(500)]
   parts = get_notify_payloads(chans)
   print(len(parts), [len(p.encode()) for p in parts])
   ```

   Убедитесь, что список разбился на несколько payload'ов короче 8000 байт каждый.
3. *(Опционально)* Запустите `odoo-bin --workers=2` (без Nginx) и попробуйте открыть в браузере `http://localhost:8069` — найдите в логе ошибку `Couldn't bind the websocket` при попытке подключиться к `/websocket` на порту 8069.

---

## Экспертные вопросы

1. **Транзакции и сбой `postcommit`**:  
Что произойдёт, если внутри одного ORM-метода вызвать `bus.bus._sendone(...)` 50 раз, а в конце метода возникнет `UserError`? А что случится в другом сценарии: `env.cr.commit()` уже прошёл успешно (строки в `bus_bus` есть), но прямо в момент выполнения `postcommit`-хука `notify()` кратковременно отвалилось подключение к базе `postgres` — потеряются ли эти уведомления навсегда или клиент их всё-таки получит, и при каких условиях?
2. **Конкурентные транзакции и `_notif_history`**:  
Объясните на конкретном примере с `id = 100` и `id = 102`, зачем в `Websocket._dispatch_bus_notifications` нужна история `_notif_history` на 10 секунд (`MAX_NOTIFICATION_HISTORY_SEC`). И подумайте о граничном случае: что произойдёт, если долгая транзакция получила `id = 100` из sequence, а закоммитилась только через **15 секунд** после того, как `id = 102` уже был отправлен клиенту? (Подсказка: в штатном `_sendone` запись идёт в `precommit` — почему это резко снижает вероятность такой задержки?)
3. **Безопасность каналов**:  
Разработчик делает real-time обновление кастомной модели `x.order` только для менеджеров по продажам и пишет:  
`env['bus.bus']._sendone(f'x_order_{order.id}', 'updated', data)`,  
а на фронте подписывает OWL-компонент на строку `'x_order_42'`.  
В чём конкретно уязвимость этого решения (ссылаясь на `ir.websocket._prepare_subscribe_data`) и как реализовать эту задачу правильно в Odoo 19 через `bus.listener.mixin` и `ir.websocket._build_bus_channel_list`?
4. **`GeventServer`, `db_maxconn` и `PoolError`**:  
В продакшене 1500 открытых вкладок браузера подключены к одному `GeventServer` (порт 8072) при `db_maxconn = 64`. Почему в обычной работе 1500 WebSocket-соединений спокойно живут при 64 соединениях к PostgreSQL? В каком сценарии пул всё-таки исчерпается, как сработает `acquire_cursor` (включая `time.sleep(0)` и backoff) и чем это закончится для клиентов, которым курсора не хватило?

::: tip
**Модуль 7 «Процессная модель: воркеры, cron, очереди, bus» закрыт по теории!** Следующий урок — старт Фазы 3 и Модуля 8 «QWeb, ассеты, OWL, patch, сервисы».
:::
