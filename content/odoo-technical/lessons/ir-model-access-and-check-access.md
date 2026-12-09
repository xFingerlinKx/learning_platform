---
title: ir.model.access и check_access
slug: ir-model-access-and-check-access
direction: odoo-technical
module: security
order: 10
level: advanced
kind: lesson
est_minutes: 25
summary: 'Первый слой безопасности: ACL ir.model.access, алгоритм check(), check_access, has_access и _check_access, и кто вызывает их в CRUD.'
outcomes:
- Какие данные лежат в ir.model.access и как check() решает, есть ли право на модель
- Чем отличаются check_access, has_access и _check_access
- Где check_access вызывается в операциях CRUD
prerequisites: []
tags:
- security
- acl
- ir-model-access
- check-access
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
- title: odoo/addons/base/models/ir_model.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_model.py
- title: odoo/orm/environments.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/environments.py
- title: odoo/tools/cache.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/cache.py
- title: odoo/orm/registry.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py
- title: odoo/addons/base/models/res_users.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/res_users.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Первый урок модуля 4 «Безопасность». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/orm/models.py`, `odoo/addons/base/models/ir_model.py`, `odoo/orm/environments.py`, `odoo/tools/cache.py`, `odoo/orm/registry.py`, `odoo/addons/base/models/res_users.py`. Номера строк — по состоянию ветки на момент подготовки урока (HEAD `3d447256`). Сегодняшний коммит ветки — несвязанный фикс в `hr_attendance`.
:::

## 1. Тема и зачем она нужна

В [Урок 18: onchange в 19, @api.constrains и SQL-ограничения](/directions/odoo-technical/lessons/onchange-constrains-sql-constraints/) мы закрыли модуль 3. Сегодня — первый слой безопасности Odoo: **права на модель** (`ir.model.access`) и единая точка проверки в 19 — `check_access`.

Два механизма, которые часто путают:

- **ACL (`ir.model.access`)** — можно ли *вообще* выполнять `read` / `write` / `create` / `unlink` на этой модели. Нет подходящей строки с нужным `perm_*` — операция запрещена сразу на все записи.
- **Record rules (`ir.rule`)** — *какие именно* записи видны или доступны. Их домен тоже вызывается из `_check_access`, но подробно это следующий урок модуля.

С 18.0 методы `check_access_rights` и `check_access_rule` помечены `@api.deprecated`: в 19 нужно писать `check_access`, `has_access` и `_filtered_access`. Старые имена ещё работают, но ведут себя **не один в один** — это важно при миграции кода.

В реальном проекте типичные поломки выглядят так: «у пользователя Access Error уже на пустом списке» (нет ACL на `read`); «запись создалась, а потом сразу AccessError» (право `create` на модель было, а record rule новую запись не пропускает); «я вызвал `check_access_rights` на recordset и решил, что правил тоже хватает» (этот метод всегда проверяет только модель, через `browse()`).

## 2. Что лежит в `ir.model.access`

Класс `IrModelAccess` в `odoo/addons/base/models/ir_model.py` (\~2095–2108):

```python
class IrModelAccess(models.Model):
    _name = 'ir.model.access'
    _description = 'Model Access'
    _order = 'model_id,group_id,name,id'
    _allow_sudo_commands = False

    name = fields.Char(required=True, index=True)
    active = fields.Boolean(default=True, ...)
    model_id = fields.Many2one('ir.model', required=True, index=True, ondelete='cascade')
    group_id = fields.Many2one('res.groups', ondelete='restrict', index=True)
    perm_read = fields.Boolean(string='Read Access')
    perm_write = fields.Boolean(string='Write Access')
    perm_create = fields.Boolean(string='Create Access')
    perm_unlink = fields.Boolean(string='Delete Access')
```

Несколько деталей, которые видны уже из полей:

- `group_id` необязателен. `NULL` означает «глобальный» доступ для всех. В `create`, если группа пустая, а хоть один `perm_*` включён, пишется warning: *deprecated feature. Every access-granting rule should specify a group* (\~2224–2229).
- Права **складываются по ИЛИ**: достаточно одной подходящей активной строки (группа пользователя, implied-группа или глобальная).
- `_allow_sudo_commands = False` защищает саму таблицу ACL от `Command` через `sudo`. Для сегодняшней темы достаточно помнить, что это чувствительные данные.
- В модуле ACL обычно описывают файлом `security/ir.model.access.csv`.

## 3. Как `check()` решает, есть ли право на модель

Точка входа — `IrModelAccess.check` (\~2177–2191):

```python
@api.model
def check(self, model, mode='read', raise_exception=True):
    if self.env.su:
        # User root have all accesses
        return True

    assert isinstance(model, str), 'Not a model name: %s' % (model,)
    if model not in self.env:
        _logger.error('Missing model %s', model)

    has_access = model in self._get_allowed_models(mode)
    if not has_access and raise_exception:
        raise self._make_access_error(model, mode) from None
    return has_access
