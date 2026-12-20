---
title: 'auth=''user''/''public''/''none''/''bearer'': _authenticate и _pre_dispatch'
slug: auth-modes-authenticate-pre-dispatch
direction: odoo-technical
module: http
order: 30
level: advanced
kind: lesson
est_minutes: 22
summary: 'Режимы auth у маршрута: как ir.http._authenticate выбирает пользователя, что делает _pre_dispatch и откуда в контроллере берётся request.env.'
outcomes:
- 'Откуда берётся request.env: до всякого auth'
- _authenticate и _authenticate_explicit
- 'check_session: почему смена пароля убивает все сессии'
- Четыре метода auth
prerequisites: []
tags:
- http
- auth
- ir-http
- controllers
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
**Модуль 6 · Урок 34** · \~20 минут чтения · третий урок модуля 6 «HTTP-слой и контроллеры». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/http.py`, `odoo/addons/base/models/ir_http.py`, `odoo/service/security.py` и `odoo/addons/base/models/res_users.py`. Номера строк даны по состоянию ветки на 10.12.2026 (в `ir_http.py` точные, в `http.py` приблизительные, `~`). Многоточие `# ...` означает вырезанные строки. Если что-то не проверено в коде, это сказано прямо.
:::

::: tip
Ответов на уроки 1–33 пока нет, поэтому идём дальше по плану. В уроке 33 мы остановились на порядке вызова в `_serve_ir_http`: `_authenticate` → `_pre_dispatch` → `dispatch` → `_post_dispatch`. Сегодня разбираем первые два шага. Заодно возвращаемся к теме `sudo()` и прав (уроки 21 и 25): именно здесь решается, **под каким пользователем** вообще работает код контроллера.
:::

## 1. Тема и зачем она нужна

Строка `auth='user'` в `@route` кажется простой, но за ней стоит конкретный код, и от него зависят реальные инциденты:

- **«Пользователя внезапно выкинуло на /web/login»** — сменили пароль в другом браузере, и все старые сессии стали недействительны.
- **Интеграция с API-ключом получает 401**, а из браузера тот же маршрут работает (или наоборот).
- **Маршрут с `auth='public'` отдаёт данные анониму**, потому что разработчик поставил `sudo()`, не понимая, что `request.env.user` здесь — public user.
- **Ссылка вида `/my/order/<model(...)>` отдаёт 404 вместо 403**, и непонятно почему.

## 2. Откуда берётся request.env: до всякого auth

`request.env` создаётся **раньше**, чем проверяется `auth`, — в `_serve_db`, сразу после того как получен реестр и RO-курсор (урок 32):

```py
# odoo/http.py ~2358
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
```

- `uid` берётся **из сессии как есть**: на этот момент никто не проверял, что сессия валидна. Это «кандидат» в пользователя.
- `context` тоже из сессии (там лежат `lang`, `tz` и т. п.).
- Дальше всё, что делает `auth`, — это **правка** `request.env`: подтвердить uid, сбросить его, подменить на public user или на пользователя API-ключа.

Сам вызов — в `_serve_ir_http`:

```py
# odoo/http.py ~2452
    def _serve_ir_http(self, rule, args):
        self.registry['ir.http']._authenticate(rule.endpoint)
        self.registry['ir.http']._pre_dispatch(rule, args)
        response = self.dispatcher.dispatch(rule.endpoint, args)
        self.registry['ir.http']._post_dispatch(response)
        return response
```

Обратите внимание: вызывается `self.registry['ir.http']` — модель, а не модуль `http.py`. Все методы ниже — `@classmethod` модели `ir.http`, и любой модуль может их переопределить через `_inherit = 'ir.http'` (так делают `website`, `auth_signup` и др.).

## 3. \_authenticate и \_authenticate\_explicit

```py
# odoo/addons/base/models/ir_http.py 270
    @classmethod
    def _authenticate(cls, endpoint):
        auth = 'none' if http.is_cors_preflight(request, endpoint) else endpoint.routing['auth']
        cls._authenticate_explicit(auth)

    @classmethod
    def _authenticate_explicit(cls, auth):
        try:
            if request.session.uid is not None:
                if not security.check_session(request.session, request.env, request):
                    request.session.logout(keep_db=True)
                    request.env = api.Environment(request.env.cr, None, request.session.context)
            getattr(cls, f'_auth_method_{auth}')()
        except (AccessDenied, http.SessionExpiredException, werkzeug.exceptions.HTTPException):
            raise
        except Exception:
            _logger.info("Exception during request Authentication.", exc_info=True)
            raise AccessDenied()
```

Построчно:

