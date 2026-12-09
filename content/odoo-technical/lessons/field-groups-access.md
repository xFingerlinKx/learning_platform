---
title: Поля с groups= — _has_field_access и _check_field_access
slug: field-groups-access
direction: odoo-technical
module: security
order: 40
level: advanced
kind: lesson
est_minutes: 25
summary: 'Третий слой безопасности: groups= на поле, NO_ACCESS, _has_field_access и _check_field_access, карта вызовов проверки и места, где она не срабатывает.'
outcomes:
- Как объявляется groups= у поля и что такое NO_ACCESS
- Как работают _has_field_access, has_groups и _check_field_access
- Где ORM вызывает проверку, а где её нет, и как groups копируется в related и _inherits
- Как groups поля влияет на view и почему check_field_access_rights устарел
prerequisites: []
tags:
- security
- groups
- fields
- access
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
- title: odoo/orm/fields.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py
- title: odoo/orm/fields_relational.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields_relational.py
- title: odoo/orm/domains.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/domains.py
- title: odoo/orm/model_classes.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/model_classes.py
- title: odoo/fields/__init__.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/fields/__init__.py
- title: odoo/addons/base/models/res_users.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/res_users.py
- title: odoo/addons/base/models/ir_ui_view.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_ui_view.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Четвёртый урок модуля 4 «Безопасность». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/orm/models.py`, `odoo/orm/fields.py`, `odoo/orm/fields_relational.py`, `odoo/orm/domains.py`, `odoo/orm/model_classes.py`, `odoo/fields/__init__.py`, `odoo/addons/base/models/res_users.py`, `odoo/addons/base/models/ir_ui_view.py`. Номера строк — по состоянию ветки на момент подготовки урока (HEAD `836db168`), поэтому они приблизительные (`~`).
:::

::: tip
В уроке 21 (раздел 7) мы мельком видели, что `su` снимает проверку `groups=`. Сегодня разбираем этот слой целиком: где проверка срабатывает, где нет и где её обходят нечаянно.
:::

## 1. Тема и зачем она нужна

ACL (урок 19) и record rules (урок 20) отвечают на вопрос «можно ли этому пользователю работать с **этой записью**». Атрибут `groups=` у поля отвечает на другой вопрос: «можно ли ему работать с **этой колонкой**». Это третий слой безопасности ORM. В 19.0 он держится на двух методах `BaseModel`: `_has_field_access` и `_check_field_access`.

Где это всплывает в реальных проектах:

- Себестоимость, маржа, зарплата, банковские реквизиты: поле видно в форме менеджеру, но не продавцу. Если `groups=` стоит только на `<field>` во view, а не на самом поле, данные уходят через RPC `read`/`search_read`.
- Апгрейд модуля после 17/18: `check_field_access_rights` в 19.0 объявлен устаревшим, и кастомный код на нём сыплет предупреждениями.
- `AccessError: You do not have enough rights to access the field ...` при обычном `search` или `group by`. Пользователь не читал поле напрямую, но поле стоит в домене, в сортировке или в группировке.
- «Почему у портальщика упал compute?» Вычисляемое поле без `groups` читает поле с `groups`.
- Утечка через `related`: `groups` копируется с исходного поля, но только если вы не задали его явно.

## 2. Объявление: `groups` и `NO_ACCESS`

`odoo/orm/fields.py`, атрибут класса `Field` (\~299) и докстринг (\~124–125):

```python
groups: str | None = None           # csv list of group xml ids
```

```text
:param str groups: comma-separated list of group xml ids (string); this
    restricts the field access to the users of the given groups only
