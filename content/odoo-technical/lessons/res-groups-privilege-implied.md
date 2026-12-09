---
title: res.groups и res.groups.privilege — implied_ids, all_group_ids и has_group
slug: res-groups-privilege-implied
direction: odoo-technical
module: security
order: 60
level: advanced
kind: lesson
est_minutes: 25
summary: 'Как в Odoo 19 устроены группы: res.groups.privilege, implied_ids как множества, group_ids и all_group_ids пользователя, has_group и кэши групп.'
outcomes:
- Модель res.groups.privilege и её роль в интерфейсе
- Как implied_ids превращают группы в множества и чем group_ids отличается от all_group_ids
- Как работают has_group, _has_group и _get_group_ids
- Как группы связаны с ACL и record rules и когда сбрасываются кэши
prerequisites: []
tags:
- security
- groups
- res-groups
- implied-ids
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/addons/base/models/res_groups.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/res_groups.py
- title: odoo/addons/base/models/res_groups_privilege.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/res_groups_privilege.py
- title: odoo/addons/base/models/res_users.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/res_users.py
- title: odoo/addons/base/models/ir_model.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_model.py
- title: odoo/addons/base/models/ir_rule.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_rule.py
- title: odoo/addons/base/models/ir_module.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_module.py
- title: odoo/tools/set_expression.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/set_expression.py
- title: odoo/orm/registry.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py
- title: odoo/addons/base/security/base_groups.xml
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/security/base_groups.xml
- title: addons/sales_team/security/sales_team_security.xml
  url: https://github.com/odoo/odoo/blob/19.0/addons/sales_team/security/sales_team_security.xml
status: published
updated: 2026-12-09
lang: ru
---

::: note
Шестой урок модуля 4 «Безопасность». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/addons/base/models/res_groups.py`, `odoo/addons/base/models/res_groups_privilege.py`, `odoo/addons/base/models/res_users.py`, `odoo/addons/base/models/ir_model.py`, `odoo/addons/base/models/ir_rule.py`, `odoo/addons/base/models/ir_module.py`, `odoo/tools/set_expression.py`, `odoo/orm/registry.py`, `odoo/addons/base/security/base_groups.xml`, `addons/sales_team/security/sales_team_security.xml`. Для сравнения со старой схемой — `odoo/addons/base/models/res_users.py` из ветки `18.0`. Номера строк даны по состоянию ветки на момент подготовки урока (HEAD `439a87cc`), поэтому они приблизительные (`~`).
:::

::: tip
В уроках 19–22 группы были «чёрным ящиком»: `_get_allowed_models` брал `user._get_group_ids()`, record rules сравнивали `rule.groups` с `user.all_group_ids`, а `groups=` на полях вызывал `has_groups`. Сегодня открываем этот ящик: откуда берётся множество групп пользователя и что в 19.0 изменилось по сравнению с 18.0.
:::

## 1. Тема и зачем она нужна

Группа в Odoo — это узел, к которому привязаны ACL (`ir.model.access.group_id`), record rules (`ir.rule.groups`), меню, view и `groups=` на полях и элементах XML. Вопрос «есть ли у пользователя право» всегда сводится к вопросу «входит ли группа X в множество групп пользователя». В 19.0 это множество устроено иначе, чем раньше:

- `res.users.group_ids` (раньше `groups_id`) хранит **только явно назначенные** группы. Подразумеваемые группы туда больше не дописываются.
- `res.users.all_group_ids` — вычисляемое поле: явные группы плюс их транзитивное замыкание по `implied_ids`.
- `res.groups.all_implied_ids` (раньше `trans_implied_ids`) вычисляется не обходом рекордсетов, а через `SetDefinitions` — кэшируемую «алгебру множеств» групп.
- Вместо `res.groups.category_id` (ссылка на `ir.module.category`) появилась отдельная модель `res.groups.privilege`. Группа ссылается на привилегию, а привилегия — на категорию.

Где это всплывает в реальных проектах:

- Миграция кастома с 17/18 на 19: `groups_id`, `users`, `category_id`, `trans_implied_ids` в коде и XML больше не существуют под этими именами.
- Сырые SQL-запросы по `res_groups_users_rel` («все пользователи группы X»). В 18.0 они видели и подразумеваемых пользователей, а в 19.0 видят только явных — тихая ошибка без исключения.
- `user.has_group('my_module.group_typo')` с опечаткой в XML id молча возвращает `False` (разберём ниже).
- «Почему у пользователя есть доступ, хотя группы в форме не видно?» — доступ пришёл через `implied_ids`.
- Нельзя убрать группу у пользователя через `all_user_ids`, потому что она подразумевается другой группой.

## 2. Модель `res.groups.privilege`

Вся модель — `odoo/addons/base/models/res_groups_privilege.py` (14 строк):

```python
class ResGroupsPrivilege(models.Model):
    _name = 'res.groups.privilege'
    _description = "Privileges"
    _order = 'sequence, name, id'

    name = fields.Char(string='Name', required=True, translate=True)
    description = fields.Text(string='Description')
    placeholder = fields.Char(string='Placeholder', default="No", help="Text that is displayed as placeholder in the selection field of the user form.")
    sequence = fields.Integer(string='Sequence', default=100)
    category_id = fields.Many2one('ir.module.category', string='Category', index=True)
    group_ids = fields.One2many('res.groups', 'privilege_id', string='Groups')
