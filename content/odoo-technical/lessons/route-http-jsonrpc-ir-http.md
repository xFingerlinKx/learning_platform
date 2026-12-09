---
title: '@route, type=''http'' и ''jsonrpc'' — как ir.http строит карту маршрутов'
slug: route-http-jsonrpc-ir-http
direction: odoo-technical
module: http
order: 20
level: advanced
kind: lesson
est_minutes: 22
summary: 'Как @route превращается в правила werkzeug: метаданные декоратора, Controller, слияние маршрутов, карта в ir.http, выбор диспетчера http или jsonrpc и вызов метода.'
outcomes:
- Что делает декоратор route и как регистрируются контроллеры по модулям
- Как _generate_routing_rules склеивает наследование контроллеров из разных модулей
- Как строится карта маршрутов в ir.http и почему у каждой базы она своя
- Как выбирается диспетчер http или jsonrpc и как он вызывает метод
prerequisites: []
tags:
- http
- route
- controllers
- ir-http
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/http.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/http.py
- title: odoo/addons/base/models/ir_http.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_http.py
- title: odoo/orm/registry.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Второй урок модуля 6 «HTTP-слой и контроллеры». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/http.py`, `odoo/addons/base/models/ir_http.py` и `odoo/orm/registry.py`. Номера строк даны по состоянию ветки на момент подготовки урока, поэтому они приблизительные (`~`). Многоточие `# ...` в коде означает, что я вырезал строки, не относящиеся к теме. Если что-то не проверено в коде, это сказано прямо.
:::

::: tip
В уроке 32 мы дошли до `_serve_db`: реестр, RO-курсор, `env` из сессии. Сегодня разбираем, что происходит дальше: как `@route` превращается в правило werkzeug, как Odoo склеивает наследование контроллеров из разных модулей, почему у каждой базы своя карта маршрутов и как выбирается диспетчер `http` или `jsonrpc`.
:::

## 1. Тема и зачем она нужна

`@http.route` выглядит как обычный декоратор Flask, но внутри устроен иначе: декоратор почти ничего не делает, а вся работа происходит позже, когда `ir.http` строит карту маршрутов для конкретной базы. Отсюда растут реальные проблемы:

- **«Мой override контроллера не работает»** или работает только в одной из баз на сервере.
- **Два модуля переопределили один маршрут**, и неясно, чей `auth` или `csrf` победил.
- **Интеграция получает 415 Unsupported Media Type** или «Session expired (invalid CSRF token)» на POST.
- **Маршрут с `auth='none'` пишет в базу**, и в логе появляется «retrying with a read/write cursor».
- Параметры запроса «теряются», потому что метод их не объявил.

## 2. Декоратор `route`: только метаданные

```python
# odoo/http.py ~754
def route(route=None, **routing):
    # ... (docstring: type, auth, methods, cors, csrf, readonly, captcha, save_session)
    def decorator(endpoint):
        fname = f"<function {endpoint.__module__}.{endpoint.__name__}>"

        # Sanitize the routing
        if routing.get('type') == 'json':
            warnings.warn(
                "Since 19.0, @route(type='json') is a deprecated alias to @route(type='jsonrpc')",
                DeprecationWarning,
                stacklevel=3,
            )
            routing['type'] = 'jsonrpc'
        assert routing.get('type', 'http') in _dispatchers.keys(), \
            f"@route(type={routing['type']!r}) is not one of {_dispatchers.keys()}"
        if route:
            routing['routes'] = [route] if isinstance(route, str) else route
        wrong = routing.pop('method', None)
        if wrong is not None:
            _logger.warning("%s defined with invalid routing parameter 'method', assuming 'methods'", fname)
            routing['methods'] = wrong
        if routing.get('auth') == 'bearer':
            routing.setdefault('save_session', False)  # stateless
```

Построчно:

- `type='json'` в 19.0 — **устаревший алиас**: он переписывается в `'jsonrpc'` с `DeprecationWarning`. Старый код работает, но в новых модулях пишите `type='jsonrpc'`.
- `assert ... in _dispatchers.keys()`: допустимые типы — не захардкоженный список, а ключи реестра диспетчеров (раздел 7). В 19.0 там три типа: `'http'`, `'jsonrpc'` и `'json2'`.
- Путь превращается в список `routes`: один метод может обслуживать несколько URL.
- Опечатку `method=` вместо `methods=` Odoo прощает, но пишет предупреждение.
- `auth='bearer'` по умолчанию **не сохраняет сессию** (stateless).

Обратите внимание: `type` здесь **не** подставляется в `routing`. Если вы не указали тип, в `routing` его нет. Это важно для наследования (разделы 4–5).

```python
# odoo/http.py ~830
        @functools.wraps(endpoint)
        def route_wrapper(self, *args, **params):
            params_ok = filter_kwargs(endpoint, params)
            params_ko = set(params) - set(params_ok)
            if params_ko:
                _logger.warning("%s called ignoring args %s", fname, params_ko)

            result = endpoint(self, *args, **params_ok)
            if routing['type'] == 'http':  # _generate_routing_rules() ensures type is set
                return Response.load(result)
            return result

        route_wrapper.original_routing = routing
        route_wrapper.original_endpoint = endpoint
        return route_wrapper
```

- `filter_kwargs` отбрасывает параметры, которых нет в сигнатуре метода, и пишет «called ignoring args». Отсюда правило: если нужны произвольные параметры формы, объявляйте `**kw`.
- Для `type='http'` результат прогоняется через `Response.load`: строка, `Response` или ленивый QWeb-ответ становятся HTTP-ответом. Для `jsonrpc` результат возвращается как есть, и в JSON его заворачивает диспетчер.
- Комментарий «`_generate_routing_rules() ensures type is set`» — ключевой: `routing['type']` на момент вызова уже заполнен **сборщиком карты**, а не декоратором.
- На функцию вешаются два атрибута: `original_routing` (сырые аргументы декоратора) и `original_endpoint`. По `original_routing` сборщик потом и узнаёт, что метод — маршрут.

## 3. `Controller`: регистрация «верхних» классов по модулю

```python
# odoo/http.py ~739
    children_classes = collections.defaultdict(list)  # indexed by module

    @classmethod
    def __init_subclass__(cls):
        super().__init_subclass__()
        if Controller in cls.__bases__:
            path = cls.__module__.split('.')
            module = path[2] if path[:2] == ['odoo', 'addons'] else ''
            Controller.children_classes[module].append(cls)

    @property
    def env(self):
        return request.env if request else None
```

- В `children_classes` попадают только классы, у которых `Controller` — **прямой** базовый класс. Ваш `class MyHome(Home)` туда не попадает: он найдётся позже через `__subclasses__()`.
- Ключ — техническое имя модуля из пути `odoo.addons.<module>...`. Контроллеры вне `odoo.addons` получают ключ `''` и в механизме наследования не участвуют.
- `self.env` в контроллере — это просто `request.env`.

::: warning
В docstring класса `Controller` (строки \~729–737) пример переопределения вызывает `super().handler()`, хотя метод называется `greeting`. Это опечатка в документации, правильно — `super().greeting()`. Хороший повод не копировать примеры из docstring вслепую.
:::

## 4. `_generate_routing_rules`: сборка контроллеров и слияние `@route`

Это сердце урока. Функция делает две вещи: (1) для набора **установленных** модулей собирает итоговый класс контроллера и (2) сливает аргументы `@route` по всей цепочке переопределений.

```python
# odoo/http.py ~848
def _generate_routing_rules(modules, nodb_only, converters=None):
    def is_valid(cls):
        """ Determine if the class is defined in an addon. """
        path = cls.__module__.split('.')
        return path[:2] == ['odoo', 'addons'] and path[2] in modules

    def get_leaf_classes(cls):
        result = []
        for subcls in cls.__subclasses__():
            if is_valid(subcls):
                result.extend(get_leaf_classes(subcls))
        if not result and is_valid(cls):
            result.append(cls)
        return result
```