```

- Значение — **строка**, а не recordset: CSV из полных XML-ID (`'base.group_system,account.group_account_manager'`).
- Синтаксис тот же, что у `has_groups`: поддерживается отрицание `!` (раздел 4).

Специальное значение `NO_ACCESS` — `odoo/orm/models.py` (\~121–122):

```python
# hacky-ish way to prevent access to a field through the ORM (except for sudo mode)
NO_ACCESS = '.'
```

Его реэкспортирует `odoo/fields/__init__.py` (`from odoo.orm.models import NO_ACCESS`), поэтому в коде пишут `fields.NO_ACCESS`. Пример из ядра — `odoo/addons/base/models/res_users.py` (\~1418), визард `res.users.identitycheck`:

```python
request = fields.Char(readonly=True, groups=fields.NO_ACCESS)
```

Поле `request` недоступно **никому**, кроме кода в `sudo()`. Сами авторы комментируют это как «hacky-ish way» (слегка хакерский способ).

## 3. `_has_field_access` — сам предикат

`odoo/orm/models.py` (\~3374–3387):

```python
@api.model
def _has_field_access(self, field: Field, operation: typing.Literal['read', 'write']) -> bool:
    """ Determine whether the user access rights on the given field for the given operation.
    You may override this method to customize the access to fields.
    ...
    """
    if not field.groups or self.env.su:
        return True
    if field.groups == NO_ACCESS:
        return False
    return self.env.user.has_groups(field.groups)
```

По строкам:

- `@api.model` — метод моделевый: базовая реализация не смотрит на конкретные записи. Но вызывают его и на recordset (например, в `Field.__get__` — `record._has_field_access(...)`), и переопределение может на записи смотреть (раздел 9).
- `if not field.groups or self.env.su: return True` — поле без `groups` и любой доступ в суперрежиме проходят сразу. Порядок важен: `su` проверяется **раньше** `NO_ACCESS`, поэтому `NO_ACCESS` под `sudo()` не действует.
- `operation` в базовой реализации **не используется**: для `read` и `write` правило одинаковое. `groups=` не умеет «читать могут все, писать — только менеджеры». Для этого нужно переопределять метод (раздел 9) или ставить `readonly` во view.
- `self.env.user.has_groups(...)` — группы **реального** пользователя окружения (`env.user` — это `uid`, см. урок 21), а не компании или контекста.
- Докстринг прямо приглашает: «You may override this method to customize the access to fields».

## 4. `has_groups`: CSV, `!` и `base.group_no_one`

`odoo/addons/base/models/res_users.py` (\~1039–1068):

```python
@api.readonly
def has_groups(self, group_spec: str) -> bool:
    if group_spec == '.':
        return False

    positives = []
    negatives = []
    for group_ext_id in group_spec.split(','):
        group_ext_id = group_ext_id.strip()
        if group_ext_id.startswith('!'):
            negatives.append(group_ext_id[1:])
        else:
            positives.append(group_ext_id)

    # for the sake of performance, check negatives first
    if any(self.has_group(ext_id) for ext_id in negatives):
        return False
    if any(self.has_group(ext_id) for ext_id in positives):
        return True
    return not positives
```

- Семантика: **ИЛИ** по позитивным группам, и **ни одной** из отрицательных. Если в строке только отрицательные (`'!base.group_portal'`), то `return not positives` даёт `True` всем, кто не в портальной группе.
- `'.'` здесь тоже даёт `False`, то есть `NO_ACCESS` закрыт и на этом уровне.
- `has_group` (\~1071–1089) берёт группы через `_has_group`. Тот использует `_get_group_ids()` с `@tools.ormcache('self.id')`, где лежат `all_group_ids`, то есть с учётом подразумеваемых (`implied`) групп. Значит, поле `groups='base.group_user'` доступно и администратору: `group_system` подразумевает `group_user`.
- Важная деталь для `base.group_no_one` (\~1086–1088):

```python
result = self._has_group(group_ext_id)
if group_ext_id == 'base.group_no_one':
    result = result and bool(request and request.session.debug)
```

Поле с `groups='base.group_no_one'` доступно только **в HTTP-запросе с включённым debug**. В `odoo-bin shell`, в cron, в тестах без `request` это `False` даже для админа, если он не в `su`. Сам Odoo во вьюхах считает `group_no_one` «не группой безопасности, а функцией отображения» (докстринг `_postprocess_debug_to_cache` в `ir_ui_view.py`, \~1415–1423). На полях с бизнес-данными её лучше не использовать.

## 5. `_check_field_access` — исключение и текст ошибки

`odoo/orm/models.py` (\~3389–3434):

```python
@api.model
def _check_field_access(self, field: Field, operation: typing.Literal['read', 'write']) -> None:
    if self._has_field_access(field, operation):
        return

    _logger.info('Access Denied by ACLs for operation: %s, uid: %s, model: %s, field: %s',
        operation, self.env.uid, self._name, field.name)

    description = self.env['ir.model']._get(self._name).name
    error_msg = _(
        "You do not have enough rights to access the field \"%(field)s\""
        " on %(document_kind)s (%(document_model)s). "
        ...
    )

    if self.env.user._has_group('base.group_no_one'):
        if field.groups == NO_ACCESS:
            allowed_groups_msg = _("always forbidden")
        elif not field.groups:
            allowed_groups_msg = _("custom field access rules")
        else:
            groups_list = [self.env.ref(g) for g in field.groups.split(',')]
            ...
    raise AccessError(error_msg)
