---
title: Типичные дыры — sudo() в контроллерах, утечки через related и compute
slug: security-holes-sudo-related
direction: odoo-technical
module: security
order: 70
level: advanced
kind: lesson
est_minutes: 25
summary: 'Где обходятся механизмы защиты по вине кода модуля: auth и csrf на маршрутах, sudo() в контроллерах, публичные RPC-методы, related и compute_sudo, SQL-инъекции и XSS.'
outcomes:
- Как границы HTTP (auth, csrf, тип маршрута) защищают контроллеры
- Почему sudo() в контроллерах опасен и какие методы модели доступны снаружи по RPC
- Как related и compute приводят к утечкам и роль compute_sudo
- Как избегать SQL-инъекций через SQL() и XSS через t-out, Markup и Html
prerequisites: []
tags:
- security
- sudo
- controllers
- sql-injection
- xss
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/http.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/http.py
- title: odoo/addons/base/models/ir_http.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_http.py
- title: addons/portal/controllers/portal.py
  url: https://github.com/odoo/odoo/blob/19.0/addons/portal/controllers/portal.py
- title: odoo/service/model.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/service/model.py
- title: odoo/orm/decorators.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/decorators.py
- title: odoo/orm/environments.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/environments.py
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
- title: odoo/orm/fields.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py
- title: odoo/orm/domains.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/domains.py
- title: odoo/orm/fields_textual.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields_textual.py
- title: odoo/addons/base/models/ir_qweb.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_qweb.py
- title: odoo/tools/sql.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/sql.py
- title: odoo/sql_db.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/sql_db.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Седьмой и последний урок модуля 4 «Безопасность». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/http.py`, `odoo/addons/base/models/ir_http.py`, `addons/portal/controllers/portal.py`, `odoo/service/model.py`, `odoo/orm/decorators.py`, `odoo/orm/environments.py`, `odoo/orm/models.py`, `odoo/orm/fields.py`, `odoo/orm/domains.py`, `odoo/orm/fields_textual.py`, `odoo/addons/base/models/ir_qweb.py`, `odoo/tools/sql.py`, `odoo/sql_db.py`. Номера строк даны по состоянию ветки на момент подготовки урока (HEAD `57f75084`), поэтому они приблизительные (`~`).
:::

::: tip
Уроки 19–24 разобрали механизмы защиты: ACL, record rules, `sudo()`, `groups=` на полях, мультикомпанию и группы. Сегодня смотрим на них со стороны атакующего: где в реальном коде эти механизмы **обходятся** — чаще всего по вине разработчика модуля, а не фреймворка.
:::

## 1. Тема и зачем она нужна

Все проверки из уроков 19–24 срабатывают только в «обычном» окружении — без `su`, с настоящим пользователем, через ORM. Дыры появляются там, где код выходит из этого окружения:

- **HTTP-контроллер** с `auth='public'` открывает транзакцию от имени публичного пользователя, а разработчик сразу пишет `request.env['x'].sudo().browse(id)` — и выдаёт запись любому, кто подберёт id.
- **Публичный метод модели** (без `_` в имени) вызывается по RPC любым пользователем с доступом к модели. Если внутри него `self.sudo().write(...)`, это эскалация прав.
- **related и stored compute** по умолчанию считаются под `sudo`. Значение из недоступной записи «перетекает» в доступную.
- **Поиск по related** строит подзапрос через `any!` — без record rules на промежуточной модели. Получается оракул, по которому можно угадывать чужие данные.
- **SQL и HTML**: f-строка в `cr.execute` — SQL-инъекция, `Markup(f"...{user_input}")` — XSS.

На ревью кастомных модулей это самые частые находки. Ниже — механика каждой дыры по коду 19.0 и правильный паттерн, который использует сам Odoo.

## 2. Граница HTTP: `auth`, `csrf` и тип маршрута

### 2.1. Значение `auth` по умолчанию

`odoo/http.py`, сборка правил маршрутизации по классам контроллеров (\~914–919):

```python
merged_routing = {
    # 'type': 'http',  # set below
    'auth': 'user',
    'methods': None,
    'routes': [],
}
```

- Если `auth` не указан, маршрут требует залогиненного пользователя. `auth='public'` и `auth='none'` — всегда осознанное решение разработчика.
- Маршрут собирается по MRO контроллеров (`for cls in unique(reversed(type(ctrl).mro()[:-2]))`), поэтому наследник может **переопределить** `auth` (в docstring есть пример `@route(auth='user')  # override auth, keep path and type`). При ревью смотрите итоговое значение, а не только исходный декоратор.

