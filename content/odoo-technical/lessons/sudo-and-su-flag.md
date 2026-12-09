---
title: sudo() и флаг su — что обходит суперрежим, а что нет
slug: sudo-and-su-flag
direction: odoo-technical
module: security
order: 30
level: advanced
kind: lesson
est_minutes: 25
summary: 'Что на самом деле делает sudo(): флаг su, который он выключает в ACL, record rules и groups=, и что su не обходит.'
outcomes:
- Что меняет sudo() и как ведут себя env.user, is_admin и is_system под su
- 'Какие слои проверок su пропускает: ACL, record rules, поля с groups='
- Что su не обходит и как sudo() соотносится с RPC и @api.private
- Как compute_sudo влияет на пересчёт и ключ кэша
prerequisites: []
tags:
- security
- sudo
- su
- orm
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
- title: odoo/orm/environments.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/environments.py
- title: odoo/orm/fields.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py
- title: odoo/orm/fields_relational.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields_relational.py
- title: odoo/addons/base/models/ir_model.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_model.py
- title: odoo/addons/base/models/ir_rule.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_rule.py
- title: odoo/addons/base/models/res_users.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/res_users.py
- title: odoo/service/model.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/service/model.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Третий урок модуля 4 «Безопасность». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/orm/models.py`, `odoo/orm/environments.py`, `odoo/orm/fields.py`, `odoo/orm/fields_relational.py`, `odoo/addons/base/models/ir_model.py`, `odoo/addons/base/models/ir_rule.py`, `odoo/addons/base/models/res_users.py`, `odoo/service/model.py`. Номера строк — по состоянию ветки на момент подготовки урока (HEAD `3535c63c`), поэтому они приблизительные (`~`).
:::

::: tip
В диагностике пункт «sudo: поля с groups= и мультикомпания» был отмечен как «частично» — сегодняшний урок ровно про это.
:::

## 1. Тема и зачем она нужна

В [Урок 7: Environment и Transaction — sudo, with\_user, with\_context и общий кэш транзакции](/directions/odoo-technical/lessons/environment-and-transaction/) мы разобрали, **как** устроен флаг `su` в `Environment`: `uid=1` всегда включает `su`, переход в `su` чистит `default_*` из контекста, `with_user` сбрасывает `su`. Сегодня обратный взгляд — со стороны проверок безопасности: **какие проверки смотрят на `env.su` и пропускают себя, а какие работают и под `sudo()`**.

В реальных проектах это главный источник двух противоположных багов:

- **Дыра**: в контроллере `request.env['x'].sudo().browse(id)` — и портальный пользователь читает/пишет чужое, потому что ушли и ACL, и record rules, и `groups=` на полях.
- **«sudo не помог»**: под `sudo()` всё равно летит `UserError` о несовместимых компаниях, срабатывает `@api.constrains`, а `create_uid` оказывается не `OdooBot`, а реальный пользователь.

Ещё несколько ловушек, которые объясняет исходник:

- `self.env.is_admin()` под `sudo()` возвращает `True` даже для портального пользователя.
- `self.env.user` под `sudo()` — **тот же** пользователь, не суперпользователь.
- `with_context(allowed_company_ids=[чужая])` под `sudo()` не бросает `AccessError`.
- Команды x2many на `res.users`, `ir.rule`, `ir.model.access` и ещё нескольких моделях под `sudo()` **выполняются не в su**.

## 2. Что такое `sudo()` на самом деле

`odoo/orm/models.py` (\~5972–5997):

```python
@api.private
def sudo(self, flag: bool = True) -> Self:
    """ Return a new version of this recordset with superuser mode enabled or
    disabled, depending on `flag`. The superuser mode does not change the
    current user, and simply bypasses access rights checks.
    ...
    """
    assert isinstance(flag, bool)
    if flag == self.env.su:
        return self
    return self.with_env(self.env(su=flag))
```

По строкам:

- `@api.private` — метод нельзя вызвать по RPC (разберём в разделе 9).
- «does not change the current user» — `uid` остаётся прежним. Меняется **только** флаг `su` окружения.
- `if flag == self.env.su: return self` — `sudo()` на уже sudo-recordset возвращает тот же объект, без нового окружения.
- `self.env(su=flag)` — через `Environment.__call__` (урок 7). Напомню ключевую строку `odoo/orm/environments.py` (\~146–148):

```python
if context is None:
    context = clean_context(self.context) if su and not self.su else self.context