```

- Это **единственная** точка, которая бросает `AccessError` за поле. Решение принимает только `_has_field_access`, поэтому переопределять нужно его, а не `_check_field_access`.
- В лог пишется `INFO` с текстом «Access Denied by ACLs» — хотя это не ACL, а `groups`. Учитывайте при grep по логам.
- Ветка `elif not field.groups: "custom field access rules"` доказывает, что ядро ожидает переопределения `_has_field_access`: поле без `groups`, а доступ закрыт.
- Подробности (какие группы нужны) показываются только пользователю в `base.group_no_one` — `_has_group`, без проверки debug.
- Осторожно: `self.env.ref(g) for g in field.groups.split(',')` не обрабатывает `!`. Для поля с `groups='!base.group_portal'` и пользователя в `group_no_one` формирование сообщения, судя по коду, упадёт на `env.ref('!base.group_portal')` (`ValueError` вместо `AccessError`). Я не проверял это на живой базе — пункт 4 практики как раз про это.

## 6. Где ORM зовёт проверку: карта вызовов

Сама проверка проста. Важнее, **откуда** её вызывают. Все места в 19.0 (grep по `_check_field_access|_has_field_access`):

| Путь | Где | Что вызывается |
| --- | --- | --- |
| `record.field` (1 запись) | `fields.py`, `Field.__get__` \~1643–1652 | `_has_field_access` → `_check_field_access('read')` |
| `records.x2many` / m2o на нескольких записях | `fields_relational.py`, `_Relational.__get__` \~42–47 | `_check_field_access('read')` |
| `read(fields)`, `fetch`, `search_fetch` | `models.py`, `_determine_fields_to_fetch` \~3826–3883 | `_check_field_access('read')` на каждое запрошенное поле |
| `read()` без списка полей | `models.py`, `read` \~3491–3492 | список берётся из `fields_get` → недоступные **молча выкидываются** |
| prefetch соседних полей | `models.py`, `_fetch_field` \~3760–3774 | `_has_field_access` — недоступные **молча** не префетчатся |
| домен в `search` | `domains.py`, `DomainCondition._to_sql` \~1107–1116 | `_check_field_access('read')` |
| `order`, `groupby`, SELECT в `_fetch_query` | `models.py`, `_field_to_sql` \~2916–2934 | `_check_field_access('read')` |
| `write(vals)` | `models.py`, `write` \~4383–4389 | `_check_field_access('write')` на каждый ключ `vals` |
| `create(vals_list)` | `models.py`, `create` \~4648–4661 | `'write'` на ключи vals **и** на ключи `default_*` из контекста |
| `fields_get` | `models.py` \~3349–3372 | нет `read` → поля нет в ответе; нет `write` → `readonly: True` |
| `default_get` для `_inherits` | `models.py` \~1316 | `_has_field_access(field, 'write')` |
| `update_field_translations` | `models.py` \~3557–3559 | `'write'` |

Разберём самые неочевидные строки.

### 6.1. Дескриптор: быстрый путь

`odoo/orm/fields.py`, `Field.__get__` (\~1648–1652):

```python
env = record.env
if not (env.su or record._has_field_access(self, 'read')):
    # optimization: we called _has_field_access() to avoid an extra
    # function call in _check_field_access()
    record._check_field_access(self, 'read')
