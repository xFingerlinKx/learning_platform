---
title: 'ir.cron изнутри: SKIP LOCKED, _run_job, _commit_progress и cron_trigger'
slug: ir-cron-internals
direction: odoo-technical
module: processes
order: 20
level: advanced
kind: lesson
est_minutes: 22
summary: 'Как Odoo 19 запускает cron: захват задачи через SKIP LOCKED, _run_job, _commit_progress для пакетной обработки, ir.cron.trigger и NOTIFY cron_trigger.'
outcomes:
- 'Модель ir.cron: серверное действие с расписанием'
- 'Кто вызывает cron: поток или процесс'
- '_process_jobs: проверки перед работой'
- Что значит «задача готова»
prerequisites: []
tags:
- processes
- cron
- postgresql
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
**Модуль 7 · Урок 39** · \~20–25 минут чтения · модуль 7 «Процессная модель: воркеры, cron, очереди, bus». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/addons/base/models/ir_cron.py`, `odoo/addons/base/models/ir_autovacuum.py`, `odoo/addons/base/data/ir_cron_data.xml`, `odoo/service/server.py`. Номера строк даны по коммиту `5246d0eb` (17.12.2026, 01:37 по Минску). Если что-то выведено только из чтения кода и не проверено запуском, это сказано прямо.
:::

::: tip
Ответов на уроки 1–38 пока нет, поэтому идём по плану. В уроке 38 мы видели, **где** живёт cron: daemon-потоки `cron_thread` в `ThreadedServer` и процессы `WorkerCron` в prefork. Сегодня разбираем, **что** они делают с каждой базой: как выбирается готовая задача, почему два воркера не берут одну и ту же задачу, как работает API прогресса 19.0 (`_commit_progress`), почему задача «падает» после трёх таймаутов и как `_trigger()` будит воркеры через `NOTIFY`.
:::

## 1. Тема и зачем она нужна

Почти в каждом крупном проекте есть свои cron-задачи: синхронизация с внешними системами, пересчёт остатков, рассылки, очистка. И почти в каждом крупном проекте с ними случаются одни и те же аварии:

- Задача на 200 000 записей убивается по `limit_time_real_cron`, транзакция откатывается целиком, и на следующем запуске всё начинается с нуля. Через несколько запусков задача молча становится `active = False`.
- Пользователь пытается поменять интервал в «Scheduled Actions» и получает «This cron task is currently being executed and may not be modified».
- Код вызывает `self.env.ref('my_module.my_cron')._trigger()`, а задача стартует только через минуту или не стартует вовсе.
- Две копии задачи (два воркера или два сервера на одной базе) — бывает ли так и почему Odoo этого не допускает.

Ответы на всё это лежат в одном файле: `odoo/addons/base/models/ir_cron.py` (933 строки в 19.0). В нём три модели: `ir.cron`, `ir.cron.trigger` и `ir.cron.progress`.

## 2. Модель ir.cron: серверное действие с расписанием

```py
# odoo/addons/base/models/ir_cron.py 104-122
_inherits = {'ir.actions.server': 'ir_actions_server_id'}

ir_actions_server_id = fields.Many2one(
    'ir.actions.server', 'Server action', index=True,
    delegate=True, ondelete='restrict', required=True)
cron_name = fields.Char('Name', compute='_compute_cron_name', store=True)
user_id = fields.Many2one('res.users', string='Scheduler User', default=lambda self: self.env.user, required=True)
active = fields.Boolean(default=True)
interval_number = fields.Integer(default=1, help="Repeat every x.", required=True, aggregator='avg')
interval_type = fields.Selection([('minutes', 'Minutes'),
                                  ('hours', 'Hours'),
                                  ('days', 'Days'),
                                  ('weeks', 'Weeks'),
                                  ('months', 'Months')], string='Interval Unit', default='months', required=True)
nextcall = fields.Datetime(string='Next Execution Date', required=True, default=fields.Datetime.now, help="Next planned execution date for this job.")
lastcall = fields.Datetime(string='Last Execution Date', help="Previous time the cron ran successfully, provided to the job through the context on the `lastcall` key")
priority = fields.Integer(default=5, aggregator=None, help='The priority of the job, as an integer: 0 means higher priority, 10 means lower priority.')
failure_count = fields.Integer(default=0, help="The number of consecutive failures of this job. It is automatically reset on success.")
first_failure_date = fields.Datetime(string='First Failure Date', help="The first time the cron failed. It is automatically reset on success.")
```

Построчно:

- `_inherits = {'ir.actions.server': ...}` и `delegate=True`: cron — это **делегирующее наследование** (урок 3). Поля `name`, `model_id`, `state`, `code` физически лежат в `ir_act_server`, а в `ir_cron` только ссылка. Поэтому в XML (`ir_cron_data.xml`) у cron есть `<field name="code">model._run_vacuum_cleaner()</field>`: это поле серверного действия.
- `cron_name` — хранимый compute от `ir_actions_server_id.name` с `lang='en_US'` (строки 129–132). Ниже Odoo читает `ir_cron` «сырым» `SELECT *` без ORM и пишет `job['cron_name']` во все строки лога, а `name` живёт в `ir_act_server`. Хранимое английское имя прямо в строке `ir_cron` решает обе задачи (это мой вывод из кода, отдельного комментария об этом нет).
- `user_id` — **от чьего имени** выполняется код. Это важно для безопасности (см. раздел 7).
- `nextcall` / `lastcall` — план и факт. `lastcall` попадает в контекст задачи (`'lastcall'` в `_run_job`), его удобно использовать для инкрементальной синхронизации.
- `priority`, `failure_count`, `first_failure_date` — участвуют в порядке выбора и в автоотключении.

Ещё одна деталь в `create` (строка 137): `vals['usage'] = 'ir_cron'` — у серверного действия ставится признак использования, чтобы оно не путалось с обычными действиями.

## 3. Кто вызывает cron: поток или процесс

В уроке 38 мы остановились на том, что cron-воркер слушает канал `cron_trigger`. Вот что он делает, когда просыпается. Список баз:

```py
# odoo/service/server.py 99-100
def cron_database_list():
    return config['db_name'] or list_dbs(True)