- `is_valid` — фильтр «класс из установленного модуля». Python-код модуля импортирован один раз на весь процесс, а базы на сервере разные. Если модуль `x_sale` установлен в базе A и не установлен в базе B, его подкласс контроллера всё равно есть в памяти, но для базы B `is_valid` его отбросит.
- `get_leaf_classes` рекурсивно спускается по `__subclasses__()` и собирает **листья** — классы без валидных потомков. Если потомок из неустановленного модуля, ветка обрезается, и листом становится его родитель.

```python
# odoo/http.py ~874
    def build_controllers():
        yield from (ctrl() for ctrl in Controller.children_classes.get('', []))

        highest_controllers = []
        for module in modules:
            highest_controllers.extend(Controller.children_classes.get(module, []))

        for top_ctrl in highest_controllers:
            leaf_controllers = list(unique(get_leaf_classes(top_ctrl)))

            name = top_ctrl.__name__
            if leaf_controllers != [top_ctrl]:
                name += ' (extended by %s)' %  ', '.join(
                    bot_ctrl.__name__
                    for bot_ctrl in leaf_controllers
                    if bot_ctrl is not top_ctrl
                )

            Ctrl = type(name, tuple(reversed(leaf_controllers)), {})
            yield Ctrl()
```

- Для каждого «верхнего» контроллера установленного модуля создаётся **динамический класс** `type(name, bases, {})`, базы которого — все листья. Идея та же, что у моделей в уроке 2 (класс собирается из кусков разных модулей), только без реестра: цепочка строится из обычного Python-наследования.
- Если два модуля независимо унаследовались от одного контроллера, листьев два, и итоговый класс наследует от обоих. Порядок — `reversed(leaf_controllers)`, а сами листья идут в порядке `__subclasses__()`, то есть в порядке определения (импорта) классов. Сортировки по зависимостям модулей в коде нет: если порядок важен, сделайте один модуль зависимым от другого и наследуйтесь от его класса, а не от общего предка.
- Имя вида `Home (extended by MyHome)` видно в отладке и трейсбеках. По нему удобно понять, какие расширения реально подключены в этой базе.

```python
# odoo/http.py ~904
    for ctrl in build_controllers():
        for method_name, method in inspect.getmembers(ctrl, inspect.ismethod):

            def is_method_a_route(cls):
                return getattr(getattr(cls, method_name, None), 'original_routing', None) is not None
            if not any(map(is_method_a_route, type(ctrl).mro())):
                continue

            merged_routing = {
                # 'type': 'http',  # set below
                'auth': 'user',
                'methods': None,
                'routes': [],
            }

            for cls in unique(reversed(type(ctrl).mro()[:-2])):  # ancestors first
                if method_name not in cls.__dict__:
                    continue
                submethod = getattr(cls, method_name)

                if not hasattr(submethod, 'original_routing'):
                    _logger.warning("The endpoint %s is not decorated by @route(), decorating it myself.", f'{cls.__module__}.{cls.__name__}.{method_name}')
                    submethod = route()(submethod)

                _check_and_complete_route_definition(cls, submethod, merged_routing)

                merged_routing.update(submethod.original_routing)
```

- Метод считается маршрутом, если **хоть где-то** в MRO у него есть `original_routing`.
- Значения по умолчанию: `auth='user'`, `methods=None` (все методы), пустой список путей. Тип по умолчанию ставится ниже.
- `mro()[:-2]` отрезает `Controller` и `object`, а `reversed` идёт **от предков к потомкам**. Каждый класс, где метод определён в собственном `__dict__`, делает `merged_routing.update(...)`, поэтому **последнее слово за потомком**, а то, что потомок не указал, наследуется. Это и есть правило из docstring: `@route(auth='user')` без пути сохраняет путь и тип родителя.
- Если override забыли задекорировать, в 19.0 Odoo не теряет маршрут молча: пишет «not decorated by @route(), decorating it myself» и оборачивает метод в `route()` без аргументов. Но это предупреждение — признак ошибки, а не фича.