```

`__get__` вызывается на **каждое** чтение `record.field`. Поэтому стоимость `_has_field_access` — это стоимость любого обращения к полю. Если вы переопределите его с SQL-запросом внутри, вы замедлите весь код, который трогает эту модель. Проверка `env.su` вынесена наружу как микро-оптимизация: в `su` не нужен даже вызов метода.

### 6.2. Домены и сортировка — тоже «чтение»

`odoo/orm/domains.py`, `DomainCondition._to_sql` (\~1107–1116):

```python
field = self._field(model)
model._check_field_access(field, 'read')
return field.condition_to_sql(field_expr, operator, value, model, alias, query)
```

И `odoo/orm/models.py`, `_field_to_sql` (\~2930–2934):

```python
if field.related and not field.store:
    model, field, alias = self._traverse_related_sql(alias, field, query)
    related_expr = field.name if not property_name else f"{field.name}.{property_name}"
    return model._field_to_sql(alias, related_expr, query)

self._check_field_access(field, 'read')
```

- Фильтрация по полю — это утечка через бинарный поиск: `search_count([('salary', '>', 5000)])` раскрывает значение без чтения. Поэтому домен на поле с `groups` бросает `AccessError`.
- То же для `order='salary desc'` и `read_group(groupby=['salary'])`: оба идут через `_field_to_sql` (`_order_field_to_sql` \~5307/5310, `_read_group_groupby` \~2091).
- В `_field_to_sql` (SELECT, сортировка, группировка) для нехранимого `related` проверка выполняется на **конечной** модели цепочки — в рекурсивном вызове `model._field_to_sql(...)`, то есть по `groups` целевого поля. Домены по нехранимому `related` устроены иначе: их сначала переписывает `_search_related` (`fields.py` \~735–770) в цепочку `any`/`any!`. Как это сочетается с проверкой полей — вопрос 2.

### 6.3. `read()` без полей и prefetch — молчаливый фильтр

`odoo/orm/models.py`, `read` (\~3491–3495):

```python
if not fields:
    fields = list(self.fields_get(attributes=()))
elif not self and not self.env.su:  # check field access, otherwise done during fetch()
    self._determine_fields_to_fetch(fields)
self._origin.fetch(fields)
```

А `fields_get` (\~3363–3370):

```python
for fname, field in self._fields.items():
    if allfields and fname not in allfields:
        continue
    if not self._has_field_access(field, 'read'):
        continue
    description = field.get_description(self.env, attributes=attributes)
    if 'readonly' in description:
        description['readonly'] = description['readonly'] or not self._has_field_access(field, 'write')
```

- Явный список полей с недоступным полем → `AccessError`. Без списка → поле просто отсутствует в ответе. Отсюда два разных симптома одной настройки.
- `elif not self and not self.env.su` — проверка для **пустого** recordset. Без неё `read(['salary'])` на `browse([])` прошёл бы без ошибки (`fetch` на пустом self сразу возвращается), и по ответу нельзя было бы понять, что поле закрыто. Ядро делает поведение одинаковым.
- `fields_get` — источник метаданных для веб-клиента. Если поле недоступно на запись, веб-клиент получит `readonly: True`. Сейчас это совпадает с «недоступно на чтение» (раздел 3), но при переопределении `_has_field_access` по `operation` даст read-only поле.

Prefetch — `_fetch_field` (\~3764–3774):

```python
fnames = [
    name
    for name, f in self._fields.items()
    # select fields with the same prefetch group
    if f.prefetch == field.prefetch
    # discard fields with groups that the user may not access
    if self._has_field_access(f, 'read')
]
```

Без этого фильтра чтение `partner.name` подтягивало бы в prefetch соседнее `salary`, и `fetch` упал бы с `AccessError` на поле, которое никто не просил. В уроке 9 мы видели, что prefetch-группа — это все поля с `prefetch=True`. Значит, каждое поле с `groups` слегка меняет SQL-запрос в зависимости от пользователя.

### 6.4. `create` и ключи `default_*`

`odoo/orm/models.py`, `create` (\~4648–4661):

```python
# check access to all user-provided fields
field_names = OrderedSet(fname for vals in vals_list for fname in vals)
field_names.update(
    field_name
    for context_key in self.env.context
    if context_key.startswith('default_')
    and (field_name := context_key[8:])
    and field_name in self._fields
)
for field_name in field_names:
    field = self._fields.get(field_name)
    if field is None:
        raise ValueError(f"Invalid field {field_name!r} in {self._name!r}")
    self._check_field_access(field, 'write')