```

Если задан `db_name` (`-d` / `--database`, можно несколько через запятую), cron работает только с этими базами. Иначе — со всеми базами, которые видит `list_dbs(True)` (с учётом `dbfilter`; подробности `list_dbs` в этом уроке не проверял).

**ThreadedServer** (`--workers 0`), поток `cron_thread`:

```py
# odoo/service/server.py 583-611
notified = OrderedSet(
    notif.payload
    for notif in pg_conn.notifies
    if notif.channel == 'cron_trigger'
)
pg_conn.notifies.clear()  # free resources

if time.time() - SLEEP_INTERVAL > check_all_time:
    # check all databases
    # last time we checked them was `now - SLEEP_INTERVAL`
    check_all_time = time.time()
    # process notified databases first, then the other ones
    all_db_names = OrderedSet(cron_database_list())
    db_names = [
        *(db for db in notified if db in all_db_names),
        *(db for db in all_db_names if db not in notified),
    ]
else:
    # restrict to notified databases only
    db_names = notified.intersection(all_db_names)
    if not db_names:
        continue

_logger.debug('cron%d polling for jobs (notified: %s)', number, notified)
for db_name in db_names:
    thread = threading.current_thread()
    thread.start_time = time.time()
    try:
        IrCron._process_jobs(db_name)
```

- Уведомления `NOTIFY cron_trigger, '<имя базы>'` собираются в `notified`.
- Раз в `SLEEP_INTERVAL` (60 с, строка 68) поток обходит **все** базы, уведомлённые идут первыми. Между полными обходами он обрабатывает **только** уведомлённые базы.
- `IrCron._process_jobs(db_name)` — точка входа в модель. Обратите внимание: это **staticmethod**, который вызывается на голом классе, без registry и без environment. Сначала нужно понять, есть ли вообще работа, и только потом поднимать registry.

**PreforkServer**, процесс `WorkerCron`:

```py
# odoo/service/server.py 1448-1474
def process_work(self):
    """Process a single database."""
    _logger.debug("WorkerCron (%s) polling for jobs", self.pid)

    if not self.db_queue:
        # list databases
        db_names = OrderedSet(cron_database_list())
        pg_conn = self.dbcursor._cnx
        notified = OrderedSet(
            notif.payload
            for notif in pg_conn.notifies
            if notif.channel == 'cron_trigger'
        )
        pg_conn.notifies.clear()  # free resources
        # add notified databases (in order) first in the queue
        self.db_queue.extend(db for db in notified if db in db_names)
        self.db_queue.extend(db for db in db_names if db not in notified)
        self.db_count = len(self.db_queue)
        if not self.db_count:
            return

    # pop the leftmost element (because notified databases appear first)
    db_name = self.db_queue.popleft()
    self.setproctitle(db_name)

    from odoo.addons.base.models.ir_cron import IrCron  # noqa: PLC0415
    IrCron._process_jobs(db_name)
```

Та же логика, но одна база за вызов `process_work` (очередь `db_queue`): мастер-цикл воркера между базами успевает проверить лимиты (`check_limits` из урока 38). Если баз больше одной, после каждой вызывается `sql_db.close_db(db_name)`, чтобы не держать соединения.

## 4. \_process\_jobs: проверки перед работой

```py
# odoo/addons/base/models/ir_cron.py 186-199
@staticmethod
def _process_jobs(db_name: str) -> None:
    """ Execute every job ready to be run on this database. """
    try:
        db = sql_db.db_connect(db_name)
        threading.current_thread().dbname = db_name
        with db.cursor() as cron_cr:
            cls = IrCron
            cls._check_version(cron_cr)
            jobs = cls._get_all_ready_jobs(cron_cr)
            if not jobs:
                return
            cls._check_modules_state(cron_cr, jobs)
            cls._process_jobs_loop(cron_cr, job_ids=[job['id'] for job in jobs])
```

1. `sql_db.db_connect(db_name)` и **один** курсор `cron_cr` на всю обработку базы. Этот курсор держит блокировки задач (раздел 6).
2. `_check_version` (строки 241–252) сравнивает `latest_version` модуля `base` в базе с версией кода. Если база не обновлена под текущий код, получаем `BadVersion` и предупреждение «Skipping database ... as its base version is not ...». Классическая ситуация после обновления кода без `-u base`.
3. `_get_all_ready_jobs` — список готовых задач (раздел 5). Если задач нет, выходим, **не загружая registry**.
4. `_check_modules_state` (строки 255–281): если в `ir_module_module` есть модули в состоянии `to install`/`to upgrade`/`to remove`, cron не работает (`BadModuleState`). Но если самая старая готовая задача ждёт дольше `MAX_FAIL_TIME` (5 часов), Odoo считает состояние модулей «зомби» и вызывает `reset_modules_state`. Это объясняет загадочное «cron не работал полдня после неудачного обновления, а потом сам ожил».
5. `_process_jobs_loop` — обработка по одной задаче.

Все остальные исключения ловятся и пишутся как `Exception in cron:`, кроме `psycopg2.ProgrammingError`: ошибка SQL пробрасывается наверх.

## 5. Что значит «задача готова»

```py
# odoo/addons/base/models/ir_cron.py 283-305
@staticmethod
def _get_ready_sql_condition(cr: BaseCursor) -> SQL:
    return SQL("""
        active IS TRUE
        AND (nextcall <= %(now)s
            OR id IN (
                SELECT cron_id
                FROM ir_cron_trigger
                WHERE call_at <= %(now)s
            )
        )
    """, now=cr.now())

