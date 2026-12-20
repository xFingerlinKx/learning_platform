---
title: '_serve_nodb и fallback: _serve_fallback, _handle_error и _post_dispatch'
slug: serve-nodb-fallback-handle-error
direction: odoo-technical
module: http
order: 60
level: advanced
kind: lesson
est_minutes: 22
summary: 'Что происходит, когда база не выбрана или маршрут не найден: _serve_nodb, цепочка fallback (вложения, редиректы, страницы сайта), _handle_error и _post_dispatch.'
outcomes:
- 'Карта: где эти функции в пути запроса'
- 'Application.__call__: какая ветка выбрана'
- '_serve_nodb: обслуживание без базы'
- '_serve_db: маршрут не найден → fallback'
prerequisites: []
tags:
- http
- ir-http
- errors
- fallback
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
**Модуль 6 · Урок 37** · \~20 минут чтения · шестой и последний теоретический урок модуля 6 «HTTP-слой и контроллеры». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/http.py`, `odoo/addons/base/models/ir_http.py`, `odoo/addons/base/models/ir_attachment.py`, `odoo/tools/config.py`, `addons/http_routing/models/ir_http.py`, `addons/website/models/ir_http.py`, `addons/website/models/ir_attachment.py`, `addons/web/controllers/home.py`, `addons/web/controllers/utils.py`. Номера строк даны по коммиту `dceed838` (15.12.2026, 02:05 по Минску). Многоточие `# ...` означает вырезанные строки. Если что-то не проверено в коде, это сказано прямо.
:::

::: tip
Ответов на уроки 1–36 пока нет, поэтому идём дальше по плану. В уроках 32–36 мы прошли «счастливый путь»: запрос нашёл маршрут → `_authenticate` → `_pre_dispatch` → `dispatch`. Сегодня разбираем три оставшиеся ветки: **нет базы** (`_serve_nodb`), **нет маршрута** (`_serve_ir_http_fallback` и `_serve_fallback`) и **ошибка** (`_handle_error`). Плюс `_post_dispatch`, через который проходит почти каждый ответ. После этого урока у вас будет полная карта `odoo/http.py`.
:::

## 1. Тема и зачем она нужна

Почти все «странные» ответы Odoo рождаются не в контроллерах, а в этих ветках. Что встречается в реальных проектах:

- Health-check балансировщика ходит на `/web/health` и получает 200 даже тогда, когда база «лежит»: маршрут обслуживается **без базы**.
- После `dbfilter` или при нескольких базах пользователь видит голую страницу «No database is selected and the requested URL was not found in the server-wide controllers».
- Страница сайта `/about-us` есть, но в списке маршрутов её нет: она отдаётся через **fallback**, а не через `@route`.
- Файл, загруженный как вложение с полем `url = '/promo.pdf'`, открывается по ссылке `/promo.pdf` у анонимного посетителя.
- JSON-клиент обратился к несуществующему адресу и получил **HTML-страницу 404**, а не JSON.
- Нужно добавить заголовок (например, `Strict-Transport-Security` или свой `X-Request-Id`) ко всем ответам. Правильное место — `_post_dispatch`.
- Нужна красивая страница 500 или отдельный JSON-формат ошибок для своих маршрутов. Правильное место — `_handle_error` или `Dispatcher.handle_error`.

## 2. Карта: где эти функции в пути запроса

Сам `odoo/http.py` начинается со схемы вызовов. Это лучшая шпаргалка по модулю:

```py
# odoo/http.py 22-51
Application.__call__
    if path is like '/<module>/static/<path>':
        Request._serve_static

    elif not request.db:
        Request._serve_nodb
            App.nodb_routing_map.match
            Dispatcher.pre_dispatch
            Dispatcher.dispatch
                route_wrapper
                    endpoint
            Dispatcher.post_dispatch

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

- Три ветки в `Application.__call__`: статика, **нет базы** → `_serve_nodb`, **есть база** → `_serve_db`.
- Внутри `_serve_db` ещё развилка: маршрут **не найден** → `_serve_ir_http_fallback`, найден → `_serve_ir_http` (уроки 33–35).
- В ветке nodb **нет ни одного вызова `ir.http`**: только `Dispatcher.*`. Это ключ ко всему уроку.

Про `_handle_error` в той же докстроке сказано отдельно:

```py
# odoo/http.py 117-120
ir.http._handle_error
  Not present in the call-graph, is called for un-managed exceptions (SE
  or RO) that occured inside of ``Request._retrying``. It returns a http
  response that wraps the error that occured.