```

- Для создания операция — `'write'`; отдельной операции `'create'` у полей нет.
- Ключи `default_<поле>` из контекста проверяются так же, как `vals`. Иначе через `with_context(default_salary=...)` из action можно было бы записать закрытое поле. Обратите внимание: дефолты из `field.default` и `ir.default` пользователь не передаёт, поэтому они **не** проверяются.

## 7. Где проверки **нет** (и почему)

1. **`su`.** `_has_field_access` возвращает `True` первой строкой. Это касается и `NO_ACCESS` (урок 21).
2. **Вычисляемые поля в `compute_sudo`.** `Field.compute_value` (`fields.py` \~1898–1902) делает `records = records.sudo()`, если `compute_sudo`. Хранимые compute по умолчанию `compute_sudo=True`, `related` — тоже (`fields.py` \~448 и \~456). Значит, compute **читает** закрытые поля без ошибки, а результат пишет в своё поле. Если у самого compute-поля нет `groups`, значение видно всем.
3. **Нехранимый compute без `compute_sudo`** — наоборот: метод выполняется с правами читающего. Если внутри есть `rec.cost_price` с `groups`, у обычного пользователя упадёт `AccessError` при чтении **вашего** поля, хотя на нём `groups` нет. Это вопрос 3 урока 21.
4. **Присваивание внутри compute и на новых записях.** `Field.__set__` (\~1808–1844) для защищённых (`protecting`) и новых записей вызывает `Field.write(records, value)` — обновление кэша и подготовка записи в БД, минуя `BaseModel.write`. Проверка `groups` срабатывает только в ветке `other_ids`, где вызывается `records.write({...})`.
5. **Чтение из кэша по `id` в обход ORM**: `env.cr.execute(...)` — ORM не участвует вообще.

## 8. `related` и `_inherits`: `groups` копируется

`odoo/orm/fields.py`, `_setup_related` (\~644–649):

```python
# copy attributes from field to self (string, help, etc.)
for attr, prop in self.related_attrs:
    # check whether 'attr' is explicitly set on self (from its field
    # definition), and ignore its class-level value (only a default)
    if attr not in self.__dict__ and prop.startswith('_related_'):
        setattr(self, attr, getattr(field, prop))
```

и в списке свойств (\~774–778):

```python
_related_string = property(attrgetter('string'))
_related_help = property(attrgetter('help'))
_related_groups = property(attrgetter('groups'))
```

- `related_attrs` собирается в `__init_subclass__` (\~336–343) из всех атрибутов класса, начинающихся с `_related_`. `groups` среди них.
- Значит, `related='employee_id.salary'` **наследует** `groups` целевого поля автоматически. Это защита по умолчанию: `related` в `su` (раздел 7, пункт 2) не превращается в утечку.
- Но «if attr not in self.**dict**»: если вы явно написали `groups='base.group_user'` (или любые другие группы) на `related`, копирования не будет. Ваше значение заменит исходное, и так легко **расширить** доступ, сами того не заметив.
- `_inherits`: `odoo/orm/model_classes.py` (\~496–507) создаёт унаследованные поля как `related` с `inherited=True, related_sudo=False`. `groups` там не передаётся, поэтому копируется с поля родителя. `related_sudo=False` означает: значение родителя читается с правами пользователя, так что проверка срабатывает и на родительской модели.

## 9. Переопределение `_has_field_access`: пример из ядра

`res.users`: пользователь должен уметь читать часть **своих** полей, даже если у поля стоит `groups`. `odoo/addons/base/models/res_users.py` (\~577–582):

```python
def _has_field_access(self, field, operation):
    return super()._has_field_access(field, operation) or (
        operation == 'read'
        and self._origin == self.env.user
        and field.name in self._self_accessible_fields()[0]
    )