@staticmethod
def _get_all_ready_jobs(cr: BaseCursor) -> list[dict]:
    """ Return a list of all jobs that are ready to be executed """
    cr.execute(SQL("""
        SELECT *
        FROM ir_cron
        WHERE %s
        ORDER BY failure_count, priority, id
    """, IrCron._get_ready_sql_condition(cr)))
    return cr.dictfetchall()
```

Задача готова, если она активна **и** выполнено одно из двух: `nextcall` уже наступил **или** для неё есть триггер в `ir_cron_trigger` с `call_at <= now`. Значит, у cron два независимых источника расписания: регулярный интервал через `nextcall` и разовые триггеры через `_trigger()`.

`cr.now()` — время начала транзакции (момент, когда транзакция взяла время у PostgreSQL), а не `datetime.now()` Python. Порядок `ORDER BY failure_count, priority, id`: сначала «здоровые» задачи, потом по приоритету (0 — самый высокий), потом по id. Падающая задача уходит в конец очереди и не мешает остальным.

## 6. \_acquire\_one\_job: SKIP LOCKED и «одна задача — один воркер»

Цикл по готовым задачам:

```py
# odoo/addons/base/models/ir_cron.py 222-237
db_name = cron_cr.dbname
for job_id in job_ids:
    try:
        job = IrCron._acquire_one_job(cron_cr, job_id)
    except psycopg2.extensions.TransactionRollbackError:
        cron_cr.rollback()
        _logger.debug("job %s has been processed by another worker, skip", job_id)
        continue
    if not job:
        _logger.debug("job %s is being processed by another worker, skip", job_id)
        continue
    _logger.debug("job %s acquired", job_id)
    # take into account overridings of _process_job() on that database
    registry = Registry(db_name).check_signaling()
    registry[IrCron._name]._process_job(cron_cr, job)
    cron_cr.commit()
```

Сам захват:

```py
# odoo/addons/base/models/ir_cron.py 350-366
where_clause = SQL("id = %s", job_id)
if not include_not_ready:
    where_clause = SQL("%s AND %s", where_clause, IrCron._get_ready_sql_condition(cr))
query = SQL("""
    WITH last_cron_progress AS (
        SELECT id as progress_id, cron_id, timed_out_counter, done, remaining
        FROM ir_cron_progress
        WHERE cron_id = %(cron_id)s
        ORDER BY id DESC
        LIMIT 1
    )
    SELECT *
    FROM ir_cron
    LEFT JOIN last_cron_progress lcp ON lcp.cron_id = ir_cron.id
    WHERE %(where)s
    FOR NO KEY UPDATE SKIP LOCKED
""", cron_id=job_id, where=where_clause)
```

Что происходит:

- Условие готовности проверяется **ещё раз** под блокировкой (`include_not_ready=False`). Пока этот воркер составлял список, другой мог уже выполнить задачу и сдвинуть `nextcall`. Тогда строка не пройдёт `WHERE`, и задача будет пропущена (условие (ii) в комментарии, строки 333–337).
- `FOR NO KEY UPDATE SKIP LOCKED`: строку `ir_cron` блокирует первый воркер, остальные её **не ждут, а пропускают** (`SKIP LOCKED`) и получают пустой результат, то есть `None` и «job is being processed by another worker». Так работают несколько воркеров, несколько серверов на одной базе и ручной запуск.
- Почему `NO KEY UPDATE`, а не `UPDATE`: комментарий в строках 339–346. `FOR UPDATE` конфликтует и с `KEY SHARE`, которую PostgreSQL берёт при вставке строки с внешним ключом на `ir_cron`. Тогда `INSERT INTO ir_cron_progress / ir_cron_trigger` (у обеих FK на `ir_cron`) **из транзакции самой задачи** ждал бы блокировку, которую держит `cron_cr` того же воркера. Получился бы самоблок (это мой вывод из комментария, запуском не проверял). Cron-задачи, пока они выполняются, не удаляются, поэтому слабой блокировки достаточно.
- `TransactionRollbackError`: при повторяемом чтении (Odoo открывает курсоры в `REPEATABLE READ`, урок 35) строка, изменённая и закоммиченная другим воркером после начала нашей транзакции, даёт ошибку сериализации. Это нормально: rollback и следующая задача.
- `LEFT JOIN last_cron_progress`: к задаче подтягивается **последняя** запись `ir_cron_progress` (`done`, `remaining`, `timed_out_counter`). Это «память» о прошлом запуске, в том числе о запуске, который был убит.
- После `_process_job` идёт `cron_cr.commit()`, и только он снимает блокировку. Блокировка держится **всё время выполнения задачи**.
- `Registry(db_name).check_signaling()`: registry поднимается только здесь, когда задача уже захвачена. `_process_job` вызывается через registry, поэтому переопределения в модулях базы учитываются (комментарий в строке 234).

Следствие для UI: `write` и `unlink` у `ir.cron` сначала пытаются взять ту же блокировку:

```py
# odoo/addons/base/models/ir_cron.py 697-708
def write(self, vals):
    try:
        self.lock_for_update(allow_referencing=True)
    except LockError:
        raise UserError(self.env._(
            "Record cannot be modified right now: "
            "This cron task is currently being executed and may not be modified "
            "Please try again in a few minutes"
        )) from None
    if ('nextcall' in vals or vals.get('active')) and os.getenv('ODOO_NOTIFY_CRON_CHANGES'):
        self.env.cr.postcommit.add(self._notifydb)
    return super().write(vals)