### 2.2. Что делает каждый `auth`

`odoo/addons/base/models/ir_http.py` (\~255–269):

```python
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

- `user`: сессия без uid **или с uid публичного пользователя** считается истёкшей.
- `public`: анонимный запрос получает `base.public_user`. Это обычный пользователь без `su`, поэтому ACL и record rules к нему применяются. Сам по себе `auth='public'` безопасен — дыру создаёт `sudo()` внутри.
- `none`: `uid=None`. С ORM в таком окружении работать нельзя, о чём предупреждает комментарий в начале `http.py` (\~101).

### 2.3. CSRF: где проверяется и где нет

`HttpDispatcher.dispatch` (`odoo/http.py`, \~2561–2577):

```python
self.request.params = dict(self.request.get_http_params(), **args)

# Check for CSRF token for relevant requests
if self.request.httprequest.method not in SAFE_HTTP_METHODS and endpoint.routing.get('csrf', True):
    if not self.request.db:
        return self.request.redirect('/web/database/selector')

    token = self.request.params.pop('csrf_token', None)
    if not self.request.validate_csrf(token):
        ...
        raise werkzeug.exceptions.BadRequest('Session expired (invalid CSRF token)')
```

- `SAFE_HTTP_METHODS = ('GET', 'HEAD', 'OPTIONS', 'TRACE')` (\~225). **GET никогда не проверяется на CSRF.** Поэтому `type='http'`-маршрут, который что-то меняет по GET (`/my/order/<id>/cancel`), уязвим к CSRF при любых настройках. Изменяющие маршруты должны принимать только `methods=['POST']`.
- `csrf=False` отключает проверку и для POST. В `MISSING_CSRF_WARNING` (\~255–276) сказано, когда это оправдано: внешние вызовы (REST, callback платёжного шлюза), и тогда защиту нужно сделать самому — подпись, секрет, токен записи.
- В `JsonRPCDispatcher.dispatch` (\~2631–2675) проверки CSRF **нет вообще**. В коде есть косвенная защита: диспетчер выбирается по `is_compatible_with`, то есть по `mimetype in ('application/json', 'application/json-rpc')`. Обычная HTML-форма с чужого сайта такой Content-Type отправить не может, а cross-origin `fetch` с JSON требует CORS-preflight. Это моя интерпретация, а не комментарий из кода. Вывод: не добавляйте `cors='*'` к `jsonrpc`-маршрутам с `auth='user'`, не подумав.

## 3. `sudo()` в контроллерах

### 3.1. Антипаттерн

Типичный кастомный код (пример мой, не из Odoo):

```python
@http.route('/my/invoice/<int:invoice_id>', type='http', auth='public', website=True)
def my_invoice(self, invoice_id, **kw):
    invoice = request.env['account.move'].sudo().browse(invoice_id)   # ❌
    return request.render('my_module.invoice_page', {'invoice': invoice})
```

- `browse` не проверяет ни существование, ни права. Под `sudo()` шаблон прочитает любые поля любой записи.
- Перебирая `invoice_id`, аноним выгружает все счета базы (IDOR — insecure direct object reference).
- Переход на `auth='user'` не спасает: любой портальный пользователь увидит чужие счета.

### 3.2. Канонический паттерн Odoo: сначала проверка, потом `sudo`

`addons/portal/controllers/portal.py`, `_document_check_access` (\~961–980):

```python
def _document_check_access(self, model_name, document_id, access_token=None):
    document = request.env[model_name].browse([document_id])
    document_sudo = document.with_user(SUPERUSER_ID).exists()
    if not document_sudo:
        raise MissingError(_("This document does not exist."))
    try:
        document.check_access('read')
    except AccessError:
        if not access_token or not document_sudo.access_token or not consteq(document_sudo.access_token, access_token):
            raise
    return document_sudo
