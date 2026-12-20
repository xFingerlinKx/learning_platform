---
title: Json2Dispatcher и /json/2 — внешний JSON-API Odoo 19, auth='bearer'
slug: json2-dispatcher-external-api
direction: odoo-technical
module: http
order: 50
level: advanced
kind: lesson
est_minutes: 22
summary: 'Новый внешний JSON-API Odoo 19: Json2Dispatcher, маршрут /json/2/<model>/<method>, API-ключи с auth=''bearer'' и readonly-вызовы.'
outcomes:
- Где лежит код
- 'Json2Dispatcher: регистрация и совместимость'
- 'Json2Dispatcher.dispatch: откуда берутся параметры'
- 'handle_error: ошибки становятся HTTP-статусами'
prerequisites: []
tags:
- http
- json-api
- api-keys
- odoo-19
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
**Модуль 6 · Урок 36** · \~20 минут чтения · пятый урок модуля 6 «HTTP-слой и контроллеры». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `addons/rpc/controllers/json2.py`, `addons/rpc/controllers/__init__.py`, `addons/rpc/controllers/jsonrpc.py`, `odoo/http.py`, `odoo/addons/base/models/ir_http.py`, `odoo/service/model.py`, `odoo/orm/decorators.py`, `odoo/orm/models.py`, `odoo/exceptions.py`, `addons/web/controllers/json.py`, плюс документация `odoo/documentation` 19.0 `developer/reference/external_api.rst`. Номера строк даны по коммиту `c18e6df5` (14.12.2026, 03:45 по Минску). Многоточие `# ...` означает вырезанные строки. Если что-то не проверено в коде, это сказано прямо.
:::

::: tip
Ответов на уроки 1–35 пока нет, поэтому идём дальше по плану. В уроках 33–35 мы прошли весь путь запроса: карта маршрутов → `_authenticate` → `_pre_dispatch` → `dispatch` внутри `retrying`. Сегодня смотрим на третий диспетчер, `Json2Dispatcher`, и на контроллер, который на нём построен, — `/json/2/<model>/<method>`. Связь с предыдущими темами: `sudo` и права (урок 21) — через `/json/2` метод выполняется с правами владельца API-ключа, без `sudo`; модель воркеров (М7) — каждый вызов `/json/2` занимает HTTP-воркер на одну транзакцию.
:::

## 1. Тема и зачем она нужна

В Odoo 19 появился новый внешний API: `POST /json/2/<model>/<method>` с заголовком `Authorization: bearer <API-ключ>`. Эндпоинты `/xmlrpc`, `/xmlrpc/2` и `/jsonrpc` в 19.0 объявлены устаревшими, их удаление запланировано на Odoo 22. Значит, все интеграции (1С, маркетплейсы, мобильные приложения, BI) в ближайшие годы будут переезжать на `/json/2`. Что встречается в реальных проектах:

- В логе сервера **ERROR** с текстом «The /xmlrpc, /xmlrpc/2 and /jsonrpc endpoints are deprecated in Odoo 19...»: старый клиент ходит через `/jsonrpc`.
- Интеграция получает названия товаров **на английском**, хотя у пользователя API-ключа язык русский.
- `422 Unprocessable Entity` на `create`, хотя словарь значений правильный: параметр назван не так, как в сигнатуре метода.
- `415 Unsupported Media Type` от клиента, который шлёт `text/plain` или форму.
- `403` при вызове метода, который «точно публичный»: где-то в цепочке наследования он помечен `@api.private`.
- Две операции подряд (`search`, затем `write`) дают гонку: между вызовами другая транзакция успела поменять данные.

Все эти случаи объясняются кодом на \~90 строк контроллера и \~60 строк диспетчера.

## 2. Где лежит код

Контроллер — в модуле `rpc` (`addons/rpc`), а не в `web` и не в `base`:

```py
# addons/rpc/__manifest__.py 1-15 (сокращено)
{
    'name': 'RPC endpoints',
    # ...
    'depends': ["base"],
    'category': 'Extra Tools',
    'auto_install': True,
    # ...
}
```

- `auto_install: True` при единственной зависимости `base` означает, что модуль ставится автоматически в любую базу. Отдельно его включать не надо.
- В этом же модуле живут устаревшие `/xmlrpc` и `/jsonrpc`. В `controllers/__init__.py` лежит текст предупреждения `RPC_DEPRECATION_NOTICE` («deprecated in Odoo 19 and scheduled for removal in Odoo 22»), а `controllers/jsonrpc.py` пишет его через `logger.warning(RPC_DEPRECATION_NOTICE, __name__)` при **каждом** вызове `/jsonrpc`. В тексте предупреждения написано, как его заглушить: `--log-handler <logger>:ERROR`.