```python
# odoo/http.py ~934
            if not merged_routing['routes']:
                _logger.warning("%s is a controller endpoint without any route, skipping.", ...)
                continue

            if nodb_only and merged_routing['auth'] != "none":
                continue

            for url in merged_routing['routes']:
                endpoint = functools.partial(method)
                functools.update_wrapper(endpoint, method)
                endpoint.routing = merged_routing

                yield (url, endpoint)
```

- Для карты «без базы» (`nodb_only=True`) берутся только маршруты с `auth='none'`.
- На каждый URL создаётся `functools.partial` от **связанного** метода экземпляра `Ctrl()`, и итоговый словарь кладётся в `endpoint.routing`. Исходная функция итоговым словарём не мутирует, комментарий в коде говорит об этом прямо. Позже вы увидите `rule.endpoint.routing` и `rule.endpoint.func.__self__` — это и есть этот partial и экземпляр контроллера.

## 5. `_check_and_complete_route_definition`: тип и readonly задаёт предок

```python
# odoo/http.py ~954
def _check_and_complete_route_definition(controller_cls, submethod, merged_routing):
    default_type = submethod.original_routing.get('type', 'http')
    routing_type = merged_routing.setdefault('type', default_type)
    if submethod.original_routing.get('type') not in (None, routing_type):
        _logger.warning(
            "The endpoint %s changes the route type, using the original type: %r.", ...)
    submethod.original_routing['type'] = routing_type

    default_auth = submethod.original_routing.get('auth', merged_routing['auth'])
    default_mode = submethod.original_routing.get('readonly', default_auth == 'none')
    parent_readonly = merged_routing.setdefault('readonly', default_mode)
    child_readonly = submethod.original_routing.get('readonly')
    if child_readonly not in (None, parent_readonly) and not callable(child_readonly):
        _logger.warning(
            "The endpoint %s made the route %s altough its parent was defined as %s. Setting the route read/write.", ...)
        submethod.original_routing['readonly'] = False
```

- **Тип фиксирует самый верхний предок.** `setdefault` срабатывает один раз. Если потомок пытается сменить `http` на `jsonrpc`, будет предупреждение, и в `original_routing` потомка тип **перезапишется** исходным. Это та самая гарантия из комментария в `route_wrapper`: к моменту вызова `routing['type']` всегда задан.
- **readonly по умолчанию зависит от auth**: `default_auth == 'none'`. Маршрут с `auth='none'` без явного `readonly` считается **только для чтения**, все остальные — read/write.
- Если потомок меняет режим на противоположный (и это не callable), Odoo выбирает безопасный вариант — read/write.

Что это даёт в `_serve_db` (урок 32): если у совпавшего маршрута `readonly` истинно и курсор действительно read-only, запрос выполняется на нём. При попытке записи ловится `ReadOnlySqlTransaction`, в лог идёт «retrying with a read/write cursor», и запрос выполняется **второй раз** на RW-курсоре:

```python
# odoo/http.py ~2376
            if readonly and cr.readonly:
                threading.current_thread().cursor_mode = 'ro'
                try:
                    return service_model.retrying(serve_func, env=self.env)
                except psycopg2.errors.ReadOnlySqlTransaction as exc:
                    _logger.warning("%s, retrying with a read/write cursor", exc.args[0].rstrip(), exc_info=True)
                    threading.current_thread().cursor_mode = 'ro->rw'
```

Важная оговорка из `odoo/orm/registry.py` (\~1215 и \~280): `Registry.cursor(readonly=True)` даёт настоящий read-only курсор, только если есть пул реплики, а он создаётся при `db_replica_host`, при `test_enable` или при `--dev=replica`. Без этого возвращается обычный RW-курсор, `cr.readonly` ложно, и повтора нет.