```

Построчно:

1. `document` — запись **в окружении текущего пользователя** (публичного или портального).
2. `document_sudo = ... .exists()` — существование проверяется в суперрежиме, иначе `exists()` упал бы или вернул пустоту из-за прав. Отсюда разные исключения: `MissingError` для несуществующей записи и `AccessError` для чужой.
3. `document.check_access('read')` — полноценная проверка ACL и record rules из уроков 19–20 от имени **реального** пользователя.
4. Если прав нет, единственный обходной путь — `access_token` записи. Сравнение через `consteq` (сравнение за постоянное время, защита от timing-атаки), а пустой токен у документа (`not document_sudo.access_token`) отсекается явно.
5. Наружу возвращается суперзапись. Вызывающий код уже **знает**, что пользователь имеет право её видеть, поэтому `sudo` здесь легитимен: он нужен, чтобы шаблон мог прочитать связанные данные (компанию, партнёра, строки), на которые у портального пользователя прямых прав нет.

Использование там же (\~939–953), `attachment_remove`:

```python
@http.route('/portal/attachment/remove', type='jsonrpc', auth='public')
def attachment_remove(self, attachment_id, access_token=None):
    try:
        attachment_sudo = self._document_check_access('ir.attachment', int(attachment_id), access_token=access_token)
    except (AccessError, MissingError) as e:
        raise UserError(_("The attachment does not exist or you do not have the rights to access it."))

    if attachment_sudo.res_model != 'mail.compose.message' or attachment_sudo.res_id != 0:
        raise UserError(...)
    if attachment_sudo.env['mail.message'].search_count([('attachment_ids', 'in', attachment_sudo.ids)], limit=1):
        raise UserError(...)
    return attachment_sudo.unlink()
```

- Даже после проверки доступа — дополнительные **бизнес-инварианты** перед разрушительным `unlink()` под суперправами: вложение должно быть «висящим» (`mail.compose.message`, `res_id == 0`) и не привязанным к сообщению.
- Оба исключения превращаются в одинаковый `UserError`. Ответ не выдаёт, существует ли запись (защита от перебора id).
- Переменная названа `*_sudo`. Это конвенция Odoo, которой стоит придерживаться: на ревью сразу видно, где данные идут в обход прав.

### 3.3. `with_user(SUPERUSER_ID)` ≠ `sudo()`

`odoo/orm/environments.py` (\~66–67) и `odoo/orm/models.py`, `with_user` (\~6000–6007):

```python
# Environment.__new__
if uid == SUPERUSER_ID:
    su = True

# BaseModel.with_user
return self.with_env(self.env(user=user, su=False))
```

- `with_user(SUPERUSER_ID)` даёт `su=True` (суперпользователь всегда в суперрежиме), но **меняет `uid` на 1 (OdooBot)**. `sudo()` оставляет `uid` текущего пользователя.
- Последствия: `create_uid`/`write_uid`, `env.user` и `has_group` будут относиться к OdooBot. `env.company` без `allowed_company_ids` в контексте берётся из `self.user.company_id` (`environments.py`, \~216–236), то есть из компании OdooBot. Там же предупреждение: в sudo-режиме `allowed_company_ids` из контекста не проверяется (урок 23). В `_document_check_access` это допустимо, потому что запись только читается. Для `create`/`write` от имени портального пользователя обычно нужен `sudo()`, чтобы в аудите остался реальный автор.

## 4. Граница RPC: какие методы модели можно вызвать снаружи

`odoo/service/model.py`, `get_public_method` (\~45–69):

```python
e = f"Private methods (such as '{model._name}.{name}') cannot be called remotely."
if name.startswith('_') or name in _UNSAFE_ATTRIBUTES:
    raise AccessError(e)

cls = type(model)
method = getattr(cls, name, None)
if not callable(method):
    raise AttributeError(f"The method '{model._name}.{name}' does not exist")
if method == getattr(model, name, None):  # classmethod, staticmethod
    e = f"The method '{model._name}.{name}' cannot be called remotely."
    raise AccessError(e)

for mro_cls in cls.mro():
    if not (cla_method := getattr(mro_cls, name, None)):
        continue
    if getattr(cla_method, '_api_private', False):
        raise AccessError(e)