- `is_cors_preflight` (`http.py` \~464) — это `method == 'OPTIONS' and endpoint.routing.get('cors', False)`. Preflight-запрос браузера не несёт cookie, поэтому для него `auth` принудительно `'none'`, иначе CORS для `auth='user'` не работал бы вообще. Сам ответ 204 отдаст позже `pre_dispatch` (раздел 6).
- Если в сессии есть uid — **проверяем сессию** (`check_session`, раздел 4). Не прошла — `logout(keep_db=True)` (база остаётся, пользователь уходит) и `request.env` пересоздаётся с `uid=None`.
- Затем динамический вызов `_auth_method_<auth>`. Это и есть точка расширения: чтобы добавить свой тип `auth='my_token'`, достаточно определить в наследнике `ir.http` метод `_auth_method_my_token`. Декоратор `@route` значение `auth` не валидирует (в уроке 33 мы видели, что он проверяет только `type`) — это мой вывод из кода, ошибка всплывёт только при первом запросе как `AttributeError` → `AccessDenied`.
- Обработка исключений: «ожидаемые» (`AccessDenied`, `SessionExpiredException`, HTTP-исключения werkzeug) пробрасываются как есть, а **любое другое** исключение логируется на уровне INFO и превращается в `AccessDenied`. Следствие для отладки: если ваш `_auth_method_*` падает с `KeyError`, клиент увидит «Access Denied», а трейс будет только в логе на уровне INFO.

## 4. check\_session: почему смена пароля убивает все сессии

```py
# odoo/service/security.py
def check_session(session, env, request=None):
    session._delete_old_sessions()
    # Make sure we don't use a deleted session that can be saved again
    if 'deletion_time' in session and session['deletion_time'] <= time.time():
        return False
    self = env['res.users'].browse(session.uid)
    expected = self._compute_session_token(session.sid)
    if expected:
        if consteq(expected, session.session_token):
            if request:
                env['res.device.log']._update_device(request)
            return True
        # If the session token is not valid, we check if the legacy version works
        # and convert the session token to the new one
        legacy_expected = self._legacy_session_token_hash_compute(session.sid)
        # ...
    return False
```

- `deletion_time` — метка сессий, которые помечены на удаление при ротации (урок 32): такой сессией пользоваться уже нельзя.
- Ожидаемый токен вычисляется заново и сравнивается с сохранённым в сессии через `consteq` — сравнение за постоянное время (защита от timing-атак).
- При успехе обновляется `res.device.log` — это те «Устройства» в настройках безопасности пользователя.
- Есть ветка совместимости: старый формат токена принимается и тут же конвертируется в новый.

Из чего состоит токен:

```py
# odoo/addons/base/models/res_users.py ~835
    def _get_session_token_fields(self):
        return {'id', 'login', 'password', 'active'}

    def _get_session_token_query_params(self):
        database_secret = SQL("SELECT value FROM ir_config_parameter WHERE key='database.secret'")
        # ...
    @tools.ormcache('sid')
    def _compute_session_token(self, sid):
        """ Compute a session token given a session id and a user id """
        field_values = self._session_token_get_values()
        return self._session_token_hash_compute(sid, field_values)
    # ...
    def _session_token_hash_compute(self, sid, field_values):
        # ...
        key_tuple = tuple((k, v) for k, v in field_values if v is not None)
        key = str(key_tuple).encode()
        data = sid.encode()
        h = hmac.new(key, data, sha256)
        return h.hexdigest()
```

- Ключ HMAC — это `database.secret` плюс значения колонок `id`, `login`, `password`, `active` пользователя, данные — `sid`.
- Поменялся **пароль** (хэш), **логин** или пользователя **архивировали** — ключ другой, токены всех существующих сессий больше не совпадают. Так устроен «выход на всех устройствах» без хранения списка сессий.
- Поменялся `database.secret` — разлогинены **все** пользователи базы.
- `@tools.ormcache('sid')` на методе модели: кэш по паре (uid через `self`, sid). Значит, после прямого `UPDATE res_users SET password=...` в SQL старые сессии могут продолжать жить, пока кэш не сброшен. Это вывод из того, как устроен ormcache; механизм сброса этого кэша при `write` я в этом уроке не разбирал — проверьте сами (вопрос 2).
- `None`-значения выкидываются из ключа: комментарий в коде объясняет, что так новые поля, добавленные модулями в `_get_session_token_fields`, не разлогинят всех, пока не заполнены.

## 5. Четыре метода auth