```

`lock_for_update(allow_referencing=True)` не может взять строку, которую держит работающий воркер, и пользователь получает `UserError` «currently being executed». Если упираетесь в это при деплое (например, в миграции меняете `interval_number` у долгой задачи), это не баг: задача сейчас выполняется. (Как именно `lock_for_update` строит свой запрос, в этом уроке не разбирал; по поведению — это неблокирующий захват строки.)

## 7. \_process\_job: статус, таймауты и перепланирование

```py
# odoo/addons/base/models/ir_cron.py 426-455
env = api.Environment(cron_cr, job['user_id'], {})
ir_cron = env[cls._name]

ir_cron._clear_schedule(job)
failed_by_timeout = (
    job['timed_out_counter'] >= CONSECUTIVE_TIMEOUT_FOR_FAILURE
    and not job['done']
)

if not failed_by_timeout:
    status = cls._run_job(job)
else:
    status = CompletionStatus.FAILED
    cron_cr.execute("""
        UPDATE ir_cron_progress
        SET timed_out_counter = 0
        WHERE id = %s
    """, (job['progress_id'],))
    _logger.error("Job %r (%s) timed out", job['cron_name'], job['id'])

ir_cron._update_failure_count(job, status)

if status in (CompletionStatus.FULLY_DONE, CompletionStatus.FAILED):
    ir_cron._reschedule_later(job)
elif status == CompletionStatus.PARTIALLY_DONE:
    ir_cron._reschedule_asap(job)
    if os.getenv('ODOO_NOTIFY_CRON_CHANGES'):
        cron_cr.postcommit.add(ir_cron._notifydb)  # See: `_notifydb`
else:
    raise RuntimeError(f"unreachable {status=}")
```

Построчно:

- `api.Environment(cron_cr, job['user_id'], {})`: environment на **курсоре блокировки** от имени `user_id` задачи, без `su`. Этим env Odoo только пишет служебные данные (`_clear_schedule`, `_update_failure_count`, перепланирование) сырым SQL.
- `_clear_schedule` (строки 625–632): удаляет все триггеры с `call_at <= now` **до** запуска. Триггер, созданный во время выполнения задачи, останется, и задача выполнится ещё раз.
- `failed_by_timeout`: если в последней записи прогресса `timed_out_counter >= 3` (`CONSECUTIVE_TIMEOUT_FOR_FAILURE`) и `done == 0`, код задачи **даже не запускается**. Статус сразу `FAILED`, счётчик сбрасывается, в лог пишется `Job ... timed out`. Откуда берётся счётчик, видно в разделе 8.
- Дальше `_update_failure_count` и перепланирование: `FULLY_DONE` и `FAILED` сдвигаются «позже» по интервалу, `PARTIALLY_DONE` — «как можно скорее» через триггер.

::: note
**Повторение: sudo и environment (уроки 7 и 21).** Код задачи выполняется в `_run_job` в env `api.Environment(job_cr, job['user_id'], {...})`, то есть **от имени пользователя задачи, без суперрежима**: record rules и `ir.model.access` для `user_id` работают. По умолчанию `user_id` — пользователь, создавший запись (`default=lambda self: self.env.user`), а для задач из XML-данных это обычно `base.user_root` (OdooBot). Отсюда два типичных сюрприза: задача, созданная из UI под обычным пользователем, «не видит» чужие компании; и код, который безусловно вызывает `sudo()`, хотя задача и так работает от OdooBot. При этом служебные записи прогресса Odoo создаёт через `sudo()` (`_add_progress`, `_commit_progress`), потому что у `user_id` может не быть прав на `ir.cron.progress`. Обратите внимание и на `_run_vacuum_cleaner`: он сам проверяет `self.env.is_admin()` и наличие `cron_id` в контексте (строка 32 `ir_autovacuum.py`), то есть защищается от вызова не из cron.
:::

## 8. \_run\_job: цикл запусков и API прогресса 19.0

Начало:

```py
# odoo/addons/base/models/ir_cron.py 478-500
timed_out_counter = job['timed_out_counter']

with cls.pool.cursor() as job_cr:
    start_time = time.monotonic()
    env = api.Environment(job_cr, job['user_id'], {
        'lastcall': job['lastcall'],
        'cron_id': job['id'],
        'cron_end_time': start_time + MIN_TIME_PER_JOB,
    })
    cron = env[cls._name].browse(job['id'])

    status = None
    loop_count = 0
    _logger.info('Job %r (%s) starting', job['cron_name'], job['id'])

    # stop after MIN_RUNS_PER_JOB runs and MIN_TIME_PER_JOB seconds, or
    # upon full completion or failure
    while status is None and (
        loop_count < MIN_RUNS_PER_JOB
        or time.monotonic() < env.context['cron_end_time']
    ):
        cron, progress = cron._add_progress(timed_out_counter=timed_out_counter)
        job_cr.commit()
