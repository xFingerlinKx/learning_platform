---
title: Наследование view — mode primary/extension, _get_combined_archs, _combine
slug: view-inheritance-primary-extension
direction: odoo-technical
module: frontend
order: 10
level: advanced
kind: lesson
est_minutes: 22
summary: 'Как Odoo собирает наследуемые view: режимы primary и extension, _get_combined_archs, _combine и apply_inheritance_specs с xpath.'
outcomes:
- 'Шаг 1. Данные: inherit_id, mode, priority, active'
- 'Шаг 2. Запрос view: от get_view до _get_combined_arch'
- 'Шаг 3. Какие view участвуют: _get_combined_archs и рекурсивный SQL'
- 'Шаг 4. _combine: порядок обхода дерева'
prerequisites: []
tags:
- views
- inheritance
- xpath
- qweb
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
status: published
updated: 2026-12-27
lang: ru
---

::: note
**Модуль 8 · Урок 41 (старт модуля)** · \~20–25 минут чтения · модуль 8 «QWeb, ассеты, OWL, patch, сервисы». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/addons/base/models/ir_ui_view.py`, `odoo/tools/template_inheritance.py`, `odoo/tools/convert.py`. Номера строк даны по коммиту `88d9e5df` (19.12.2026, 22:07 по Минску). Что выведено только из чтения кода и не проверено запуском — отмечено прямо.
:::

::: tip
Теория модулей 1–7 закрыта, стартует Фаза 3 (фронтенд). Любой фронтенд Odoo начинается на сервере: XML-архитектура view собирается из цепочки наследования, и только потом уходит в браузер (`get_views` → `get_view`). Поэтому М8 открываем серверной механикой `ir.ui.view`; в уроке 42 будет «клиентский» брат этого механизма — `t-inherit` / `t-inherit-mode` в OWL-шаблонах ассетов (`assetsbundle.py`). Заодно это повтор темы «registry и кэши»: кэш `templates` — registry-кэш, а не кэш окружения.
:::

## Зачем это знать в реальных проектах

Почти каждая доработка Odoo — это `<record model="ir.ui.view">` с `inherit_id`. В больших проектах типовые боли одни и те же:

1. **«Мой xpath перестал находить узел после обновления модуля»** — порядок применения расширений определяется не «порядком установки модулей», а `priority` и `id`, плюс обходом в глубину. Не зная алгоритма, вы не объясните, почему чужое расширение сработало раньше вашего.
2. **«Я поставил view с `mode="primary"`, и форма модели сменилась у всех»** — `primary` с низким `priority` становится *default*-view для пары (модель, тип).
3. **Ошибка при установке модуля** «Element … cannot be located in parent view» — откуда она берётся, на каком шаге, и почему падает не только ваше view, но иногда и чужие.
4. **«Изменил arch прямо в БД, а в интерфейсе по-старому»** — кэш `templates` и когда он сбрасывается.
5. **Хрупкие селекторы**: `//field[@name='x']` находит *первое* совпадение, а не «единственное»; а `@class=` вообще предупреждается кодом как error-prone.

---

## Шаг 1. Данные: `inherit_id`, `mode`, `priority`, `active`

В `class IrUiView` (`ir_ui_view.py:139`) наследование описывают поля:

- `inherit_id` / `inherit_children_ids` — родитель и дети (`:170` — обратная сторона);
- `priority = fields.Integer(string='Sequence', default=16, required=True)` (`:148`);
- `active` — «если False, view сейчас **не расширяет** родителя, но может быть включён» (`:193–200`);
- `group_ids` — доступ к view по группам (`:176`);
- `mode` (`:177–190`).

Документация поля `mode` прямо в коде — лучшее определение:

```py
mode = fields.Selection([('primary', "Base view"), ('extension', "Extension View")],
                        string="View inheritance mode", default='primary', required=True,
                        help="""Only applies if this view inherits from an other one (inherit_id is not False/Null).

* if extension (default), if this view is requested the closest primary view
is looked up (via inherit_id), then all views inheriting from it with this
view's model are applied
* if primary, the closest primary view is fully resolved (even if it uses a
different model than this one), then this view's inheritance specs
(<xpath/>) are applied, and the result is used as if it were this view's
actual arch.
""")
```