```

- Решение зависит **от записи**: `self._origin == self.env.user`. Поэтому метод и вызывают на recordset: в `Field.__get__` — `record._has_field_access(...)`.
- Используется `operation`: расширение только на чтение. Для записи своих полей у `res.users` отдельные механизмы (`SELF_WRITEABLE_FIELDS`, \~189–194).
- `_self_accessible_fields` (\~195–201) — `@tools.ormcache(cache='stable')` над `SELF_READABLE_FIELDS`/`SELF_WRITEABLE_FIELDS`. Если модуль расширяет эти свойства, кэш общий на реестр.
- `fields_get` вызывается на пустом recordset, и `self._origin == self.env.user` там ложно. Поэтому `res.users` отдельно переопределяет `fields_get` (\~1327–1342): добавляет «свои» поля, вызывая `super().fields_get` под `self.sudo()`.

Выводы для своих переопределений:

- Метод должен быть **дешёвым** (раздел 6.1) и без побочных эффектов: никаких `search` без кэша.
- Учитывайте, что его вызывают на пустом recordset (`fields_get`, `_fetch_field` на модели).
- Переопределение не сработает под `su`: в `Field.__get__` проверка `env.su` стоит снаружи, а в базовой реализации — первой строкой. Это повторение урока 21: «даже для sudo» так не запретить.

## 10. Вьюхи: `groups` поля влияет на архитектуру view

`odoo/addons/base/models/ir_ui_view.py`, `_postprocess_tag_field` (\~1680–1682):

```python
if field.groups:
    group_definitions = self.env['res.groups']._get_group_definitions()
    node_info['model_groups'] &= group_definitions.parse(field.groups, raise_if_not_found=False)
```

- При постобработке view `groups` поля сужает «группы узла». Поля, которые пользователю не видны, удаляются из arch в `_postprocess_access_rights` (\~1339–1364) по `__groups_key__`.
- При валидации view (`NameManager._get_field_groups` \~3415–3428 и `_error_message_group_inconsistency` \~3515) Odoo проверяет согласованность: если элемент виден группам, у которых нет доступа к полю, в `invisible`/`readonly`/`required` которого оно используется, будет ошибка «Access Rights Inconsistency».
- Обратное не работает: `groups` на `<field>` во **view** — это только отображение. Через RPC `read` поле доступно всем, у кого есть ACL на модель. Настоящая защита — `groups=` в **Python-определении** поля.

## 11. Наследие: `check_field_access_rights` устарел

`odoo/orm/models.py` (\~3436–3471):

```python
@api.model
@api.deprecated(
    "Deprecated since 19.0, use `_check_field_access` on models."
    " To get the list of allowed fields, use `fields_get`.",
)
def check_field_access_rights(self, operation: str, field_names: list[str] | None) -> list[str]:
    if self.env.su:
        return field_names or list(self._fields)
    ...
    for field_name in field_names:
        field = self._fields.get(field_name)
        if field is None:
            continue
        self._check_field_access(field, operation)