```

- Привилегия — это **строка выбора** в форме пользователя, например «Sales: User: Own Documents Only / User: All Documents / Administrator». `placeholder` — текст пустого значения (по умолчанию «No»).
- `category_id` поднимает привилегию на уровень приложения (`ir.module.category`). Обратная связь — `ir.module.category.privilege_ids` (`ir_module.py`, \~87).
- На права доступа привилегия **не влияет**: в ACL, record rules и `has_group` она не участвует. Это слой группировки для UI и для имён групп.

На стороне группы (`res_groups.py`, \~36–40):

```python
privilege_id = fields.Many2one('res.groups.privilege', string='Privilege', index=True)
view_group_hierarchy = fields.Json(string='Technical field for default group setting', compute='_compute_view_group_hierarchy')

_name_uniq = models.Constraint("UNIQUE (privilege_id, name)",
    'The name of the group must be unique within a group privilege!')
```

- Уникальность имени — в пределах привилегии (раньше — в пределах категории).
- `full_name` = `"<privilege> / <name>"` (`_compute_full_name`, \~126). Привилегия читается через `sudo()`, а с `short_display_name` в контексте возвращается только имя. `_search_full_name` понимает строку вида `"Sales / Administrator"` и ищет по обеим частям.
- `group_names_with_access` в `ir_model.py` (\~2110–2131) формирует текст `AccessError` («allowed for the following groups») через `LEFT JOIN res_groups_privilege`. Поэтому в сообщении об ошибке видно «Sales/Administrator».

Реальный пример — `addons/sales_team/security/sales_team_security.xml`:

```xml
<record model="res.groups.privilege" id="res_groups_privilege_sales">
    <field name="name">Sales</field>
    <field name="sequence">1</field>
    <field name="category_id" ref="base.module_category_sales"/>
</record>

<record id="group_sale_salesman" model="res.groups">
    <field name="name">User: Own Documents Only</field>
    <field name="sequence">10</field>
    <field name="privilege_id" ref="res_groups_privilege_sales"/>
    <field name="implied_ids" eval="[(4, ref('base.group_user'))]"/>
</record>

<record id="group_sale_salesman_all_leads" model="res.groups">
    <field name="name">User: All Documents</field>
    <field name="sequence">20</field>
    <field name="privilege_id" ref="res_groups_privilege_sales"/>
    <field name="implied_ids" eval="[(4, ref('group_sale_salesman'))]"/>
</record>