```

И декоратор `odoo/orm/decorators.py` (\~328–342):

```python
def private(method: C) -> C:
    """ Decorate a record-style method to indicate that the method cannot be
        called using RPC. ...
        If you have business methods that should not be called over RPC, you
        should prefix them with "_". This decorator may be used in case of
        existing public methods that become non-RPC callable or for ORM
        methods.
    """
    method._api_private = True  # type: ignore
    return method
```

А сам вызов, `call_kw` (\~74–97):

```python
method = get_public_method(model, name)

# get the records and context
if getattr(method, '_api_model', False):
    # @api.model -> no ids
    recs = model
else:
    ids, args = args[0], args[1:]
    recs = model.browse(ids)
...
context = kwargs.pop('context', None) or {}
recs = recs.with_context(context)
...
result = method(recs, *args, **kwargs)
```

- На входе нет `check_access`: `browse(ids)` с любыми id, которые прислал клиент. Права сработают только тогда, когда метод внутри сделает ORM-операцию **без** `sudo`.
- `context` тоже приходит от клиента целиком. Всё, что метод читает из `self.env.context` (флаги вроде `skip_checks`, `default_*`, `active_test`), — недоверенный ввод.
- **Любой метод без `_` — публичный API**: его можно вызвать через `/web/dataset/call_kw` (`addons/web/controllers/dataset.py`, `type='jsonrpc', auth="user"`; портальный пользователь тоже залогинен) с произвольными `ids`, аргументами и контекстом.
- `@api.private` проверяется по всему MRO: достаточно пометить метод в одном классе цепочки.
- Отсюда типичная дыра: `def action_force_done(self): self.sudo().write({'state': 'done'})` — кнопка, которую в UI видят только менеджеры (`groups=` на кнопке во view), а по RPC её может вызвать кто угодно. `groups=` на кнопке во view — это **только UI**. Защита — `self.check_access('write')` и/или `if not self.env.user.has_group(...)` в начале метода либо `_` в имени, если метод не должен вызываться извне.

## 5. Утечки через related и compute: `compute_sudo`

### 5.1. Значения по умолчанию

`odoo/orm/fields.py`, `Field._get_attrs` (\~443–457):

```python
if attrs.get('compute'):
    # by default, computed fields are not stored, computed in superuser
    # mode if stored, not copied (unless stored and explicitly not
    # readonly), and readonly (unless inversible)
    attrs['store'] = store = attrs.get('store', False)
    attrs['compute_sudo'] = attrs.get('compute_sudo', store)
    ...
if attrs.get('related'):
    # by default, related fields are not stored, computed in superuser
    # mode, not copied and readonly
    attrs['store'] = store = attrs.get('store', False)
    attrs['compute_sudo'] = attrs.get('compute_sudo', attrs.get('related_sudo', True))
```

| Поле | `compute_sudo` по умолчанию |
| --- | --- |
| compute, `store=False` | `False` |
| compute, `store=True` | `True` |
| related (любое) | `True` (старое имя параметра — `related_sudo`) |

И само применение, `Field.compute_value` (\~1897–1901):

```python
def compute_value(self, records: BaseModel) -> None:
    """ Invoke the compute method on ``records``; the results are in cache. """
    env = records.env
    if self.compute_sudo:
        records = records.sudo()
```

Логика понятна: значение stored compute хранится в одной колонке для всех пользователей, поэтому не может зависеть от того, кто первым вызвал пересчёт. А related должен показывать, например, `partner_id.email`, даже если у пользователя нет прав на `res.partner`. Обратная сторона — **значение вычисляется вне прав текущего пользователя**.

### 5.2. Что проверяется при чтении, а что нет

`Field.__get__` (\~1643–1651):

```python
env = record.env
if not (env.su or record._has_field_access(self, 'read')):
    # optimization: we called _has_field_access() to avoid an extra
    # function call in _check_field_access()
    record._check_field_access(self, 'read')
```

и `BaseModel.fetch` (\~3796–3812), через который идут `read()`/`web_read`:

```python
if any(field.column_type for field in fields_to_fetch):
    query = self._search([('id', 'in', self.ids)], active_test=False)
else:
    try:
        self.check_access('read')
    ...