```

- Старый API принимал имена и `operation` из `create/read/write/unlink`; новый — объект `Field` и только `read`/`write`.
- Неизвестные имена старый метод **пропускал**; новый путь (`_determine_fields_to_fetch`, `write`) бросает `ValueError`.
- Миграционное правило: переопределения `check_field_access_rights` в кастомных модулях перестали влиять на ORM — сам ORM его не вызывает (grep по 19.0 `models.py` находит только определение). Логику нужно переносить в `_has_field_access`.

## 12. Краткое резюме механики

::: note
- `groups=` — CSV из XML-ID с `!`-отрицанием; `NO_ACCESS = '.'` закрывает поле для всех, кроме `su`.
- `_has_field_access(field, op)`: `su` или нет `groups` → `True`; `NO_ACCESS` → `False`; иначе `env.user.has_groups(groups)`. В базе `op` игнорируется.
- `_check_field_access` — единственное место, где бросается `AccessError` за поле; переопределяют `_has_field_access`.
- Проверка срабатывает при чтении атрибута, `read`/`fetch`/`search_fetch`, в доменах, `order`, `groupby`, в `write`, `create` (включая `default_*` из контекста) и `fields_get`.
- Молча фильтруют: `read()` без списка полей (через `fields_get`) и prefetch соседних полей.
- Не срабатывает: `su`, compute в `compute_sudo` (хранимые и `related` по умолчанию), запись в кэш при `protecting`/на новых записях, прямой SQL.
- `related` и `_inherits` копируют `groups` целевого поля, если `groups` не задан явно.
- `base.group_no_one` в `has_groups` активна только в HTTP-запросе с debug.
- `check_field_access_rights` в 19.0 — `@api.deprecated`; ORM его не вызывает.
:::

## 13. Практика на локальном Odoo 19

Нужна база с demo-данными. Запустите `odoo-bin shell -d <db>` и в конце сделайте `env.cr.rollback()`.

1. **Инвентаризация.** Соберите все поля с `groups` в `res.partner` и `res.users`: `[(n, f.groups) for n, f in env['res.users']._fields.items() if f.groups]`. Найдите хотя бы одно поле, у которого `groups` взялся из `related` или `_inherits` (подсказка: `f.related`, `f.inherited`).
2. **Симптомы.** Возьмите `demo = env.ref('base.user_demo')` и поле `F`, недоступное demo, на модели, где у demo есть ACL на чтение. Для `M = env[model].with_user(demo)` сравните: `M.search([], limit=1).read()` (есть ли `F` в ключах?), `.read([F])`, `M.search([(F, '!=', False)])`, `M.search([], order=f'{F} desc')`, `M.fields_get([F])`. Какое исключение и откуда (по traceback: `Field.__get__`, `_determine_fields_to_fetch`, `DomainCondition._to_sql`, `_field_to_sql`)?
3. **`default_*`.** Попробуйте `M.with_context(**{f'default_{F}': ...}).create({...})` с минимальными обязательными полями. Где упало?
4. **`group_no_one` и `!`.** Временно (только в shell, без перезапуска) проверьте `env.user.has_groups('base.group_no_one')` и `env['res.users'].browse(2).has_groups('base.group_no_one')` (админ в debug-группе?). Объясните результат через `request`. Затем подумайте или проверьте: что выдаст `_check_field_access` для поля с `groups='!base.group_portal'` пользователю, который в `group_no_one` и в портальной группе одновременно? Подтверждается ли моя гипотеза из раздела 5 про `env.ref('!...')`?
5. **Своя модель (по желанию).** В тестовом модуле объявите `x.secret` с полем `note = fields.Char(groups='base.group_system')`, `note_rel = fields.Char(related='note')` и `note_open = fields.Char(related='note', groups='base.group_user')`. Проверьте под `demo` чтение всех трёх и объясните через `_setup_related`.

## 14. Вопросы экспертного уровня

1. Базовый `_has_field_access` игнорирует `operation`. Вам нужно: продавцы **видят** `discount_limit`, а **меняют** только менеджеры. Напишите переопределение и перечислите все места ORM, где изменится поведение (`fields_get`, `write`, `create` с `default_*`, …). Что увидит веб-клиент и почему это достаточно или недостаточно безопасно?
2. На модели `x.employee` есть закрытое `salary` (`groups='base.group_system'`), а на модели `x.contract` — нехранимое `salary_rel = fields.Float(related='employee_id.salary', groups='base.group_user')`. Пройдите по коду `env['x.contract'].search_count([('salary_rel', '>', 5000)])` от имени обычного пользователя: `_search_related` (`any` или `any!` — от чего зависит?), `DomainCondition._to_sql`, `_check_field_access`. Будет ли `AccessError` или поиск раскроет зарплату? Ответ подтвердите в shell.
3. Хранимое `margin = fields.Float(compute='_compute_margin', store=True)` зависит от `cost_price` (`groups='base.group_system'`), `groups` на `margin` нет. Опишите, кто и что видит, и почему это утечка. Почему с `related='product_id.cost_price', store=True` такой утечки бы не было, а с `related=..., groups='base.group_user'` — была бы?
4. Вы переопределили `_has_field_access` так, что доступ к `note` зависит от `self.state` (записи). Почему в `fields_get`, `_fetch_field` и `_determine_fields_to_fetch(None)` такой код ведёт себя иначе, чем в `Field.__get__`? Какие последствия для prefetch и для `read()` без списка полей?
5. Почему ядро для `read(fields)` на **пустом** recordset специально вызывает `_determine_fields_to_fetch`, а для `search_fetch` с пустым запросом — тоже (`if not self.env.su: self._determine_fields_to_fetch(field_names)`)? Какой канал утечки информации закрывают эти две строки?