Диспетчер `Json2Dispatcher` — в ядре, `odoo/http.py`, рядом с `HttpDispatcher` и `JsonRPCDispatcher` из урока 33.

## 3. Json2Dispatcher: регистрация и совместимость

```py
# odoo/http.py 2470-2477
class Dispatcher(ABC):
    routing_type: str
    mimetypes: collections.abc.Collection[str] = ()

    @classmethod
    def __init_subclass__(cls):
        super().__init_subclass__()
        _dispatchers[cls.routing_type] = cls
```

```py
# odoo/http.py 2713-2723
class Json2Dispatcher(Dispatcher):
    routing_type = 'json2'
    mimetypes = ('application/json',)

    def __init__(self, request):
        super().__init__(request)
        self.jsonrequest = None

    @classmethod
    def is_compatible_with(cls, request):
        return request.httprequest.mimetype in cls.mimetypes or not request.httprequest.content_length
```

- `__init_subclass__` срабатывает при объявлении класса: `_dispatchers['json2'] = Json2Dispatcher`. Поэтому `@route(type='json2')` проходит проверку `assert routing.get('type', 'http') in _dispatchers.keys()` в декораторе `route` (урок 33).
- `is_compatible_with`: запрос подходит, если тип тела `application/json` **или тела нет совсем** (`content_length` пустой или 0). Второе условие нужно, чтобы вызвать метод без параметров, например `POST` без тела.
- В отличие от `JsonRPCDispatcher` (`application/json` и `application/json-rpc`), здесь только `application/json`.

Где это проверяется:

```py
# odoo/http.py 2272-2289
    def _set_request_dispatcher(self, rule):
        routing = rule.endpoint.routing
        dispatcher_cls = _dispatchers[routing['type']]
        if (not is_cors_preflight(self, rule.endpoint)
            and not dispatcher_cls.is_compatible_with(self)):
            compatible_dispatchers = [
                disp.routing_type
                for disp in _dispatchers.values()
                if disp.is_compatible_with(self)
            ]
            e = (f"Request inferred type is compatible with {compatible_dispatchers} "
                 f"but {routing['routes'][0]!r} is type={routing['type']!r}.\n\n"
                 "Please verify the Content-Type request header and try again.")
            # werkzeug doesn't let us add headers to UnsupportedMediaType
            # so use the following (ugly) to still achieve what we want
            res = UnsupportedMediaType(e).get_response()
            res.headers['Accept'] = ', '.join(dispatcher_cls.mimetypes)
            raise UnsupportedMediaType(response=res)
        self.dispatcher = dispatcher_cls(self)
```

- Вызывается из `_serve_db` сразу после `_match`, **до** `retrying` и до аутентификации. Неверный `Content-Type` получает 415 ещё на RO-курсоре, без проверки ключа.
- В ответе 415 есть заголовок `Accept: application/json` (список `mimetypes` диспетчера) и подсказка, с какими типами маршрутов совместим запрос.
- `is_cors_preflight`: для CORS-запроса `OPTIONS` проверка пропускается (урок 34).

## 4. Json2Dispatcher.dispatch: откуда берутся параметры

```py
# odoo/http.py 2725-2744
    def dispatch(self, endpoint, args):
        # "args" are the path parameters, "id" in /web/image/<id>
        if self.request.httprequest.content_length:
            try:
                self.jsonrequest = self.request.get_json_data()
            except ValueError as exc:
                e = f"could not parse the body as json: {exc.args[0]}"
                raise werkzeug.exceptions.BadRequest(e) from exc
        try:
            self.request.params = self.jsonrequest | args
        except TypeError:
            self.request.params = dict(args)  # make a copy

        if self.request.db:
            result = self.request.registry['ir.http']._dispatch(endpoint)
        else:
            result = endpoint(**self.request.params)
        if isinstance(result, Response):
            return result
        return self.request.make_json_response(result)
```

Построчно:

- `args` — параметры из пути URL. Для `/json/2/res.partner/search_read` это `{'__model__': 'res.partner', '__method__': 'search_read'}`.
- Тело есть → разбираем JSON. Битый JSON → `BadRequest` (400) с текстом ошибки парсера.
- `self.jsonrequest | args` — слияние словарей, **правый операнд побеждает**. Если клиент положит в тело `"__model__": "res.users"`, значение из пути всё равно перезапишет его.
- `except TypeError`: если тела нет (`jsonrequest is None`) или тело — не JSON-объект (массив `[...]`, число, `null`), оператор `|` падает с `TypeError`. Тогда параметрами становятся **только** параметры пути, а тело молча игнорируется. Ошибки клиент не получит, метод вызовется без аргументов.
- Сравните с `JsonRPCDispatcher` (урок 33): там параметры лежат в `params` внутри конверта `{"jsonrpc": "2.0", "params": {...}}`. Здесь конверта нет, тело и есть параметры.
- С базой вызов идёт через `ir.http._dispatch` (проверка captcha, если она задана в маршруте, затем `endpoint(**request.params)`), без базы — напрямую.
- `Response` возвращается как есть. Всё остальное сериализует `make_json_response`: `json.dumps(data, ensure_ascii=False, default=json_default)` (`odoo/http.py` 2150-2167). Ответ — **голый JSON** без `jsonrpc`/`id`/`result`, статус 200.
- `json_default` (`odoo/tools/json.py` 62-76): `datetime` и `date` → строка формата ORM (`fields.Datetime.to_string`), `bytes` → `decode()`, `Domain` → список, всё остальное — `str(obj)`. Поэтому `Decimal` или рекордсет внутри словаря не вызовет ошибку сериализации, а превратится в строку вида `res.partner(1,)`.

## 5. handle\_error: ошибки становятся HTTP-статусами

```py
# odoo/http.py 2746-2768
    def handle_error(self, exc: Exception) -> collections.abc.Callable:
        if isinstance(exc, HTTPException) and exc.response:
            return exc.response

        headers = None
        if isinstance(exc, (UserError, SessionExpiredException)):
            status = exc.http_status
            body = serialize_exception(exc)
        elif isinstance(exc, HTTPException):
            status = exc.code
            body = serialize_exception(
                exc,
                message=exc.description,
                arguments=(exc.description, exc.code),
            )
            # strip Content-Type but keep the remaining headers
            ct, *headers = exc.get_headers()
            assert ct == ('Content-Type', 'text/html; charset=utf-8')
        else:
            status = HTTPStatus.INTERNAL_SERVER_ERROR
            body = serialize_exception(exc)

        return self.request.make_json_response(body, headers=headers, status=status)
```

- Готовый ответ внутри исключения (как у 415 из раздела 3) отдаётся без изменений.
- `UserError` и наследники берут статус из атрибута `http_status` (`odoo/exceptions.py`): `UserError` и `ValidationError` — 422, `AccessDenied` и `AccessError` — 403, `MissingError` — 404, `LockError` — 409. `SessionExpiredException` — 403 (`HTTPStatus.FORBIDDEN`).
- Исключения werkzeug (`NotFound`, `Unauthorized`, `UnprocessableEntity`, `BadRequest`) — их собственный `code`. Заголовки сохраняются, кроме `Content-Type`; например, `WWW-Authenticate: Bearer` у 401.
- Всё прочее (`KeyError` в вашем коде, `psycopg2`-ошибка после пяти повторов `retrying`) — 500.
- Тело ошибки строит `serialize_exception` (`odoo/http.py` 468-478): `name`, `message`, `arguments`, `context` и **`debug` — полный traceback**. Он уходит клиенту всегда, а не только в режиме разработчика. Проверено по коду функции: условия на debug-режим в ней нет.
- Сравните с `JsonRPCDispatcher.handle_error`: там HTTP-статус всегда 200, а ошибка лежит в поле `error` с `code` 0/100/404. Для внешних клиентов JSON-2 удобнее: стандартные HTTP-статусы, retry-логика клиента может различать 409 и 422.

## 6. Контроллер: два маршрута

```py
# addons/rpc/controllers/json2.py 37-56
    # Take over /json/<path:subpath>
    @http.route(
        ['/json/2', '/json/2/<path:subpath>'],
        auth='public',
        type='json2',
        readonly=True,
        methods=['GET', 'POST', 'PUT', 'DELETE', 'PATCH'],
    )
    def web_json_2_404(self, subpath=None):
        e = "Did you mean POST /json/2/<model>/<method>?"
        raise request.not_found(e)

    @http.route(
        '/json/2/<__model__>/<__method__>',
        methods=['POST'],
        auth='bearer',
        type='json2',
        readonly=_web_json_2_rpc_readonly,
        save_session=False,
    )
```