<record id="group_sale_manager" model="res.groups">
    <field name="name">Administrator</field>
    <field name="sequence">30</field>
    <field name="privilege_id" ref="res_groups_privilege_sales"/>
    <field name="implied_ids" eval="[(4, ref('group_sale_salesman_all_leads')),
                 (4, ref('mail.group_mail_canned_response_admin'))]"/>
    <field name="user_ids" eval="[(4, ref('base.user_root')), (4, ref('base.user_admin'))]"/>
</record>
```

- Цепочка `manager → all_leads → salesman → base.group_user` — классическая «лестница». Каждая ступень подразумевает предыдущую.
- Порядок вариантов в селекторе формы считается в `_get_view_group_hierarchy` (\~354): группы привилегии сортируются по `len(g.all_implied_ids & privilege.group_ids)`, затем по `sequence` и `id`. То есть «чем больше групп своей привилегии подразумевает группа, тем она выше по уровню».

## 3. `implied_ids` и группы как множества

Поля иерархии (`res_groups.py`, \~69–80):

```python
implied_ids = fields.Many2many('res.groups', 'res_groups_implied_rel', 'gid', 'hid',
    string='Implied Groups', help='Users of this group are also implicitly part of those groups')
all_implied_ids = fields.Many2many('res.groups', string='Transitively Implied Groups', recursive=True,
    compute='_compute_all_implied_ids', compute_sudo=True, search='_search_all_implied_ids',
    help="The group itself with all its implied groups.")
implied_by_ids = fields.Many2many('res.groups', 'res_groups_implied_rel', 'hid', 'gid',
    string='Implying Groups', help="Users in those groups are implicitly part of this group.")
all_implied_by_ids = fields.Many2many('res.groups', string='Transitively Implying Groups', recursive=True,
    compute='_compute_all_implied_by_ids', compute_sudo=True, search='_search_all_implied_by_ids')
disjoint_ids = fields.Many2many('res.groups', string='Disjoint Groups', ...,
    compute='_compute_disjoint_ids')
```

- `implied_ids` и `implied_by_ids` — **одна и та же** таблица `res_groups_implied_rel`, прочитанная в двух направлениях (`gid→hid` и `hid→gid`). Поэтому в XML можно писать и «эта группа подразумевает X», и «эту группу подразумевает Y». В `base_groups.xml` так сделано для `group_no_one`: `implied_by_ids = [group_user, group_system]`.
- `all_implied_ids` **рефлексивно**: группа входит в собственное замыкание («The group itself with all its implied groups»).
- `recursive=True` — это знакомый по уроку 15 флаг для зависимостей вида `implied_ids.all_implied_ids`.
- `disjoint_ids` не хранится и не задаётся в XML. Он есть только у трёх «типов пользователя»: `base.group_user`, `base.group_portal`, `base.group_public` (`_get_user_type_groups`, \~285).

Докстринг класса (\~46–68) прямо говорит: группы надо понимать **как множества пользователей**. «Manager подразумевает User» значит «множество менеджеров ⊂ множества пользователей». Отсюда терминология `SetDefinitions`: подразумеваемая группа — это **надмножество** (superset).

### Как считается замыкание

```python
# res_groups.py, ~367–381
@api.model
@tools.ormcache(cache='groups')
def _get_group_definitions(self):
    """ Return the definition of all the groups as a :class:`~odoo.tools.SetDefinitions`. """
    groups = self.sudo().search([], order='id')
    id_to_refs = groups._get_external_ids()
    data = {
        group.id: {
            'refs': id_to_refs[group.id] or [str(group.id)],
            'supersets': group.implied_ids.ids,
            'disjoints': group.disjoint_ids.ids,
        }
        for group in groups
    }
    return SetDefinitions(data)