Разберём по-человечески:

- **extension** — «дописка» к родителю. Сама по себе не показывается: запросив её, вы получите *корневое* view со всеми расширениями.
- **primary** с `inherit_id` — «клон с правками»: родитель собирается целиком, затем применяются спеки primary-view, и результат ведёт себя как самостоятельная view (в том числе может быть другой модели).

Как выбирается значение по умолчанию — `_compute_defaults` (`:564–569`), вызывается из `create` (`:595`):

```py
def _compute_defaults(self, values):
    if 'inherit_id' in values:
        # Do not automatically change the mode if the view already has an inherit_id,
        # and the user change it to another.
        if not values['inherit_id'] or all(not view.inherit_id for view in self):
            values.setdefault('mode', 'extension' if values['inherit_id'] else 'primary')
    return values
```

Заметьте: поле `mode` имеет `default='primary'`, но при создании записи **с** `inherit_id` через ORM `setdefault` ставит `extension`. В XML-данных (`<record>`) вы получаете то же самое; чтобы получить primary-наследника, `mode` нужно указать явно.

::: warning
Выбор default-view для пары (модель, тип): `default_view` (`:695`) ищет `_get_default_view_domain` (`:707`) — `model = ... AND type = ... AND mode = 'primary'` — и берёт `limit=1` (по порядку сортировки модели, то есть по `priority`, затем `id`). Docstring говорит: «primary view with the lowest priority». Значит, primary-наследник с `priority` ниже 16 может «угнать» основную форму модели. Это вывод из чтения кода; проверьте в практике.
:::

---

## Шаг 2. Запрос view: от `get_view` до `_get_combined_arch`

Цепочка вызова (все — в `ir_ui_view.py`, класс `Base`, расширение любой модели):

1. `get_view` (`:3159`) → `_get_view_cache` (`:3112`, кэшируется — см. шаг 6);
2. `_get_view_cache` вызывает `self._get_view(...)` (`:2999`) и затем `_get_view_postprocessed`;
3. `_get_view` работает под `sudo()` (`IrUiView = self.env['ir.ui.view'].sudo()`), и:

```py
# <view_type>_view_ref in context can be used to override the default view
view_ref_key = view_type + '_view_ref'
...
    if not view_id:
        # otherwise try to find the lowest priority matching ir.ui.view
        view_id = IrUiView.default_view(self._name, view_type)

if view_id:
    # read the view with inherited views applied
    view = IrUiView.browse(view_id)
    arch = view._get_combined_arch()
else:
    # fallback on default views methods if no ir.ui.view could be found
    view = IrUiView.browse()
    try:
        arch = getattr(self, '_get_default_%s_view' % view_type)()
    except AttributeError:
        raise UserError(_("No default view of type '%s' could be found!", view_type))
```

Три источника выбора: явный `view_id`, ключ `{тип}_view_ref` в контексте (`form_view_ref='module.xmlid'`; без точки в xmlid — только warning, ref игнорируется) и `default_view`. Если view нет вообще — запасной `_get_default_form_view()` и т. п. Всё остальное — в `_get_combined_arch`.

---

## Шаг 3. Какие view участвуют: `_get_combined_archs` и рекурсивный SQL

`_get_combined_archs` (`:1057`) для каждого запрошенного view сначала **поднимается вверх по `inherit_id` до корня** (`:1063`):

```py
for root in self:
    parented.append(view_ids := [])
    while True:
        view_ids.append(root.id)
        if not root.inherit_id:
            roots += root
            break
        root = root.inherit_id
```

Важно: подъём идёт через *любой* `inherit_id`, не останавливаясь на primary. Корень — это view без родителя. Список `parented` — «цепочка» запрошенного view; она пригодится ниже.

Потом одним запросом читаются **все** нужные потомки — `_get_inheriting_views` (`:730`), рекурсивный CTE (`:749–764`):