- Первый маршрут — «ловушка». Комментарий «Take over /json/path:subpath» относится к модулю `web`: в `addons/web/controllers/json.py` есть `@http.route('/json/<path:subpath>', auth='user', type='http', readonly=True)`, который делает редирект 307 на `/json/1/<subpath>` (JSON-представление экшенов и видов). Без ловушки неверный запрос к `/json/2/...` ушёл бы в этот редирект; с ней клиент получает понятный JSON-ответ 404 с подсказкой.
- Ловушка `auth='public'` и `readonly=True`: на неверный URL отвечаем без ключа и на RO-курсоре.
- Второй маршрут — рабочий. Только `POST`. `GET /json/2/res.partner/search` не подходит по методу. Как именно werkzeug в этом случае выбирает между `MethodNotAllowed` и ловушкой `<path:subpath>` (у неё есть `GET`), я по исходникам werkzeug не проверял. Ожидаю 404 «Did you mean POST...», проверьте в практике (шаг 5).
- Имена `__model__`/`__method__` с двойным подчёркиванием выбраны так, чтобы не пересечься с параметрами вызываемого метода (`model`, `method`, `name` — обычные имена аргументов в Odoo).
- `auth='bearer'` → декоратор `route` сам ставит `routing.setdefault('save_session', False)` (`odoo/http.py` 827-828, комментарий `# stateless`). Здесь это ещё и задано явно.

## 7. auth='bearer': кто выполняет метод

В уроке 34 мы смотрели `_auth_method_bearer` в общих чертах. Для `/json/2` важны детали:

```py
# odoo/addons/base/models/ir_http.py 235-252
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

- Ключ из заголовка `Authorization: bearer ...` (регистр не важен, регулярка с `re.IGNORECASE`, строки 215-221).
- `scope='rpc'`: комментарий честно говорит, что такого scope «на самом деле нет», то есть подходят ключи без scope (`NULL`). Документация 19.0 при этом называет `rpc` «generic scope» для `auth='bearer'`. Точную SQL-проверку scope в `_check_apikey_credentials` в этом уроке не разбираю.
- Неверный ключ → 401 с `WWW-Authenticate: Bearer`.
- Есть cookie сессии другого пользователя **и** ключ → `AccessDenied` → 403. Защита от путаницы «браузер с сессией A + ключ B».
- `request.update_env(user=uid)` — дальше всё выполняется **от имени владельца ключа**, со всеми ACL и record rules (уроки 19–20). `sudo` нигде не включается.
- Ключа нет, но есть сессия → проходит только «навигация» браузера: `Sec-Fetch-Dest: document`, `Sec-Fetch-Mode: navigate`, `Sec-Fetch-User: ?1`. `fetch()` из JavaScript такие заголовки не получит (там `Sec-Fetch-Mode: cors` или `same-origin`), поэтому JS на чужом сайте с cookie пользователя не может вызвать `/json/2`. Это защита от CSRF. Для POST-маршрута `/json/2/<model>/<method>` эта ветка на практике почти недостижима: навигация браузера — это GET или отправка формы, а форма не пошлёт `application/json`.
- В конце `_auth_method_user()` — отсекаем публичного пользователя.

## 8. readonly: на каком курсоре выполнится метод

```py
# addons/rpc/controllers/json2.py 22-35
class WebJson2Controller(http.Controller):
    def _web_json_2_rpc_readonly(self, rule, args):
        try:
            model_name = args['__model__']
            method_name = args['__method__']
            Model = request.registry[model_name]
        except KeyError:
            # no need of a read/write cursor to send a 404 http error
            return True
        for cls in Model.mro():
            method = getattr(cls, method_name, None)
            if method is not None and hasattr(method, '_readonly'):
                return method._readonly
        return False
```

Вызывается из `_serve_db` (урок 35):

```py
# odoo/http.py 2370-2372
                readonly = rule.endpoint.routing['readonly']
                if callable(readonly):
                    readonly = readonly(rule.endpoint.func.__self__, rule, args)