```

- **Все** группы базы читаются один раз под `sudo` и кладутся в ormcache `groups`. Это процессный кэш реестра (урок 3), а не кэш окружения.
- `refs` — все XML id группы. Если XML id нет, используется строка с id. Поэтому `has_group` находит группу по любому из её XML id.
- `supersets` = `implied_ids`, `disjoints` = `disjoint_ids`.

В конструкторе `SetDefinitions` (`odoo/tools/set_expression.py`, \~70–83) транзитивное замыкание считается сразу для всех групп:

```python
for leaf_id, info in definitions.items():
    for greater_id in info.get('supersets', ()):
        # transitive closure: smaller_ids <= leaf_id <= greater_id <= greater_ids
        smaller_ids = subsets[leaf_id]
        greater_ids = supersets[greater_id]
        for smaller_id in smaller_ids:
            supersets[smaller_id].update(greater_ids)
        for greater_id in greater_ids:
            subsets[greater_id].update(smaller_ids)
```

Затем compute-методы просто читают готовое замыкание (`res_groups.py`, \~250–256):

```python
@api.depends('implied_ids.all_implied_ids')
def _compute_all_implied_ids(self):
    """ Compute the reflexive transitive closure of implied_ids. """
    group_definitions = self._get_group_definitions()
    for g in self:
        g.all_implied_ids = g.ids + group_definitions.get_superset_ids(g.ids)
```

- `get_superset_ids` исключает саму группу (`if sup_id != id_`), поэтому `g.ids` добавляется явно — отсюда рефлексивность.
- Поиск `_search_all_implied_ids` поддерживает только `in` / `not in` и превращается в `('id', operator, value + subsets)`, то есть в домен без JOIN. `_search_all_implied_by_ids` дополнительно понимает `any` / `not any` с `Domain`.
- Для сравнения — 18.0: `trans_implied_ids` считался рекурсивно через `g.implied_ids | g.implied_ids.trans_implied_ids`. Это была цепочка compute по рекордсетам, без общего кэша.

## 4. Пользователь: `group_ids` против `all_group_ids`

`res_users.py`, \~257–259 и \~446–452:

```python
group_ids = fields.Many2many('res.groups', 'res_groups_users_rel', 'uid', 'gid', string='Groups',
    default=lambda s: s._default_groups(), help="Groups explicitly assigned to the user")
all_group_ids = fields.Many2many('res.groups', string="Groups and implied groups",
    compute='_compute_all_group_ids', compute_sudo=True, search='_search_all_group_ids')

@api.depends('group_ids.all_implied_ids')
def _compute_all_group_ids(self):
    for user in self:
        user.all_group_ids = user.group_ids.all_implied_ids

def _search_all_group_ids(self, operator, value):
    return [('group_ids.all_implied_ids', operator, value)]
```

- `all_group_ids` **не хранится**. Это объединение замыканий явных групп.
- Обратная сторона на группе: `user_ids` — только явные пользователи («Users explicitly in this group»), `all_user_ids` = `all_implied_by_ids.user_ids` (\~227–231, считается с `active_test=False`).

Главное отличие от 18.0. Там в `res.users` был миксин `UsersImplied`, который при `create` / `write` **физически дописывал** подразумеваемые группы в `groups_id`:

```python
# 18.0: odoo/addons/base/models/res_users.py, class UsersImplied (~1598+)
for groups, users in users_batch.items():
    gs = set(concat(g.trans_implied_ids for g in groups))
    vals = {'groups_id': [Command.link(g.id) for g in gs]}
    super(UsersImplied, users).write(vals)