```py
# odoo/addons/base/models/ir_http.py 207
    @classmethod
    def _get_public_users(cls):
        return [request.env['ir.model.data']._xmlid_to_res_model_res_id('base.public_user')[1]]

    @classmethod
    def _auth_method_user(cls):
        if request.env.uid in [None] + cls._get_public_users():
            raise http.SessionExpiredException("Session expired")

    @classmethod
    def _auth_method_none(cls):
        request.env = api.Environment(request.env.cr, None, request.env.context)
        request.env.transaction.default_env = request.env

    @classmethod
    def _auth_method_public(cls):
        if request.env.uid is None:
            public_user = request.env.ref('base.public_user')
            request.update_env(user=public_user.id)
```

- **`user`** ничего не создаёт — только проверяет. Нет uid **или** uid равен public user → `SessionExpiredException`. Public user в списке нужен потому, что в сессии может оказаться id публичного пользователя (например, при работе `website`), и такой «вход» не должен считаться аутентификацией. `_get_public_users` — classmethod, и его переопределяет `website` (у каждого сайта может быть свой public user) — это я знаю по коду website, в этом уроке не цитирую.
- **`public`**: если uid нет — подставляется `base.public_user`. Если пользователь залогинен — остаётся он. Отсюда главное правило: в `auth='public'` `request.env.user` — **либо реальный пользователь, либо public**, никогда не «никто». Права public user обычно минимальны, и именно поэтому возникает соблазн написать `sudo()` — вспомните урок 25.
- **`none`**: uid **принудительно** `None`, даже если пользователь залогинен. Плюс `transaction.default_env` переключается на этот env — он используется, например, когда ORM нужен «какой-то» env транзакции (флаш, пересчёты). `env.user` здесь — пустой рекордсет `res.users`, проверки прав по пользователю работать не будут. Такой маршрут по умолчанию `readonly` (урок 33).

### bearer: API-ключи

```py
# odoo/addons/base/models/ir_http.py 211
    @classmethod
    def _auth_method_bearer(cls):
        headers = request.httprequest.headers
        # ... get_http_authorization_bearer_token(): r"^bearer\s+(.+)$" из "Authorization"
        def check_sec_headers():
            return (
                headers.get("Sec-Fetch-Dest") == "document"
                and headers.get("Sec-Fetch-Mode") == "navigate"
                and headers.get("Sec-Fetch-Site") in ('none', 'same-origin')
                and headers.get("Sec-Fetch-User") == "?1"
            )

        if token := get_http_authorization_bearer_token():
            # 'rpc' scope does not really exist, we basically require a global key (scope NULL)
            uid = request.env['res.users.apikeys']._check_credentials(scope='rpc', key=token)
            if not uid:
                e = "Invalid apikey"
                raise Unauthorized(e, www_authenticate=WWWAuthenticate('bearer'))
            if request.env.uid and request.env.uid != uid:
                e = "Session user does not match the used apikey."
                raise AccessDenied(e)
            request.update_env(user=uid)
            request.session.can_save = False  # stateless
        elif not request.env.uid:
            e = "User not authenticated, use an API Key with a Bearer Authorization header."
            raise Unauthorized(e, www_authenticate=WWWAuthenticate('bearer'))
        elif not check_sec_headers():
            e = 'Missing "Authorization" or Sec-headers for interactive usage.'
            raise werkzeug.exceptions.Unauthorized(e, www_authenticate=WWWAuthenticate('bearer'))
        cls._auth_method_user()
```

Три ветки:

1. **Есть заголовок** `Authorization: Bearer <key>` → ключ проверяется в `res.users.apikeys` со scope `'rpc'`. Комментарий честно говорит: такого scope «на самом деле нет», то есть подходит только глобальный ключ (scope NULL). Если при этом есть сессия другого пользователя — `AccessDenied`. Иначе env переключается на владельца ключа, а сессия помечается `can_save = False`: cookie не выставится, на диск ничего не запишется. Вместе с `save_session=False` по умолчанию из декоратора (урок 33) это и есть stateless.
2. **Нет ключа и нет сессии** → 401 с заголовком `WWW-Authenticate: Bearer`.
3. **Нет ключа, но есть сессия** → допускается **только интерактивная навигация браузера**: пользователь сам открыл URL (`Sec-Fetch-User: ?1`, `Mode: navigate`, `Dest: document`, сайт `none`/`same-origin`). `fetch()` из JS, форма с чужого сайта или `<img src>` этих заголовков не дают — это защита от CSRF без CSRF-токена.

В конце всегда вызывается `_auth_method_user()`: public user через bearer не пройдёт.

## 6. Что происходит при отказе

`SessionExpiredException` превращается в ответ диспетчером (урок 33), и для разных типов по-разному:

```py
# odoo/http.py ~2596  (HttpDispatcher.handle_error)
        if isinstance(exc, SessionExpiredException):
            session = self.request.session
            was_connected = session.uid is not None
            session.logout(keep_db=True)
            response = self.request.redirect_query('/web/login', {'redirect': self.request.httprequest.full_path})
            if was_connected:
                root.session_store.rotate(session, self.request.env)
                response.set_cookie('session_id', session.sid, max_age=get_session_max_inactivity(self.request.env), httponly=True)
            return response
```

```py
# odoo/http.py ~2697  (JsonRPCDispatcher.handle_error)
        elif isinstance(exc, SessionExpiredException):
            error['code'] = 100
            error['message'] = "Odoo Session Expired"
```

- `type='http'`: редирект на `/web/login?redirect=<исходный путь>`; если пользователь был залогинен — сессия ещё и **ротируется** (новый sid в cookie).
- `type='jsonrpc'`: HTTP-ответ с JSON-ошибкой `code: 100` — именно по этому коду веб-клиент показывает «сессия истекла».
- `bearer`: `Unauthorized` — HTTP-исключение werkzeug, оно отдаётся как есть, с кодом 401.
- Любое «чужое» исключение из auth → `AccessDenied` (раздел 3); в `_update_served_exception` (\~2428) у него подавляется трейсбек (`suppress_traceback()`).

Ещё один путь — когда маршрут не найден. `_serve_ir_http_fallback` (\~2433) вызывает `_authenticate_explicit('public')`, а затем `_serve_fallback` (отдача вложений по URL, у `website` — страницы и редиректы). То есть **404-страница и fallback всегда работают как `auth='public'`**.

## 7. \_pre\_dispatch: что происходит после auth

```py
# odoo/addons/base/models/ir_http.py 297
    @classmethod
    def _pre_dispatch(cls, rule, args):
        ICP = request.env['ir.config_parameter'].with_user(SUPERUSER_ID)
        try:
            key = 'web.max_file_upload_size'
            if (value := ICP.get_param(key, None)) is not None:
                request.httprequest.max_content_length = int(value)
        except ValueError:  # better not crash on ALL requests
            _logger.error(...)

        request.dispatcher.pre_dispatch(rule, args)

        env = request.env if request.env.uid else request.env['base'].with_user(SUPERUSER_ID).env
        request.update_context(lang=get_lang(env).code)

        for key, val in list(args.items()):
            if not isinstance(val, models.BaseModel):
                continue
            args[key] = val.with_env(request.env)

        for key, val in list(args.items()):
            if not isinstance(val, models.BaseModel):
                continue
            try:
                # explicitly crash now, instead of crashing later
                args[key].check_access('read')
            except (odoo.exceptions.AccessError, odoo.exceptions.MissingError) as e:
                if handle_error := rule.endpoint.routing.get('handle_params_access_error'):
                    if response := handle_error(e, **args):
                        werkzeug.exceptions.abort(response)
                if request.env.user.is_public or isinstance(e, odoo.exceptions.MissingError):
                    raise werkzeug.exceptions.NotFound() from e
                raise
```

Построчно:

- Лимит загрузки: системный параметр `web.max_file_upload_size` (по комментарию в коде дефолт базы — 128 МиБ). Он ставится **до** `dispatcher.pre_dispatch`, чтобы per-route `max_content_length` из `@route` мог его перекрыть.
- `dispatcher.pre_dispatch` (`http.py` \~2490) — общая часть для всех типов: `session.can_save &= routing.get('save_session', True)`, CORS-заголовки, ответ **204** на preflight `OPTIONS` через `abort()`, и `max_content_length` маршрута.
- Язык: `get_lang(env)` проверяет, что `lang` из контекста установлен в базе, иначе берёт запасной (по комментарию — язык компании, английский или первый установленный). Для `auth='none'` используется суперпользовательский env, потому что у uid=None нет своего env с правами.
- **Рекордсеты из URL** (конвертеры `model(...)`/`models(...)`, урок 33) создаются при матчинге — ещё до auth. Поэтому их сначала **перепривязывают** к итоговому `request.env` (комментарий: «Replace uid and lang placeholder»), а потом проверяют `check_access('read')` (урок 19–20: ACL + record rules).
- Нет доступа или записи нет: сначала шанс кастомному `handle_params_access_error` из `@route`; если он вернул ответ — отдаётся он. Иначе: для **public user** или для `MissingError` — **404** (не раскрываем анониму, что запись существует), для залогиненного — `AccessError` как есть.

## 8. Сводка механики