```

- Функция получает экземпляр контроллера, правило и параметры **пути**. Тело запроса здесь не читается (в отличие от `_call_kw_readonly` в `addons/web/controllers/dataset.py` 15-26, которой приходится разбирать JSON-тело `params`). В `/json/2` модель и метод — в URL, поэтому решение принимается дёшево.
- Модели нет → `True`: ошибку 404 можно отдать и на RO-курсоре.
- Обход MRO: берётся **первый** найденный атрибут `_readonly`. `@api.readonly` (`odoo/orm/decorators.py` 345-354) просто ставит `method._readonly = True`. Если вы переопределили `search_read` без декоратора, `getattr` по классам MRO дойдёт до `BaseModel.search_read`, где `_readonly = True`, и метод **останется readonly**. Чтобы сделать override с записью «честно RW», нужно явно поставить `_readonly = False` на свою функцию (вывод из кода, а не из документации).
- В `odoo/orm/models.py` 19.0 `@api.readonly` стоят у `search_count`, `search`, `search_fetch`, `name_search`, `read_group`, `read`, `search_read`.
- Без реплики (`db_replica_host` и др.) RO-флаг почти ничего не меняет (урок 35). С репликой `search_read` через `/json/2` уходит на реплику, а запись внутри такого метода даёт `ReadOnlySqlTransaction` и повтор на RW (`ro->rw` в логе werkzeug).

## 9. web\_json\_2\_rpc: вызов метода

```py
# addons/rpc/controllers/json2.py 57-90
    def web_json_2_rpc(
        self,
        __model__: str,
        __method__: str,
        ids: Sequence[int] = (),
        context: Mapping[str, Any] = frozendict(),
        **kwargs,
    ):
        try:
            Model = request.env[__model__].with_context(context)
        except KeyError as exc:
            e = f"the model {__model__!r} does not exist"
            raise NotFound(e) from exc

        try:
            func = get_public_method(Model, __method__)
        except AttributeError as exc:
            raise NotFound(exc.args[0]) from exc
        if hasattr(func, '_api_model') and ids:
            e = f"cannot call {__model__}.{__method__} with ids"
            raise UnprocessableEntity(e)

        records = Model.browse(ids)
        signature = inspect.signature(func)
        try:
            signature.bind(records, **kwargs)
        except TypeError as exc:
            raise UnprocessableEntity(exc.args[0]) from exc

        result = func(records, **kwargs)
        if isinstance(result, BaseModel):
            result = result.ids

        return result
```

Построчно:

- `ids` и `context` — зарезервированные ключи тела. Всё остальное попадает в `**kwargs` и станет **именованными** аргументами метода. Позиционных аргументов в JSON-2 нет вообще.
- `with_context(context)`: в `odoo/orm/models.py` 6058 `context = dict(ctx if ctx is not None else self.env.context, **overrides)`. Переданный словарь **заменяет** контекст целиком. Значение по умолчанию — `frozendict()`, а не `None`, поэтому без ключа `context` в теле контекст будет **пустым**: ни `lang`, который `_pre_dispatch` положил в `request.env`, ни `tz`, ни `allowed_company_ids`. Отсюда английские названия в интеграции. Документация так и советует: `"context": {"lang": "en_US"}`. `call_kw` из `/web/dataset/call_kw` ведёт себя так же (`kwargs.pop('context', None) or {}` → `with_context(context)`), но веб-клиент всегда шлёт полный контекст, поэтому там проблема не видна.
- Неизвестная модель → `KeyError` → 404.
- `get_public_method` (`odoo/service/model.py` 45-71), общий для `/json/2` и `call_kw`:

```py
# odoo/service/model.py 52-71
    assert isinstance(model, BaseModel)
    e = f"Private methods (such as '{model._name}.{name}') cannot be called remotely."
    if name.startswith('_') or name in _UNSAFE_ATTRIBUTES:
        raise AccessError(e)

    cls = type(model)
    method = getattr(cls, name, None)
    if not callable(method):
        raise AttributeError(f"The method '{model._name}.{name}' does not exist")  # noqa: TRY004
    if method == getattr(model, name, None):  # classmethod, staticmethod
        e = f"The method '{model._name}.{name}' cannot be called remotely."
        raise AccessError(e)

    for mro_cls in cls.mro():
        if not (cla_method := getattr(mro_cls, name, None)):
            continue
        if getattr(cla_method, '_api_private', False):
            raise AccessError(e)

    return method