su = (user is None and self.su) if su is None else su
return Environment(cr, uid, context, su)
```

А `with_user` (\~5999–6007) явно передаёт `su=False`:

```python
def with_user(self, user: BaseModel | IdType) -> Self:
    if not user:
        return self
    return self.with_env(self.env(user=user, su=False))
```

Значит `rec.sudo().with_user(u)` — уже **не** sudo (кроме `u == 1`: `__new__` снова включит `su`). А `rec.with_user(u).sudo()` — sudo с `uid = u`. Порядок вызовов важен.

Флаг `su` распространяется дальше через `env`: `record.partner_id` возвращает recordset в том же окружении, значит тоже в `su`. Всё, что вы достаёте из sudo-записи по связям, — тоже sudo, пока явно не сделаете `sudo(False)`.

## 3. `env.user`, `is_admin`, `is_system` под su

`odoo/orm/environments.py` (\~178–213):

```python
def is_superuser(self) -> bool:
    """ Return whether the environment is in superuser mode. """
    return self.su

def is_admin(self) -> bool:
    return self.su or self.user._is_admin()

def is_system(self) -> bool:
    return self.su or self.user._is_system()
...
@functools.cached_property
def user(self) -> BaseModel:
    return self(su=True)['res.users'].browse(self.uid)
```

- `is_superuser()` — это **просто `env.su`**, а не «uid == 1». Для проверки «это `__system__`» есть `res.users._is_superuser()` (`res_users.py` \~1185: `self.id == SUPERUSER_ID`).
- `is_admin()` / `is_system()` под `su` безусловно `True`. Код вида `if self.env.is_admin(): разрешить` внутри sudo-ветки разрешит всё всем.
- `env.user` **всегда** sudo-запись текущего `uid`, независимо от `env.su`. Поэтому `self.env.user.partner_id.name` читается без ACL даже в обычном окружении — а вот *кто* пользователь, не меняется.
- `user.has_group(...)` смотрит на группы **этого** пользователя (`res_users.py` \~1075 проверяет `env.su` только для разрешения спрашивать про чужого пользователя). `env.user.has_group('base.group_system')` под `sudo()` у портальщика вернёт `False`, а `env.is_system()` — `True`. Это два разных вопроса.

## 4. Слой 1: ACL — `ir.model.access.check`

`odoo/addons/base/models/ir_model.py` (\~2178–2181):

```python
def check(self, model, mode='read', raise_exception=True):
    if self.env.su:
        # User root have all accesses
        return True
```

Первая же строка. Под `su` таблица `ir_model_access` даже не запрашивается.

## 5. Слой 2: record rules — `_get_rules` и `_search`

`odoo/addons/base/models/ir_rule.py` (\~113–121, видели в уроке 20):

```python
def _get_rules(self, model_name, mode='read'):
    ...
    if self.env.su:
        return self.browse(())
```

Под `su` правил нет → `_compute_domain` собирает пустой домен. Обратите внимание: ключ `ormcache` у `_compute_domain` включает `self.env.su`, так что sudo- и не-sudo-домены кэшируются раздельно.

Но в `search` правила вообще не доходят до `ir.rule`: `odoo/orm/models.py`, `_search` (\~5370–5400):

```python
check_access = not (self.env.su or bypass_access)
if check_access:
    self.browse().check_access('read')
...
# security access domain
if check_access:
    self_sudo = self.sudo().with_context(active_test=False)
    sec_domain = self.env['ir.rule']._compute_domain(self._name, 'read')
    ...
        query.add_where(sec_domain._to_sql(self_sudo, self._table, query))
```

- Один флаг `check_access` выключает **и** ACL (`check_access('read')` на пустом recordset), **и** добавление домена правил в `WHERE`.
- `active_test` под `su` **не** выключается: блок про `active` выше по коду от `su` не зависит. `sudo().search([])` по-прежнему не вернёт архивные записи.

## 6. Единая точка: `check_access` / `has_access` / `_filtered_access`

`odoo/orm/models.py` (\~4110–4139):

```python
@api.private  # use has_access
def check_access(self, operation: str) -> None:
    if not self.env.su and (result := self._check_access(operation)):
        raise result[1]()