```

«Not present in the call-graph»: его вызывают не по схеме, а из обработчиков исключений. Ниже увидим, откуда именно.

## 3. `Application.__call__`: какая ветка выбрана

```py
# odoo/http.py 2927-2947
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
        if (httprequest.path.startswith('/odoo/')
            or httprequest.path in (
                '/odoo', '/web', '/web/login', '/test_http/ensure_db',
            )):
            # ensure_db() protected routes, remove ?db= from the query string
            args_nodb = request.httprequest.args.copy()
            args_nodb.pop('db', None)
            request.reroute(httprequest.path, url_encode(args_nodb))
        response = request._serve_nodb()
else:
    response = request._serve_nodb()
```

- `request.db` вычисляется заранее в `_get_session_and_dbname` (урок 32): из сессии, из заголовка `X-Odoo-Database` или monodb (если база ровно одна). Если ни одно не сработало, `request.db` = `None` и мы идём в `_serve_nodb` (строка 2947).
- Вторая дорога в nodb — **`RegistryError`**: база указана, но открыть registry не удалось (база удалена, PostgreSQL недоступен, ошибка загрузки модулей). Тогда в лог пишется WARNING «Database or registry unusable, trying without», `request.db = None`, сессия разлогинивается (`logout()` без `keep_db`) и запрос обслуживается **как будто базы нет**.
- Для маршрутов, защищённых `ensure_db()` (`/odoo`, `/web`, `/web/login`...), из строки запроса убирается `?db=` через `reroute`. Иначе `ensure_db` снова выбрал бы ту же сломанную базу.

`RegistryError` бросается в начале `_serve_db`:

```py
# odoo/http.py 2349-2355
# get the registry and cursor (RO)
try:
    registry = Registry(self.db)
    cr = registry.cursor(readonly=True)
    self.registry = registry.check_signaling(cr)
except (AttributeError, psycopg2.OperationalError, psycopg2.ProgrammingError) as e:
    raise RegistryError(f"Cannot get registry {self.db}") from e
```

Итог: `AttributeError` и ошибки psycopg2 при открытии registry/курсора превращаются в `RegistryError`, а значит в «работу без базы», а не в 500.

## 4. \_serve\_nodb: обслуживание без базы

```py
# odoo/http.py 2316-2341
def _serve_nodb(self):
    """
    Dispatch the request to its matching controller in a
    database-free environment.
    """
    try:
        router = root.nodb_routing_map.bind_to_environ(self.httprequest.environ)
        try:
            rule, args = router.match(return_rule=True)
        except NotFound as exc:
            exc.response = Response(NOT_FOUND_NODB, status=exc.code, headers=[
                ('Content-Type', 'text/html; charset=utf-8'),
            ])
            raise
        self._set_request_dispatcher(rule)
        self.dispatcher.pre_dispatch(rule, args)
        response = self.dispatcher.dispatch(rule.endpoint, args)
        self.dispatcher.post_dispatch(response)
        return response
    except HTTPException as exc:
        if exc.code is not None:
            raise
        # Valid response returned via werkzeug.exceptions.abort
        response = exc.get_response()
        HttpDispatcher(self).post_dispatch(response)
        return response
```

Построчно:

- **2322**: карта маршрутов берётся не из `ir.http.routing_map()` (она живёт в registry базы), а из `root.nodb_routing_map`.
- **2324–2329**: нет совпадения → `NotFound` с телом `NOT_FOUND_NODB`. Никакого fallback, никакого `_handle_error` модели: модели нет.
- **2330**: тот же `_set_request_dispatcher`, что и в уроке 36: проверка `Content-Type` и выбор диспетчера.
- **2331–2333**: только `Dispatcher.pre_dispatch` → `dispatch` → `post_dispatch`. **Нет** `_authenticate`, нет `ir.http._pre_dispatch`, нет `retrying`, нет курсора. `request.env` остаётся `None` (он так инициализирован в `Request.__init__`).
- **2335–2341**: `HTTPException` с `code is None` — это «нормальный ответ», брошенный через `werkzeug.exceptions.abort(response)`. Его превращают в ответ и прогоняют через `HttpDispatcher(...).post_dispatch` (сохранение сессии, заголовки). Остальные HTTP-ошибки летят выше, в `__call__`.

Как строится nodb-карта:

```py
# odoo/http.py 2833-2844
@functools.cached_property
def nodb_routing_map(self):
    nodb_routing_map = werkzeug.routing.Map(strict_slashes=False, converters=None)
    for url, endpoint in _generate_routing_rules([''] + config['server_wide_modules'], nodb_only=True):
        routing = submap(endpoint.routing, ROUTING_KEYS)
        if routing['methods'] is not None and 'OPTIONS' not in routing['methods']:
            routing['methods'] = [*routing['methods'], 'OPTIONS']
        rule = werkzeug.routing.Rule(url, endpoint=endpoint, **routing)
        rule.merge_slashes = False
        nodb_routing_map.add(rule)

    return nodb_routing_map