```

В 19.0 этого класса нет: поиск `implied` в `res_users.py` находит только `_default_groups` и `all_group_ids`. Следствия:

- Строки в `res_groups_users_rel` = только явные назначения. SQL-отчёты и интеграции, читающие эту таблицу напрямую, должны учитывать иерархию сами, например через `env['res.groups'].browse(gid).all_user_ids`.
- Если убрать `implied_ids` у группы, права пользователей пропадают **сразу**, без «хвостов» в `res_groups_users_rel`. В 18.0 `_remove_group` приходилось вручную вычищать пользователей (там был код `users_to_unlink`). В 19.0 `_remove_group` (\~320) только делает `unlink` в `implied_ids` у `self.all_implied_ids`.
- `_inverse_all_user_ids` (\~233–247) позволяет добавлять пользователей через `all_user_ids`. Убрать пользователя, который получает группу через другую группу, нельзя: `UserError("It is not possible to remove implied group ...")`.

`_default_groups` (\~203–212): у нового пользователя есть `base.group_user` плюс `implied_ids` группы `base.default_user_group` (запись `noupdate="1"` в `base_groups.xml`). В 19.0 «шаблон прав по умолчанию» — это группа, чьи `implied_ids` и есть набор прав по умолчанию.

## 5. `has_group`, `_has_group`, `_get_group_ids`

`res_users.py`, \~1072–1110:

```python
@api.readonly
def has_group(self, group_ext_id: str) -> bool:
    self.ensure_one()
    if not (self.env.su or self == self.env.user or self.env.user._has_group('base.group_user')):
        # this prevents RPC calls from non-internal users to retrieve
        # information about other users
        raise AccessError(_("You can ony call user.has_group() with your current user."))

    result = self._has_group(group_ext_id)
    if group_ext_id == 'base.group_no_one':
        result = result and bool(request and request.session.debug)
    return result

def _has_group(self, group_ext_id: str) -> bool:
    group_id = self.env['res.groups']._get_group_definitions().get_id(group_ext_id)
    # for new record don't fill the ormcache
    return group_id in (self._get_group_ids() if self.id else self.all_group_ids._origin._ids)

@tools.ormcache('self.id')
def _get_group_ids(self):
    """ Return ``self``'s group ids (as a tuple)."""
    self.ensure_one()
    # `with_context({})` because this method is decorated with `@ormcache('self._ids')`,
    # it cannot depend on the context (e.g. `active_test`, `lang`, ...)
    return self.with_context({}).all_group_ids._ids