Вывод для практики: на проде с репликой маршрут с `auth='none'`, который пишет в базу (вебхук, callback платёжки), без `readonly=False` выполняет свою логику дважды. Если до записи там есть внешний вызов (запрос к API, отправка письма), он тоже повторится. Локально без реплики баг не воспроизводится, поэтому его легко пропустить. Ставьте `readonly=False` явно на всех пишущих маршрутах с `auth='none'`.

## 6. Карта маршрутов в `ir.http`

```python
# odoo/addons/base/models/ir_http.py ~384
    @tools.ormcache('key', cache='routing')
    def routing_map(self, key=None):
        _logger.info("Generating routing map for key %s", str(key))
        registry = Registry(threading.current_thread().dbname)
        installed = registry._init_modules.union(odoo.tools.config['server_wide_modules'])
        mods = sorted(installed)
        routing_map = werkzeug.routing.Map(strict_slashes=False, converters=self._get_converters())
        for url, endpoint in self._generate_routing_rules(mods, converters=self._get_converters()):
            routing = submap(endpoint.routing, ROUTING_KEYS)
            if routing['methods'] is not None and 'OPTIONS' not in routing['methods']:
                routing['methods'] = [*routing['methods'], 'OPTIONS']
            rule = FasterRule(url, endpoint=endpoint, **routing)
            rule.merge_slashes = False
            routing_map.add(rule)
        return routing_map
```

- Модули берутся из `registry._init_modules` (загруженные модули **этой базы**) плюс `server_wide_modules`. Поэтому карта у каждой базы своя.
- Результат кэшируется через `ormcache` в кэше `'routing'` реестра. В `odoo/orm/registry.py` у него размер 1024 с комментарием «2 entries per website», а очистка `'routing'` тянет за собой `'routing.rewrites'` и `'templates.cached_values'`. Аргумент `key` нужен переопределениям (судя по комментарию — для сайтов модуля `website`; само переопределение в этом уроке я не разбирал).
- Сообщение `Generating routing map for key ...` на уровне INFO — удобный маркер: оно появляется в логе, когда карта строится заново.
- В `werkzeug.routing.Rule` передаются только ключи из `ROUTING_KEYS` (`defaults`, `subdomain`, `build_only`, `strict_slashes`, `redirect_to`, `alias`, `host`, `methods` и, для werkzeug ≥ 2.0.2, `websocket`). `auth`, `type`, `csrf` werkzeug не видит: Odoo читает их сам из `endpoint.routing`.
- Если методы ограничены, к ним **всегда** добавляется `OPTIONS`, чтобы CORS preflight находил маршрут.
- `strict_slashes=False` и `merge_slashes = False`: `/x/hello` и `/x/hello/` не редиректятся друг на друга, а двойные слэши не склеиваются.
- `FasterRule` (строка \~128) делает компиляцию builder-а для построения URL ленивой: карта строится быстрее, ведь URL по ней строят редко.

Конвертеры путей:

```python
# odoo/addons/base/models/ir_http.py ~199
    def _get_converters(cls) -> dict[str, type]:
        return {'model': ModelConverter, 'models': ModelsConverter, 'int': SignedIntConverter}
```

```python
# odoo/addons/base/models/ir_http.py ~61
class ModelConverter(werkzeug.routing.BaseConverter):
    regex = r'[0-9]+'
    # ...
    def to_python(self, value: str) -> models.BaseModel:
        _uid = RequestUID(value=value, converter=self)
        env = api.Environment(request.env.cr, _uid, request.env.context)
        return env[self.model].browse(self.unslug(value)[1])
```

`<model("res.partner"):partner>` отдаёт в метод уже `browse`-рекордсет. Обратите внимание на `uid`: это не пользователь, а заглушка `RequestUID`, потому что конвертация идёт до аутентификации. Как аргументы перепривязываются к настоящему окружению в `_pre_dispatch`, разберём в следующем уроке про `auth`.

Для запросов без базы есть отдельная карта. Она строится один раз на процесс (`cached_property`) и содержит только `auth='none'`:

```python
# odoo/http.py ~2833
    @functools.cached_property
    def nodb_routing_map(self):
        nodb_routing_map = werkzeug.routing.Map(strict_slashes=False, converters=None)
        for url, endpoint in _generate_routing_rules([''] + config['server_wide_modules'], nodb_only=True):
            # ... тот же submap / OPTIONS / Rule
```

## 7. Сопоставление и выбор диспетчера

```python
# odoo/addons/base/models/ir_http.py ~203
    def _match(cls, path_info):
        rule, args = request.env['ir.http'].routing_map().bind_to_environ(request.httprequest.environ).match(path_info=path_info, return_rule=True)
        return rule, args
```

В `_serve_db` (урок 32) `_match` вызывается сразу после создания `env`. `NotFound` ведёт в `_serve_ir_http_fallback`, а при совпадении вызывается `_set_request_dispatcher(rule)`:

```python
# odoo/http.py ~2272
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
            res = UnsupportedMediaType(e).get_response()
            res.headers['Accept'] = ', '.join(dispatcher_cls.mimetypes)
            raise UnsupportedMediaType(response=res)
        self.dispatcher = dispatcher_cls(self)
```

Реестр диспетчеров заполняется через `__init_subclass__`:

```python
# odoo/http.py ~2468
_dispatchers = {}

class Dispatcher(ABC):
    routing_type: str
    mimetypes: collections.abc.Collection[str] = ()

    @classmethod
    def __init_subclass__(cls):
        super().__init_subclass__()
        _dispatchers[cls.routing_type] = cls
```

```python
# odoo/http.py ~2547
class HttpDispatcher(Dispatcher):
    routing_type = 'http'
    mimetypes = ('application/x-www-form-urlencoded', 'multipart/form-data', '*/*')

    @classmethod
    def is_compatible_with(cls, request):
        return True
# ...
class JsonRPCDispatcher(Dispatcher):
    routing_type = 'jsonrpc'
    mimetypes = ('application/json', 'application/json-rpc')
    # ...
    @classmethod
    def is_compatible_with(cls, request):
        return request.httprequest.mimetype in cls.mimetypes
```

- `http`-маршрут совместим с **любым** запросом, в том числе с JSON-телом.
- `jsonrpc`-маршрут требует `Content-Type: application/json` (или `application/json-rpc`), иначе — **415** с подсказкой в теле и заголовком `Accept`. Исключение — CORS preflight.
- Третий тип, `json2` (`Json2Dispatcher`, строка \~2713), обслуживает новый внешний JSON-API 19.0. Его разберём отдельно.

## 8. Как диспетчеры вызывают метод

```python
# odoo/http.py ~2452
    def _serve_ir_http(self, rule, args):
        self.registry['ir.http']._authenticate(rule.endpoint)
        self.registry['ir.http']._pre_dispatch(rule, args)
        response = self.dispatcher.dispatch(rule.endpoint, args)
        self.registry['ir.http']._post_dispatch(response)
        return response
```

Порядок: аутентификация → `_pre_dispatch` → `dispatch` диспетчера → `_post_dispatch`. Общая часть `Dispatcher.pre_dispatch` (строка \~2490) применяет `save_session`, ставит CORS-заголовки (для `jsonrpc` в `Access-Control-Allow-Methods` всегда `POST`), отвечает 204 на preflight `OPTIONS` и применяет `max_content_length`.

```python
# odoo/http.py ~2565  (HttpDispatcher.dispatch)
        self.request.params = dict(self.request.get_http_params(), **args)

        if self.request.httprequest.method not in SAFE_HTTP_METHODS and endpoint.routing.get('csrf', True):
            if not self.request.db:
                return self.request.redirect('/web/database/selector')

            token = self.request.params.pop('csrf_token', None)
            if not self.request.validate_csrf(token):
                # ... warning в лог
                raise werkzeug.exceptions.BadRequest('Session expired (invalid CSRF token)')

        if self.request.db:
            return self.request.registry['ir.http']._dispatch(endpoint)
        else:
            return endpoint(**self.request.params)
```