```sql
WITH RECURSIVE ir_ui_view_inherits AS (
    SELECT ir_ui_view.id, ...
    FROM ir_ui_view
    WHERE id IN %(ids)s AND (%(where_clause)s)
UNION
    SELECT ir_ui_view.id, ...
    FROM ir_ui_view
    INNER JOIN ir_ui_view_inherits parent ON parent.id = ir_ui_view.inherit_id
    WHERE coalesce(ir_ui_view.model, '') = coalesce(parent.model, '')
          AND ir_ui_view.mode = 'extension'
          AND (%(where_clause)s)
)
SELECT v.id, ...
FROM ir_ui_view_inherits as v
ORDER BY v.priority, v.id
```

Что здесь происходит (`where_clause` — это домен `active = True` из `_get_inheriting_views_domain`, `:714`):

- **Стартовое множество** — сами view из цепочки (`ids`), если они активны.
- **Рекурсия** добавляет только детей с `mode = 'extension'`, у которых **та же `model`**, что у родителя, и которые активны. Primary-дети по рекурсии *не* добавляются — они попадают в результат лишь потому, что уже лежат в стартовом множестве (в цепочке запрошенного view). По чтению кода это объясняет, почему primary-клон не «протекает» в сборку родителя.
- **Порядок** `ORDER BY v.priority, v.id`. Комментарий в коде (`:769–775`): `priority` — произвольное число, чтобы «решить dependency hell» (view Studio получают 99 и применяются последними), а `id` — порядок вставки в БД: базовые view раньше, чем из `stock`.

Ниже (`:1094–1101`) из плоского списка строится иерархия:

```py
children_views = collections.defaultdict(list)
for view in all_tree_views:
    children_views[view.inherit_id].append(view)

def get_hierarchy(root, parented_ids, _hierarchy=None):
    if _hierarchy is None:
        _hierarchy = collections.defaultdict(list)
    _hierarchy[root.inherit_id].append(root)
    for child in children_views[root]:
        if child.id in parented_ids or child.mode != 'primary':
            get_hierarchy(child, parented_ids, _hierarchy)
    return _hierarchy
```

Условие `child.id in parented_ids or child.mode != 'primary'`: extension берём всегда, а primary-ребёнка — только если он лежит в цепочке *этого* запрошенного view. (Мой вывод: условие нужно для батча, когда в `self` несколько view и в общий список попали primary-клоны соседей. В одиночном запросе эти primary уже отфильтрованы SQL.)

Отдельно: перед этим на `:1084` при установке/обновлении модулей (`self.pool._init`) список режется `_filter_loaded_views` — используются только view из уже загруженных модулей и view из `check_view_ids`. Это защита от применения расширений модуля, который ещё не обновлён.

---

## Шаг 4. `_combine`: порядок обхода дерева

`_combine` (`:976`) вызывается у корня (`assert self.mode == 'primary'` — корень всегда primary, т. к. у него нет родителя). Ядро (`:1021–1051`):

```py
combined_arch = etree.fromstring(self.arch)
...
queue = collections.deque(sorted(hierarchy[self], key=lambda v: v.mode))
tree_cut_off_view = self.env.context.get("ir_ui_view_tree_cut_off_view")
while queue:
    view = queue.popleft()
    if view == tree_cut_off_view:
        break
    arch = etree.fromstring(view.arch or '<data/>')
    if view.env.context.get('inherit_branding'):
        view.inherit_branding(arch)
    self._add_validation_flag(combined_arch, view, arch)
    combined_arch = view.apply_inheritance_specs(combined_arch, arch)

    for child_view in reversed(hierarchy[view]):
        if child_view.mode == 'primary':
            queue.append(child_view)
        else:
            queue.appendleft(child_view)
```

Построчно:

- `queue = deque(sorted(hierarchy[self], key=lambda v: v.mode))` — дети корня. Сортировка по строке `mode`: `'extension' < 'primary'` (по алфавиту), то есть **extension идут раньше primary**; внутри группы порядок сохраняется (сортировка стабильна), а он уже `priority, id` из SQL.
- `view = queue.popleft()` → применяем спеки view к накопленному `combined_arch`.
- Дети применённого view кладутся так: **extension — `appendleft`** (в начало: обход в глубину, дети расширения применяются сразу после него, до его братьев), **primary — `append`** (в конец: «после всех расширений»). `reversed(...)` нужен, чтобы при `appendleft` исходный порядок детей сохранился.
- `ir_ui_view_tree_cut_off_view` — контекст, по которому обход обрывается на указанном view (кто его выставляет в Odoo 19, я в этом уроке не проверял).

