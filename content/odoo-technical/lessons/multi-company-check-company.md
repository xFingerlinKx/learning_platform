---
title: Мультикомпания — check_company, _check_company и with_company
slug: multi-company-check-company
direction: odoo-technical
module: security
order: 50
level: advanced
kind: lesson
est_minutes: 25
summary: 'Как работает мультикомпания в ORM: allowed_company_ids, env.company и env.companies, with_company, ключ кэша, record rules и серверная проверка _check_company.'
outcomes:
- Откуда берётся allowed_company_ids и как строятся env.company и env.companies
- Как работает with_company и зачем компания в ключе кэша
- Как record rules используют company_ids и company_id
- Чем check_company=True на поле отличается от серверной проверки _check_company
prerequisites: []
tags:
- security
- multi-company
- check-company
- orm
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/orm/environments.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/environments.py
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
- title: odoo/orm/fields.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py
- title: odoo/orm/fields_relational.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields_relational.py
- title: odoo/addons/base/models/ir_rule.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_rule.py
- title: odoo/addons/base/models/res_users.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/res_users.py
- title: odoo/addons/base/security/base_security.xml
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/security/base_security.xml
- title: addons/web/models/ir_http.py
  url: https://github.com/odoo/odoo/blob/19.0/addons/web/models/ir_http.py
- title: addons/web/static/src/core/user.js
  url: https://github.com/odoo/odoo/blob/19.0/addons/web/static/src/core/user.js
status: published
updated: 2026-12-09
lang: ru
---