```

- Имя с `_` или из списка `_UNSAFE_ATTRIBUTES` (`odoo/tools/safe_eval.py`: `mro`, `f_globals` и т. п.) → `AccessError` → 403.
- Метода нет или это не callable (поле!) → `AttributeError` → контроллер превращает в 404.
- `classmethod`/`staticmethod` → 403. Проверка хитрая: у обычного метода `getattr(cls, name)` — функция, а `getattr(model, name)` — bound method, они не равны. У статического метода оба вызова вернут одну и ту же функцию.
- `@api.private` **где угодно в MRO** → 403. Логика обратная `readonly`: приватность нельзя снять переопределением. В 19.0 `@api.private` стоит, например, у `search_fetch`, `fetch`, `check_access`, `exists`, `init`. Поэтому `search_fetch` через `/json/2` не вызвать, а `search_read` можно.
- `func` — **несвязанная** функция класса. Отсюда вызов `func(records, **kwargs)` с явным `self`.
- `hasattr(func, '_api_model') and ids` → 422. `@api.model` и `create` (декоратор `model_create_multi` ставит `create._api_model = True`, `odoo/orm/decorators.py` 371) нельзя звать с `ids`. Обратного запрета нет: метод записи без `ids` вызовется на **пустом** рекордсете.
- `signature.bind(records, **kwargs)` — проверка аргументов **до** вызова. Лишний или пропущенный параметр → `TypeError` → 422 с текстом вида «missing a required argument: 'vals\_list'». Важно: `inspect.signature` идёт по `__wrapped__`, поэтому для `create` проверяется сигнатура обёртки `create(self, vals_list)`, и параметр в теле должен называться `vals_list` (обёртка принимает и один словарь, и список). `{"vals": {...}}` даст 422.
- Результат-рекордсет → `.ids`, список. В `call_kw` для `create` есть особый случай (`result.id`, если передан один словарь); в `/json/2` его нет, `create` **всегда возвращает список id**.

## 10. Транзакция: один вызов = одна транзакция

Весь `web_json_2_rpc` выполняется внутри `retrying` из урока 35: commit при успехе, rollback при ошибке, до 5 повторов при конфликтах сериализации. Документация 19.0 (раздел Transaction) прямо говорит: цепочку вызовов в одну транзакцию собрать **нельзя**; если нужна атомарность (резерв, оплата), пишите **один** публичный метод (обычно `action_*`), который делает всё сразу. `search_read` атомарен, а пара `search` + `read` — нет: между ними запись могут удалить, и `read` упадёт с `MissingError` (404).

Следствия для проектирования интеграционного API на 19:

- Публичный метод модели = контракт внешнего API. Всё, что не должно вызываться снаружи, — с `_` или `@api.private`.
- Именованные параметры метода — это поля JSON. Переименование аргумента ломает клиентов (422).
- Метод может выполниться до 5 раз (`retrying`): внешние побочные эффекты — через `cr.postcommit` (урок 35).

## 11. Краткое резюме механики

1. `_match` находит `/json/2/<__model__>/<__method__>`; `_set_request_dispatcher` проверяет `Content-Type` (`application/json` или пустое тело), иначе 415 с `Accept`.
2. `readonly` считает `_web_json_2_rpc_readonly` по параметрам пути: первый `_readonly` в MRO; нет модели — RO.
3. Внутри `retrying`: `_auth_method_bearer` — ключ без scope → `update_env(user=uid)`, сессия не сохраняется; без ключа — только сессия плюс `Sec-Fetch`-навигация.
4. `Json2Dispatcher.dispatch`: тело-объект `|` параметры пути (путь важнее); тело не объект — игнорируется.
5. `web_json_2_rpc`: `with_context(context)` заменяет контекст (без `context` он пустой), `get_public_method` (не `_`, не `@api.private` в MRO, не static/classmethod), `@api.model` + `ids` → 422, `signature.bind` → 422, рекордсет → `ids`.
6. Ответ — голый JSON 200. Ошибки — HTTP-статусы (`http_status` у `UserError`, `code` у werkzeug, иначе 500), в теле `name`/`message`/`arguments`/`context`/`debug`.

## 12. Практическое задание (локальный Odoo 19)

Цель — своими глазами увидеть каждую ветку кода из уроков 35–36. Вы работаете с вашей локальной базой (дальше `mydb`, порт 8069).

1. Создайте API-ключ: Preferences → Account Security → New API Key (документация 19.0: описание и срок действия обязательны, срок не больше трёх месяцев). Сохраните его в переменную `KEY`.
2. Модуль `x_json2_lab` с моделью `x.json2.lab` (поле `name`, Char) и тремя методами:

```py
from odoo import api, fields, models