```

- Отдельный курсор `job_cr = cls.pool.cursor()`: код задачи работает в **своей** транзакции, а `cron_cr` продолжает держать блокировку. Один выполняющийся cron занимает **два** соединения с базой.
- В контексте `cron_id`, `lastcall` и `cron_end_time = start + MIN_TIME_PER_JOB` (10 с).
- Условие `while`: крутиться, пока статус не определён **и** (запусков меньше 10 **или** не прошло 10 секунд). Иначе говоря, задача освобождает воркер не раньше, чем через 10 запусков **и** 10 секунд, если раньше не стала «fully done» или «failed».
- Перед каждым запуском `_add_progress` создаёт новую запись `ir.cron.progress` и **коммитит** её (`job_cr.commit()`) до вызова кода:

```py
# odoo/addons/base/models/ir_cron.py 813-821
progress = self.env['ir.cron.progress'].sudo().create([{
    'cron_id': self.id,
    'remaining': 0,
    'done': 0,
    # we use timed_out_counter + 1 so that if the current execution
    # times out, the counter already takes it into account
    'timed_out_counter': 0 if timed_out_counter is None else timed_out_counter + 1,
}])
return self.with_context(ir_cron_progress_id=progress.id), progress
```

Вот механизм обнаружения таймаутов: в новую запись пишется `timed_out_counter + 1` **заранее**. Если код выполнился, после запуска счётчик обнуляется (строки 555–557). Если воркер убили (`SIGKILL` по `limit_time_real_cron` из урока 38, OOM, рестарт), запись с увеличенным счётчиком так и остаётся последней. Следующий захват прочитает её через `last_cron_progress`. После трёх таких убийств подряд без единого `done` задача считается `FAILED` без запуска.

Разбор результата одного запуска:

```py
# odoo/addons/base/models/ir_cron.py 511-557
done, remaining = progress.done, progress.remaining
match (success, done, remaining):
    case (False, d, r) if d and r:
        # The cron action failed but was nonetheless able
        # to commit some progress.
        # Hopefully this failure is temporary.
        pass

    case (False, _, _):
        # The cron action failed, and was unable to commit
        # any progress this time. Consider it failed even
        # if it progressed in a previous loop iteration.
        status = CompletionStatus.FAILED

    case (True, _, 0):
        # The cron action completed. Either it doesn't use
        # the progress API, either it reported no remaining
        # stuff to process.
        status = CompletionStatus.FULLY_DONE
        if progress.deactivate:
            job['active'] = False

    case (True, 0, _) if loop_count == 0:
        # The cron action was able to determine there are
        # remaining records to process, but couldn't
        # process any of them.
        # Hopefully this condition is temporary.
        status = CompletionStatus.PARTIALLY_DONE
        _logger.warning("Job %r (%s) processed no record",
            job['cron_name'], job['id'])

    case (True, 0, _):
        # The cron action was able to determine there are
        # remaining records to process, did process some
        # records in a previous loop iteration, but
        # processed none this time.
        status = CompletionStatus.PARTIALLY_DONE

    case (True, _, _):
        # The cron action was able to process some but not
        # all records. Loop.
        pass

loop_count += 1
progress.timed_out_counter = 0
timed_out_counter = 0
job_cr.commit()  # ensure we have no leftovers
```

Это самая важная таблица урока:

| `success` | `done` | `remaining` | Итог |
| --- | --- | --- | --- |
| False | >0 | >0 | ошибка, но прогресс закоммичен → крутим дальше |
| False | любое иное |  | `FAILED` |
| True | любое | 0 | `FULLY_DONE` (+ `deactivate` → `active = False`) |
| True | 0 | >0, первый запуск | `PARTIALLY_DONE` и warning «processed no record» |
| True | 0 | >0, не первый | `PARTIALLY_DONE` |
| True | >0 | >0 | ещё один запуск в цикле |

Если цикл вышел по лимиту (10 запусков и 10 с), а статус так и не определён, ставится `PARTIALLY_DONE` (строка 562).

Ключевой вывод: **код, который не пользуется API прогресса, всегда даёт `remaining == 0`**, то есть «fully done» после первого же успешного вызова. Старое поведение «одна задача — один вызов» сохраняется.

Сам вызов кода — `_callback`:

```py
# odoo/addons/base/models/ir_cron.py 676-695
try:
    if self.pool != self.pool.check_signaling():
        # the registry has changed, reload self in the new registry
        self.env.transaction.reset()

    _logger.debug(
        "cron.object.execute(%r, %d, '*', %r, %d)",
        self.env.cr.dbname,
        self.env.uid,
        cron_name,
        server_action_id,
    )
    self.env['ir.actions.server'].browse(server_action_id).run()
    self.env.flush_all()
    self.pool.signal_changes()
    self.env.cr.commit()
except Exception:
    self.pool.reset_changes()
    self.env.cr.rollback()
    raise
```

Здесь проверяется signaling (если registry изменился, транзакция сбрасывается), выполняется `ir.actions.server.run()`, затем `flush_all`, `signal_changes` и **commit**. При исключении — `reset_changes` и rollback **до последнего коммита**: всё, что код успел закоммитить через `_commit_progress`, остаётся.

API прогресса — `_commit_progress`:

```py
# odoo/addons/base/models/ir_cron.py 868-888
ctx = self.env.context
progress = self.env['ir.cron.progress'].sudo().browse(ctx.get('ir_cron_progress_id'))
if not progress:
    # not called during a cron, just commit
    self.env.cr.commit()
    return float('inf')