::: note
Пятый урок модуля 4 «Безопасность». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/orm/environments.py`, `odoo/orm/models.py`, `odoo/orm/fields.py`, `odoo/orm/fields_relational.py`, `odoo/addons/base/models/ir_rule.py`, `odoo/addons/base/models/res_users.py`, `odoo/addons/base/security/base_security.xml`, `addons/web/models/ir_http.py`, `addons/web/static/src/core/user.js`, а примеры использования — из `addons/sale`, `addons/account`, `addons/product`. Номера строк даны по состоянию ветки на момент подготовки урока (HEAD `af18610d`), поэтому они приблизительные (`~`).
:::

::: tip
В уроке 20 мы видели, что `_compute_domain` кэшируется по ключу `allowed_company_ids`. В уроке 21 разбирали, что `su` снимает проверки. Сегодня оба факта сходятся в одной теме — мультикомпании.
:::

## 1. Тема и зачем она нужна

ACL, record rules и `groups=` отвечают на вопрос «что можно этому пользователю». У мультикомпании вопрос другой: «**в какой компании** он сейчас работает и не смешивает ли документ данные разных компаний». В ORM 19.0 у этого механизма две половины:

- **Контекст и окружение:** ключ `allowed_company_ids`, свойства `env.company` / `env.companies`, метод `with_company`. Отсюда берут значения record rules (`company_ids`), `company_dependent`-поля и значения по умолчанию вроде `default=lambda self: self.env.company`.
- **Согласованность связей:** атрибут поля `check_company=True`, флаг модели `_check_company_auto`, методы `_check_company` и `_check_company_domain`.

Где это всплывает в реальных проектах:

- `UserError: Uh-oh! You’ve got some company inconsistencies here` при подтверждении заказа или импорте. Нужно понимать, какое поле проверяется и относительно какой компании.
- `AccessError: Access to unauthorized or invalid companies.` в cron, контроллере или интеграции. В контекст попал id компании, которой у пользователя нет.
- Отчёт или контроллер `type='http'` «видит» документы всех компаний пользователя, а не только выбранной в переключателе.
- `company_dependent`-поле (например, счёт или цена) возвращает «не то» значение, потому что код работает не в той компании.
- Кастомная модель с `check_company=True` на полях, но без `_check_company_auto = True`. В интерфейсе домен есть, а на сервере проверки нет.

## 2. Откуда берётся `allowed_company_ids`

В ядре ORM `allowed_company_ids` — это **обычный ключ контекста**. Его кладёт туда веб-клиент. `addons/web/static/src/core/user.js` (\~57–78):

```javascript
function updateActiveCompanies(cids, allowedCompanies, defaultCompanyId) {
    activeCompanies = [];
    cids.forEach((cid) => {
        activeCompanies.push(allowedCompanies.find((c) => c.id === cid));
    });
    ...
    activeCompanies = [activeCompanies[0]].concat(
        sortBy(activeCompanies.slice(1), (c) => c.id)
    );
    // update browser data
    cookie.set("cids", activeCompanies.map((c) => c.id).join("-"));
    Object.assign(context, { allowed_company_ids: activeCompanies.map((c) => c.id) });
```

Построчно:

- `cids` клиент берёт из cookie `cids` (функция `getCookieCompanyIds`, \~15–26). Значения — id через `-`, например `3-1-2`.
- Список фильтруется по `allowedCompanies`. Этот словарь приходит в `session_info` (`addons/web/models/ir_http.py`, \~153: `self.env['res.company'].browse(user._get_company_ids())`). Если хоть один id неизвестен, берётся компания по умолчанию.
- **Первая компания — текущая.** Остальные сортируются по id, «to reduce the entropy of the `allowed_company_ids` key» (комментарий в коде): контекст входит в ключи RPC-кэша.
- Список пишется в cookie и в `user.context`. С этим контекстом уходит каждый RPC.

На сервере в `addons/web/models/ir_http.py` с cookie делают только две вещи: `_sanitize_cookies` (\~45–48) заменяет `,` на `-`, `_post_logout` (\~67–69) удаляет cookie. В `odoo/http.py` ветки 19.0 строки `cids` и `allowed_company_ids` не встречаются (проверил grep). Значит, в ядре **сервер не превращает cookie в контекст**. Ключ приходит только в `context` RPC-вызова. Отдельные модули (например, website) могут делать это сами — их я сегодня не проверял.

::: warning
Следствие: в контроллере `type='http'`, в cron и в `odoo-bin shell` `allowed_company_ids` обычно **нет**. Ниже увидим, что тогда `env.companies` = **все** активные компании пользователя, а `env.company` = его основная компания.
:::

## 3. `env.company` и `env.companies`

`odoo/orm/environments.py`, `Environment.company` (\~215–244):

```python
@functools.cached_property
def company(self) -> BaseModel:
    ...
    company_ids = self.context.get('allowed_company_ids', [])
    if company_ids:
        if not self.su:
            user_company_ids = self.user._get_company_ids()
            if set(company_ids) - set(user_company_ids):
                raise AccessError(self._("Access to unauthorized or invalid companies."))
        return self['res.company'].browse(company_ids[0])
    return self.user.company_id.with_env(self)
```

- `@functools.cached_property`: значение считается **один раз на объект `Environment`**. Новый контекст (`with_context`, `with_company`) даёт новое окружение, и значение считается заново.
- Проверяется **весь** список, а не только первый элемент. Одна чужая компания в хвосте списка — и `AccessError` при первом обращении к `env.company`.
- Проверка ленивая. `with_context(allowed_company_ids=[999])` сам ничего не бросает. Ошибка появится там, где кто-то впервые прочитает `env.company` или `env.companies`.
- `if not self.su` — в sudo-режиме проверки нет. Докстринг прямо предупреждает: «No sanity checks applied in sudo mode!». Так задумано для межкомпанийных операций.
- Если ключа нет — основная компания пользователя `self.user.company_id`.

`Environment.companies` (\~246–289) устроен так же, но фолбэк другой:

```python
company_ids = self.context.get('allowed_company_ids', [])
user_company_ids = self.user._get_company_ids()
if company_ids:
    if not self.su:
        if set(company_ids) - set(user_company_ids):
            raise AccessError(self._("Access to unauthorized or invalid companies."))
    return self['res.company'].browse(company_ids)
# By setting the default companies to all user companies instead of the main one
# we save a lot of potential trouble in all "out of context" calls, such as
# /mail/redirect or /web/image, etc. ...
return self['res.company'].browse(user_company_ids)
```

- Без контекста — **все** компании пользователя. Комментарий объясняет почему: «out of context» вызовы (`/mail/redirect`, `/web/image`, печать отчёта по записям разных компаний).
- Порядок `browse(company_ids)` сохраняется: `env.companies[0] == env.company`, когда ключ задан.

Откуда берётся «список компаний пользователя» — `odoo/addons/base/models/res_users.py` (\~731–735):

```python
@tools.ormcache('self.id')
def _get_company_ids(self):
    # use search() instead of `self.company_ids` to avoid extra query for `active_test`
    domain = [('active', '=', True), ('user_ids', 'in', self.id)]
    return self.env['res.company'].search(domain)._ids
```

- Результат лежит в `ormcache` по id пользователя. Это кэш реестра, а не транзакции. Его сбрасывает `ResUsers.write` (\~631–650): если в `vals` есть `company_id`/`company_ids`, для всех окружений транзакции с этим пользователем вызывается `reset_cached_properties(env)` — так сбрасываются ленивые `company`/`companies`. А поскольку `company_ids` входит в `_get_invalidation_fields()` (\~744), вызывается и `registry.clear_cache()`.
- В список попадают только **активные** компании. Архивная компания в `allowed_company_ids` даст `AccessError`.

## 4. `with_company` и защита ключа в `with_context`

`odoo/orm/models.py`, `BaseModel.with_company` (\~6009–6037):

```python
@api.private
def with_company(self, company: BaseModel | IdType) -> Self:
    if not company:
        # With company = None/False/0/[]/empty recordset: keep current environment
        return self

    company_id = int(company)
    allowed_company_ids = self.env.context.get('allowed_company_ids') or []
    if allowed_company_ids and company_id == allowed_company_ids[0]:
        return self
    # Copy the allowed_company_ids list
    # to avoid modifying the context of the current environment.
    allowed_company_ids = list(allowed_company_ids)
    if company_id in allowed_company_ids:
        allowed_company_ids.remove(company_id)
    allowed_company_ids.insert(0, company_id)

    return self.with_context(allowed_company_ids=allowed_company_ids)
```

- `@api.private`: метод нельзя вызвать по RPC.
- Пустая компания → тот же recordset, никакой ошибки. Удобно для `rec.with_company(rec.company_id)`, когда `company_id` пустой, но может скрыть баг.
- `int(company)` требует одну запись: для recordset из двух компаний `int()` упадёт.
- Компания **перемещается в начало** списка, остальные сохраняются. Значит, `env.companies` после `with_company` = старые компании + новая.
- **Проверки прав здесь нет.** Докстринг: «When using an unauthorized company for current user, accessing the company(ies) on the environment may trigger an AccessError if not done in a sudoed environment».
- Без ключа в контексте результат — `[company_id]`. Тогда `env.companies` сужается до одной компании, а не «все компании пользователя + новая». Это отличается от формулы в докстринге (`self.env.companies | company`) — сверьте в практике.

`BaseModel.with_context` (\~6040–6074) следит за этим ключом:

```python
context = dict(ctx if ctx is not None else self.env.context, **overrides)
if 'force_company' in context:
    warnings.warn(
        "Since 19.0, context key 'force_company' is no longer supported. "
        "Use with_company(company) instead.",
        DeprecationWarning,
    )
if 'company' in context:
    warnings.warn(
        "Context key 'company' is not recommended, because "
        "of its special meaning in @depends_context.",
    )
if 'allowed_company_ids' not in context and 'allowed_company_ids' in self.env.context:
    # Force 'allowed_company_ids' to be kept when context is overridden
    # without 'allowed_company_ids'
    context['allowed_company_ids'] = self.env.context['allowed_company_ids']
```

- `force_company` в 19.0 больше не работает (DeprecationWarning). При миграции старого кода ищите его grep'ом.
- Ключ `company` в контексте не рекомендуется: в `@depends_context` слово `'company'` значит «текущая компания», а не ключ контекста (раздел 5).
- Даже `with_context({})` **не сбрасывает** `allowed_company_ids`. Сбросить его можно только явно: `with_context(allowed_company_ids=...)`.

## 5. Компания как часть ключа кэша

`odoo/orm/environments.py`, `Environment.cache_key` (\~471–476):

```python
def cache_key(self, field: Field) -> typing.Any:
    """ Return the cache key of the given ``field``. """
    def get(key, get_context=self.context.get):
        if key == 'company':
            return self.company.id
```

`odoo/orm/fields.py`, `Field._get_attrs` (\~414), ветка для `company_dependent` (\~466–477):

```python
if attrs.get('company_dependent'):
    ...
    attrs['copy'] = attrs.get('copy', False)
    # speed up search and on delete
    attrs['index'] = attrs.get('index', 'btree_not_null')
    attrs['prefetch'] = attrs.get('prefetch', 'company_dependent')
    attrs['_depends_context'] = ('company',)
```

- Каждое `company_dependent`-поле автоматически получает `depends_context=('company',)`. В кэше (урок 8) его значения разложены по `env.company.id`.
- Ключ — **только текущая компания** (`company_ids[0]`), а не весь список. `with_company(B)` для такого поля = другой ключ кэша и другое значение.
- `cache_key` вызывает `self.company` — тот самый `cached_property` с проверкой из раздела 3. Мой вывод из кода (не проверял в рантайме): чтение `company_dependent`-поля не под `su` с «плохим» `allowed_company_ids` должно падать с тем же `AccessError` уже на этапе вычисления ключа кэша.
- Своё вычисляемое поле, которое зависит от компании, объявляйте с `@api.depends_context('company')`, а не `'allowed_company_ids'`. Так ключ совпадёт с тем, что реально влияет на результат.

## 6. Record rules: `company_ids` и `company_id`

`odoo/addons/base/models/ir_rule.py`, `_eval_context` (\~37–51):

```python
@api.model
def _eval_context(self):
    """Returns a dictionary to use as evaluation context for
       ir.rule domains.
       Note: company_ids contains the ids of the activated companies
       by the user with the switch company menu. These companies are
       filtered and trusted.
    """
    # use an empty context for 'user' to make the domain evaluation
    # independent from the context
    return {
        'user': self.env.user.with_context({}),
        'company_ids': self.env.companies.ids,
        'company_id': self.env.company.id,
    }
```

И ключ кэша правил (\~76–78):

```python
def _compute_domain_keys(self):
    """ Return the list of context keys to use for caching ``_compute_domain``. """
    return ['allowed_company_ids']
```

- В `domain_force` доступны `company_ids` (= `env.companies.ids`) и `company_id` (= `env.company.id`). «filtered and trusted» — потому что прошли проверку из раздела 3.
- Типичные правила в 19.0: `addons/sale/security/ir_rules.xml` — `[('company_id', 'in', company_ids)]`. `base_security.xml` для `res.partner.bank` — `['|', ('company_id', 'parent_of', company_ids), ('company_id', '=', False)]`. Второй вариант пускает записи родительских компаний и общие записи.
- Кэш `_compute_domain` строится по `allowed_company_ids`, превращённому в `tuple` (`_compute_domain_context_values`, \~174–183). Комментарий говорит, что `frozenset` здесь был бы точнее, но выбрали tuple: `[1, 2]` и `[2, 1]` — две разные записи кэша. Отчасти поэтому клиент сортирует хвост списка (раздел 2).
- Без контекста (cron, `type='http'`) `company_ids` = все компании пользователя. Правило «только выбранные компании» превращается в «все мои компании». Обычно это безопасно (доступ к ним у пользователя есть), но для отчётов и экспорта это часто баг.

## 7. `check_company=True` на поле: только домен для клиента

`odoo/orm/fields_relational.py`, атрибут `_Relational.check_company` (\~40) и докстринг `Many2one` (\~236–242):

```python
check_company: bool = False
```

```text
:param bool check_company: Mark the field to be verified in
    :meth:`~odoo.models.Model._check_company`. Has a different behaviour
    depending on whether the field is company_dependent or not.
    Constrains non-company-dependent fields to target records whose
    company_id(s) are compatible with the record's company_id(s).
    Constrains company_dependent fields to target records whose
    company_id(s) are compatible with the currently active company.
```

Сам атрибут делает ровно две вещи: (а) отмечает поле для `_check_company` (раздел 9) и (б) добавляет домен в описание поля для веб-клиента. Вот (б) — `_Relational._description_domain` (\~130–160):

```python
def _description_domain(self, env: Environment) -> str | list:
    domain = self._internal_description_domain_raw(env)
    if self.check_company:
        field_to_check = None
        if self.company_dependent:
            cids = '[allowed_company_ids[0]]'
        elif self.model_name == 'res.company':
            cids = '[id]'
        elif 'company_id' in env[self.model_name]:
            cids = '[company_id]'
            field_to_check = 'company_id'
        elif 'company_ids' in env[self.model_name]:
            cids = 'company_ids'
            field_to_check = 'company_ids'
        else:
            _logger.warning(...)
            return domain
        company_domain = env[self.comodel_name]._check_company_domain(companies=unquote(cids))
        if not field_to_check:
            return f"{company_domain} + {domain or []}"
        else:
            no_company_domain = env[self.comodel_name]._check_company_domain(companies='')
            return f"({field_to_check} and {company_domain} or {no_company_domain}) + ({domain or []})"
    return domain
```

- Результат — **строка-выражение**. Её вычисляет клиент на значениях формы: `company_id`, `id`, `allowed_company_ids` из контекста.
- `unquote(cids)` попадает в `_check_company_domain` и через ветку `isinstance(companies, unquote)` превращается в текст вида `company_id in [company_id] + [False]` (раздел 8).
- `company_dependent` → сравнение с **текущей** компанией (`allowed_company_ids[0]`), а не с компанией записи.
- Если у документа компания не задана, клиент берёт `no_company_domain` (`_check_company_domain('')` → `('company_id', '=', False)`): можно выбирать только общие записи.
- Это **только UI**. По RPC можно записать любой id, и защищает от этого только `_check_company` — если он вызывается.

## 8. `_check_company_domain`: что значит «совместимо»

`odoo/orm/models.py`, базовая реализация (\~4003–4013):

```python
def _check_company_domain(self, companies) -> Domain:
    """Domain to be used for company consistency between records regarding this model.

    :param companies: the allowed companies for the related record
    :type companies: BaseModel or list or tuple or int or unquote
    """
    if not companies:
        return Domain('company_id', '=', False)
    if isinstance(companies, unquote):
        return Domain('company_id', 'in', unquote(f'{companies} + [False]'))
    return Domain('company_id', 'in', to_record_ids(companies) + [False])
```

- Метод вызывается на **comodel** (целевой модели): «какие записи этой модели можно связать с документом таких-то компаний».
- По умолчанию запись совместима, если у неё та же компания **или нет компании** (`+ [False]`).
- Одна функция обслуживает и сервер (recordset/ids → настоящий `Domain`), и клиент (`unquote` → строка для `_description_domain`).

Переопределения в 19.0:

```python
# odoo/addons/base/models/res_users.py (~169–173)
def _check_company_domain(self, companies):
    if not companies:
        return Domain.TRUE
    company_ids = companies if isinstance(companies, str) else models.to_record_ids(companies)
    return Domain('company_ids', 'in', company_ids)
```

- У пользователей смотрят на `company_ids` (все разрешённые компании), а не на `company_id`. Так пользователя с основной компанией A и доступом к B можно назначить на документ компании B. Это и написано в докстринге `_check_company`.

Вспомогательные функции для иерархии компаний — `odoo/orm/models.py` (\~169–203):

```python
def check_company_domain_parent_of(self, companies):
    """ A `_check_company_domain` function that lets a record be used if either:
        - record.company_id = False (which implies that it is shared between all companies), or
        - record.company_id is a parent of any of the given companies.
    """
    if isinstance(companies, str):
        return ['|', ('company_id', '=', False), ('company_id', 'parent_of', companies)]

    companies = to_record_ids(companies)
    if not companies:
        return [('company_id', '=', False)]

    return [('company_id', 'in', [
        int(parent)
        for rec in self.env['res.company'].sudo().browse(companies)
        for parent in rec.parent_path.split('/')[:-1]
    ] + [False])]
```

- Модель подключает её присваиванием атрибута класса: `_check_company_domain = models.check_company_domain_parent_of`. Так сделано в `product.template` (`addons/product/models/product_template.py`, \~25) и `account.journal` (`addons/account/models/account_journal.py`, \~20). В `account.account` (\~25) используется вариант `check_companies_domain_parent_of` по полю `company_ids`.
- `parent_path` вида `1/5/7/` → `split('/')[:-1]` = `['1','5','7']`: сама компания и все её предки. Запись родительской компании годится для дочерней, но не наоборот.
- `sudo()` при чтении `parent_path`: у пользователя может не быть доступа к предкам (это видно и в `session_info`: `disallowed_ancestor_companies`).

## 9. `_check_company`: серверная проверка

`odoo/orm/models.py`, `BaseModel._check_company` (\~4015–4103), по частям.

**Какие поля проверять:**

```python
if fnames is None or {'company_id', 'company_ids'} & set(fnames):
    fnames = self._fields

regular_fields = []
property_fields = []
for name in fnames:
    field = self._fields[name]
    if field.relational and field.check_company:
        if not field.company_dependent:
            regular_fields.append(name)
        else:
            property_fields.append(name)
```

- Изменили `company_id`/`company_ids` → проверяются **все** поля с `check_company`. Иначе — только переданные.
- Два класса полей: обычные (сравнение с компанией документа) и `company_dependent` (сравнение с `env.company`).

**Обычные поля:**

```python
for record in self:
    if regular_fields:
        if self._name == 'res.company':
            companies = record
        elif 'company_id' in self:
            companies = record.company_id
        elif 'company_ids' in self:
            companies = record.company_ids
        else:
            _logger.warning(...)   # "Skipping a company check for model ..."
            continue
        for name in regular_fields:
            corecords = record.sudo()[name]
            if corecords:
                domain = corecords._check_company_domain(companies)
                if domain and corecords != corecords.with_context(active_test=False).filtered_domain(domain):
                    inconsistencies.append((record, name, corecords))
```

- Значения читаются через `sudo()`: проверка согласованности не должна падать из-за ACL или record rules на связанных записях.
- Проверка идёт **в Python** через `filtered_domain` (без SQL) и с `active_test=False`: архивные записи тоже проверяются, а не теряются.
- Пустое значение не проверяется (`if corecords`).
- Нет `company_id`/`company_ids` на модели — только warning в лог, проверка пропускается.

**`company_dependent`-поля** — относительно текущей компании:

```python
company = self.env.company
for name in property_fields:
    corecords = record.sudo()[name]
    if corecords:
        domain = corecords._check_company_domain(company)
        ...
```

**Результат** — `UserError` (не `AccessError` и не `ValidationError`) с первыми пятью несоответствиями и строкой «To avoid a mess, no company crossover is allowed!».

## 10. Кто вызывает `_check_company`: `_check_company_auto`

Флаг модели — `odoo/orm/models.py` (\~451–455):

```python
_check_company_auto: bool = False
"""On write and create, call ``_check_company`` to ensure companies
consistency on the relational fields having ``check_company=True``
as attribute.
"""
```

Вызовы — в самом конце `write` (\~4522) и `create` (\~4749):

```python
# BaseModel.write
if self._check_company_auto:
    self._check_company(list(vals))
return True

# BaseModel.create
if self._check_company_auto:
    records._check_company()
```

- По умолчанию **выключено**. `check_company=True` без `_check_company_auto = True` (или без ручного вызова `_check_company`) на сервере ничего не проверяет.
- В `write` проверяются только поля из `vals`, в `create` — все поля с `check_company`.
- Вызов идёт **после** записи и inverse. Ошибка откатывает транзакцию (или savepoint), а не предотвращает SQL.
- Мой вывод из кода: проверяется только запись, которую меняют. Если перенести партнёра в другую компанию, заказы, которые на него ссылаются, никто не перепроверит: `_check_company` вызывается на `res.partner`, а не на `sale.order`.
- Пример из 19.0: `sale.order` (`addons/sale/models/sale_order.py`, \~39) объявляет `_check_company_auto = True`, `company_id` с `default=lambda self: self.env.company` (\~61–64) и `check_company=True` на `partner_id`, `journal_id`, `partner_invoice_id`, `fiscal_position_id` и других полях.

## 11. Краткое резюме механики

::: note
- `allowed_company_ids` — обычный ключ контекста. Веб-клиент собирает его из cookie `cids` (первая компания — текущая) и шлёт в каждом RPC. В ядре сервер cookie в контекст не превращает.
- `env.company` = `allowed_company_ids[0]` или `user.company_id`; `env.companies` = весь список или **все** активные компании пользователя. Оба — `cached_property`. Оба бросают `AccessError`, если в списке есть компания не из `_get_company_ids()`, но только вне `su`.
- `with_company(c)` переносит `c` в начало списка без проверки прав; пустой `c` ничего не меняет. `with_context` сохраняет `allowed_company_ids`; `force_company` в 19.0 не работает.
- `company_dependent`-поля получают `depends_context=('company',)`; ключ кэша — `env.company.id`.
- Record rules видят `company_ids`/`company_id` из `env.companies`/`env.company`; `_compute_domain` кэшируется по tuple `allowed_company_ids`.
- `check_company=True` = домен для клиента (`_description_domain`) + отметка для `_check_company`. Сам по себе на сервере ничего не запрещает.
- `_check_company_domain` на comodel определяет «совместимость»: по умолчанию та же компания или пусто; `res.users` — по `company_ids`; `check_company_domain_parent_of` — с предками.
- `_check_company` читает связи под `sudo`, фильтрует в Python с `active_test=False` и бросает `UserError`. Автоматически вызывается в конце `create`/`write` только при `_check_company_auto = True`.
:::

## 12. Практика на локальном Odoo 19

Нужна база с demo-данными и модулем `sale`. Работайте в `odoo-bin shell -d <db>`, в конце сделайте `env.cr.rollback()`.

1. **Подготовка.** Создайте компанию `B = env['res.company'].create({'name': 'B test'})`. Пусть `A = env.ref('base.main_company')`, `demo = env.ref('base.user_demo')`. Убедитесь, что у demo в `company_ids` только A.
2. **`env.company` / `env.companies`.** Для `E = env(user=demo.id)` выведите `E.company`, `E.companies`, затем то же для `E(context={'allowed_company_ids': [A.id, B.id]})`. Где и какое исключение? Повторите с `su=True`. Добавьте demo в компанию B через `demo.write({'company_ids': [(4, B.id)]})` и проверьте на **том же** объекте `E` снова. Сработал ли сброс из раздела 3?
3. **`with_company`.** Без ключа в контексте сравните `env['res.partner'].with_company(B).env.companies` и `env.companies`. Сходится ли это с формулой из докстринга `self.env.companies | company`? Затем проверьте, что `with_context({})` не сбросил `allowed_company_ids`.
4. **`_check_company` в деле.** Создайте партнёра `p = env['res.partner'].create({'name': 'P-B', 'company_id': B.id})` и заказ `so` в компании A. Выполните `so.write({'partner_id': p.id})`, прочитайте текст `UserError`. Затем временно (в shell) поставьте `type(env['sale.order'])._check_company_auto = False`, повторите и верните флаг. Добавьте сюда сценарий из раздела 10: заказ с общим партнёром (`company_id=False`), затем `partner.write({'company_id': B.id})` — упадёт ли что-нибудь?
5. **Домен для клиента.** Выведите `env['sale.order']._fields['partner_id']._description_domain(env)` и `..._fields['journal_id']._description_domain(env)`. Найдите в строках вклад `_check_company_domain` от `res.partner` (базовая реализация?) и от `account.journal` (`parent_of`).

## 13. Вопросы экспертного уровня

1. Cron работает от имени пользователя с компаниями A и B и создаёт `sale.order` без `allowed_company_ids` в контексте. Какая компания попадёт в `company_id` (`default=lambda self: self.env.company`)? Какие заказы найдёт его `search` при правиле `[('company_id', 'in', company_ids)]`? Как правильно написать цикл «для каждой компании»? Почему `with_company(c)` внутри цикла может не сузить `env.companies` так, как вы ожидаете (раздел 4)?
2. Вы вызываете `record.sudo().with_company(B)`, где B недоступна текущему пользователю, и дальше передаёте recordset в код, который делает `.sudo(False)` (урок 21). В какой момент и в каком методе появится `AccessError`? Почему в sudo-ветке его не было? Какие данные успели посчитаться под «чужой» компанией?
3. Поле `x_account_id = fields.Many2one('account.account', company_dependent=True, check_company=True)` на `res.partner`. Пользователь в контексте `[A, B]` (текущая A) записывает счёт компании B. Пройдите по коду `write` → `_check_company`: какой список полей (`regular`/`property`), с какой компанией сравнение, какая функция `_check_company_domain` у `account.account`? Что изменится, если писать после `with_company(B)`?
4. Почему `_check_company` читает значения через `record.sudo()[name]` и фильтрует через `filtered_domain`, а не через `search`? Назовите минимум два сценария, где `search` без `sudo` и без `active_test=False` дал бы ложное «всё согласовано» или ложную ошибку.
5. Клиентский домен из `_description_domain` и серверная проверка `_check_company` строятся из одного `_check_company_domain`, но могут разойтись. Приведите пример модели или переопределения, где поле выглядит отфильтрованным в UI, но по RPC можно записать «чужую» запись, и где наоборот — сервер отклонит значение, которое UI предложил. Как бы вы это поймали тестом?