```

Итог для чтения через RPC:

- Сама запись, **на которой лежит** поле, проверяется: ACL и record rules (`_search` или `check_access`), даже если запрошены только нехранимые поля.
- `groups=` поля проверяется (`_has_field_access`, урок 22).
- Записи, **через которые** идёт related или compute, **не проверяются**, если `compute_sudo=True`: compute выполняется на `records.sudo()`.

### 5.3. Три класса утечек

**(а) related вытаскивает данные недоступной записи.**

```python
class HelpdeskTicket(models.Model):       # пример
    _name = 'x.ticket'
    partner_id = fields.Many2one('res.partner')
    partner_phone = fields.Char(related='partner_id.phone')   # compute_sudo=True
```

Если record rule на `res.partner` скрывает контакт от пользователя, а тикет ему доступен, `partner_phone` всё равно вернёт телефон. Иногда это и нужно, но это **решение**, которое надо принять осознанно.

`groups` у related копируется только с **последнего** поля цепочки. `setup_related` (\~645–649) переносит атрибуты через свойства `_related_*`, среди которых `_related_groups = property(attrgetter('groups'))` (\~777):

```python
for attr, prop in self.related_attrs:
    if attr not in self.__dict__ and prop.startswith('_related_'):
        setattr(self, attr, getattr(field, prop))
```

- Если у `res.partner.phone` есть `groups=`, related унаследует их (если вы не задали свои). Ограничения промежуточных полей (`partner_id` с `groups=`) и record rules промежуточных моделей **не наследуются**.
- `related_sudo=False` / `compute_sudo=False` возвращает проверку. Цепочка тогда читается с правами пользователя, и при отсутствии доступа `_compute_related` (\~704–713) переподнимет `AccessError` с пояснением «Implicitly accessed through ...».

**(б) stored compute агрегирует закрытые данные.**

```python
margin_total = fields.Float(compute='_compute_margin', store=True)   # compute_sudo=True
@api.depends('line_ids.margin')
def _compute_margin(self):
    for rec in self:
        rec.margin_total = sum(rec.line_ids.mapped('margin'))
```

Даже если `margin` на строках закрыт `groups='...manager'`, сумма посчитана под `sudo` и лежит в колонке документа. Любой, кто читает документ, видит агрегат. Лечится `groups=` на самом агрегате или выносом в нехранимое поле с `compute_sudo=False`.

**(в) поиск по related — оракул.** `_search_related` (\~755–769):

```python
# build the domain backwards with the any operator
domain = Domain(field_seq[-1].name, operator, value)
for field in reversed(field_seq[:-1]):
    domain = Domain(field.name, 'any!' if self.compute_sudo else 'any', domain)
```

В `odoo/orm/domains.py` (\~102): «`any!` works like `any` but bypass adding record rules on the comodel». Значит, при `compute_sudo=True` можно искать тикеты по `partner_phone ilike '+375 29 1'` и посимвольно восстановить значение, даже если чтение самого related запрещено. `DomainCondition._to_sql` (\~1114–1115) вызывает `model._check_field_access(field, 'read')` для поля итогового условия. Но к этому моменту related уже переписан в `partner_id any! (phone ...)`. Проверяется ли при поиске `groups=` самого related-поля, я по коду в этом уроке до конца не проследил — проверьте это в практике. Надёжно утверждать можно одно: record rules промежуточной модели при `compute_sudo=True` в подзапрос не попадают.

## 6. SQL-инъекции: `SQL()` вместо f-строк

`odoo/sql_db.py`, `Cursor.execute` (\~420–429):

```python
if isinstance(query, SQL):
    assert params is None, "Unexpected parameters for SQL query object"
    query, params = query.code, query.params

if params and not isinstance(params, (tuple, list, dict)):
    # psycopg2's TypeError is not clear if you mess up the params
    raise ValueError("SQL query parameters should be a tuple, list or dict; got %r" % (params,))
```

`odoo/tools/sql.py`, docstring `SQL` (\~70–73) и `SQL.identifier` (\~199–206):

```python
# The second purpose of the wrapper is to discourage SQL injections. Indeed,
# if ``code`` is a string literal (not a dynamic string), then the SQL object
# made with ``code`` is guaranteed to be safe, provided the SQL objects
# within its parameters are themselves safe.

@classmethod
def identifier(cls, name: str, subname: (str | None) = None, to_flush: (Field | None) = None) -> SQL:
    """ Return an SQL object that represents an identifier. """
    assert name.isidentifier() or IDENT_RE.match(name), f"{name!r} invalid for SQL.identifier()"
    if subname is None:
        return cls(f'"{name}"', to_flush=to_flush)