```

```py
# odoo/http.py 938-939
if nodb_only and merged_routing['auth'] != "none":
    continue
```

```py
# odoo/tools/config.py 30-31
DEFAULT_SERVER_WIDE_MODULES = ['base', 'rpc', 'web']
REQUIRED_SERVER_WIDE_MODULES = ['base', 'web']
```

- В nodb-карту попадают контроллеры из `''` (это ключ `Controller.children_classes` для контроллеров, объявленных вне `odoo.addons`, см. `odoo/http.py` 880–882) и из `server_wide_modules` — по умолчанию `base`, `rpc`, `web` (`base` и `web` обязательны всегда).
- И только маршруты с **`auth='none'`** (строка 938). Маршрут `auth='public'` из модуля `website` без базы не существует.
- `cached_property`: карта строится один раз на процесс. Чтобы добавить свой nodb-маршрут, модуль должен быть в `--load` (`server_wide_modules`) **при старте** сервера.

Пример из `web` — health-check:

```py
# addons/web/controllers/home.py 173-187
@http.route('/web/health', type='http', auth='none', save_session=False)
def health(self, db_server_status=False):
    health_info = {'status': 'pass'}
    status = 200
    if db_server_status:
        try:
            odoo.sql_db.db_connect('postgres').cursor().close()
            health_info['db_server_status'] = True
        except psycopg2.Error:
            health_info['db_server_status'] = False
            health_info['status'] = 'fail'
            status = 500
    data = json.dumps(health_info)
    headers = [('Content-Type', 'application/json'),
               ('Cache-Control', 'no-store')]
```

- `auth='none'` + модуль `web` в `server_wide_modules` → маршрут есть и в nodb-карте, и в карте каждой базы.
- `save_session=False`: в `Dispatcher.pre_dispatch` это делает `session.can_save &= False`, поэтому health-check не плодит файлы сессий.
- Без `db_server_status=1` он вообще не трогает PostgreSQL. Поэтому `/web/health` отвечает 200 даже при упавшей базе: это проверка **процесса**, а не базы.

Ещё один важный nodb-сценарий — `ensure_db()` в `/odoo` и `/web/login`:

```py
# addons/web/controllers/utils.py 65-79
if db and not request.session.db:
    # User asked a specific database on a new session.
    # That mean the nodb router has been used to find the route
    # Depending on installed module in the database, the rendering of the page
    # may depend on data injected by the database route dispatcher.
    # Thus, we redirect the user to the same page but with the session cookie set.
    # This will force using the database route dispatcher...
    r = request.httprequest
    url_redirect = werkzeug.urls.url_parse(r.base_url)
    if r.query_string:
        # in P3, request.query_string is bytes, the rest is text, can't mix them
        query_string = iri_to_uri(r.query_string.decode())
        url_redirect = url_redirect.replace(query=query_string)
    request.session.db = db
    werkzeug.exceptions.abort(request.redirect(url_redirect.to_url(), 302))
```

Запрос `/odoo?db=prod` без базы в сессии: nodb-карта нашла `/odoo` (`auth='none'`), `ensure_db` записал `session.db = 'prod'` и сделал `abort(redirect)`. Это как раз ветка 2335–2341: `post_dispatch` сохраняет сессию, браузер получает cookie и редирект, и **следующий** запрос идёт уже через `_serve_db`.

Страница «нет базы»:

```py
# odoo/http.py 279-287
NOT_FOUND_NODB = """\
<!DOCTYPE html>
<title>404 Not Found</title>
<h1>Not Found</h1>
<p>No database is selected and the requested URL was not found in the server-wide controllers.</p>
<p>Please verify the hostname, <a href=/web/login>login</a> and try again.</p>

<!-- Alternatively, use the X-Odoo-Database header. -->
"""
```

Подсказка про `X-Odoo-Database` спрятана в HTML-комментарии.

## 5. \_serve\_db: маршрут не найден → fallback

```py
# odoo/http.py 2360-2365
try:
    rule, args = self.registry['ir.http']._match(self.httprequest.path)
except NotFound as not_found_exc:
    # no controller endpoint matched -> fallback or 404
    serve_func = functools.partial(self._serve_ir_http_fallback, not_found_exc)
    readonly = True