- Параметры = query string и форма (`get_http_params`) плюс аргументы из пути. Аргументы пути **побеждают** одноимённые параметры формы.
- Для небезопасных методов (POST и т. п.) CSRF включён по умолчанию. Ошибка выглядит как `400 Session expired (invalid CSRF token)` — сбивающая с толку формулировка, сессия тут ни при чём.

```python
# odoo/http.py ~2661  (JsonRPCDispatcher.dispatch)
        try:
            self.jsonrequest = self.request.get_json_data()
            self.request_id = self.jsonrequest.get('id')
        except ValueError:
            werkzeug.exceptions.abort(Response("Invalid JSON data", status=400))
        # ...
        self.request.params = dict(self.jsonrequest.get('params', {}), **args)

        if self.request.db:
            result = self.request.registry['ir.http']._dispatch(endpoint)
        else:
            result = endpoint(**self.request.params)
        return self._response(result)
```

- Параметры берутся только из `params` тела JSON-RPC. Поле `method` игнорируется (так сказано в docstring): маршрут определяется путём.
- Проверки CSRF здесь **нет** вообще.
- Ошибки превращаются в `{"jsonrpc": "2.0", "error": {...}}`: `NotFound` даёт `code: 404`, `SessionExpiredException` — `code: 100`, остальное — `code: 0` «Odoo Server Error» (`handle_error`, строка \~2679).

И последний шаг для обоих:

```python
# odoo/addons/base/models/ir_http.py ~347
    def _dispatch(cls, endpoint):
        captcha = endpoint.routing.get('captcha')
        if captcha and request.httprequest.method not in SAFE_HTTP_METHODS:
            request.env['ir.http']._verify_request_recaptcha_token(captcha)
        result = endpoint(**request.params)
        if isinstance(result, Response) and result.is_qweb:
            result.flatten()
        return result
```

`endpoint(**request.params)` вызывает partial → `route_wrapper` → `filter_kwargs` → ваш метод. Ленивый QWeb-ответ рендерится (`flatten`) ещё здесь, внутри обработки запроса с открытым курсором.

## 9. Коротко: ключевые механики

- `@route` только кладёт `original_routing` на функцию; тип заполняется позже.
- `Controller.children_classes` индексирует **прямых** наследников `Controller` по модулю. Расширения находятся через `__subclasses__()`, а `is_valid` отсекает модули, не установленные в **этой базе**.
- Итоговый контроллер — динамический `type(name, reversed(leaves), {})`. Порядок нескольких листьев — порядок определения классов, а не граф зависимостей.
- `merged_routing` собирается от предков к потомкам: потомок переопределяет то, что указал, а тип и режим readonly задаёт предок.
- `auth='none'` ⇒ `readonly=True` по умолчанию ⇒ при наличии реплики запись даёт повтор всего запроса на RW-курсоре.
- Карта — `werkzeug.routing.Map` на базу, в кэше `'routing'` реестра. Без базы — отдельная `nodb_routing_map` только из `auth='none'`.
- Диспетчер выбирается по `type`: `jsonrpc` требует JSON Content-Type (иначе 415), `http` принимает всё и проверяет CSRF на POST.

## 10. Практика (локальный Odoo 19, \~40 минут)

1. Создайте модуль `x_route_lab` с контроллером:

```python
from odoo import http
from odoo.http import request

class Lab(http.Controller):
    @http.route('/x/lab', type='http', auth='public', methods=['GET', 'POST'])
    def lab(self, name='world'):
        return f"hello {name}, uid={request.env.uid}"

    @http.route('/x/lab/json', type='jsonrpc', auth='user')
    def lab_json(self, a=1):
        return {'a': a}

    @http.route('/x/rules', type='http', auth='user')
    def rules(self):
        lines = []
        for rule in request.env['ir.http'].routing_map().iter_rules():
            if rule.rule.startswith('/x/'):
                r = rule.endpoint.routing
                lines.append(f"{rule.rule} type={r['type']} auth={r['auth']} "
                             f"readonly={r['readonly']} methods={rule.methods} "
                             f"cls={type(rule.endpoint.func.__self__).__name__}")
        return '\n'.join(lines)
```