```

`env.su` — это суперпользователь или `sudo()`. В [Урок 7: Environment и Transaction — sudo, with\_user, with\_context и общий кэш транзакции](/directions/odoo-technical/lessons/environment-and-transaction/) мы уже видели, как устроен Environment: в `odoo/orm/environments.py` при `uid == SUPERUSER_ID` флаг `su` принудительно ставится в `True` (\~66–67), а `sudo()` возвращает `self(su=True)` (\~213). Сегодня важный вывод: **`su` обходит ACL целиком**, ещё до SQL.

Дальше решение сводится к попаданию имени модели в закэшированное множество `_get_allowed_models` (\~2156–2175):

```python
@tools.ormcache('self.env.uid', 'mode')
def _get_allowed_models(self, mode='read'):
    assert mode in ('read', 'write', 'create', 'unlink'), 'Invalid access mode'

    group_ids = self.env.user._get_group_ids()
    self.flush_model()
    rows = self.env.execute_query(SQL("""
        SELECT m.model
          FROM ir_model_access a
          JOIN ir_model m ON (m.id = a.model_id)
         WHERE a.perm_%s
           AND a.active
           AND (
                a.group_id IS NULL OR
                a.group_id IN %s
            )
        GROUP BY m.model
    """, SQL(mode), tuple(group_ids) or (None,)))

    return frozenset(v[0] for v in rows)
```

Разбор по строкам:

- Кэш — `@tools.ormcache('self.env.uid', 'mode')`. В `odoo/tools/cache.py` у декоратора параметр `cache` по умолчанию равен `'default'` (\~83–86), плюс в ключ всегда входят `self._name` и сам метод.
- Группы берутся через `self.env.user._get_group_ids()` (`res_users.py`, \~1098–1104). Это `all_group_ids`: явные `group_ids` **и implied**.
- `flush_model()` сбрасывает в БД незакоммиченные изменения `ir.model.access` в этой же транзакции, иначе SQL их не увидит.
- `SQL(mode)` подставляет уже проверенное имя колонки (`perm_read` и т.д.), не пользовательскую строку.
- Условие `group_id IS NULL OR group_id IN (...)` как раз даёт ИЛИ и оставляет лазейку глобальных ACL. Если у пользователя групп нет, подставляют `(None,)`: `IN (NULL)` ничего не даст, останется только глобальная строка.
- Результат — `frozenset` имён моделей, не id.

Если права нет, `_make_access_error` (\~2193–2210) собирает `AccessError`: заголовок по операции (`ACCESS_ERROR_HEADER`), затем список групп, у которых это право есть (`group_names_with_access`), либо «No group currently allows this operation», и просьба обратиться к администратору. Список групп строится через `JOIN res_groups` — глобальные строки с пустым `group_id` в него не попадут; на практике в этот текст вы заходите, когда доступа уже нет, так что пользователь увидит либо чужие группы, либо «ни у кого нет».

Рядом есть `_get_access_groups` (\~2133–2149) с `cache='stable'`: он строит выражение над группами (в том числе `universe`, если есть глобальный доступ). Метод `check()` его **не** вызывает; для решения «можно / нельзя» используется именно `_get_allowed_models`.

### Кэш и когда он сбрасывается

`ormcache` кладёт значение в `registry._Registry__caches[cache_name]`. При изменении ACL методы `create` / `write` / `unlink` модели `ir.model.access` зовут `call_cache_clearing_methods` (\~2212–2238):

```python
def call_cache_clearing_methods(self):
    self.env.invalidate_all()
    self.env.registry.clear_cache('stable')  # mainly _get_allowed_models