```

```python
# ❌ инъекция: name попадает в текст запроса
self.env.cr.execute(f"SELECT id FROM res_partner WHERE name = '{name}'")
# ✅ значение уходит в params, драйвер экранирует сам
self.env.cr.execute(SQL("SELECT id FROM res_partner WHERE name = %s", name))
# ✅ динамическое имя колонки — только через identifier (с assert-проверкой)
self.env.cr.execute(SQL("SELECT %s FROM res_partner", SQL.identifier(fname)))
```

- Гарантия безопасности `SQL` держится на том, что первый аргумент — **литерал**. `SQL(f"... {x}")` так же опасен, как f-строка в `execute`.
- Любой сырой SQL **обходит ACL и record rules полностью** — это фактически `sudo` на уровне данных. Если результат отдаётся пользователю, права надо проверить отдельно, например через `_search` (он добавит rules) или `check_access` на итоговых id.
- Параметр `order` из запроса (сортировка в контроллере) — классический вектор. ORM его валидирует: `_check_qorder` (`models.py`, \~5234) сверяет строку с `regex_order` (\~93–104: `[a-z0-9_]+` плюс `asc`/`desc`/`nulls`) и бросает `UserError`. Но это работает, только если `order` идёт через `search(order=...)`, а не склеивается в SQL вручную.

## 7. XSS: `t-out`, `Markup` и поле `Html`

`odoo/addons/base/models/ir_qweb.py`: `t-esc` и `t-raw` в 19.0 объявлены устаревшими (\~303–308), а `t-raw` компилируется так (\~2433–2437):

```python
if ttype == 't-raw':
    # deprecated use.
    code.append(indent_code("""
        if content is not None and content is not False:
            content = Markup(content)
    """, level))
```

и предупреждение (\~2498–2504): «Replace by @t-out, and explicitely wrap content in `Markup` if necessary (which likely is not the case)».

- `t-out` экранирует обычную строку и выводит как есть только объект `Markup`. Решение «доверять ли HTML» переносится из шаблона в Python-код, туда, где создаётся `Markup`.
- Дыра — `Markup(f"<b>{partner.name}</b>")` или `Markup(user_input)`. Правильно — `Markup("<b>%s</b>") % partner.name`: подстановка в `Markup` через `%` экранирует аргумент. Это поведение библиотеки `markupsafe`, а не кода Odoo, в исходниках 19.0 я его не проверял.
- Поле `fields.Html` по умолчанию санитизирует ввод (`odoo/orm/fields_textual.py`, \~578–584: `sanitize=True`, `sanitize_tags=True`, `sanitize_attributes=True`, `sanitize_form=True`). `_convert` (\~634–639) пропускает санитизацию, если `not validate or not self.sanitize`. Поле с `sanitize=False`, доступное на запись портальному пользователю, — хранимая XSS.
- `sanitize_overridable=True` позволяет группе `base.group_sanitize_override` сохранять несанитизированный HTML. Другие пользователи такое значение потом не смогут сохранить (`UserError` в `_convert`, \~661–693).

## 8. Краткая сводка механики

| Дыра | Почему возникает (код 19.0) | Правильный паттерн |
| --- | --- | --- |
| `sudo().browse(id)` в контроллере | `browse` не проверяет права, `sudo` снимает ACL/rules | `check_access` на записи пользователя → потом `*_sudo` (`_document_check_access`) |
| Изменение по GET | CSRF только для не-`SAFE_HTTP_METHODS` | `methods=['POST']`, `csrf` не отключать без своей защиты |
| Публичный метод с `sudo()` | `get_public_method` пускает всё без `_` и без `@api.private` | `_` / `@api.private` или явная проверка прав в начале метода |
| related к закрытой записи | related: `compute_sudo=True` по умолчанию | `groups=` на related или `compute_sudo=False` |
| stored compute-агрегат | stored compute: `compute_sudo=True` по умолчанию | `groups=` на агрегате, нехранимое поле |
| Поиск по related | `_search_related` → `any!` без rules | `compute_sudo=False` или `groups=` |
| f-строка в SQL | сырой SQL без params и без rules | `SQL("... %s", v)`, `SQL.identifier`, проверка прав на результат |
| `Markup(f"...")`, `t-raw` | `Markup` = «доверенный HTML» | `Markup("...%s") % v`, `t-out`, `Html(sanitize=True)` |

Общее правило: **`sudo` — это не способ починить AccessError, а утверждение «я уже проверил права другим способом».** Если в коде рядом с `sudo()` нельзя указать, где именно сделана эта проверка, — это дыра.

## 9. Практическая задача (локальный Odoo 19)

Создайте модуль `x_sec_lab`, который намеренно содержит три дыры, затем закройте их.

1. Модель `x.sec.note`: `name`, `owner_id` (Many2one `res.users`, default — текущий пользователь), `partner_id` (Many2one `res.partner`), `secret` (Char, `groups='base.group_system'`), `partner_phone = fields.Char(related='partner_id.phone')`, `access_token` (Char). ACL: чтение для `base.group_portal` и `base.group_user`, record rule `[('owner_id', '=', user.id)]` для обеих групп.
2. Контроллер с дырой:

```python
@http.route('/lab/note/<int:note_id>', type='http', auth='public')
def note(self, note_id, **kw):
    note = request.env['x.sec.note'].sudo().browse(note_id)
    return request.make_response(f"{note.name} {note.secret} {note.partner_phone}")