def has_access(self, operation: str) -> bool:
    return self.env.su or not self._check_access(operation)

def _filtered_access(self, operation: str):
    if self and not self.env.su and (result := self._check_access(operation)):
        return self - result[0]
    return self
```

Важная деталь: проверка `env.su` стоит **снаружи** `_check_access`. Если вы переопределили `_check_access` в своей модели (докстринг прямо это разрешает: «may be overridden in order to restrict the access»), под `sudo()` ваш код **не вызовется вообще**. Нельзя через `_check_access` сделать ограничение «даже для sudo».

`write` / `unlink` / `create` зовут именно `check_access` (`write` \~4384, `unlink` \~4209, `create` \~4646 и \~4957) — значит под `su` все четыре операции проходят без ACL и правил.

## 7. Слой 3: поля с `groups=`

`odoo/orm/models.py` (\~3374–3386):

```python
@api.model
def _has_field_access(self, field: Field, operation) -> bool:
    if not field.groups or self.env.su:
        return True
    if field.groups == NO_ACCESS:
        return False
    return self.env.user.has_groups(field.groups)
```

И дескриптор поля, `odoo/orm/fields.py`, `Field.__get__` (\~1643–1652):

```python
env = record.env
if not (env.su or record._has_field_access(self, 'read')):
    # optimization: we called _has_field_access() to avoid an extra
    # function call in _check_field_access()
    record._check_field_access(self, 'read')
```

- Под `su` поле с `groups=` читается и пишется (в `write` \~4385–4389 каждое поле из `vals` идёт через `_check_field_access(..., 'write')`, а тот — через `_has_field_access`).
- Даже `NO_ACCESS` под `su` не срабатывает: проверка `env.su` идёт раньше.
- `fields_get` фильтрует поля через тот же `_has_field_access` (\~3364), а `read()` без списка полей берёт их из `fields_get`. Поэтому `sudo().read()` без списка полей отдаст и поля с `groups=` — частая утечка в JSON-контроллерах. (Старый `check_field_access_rights` в 19.0 помечен `@api.deprecated`, но под `su` тоже сразу возвращает все поля, \~3456.)

Подробно про поля с `groups=` будет отдельный урок; сегодня важно запомнить, что `su` снимает и этот слой.

## 8. Что `su` **не** обходит

### 8.1. Согласованность компаний: `_check_company`

`odoo/orm/models.py`, конец `write` (\~4522–4523) и `create` (\~4749–4750):

```python
if self._check_company_auto:
    self._check_company(list(vals))
```

Ни здесь, ни в самом `_check_company` (\~4015) нет проверки `env.su`. Наоборот, значения связей он сам читает через `record.sudo()[name]` (\~4064) — проверка всегда видит реальные данные, а не обрезанные правилами. Итог: `sudo().write({'partner_id': партнёр_другой_компании})` на модели с `_check_company_auto = True` и полем `check_company=True` упадёт с `UserError` «Uh-oh! You’ve got some company inconsistencies here». `sudo()` — не способ «пропихнуть» межкомпанийскую связь.

### 8.2. Но `env.company` / `env.companies` — обходит

`odoo/orm/environments.py` (\~216–244):

```python
company_ids = self.context.get('allowed_company_ids', [])
if company_ids:
    if not self.su:
        user_company_ids = self.user._get_company_ids()
        if set(company_ids) - set(user_company_ids):
            raise AccessError(self._("Access to unauthorized or invalid companies."))
    return self['res.company'].browse(company_ids[0])