```

Построчно:

- **Защита:** портальный пользователь может спрашивать `has_group` только про себя. Внутренний пользователь — про кого угодно. Под `su` — без ограничений.
- **`group_no_one`** («Technical Features») срабатывает только в debug-режиме **текущего HTTP-запроса**. В cron и shell `request` = `None`, поэтому `has_group('base.group_no_one')` там всегда `False`, а `_has_group` — честный ответ.
- **XML id → id** через `SetDefinitions.get_id`. Если такого XML id нет, `get_id` возвращает `None`, а `None in (...)` → `False`. **Исключения нет**: опечатка в имени группы молча закрывает доступ (или, в `has_groups` с `!`, молча открывает — см. вопрос 2).
- **`_get_group_ids`** закэширован в ormcache по `self.id` (кэш `default`) и возвращает `all_group_ids` — то есть явные **и** подразумеваемые группы.
- Для `NewId` (форма, onchange) ormcache не заполняется: берётся `all_group_ids._origin._ids`.
- `_is_internal` / `_is_portal` / `_is_public` / `_is_system` (\~1171–1185) — это `self.sudo().has_group(...)` с соответствующими XML id. `_is_admin` = суперпользователь или `base.group_erp_manager`.

`has_groups(group_spec)` (\~1040–1069) разбирает строку `"a,b,!c"`: сначала негативы (если есть хоть одна → `False`), затем позитивы (хоть одна → `True`), иначе `not positives`. Именно его вызывает `_has_field_access` для `groups=` на полях (урок 22, `odoo/orm/models.py` \~3387).

`_is_feature_enabled` (\~384) — это `has_group`, вызванный от **суперпользователя** (`SUPERUSER_ID`). Так проверяют «включена ли фича» (например, мультивалютность), которая в настройках реализована как группа, подразумеваемая `group_user`.

## 6. Как это связано с ACL и record rules (уроки 19–20)

**ACL** (`ir_model.py`, \~2156–2175):

```python
@tools.ormcache('self.env.uid', 'mode')
def _get_allowed_models(self, mode='read'):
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
```

- `group_ids` — это `all_group_ids`, поэтому ACL, выданный группе `base.group_user`, действует для всех, кто получил её через `implied_ids`.
- `_get_access_groups` (\~2134–2149) возвращает `SetExpression`: `universe`, если есть глобальная строка ACL (`group_id` пустой), `empty`, если строк нет, иначе `from_ids(...)`. Это тот же аппарат `SetDefinitions`, что и в `has_group`.

**Record rules** (`ir_rule.py`, \~113–133 и \~156–172):

```python
# _get_rules
AND (r.global OR r.id IN (
    SELECT rule_group_id FROM rule_group_rel rg
    WHERE rg.group_id IN %s
))
""", model_name, SQL(mode), tuple(self.env.user._get_group_ids()) or (None,))

# _compute_domain
user_groups = self.env.user.all_group_ids
for rule in rules.sudo():
    if rule.groups and not (rule.groups & user_groups):
        continue
    ...
```

- Групповые правила отбираются по тому же `_get_group_ids()`. Подразумеваемые группы учитываются и здесь.
- Напоминание из урока 20: групповые правила складываются через OR, глобальные — через AND. Если пользователь через `implied_ids` попал в группу с широким правилом (`[(1,'=',1)]`, как `crm_rule_all_salesteam` у `group_sale_salesman_all_leads`), это правило «перекроет» узкое правило его собственной группы.

## 7. Кэши и их сброс

Карта кэшей реестра (`odoo/orm/registry.py`, \~65–72):

```python
_CACHES_BY_KEY = {
    'default': ('default', 'templates.cached_values'),
    'assets': ('assets', 'templates.cached_values'),
    'stable': ('stable', 'default', 'templates.cached_values'),
    'templates': ('templates', 'templates.cached_values'),
    'routing': ('routing', 'routing.rewrites', 'templates.cached_values'),
    'groups': ('groups', 'templates', 'templates.cached_values'),  # The processing of groups is saved in the view
}
```

И кто их сбрасывает:

- `ir.model.access.call_cache_clearing_methods()` (`ir_model.py`, \~2213) = `env.invalidate_all()` + `clear_cache('stable')`. `stable` каскадно чистит `default`, а значит `_get_group_ids` и `_get_allowed_models`.
- `res.users.write` (\~640): если в `vals` есть `group_ids`, вызывается `call_cache_clearing_methods()`.
- `res.groups.write` (\~189–206): `call_cache_clearing_methods()` вызывается **до** `super().write`, а `clear_cache('groups')` — **после**, если менялись `implied_ids` / `implied_by_ids`. `create` / `unlink` групп чистят только `groups`.
- `ir.model.data` при изменениях XML id групп чистит `groups` (\~2346–2361): XML id входят в `refs` у `SetDefinitions`.
- `groups` каскадно чистит `templates`. Это видно из комментария «The processing of groups is saved in the view»: `groups=` в view обрабатываются при компиляции (урок 22, `__groups_key__` в `ir_ui_view.py`).

Каждый `clear_cache` в multi-worker режиме сигнализируется остальным воркерам через последовательности реестра (урок 3). Поэтому массовое изменение групп в цикле — это лавина инвалидаций на всех воркерах. Точную стоимость я не замерял; это гипотеза для урока о производительности (М5).

## 8. Согласованность: «типы пользователя» и администратор

```python
# res_users.py, ~541–553
@api.constrains('group_ids')
def _check_disjoint_groups(self):
    user_type_groups = self.env['res.groups']._get_user_type_groups()
    for user in self:
        disjoint_groups = user.all_group_ids & user_type_groups
        if len(disjoint_groups) > 1:
            raise ValidationError(_(
                "User %(user)s cannot be at the same time in exclusive groups %(groups)s.", ...))
```

- Проверка идёт по `all_group_ids`. Нельзя стать одновременно internal и portal даже косвенно: например, если ваша кастомная группа подразумевает `base.group_portal`, а пользователь — сотрудник.
- Тот же инвариант охраняется со стороны группы. `res.groups._check_disjoint_groups` срабатывает на `implied_ids` / `implied_by_ids`, сначала чистит кэш `groups`, затем ищет **одного** «плохого» пользователя доменом по `all_group_ids` вместо перебора всех (комментарий \~94–99 про группы на 10K+ пользователей).
- `_check_at_least_one_administrator` есть на обеих моделях: нельзя оставить `base.group_system` без пользователей (при обновлении модуля `base` проверка пропускается).
- `share` (\~459–464) = «нет `base.group_user` в `all_group_ids`». Портальность определяется по замыканию, а не по явным группам.
- `res.groups` объявляет `_allow_sudo_commands = False` (\~13). Из урока 21: x2many-команды, направленные на такую модель из `sudo()` / `with_user()`-окружения, выполняются через `_check_sudo_commands` (`odoo/orm/fields_relational.py`, \~774–779) в окружении исходного пользователя транзакции и без `su`. Это защита от эскалации прав через что-то вроде `record.sudo().write({'group_ids': ...})`. На `res.groups` в 19.0 я это отдельно не тестировал.

## 9. UI: роль и виджет групп

- В форме пользователя (`odoo/addons/base/views/res_users_views.xml`, \~160–165) есть радиокнопка `role` («User» / «Administrator») и поле `group_ids` с виджетом `res_user_group_ids`. Виджет строит селекторы по `view_group_hierarchy` (категории → привилегии → группы).
- `role` (\~428–444) вычисляется из `has_group('base.group_system')` / `has_group('base.group_user')`. `_onchange_role` подменяет в `group_ids` одну из двух групп на другую.
- Старый механизм 18.0 с виртуальными полями `in_group_<id>` / `sel_groups_<ids>` (класс `GroupsView`, `_update_user_groups_view`) в 19.0 в `res_users.py` не найден. Поэтому кастомные view, наследующие форму пользователя по этим полям, придётся переписать. Внутренности JS-виджета `res_user_group_ids` в этом уроке не разбираю — это тема М8.

## 10. Краткое резюме механики

::: note
- `res.groups.privilege` — UI-слой: «строка выбора» в форме пользователя (`name`, `placeholder`, `sequence`, `category_id` → `ir.module.category`). На права не влияет. У группы есть `privilege_id`, имя уникально в пределах привилегии, `full_name` = «Привилегия / Группа».
- `implied_ids` / `implied_by_ids` — две стороны одной таблицы `res_groups_implied_rel`. Подразумеваемая группа = надмножество.
- `_get_group_definitions()` под `sudo` читает все группы и строит `SetDefinitions` с транзитивным замыканием. Хранится в ormcache `groups`. `all_implied_ids` / `all_implied_by_ids` рефлексивны и берутся из него.
- `user.group_ids` — только явные назначения (в 18.0 туда дописывались подразумеваемые). `user.all_group_ids` = `group_ids.all_implied_ids`, не хранится.
- `has_group` → `_has_group` → `get_id(xmlid)` ∈ `_get_group_ids()` (ormcache по `user.id`, кэш `default`). Неизвестный XML id → `False` без исключения. `group_no_one` — только в debug-запросе.
- ACL (`_get_allowed_models`) и record rules (`_get_rules`, `_compute_domain`) используют `_get_group_ids()` / `all_group_ids`, то есть с учётом иерархии.
- Сброс: `write` пользователя по `group_ids` и `write` группы → `clear_cache('stable')` (включает `default`). Изменение иерархии, создание и удаление групп → `clear_cache('groups')` (включает `templates`).
- Инварианты: не больше одного типа пользователя (user/portal/public) в `all_group_ids`, хотя бы один `group_system`, нельзя удалить группу, привязанную к полю настроек.
:::

## 11. Практика на локальном Odoo 19

Нужна база с demo-данными и модулями `sale` (подтянет `sales_team`). Работайте в `odoo-bin shell -d <db>` (`from odoo.fields import Command`), в конце сделайте `env.cr.rollback()`.

1. **Явные и подразумеваемые.** `demo = env.ref('base.user_demo')`. Выведите `demo.group_ids.mapped('full_name')` и `demo.all_group_ids.mapped('full_name')`. Сколько групп пришло только через `implied_ids`? Затем выполните SQL `SELECT count(*) FROM res_groups_users_rel WHERE uid = %s` и сравните с `len(demo.group_ids)` и `len(demo.all_group_ids)`.
2. **Лестница Sales.** Для `env.ref('sales_team.group_sale_manager')` выведите `implied_ids`, `all_implied_ids`, а для `base.group_user` — `len(all_implied_by_ids)`. Проверьте рефлексивность: входит ли группа в своё `all_implied_ids`?
3. **Кэш `has_group`.** Создайте группу `G = env['res.groups'].create({'name': 'Lesson24'})` и дайте её demo: `demo.write({'group_ids': [Command.link(G.id)]})`. Проверьте `demo.has_group('sales_team.group_sale_salesman_all_leads')`. Затем, **не трогая** пользователя, выполните `G.write({'implied_ids': [Command.link(env.ref('sales_team.group_sale_salesman_all_leads').id)]})` и повторите проверку на **том же** `env`. Изменился ли ответ сразу? Объясните по разделу 7, какой `clear_cache` это обеспечил. Отдельно: что вернёт `demo.has_group('sales_team.group_sale_salesman')`?
4. **Тихая опечатка.** `demo.has_group('sales_team.group_sale_managr')` — что вернётся? Сравните с `env['res.groups']._get_group_definitions().parse('sales_team.group_sale_managr')` — есть ли здесь исключение?
5. **Инварианты.** Попробуйте `G.write({'implied_ids': [Command.link(env.ref('base.group_portal').id)]})`, пока у demo есть `G`. Прочитайте текст `ValidationError` — какой метод его бросил, групповой или пользовательский? Затем попробуйте убрать demo из `base.group_user` через `env.ref('base.group_user').write({'all_user_ids': [Command.unlink(demo.id)]})` при наличии у него `G` с `implied_ids → all_leads`. Какое исключение и откуда?

## 12. Вопросы экспертного уровня

1. В 18.0 подразумеваемые группы материализовались в `res_groups_users_rel`, а в 19.0 — нет. Назовите три места в типичном кастоме (SQL-отчёт, `search` по `group_ids`, `ir.rule` с доменом по группам, интеграция, читающая БД), которые после миграции **тихо** изменят поведение. Как переписать каждое: `all_group_ids`, `all_user_ids` или `has_group`?
2. `has_groups("sales_team.group_sale_manager,!my_module.group_blocked")`. Что будет, если `my_module` не установлен или в XML id опечатка? А если опечатка в позитивной части? Как бы вы ловили такие ошибки на CI, учитывая, что `SetDefinitions.parse` умеет `raise_if_not_found`?
3. `_get_group_ids` закэширован по `self.id` в кэше `default`, `_get_allowed_models` — по `env.uid` и `mode`. Опишите последовательность событий в multi-worker деплое, когда администратор в воркере A убирает пользователя из группы, а пользователь в воркере B делает запрос. Где и когда B увидит изменение? Что произойдёт, если кастомный код изменит `res_groups_users_rel` прямым SQL?
4. Почему `_get_group_definitions` строится под `sudo` по **всем** группам и хранится в процессном ormcache, а не, скажем, как stored-поле `all_implied_ids`? Какие плюсы это даёт для `has_group` и `_search_all_implied_ids`, какую цену имеет в базе с тысячами групп и частыми изменениями, и почему `all_implied_ids` при этом всё же объявлен с `recursive=True` и `@api.depends`?
5. Спроектируйте права для модуля с ролями «Наблюдатель / Исполнитель / Руководитель» в 19.0: привилегия, `implied_ids`, ACL, record rules. Как сделать, чтобы руководитель видел все записи, а исполнитель только свои, учитывая, что групповые правила объединяются через OR, а группы наследуются через `implied_ids`? Где здесь классическая ошибка, из-за которой исполнитель внезапно видит всё?