assert processed >= 0, 'processed must be positive'
assert (remaining or 0) >= 0, "remaining must be positive"
assert progress.cron_id.id == ctx.get('cron_id'), "Progress on the wrong cron_id"
if remaining is None:
    remaining = max(progress.remaining - processed, 0)
done = progress.done + processed
vals = {
    'remaining': remaining,
    'done': done,
}
if deactivate:
    vals['deactivate'] = True
progress.write(vals)
self.env.cr.commit()
return max(ctx.get('cron_end_time', float('inf')) - time.monotonic(), 0)
```

- Вне cron (нет `ir_cron_progress_id` в контексте) — просто `commit` и `inf`. Один и тот же метод можно вызывать и из cron, и из кнопки. Учтите: в кнопке это **настоящий commit** посреди HTTP-запроса.
- `processed` прибавляется к `done`. `remaining`, если не передан, **уменьшается** на `processed`, но не ниже 0.
- Возвращает оставшееся время до `cron_end_time` в секундах, 0 — пора отдать управление.
- `_notify_progress` (строки 823–843) помечен `@api.deprecated("Since 19.0, use _commit_progress")`. Если переносите модуль с 17/18, это место для замены.

Реальный пример из ядра — `ir.autovacuum`:

```py
# odoo/addons/base/models/ir_autovacuum.py 44-58
while queue:
    model, attr, func = queue.pop()
    _logger.debug('Calling %s.%s()', model, attr)
    try:
        start_time = time.monotonic()
        result = func(model)
        self.env['ir.cron']._commit_progress()
        if isinstance(result, tuple) and len(result) == 2:
            func_done, func_remaining = result
            _logger.debug(
                '%s.%s  vacuumed %r records, remaining %r',
                model, attr, func_done, func_remaining,
            )
            if func_remaining:
                queue.appendleft((model, attr, func))
```

После каждого `@api.autovacuum`-метода вызывается `_commit_progress()` без аргументов, то есть просто commit с проверками. Методы, вернувшие `(done, remaining)` с ненулевым остатком, ставятся обратно в очередь (`queue.appendleft`), а падение одного метода откатывает только его работу (`rollback` после последнего commit). Сам `_run_vacuum_cleaner` не передаёт `remaining` в прогресс, поэтому с точки зрения `_run_job` он всегда «fully done» за один вызов (вывод по коду, запуском не проверял).

## 9. Перепланирование и автоотключение

«Позже» — `_reschedule_later`:

```py
# odoo/addons/base/models/ir_cron.py 640-650
now = self.env.cr.now().replace(microsecond=0)
nextcall = job['nextcall']
# Use the timezone of the user when adding the interval. When adding a
# day or more, the user may want to keep the same hour each day.
# The interval won't be fixed, but the hour will stay the same,
# even when changing DST.
interval = _intervalTypes[job['interval_type']](job['interval_number'])
while nextcall <= now:
    nextcall = fields.Datetime.context_timestamp(self, nextcall)
    nextcall += interval
    nextcall = nextcall.astimezone(timezone.utc).replace(tzinfo=None)
```

`nextcall` сдвигается на интервал **в цикле, пока он не окажется в будущем**. Пропущенные запуски (сервер лежал сутки) не догоняются: задача выполнится один раз, и `nextcall` «перепрыгнет» в будущее. Прибавление идёт в локальном времени (`context_timestamp`; по комментарию в коде — в таймзоне пользователя), поэтому ежедневная задача «в 03:00» остаётся в 03:00 и после перехода на летнее время. Ещё одно следствие: `nextcall` считается от **плана**, а не от момента окончания.

«Как можно скорее» — `_reschedule_asap`:

```py
# odoo/addons/base/models/ir_cron.py 665-669
now = self.env.cr.now().replace(microsecond=0)
self.env.cr.execute("""
    INSERT INTO ir_cron_trigger(call_at, cron_id)
    VALUES (%s, %s)
""", [now, job['id']])
```

Это просто триггер на `now`. Задача снова готова, но в текущем проходе этот воркер её не возьмёт (список `job_ids` уже составлен). Её подхватит этот же воркер в следующем проходе или другой воркер, **после** остальных готовых задач. Так длинная задача отдаёт процесс другим.

Автоотключение — `_update_failure_count`:

```py
# odoo/addons/base/models/ir_cron.py 586-597
if status == CompletionStatus.FAILED:
    now = self.env.cr.now().replace(microsecond=0)
    failure_count = job['failure_count'] + 1
    first_failure_date = job['first_failure_date'] or now
    active = job['active']
    if (
        failure_count >= MIN_FAILURE_COUNT_BEFORE_DEACTIVATION
        and first_failure_date + MIN_DELTA_BEFORE_DEACTIVATION < now
    ):
        failure_count = 0
        first_failure_date = None
        active = False
```

Отключение требует **оба** условия: не меньше 5 неудач подряд (`MIN_FAILURE_COUNT_BEFORE_DEACTIVATION`) **и** больше 7 дней с первой неудачи (`MIN_DELTA_BEFORE_DEACTIVATION`). Любой «fully done» или «partially done» обнуляет оба счётчика. `_notify_admin` в базе только пишет warning в лог (строки 388–396), его можно переопределить и, например, отправлять сообщение в канал.

## 10. Триггеры: \_trigger и NOTIFY cron\_trigger

```py
# odoo/addons/base/models/ir_cron.py 771-791
self.ensure_one()
now = fields.Datetime.now()