```

Комментарий кажется странным: `_get_allowed_models` живёт в кэше `default`, а чистят `stable`. Путаницы нет, если открыть карту в `odoo/orm/registry.py` (\~65–72):

```python
_CACHES_BY_KEY = {
    'default': ('default', 'templates.cached_values'),
    'assets': ('assets', 'templates.cached_values'),
    'stable': ('stable', 'default', 'templates.cached_values'),
    ...
}
```

`clear_cache` (\~1021–1029) для каждого имени чистит **все контейнеры из этой карты**. Ключ `'stable'` заодно опустошает `default`, поэтому `_get_allowed_models` действительно сбрасывается. `invalidate_all()` рядом сбрасывает уже кэш *записей* ORM, не `ormcache`.

Тот же `call_cache_clearing_methods` вызывается из `res.users.write`, если в `vals` есть `group_ids` (\~634–636): uid тот же, набор групп другой — без сброса кэш по `(uid, mode)` соврал бы.

Прямой `UPDATE ir_model_access` в SQL, минуя ORM, кэш не сбросит: `check()` может продолжать отдавать старый ответ, пока процесс не получит сигнал инвалидации или его не перезапустят.

## 4. `check_access`, `has_access` и `_check_access`

В `odoo/orm/models.py` (\~4105–4164) четыре метода и одна реализация. `check_access` помечен `@api.private` — через RPC его не вызвать; для ответа «можно / нельзя» без исключения публичен `has_access`.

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

Снова короткий путь по `env.su`: при суперпользователе `_check_access` даже не вызывают. Иначе `_check_access` возвращает `None` (всё можно) либо пару (запрещённые записи, фабрика исключения). Документация `check_access` прямо показывает приём «минимального права на модель»: `records.browse().check_access(operation)`.

Само `_check_access` (\~4141–4164):

```python
def _check_access(self, operation: str) -> tuple[Self, Callable] | None:
    Access = self.env['ir.model.access']
    if not Access.check(self._name, operation, raise_exception=False):
        return self, functools.partial(Access._make_access_error, self._name, operation)

    # we only check access rules on real records, which should not be mixed
    # with new records
    if any(self._ids):
        Rule = self.env['ir.rule']
        domain = Rule._compute_domain(self._name, operation)
        if domain and (forbidden := self - self.sudo().with_context(active_test=False).filtered_domain(domain)):
            return forbidden, functools.partial(Rule._make_access_error, operation, forbidden)

    return None
```

Два этажа:

1. **ACL на имя модели.** Если права нет, запрещены *все* `self`. Пустой recordset тоже падает: это как раз «минимальное право на модель», о котором говорит docstring.
2. **Record rules** — только если среди `_ids` есть настоящий id (`any(self._ids)` истинно). Пустой набор и NewId сюда не заходят. Домен применяют через `sudo().with_context(active_test=False)`, чтобы сама проверка правил не упёрлась в ACL или в `active`. Подробно домен правил — следующий урок; сегодня достаточно видеть, что `check_access` на реальных id проверяет **оба** слоя.

### Устаревшие обёртки (\~4166–4198)

- `check_access_rights(operation, raise_exception=True)` — всегда делает `self.browse().check_access` или `has_access`. Даже если вызвать его на заполненном recordset, **record rules не проверяются**.
- `check_access_rule(operation)` — теперь просто `self.check_access(operation)`, то есть уже *и* ACL, *и* правила.
- `_filter_access_rules` / `_filter_access_rules_python` перенаправляют в `_filtered_access`.

При миграции с 16/17 это легко промахнуться: «rights» больше не единственный способ проверить ACL, а «rule» больше не означает «только правила».

## 5. Кто вызывает `check_access` в CRUD

| Место | Вызов | Что реально проверяется |
| --- | --- | --- |
| `create`, начало (\~4645–4646) | `self = self.browse(); self.check_access('create')` | только ACL: записей ещё нет |
| `create`, конец (\~4957) | `records.check_access('create')` уже после INSERT | ACL + record rules на новые id |
| `write` (\~4384) | `self.check_access('write')`, затем `_check_field_access` по полям из `vals` | ACL + rules; поля с `groups=` — отдельная тема модуля |
| `unlink` (\~4209) | `self.check_access('unlink')` | ACL + rules |
| `_search` (\~5370–5372) | `self.browse().check_access('read')`, затем домен `ir.rule` в SQL | ACL на модель; правила — фильтром запроса, не штучной проверкой каждой записи |
| `_read_group` (\~1908) | `self.browse().check_access('read')`, затем `_search` | сначала только ACL |
| `fetch` (\~3800–3812) | либо `_search([('id', 'in', self.ids)])`, либо прямой `self.check_access('read')` | и ACL, и правила |

Фрагмент `_search` (\~5370–5400):

```python
check_access = not (self.env.su or bypass_access)
if check_access:
    self.browse().check_access('read')

# ... собирается query по домену ...

if check_access:
    self_sudo = self.sudo().with_context(active_test=False)
    sec_domain = self.env['ir.rule']._compute_domain(self._name, 'read')
    ...