Пример из комментариев в коде и его применение к нашему кейсу: корень B, дети по SQL-порядку E3 (priority 10), E1 (16), P (primary), у E1 — ребёнок E2, у P — ребёнок P1. Порядок применения: **E3, E1, E2, P, P1**. Если запросить не P, а E1, то цепочка = \[E1, B\], P в неё не входит, и применятся только E3, E1, E2.

---

## Шаг 5. `locate_node` и `apply_inheritance_specs`

Метод `apply_inheritance_specs` модели (`ir_ui_view.py:950`) — тонкая обёртка; настоящая работа в `odoo/tools/template_inheritance.py`, которая общая для view и QWeb-шаблонов. Ошибка `ValueError` оттуда превращается в `_raise_view_error` с указанием view и узла.

**5.1. Как находится узел** — `locate_node` (`template_inheritance.py:71–106`):

```py
if spec.tag == 'xpath':
    expr = spec.get('expr')
    if expr is None:
        raise ValidationError(_lt("Missing 'expr' attribute in xpath specification"))
    try:
        xPath = etree.ETXPath(expr)
    except etree.XPathSyntaxError as e:
        raise ValidationError(_lt("Invalid Expression while parsing xpath “%s”", expr)) from e
    nodes = xPath(arch)
    return nodes[0] if nodes else None
elif spec.tag == 'field':
    # Only compare the field name: a field can be only once in a given view
    # at a given level (and for multilevel expressions, we should use xpath
    # inheritance spec anyway).
    for node in arch.iter('field'):
        if node.get('name') == spec.get('name'):
            return node
    return None

for node in arch.iter(spec.tag):
    if all(node.get(attr) == spec.get(attr) for attr in spec.attrib if attr != 'position'):
        return node
return None
```

Три режима поиска:

- `<xpath expr=...>` — вычисляется XPath и берётся **только первый** найденный узел (`nodes[0]`). Три совпадения? Изменится одно, первое в порядке документа, остальные молча останутся.
- `<field name="x">` — ищется первое `field` с этим именем **в любом месте дерева** (`arch.iter`); комментарий оправдывает это тем, что поле «может быть в view один раз на уровне».
- Любой другой тег (`<group string="Foo">`, `<page name="x">`) — ищется первый узел с тем же тегом, у которого **совпадают все атрибуты спеки** (кроме `position`).

Функция `hasclass('a','b')` для XPath регистрируется в `ir_ui_view.py:80` и `:133` (`xpath_utils['hasclass'] = _hasclass`), а `_valid_inheritance` (`:405–425`) пишет предупреждение, если вы используете `@class=` / `contains(@class` (регулярка `WRONGCLASS`, `:136`), и **запрещает** переводимые атрибуты (`TRANSLATED_ATTRS`) в селекторе — иначе расширение ломалось бы при смене языка.

**5.2. Цикл применения** (`template_inheritance.py:149–160`):

```py
while len(specs):
    spec = specs.pop(0)
    if isinstance(spec, SKIPPED_ELEMENT_TYPES):
        continue
    if spec.tag == 'data':
        specs += [c for c in spec]
        continue
    pre_locate(spec)
    node = locate_node(source, spec)
    if node is not None:
        pos = spec.get('position', 'inside')
        if pos == 'replace':
        ...
```

- Комментарии и PI пропускаются; `<data>` «раскрывается» — его дети добавляются в хвост очереди.
- Если узел не найден, ветка `else` (`:335–344`) формирует сообщение `"Element '<tag attrs>' cannot be located in parent view"` и бросает `ValueError`.
- **Позиция по умолчанию — `inside`** (`:159`).

**5.3. Позиции**:

- `inside` (`:312`) — вставка в конец содержимого узла через временный `sentinel`, который потом удаляется (хитрость, чтобы корректно обработать `text`/`tail` и пробелы — `add_stripped_items_before`, `:23`).
- `after` (`:319`) / `before` (`:329`) — вставка рядом.
- `replace` (`:160`): `mode="outer"` (по умолчанию) заменяет узел целиком; в содержимом спеки текст `$0` заменяется **копией старого узла** (`copy.deepcopy(node)`, `:163–172`) — так можно «обернуть» исходный узел. Если заменяется *корень* (`node.getparent() is None`, `:173`), новым корнем становится первый не-комментарий потомок спеки, а `t-name` корня сохраняется (`:184–186`). `mode="inner"` (`:214`) заменяет только содержимое, оставляя узел; с помощью `sentinel` существующие дети можно «переехать» внутрь нового содержимого через `position="move"`. Любое другое значение `mode` → `ValueError("Invalid mode attribute")`.
- `move` — не самостоятельная позиция верхнего уровня, а **маркер для детей** спеки: `extract(child)` находит узел, вырезает его (`remove_element`) и вставляет на новое место. Внутри `extract` проверяется, что у move-узла нет детей.
- Любая другая `position` → `ValueError("Invalid position attribute: '%s'")` (`:332–333`).

**5.4. `position="attributes"`** (`:235–311`). Дети спеки — только `<attribute name="...">`. Допустимые ключи: `name`, `add`, `remove`, `separator` и `data-oe-*`, остальные — `ValueError`. Ключевой кусок для python-атрибутов (`PYTHON_ATTRIBUTES = {'readonly', 'required', 'invisible', 'column_invisible', 't-if', 't-elif'}`, `:20`, а также `decoration-*`):

```py
if attribute in PYTHON_ATTRIBUTES or attribute.startswith('decoration-'):
    # attribute containing a python expression
    separator = separator.strip()
    if separator not in ('and', 'or'):
        raise ValueError(_lt(
            "Invalid separator %(separator)s for python expression %(expression)s; "
            "valid values are 'and' and 'or'",
            separator=repr(separator), expression=repr(attribute),
        ))
    ...
    if add:
        value = f"({value}) {separator} ({add})" if value else add
```

Идея: `<attribute name="invisible" add="state == 'done'" separator="or"/>` превращает прежнее выражение `X` в `(X) or (state == 'done')`. Не-python атрибуты (`class` и т. п.) работают по-другому: значение режется по `separator` (по умолчанию `,`; `separator=" "` — по пробелам), из списка убираются элементы из `remove`, добавляются `add`. В конце (`:308–311`): **пустое значение удаляет атрибут**.

Наблюдение *по чтению кода, не проверено запуском*: для python-атрибутов с `add`/`remove` без `separator` выражение `separator.strip()` получит `None` — вы должны увидеть `AttributeError`, а не «красивый» `ValueError`. Проверьте в практическом задании.

---

## Шаг 6. Проверка при записи и кэш `templates`

**Валидация.** `create` заканчивается строкой (`:640–642`):

```py
self.env.registry.clear_cache('templates')
result = super().create(vals_list)
result.with_context(ir_ui_view_partial_validation=True)._check_xml()
return result
```

`_check_xml` (`:427`) для каждого view: проверяет `_valid_inheritance` (если есть `inherit_id`), затем **реально собирает** `view._get_combined_arch()`. Именно здесь «cannot be located in parent view» превращается в ошибку при установке модуля или сохранении view: любое исключение внутри `_check_xml` откатывает транзакцию (комментарий в начале метода). Дальше (`:444–476`) идёт проверка **sibling primary views**: поднимаемся до ближайшего primary-корня, собираем все primary-дети в поддереве и вызываем `sibling_primary_views._get_combined_archs()` — то есть ваше расширение проверяется ещё и на то, что оно не ломает primary-клоны, построенные поверх того же родителя. Этой проверки можно избежать контекстом `_skip_primary_extensions_check` (используется при апгрейдах, чтобы не помечать слишком много view сломанными).

**Кэш.** `_get_view_cache` (`:3107–3112`):

```py
@api.model
@tools.conditional(
    'xml' not in config['dev_mode'],
    tools.ormcache('self._get_view_cache_key(view_id, view_type, **options)', cache='templates'),
)
def _get_view_cache(self, view_id=None, view_type='form', **options):
```