```

3. Атакуйте (в отдельном окне без входа и под портальным пользователем):
   - `curl http://localhost:8069/lab/note/1`, затем 2, 3… — что видит аноним? Видно ли `secret`?
   - Под портальным пользователем (в `odoo-bin shell` через `env['x.sec.note'].with_user(portal_user)` или из браузерной сессии портала через `/web/dataset/call_kw`) найдите свои заметки с доменом `[('partner_phone', 'ilike', '+375')]`, где партнёр **недоступен** порталу. Затем прочитайте `partner_phone` своей заметки, ссылающейся на чужого партнёра.
4. Исправьте:
   - контроллер — через `CustomerPortal._document_check_access('x.sec.note', note_id, access_token)` (унаследуйте `portal.controllers.portal.CustomerPortal`), а одинаковый ответ 404 для `AccessError` и `MissingError`;
   - `partner_phone` — задайте `compute_sudo=False` и снова выполните оба запроса из пункта 3. Какое исключение и с каким текстом («Implicitly accessed through...»?) вы получили при чтении и что изменилось в поиске?
   - добавьте публичный метод `action_reveal(self)`, который возвращает `self.sudo().secret`. Вызовите его по RPC под порталом, а затем закройте двумя способами: `@api.private` и проверкой `self.env.user.has_group('base.group_system')`. Сравните тексты ошибок.
5. Запишите, какой из трёх запросов пункта 3 вас удивил и почему.

## 10. Экспертные вопросы

1. `_document_check_access` проверяет `exists()` в суперрежиме **до** `check_access('read')`. Что сломается или утечёт, если поменять порядок или выполнить `exists()` от имени портального пользователя? Почему в `attachment_remove` оба исключения сводятся к одному `UserError`?
2. Чем отличается `record.with_user(SUPERUSER_ID)` от `record.sudo()` по `env.uid`, `env.su`, `env.user`, `env.company` и `create_uid` новых записей? В каком случае выбор между ними меняет результат бизнес-логики, а не только аудит?
3. Почему у stored compute `compute_sudo` по умолчанию `True`, а у нехранимого — `False`? Приведите сценарий, в котором нехранимый compute с `compute_sudo=True` даёт **разные** значения одному пользователю в зависимости от того, каким методом (UI, RPC, Python) его читают, — или объясните, почему это невозможно.
4. Пользователь не может читать `res.partner` X (record rule), но может читать тикет T с `partner_id = X` и `partner_email = related('partner_id.email')`. Опишите по коду 19.0, что вернут `T.read(['partner_email'])`, `T.read(['partner_id'])` (что будет с `display_name`?) и `search([('partner_email', '=', ...)])`. Что изменит `related_sudo=False`?
5. `type='jsonrpc'`-маршрут с `auth='user'` не проверяет CSRF. При каких настройках (`cors=`, прокси, Content-Type) это становится реальной уязвимостью? Что бы вы проверили на ревью маршрута, который принимает и `jsonrpc`, и form-данные?