class XJson2Lab(models.Model):
    _name = 'x.json2.lab'
    _description = 'JSON-2 lab'

    name = fields.Char()

    @api.readonly
    def lab_read(self):
        return self.env.cr.readonly

    def lab_write(self, new_name):
        self.write({'name': new_name})
        return {'lang': self.env.context.get('lang'), 'ctx': dict(self.env.context)}

    @api.private
    def lab_secret(self):
        return 'secret'
```

Не забудьте ACL для `base.group_user` в `ir.model.access.csv` (урок 19).

3. Вызовите `curl` и запишите HTTP-статус и тело для каждого случая:
   - `POST /json/2/x.json2.lab/create` с `{"vals_list": {"name": "A"}}` → список id; то же с `{"vals": {...}}` → 422.
   - `lab_write` с `{"ids": [1], "new_name": "B"}` без `context` и с `"context": {"lang": "ru_RU"}` — сравните `ctx`.
   - `lab_secret` → 403; `_lab_hidden` (любое имя с `_`) → 403; `name` (это поле, а не метод) → ожидаемо 404.
   - `create` с `"ids": [1]` → 422.
   - тело `[1, 2]` вместо объекта для `lab_write` — что пришло в метод?
   - `Content-Type: text/plain` → 415, посмотрите заголовок `Accept`.
   - неверный ключ → 401 и `WWW-Authenticate`.
4. Запустите сервер с `--dev=replica` (урок 35) и вызовите `lab_read` и `lab_write`. Сравните режим `ro`/`rw` в строке werkzeug и значение `cr.readonly`, которое вернул `lab_read`.
5. Отправьте `GET /json/2/x.json2.lab/lab_read`, `GET /json/2` и `POST /json/2/x.json2.lab` (без метода). Запишите статусы и тела: так вы проверите поведение ловушки `web_json_2_404` (раздел 6).
6. Вызовите старый `/jsonrpc` (`service: "object"`, `method: "execute_kw"`) и найдите в логе предупреждение об устаревании.

Зафиксируйте таблицу «запрос → статус → почему (функция и строка)».

## 13. Вопросы экспертного уровня

1. Интеграция вызывает `POST /json/2/product.template/search_read` с `{"domain": [...], "fields": ["name"]}` от пользователя с языком `ru_RU` и получает английские названия. Объясните по коду, почему так, и сравните с `/web/dataset/call_kw`. Какие ещё ключи контекста потеряются и чем это опасно в мультикомпании (подсказка: посмотрите, что делает `env.companies` без `allowed_company_ids`)?
2. В модуле переопределён `res.partner.search_read`: перед `super()` он пишет запись в `x.audit.log`, декоратора нет. На каком курсоре выполнится вызов через `/json/2` без реплики и с репликой? Что будет в логе и сколько раз выполнится метод? Как исправить корректно, не трогая базовый `search_read`?
3. Почему `@api.private` проверяется по **всему** MRO, а `_readonly` берётся у **первого** найденного? Какая угроза безопасности была бы, если бы приватность тоже бралась «по первому найденному»?
4. Клиент отправляет тело `[{"name": "X"}]` (массив) в `POST /json/2/res.partner/create`. Какой статус и текст он получит, и в какой строке какого файла теряется тело? Предложите override (где именно: `Json2Dispatcher`, контроллер или `ir.http`), чтобы такие запросы получали 400, и оцените, что он может сломать.
5. Вы проектируете внешний API для резервирования товара на складе: «проверить остаток → зарезервировать → вернуть номер резерва». Почему нельзя делать это тремя вызовами `/json/2`? Опишите метод модели (имя, декораторы, сигнатура, обработка повторов `retrying`, коды ошибок 409/422), какие права нужны владельцу API-ключа и почему `sudo()` внутри метода — плохая идея без дополнительных проверок (уроки 21, 25). Учтите, что `debug` с трейсбеком уходит клиенту.

::: tip
Отвечайте своими словами, со ссылками на функции и строки из урока. Следующая тема (М6): `_serve_nodb` и fallback — `_serve_ir_http_fallback`, `ir.http._serve_fallback`, `_handle_error` и `_post_dispatch` как точки расширения `ir.http`.
:::