```

- `_match` бросил `NotFound` → функцией обслуживания становится `_serve_ir_http_fallback`, **`readonly = True`** всегда. Fallback начинается на RO-курсоре (урок 35); если внутри будет запись, сработает `ReadOnlySqlTransaction` → повтор на RW (`ro->rw` в логе).
- `_set_request_dispatcher` **не вызывается**: диспетчер остаётся тем, что поставлен в `Request.__init__` (строка 1878): `self.dispatcher = _dispatchers['http'](self)  # until we match`. Значит, ошибки fallback **всегда** оформляет `HttpDispatcher`, даже если клиент прислал `Content-Type: application/json`.

Сама функция:

```py
# odoo/http.py 2433-2450
def _serve_ir_http_fallback(self, not_found):
    """
    Called when no controller match the request path. Delegate to
    ``ir.http._serve_fallback`` to give modules the opportunity to
    find an alternative way to serve the request. In case no module
    provided a response, a generic 404 - Not Found page is returned.
    """
    self.params = self.get_http_params()
    self.registry['ir.http']._authenticate_explicit('public')
    response = self.registry['ir.http']._serve_fallback()
    if response:
        self.registry['ir.http']._post_dispatch(response)
        return response

    no_fallback = NotFound()
    no_fallback.__context__ = not_found  # During handling of {not_found}, {no_fallback} occurred:
    no_fallback.error_response = self.registry['ir.http']._handle_error(no_fallback)
    raise no_fallback
```

Построчно:

- **2440**: параметры берутся из query string и формы (`get_http_params`), как для `type='http'`.
- **2441**: `_authenticate_explicit('public')` — fallback всегда работает минимум как **публичный пользователь**. Если в сессии залогиненный пользователь, `_auth_method_public` его оставляет (урок 34).
- **2442–2445**: модули через `_serve_fallback` пробуют найти ответ. Нашли → `_post_dispatch` → ответ.
- **2447–2450**: никто не нашёл → новый `NotFound`, исходный `NotFound` от `_match` привязан как `__context__` (в трейсбеке будет «During handling of the above exception...»). Ответ об ошибке строится **сразу** через `ir.http._handle_error` и кладётся в `error_response`.

## 6. ir.http.\_serve\_fallback: кто может ответить вместо маршрута

В `base` — вложения:

```py
# odoo/addons/base/models/ir_http.py 370-375
@classmethod
def _serve_fallback(cls):
    model = request.env['ir.attachment']
    attach = model.sudo()._get_serve_attachment(request.httprequest.path)
    if attach and (attach.store_fname or attach.db_datas):
        return attach._to_http_stream().get_response()
```

```py
# odoo/addons/base/models/ir_attachment.py 885-887
def _get_serve_attachment(self, url, extra_domain=None, order=None):
    domain = [('type', '=', 'binary'), ('url', '=', url)] + (extra_domain or [])
    return self.search(domain, order=order, limit=1)
```

- Ищется вложение `type='binary'` с `url`, **равным пути запроса**, через `sudo()`. Права на чтение вложения (урок 19–20) здесь **не проверяются**: если такая запись есть, её отдаст любой, включая анонимного посетителя.
- Защита стоит на **записи**, а не на чтении:

```py
# odoo/addons/base/models/ir_attachment.py 483-493
def _check_serving_attachments(self):
    if self.env.is_admin():
        return
    for attachment in self:
        # restrict writing on attachments that could be served by the
        # ir.http's dispatch exception handling
        # XDO note: if read on sudo, read twice, one for constraints, one for _inverse_datas as user
        if attachment.type == 'binary' and attachment.url:
            has_group = self.env.user.has_group
            if not any(has_group(g) for g in attachment.get_serving_groups()):
                raise ValidationError(_("Sorry, you are not allowed to write on this document"))
```

```py
# odoo/addons/base/models/ir_attachment.py 446-452
def get_serving_groups(self):
    """ An ir.attachment record may be used as a fallback in the
    http dispatch if its type field is set to "binary" and its url
    field is set as the request's url. Only the groups returned by
    this method are allowed to create and write on such records.
    """
    return ['base.group_system']
```

Создать или изменить бинарное вложение с `url` может только `base.group_system` (модуль `website` добавляет `website.group_website_designer` и фильтр по текущему сайту в своём `_get_serve_attachment`). В аудите безопасности это важный вопрос: кто ещё может создавать такие вложения через `sudo()` в кастомном коде?

В `website` — страницы и редиректы:

```py
# addons/website/models/ir_http.py 336-362
@classmethod
def _serve_fallback(cls):
    # serve attachment before
    parent = super()._serve_fallback()
    if parent:  # attachment
        return parent

    # minimal setup to serve frontend pages
    cls._frontend_pre_dispatch()
    cls._handle_debug()

    website_page = cls._serve_page()
    if website_page:
        website_page.flatten()
        return website_page

    redirect = cls._serve_redirect()
    if redirect:
        redirect_to = redirect.url_to
        if redirect_to.startswith('/') and ir_http._UNSLUG_RE.search(redirect_to):
            # rewrite the url to add or fix the slug
            redirect_to = request.env['ir.http']._url_localized(redirect_to, request.lang.code)
        return request.redirect(
            _build_url_w_params(redirect_to, request.params),
            code=redirect.redirect_type,
            local=False,  # safe because only designers can specify redirects
        )
```

- Порядок: сначала **вложение** (`super()`), потом **страница** `website.page`, потом **редирект** `website.rewrite` (301/302).
- `_frontend_pre_dispatch()` и `_handle_debug()` вызываются вручную: обычный `_pre_dispatch` в ветке fallback не вызывается (его зовёт только `_serve_ir_http`), поэтому язык, сайт и debug надо настроить здесь.
- Если ничего не нашлось, метод возвращает `None` → 404.

## 7. \_post\_dispatch: последний шаг для ответа

```py
# odoo/addons/base/models/ir_http.py 358-360
@classmethod
def _post_dispatch(cls, response):
    request.dispatcher.post_dispatch(response)
```

```py
# odoo/http.py 2530-2537
def post_dispatch(self, response):
    """
    Manipulate the HTTP response to inject various headers, also
    save the session when it is dirty.
    """
    self.request._save_session()
    self.request._inject_future_response(response)
    root.set_csp(response)
```

```py
# odoo/http.py 2876-2886
def set_csp(self, response):
    headers = response.headers
    headers['X-Content-Type-Options'] = 'nosniff'

    if 'Content-Security-Policy' in headers:
        return

    if not headers.get('Content-Type', '').startswith('image/'):
        return

    headers['Content-Security-Policy'] = "default-src 'none'"
```

- `ir.http._post_dispatch` в `base` просто делегирует диспетчеру. Переопределять стоит **`ir.http._post_dispatch`** (через `_inherit = 'ir.http'`): докстрока `Dispatcher.dispatch` прямо говорит, что `_pre_dispatch`/`_post_dispatch` в `ir.http` — предпочтительные точки расширения.
- `Dispatcher.post_dispatch` делает три вещи: сохраняет сессию (`_save_session`, урок 32: ротация, cookie), переносит заголовки и cookie из `request.future_response` в ответ, вызывает `set_csp`.
- `set_csp`: всем ответам ставит `X-Content-Type-Options: nosniff`, а **картинкам** без своего CSP — `Content-Security-Policy: default-src 'none'` (защита от SVG с JavaScript).
- Ветка nodb вызывает `Dispatcher.post_dispatch` напрямую: ваш override `ir.http._post_dispatch` **не сработает** для `/web/health` без базы.

Пример из `website`:

```py
# addons/website/models/ir_http.py 267-270
@classmethod
def _post_dispatch(cls, response):
    super()._post_dispatch(response)
    cls._register_website_track(response)
```

```py
# addons/website/models/ir_http.py 198-199
if template and not request.env.cr.readonly and request.env['ir.ui.view']._get_cached_template_info(template)['track']:
    request.env['website.visitor']._handle_webpage_dispatch(website_page)
```

Трекинг посещения пишет в `website.visitor` только если курсор **не** read-only. На RO-курсоре (fallback, `readonly`-маршруты) запись тихо пропускается, без `ro->rw` повтора. Это хороший образец: в `_post_dispatch` нельзя бездумно писать в базу, он выполняется и на RO-курсоре.

## 8. \_handle\_error: как исключение становится ответом

Откуда его зовут. Первое место — после `retrying` в `_serve_db`:

```py
# odoo/http.py 2424-2431
def _update_served_exception(self, exc):
    if isinstance(exc, HTTPException) and exc.code is None:
        return exc  # bubble up to _serve_db
    if not hasattr(exc, 'error_response'):
        if isinstance(exc, AccessDenied):
            exc.suppress_traceback()
        exc.error_response = self.registry['ir.http']._handle_error(exc)
    return exc
```

- `HTTPException` с `code is None` (то есть `abort(response)`) не ошибка → уходит обратно в `_serve_db`, где станет ответом.
- Если `error_response` уже есть (например, его поставил `_serve_ir_http_fallback`), второй раз не строится.
- `AccessDenied` — без трейсбека в логе.
- Вызывается **после** выхода из `retrying`, то есть после того, как транзакция откатилась (урок 35). Курсор ещё открыт: его закроет `finally` в `_serve_db`.