2. Откройте `/x/rules` под админом. Запишите `readonly` и `methods`: появился ли `OPTIONS`?
3. `curl 'http://localhost:8069/x/lab?name=odoo&foo=1'` — найдите в логе «called ignoring args».
4. `curl -X POST -d name=odoo http://localhost:8069/x/lab` — получите 400 CSRF. Добавьте `csrf=False` и повторите.
5. `curl -X POST -d '{}' http://localhost:8069/x/lab/json` (без JSON-заголовка) — получите 415; прочитайте тело и заголовок `Accept`. Повторите с `-H 'Content-Type: application/json'` и телом `{"jsonrpc":"2.0","params":{"a":5}}` без cookie. Какой `code` в ошибке?
6. Создайте второй модуль `x_route_lab_ext` (depends `x_route_lab`): `class LabExt(Lab)` с `@http.route(auth='user')` на `lab` и вызовом `super()`. Обновите модули и снова откройте `/x/rules`: как изменились `auth` и имя класса? Затем уберите декоратор у override — что в логе?
7. Добавьте в override `@http.route(type='jsonrpc')` и найдите предупреждение «changes the route type».
8. Запустите Odoo с `--dev=replica` (тогда `Registry` создаёт read-only пул, см. раздел 5) и сделайте маршрут `auth='none'`, который пишет строку в лог, а потом создаёт запись (база задаётся заголовком `X-Odoo-Database` из урока 32, запись через `sudo()`). Сколько раз выполнилась строка лога? Исправьте через `readonly=False`.

## 11. Экспертные вопросы

1. На одном сервере базы A и B. Модуль `x_portal_ext` (наследует `CustomerPortal` и меняет `auth` у маршрута) установлен только в A. Пройдите по `is_valid`, `get_leaf_classes` и `build_controllers`: какой класс контроллера и какой `auth` получит маршрут в каждой базе? Почему Odoo не может просто взять «последний импортированный подкласс», как в обычном Python?
2. Модули `m1` и `m2` независимо наследуют один контроллер и переопределяют один метод: `m1` ставит `@route(auth='public')`, `m2` — `@route(csrf=False)`, оба вызывают `super()`. Каким будет итоговый `merged_routing`, выполнятся ли оба тела метода и от чего зависит порядок? Что изменится, если `m2` зависит от `m1` и наследуется от класса `m1`?
3. Вебхук платёжной системы объявлен как `@route('/pay/hook', type='http', auth='none', csrf=False, methods=['POST'])`. Внутри он сначала вызывает внешний API для проверки подписи, затем пишет транзакцию. Опишите по коду `_check_and_complete_route_definition`, `_serve_db` и `Registry.cursor`, что произойдёт на каждом запросе на проде с `db_replica_host` и без него, что увидит администратор в логе и как это исправить. Изменится ли что-то, если наследник объявит `readonly=True`, а предок — `readonly=False`?
4. Одна интеграция шлёт `POST` с `Content-Type: application/json` на `type='http'`-маршрут, другая — `application/x-www-form-urlencoded` на `type='jsonrpc'`. Что получит каждая и почему (по `is_compatible_with` и `dispatch`)? Где в первом случае окажутся данные тела и сработает ли CSRF? Почему отсутствие CSRF-проверки у `jsonrpc` не делает его тривиально уязвимым из браузера?
5. Вы добавили новый маршрут в уже установленный модуль и перезапустили сервер без `-u`. Будет ли маршрут доступен и почему (что лежит в `_init_modules` и в кэше `'routing'`)? А что произойдёт в многоворкерном режиме сразу после установки нового модуля через интерфейс в одном воркере: как и когда другие воркеры узнают о новых маршрутах? Отдельно отметьте, что вы проверили по коду, а что предполагаете.