if not self.sudo().active:
    # skip triggers that would be ignored
    at_list = [at for at in at_list if at > now]

if not at_list:
    return self.env['ir.cron.trigger']

triggers = self.env['ir.cron.trigger'].sudo().create([
    {'cron_id': self.id, 'call_at': at}
    for at in at_list
])
if _logger.isEnabledFor(logging.DEBUG):
    ats = ', '.join(map(str, at_list))
    _logger.debug('Job %r (%s) will execute at %s', self.sudo().name, self.id, ats)

if min(at_list) <= now or os.getenv('ODOO_NOTIFY_CRON_CHANGES'):
    self.env.cr.postcommit.add(self._notifydb)
return triggers
```

- Для неактивной задачи триггеры «на сейчас» отбрасываются, остаются только будущие.
- Триггер — обычная запись `ir.cron.trigger` в **текущей транзакции**. Если транзакция откатится, триггера не будет.
- Если хотя бы один `at <= now`, в `postcommit` добавляется `_notifydb`. **После успешного commit** воркеры будят немедленно.
- Для будущих `at` (без `ODOO_NOTIFY_CRON_CHANGES`) уведомления нет: задачу найдёт обычный опрос, который идёт раз в `SLEEP_INTERVAL` (60 с) плюс джиттер. Отсюда «точность до минуты» в docstring `_trigger` (строки 740–743).

```py
# odoo/addons/base/models/ir_cron.py 799-800
with sql_db.db_connect('postgres').cursor() as cr:
    cr.execute(SQL("SELECT %s('cron_trigger', %s)", SQL.identifier(ODOO_NOTIFY_FUNCTION), self.env.cr.dbname))
```

`NOTIFY` отправляется через отдельное соединение к базе `postgres`: воркеры делают `LISTEN` именно там (урок 38), потому что слушают сразу все базы. Полезная нагрузка — имя базы. Функцию можно подменить переменной окружения `ODOO_NOTIFY_FUNCTION` (строка 41); зачем именно, в коде не сказано, видимо, для инфраструктуры, где прямой `pg_notify` недоступен. В recovery-режиме (реплика) `LISTEN` не выполняется, и остаётся только опрос раз в минуту.

Ручной запуск «Run Manually» — `method_direct_trigger`:

```py
# odoo/addons/base/models/ir_cron.py 158-169
self.ensure_one()
self.browse().check_access('write')
# cron will be run in a separate transaction, flush before and
# invalidate because data will be changed by that transaction
self.env.invalidate_all(flush=True)
cron_cr = self.env.cr
job = self._acquire_one_job(cron_cr, self.id, include_not_ready=True)
if not job:
    raise UserError(self.env._("Job '%s' already executing", self.name))

with ListLogHandler(_logger, logging.ERROR) as capture:
    self._process_job(cron_cr, job)
```

Здесь роль `cron_cr` играет **курсор HTTP-запроса**: он захватывает строку через тот же `_acquire_one_job` (с `include_not_ready=True`), а код задачи выполняется в отдельном `job_cr`. Значит, ручной запуск подчиняется тем же правилам прогресса, перепланирования и счётчиков ошибок, что и запуск по расписанию. Если задача уже выполняется в воркере, захват не удастся, и будет `UserError` «already executing». Ошибки ловятся через `ListLogHandler` и показываются диалогом `display_exception`, а не 500-й ошибкой. После ручного запуска вызывается тот же `_reschedule_later`: `lastcall` обновится всегда, а `nextcall` сдвинется, только если он уже в прошлом (цикл `while nextcall <= now`).

## 11. Краткое резюме механики

- Cron-воркер (поток или процесс) получает список баз, уведомлённые идут первыми, и для каждой вызывает статический `IrCron._process_jobs`. Registry не поднимается, пока нет готовых задач.
- Готовность: `active` и (`nextcall <= now` или триггер `call_at <= now`). Порядок: `failure_count, priority, id`.
- Захват — `SELECT ... FOR NO KEY UPDATE SKIP LOCKED` на курсоре `cron_cr`. Блокировка держится до конца выполнения, поэтому одну задачу никогда не выполняют два воркера, а `write`/`unlink` из UI получает «currently being executed».
- Код задачи работает в отдельном `job_cr` от имени `user_id` без `su`. После каждого вызова commit, при ошибке rollback до последнего commit.
- `ir.cron.progress`: запись перед каждым вызовом, `timed_out_counter + 1` заранее. Три убийства подряд без прогресса — `FAILED` без запуска.
- `_run_job` крутит код, пока не станет `FULLY_DONE`/`FAILED`, или до 10 вызовов и 10 секунд. Затем `PARTIALLY_DONE` и триггер «ASAP».
- `_commit_progress(processed, remaining=...)` — правильный способ писать длинные задачи в 19.0. `_notify_progress` устарел.
- Отключение задачи — 5 неудач подряд **и** 7 дней с первой.
- `_trigger()` создаёт `ir.cron.trigger` и после commit отправляет `NOTIFY cron_trigger` в базу `postgres`. Будущие триггеры ловятся опросом раз в минуту.

## 12. Практическое задание (локальный Odoo 19)

Цель — своими глазами увидеть захват, прогресс, частичное выполнение и таймауты.

1. Создайте модуль `cron_lab` с моделью `cron.lab.item` (`name`, `processed = fields.Boolean()`) и методом ниже. Это **мой учебный код**, а не код Odoo:

```py
from odoo import api, fields, models