Второе место — последний рубеж в `Application.__call__`:

```py
# odoo/http.py 2950-2971
except Exception as exc:
    # Logs the error here so the traceback starts with ``__call__``.
    if hasattr(exc, 'loglevel'):
        _logger.log(exc.loglevel, exc, exc_info=getattr(exc, 'exc_info', None))
    elif isinstance(exc, HTTPException):
        pass
    elif isinstance(exc, SessionExpiredException):
        _logger.info(exc)
    elif isinstance(exc, AccessError):
        _logger.warning(exc, exc_info='access' in config['dev_mode'])
    elif isinstance(exc, UserError):
        _logger.warning(exc)
    else:
        _logger.exception("Exception during request handling.")

    # Ensure there is always a WSGI handler attached to the exception.
    if not hasattr(exc, 'error_response'):
        if isinstance(exc, AccessDenied):
            exc.suppress_traceback()
        exc.error_response = request.dispatcher.handle_error(exc)

    return exc.error_response(environ, start_response)
```

- Здесь логирование: `HTTPException` не логируется, `UserError` → WARNING, `AccessError` → WARNING (трейсбек только с `--dev=access`), всё остальное → `exception` с трейсбеком.
- Если `error_response` нет (ошибка в `_serve_nodb`, `RegistryError` на этапе выше, 415 из `_set_request_dispatcher`...), вызывается **`request.dispatcher.handle_error`** напрямую, мимо `ir.http`. Без базы модели нет, поэтому иначе и нельзя.

База в `ir.http`:

```py
# odoo/addons/base/models/ir_http.py 366-368
@classmethod
def _handle_error(cls, exception):
    return request.dispatcher.handle_error(exception)
```

Реализация для `type='http'`:

```py
# odoo/http.py 2585-2615
def handle_error(self, exc: Exception) -> collections.abc.Callable:
    """
    Handle any exception that occurred while dispatching a request
    to a `type='http'` route. Also handle exceptions that occurred
    when no route matched the request path, when no fallback page
    could be delivered and that the request ``Content-Type`` was not
    json.

    :param Exception exc: the exception that occurred.
    :returns: a WSGI application
    """
    if isinstance(exc, SessionExpiredException):
        session = self.request.session
        was_connected = session.uid is not None
        session.logout(keep_db=True)
        response = self.request.redirect_query('/web/login', {'redirect': self.request.httprequest.full_path})
        if was_connected:
            root.session_store.rotate(session, self.request.env)
            response.set_cookie('session_id', session.sid, max_age=get_session_max_inactivity(self.request.env), httponly=True)
        return response

    if isinstance(exc, HTTPException):
        return exc

    if isinstance(exc, UserError):
        try:
            return werkzeug_default_exceptions[exc.http_status](exc.args[0])
        except (KeyError, AttributeError):
            return UnprocessableEntity(exc.args[0])

    return InternalServerError()
```

- `SessionExpiredException` → logout с сохранением базы, редирект на `/web/login?redirect=...`; если пользователь был залогинен, сессия ротируется и cookie ставится **прямо в ответ** (обычный `post_dispatch` здесь не выполняется).
- `HTTPException` возвращается как есть (werkzeug-исключение само является WSGI-приложением).
- `UserError` → werkzeug-исключение по `http_status` (у `UserError` 422, у `AccessError` 403, у `MissingError` 404 — урок 36), иначе 422.
- Всё остальное → голый `500 Internal Server Error` без деталей.

Для `type='jsonrpc'` (`odoo/http.py` 2679–2701) ответ — JSON-RPC с `error.code` = 404 / 100 («Odoo Session Expired») / 0 и `serialize_exception(exc)` в `data`, HTTP-статус при этом 200. Для `json2` — HTTP-статусы (урок 36).

::: warning
Докстрока `JsonRPCDispatcher.handle_error` (2681–2684) говорит, что он обрабатывает и ошибки «когда маршрут не найден и Content-Type был json». В коде 19.0 я этого не нашёл: диспетчер меняется только в `_set_request_dispatcher` (2290), а он вызывается лишь после успешного `_match`. Для ненайденного пути остаётся `HttpDispatcher` из `Request.__init__` (1878). Значит, JSON-клиент на неверный URL получит HTML/текст 404, а не JSON-RPC. Проверьте это в практике (шаг 3).
:::

Главный override — `http_routing`, красивые страницы ошибок на сайте:

```py
# addons/http_routing/models/ir_http.py 581-619
@classmethod
def _handle_error(cls, exception):
    response = super()._handle_error(exception)

    is_frontend_request = bool(getattr(request, 'is_frontend', False))
    if not is_frontend_request or not isinstance(response, HTTPException):
        # neither handle backend requests nor plain responses
        return response

    # minimal setup to serve frontend pages
    if not request.env.uid:
        cls._auth_method_public()
    cls._handle_debug()
    cls._frontend_pre_dispatch()
    request.params = request.get_http_params()

    code, values = cls._get_exception_code_values(exception)

    request.env.cr.rollback()
    if code in (404, 403):
        try:
            response = cls._serve_fallback()
            if response:
                cls._post_dispatch(response)
                return response
        except werkzeug.exceptions.Forbidden:
            # Rendering does raise a Forbidden if target is not visible.
            pass # Use default error page handling.
    elif code == 500:
        values = cls._get_values_500_error(request.env, values, exception)
    try:
        code, html = cls._get_error_html(request.env, code, values)
    except Exception:
        _logger.exception("Couldn't render a template for http status %s", code)
        code, html = 418, request.env['ir.ui.view']._render_template('http_routing.http_error', values)

    response = Response(html, status=code, content_type='text/html;charset=utf-8')
    cls._post_dispatch(response)
    return response
```

- **583–588**: сначала базовый ответ. Меняется только **фронтенд** (`request.is_frontend`, его ставит `_match` из `http_routing`; для ненайденного пути — `True`, строки 489–491) и только если базовый ответ — `HTTPException`. JSON-RPC ответы и бэкенд не трогаются.
- **591–595**: «минимальная настройка» вручную: публичный пользователь, debug, язык/сайт, параметры. Ошибка могла случиться до `_pre_dispatch`.
- **599**: `rollback()` — транзакция запроса уже испорчена, рендерим страницу ошибки в чистой.
- **600–608**: для 404 и 403 **ещё раз** вызывается `_serve_fallback`. Отсюда два следствия: страница сайта может «перекрыть» 403/404 обычного маршрута, а для ненайденного пути на сайте `_serve_fallback` выполняется **дважды** — в `_serve_ir_http_fallback` и здесь (вывод по коду, профайлером я это не замерял).
- **609–615**: для 500 собираются отладочные значения; если сам шаблон ошибки упал — ответ **418** с шаблоном `http_routing.http_error`.
- **617–618**: HTML-ответ проходит через `_post_dispatch` (сессия, заголовки, трекинг сайта).

## 9. Краткое резюме механики

- **Три ветки** `Application.__call__`: статика / `_serve_nodb` / `_serve_db`. `RegistryError` переводит запрос из `_serve_db` в `_serve_nodb`.
- **`_serve_nodb`**: карта только из `server_wide_modules` и только `auth='none'`, без `ir.http`, без курсора, без `retrying`. 404 — статичный HTML `NOT_FOUND_NODB`.
- **Fallback**: `_match` → `NotFound` → `_serve_ir_http_fallback` на RO-курсоре, как public, с `HttpDispatcher`. `_serve_fallback`: вложение с `url` (через `sudo`) → страница сайта → редирект → иначе 404 через `_handle_error`.
- **`_post_dispatch`**: сохранение сессии, `future_response`, `set_csp`. Работает и на RO-курсоре. В nodb вызывается только `Dispatcher.post_dispatch`.
- **`_handle_error`**: вызывается из `_update_served_exception` (после `retrying`) и из `_serve_ir_http_fallback`; в `__call__` без `error_response` — напрямую `dispatcher.handle_error`. `http_routing` рендерит HTML-страницы для фронтенда и повторно пробует `_serve_fallback` для 403/404.

| Точка | db | nodb | Куда ставить override |
| --- | --- | --- | --- |
| `_serve_fallback` | да (только если нет маршрута) | нет | `ir.http` |
| `_post_dispatch` | да | только `Dispatcher.post_dispatch` | `ir.http` |
| `_handle_error` | да | только `dispatcher.handle_error` | `ir.http` или свой `Dispatcher` |

## 10. Практическое задание (локальный Odoo 19)

1. Поднимите Odoo 19 с двумя базами (`lab1`, `lab2`) без `--db-filter`. Откройте в чистом браузере (без cookie) `/web/health`, `/web/health?db_server_status=1`, `/shop` и `/web/database/selector`. Для каждого запроса запишите статус и **по коду** объясните ветку (`_serve_nodb`/`_serve_db`, номер строки).
2. Повторите `/shop` с заголовком `X-Odoo-Database: lab1` (`curl -H`). Что поменялось и почему cookie сессии не появилась (урок 32, `can_save`)?
3. В базе `lab1` (с установленным `website`) отправьте `curl -i -X POST -H 'X-Odoo-Database: lab1' -H 'Content-Type: application/json' -d '{}' http://localhost:8069/no/such/path`. Что пришло: JSON-RPC или HTML? Сверьте с callout в разделе 8.
4. Создайте модуль `x_http_lab`:

```py
# x_http_lab/models/ir_http.py
import logging
import uuid

from odoo import models
from odoo.http import request

_logger = logging.getLogger(__name__)

class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    @classmethod
    def _post_dispatch(cls, response):
        super()._post_dispatch(response)
        response.headers['X-Lab-Request-Id'] = uuid.uuid4().hex
        response.headers['X-Lab-Cursor'] = 'ro' if request.env.cr.readonly else 'rw'

    @classmethod
    def _serve_fallback(cls):
        if request.httprequest.path == '/lab-ping':
            return request.make_json_response({'fallback': True, 'uid': request.env.uid})
        return super()._serve_fallback()

    @classmethod
    def _handle_error(cls, exception):
        _logger.info("lab _handle_error: %s (dispatcher=%s)",
                     type(exception).__name__, type(request.dispatcher).__name__)
        return super()._handle_error(exception)
```

5. Проверьте и запишите заголовки (`curl -i`): `/lab-ping` (какой `uid` и какой курсор?), `/web/login`, `/odoo` после входа, `/no/such/path`, `/web/health` в базе и `/web/health` в ветке nodb (шаг 1). Где `X-Lab-Request-Id` нет и почему?
6. Создайте бинарное вложение с `url = '/lab-file.txt'` сначала от администратора, потом от обычного внутреннего пользователя через интерфейс разработчика или shell (`env['ir.attachment'].with_user(...)`). Что разрешено, что нет (строка кода)? Откройте `/lab-file.txt` в приватном окне.
7. Запустите сервер с `--dev=replica` (урок 35) и снова откройте `/lab-ping` и страницу сайта. Что показывает `X-Lab-Cursor` и колонка режима в строке werkzeug?

Зафиксируйте таблицу «запрос → статус → заголовки → ветка кода (функция и строка)».

## 11. Вопросы экспертного уровня

1. После обновления модуля registry базы `prod` не загружается (ошибка в Python-коде модуля). Опишите по шагам, что увидит пользователь, открывший `/odoo`, и что будет с его сессией. Почему балансировщик, проверяющий `/web/health`, при этом считает инстанс здоровым? Предложите проверку, которая поймает такую поломку, и оцените её стоимость при частых запросах.
2. Заказчик просит: «все ошибки на маршрутах `/api/v1/*` (`type='http'`) должны возвращать JSON `{"error": ..., "code": ...}`, включая 404 на неизвестные адреса под `/api/v1/`». Где вы это сделаете: `ir.http._handle_error`, свой `Dispatcher` (новый `type`) или `_serve_fallback`? Учтите `http_routing`, ветку fallback с `HttpDispatcher` и nodb-ветку. Что сломается у сайта, если ошибиться с порядком `super()`?
3. Почему `_serve_ir_http_fallback` всегда стартует на RO-курсоре, и что произойдёт, если ваш `_serve_fallback` создаёт запись (например, счётчик переходов по коротким ссылкам)? Сколько раз выполнится ваш код на сайте для 404 и при `ro->rw`, и как сделать его безопасным (подсказка: `cr.readonly`, `website` строка 198, урок 35)?
4. Аудит безопасности: в кастомном модуле есть метод, который от `sudo()` создаёт `ir.attachment` с `type='binary'` и `url`, взятым из формы портала. Чем это опасно с учётом `_serve_fallback` и `_get_serve_attachment`? Почему `_check_serving_attachments` не спасает (что именно он проверяет и для кого)? Как исправить?
5. Сравните три места, где Odoo ставит cookie сессии: `Dispatcher.post_dispatch` → `_save_session`, `HttpDispatcher.handle_error` для `SessionExpiredException` и ветку `abort(response)` в `_serve_nodb`/`_serve_db`. Почему в обработчике `SessionExpiredException` cookie ставится вручную? Что случится с сессией, если ваш override `_handle_error` вернёт свой ответ, не вызвав `super()`, для `SessionExpiredException`?

::: tip
Отвечайте своими словами, со ссылками на функции и строки из урока. Этим уроком закрыта теория модуля 6 «HTTP-слой и контроллеры» (уроки 32–37). Следующий модуль по Roadmap — М7 «Процессная модель: воркеры, cron, очереди, bus», первая тема: `ThreadedServer`, `PreforkServer` и `GeventServer` — как `odoo/service/server.py` запускает HTTP-воркеры.
:::
