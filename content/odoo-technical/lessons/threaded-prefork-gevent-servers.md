---
title: 'ThreadedServer, PreforkServer и GeventServer: prefork и лимиты воркеров'
slug: threaded-prefork-gevent-servers
direction: odoo-technical
module: processes
order: 10
level: advanced
kind: lesson
est_minutes: 22
summary: 'Три серверные модели Odoo: ThreadedServer, PreforkServer и GeventServer, мастер-цикл prefork, воркеры WorkerHTTP и WorkerCron и лимиты памяти и времени.'
outcomes:
- Как odoo-bin выбирает сервер
- Параметры процессной модели в [config.py](http://config.py)
- 'ThreadedServer: всё в одном процессе'
- 'PreforkServer: мастер и его цикл'
prerequisites: []
tags:
- processes
- workers
- prefork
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
**Модуль 7 · Урок 38** · \~20–25 минут чтения · первый урок модуля 7 «Процессная модель: воркеры, cron, очереди, bus». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/service/server.py`, `odoo/cli/command.py`, `odoo/cli/server.py`, `odoo/_monkeypatches/site.py`, `odoo/tools/config.py`, `addons/bus/websocket.py`. Номера строк даны по коммиту `06ea1083` (16.12.2026, 02:34 по Минску). Цифры из документации по деплою взяты из `content/administration/on_premise/deploy.rst` (репозиторий odoo/documentation, ветка 19.0). Если что-то выведено только из чтения кода и не проверено запуском, это сказано прямо.
:::

::: tip
Ответов на уроки 1–37 пока нет, поэтому идём по плану. Модуль 6 разобрал, что происходит **внутри** одного запроса (`Application.__call__` → `_serve_db` → диспетчер). Сегодня поднимаемся на уровень выше: **кто** принимает TCP-соединение и вызывает это WSGI-приложение, в каком процессе или потоке, и кто убивает его, если запрос «завис».
:::

## 1. Тема и зачем она нужна

В `odoo/service/server.py` три сервера: `ThreadedServer` (потоки в одном процессе), `PreforkServer` (мастер и форкнутые процессы-воркеры) и `GeventServer` (один процесс на greenlet-ах для websocket). Почти все «эксплуатационные» вопросы по Odoo упираются в этот файл:

- В логе `WorkerHTTP (12345) timeout after 120s`, пользователь видит 502 от nginx. Отчёт или импорт убит по `limit_time_real`, а транзакция откатилась.
- `Worker (12345) virtual memory limit (...) reached.` после каждого второго запроса: `limit_memory_soft` считается по **виртуальной** памяти (VMS), а не по RSS.
- Discuss и уведомления не работают на проде, а в логе `Couldn't bind the websocket. Is the connection opened on the evented port (8072)?`. Не настроен прокси `/websocket` → gevent-порт.
- Cron «пропускает» запуски или запускается сразу на двух машинах. Это вопрос `max_cron_threads`, `WorkerCron` и `LISTEN cron_trigger` (сам `ir.cron` — следующий урок).
- На dev-машине `--workers 0` (так по умолчанию), а на проде `--workers 8`. Код, который «работал локально» (глобальные переменные в памяти процесса, долгие запросы, websocket), ведёт себя иначе.
- Тесты с `--workers > 0` дают предупреждение `Unit testing in workers mode could fail; use --workers 0.`

## 2. Как odoo-bin выбирает сервер

Сначала разбор аргументов. `odoo-bin` вызывает `odoo.cli.main()`. Если первый аргумент не опция, это имя команды, иначе команда по умолчанию — `server`:

```py
# odoo/cli/command.py 119-133
if len(args) and not args[0].startswith('-'):
    # Command specified, search for it
    command_name = args[0]
    args = args[1:]
elif '-h' in args or '--help' in args:
    # No command specified, but help is requested
    command_name = 'help'
    args = [x for x in args if x not in ('-h', '--help')]
else:
    # No command specified, default command used
    command_name = 'server'

if command := find_command(command_name):
    odoo.cli.COMMAND = command_name
    command().run(args)
```

- **119–122**: `odoo-bin shell ...`, `odoo-bin db ...` и т. п. — первая позиция без `-` считается командой.
- **127–129**: обычный запуск `odoo-bin -c odoo.conf` — это команда `server` (`odoo/cli/server.py`).

Но есть особый «аргумент» `gevent`. Его обрабатывает не CLI, а монкипатч, который срабатывает при импорте пакета `odoo` (модуль `site` уже загружен, поэтому `patch_module` вызывается сразу; так устроен `PatchImportHook.add_hook` в `odoo/_monkeypatches/__init__.py`):

```py
# odoo/_monkeypatches/site.py 23-34
def patch_evented():
    """Running mode flags (gevent, prefork)

    This should be executed early. It will initialize the `odoo.evented` variable.
    """
    if odoo.evented or not (len(sys.argv) > 1 and sys.argv[1] == 'gevent'):
        return
    sys.argv.remove('gevent')
    import gevent.monkey  # noqa: PLC0415
    import psycopg2  # noqa: PLC0415
    from gevent.socket import wait_read, wait_write  # noqa: PLC0415
    gevent.monkey.patch_all()
```

- **28–30**: только если `sys.argv[1] == 'gevent'`. Слово удаляется из `argv`, поэтому дальше `cli.main()` видит обычный запуск и выбирает команду `server`.
- **31–34**: `gevent.monkey.patch_all()` — `socket`, `select`, `time.sleep`, `threading` становятся кооперативными. Далее (строки 36–53) psycopg2 получает wait-callback, чтобы SQL-запросы тоже не блокировали event loop, и выставляется `odoo.evented = True` (строка 54).

Команда `server` разбирает конфиг и вызывает `server.start`:

```py
# odoo/cli/server.py 115-118
stop = config["stop_after_init"]

setup_pid_file()
rc = server.start(preload=config['db_name'], stop=stop)
```

- `preload=config['db_name']` — базы из `-d`, их registry загружается **до** начала обслуживания. `stop=True` при `--stop-after-init` (и при `--test-enable`, см. `config.py` 725–726).

Сам выбор сервера — в `odoo/service/server.py`:

```py
# odoo/service/server.py 1625-1640
def start(preload=None, stop=False):
    """ Start the odoo http server and cron processor.
    """
    global server

    load_server_wide_modules()
    import odoo.http  # noqa: PLC0415

    if odoo.evented:
        server = GeventServer(odoo.http.root)
    elif config['workers']:
        if config['test_enable']:
            _logger.warning("Unit testing in workers mode could fail; use --workers 0.")

        server = PreforkServer(odoo.http.root)
    else:
```

- **1630**: сначала грузятся `server_wide_modules` (по умолчанию `base`, `rpc`, `web`; урок 37).
- **1633–1634**: процесс, запущенный как `odoo-bin gevent`, — всегда `GeventServer`.
- **1635–1639**: `workers` > 0 → `PreforkServer`. Опция `--workers` объявлена как `PosixOnlyOption`: на Windows prefork нет (в документации по деплою это сказано прямо).
- Иначе (строки 1641–1663) — `ThreadedServer`. На 64-битном Linux перед этим вызывается `mallopt(M_ARENA_MAX, 2)`, если не задана переменная `MALLOC_ARENA_MAX`. Комментарий в коде объясняет причину: glibc создаёт арены по числу ядер, каждая резервирует 64 МБ **виртуальной** памяти, и потоковый сервер быстро упирается в `limit_memory_soft`, который считается по VMS.

```py
# odoo/service/server.py 1680-1688
rc = server.run(preload, stop)

if watcher:
    watcher.stop()
# like the legend of the phoenix, all ends with beginnings
if server_phoenix:
    _reexec()

return rc if rc else 0
```

- **1680**: вся работа — внутри `server.run()`.
- **1685–1686**: если во время работы был выставлен `server_phoenix` (SIGHUP, `--dev=reload`, превышение лимита в потоковом режиме), процесс **перезапускает сам себя** через `os.execve` (`_reexec`, строки 1535–1553).

## 3. Параметры процессной модели в [config.py](http://config.py)

```py
# odoo/tools/config.py 465-468
group.add_option(PosixOnlyOption(
                 "--workers", dest="workers", my_default=0,
                 help="Specify the number of workers, 0 disable prefork mode.",
                 type="int"))
```

```py
# odoo/tools/config.py 488-502
group.add_option(PosixOnlyOption(
                 "--limit-time-cpu", dest="limit_time_cpu", my_default=60,
                 help="Maximum allowed CPU time per request (default 60).",
                 type="int"))
group.add_option("--limit-time-real", dest="limit_time_real", my_default=120,
                 help="Maximum allowed Real time per request (default 120).",
                 type="int")
group.add_option("--limit-time-real-cron", dest="limit_time_real_cron", my_default=-1,
                 help="Maximum allowed Real time per cron job. (default: --limit-time-real). "
                      "Set to 0 for no limit. ",
                 type="int")
group.add_option(PosixOnlyOption(
                 "--limit-request", dest="limit_request", my_default=2**16,
                 help="Maximum number of request to be processed per worker (default 65536).",
                 type="int"))
```

```py
# odoo/tools/config.py 448-454
group.add_option("--max-cron-threads", dest="max_cron_threads", my_default=2,
                 help="Maximum number of threads processing concurrently cron jobs (default 2).",
                 type="int")
group.add_option("--limit-time-worker-cron", dest="limit_time_worker_cron", my_default=0,
                 help="Maximum time a cron thread/worker stays alive before it is restarted. "
                      "Set to 0 to disable. (default: 0)",
                 type="int")
```

| Опция | По умолчанию | Где действует |
| --- | --- | --- |
| `workers` | 0 | 0 → `ThreadedServer`, >0 → `PreforkServer` |
| `limit_memory_soft` | 2048 МиБ | воркер завершается **после** текущего запроса; в потоковом режиме — рестарт процесса |
| `limit_memory_hard` | 2560 МиБ | `RLIMIT_AS`: любое выделение памяти сверх лимита падает (`MemoryError`) |
| `limit_time_cpu` | 60 с | `RLIMIT_CPU` на одну единицу работы воркера (только prefork) |
| `limit_time_real` | 120 с | prefork: watchdog мастера, `SIGKILL`; потоковый режим: «виртуальный» лимит → рестарт |
| `limit_time_real_cron` | -1 | -1 = как `limit_time_real`, 0 = без лимита |
| `limit_request` | 65536 | сколько запросов обслужит воркер до перезапуска |
| `max_cron_threads` | 2 | число cron-потоков или процессов `WorkerCron` |
| `limit_time_worker_cron` | 0 | максимальный «возраст» cron-потока или воркера |
| `gevent_port` | 8072 | порт `GeventServer` (строки 266–267) |

Варианты `*_gevent` (`limit_memory_soft_gevent`, `limit_memory_hard_gevent`, `db_maxconn_gevent`) переопределяют лимиты только для gevent-процесса.

## 4. ThreadedServer: всё в одном процессе

HTTP-сервер — это werkzeug `ThreadedWSGIServer` в отдельном daemon-потоке:

```py
# odoo/service/server.py 638-644
def http_spawn(self):
    self.httpd = ThreadedWSGIServerReloadable(self.interface, self.port, self.app)
    threading.Thread(
        target=self.httpd.serve_forever,
        name="odoo.service.httpd",
        daemon=True,
    ).start()
```

Каждый запрос получает **свой поток**, помеченный типом и временем старта:

```py
# odoo/service/server.py 292-304
def process_request(self, request, client_address):
    """
    Start a new thread to process the request.
    Override the default method of class socketserver.ThreadingMixIn
    to be able to get the thread object which is instantiated
    and set its start time as an attribute
    """
    t = threading.Thread(target = self.process_request_thread,
                         args = (request, client_address))
    t.daemon = self.daemon_threads
    t.type = 'http'
    t.start_time = time.time()
    t.start()
```

- **301**: `daemon_threads = False` (строка 275), поэтому при остановке сервер ждёт запросы, правда не больше 1 секунды (`stop`, строки 689–697).
- **302–303**: `type` и `start_time` нужны для «виртуального» `limit_time_real`.
- Число одновременных потоков можно ограничить переменной окружения `ODOO_MAX_HTTP_THREADS` (строки 256–268, семафор в `_handle_request_noblock`).

Cron в потоковом режиме — тоже daemon-потоки:

```py
# odoo/service/server.py 631-635
for i in range(config['max_cron_threads']):
    t = threading.Thread(target=self.cron_thread, args=(i,), name=f"odoo.service.cron.cron{i}")
    t.daemon = True
    t.type = 'cron'
    t.start()
```

Каждый `cron_thread` (строки 545–621) открывает соединение к служебной базе `postgres`, делает `LISTEN cron_trigger` (строка 566) и спит в `select` до `SLEEP_INTERVAL + number` секунд (строка 574, `SLEEP_INTERVAL = 60`). Раз в минуту обходит все базы, а между обходами — только базы, приславшие `NOTIFY` (строки 590–604). Работу выполняет `IrCron._process_jobs(db_name)` (строка 611).

Главный поток после старта просто следит за лимитами:

```py
# odoo/service/server.py 741-765
while self.quit_signals_received == 0:
    self.process_limit()
    if self.limit_reached_time:
        has_other_valid_requests = any(
            not t.daemon and
            t not in self.limits_reached_threads
            for t in threading.enumerate()
            if getattr(t, 'type', None) == 'http')
        if (not has_other_valid_requests or
                (time.time() - self.limit_reached_time) > SLEEP_INTERVAL):
            # We wait there is no processing requests
            # other than the ones exceeding the limits, up to 1 min,
            # before asking for a reload.
            _logger.info('Dumping stacktrace of limit exceeding threads before reloading')
            dumpstacks(thread_idents=[thread.ident for thread in self.limits_reached_threads])
            self.reload()
            # `reload` increments `self.quit_signals_received`
            # and the loop will end after this iteration,
            # therefore leading to the server stop.
            # `reload` also sets the `server_phoenix` flag
            # to tell the server to restart the server after shutting down.
        else:
            time.sleep(1)
    else:
        time.sleep(SLEEP_INTERVAL)
```

- **742**: `process_limit()` (строки 512–543) проверяет память **всего процесса** (`limit_memory_soft`) и для HTTP- и cron-потоков (websocket-потоки исключены, строка 520) — время с `start_time`, сравнивая его с `limit_time_real` (для cron — `limit_time_real_cron`, если > 0).
- **743–756**: если лимит превышен, сервер ждёт, пока не останется других «нормальных» HTTP-запросов (но не дольше `SLEEP_INTERVAL`), пишет стеки виновных потоков и вызывает `reload()` — `SIGHUP` самому себе (строка 774). Потом `stop()` и `_reexec()`: **перезапускается весь процесс**, а с ним рвутся и чужие запросы.
- Убить поток в Python нельзя, поэтому лимит «виртуальный». `limit_time_cpu` в потоковом режиме по этому файлу не применяется: `RLIMIT_CPU` выставляет только `Worker.check_limits` (строки 1300–1304). Это вывод по коду `server.py`, отдельно я его не замерял.
- Websocket здесь работает на **основном** порту: `RequestHandler.make_environ` кладёт сокет в `environ['socket']` (строки 207–211), и `addons/bus/websocket.py` его забирает (раздел 8).

## 5. PreforkServer: мастер и его цикл

Класс прямо называет образец — (g)unicorn:

```py
# odoo/service/server.py 896-913
def __init__(self, app):
    super().__init__(app)
    # config
    self.population = config['workers']
    self.timeout = config['limit_time_real']
    self.limit_request = config['limit_request']
    self.cron_timeout = config['limit_time_real_cron'] or None
    if self.cron_timeout == -1:
        self.cron_timeout = self.timeout
    # working vars
    self.beat = 4
    self.socket = None
    self.workers_http = {}
    self.workers_cron = {}
    self.workers = {}
    self.generation = 0
    self.queue = collections.deque()
    self.long_polling_pid = None
```

- **899–902**: `population` — желаемое число HTTP-воркеров, `timeout` — `limit_time_real`, `cron_timeout` — `limit_time_real_cron or None`. Значит, `0` у `limit_time_real_cron` даёт `None`, то есть watchdog для cron отключён, а `-1` — тот же `timeout` (903–904).
- **906**: `beat = 4` — мастер просыпается минимум раз в 4 секунды.
- **908–910**: три словаря `pid → Worker`: HTTP, cron и общий.

`start()` (строки 1074–1112) ставит обработчики сигналов и открывает **один** слушающий сокет, который потом наследуют все HTTP-воркеры:

```py
# odoo/service/server.py 1103-1112
else:
    # default
    family = socket.AF_INET
    if ':' in self.interface:
        family = socket.AF_INET6
    self.socket = socket.socket(family, socket.SOCK_STREAM)
    self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    self.socket.setblocking(0)
    self.socket.bind((self.interface, self.port))
    self.socket.listen(8 * self.population)
```

- Сокет неблокирующий, backlog — `8 * population`. Воркеры конкурируют за `accept()` на одном сокете, балансирует ядро ОС (в докстринге 891–894: «uses accept(2) as dispatching method»).
- Строки 1096–1102: при горячей перезагрузке сокет берётся из `ODOO_HTTP_SOCKET_FD`, при systemd socket activation — fd 3.

Главный цикл мастера:

```py
# odoo/service/server.py 1205-1236
def run(self, preload, stop):
    self.start()

    rc = preload_registries(preload)

    if stop:
        self.stop()
        return rc

    # Empty the cursor pool, we dont want them to be shared among forked workers.
    sql_db.close_all()

    if os.environ.get('ODOO_READY_SIGHUP_PID'):
        os.kill(int(os.environ.pop('ODOO_READY_SIGHUP_PID')), signal.SIGHUP)

    _logger.debug("Multiprocess starting")
    while True:
        try:
            #_logger.debug("Multiprocess beat (%s)",time.time())
            self.process_signals()
            self.process_zombie()
            self.process_timeout()
            self.process_spawn()
            self.sleep()
        except KeyboardInterrupt:
            _logger.debug("Multiprocess clean stop")
            self.stop()
            break
        except Exception as e:
            _logger.exception(e)
            self.stop(False)
            return -1
```

- **1208**: `preload_registries` выполняется **в мастере до fork**. Воркеры получают уже загруженный registry как копию памяти родителя (обычная семантика `fork`).
- **1215**: `sql_db.close_all()` — соединения с PostgreSQL нельзя делить между процессами, поэтому пул очищается до первого fork.
- **1217–1218**: сигнал старому мастеру, что новый поднялся (горячая перезагрузка, см. ниже).
- **1221–1228**: пять шагов цикла — сигналы → зомби → таймауты → дозапуск воркеров → сон.
- **1229–1236**: `KeyboardInterrupt` (его поднимает `process_signals`) → мягкая остановка; любое другое исключение → жёсткая `stop(False)` и код возврата -1.

### Сигналы: self-pipe и очередь

```py
# odoo/service/server.py 933-938
def signal_handler(self, sig, frame):
    if len(self.queue) < 5 or sig == signal.SIGCHLD:
        self.queue.append(sig)
        self.pipe_ping(self.pipe)
    else:
        _logger.warning("Dropping signal: %s", sig)
```

```py
# odoo/service/server.py 981-1002
def process_signals(self):
    while self.queue:
        sig = self.queue.popleft()
        if sig in [signal.SIGINT, signal.SIGTERM]:
            raise KeyboardInterrupt
        elif sig == signal.SIGHUP:
            # restart on kill -HUP
            global server_phoenix  # noqa: PLW0603
            server_phoenix = True
            raise KeyboardInterrupt
        elif sig == signal.SIGQUIT:
            # dump stacks on kill -3
            dumpstacks()
        elif sig in [signal.SIGUSR1, signal.SIGUSR2]:
            # log ormcache stats on kill -SIGUSR1 or kill -SIGUSR2
            log_ormcache_stats(sig)
        elif sig == signal.SIGTTIN:
            # increase number of workers
            self.population += 1
        elif sig == signal.SIGTTOU:
            # decrease number of workers
            self.population -= 1
```

- Обработчик сигнала только кладёт номер в очередь (не больше 5, `SIGCHLD` всегда) и пишет байт в pipe. Это будит `select()` в `sleep()`. Комментарий в `start()` (1075–1077) объясняет: Python не прерывает системный вызов с EINTR, поэтому нужен self-pipe.
- `SIGINT`/`SIGTERM` → остановка; `SIGHUP` → `server_phoenix = True` → горячая перезагрузка.
- `SIGTTIN`/`SIGTTOU` → ±1 к `population` на лету. При уменьшении `process_spawn` лишь перестаёт дозапускать воркеры, лишние никто не убивает: их станет меньше по мере естественной смерти (`limit_request`, память). Это вывод по коду.
- Ветки `SIGQUIT`/`SIGUSR1`/`SIGUSR2` в `process_signals` на практике не срабатывают: в `start()` для этих сигналов стоят прямые обработчики `dumpstacks` и `log_ormcache_stats` (1086–1088), а не `signal_handler`. Это тоже вывод по коду; результат тот же — стеки или статистика ormcache в логе.

### Зомби, таймауты, дозапуск

```py
# odoo/service/server.py 1004-1019
def process_zombie(self):
    # reap dead workers
    while True:
        try:
            wpid, status = os.waitpid(-1, os.WNOHANG)
            if not wpid:
                break
            if (status >> 8) == 3:
                msg = "Critial worker error (%s)"
                _logger.critical(msg, wpid)
                raise Exception(msg % wpid)
            self.worker_pop(wpid)
        except OSError as e:
            if e.errno == errno.ECHILD:
                break
            raise
```

- `waitpid(-1, WNOHANG)` забирает всех умерших детей, `worker_pop` снимает их с учёта. Вакантное место займёт новый воркер в `process_spawn`.
- **1011–1014**: код выхода 3 — «критическая ошибка воркера». Мастер поднимает исключение, и цикл `run()` останавливает **весь сервер**.

```py
# odoo/service/server.py 1021-1030
def process_timeout(self):
    now = time.time()
    for (pid, worker) in list(self.workers.items()):
        if worker.watchdog_timeout is not None and \
                (now - worker.watchdog_time) >= worker.watchdog_timeout:
            _logger.error("%s (%s) timeout after %ss",
                          worker.__class__.__name__,
                          pid,
                          worker.watchdog_timeout)
            self.worker_kill(pid, signal.SIGKILL)
```

```py
# odoo/service/server.py 1058-1069
def sleep(self):
    try:
        # map of fd -> worker
        fds = {w.watchdog_pipe[0]: w for w in self.workers.values()}
        fd_in = list(fds) + [self.pipe[0]]
        # check for ping or internal wakeups
        ready = select.select(fd_in, [], [], self.beat)
        # update worker watchdogs
        for fd in ready[0]:
            if fd in fds:
                fds[fd].watchdog_time = time.time()
            empty_pipe(fd)
```

Так работает watchdog `limit_time_real`:

- Воркер перед каждой единицей работы пишет байт в свой `watchdog_pipe` (раздел 6).
- Мастер в `sleep()` делает `select` по всем этим pipe и при чтении обновляет `watchdog_time` воркера (1066–1068).
- Если воркер молчит дольше `watchdog_timeout`, он получает `SIGKILL` (1030): без `finally`, без `rollback` на стороне Python (транзакцию откатит PostgreSQL, когда соединение оборвётся), без ответа клиенту.

```py
# odoo/service/server.py 1047-1056
if config['http_enable']:
    while len(self.workers_http) < self.population:
        check_registries()
        self.worker_spawn(WorkerHTTP, self.workers_http)
    if not self.long_polling_pid:
        check_registries()
        self.long_polling_spawn()
while len(self.workers_cron) < config['max_cron_threads']:
    check_registries()
    self.worker_spawn(WorkerCron, self.workers_cron)
```

- **1047–1050**: HTTP-воркеры дозапускаются до `population` (только при `http_enable`).
- **1051–1053**: если gevent-процесса нет, он запускается. Это отдельный **процесс через `subprocess.Popen`**, а не fork:

```py
# odoo/service/server.py 953-957
def long_polling_spawn(self):
    nargs = stripped_sys_argv()
    cmd = [sys.executable, sys.argv[0], 'gevent'] + nargs[1:]
    popen = subprocess.Popen(cmd)
    self.long_polling_pid = popen.pid
```

- `sys.argv[0] gevent <те же аргументы>`: срабатывает `patch_evented` из раздела 2, и `start()` выбирает `GeventServer`. `stripped_sys_argv()` (`odoo/tools/misc.py` 839) убирает из аргументов `-i/-u/--init/--update/-s/--save/--i18n-overwrite`, чтобы gevent-процесс не обновлял модули повторно.
- **1054–1056**: cron-воркеры — до `max_cron_threads`, независимо от HTTP.
- `check_registries()` (1036–1045) один раз, перед первым fork, вызывает `registry.check_signaling(cr)` для предзагруженных registry и закрывает курсоры.

Сам fork:

```py
# odoo/service/server.py 940-951
def worker_spawn(self, klass, workers_registry):
    self.generation += 1
    worker = klass(self)
    pid = os.fork()
    if pid != 0:
        worker.pid = pid
        self.workers[pid] = worker
        workers_registry[pid] = worker
        return worker
    else:
        worker.run()
        sys.exit(0)
```

- Родитель регистрирует `pid`, ребёнок выполняет `worker.run()` и завершается `sys.exit(0)`. Возврата в код мастера у ребёнка нет.

### Горячая перезагрузка (SIGHUP)

`stop()` при `server_phoenix` (1183–1193) вызывает `fork_and_reload()` (1114–1143). Родитель снимает `FD_CLOEXEC` со слушающего сокета, передаёт его номер в `ODOO_HTTP_SOCKET_FD` и делает `_reexec()`: новый мастер стартует с тем же сокетом, поэтому соединения не теряются. Форкнутый ребёнок (бывший мастер) до 60 секунд ждёт `SIGHUP` от нового мастера (строки 1217–1218), затем `stop_workers_gracefully()`: старым воркерам шлётся `SIGINT` (дорабатывают текущий запрос), gevent-процесс убивается `SIGKILL` (в коде `FIXME`, 1148–1151).

## 6. Worker: базовый цикл и лимиты

```py
# odoo/service/server.py 1240-1253
def __init__(self, multi):
    self.multi = multi
    self.watchdog_time = time.time()
    self.watchdog_pipe = multi.pipe_new()
    self.eintr_pipe = multi.pipe_new()
    self.wakeup_fd_r, self.wakeup_fd_w = self.eintr_pipe
    # Can be set to None if no watchdog is desired.
    self.watchdog_timeout = multi.timeout
    self.ppid = os.getpid()
    self.pid = None
    self.alive = True
    # should we rename into lifetime ?
    self.request_max = multi.limit_request
    self.request_count = 0
```

- Две пары pipe: `watchdog_pipe` (воркер → мастер, «я жив») и `eintr_pipe` (для `signal.set_wakeup_fd`, строка 1331).
- `watchdog_timeout = limit_time_real`, `request_max = limit_request`.

`run()` (1336–1350) запускает рабочий цикл в отдельном **daemon-потоке** и ждёт его через `join()`. Главный поток процесса остаётся свободным для обработчиков сигналов (в Python они всегда выполняются в главном потоке), а рабочий поток блокирует эти сигналы у себя (1353–1357).

```py
# odoo/service/server.py 1352-1368
def _runloop(self):
    signal.pthread_sigmask(signal.SIG_BLOCK, {
        signal.SIGXCPU,
        signal.SIGINT, signal.SIGQUIT,
        signal.SIGUSR1, signal.SIGUSR2,
    })
    try:
        while self.alive:
            self.check_limits()
            self.multi.pipe_ping(self.watchdog_pipe)
            self.sleep()
            if not self.alive:
                break
            self.process_work()
    except:
        _logger.exception("Worker %s (%s) Exception occurred, exiting...", self.__class__.__name__, self.pid)
        sys.exit(1)
```

- Порядок важен: **проверка лимитов → пинг watchdog → сон до события → одна единица работы**. Лимиты проверяются только **между** запросами. Watchdog обновляется только перед запросом, поэтому `limit_time_real` фактически ограничивает длительность одного запроса (плюс не больше `beat` секунд ожидания в `sleep`).

```py
# odoo/service/server.py 1283-1304
def check_limits(self):
    # If our parent changed suicide
    if self.ppid != os.getppid():
        _logger.info("Worker (%s) Parent changed", self.pid)
        self.alive = False
    # check for lifetime
    if self.request_count >= self.request_max:
        _logger.info("Worker (%d) max request (%s) reached.", self.pid, self.request_count)
        self.alive = False
    # Reset the worker if it consumes too much memory (e.g. caused by a memory leak).
    memory = memory_info(psutil.Process(os.getpid()))
    if config['limit_memory_soft'] and memory > config['limit_memory_soft']:
        _logger.info('Worker (%d) virtual memory limit (%s) reached.', self.pid, memory)
        self.alive = False      # Commit suicide after the request.

    set_limit_memory_hard()

    # update RLIMIT_CPU so limit_time_cpu applies per unit of work
    r = resource.getrusage(resource.RUSAGE_SELF)
    cpu_time = r.ru_utime + r.ru_stime
    soft, hard = resource.getrlimit(resource.RLIMIT_CPU)
    resource.setrlimit(resource.RLIMIT_CPU, (int(cpu_time + config['limit_time_cpu']), hard))
```

- **1285–1287**: мастер умер (сменился родитель) → воркер завершается.
- **1289–1291**: `limit_request` → мягкое завершение. Это защита от утечек памяти.
- **1293–1296**: `limit_memory_soft` по `memory_info()`, а это `vms` на Linux (`odoo/tools/osutil.py` 79–87; только на macOS — `rss`). Воркер не обрывает запрос, а выходит **после** него.
- **1298**: `limit_memory_hard` → `RLIMIT_AS` (`set_limit_memory_hard`, 78–88): ядро не даст выделить больше, внутри запроса будет `MemoryError`.
- **1300–1304**: `RLIMIT_CPU` = уже потраченное CPU-время + `limit_time_cpu`. Лимит «скользящий» и действует на одну единицу работы. При превышении ядро шлёт `SIGXCPU`:

```py
# odoo/service/server.py 1267-1272
def signal_time_expired_handler(self, n, stack):
    # TODO: print actual RUSAGE_SELF (since last check_limits) instead of
    #       just repeating the config setting
    _logger.info('Worker (%d) CPU time limit (%s) reached.', self.pid, config['limit_time_cpu'])
    # We dont suicide in such case
    raise Exception('CPU time limit exceeded.')
```

- Исключение поднимается в главном потоке, который ждёт в `t.join()`. По коду оно попадает в `except Exception` метода `run()` (1347–1350): лог «Exception occurred, exiting...» и `sys.exit(1)`. Мастер увидит это в `process_zombie` и запустит замену. Комментарий «We dont suicide in such case» относится к тому, что `os._exit` здесь не вызывается, как в `ThreadedServer.signal_handler` (488–491). Это вывод по чтению кода, запуском я его не проверял.

## 7. WorkerHTTP и WorkerCron

```py
# odoo/service/server.py 1401-1411
def process_work(self):
    try:
        client, addr = self.multi.socket.accept()
        self.process_request(client, addr)
    except socket.error as e:
        if e.errno not in (errno.EAGAIN, errno.ECONNABORTED):
            raise

def start(self):
    Worker.start(self)
    self.server = BaseWSGIServerNoBind(self.multi.app)
```

- `sleep()` базового класса ждёт в `select` на **общем** слушающем сокете (1276). Когда приходит соединение, все спящие воркеры могут проснуться, но `accept()` получит только один; остальные получат `EAGAIN` (1406), это нормально.
- Запрос обслуживает `BaseWSGIServerNoBind` — werkzeug-сервер без собственного сокета (114–126), с обработчиком `CommonRequestHandler`. Один воркер — **один запрос за раз**.
- `process_request` (1383–1399): клиентскому сокету ставится таймаут `ODOO_HTTP_SOCKET_TIMEOUT` (по умолчанию 2 секунды, 1380–1381). Медленных клиентов должен буферизовать reverse proxy, иначе они держат воркер.

```py
# odoo/service/server.py 1416-1419
def __init__(self, multi):
    super(WorkerCron, self).__init__(multi)
    self.alive_time = time.monotonic()
    self.watchdog_timeout = multi.cron_timeout  # Use a distinct value for CRON Worker
```

```py
# odoo/service/server.py 1488-1502
def start(self):
    os.nice(10)     # mommy always told me to be nice with others...
    super().start()
    if self.multi.socket:
        self.multi.socket.close()
    if registries_size := os.environ.get('ODOO_REGISTRY_LRU_SIZE_CRON'):
        Registry.registries.count = int(registries_size)

    dbconn = sql_db.db_connect('postgres')
    self.dbcursor = dbconn.cursor()
    # LISTEN / NOTIFY doesn't work in recovery mode
    self.dbcursor.execute("SELECT pg_is_in_recovery()")
    in_recovery = self.dbcursor.fetchone()[0]
    if not in_recovery:
        self.dbcursor.execute("LISTEN cron_trigger")
```

- **1489**: `os.nice(10)` — cron-воркеры получают пониженный приоритет CPU.
- **1491–1492**: cron-воркер закрывает унаследованный HTTP-сокет, запросы он не принимает.
- **1496–1502**: собственное соединение к базе `postgres` и `LISTEN cron_trigger`, кроме реплики в режиме recovery.

```py
# odoo/service/server.py 1469-1480
# pop the leftmost element (because notified databases appear first)
db_name = self.db_queue.popleft()
self.setproctitle(db_name)

from odoo.addons.base.models.ir_cron import IrCron  # noqa: PLC0415
IrCron._process_jobs(db_name)

# dont keep cursors in multi database mode
if self.db_count > 1:
    sql_db.close_db(db_name)

self.request_count += 1
```

- За один `process_work` — **одна база**. Сначала идут базы из `NOTIFY` (1452–1465), `request_count` растёт на каждую базу, поэтому `limit_request` для cron-воркера — это число обработанных баз (с ошибкой в логе, если баз больше лимита, 1481–1486).
- `WorkerCron.sleep()` (1425–1439) спит до `SLEEP_INTERVAL + pid % 10` секунд (эффект «хора», чтобы воркеры не просыпались одновременно) или до `NOTIFY` на соединении.
- `watchdog_timeout = cron_timeout` (1419): долгий cron в prefork убивается `SIGKILL` по `limit_time_real_cron`.

## 8. GeventServer: зачем отдельный порт

Websocket — это долгоживущее соединение. В prefork один `WorkerHTTP` = один запрос, поэтому каждый открытый вкладкой websocket занимал бы воркер целиком (и был бы убит watchdog-ом через `limit_time_real`). Поэтому есть отдельный однопроцессный сервер на greenlet-ах:

```py
# odoo/service/server.py 776-794
class GeventServer(CommonServer):
    def __init__(self, app):
        super(GeventServer, self).__init__(app)
        self.port = config['gevent_port']
        self.httpd = None

    def process_limits(self):
        restart = False
        if self.ppid != os.getppid():
            _logger.warning("Gevent Parent changed: %s", self.pid)
            restart = True
        memory = memory_info(psutil.Process(self.pid))
        limit_memory_soft = config['limit_memory_soft_gevent'] or config['limit_memory_soft']
        if limit_memory_soft and memory > limit_memory_soft:
            _logger.warning('Gevent virtual memory limit reached: %s', memory)
            restart = True
        if restart:
            # suicide !!
            os.kill(self.pid, signal.SIGTERM)
```

```py
# odoo/service/server.py 865-871
self.httpd = WSGIServer(
    (self.interface, self.port), self.app,
    log=logging.getLogger('longpolling'),
    error_log=logging.getLogger('longpolling'),
    handler_class=ProxyHandler,
)
_logger.info('Evented Service (longpolling) running on %s:%s', self.interface, self.port)
```

- **779**: слушает `gevent_port` (8072), а не `http_port`.
- **782–794**: из лимитов есть только «родитель сменился» и `limit_memory_soft_gevent`/`limit_memory_soft` — тогда `SIGTERM` самому себе. Watchdog по времени нет: для websocket он не имеет смысла.
- **865–870**: `gevent.pywsgi.WSGIServer` с тем же `odoo.http.root`. `ProxyHandler.get_environ` (844–855) кладёт сокет в `environ['socket']`.

Почему websocket не работает на 8069 в prefork, видно в `addons/bus/websocket.py`:

```py
# addons/bus/websocket.py 1019-1037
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
    # Save the session, as the WebSocket authentication reads it back
    # from disk. Marking it dirty would resend the session_id cookie.
    if request.session.can_save:
        root.session_store.save(request.session)
    return response
except KeyError as exc:
    raise RuntimeError(
        f"Couldn't bind the websocket. Is the connection opened on the evented port ({config['gevent_port']})?"
    ) from exc
```

- **1021**: websocket забирает сырой TCP-сокет из `environ['socket']`. Его кладут только `RequestHandler` (потоковый сервер, 207–211) и `ProxyHandler` (gevent). `WorkerHTTP` использует `CommonRequestHandler`, который `socket` в environ не кладёт.
- **1034–1037**: отсюда `KeyError` → `RuntimeError("Couldn't bind the websocket. Is the connection opened on the evented port (8072)?")`.

Отсюда требование документации по деплою: в multi-processing режиме прокси должен направлять пути `/websocket` на порт `--gevent-port`, а Odoo запускается с `--proxy-mode`. Пример nginx из `deploy.rst`:

```bash
upstream odoochat {
  server 127.0.0.1:8072;
}
location /websocket {
  proxy_pass http://odoochat;
  proxy_set_header Upgrade $http_upgrade;
  proxy_set_header Connection $connection_upgrade;
}
```

::: warning
**Ловушки, которые следуют прямо из кода.** (1) Глобальный dict «кэш» в Python-модуле в prefork — это N независимых копий, по одной на воркер, которые к тому же сбрасываются при каждом перезапуске воркера. (2) Долгий отчёт в HTTP-запросе убивается `SIGKILL` без `except`/`finally` — длинные операции переносите в cron или очередь. (3) `limit_memory_*` — это VMS, поэтому «400 МБ RSS» может уже упереться в soft-лимит. (4) `--workers 0` на проде означает один процесс под GIL, при котором превышение `limit_time_real` перезапускает весь сервер.
:::

## 9. Краткое резюме механики

- **Выбор**: `odoo-bin gevent` → `GeventServer`; `workers > 0` → `PreforkServer` (только POSIX); иначе `ThreadedServer` (+ `M_ARENA_MAX=2`).
- **ThreadedServer**: поток на запрос, cron-потоки, websocket на основном порту. Лимиты «виртуальные»: превышение → `SIGHUP` себе → перезапуск всего процесса через `execve`.
- **PreforkServer (мастер)**: один слушающий сокет, `preload_registries` до fork; цикл `process_signals → process_zombie → process_timeout → process_spawn → sleep(beat=4)`; self-pipe для сигналов; `SIGTTIN`/`SIGTTOU` меняют `population`; `SIGHUP` — перезагрузка без потери сокета.
- **Worker**: `check_limits → ping watchdog → sleep → process_work`. Мягкие лимиты (`limit_request`, `limit_memory_soft`, смена родителя) — выход после запроса. Жёсткие: `RLIMIT_AS` (`limit_memory_hard`), `RLIMIT_CPU` (`limit_time_cpu` → `SIGXCPU`), `SIGKILL` от мастера (`limit_time_real`).
- **WorkerHTTP**: `accept()` на общем сокете, один запрос за раз. **WorkerCron**: `nice 10`, `LISTEN cron_trigger`, одна база за итерацию, свой таймаут `limit_time_real_cron`.
- **GeventServer**: отдельный процесс (`Popen`) на `gevent_port`, только для websocket. Без него в prefork bus и Discuss не работают.

| Лимит | ThreadedServer | PreforkServer |
| --- | --- | --- |
| `limit_time_real` | проверка раз в 60 с → рестарт процесса | watchdog → `SIGKILL` воркера |
| `limit_time_cpu` | не применяется (по коду) | `RLIMIT_CPU` → `SIGXCPU` |
| `limit_memory_soft` | память всего процесса → рестарт | воркер выходит после запроса |
| `limit_memory_hard` | `RLIMIT_AS` на весь процесс | `RLIMIT_AS` на воркер |
| `limit_request` | нет | воркер выходит после N запросов |

## 10. Практическое задание (локальный Odoo 19)

1. Запустите Odoo 19 в prefork с жёсткими лимитами, чтобы их было легко увидеть:

```bash
./odoo-bin -c odoo.conf -d lab1 --workers 2 --max-cron-threads 1 \
  --limit-time-real 15 --limit-time-cpu 10 --limit-request 20 \
  --log-handler odoo.service.server:DEBUG
```

2. Посмотрите дерево процессов и названия (`setproctitle`, строка 1256; нужен пакет `setproctitle`):

```bash
ps -eo pid,ppid,ni,cmd --forest | grep -E 'odoo|gevent' | grep -v grep
ss -ltnp | grep -E ':(8069|8072)'
```

Найдите мастер, 2 `WorkerHTTP`, 1 `WorkerCron` (с каким `NI` и почему?) и gevent-процесс (как выглядит его командная строка и кто его родитель?).

3. Создайте модуль `x_proc_lab` с тремя маршрутами:

```py
# x_proc_lab/controllers/main.py
import os
import time

from odoo import http

class ProcLab(http.Controller):

    @http.route('/lab/pid', type='http', auth='none')
    def pid(self):
        return f"pid={os.getpid()} ppid={os.getppid()}"

    @http.route('/lab/sleep', type='http', auth='none')
    def sleep(self, s='30'):
        time.sleep(int(s))          # реальное время, CPU почти не тратится
        return "slept"

    @http.route('/lab/burn', type='http', auth='none')
    def burn(self):
        while True:                 # чистый CPU
            pass
```

4. Вызовите `/lab/pid` 25 раз подряд (`for i in $(seq 25); do curl -s localhost:8069/lab/pid; echo; done`). Когда и почему сменились pid? Найдите в логе строку `max request` (строка 1290).
5. Вызовите `/lab/sleep?s=30` и `/lab/burn`. Что увидит `curl`, какие строки появятся в логе (`timeout after` или `CPU time limit`), какой лимит сработает первым для каждого маршрута и почему? Сверьте с разделами 5 и 6.
6. Отправьте мастеру `kill -TTIN <pid>`, а через минуту `kill -TTOU <pid>` два раза. Сколько `WorkerHTTP` в `ps` после каждого шага? Объясните по `process_spawn`. Затем `kill -HUP <pid>`: сменился ли pid мастера, оборвались ли соединения?
7. Перезапустите с `--workers 0` и повторите шаги 4–5. Что происходит при `/lab/sleep?s=30` с `--limit-time-real 15` и с другим запросом, отправленным параллельно?
8. В prefork откройте веб-клиент на `http://localhost:8069` и найдите в логе ошибку websocket (раздел 8). Затем поставьте перед Odoo nginx (или Caddy) с проксированием `/websocket` на 8072 и убедитесь, что ошибка пропала.

Зафиксируйте таблицу «эксперимент → что увидели в ps/логе → функция и строка кода, которая это объясняет».

## 11. Вопросы экспертного уровня

1. На проде `workers = 8`, `limit_time_real = 120`. Бухгалтер запускает отчёт, который идёт 3 минуты. Опишите по шагам, что произойдёт в мастере и в воркере (функции и строки), что увидит пользователь, что станет с транзакцией и с записями, которые отчёт уже успел «создать». Почему увеличить `limit_time_real` до 600 — плохое решение, и какие есть правильные варианты?
2. Сервер: 4 ядра, 8 ГБ RAM, 60 одновременных пользователей. По правилам из `deploy.rst` (`#CPU * 2 + 1`, «1 worker \~= 6 users», 150 МБ / 1 ГБ на лёгкий / тяжёлый воркер) рассчитайте `workers`, `max_cron_threads`, `limit_memory_soft/hard`. Учтите, что лимиты считаются по VMS (`memory_info`), а gevent-процесс и cron-воркеры тоже потребляют память и соединения с PostgreSQL (`db_maxconn` на процесс). Сколько соединений с БД может открыть такой инстанс в худшем случае?
3. В модуле есть `_CACHE = {}` на уровне Python-модуля, который заполняется в контроллере и сбрасывается в `write()` модели. В `--workers 0` всё работает, в `--workers 4` пользователи видят устаревшие данные. Объясните, почему (fork, копии памяти, `limit_request`, `limit_memory_soft`), и предложите корректную замену с учётом того, что Odoo уже использует для инвалидации между процессами (`registry.check_signaling`, строка 1042, — механизм signaling registry и кэшей).
4. Почему `PreforkServer` запускает gevent-сервер через `subprocess.Popen` с аргументом `gevent`, а не через `os.fork()`, как HTTP- и cron-воркеры? Подсказка: что делает `gevent.monkey.patch_all()` и когда его нужно вызывать (`odoo/_monkeypatches/site.py`); что было бы с уже открытыми сокетами, потоками и загруженным registry после fork. Почему из аргументов вырезаются `-u`/`-i`?
5. `limit_time_real_cron`: чем отличаются значения -1, 0 и 900 для `PreforkServer` (строки 902–904, 1419) и для `ThreadedServer` (строки 526–528)? Cron-задача обрабатывает 50 000 записей и работает 20 минут. Что произойдёт при значениях по умолчанию в каждом из режимов, и как такую задачу правильно разбить (заглядывая в следующий урок про `ir.cron`)?

::: tip
Следующая тема модуля 7: `ir.cron` изнутри — `IrCron._process_jobs`, захват задачи через `_acquire_one_job` (`FOR NO KEY UPDATE SKIP LOCKED`), `ir.cron.trigger` и `NOTIFY cron_trigger`.
:::