class CronLabItem(models.Model):
    _name = 'cron.lab.item'
    _description = 'Cron lab item'

    name = fields.Char()
    processed = fields.Boolean()

    @api.model
    def _cron_process(self, batch_size=7, set_remaining=True):
        domain = [('processed', '=', False)]
        if set_remaining:
            self.env['ir.cron']._commit_progress(remaining=self.search_count(domain))
        while records := self.search(domain, limit=batch_size):
            records.write({'processed': True})
            if not self.env['ir.cron']._commit_progress(len(records)):
                break
```

Добавьте в данные `ir.cron` (`model_id` на вашу модель, `state` = `code`, `code` = `model._cron_process()`, интервал 1 день) и права доступа. Создайте 500 записей через `odoo-bin shell` (не забудьте `env.cr.commit()`).

2. Запустите сервер с `--log-handler=odoo.addons.base.models.ir_cron:DEBUG --max-cron-threads=1`. В shell сделайте `env.ref('cron_lab.<xml_id>')._trigger()` и `env.cr.commit()`. Задача должна стартовать сразу, без ожидания минуты. Найдите в логе строку `Job '...' (...) fully done (#loop ...; done ...; remaining ...)` и запишите числа. Объясните, почему `#loop` именно такой (подсказка: `_commit_progress` возвращает оставшееся время, а цикл `_run_job` ограничен 10 вызовами и 10 секундами).
3. Добавьте в цикл `time.sleep(1)` и повторите на 500 новых записях. Добейтесь статуса `partially done` и посмотрите, что появилось:

```sql
SELECT id, cron_id, done, remaining, timed_out_counter FROM ir_cron_progress ORDER BY id DESC LIMIT 5;
SELECT * FROM ir_cron_trigger ORDER BY id DESC LIMIT 5;
SELECT id, cron_name, nextcall, lastcall, failure_count, active FROM ir_cron WHERE id = <id>;
```

4. Пока задача работает (со `sleep`), откройте её в «Scheduled Actions» и поменяйте интервал. Получите `UserError`. Параллельно в `psql` посмотрите блокировку: `SELECT pid, mode, granted FROM pg_locks WHERE relation = 'ir_cron'::regclass;` (и `pg_stat_activity` для этого `pid`). Учтите: в `pg_locks` вы увидите только табличную `RowShareLock`, сами строковые блокировки там не видны. Чтобы увидеть, кто держит строку, нужно расширение `pgrowlocks`.
5. Вызовите `_cron_process(set_remaining=False)` (поменяйте `code` задачи). Каким будет статус и сколько записей обработается за запуск? Сверьте с таблицей из раздела 8.
6. (По желанию, prefork.) Запустите с `--workers=2 --limit-time-real-cron=5`, поставьте в код `time.sleep(30)` **до** первого `_commit_progress` и трижды запустите задачу через `_trigger()`. В логе должны появиться `WorkerCron ... timeout` (урок 38), а на четвёртом захвате — `Job ... timed out` без запуска кода. Проверьте `timed_out_counter` в `ir_cron_progress` после каждого убийства.

Зафиксируйте строки лога и результаты SQL из шагов 2, 3 и 5.

## 13. Вопросы экспертного уровня

1. Почему `_acquire_one_job` использует `FOR NO KEY UPDATE SKIP LOCKED`, а не `FOR UPDATE` и не `FOR UPDATE NOWAIT`? Что именно сломалось бы с `FOR UPDATE` (подсказка: какие таблицы ссылаются на `ir_cron` и в какой транзакции в них пишется), и что изменилось бы с `NOWAIT` для остальных воркеров?
2. Задача без `_commit_progress` обрабатывает 50 000 записей за 20 минут, сервер в prefork с `limit_time_real_cron` по умолчанию (`-1` → значение `limit_time_real`, урок 38). Опишите по шагам, что происходит на 1-м, 2-м, 3-м и 4-м захвате: значения `timed_out_counter` и `done` в `ir_cron_progress`, `failure_count` в `ir_cron`, когда задачу отключат и что увидит администратор. Как переписать задачу, чтобы эта цепочка не началась?
3. Разработчик пишет `self.env['ir.cron']._commit_progress(len(batch))` в цикле, но ни разу не передаёт `remaining`. Задача обрабатывает 100 записей и считается «fully done», хотя ещё 9 900 не обработаны. Почему (строки 877–879 и ветки `match` в 511–557)? А что будет, если он передаст `remaining` один раз в начале, но код упадёт с исключением на третьей пачке — какой статус и когда следующий запуск?
4. В методе `action_confirm` (HTTP-запрос) вызывается `cron._trigger()`, а затем в том же запросе возникает `ValidationError`. Выполнится ли задача? А если вызвать `cron._trigger(fields.Datetime.now() + timedelta(seconds=30))` — через сколько она реально выполнится и почему? Что поменяет переменная окружения `ODOO_NOTIFY_CRON_CHANGES`?
5. На одном сервере 3 базы, `max_cron_threads=2`, prefork. В базе A есть задача, которая всегда завершается как `partially done`. Опишите, как `WorkerCron.process_work` (очередь `db_queue`, уведомлённые базы первыми) и `_reschedule_asap` делят время между базами A, B и C. Может ли задача из A «уморить голодом» задачи в B? А задачи в самой A с бо́льшим `priority`?

::: tip
Следующая тема модуля 7: bus и websocket — `bus.bus`, `NOTIFY` в канал bus, `ImDispatch` и зачем websocket нужен отдельный gevent-процесс.
:::