return self.user.company_id.with_env(self)
```

Без `su` чужая компания в `allowed_company_ids` даёт `AccessError`. Под `su` — без проверки, докстринг прямо говорит: «No sanity checks applied in sudo mode!». Это сделано намеренно для межкомпанийских операций. Отсюда комбинация: под `sudo()` можно **выбрать** чужую компанию как текущую, но связать записи разных компаний `_check_company` всё равно не даст.

### 8.3. Ограничения и логика модели

`sudo()` выключает только **проверки прав**. Работают как обычно: `@api.constrains` и SQL-ограничения (урок 18), `ondelete='restrict'`, `_check_company`, переопределённые `create`/`write` с бизнес-проверками и `UserError`. Также не меняется `active_test` (раздел 5).

### 8.4. Кто записан в `create_uid` / `write_uid`

`create` (\~4808–4810) и `write` (\~4401):

```python
vals.setdefault('create_uid', self.env.uid)
...
vals.setdefault('write_uid', self.env.uid)
```

Берётся `env.uid`, а `sudo()` его не меняет. Запись, созданная портальным пользователем через `sudo().create(...)`, будет с `create_uid` = портальный пользователь. Если нужен «системный» автор — это `with_user(SUPERUSER_ID)` / `env.ref('base.user_root')`, а не `sudo()`.

### 8.5. x2many-команды на защищённых моделях: `_allow_sudo_commands`

`odoo/orm/models.py` (\~457):

```python
_allow_sudo_commands: bool = True
"""Allow One2many and Many2many Commands targeting this model in an environment using `sudo()` or `with_user()`.
...
"""
```

`odoo/orm/fields_relational.py` (\~774–779):

```python
def _check_sudo_commands(self, comodel):
    # if the model doesn't accept sudo commands
    if not comodel._allow_sudo_commands:
        # Then, disable sudo and reset the transaction origin user
        return comodel.sudo(False).with_user(comodel.env.transaction.default_env.uid)
    return comodel
```

- Вызывается в `write_real` у One2many (\~984) и Many2many (\~1434) и ещё в двух местах (\~1091, \~1617).
- Если comodel запрещает sudo-команды, команды (`CREATE`, `UPDATE`, `DELETE`...) выполняются **без su** и **от имени пользователя транзакции** — `default_env.uid`, то есть первого окружения транзакции с валидным uid (`environments.py` \~87–88). Это защищает от сценария `sudo().with_user(admin)`: сменить пользователя на более привилегированного недостаточно.
- В 19.0 `_allow_sudo_commands = False` стоит у `ir.model`, `ir.model.fields`, `ir.model.fields.selection`, `ir.model.constraint`, `ir.model.relation`, `ir.model.access`, `ir.model.data` (`ir_model.py`), `res.users`, `res.users.apikeys` (`res_users.py`) и `ir.rule`.

В Many2many после записи связей есть ещё одна проверка (\~1508–1516):

```python
# check comodel access of added records
# we check the su flag of the environment of records, because su may be
# disabled on the comodel
if not model.env.su:
    comodel.browse(...).check_access('read')
```

То есть «можно ли сослаться на эти записи» решается по `su` **исходной** записи, а не comodel.

## 9. `sudo()` и RPC: `@api.private`

`odoo/service/model.py`, `get_public_method` (\~45–69):

```python
if name.startswith('_') or name in _UNSAFE_ATTRIBUTES:
    raise AccessError(e)
...
for mro_cls in cls.mro():
    if not (cla_method := getattr(mro_cls, name, None)):
        continue
    if getattr(cla_method, '_api_private', False):
        raise AccessError(e)
```

`sudo`, `with_user`, `with_company`, `check_access` помечены `@api.private` — клиент не может вызвать `sudo` через `call_kw`. Значит каждый `sudo()` в системе — это **решение серверного кода**. За утечку через `sudo()` в контроллере отвечает тот, кто его написал.

## 10. Пересчёт: `compute_sudo` и ключ кэша

`odoo/orm/fields.py` (\~446–456):

```python
attrs['compute_sudo'] = attrs.get('compute_sudo', store)
...
attrs['compute_sudo'] = attrs.get('compute_sudo', attrs.get('related_sudo', True))
```

И `compute_value` (\~1898–1901):

```python
env = records.env
if self.compute_sudo:
    records = records.sudo()