- Кэш — `ormcache` в *registry*-кэше с именем `templates` (не кэш Environment/транзакции!). Ключ из `_get_view_cache_key` (`:3085`): `(view_id, view_type, mobile, lang)` + все пары контекста, оканчивающиеся на `_view_ref`.
- С `--dev=xml` кэш выключен (декоратор `conditional`).
- `create`, `write` и `unlink` view вызывают `self.env.registry.clear_cache('templates')` (`:641`, `:658`, `:678`). Если вы меняете `arch_db` прямым SQL, ни один из этих хуков не сработает, и интерфейс продолжит отдавать старое до перезапуска/сброса (вывод из кода, проверьте в практике).
- В `get_view` поверх кэшированного результата накладываются вещи, зависящие от пользователя: `_postprocess_access_rights` и `_postprocess_debug` (`:3190–3194`). Сам кэшированный `arch` — «для всех групп» (см. docstring `_get_view_cache`).

**XML-шаблоны и `<template>`.** Тег `<template>` в data-файлах — просто сахар: `_tag_template` (`convert.py:473`) превращает его в `<record model="ir.ui.view">` с `type="qweb"`. Если есть `inherit_id`, корень становится `<data>`; при `primary="True"` в arch добавляется `<xpath expr="." position="attributes"><attribute name="t-name">…</attribute></xpath>` и ставится `mode='primary'` (`:531–538`) — «псевдо-клонирование» QWeb-шаблона под новым именем.

---

## Короткая выжимка ключевых механик

1. Выбор view: явный id → `{type}_view_ref` → `default_view` (primary с наименьшим `priority`, потом `id`) → `_get_default_*_view`.
2. Сборка: подъём к корню по `inherit_id` → один рекурсивный SQL (только active, только extension той же модели, плюс сама цепочка) → `get_hierarchy` → `_combine`.
3. Порядок: extension раньше primary; внутри — `priority, id`; дети extension применяются сразу (DFS), primary-дети — после всех расширений.
4. `locate_node`: xpath → **первый** узел; `field` → по имени; иначе — тег + совпадение всех атрибутов.
5. Позиции: `inside` (умолчание), `before`, `after`, `replace` (`outer`/`inner`, `$0`), `attributes` (`add`/`remove`/`separator`), `move` для детей.
6. `_check_xml` при `create`/`write` реально собирает arch (и primary-соседей); ошибка → откат.
7. Кэш `templates` — registry-кэш; сбрасывается в `create/write/unlink`; выключен при `--dev=xml`.

---

## Практическое задание (локальный Odoo 19)

Нужна база с `base` (подойдёт любая). Запустите `odoo-bin shell -d test_db`. Всё делайте в одной сессии и в конце откатите: `env.cr.rollback()` (не вызывайте `commit`).

1. **Что реально участвует.**

```py
base = env.ref('base.view_partner_form')
for v in base._get_inheriting_views():
    print(v.id, v.priority, v.mode, v.active, v.xml_id)
```

Убедитесь: в списке есть и сам `base` (стартовое множество CTE), расширения идут по `(priority, id)`. Есть ли среди них primary-view?  
2. **Порядок применения.** Создайте два расширения с разным `priority` и маркерами:

```py
View = env['ir.ui.view']
def mk(name, prio, marker, parent=base, **kw):
    return View.create({
        'name': name, 'model': 'res.partner', 'inherit_id': parent.id, 'priority': prio,
        'arch': f'<data><xpath expr="//sheet" position="inside"><div class="{marker}"/></xpath></data>', **kw})
e_late = mk('x41 late', 50, 'x41_late')
e_early = mk('x41 early', 1, 'x41_early')
arch = base.get_combined_arch()
print(arch.index('x41_early') < arch.index('x41_late'))
```