```

`env.su` и флаг `bypass_access` отключают оба слоя. Пустой `browse().check_access('read')` здесь сознательный: если у пользователя нет ACL на чтение модели, `search` должен поднять `AccessError`, а не вернуть «просто пустой список». Правила уже потом сужают SQL.

Два вызова в `create` — не дубль. Первый отсекает тех, кому нельзя создавать модель, ещё до INSERT. Второй проверяет, что *получившаяся* запись проходит record rules (компания, «только свои документы» и т.п.). Если второй упадёт, исключение, как правило, откатит и только что сделанный INSERT.

## 6. Коротко: механика

- ACL — право на модель и операцию; record rules — на конкретные id. В 19 оба входа сходятся в `check_access`.
- `env.su` обходит ACL в `IrModelAccess.check` и вообще не вызывает `_check_access` из `check_access` / `has_access`.
- Пустой recordset (`browse()`) проверяет только ACL; `any(self._ids)` включает правила.
- Права групп объединяются по ИЛИ; implied-группы входят через `_get_group_ids`.
- `_get_allowed_models` кэшируется по `uid` и `mode` в контейнере `default`. Сброс идёт через `clear_cache('stable')`, который по `_CACHES_BY_KEY` заодно чистит `default`. То же происходит при смене `group_ids` у пользователя.
- `check_access_rights` по-прежнему смотрит только на модель. Не используйте его как замену `check_access` на записях.

## 7. Практическое задание (локальный Odoo 19, `odoo-bin shell`)

Работайте на копии базы, не на проде. Менять ACL в UI не обязательно: достаточно чтения и `with_user`. В конце сделайте `env.cr.rollback()`, если что-то всё-таки писали.

1. **Посмотрите ACL модели глазами SQL-запроса из исходника.** Например, для `res.partner`:

```python
Access = env['ir.model.access']
rows = Access.sudo().search([('model_id.model', '=', 'res.partner')])
for a in rows:
    print(a.active, a.group_id.display_name or 'GLOBAL',
          a.perm_read, a.perm_write, a.perm_create, a.perm_unlink, a.name)
```

Сопоставьте набор строк с условием в `_get_allowed_models`: какие из них сработают для вашего `env.user._get_group_ids()`?

2. **Пустой recordset vs записи.** Под обычным внутренним пользователем (не `sudo`, а `with_user`):

```python
uenv = env(user=UID)  # пользователь без админских прав
Partner = uenv['res.partner']
print('model write', Partner.browse().has_access('write'))
print('model unlink', Partner.browse().has_access('unlink'))
recs = Partner.search([], limit=5)
print('recs write', recs.has_access('write'))
print('deprecated rights write', Partner.check_access_rights('write', raise_exception=False))
```

Сравните `check_access_rights` и `has_access` на `recs`. Если значения разойдутся — объясните это кодом `browse()` в deprecated-обёртке. Если `search` сразу даёт `AccessError`, это как раз пустой `browse().check_access('read')` внутри `_search`: у пользователя нет ACL на чтение.

3. **Текст `AccessError`.** Вызовите `Partner.browse().check_access('unlink')` пользователем без `perm_unlink`. Прочитайте сообщение: какие группы в нём перечислены? Найдите, где этот список собирает `_make_access_error` → `group_names_with_access`.
4. **Два вызова в `create`.** Откройте `create` в `odoo/orm/models.py` около строк 4645 и 4957. Устно (или комментарием в конспекте) объясните, какой из вызовов может поднять ошибку *после* INSERT и какой слой безопасности за это отвечает. Сами записи в этой базе лучше не оставлять — после эксперимента `rollback`.

## 8. Вопросы уровня эксперта

1. `create` вызывает `check_access('create')` дважды: на пустом `browse()` в начале и на уже созданных `records` в конце. Что проверяет каждый вызов? Приведите ситуацию, в которой первый проходит, а второй поднимает `AccessError`. Что произойдёт с INSERT, если второе исключение не перехватят?
2. В чём разница между `records.browse().check_access('write')` и `records.check_access('write')`? Почему `_search` сознательно зовёт именно пустой `browse().check_access('read')`, а правила применяет отдельно доменом?
3. У модели две активные строки ACL: группа A с `perm_read` и группа B с `perm_write`. Пользователь входит только в A, но у A implied-группа — B. Есть ли у него `write`? Опишите путь через `_get_group_ids` и SQL в `_get_allowed_models`. Что изменится, если implied не будет, а обе строки повесят на одну группу A (`perm_read` на одной, `perm_write` на другой)?
4. На заполненном recordset вызывают deprecated `check_access_rights('write', raise_exception=False)` и рядом `has_access('write')`. Могут ли ответы различаться? Что произойдёт, если вместо `check_access_rights` вызвать deprecated `check_access_rule('write')`?
5. Процесс уже вызвал `IrModelAccess.check('res.partner', 'read')`, множество моделей попало в `ormcache`. В другой сессии (другой воркер) через ORM добавляют строку ACL и коммитят. Почему `clear_cache('stable')` сбрасывает кэш, который объявлен как `default`? А если строку добавить прямым SQL, минуя `IrModelAccess.write/create`, что увидит первый процесс при следующем `check()` и чего для сброса не хватит?