```

- Хранимый compute по умолчанию считается в `su`: значение одно на запись в базе и не должно зависеть от прав того, кто вызвал пересчёт.
- Нехранимый compute по умолчанию `compute_sudo=False` — считается с правами читающего; related — по умолчанию в `su`.
- `odoo/orm/environments.py`, `cache_key` (\~476–477): для полей с `@api.depends_context('uid')` ключ — `self.uid if field.compute_sudo else (self.uid, self.su)`. У нехранимого поля без `compute_sudo` значения для `sudo()` и обычного окружения кэшируются **раздельно**.

## 11. Краткое резюме механики

::: note
- `sudo()` меняет **только** `env.su`; `uid`, компания и (почти) контекст прежние. `with_user()` всегда сбрасывает `su` (кроме `uid=1`).
- Под `su` пропускаются: ACL (`ir.model.access.check`), record rules (`_get_rules`, `WHERE` в `_search`), `check_access`/`has_access`/`_filtered_access` (снаружи `_check_access`), поля с `groups=` (включая `NO_ACCESS`), проверка `allowed_company_ids` в `env.company`/`env.companies`.
- `env.is_admin()`/`is_system()`/`is_superuser()` под `su` — `True`; `env.user` и `has_group` — по реальному пользователю.
- **Не** пропускаются: `_check_company`, `@api.constrains`, SQL-ограничения, бизнес-`UserError`, `active_test`; `create_uid`/`write_uid` = реальный `uid`.
- x2many-команды на моделях с `_allow_sudo_commands = False` выполняются без `su` от пользователя транзакции.
- Хранимый compute и related считаются в `su` по умолчанию (`compute_sudo`).
- `sudo` — `@api.private`, по RPC недоступен.
:::

## 12. Практика на локальном Odoo 19

Нужна база с demo-данными. Запустите `odoo-bin shell -d <db>` (в shell окружение `env` — `uid=1`, то есть уже `su`). В конце сделайте `env.cr.rollback()`.

1. **Флаги.** Для `demo = env.ref('base.user_demo')` и `P = env['res.partner'].with_user(demo)` выведите `env.su`, `uid`, `env.user`, `env.is_admin()`, `env.user.has_group('base.group_system')` для `P`, `P.sudo()`, `P.sudo().with_user(demo)` и `P.with_user(demo).sudo()`. Объясните каждую строку.
2. **ACL, rules, поля.** Найдите модель и поле с `groups=`, недоступное `demo` (перечислите `[(n, f.groups) for n, f in Model._fields.items() if f.groups]`). Прочитайте поле через `with_user(demo)` и через `.sudo()`. Сравните `env['ir.rule'].with_user(demo)._compute_domain('res.partner', 'read')` и то же с `.sudo()`.
3. **Компании.** Создайте `c2 = env['res.company'].create({'name': 'C2 sudo test'})` (demo в ней нет). Сравните `P.with_context(allowed_company_ids=[c2.id]).env.company` и тот же вызов на `P.sudo()`. Потом найдите модель с `_check_company_auto = True` (например, через `[m for m in env.registry if env[m]._check_company_auto]`) и попробуйте под `sudo()` связать запись с объектом из чужой компании. Что вылетит и откуда?
4. **Автор записи.** `p = P.sudo().create({'name': 'sudo author'})` — чему равны `p.create_uid` и `p.write_uid`? Сравните с `P.with_user(env.ref('base.user_root')).create(...)`.

## 13. Вопросы экспертного уровня

1. Вы переопределили `_check_access` в своей модели, чтобы запретить `unlink` закрытых документов «для всех». Почему это не защитит от `record.sudo().unlink()` в чужом модуле? Где и как тогда ставить такую защиту, и чем это отличается по поведению от `@api.ondelete`?
2. `_check_sudo_commands` переключает comodel на `transaction.default_env.uid`, а не на `env.uid`. Какую атаку закрывает именно `default_env`, а не текущий `uid`? Что увидите в `odoo-bin shell` (и почему там эффект незаметен)? Почему в Many2many проверка `check_access('read')` новых связей опирается на `model.env.su`, а не на `comodel.env.su`?
3. В портальном контроллере: `order = request.env['sale.order'].sudo().browse(int(order_id))`, затем `order.write({'note': kw['note']})`. Перечислите, какие проверки при этом `write` **сработают**, а какие **нет**, с файлами/методами. Чем опасен такой код и какой минимальный шаблон вы бы использовали вместо него, оставаясь в рамках механики этого урока?
4. Поле `margin = fields.Float(compute='_compute_margin')` (не хранимое) зависит от `cost_price` с `groups='base.group_system'`. Что получит обычный пользователь при чтении `margin`, и что изменится при `compute_sudo=True`? Как в этом случае работает ключ кэша, если добавить `@api.depends_context('uid')`?
5. Почему `env.company` под `su` позволяет взять чужую компанию, а `_check_company` под `su` всё равно бросает `UserError`? Приведите сценарий межкомпанийской операции, где нужно первое, и объясните, какую поломку данных предотвращает второе.