Ожидание — `True`. Затем сделайте ребёнка `e_early` (`mk('x41 child', 99, 'x41_child', parent=e_early)`) и посмотрите, где в итоговом arch окажется маркер `x41_child`: после `x41_early` и *перед* `x41_late`? Совпало ли с вашим прогнозом по `appendleft`?  
3. **Primary-клон.** Создайте `p = mk('x41 primary', 16, 'x41_p', mode='primary')` и сравните `base.get_combined_arch()` с `p.get_combined_arch()`: где виден маркер `x41_p`? Затем выполните `View.default_view('res.partner', 'form')` и измените `priority` у `p` на 1 — что вернёт `default_view` теперь? Откатите `priority`.  
4. **Ошибки.** Создайте extension с `<xpath expr="//field[@name='no_such']" position="after">...` в блоке `try/except Exception as e: print(type(e), e)`. На каком шаге это падает (`create` → `_check_xml`)? Какой текст ошибки?  
5. **Атрибуты.** Создайте extension с `<attribute name="invisible" add="1 == 1"/>` **без** `separator` и посмотрите тип исключения (проверка наблюдения из шага 5.4). Повторите с `separator="or"` и убедитесь, что выражение стало `(старое) or (1 == 1)`.  
6. **Кэш.** Вызовите `env['res.partner'].get_view(base.id)` дважды и сравните время; затем `e_late.write({'active': False})` и снова `get_view` — исчез ли `x41_late`? Откройте код `write` (`:646`) и найдите, какая строка сбросила кэш.  
7. *(Опционально)* Запустите сервер с `--dev=xml` и убедитесь по логу/профайлеру, что `get_view` перестаёт кэшироваться.

---

## Экспертные вопросы

1. **Порядок применения.** Корень `B`; его дети: `E1` (extension, priority 16, id 20), `E3` (extension, priority 10, id 30), `P` (primary, priority 16, id 40); у `E1` ребёнок `E2` (extension, id 50); у `P` ребёнок `P1` (extension, id 60). В каком порядке применятся спеки при запросе `P`? А при запросе `E2`? Объясните оба ответа ссылками на `_get_combined_archs` (подъём к корню, `parented_ids`), CTE и очередь в `_combine`. Какой из вариантов поведёт себя иначе, если у `E3` поставить `active=False`?
2. **Первый узел и хрупкость.** Расширение А делает `<xpath expr="//field[@name='partner_id']" position="replace"/>`, расширение Б (применяется позже) пытается сделать `position="after"` на том же `//field[@name='partner_id']` — причём в форме это поле встречается дважды (основная часть и `<field name="line_ids"><list>`). Что произойдёт при установке обоих модулей? Какое исключение, из какой функции, и на каком шаге (`_check_xml`) это проявится? Как переписать селектор Б устойчиво?
3. **Primary-ловушка.** Разработчик создал view с `inherit_id=base.view_partner_form`, `mode='primary'` и `priority=1` «для отдельного меню». После обновления модуля у **всех** пользователей поменялась форма партнёра. Объясните, какая последовательность вызовов к этому привела (`_get_view` → `default_view` → `_get_default_view_domain`), и как это исправить, не меняя функциональности (подсказка: `{type}_view_ref` в контексте/actions и `priority`). Чем в этом смысле отличается тег `<template primary="True">` (`convert.py`)?
4. **Кэш и многопроцессность.** Приложение запущено в 4 воркерах. Вы в одном из них вызвали `view.write({'arch_db': ...})`. Как остальные 3 воркера узнают, что кэш `templates` устарел? Найдите в `odoo/orm/registry.py` (`clear_cache`, `signal_changes`, `check_signaling` — названия проверьте сами) и опишите путь. Что изменится, если то же обновление сделать прямым SQL `UPDATE ir_ui_view`? (Это связывает урок с М1/М2 — registry и кэши.)
5. **Атрибуты-выражения.** У базового поля `invisible="state != 'draft'"`. Расширение 1 добавляет `add="is_locked" separator="or"`, расширение 2 затем делает `remove="state != 'draft'" separator="or"`. Каким станет итоговое выражение (разберите ветки `remove`/`add` в `template_inheritance.py:267–292`)? Что будет, если `remove` совпадает со *всем* выражением, и что — если выражение после удаления окажется пустым (`:308–311`)? Почему разработчики советуют не править атрибуты через `replace` всего узла?

::: tip
Следующий урок — клиентская сторона наследования: `t-inherit` / `t-inherit-mode` в OWL-шаблонах и как `assetsbundle.py` собирает бандл шаблонов.
:::