| auth | Что делает с `request.env` | Когда отказ | Ответ при отказе |
| --- | --- | --- | --- |
| `user` | ничего, только проверка | uid None или public user | http: редирект на /web/login; jsonrpc: code 100 |
| `public` | uid None → `base.public_user` | не бывает | — |
| `none` | uid принудительно None, `default_env` | не бывает | — |
| `bearer` | uid владельца API-ключа, `can_save=False` | неверный ключ / нет ключа и сессии / нет Sec-Fetch-\* | 401 + `WWW-Authenticate: Bearer` |

- `request.env` рождается в `_serve_db` из сессии, `auth` его только правит.
- Перед любым методом сессия с uid проверяется `check_session`: HMAC от sid с ключом из `database.secret` + id/login/password/active.
- Свой тип аутентификации = метод `_auth_method_<name>` в наследнике `ir.http`.
- Рекорды из URL перепривязываются к итоговому env и проверяются на чтение до вызова контроллера.

## 9. Практическое задание (локальный Odoo 19)

1. Создайте модуль `x_auth_lab` с контроллером из четырёх маршрутов `type='http'`: `/x/auth/user`, `/x/auth/public`, `/x/auth/none`, `/x/auth/bearer` с соответствующим `auth`. Каждый возвращает строку вида `f"uid={request.env.uid} su={request.env.su} lang={request.env.lang}"`. Для `auth='none'` добавьте `readonly=False` и посмотрите разницу в логе.
2. Если на сервере несколько баз — задайте `--db-filter` или передавайте заголовок `X-Odoo-Database` (урок 32).
3. Без cookie: `curl -i http://localhost:8069/x/auth/...` для всех четырёх. Запишите коды ответов, заголовки `Location` и `WWW-Authenticate`.
4. Создайте API-ключ своему пользователю (в настройках пользователя, раздел безопасности учётной записи) и повторите запрос к `/x/auth/bearer` с `-H "Authorization: Bearer <ключ>"`. Проверьте, есть ли в ответе `Set-Cookie`.
5. Залогиньтесь в браузере, откройте `/x/auth/bearer` в адресной строке, а потом вызовите тот же URL через `fetch()` из консоли DevTools. Объясните разницу по коду раздела 5.
6. Добавьте маршрут `/x/partner/<model("res.partner"):partner>` с `auth='public'`. Откройте его анонимно для партнёра компании и для несуществующего id, затем залогиненным. Добавьте `handle_params_access_error`, который возвращает свой ответ, и проверьте, что он срабатывает.
7. Залогиньтесь в двух браузерах, смените пароль в одном и обновите страницу `/x/auth/user` и `/x/auth/public` во втором. Что напечатал `public`?
8. Бонус: определите в наследнике `ir.http` метод `_auth_method_x_header`, который пускает по секретному заголовку и делает `request.update_env(user=...)`, и повесьте его на маршрут `auth='x_header'`. Специально уроните его с `KeyError` и найдите в логе строку «Exception during request Authentication.».

## 10. Вопросы экспертного уровня

1. Почему `_auth_method_user` отвергает не только `uid=None`, но и public user? Как сессия вообще может содержать id public user, и почему `_get_public_users` сделан методом, который можно переопределить, а не константой?
2. Пользователь сменил пароль в браузере A. Опишите по шагам, что произойдёт в браузере B при следующем запросе к маршруту `auth='public'` и к маршруту `auth='user'` (какие функции, какой env, какой ответ). Что изменится, если пароль поменяли не через ORM, а прямым `UPDATE` в SQL, и почему здесь важен `@tools.ormcache('sid')`?
3. Залогиненный пользователь вызывает `auth='bearer'`-маршрут через `fetch()` из JS веб-клиента без заголовка Authorization и получает 401. Какую атаку предотвращает `check_sec_headers`, и почему для `auth='user'`-маршрутов `type='http'` та же задача решается иначе?
4. Зачем `_authenticate` принудительно ставит `auth='none'` для CORS preflight, и где именно формируется ответ 204? Что сломалось бы, если бы preflight шёл через `_auth_method_user`?
5. Маршрут `/my/order/<model("sale.order"):order>`, `auth='public'`. Почему аноним получает 404, а залогиненный клиент без доступа — ошибку доступа? Зачем рекордсет из URL перепривязывается через `with_env(request.env)` перед `check_access`, и какую дыру открыл бы контроллер, который сам делает `order.sudo()` вместо этой проверки?

::: tip
Отвечайте своими словами, со ссылками на функции и строки из урока. Следующая тема (М6): `_serve_db` и `retrying` — RO/RW-курсор и повторы при конфликтах сериализации.
:::
