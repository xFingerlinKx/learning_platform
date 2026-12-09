---
title: Record rules — _compute_domain и _get_failing
slug: record-rules
direction: odoo-technical
module: security
order: 20
level: advanced
kind: lesson
est_minutes: 25
summary: 'Второй слой безопасности: ir.rule, eval-контекст, выбор правил в _get_rules, сборка домена в _compute_domain и текст AccessError через _get_failing.'
outcomes:
- Что лежит в ir.rule и какие правила выбирает _get_rules
- Что входит в eval-контекст правил и почему обычный context не участвует
- Как _compute_domain собирает итоговый домен и где он применяется
- Как _get_failing формирует текст AccessError
prerequisites: []
tags:
- security
- record-rules
- ir-rule
- domain
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/addons/base/models/ir_rule.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_rule.py
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
- title: odoo/orm/domains.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/domains.py
- title: odoo/orm/registry.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py
- title: odoo/addons/base/models/res_users.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/res_users.py
- title: odoo/addons/test_access_rights/tests/test_ir_rules.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/addons/test_access_rights/tests/test_ir_rules.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Второй урок модуля 4 «Безопасность». Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/addons/base/models/ir_rule.py`, `odoo/orm/models.py`, `odoo/orm/domains.py`, `odoo/orm/registry.py`, `odoo/addons/base/models/res_users.py`, плюс тесты `odoo/addons/test_access_rights/tests/test_ir_rules.py`. Номера строк — по состоянию ветки на момент подготовки урока (HEAD `639e8f5f`). Сегодняшний коммит ветки — несвязанный фикс в `partnership`; `ir_rule.py` совпадает с копией от 19.11.
:::

## 1. Тема и зачем она нужна

В [Урок 19: ir.model.access и check\_access](/directions/odoo-technical/lessons/ir-model-access-and-check-access/) мы разобрали первый слой: ACL на модель. Сегодня — второй: **record rules** (`ir.rule`). Это домен, который отвечает на вопрос «какие именно записи видны или доступны этому пользователю».

Два слоя легко перепутать в проде:

- ACL отказал — `AccessError` уже на пустом `browse()`, список вообще не открывается.
- ACL есть, а правило режет — список «просто короткий», форма чужой записи падает с `AccessError`, либо `create` проходит ACL и падает уже после INSERT.

Типичные поломки, которые как раз разбирает исходник:

- «Повесил правило только на группу Sales, остальные вдруг видят все заказы» — локальные правила **не** ограничивают тех, кто в эту группу не входит.
- «Пользователь написал запись и она исчезла» — `write` проверяет правила **до** изменения, а не после.
- «В правиле использовал `context.get(...)`, а оно не срабатывает» — домен правила вычисляется в отдельном eval-контексте, и обычный context в ключ кэша не входит.
- «Дочерняя модель с `_inherits` обходит ограничение родителя» — нет: `_compute_domain` подмешивает правила родителя через `any`.

## 2. Что лежит в `ir.rule`

Класс `IrRule` в `odoo/addons/base/models/ir_rule.py` (\~15–35):

```python
class IrRule(models.Model):
    _name = 'ir.rule'
    _description = 'Record Rule'
    _order = 'model_id DESC,id'
    _MODES = ('read', 'write', 'create', 'unlink')
    _allow_sudo_commands = False

    name = fields.Char()
    active = fields.Boolean(default=True, ...)
    model_id = fields.Many2one('ir.model', ..., required=True, ondelete="cascade")
    groups = fields.Many2many('res.groups', 'rule_group_rel', ...)
    domain_force = fields.Text(string='Domain')
    perm_read = fields.Boolean(string='Read', default=True)
    perm_write = fields.Boolean(string='Write', default=True)
    perm_create = fields.Boolean(string='Create', default=True)
    perm_unlink = fields.Boolean(string='Delete', default=True)

    _no_access_rights = models.Constraint(
        'CHECK (perm_read!=False or perm_write!=False or perm_create!=False or perm_unlink!=False)',
        "Rule must have at least one checked access right!",
    )
```

Важные детали уже из полей:

- `groups` — many2many, не одно поле, как `group_id` у ACL. Пустой набор групп означает **глобальное** правило. Поле так и называется `global`, но это ключевое слово Python, поэтому его вешают на класс в конце файла (\~276–279) как stored-compute `_compute_global`: `rule['global'] = not rule.groups`.
- `perm_*` по умолчанию все `True`. Правило можно сузить, например, только на `read`. Ограничение `_no_access_rights` запрещает правило «ни на одну операцию».
- `domain_force` — **текст**, который потом `safe_eval`. Пустой домен в `_compute_domain` становится `Domain.TRUE` (\~164): такое правило ничего не режет.
- Как и ACL, `_allow_sudo_commands = False`: саму таблицу правил нельзя крутить через `Command` в `sudo`.
- На саму модель `ir.rule` правила вешать нельзя: `_check_model_name` (\~58–62) поднимает `ValidationError`.

`_check_domain` (\~64–74) при сохранении активного правила прогоняет `safe_eval` и `Domain(...).validate(model)` — с несуществующим полем или синтаксической ошибкой запись не сохранится. Тест `test_domain_constrains` это фиксирует: `'A really bad domain!'`, `[(1, '!=', 1)]` и несуществующее поле падают, а `[(1, '=', 1)]` и `False` проходят.

## 3. Eval-контекст: `user`, компании и почему обычный `context` не участвует

Перед разбором домена стоит посмотреть, *в каком окружении* он вычисляется (`_eval_context`, \~37–51):

```python
@api.model
def _eval_context(self):
    # use an empty context for 'user' to make the domain evaluation
    # independent from the context
    return {
        'user': self.env.user.with_context({}),
        'company_ids': self.env.companies.ids,
        'company_id': self.env.company.id,
    }
```

В домене правила можно писать `user.id`, `user.company_id.id`, `company_id`, `company_ids`. Это стандартные переменные, не поля модели.

`user` специально берётся с **пустым** контекстом. Тест `test_no_context_in_ir_rules` как раз про это: у категории контекстный `only_media=True` прячет записи в обычном `search`, но то же самое в домене правила (`user.env[...].search([])` внутри `domain_force`) **не** сужает выборку `some_obj`. Иначе одно и то же правило давало бы разный результат в зависимости от того, из какого окна его вызвали.

Компании в eval-контексте — это `env.companies` / `env.company`, то есть то, что пользователь включил переключателем, а не «все компании, на которые есть право». Комментарий в docstring это подчёркивает: *filtered and trusted*.

## 4. Какие правила выбирает `_get_rules`

`_compute_domain` и `_get_failing` оба опираются на `_get_rules` (\~113–133):

```python
def _get_rules(self, model_name, mode='read'):
    if mode not in self._MODES:
        raise ValueError('Invalid mode: %r' % (mode,))

    if self.env.su:
        return self.browse(())

    sql = SQL("""
        SELECT r.id FROM ir_rule r
        JOIN ir_model m ON (r.model_id=m.id)
        WHERE m.model = %s AND r.active AND r.perm_%s
            AND (r.global OR r.id IN (
                SELECT rule_group_id FROM rule_group_rel rg
                WHERE rg.group_id IN %s
            ))
        ORDER BY r.id
    """, model_name, SQL(mode), tuple(self.env.user._get_group_ids()) or (None,))
    return self.browse(v for v, in self.env.execute_query(sql))
```

По строкам:

- Неизвестный `mode` — сразу `ValueError`, не SQL.
- **`env.su` обходит record rules целиком**: метод возвращает пустой recordset, домен не строится. Это согласуется с уроком 19 и с [Урок 7: Environment и Transaction — sudo, with\_user, with\_context и общий кэш транзакции](/directions/odoo-technical/lessons/environment-and-transaction/): `sudo()` ставит `su=True`.
- В SQL попадают только `active` правила с нужным `perm_*`. `SQL(mode)` подставляет уже проверенное имя колонки.
- Условие `r.global OR правило связано с группой пользователя`. Группы — снова `user._get_group_ids()`: явные **и implied** (`all_group_ids`, как в уроке 19). Если групп нет, подставляют `(None,)`, чтобы `IN` не сломался.

Следствие, которое часто пропускают: если для пользователя не нашлось ни одного глобального правила и ни одного группового (он не состоит в указанных группах) — `_get_rules` пустой. Дальше `_compute_domain` вернёт «пустой» домен, то есть ограничений нет. Правило «только для Sales» **не** прячет записи от бухгалтера: чтобы «остальные не видели ничего», нужно глобальное правило или правило на их группы.

## 5. Как `_compute_domain` собирает итоговый домен

Это центральный метод урока (\~135–173):

```python
@api.model
@tools.conditional(
    'xml' not in config['dev_mode'],
    tools.ormcache('self.env.uid', 'self.env.su', 'model_name', 'mode',
                   'tuple(self._compute_domain_context_values())'),
)
def _compute_domain(self, model_name: str, mode: str = "read") -> Domain:
    model = self.env[model_name]

    # add rules for parent models
    global_domains: list[Domain] = []
    for parent_model_name, parent_field_name in model._inherits.items():
        if not model._fields[parent_field_name].store:
            continue
        if domain := self._compute_domain(parent_model_name, mode):
            global_domains.append(Domain(parent_field_name, 'any', domain))

    rules = self._get_rules(model_name, mode=mode)
    if not rules:
        return Domain.AND(global_domains).optimize(model)

    eval_context = self._eval_context()
    user_groups = self.env.user.all_group_ids
    group_domains: list[Domain] = []
    for rule in rules.sudo():
        if rule.groups and not (rule.groups & user_groups):
            continue
        dom = Domain(safe_eval(rule.domain_force, eval_context)) if rule.domain_force else Domain.TRUE
        if rule.groups:
            group_domains.append(dom)
        else:
            global_domains.append(dom)

    if group_domains:
        global_domains.append(Domain.OR(group_domains))
    return Domain.AND(global_domains).optimize(model)
```

Разбор по шагам:

1. **Правила родителя при `_inherits`.** Для каждого *хранимого* родительского поля рекурсивно берётся домен родителя и добавляется как `Domain(parent_field_name, 'any', domain)`. Это не related и не копирование строк `ir.rule` на ребёнка: в SQL это подзапрос «родительская запись проходит свои правила». Тест `test_check_access_rule_with_inherits` проверяет, что и `search`, и `_filtered_access('read')` оставляют только ребёнка, чей `some_id` доступен. Нехранимое `_inherits`-поле пропускается.
2. **Нет своих правил** — возвращается только то, что накопилось от родителей (или «пустой» AND, то есть `Domain.TRUE`).
3. Правила читают через `rules.sudo()`, чтобы сам доступ к `ir.rule` не упёрся в ACL. Повторная проверка `rule.groups & user_groups` дублирует фильтр SQL, но уже на recordset `all_group_ids`.
4. **Сборка.** Глобальные домены складываются в один список; групповые копятся отдельно и в конце объединяются через `Domain.OR`, после чего этот OR тоже попадает в список глобальных. Итог: **все глобальные правила соединяются по И, все подходящие групповые — по ИЛИ, затем групповой блок по И с глобальными.**

`Domain.AND([])` даёт `Domain.TRUE` (у `DomainAnd` единица — `_TRUE_DOMAIN`). А у `Domain` в 19 `__bool__` специально сделан так, что **TRUE-домен ложный** (`odoo/orm/domains.py`, \~359–363): это совместимость со старым `if domain`, где пустой список `[]` был falsy. Поэтому в `_check_access` условие `if domain and (forbidden := ...)` **пропускает** проверку, когда правил нет или они выродились в TRUE.

### Кэш `_compute_domain`

Кэш стоит только если в `dev_mode` нет флага `xml`: `@tools.conditional('xml' not in config['dev_mode'], tools.ormcache(...))`. С `--dev=xml` домен пересчитывается каждый раз — иначе свежеперезагруженное правило из XML было бы не видно до сброса.

Ключ кэша: `uid`, `su`, `model_name`, `mode` и `tuple(self._compute_domain_context_values())`. `_compute_domain_keys` по умолчанию возвращает только `['allowed_company_ids']` (\~76–78); список можно расширить в наследнике. Значение из контекста, если это list, превращается в tuple (\~175–183). Обычные ключи вроде `lang` или `active_test` в кэш **не** входят — и в eval-контексте `user` их тоже нет.

`create` / `write` / `unlink` у `ir.rule` после `super` делают `flush_all()` и `registry.clear_cache()` без аргумента (\~185–206). В `registry.py` (\~1021–1024) вызов без имён чистит контейнер `'default'` — именно туда по умолчанию кладёт `ormcache`. Прямой SQL в `ir_rule`, минуя ORM, этот кэш не сбросит: поведение то же, что мы видели у ACL.

## 6. Где домен реально применяется

`_check_access` из [урока 19](/directions/odoo-technical/lessons/ir-model-access-and-check-access/) (\~4156–4162 в `odoo/orm/models.py`) уже мелькал. Напомню только слой правил:

```python
if any(self._ids):
    Rule = self.env['ir.rule']
    domain = Rule._compute_domain(self._name, operation)
    if domain and (forbidden := self - self.sudo().with_context(active_test=False).filtered_domain(domain)):
        return forbidden, functools.partial(Rule._make_access_error, operation, forbidden)
```

Домен накладывают в Python через `filtered_domain`, обязательно под `sudo()` и `active_test=False`: иначе проверка правил упёрлась бы в ACL или спрятала неактивные записи, и ошибка была бы неверной. Пустой recordset и «новые» id (`NewId`, у которых `any(self._ids)` ложно) этот блок не трогает.

`search` идёт другим путём — правилами в SQL, и только для операции `read`. Фрагмент `_search` (\~5370–5400):

```python
check_access = not (self.env.su or bypass_access)
if check_access:
    self.browse().check_access('read')

# ... пользовательский домен собирается в query ...

if check_access:
    self_sudo = self.sudo().with_context(active_test=False)
    sec_domain = self.env['ir.rule']._compute_domain(self._name, 'read')
    sec_domain = sec_domain.optimize_full(self_sudo)
    if sec_domain.is_false():
        return self.browse()._as_query()
    if not sec_domain.is_true():
        query.add_where(sec_domain._to_sql(self_sudo, self._table, query))
```

Сначала пустой `browse().check_access('read')` — только ACL, чтобы «нет права на модель» не маскировалось под пустой результат. Затем `sec_domain` добавляется в `WHERE`. `su` и `bypass_access` отключают оба слоя.

`fetch` (\~3800–3824) для stored-полей зовёт `_search([('id', 'in', self.ids)], active_test=False)` и, если какие-то id не вернулись, поднимает `ir.rule._make_access_error('read', forbidden)`. То есть чтение поля у запрещённой записи падает именно как record rule, а не как «поля нет в кэше».

### `create` и `write`: когда проверяют

Это стоит держать рядом:

- `create` (\~4645–4646) в начале: `self = self.browse(); self.check_access('create')` — только ACL, записей ещё нет.
- `create` (\~4957) в конце, уже после INSERT и ограничений: `records.check_access('create')` — теперь `any(self._ids)` истинно, срабатывают правила на `create`. Если домен «компания = текущая», а в vals попала чужая, ошибка будет здесь. Неперехваченное исключение откатит транзакцию вместе с INSERT.
- `write` (\~4384) и `unlink` (\~4209) вызывают `check_access` **один раз, в начале**, на текущем состоянии записей. Отдельной проверки «после изменения запись всё ещё проходит правило» в `write` нет. Можно изменить поля так, что запись перестанет удовлетворять своему же домену `write` или даже `read` — и следующий `write` (или `search`) её уже не возьмёт.

Many2many это тоже чувствуют: тест `test_many2many` показывает, что обычный пользователь в поле видит только разрешённые id (`_filtered_access` на чтении), а `Command.set` с запрещённой записью в vals падает, тогда как `Command.clear()` проходит.

## 7. `_get_failing` и текст `AccessError`

Когда `_check_access` решает отказать, он не сразу собирает сообщение: возвращает фабрику `Rule._make_access_error`. Уже внутри неё (\~208–268) вызывается `_get_failing` — это нужно для человекочитаемого «Blame the following rules» и подсказки про компанию, а не для самого решения «можно / нельзя».

```python
def _get_failing(self, for_records, mode='read'):
    Model = for_records.browse(()).sudo().with_context(active_test=False)
    eval_context = self._eval_context()
    all_rules = self._get_rules(Model._name, mode=mode).sudo()

    group_rules = all_rules.filtered(lambda r: r.groups and r.groups & self.env.user.all_group_ids)
    group_domains = Domain.OR(
        safe_eval(r.domain_force, eval_context) if r.domain_force else []
        for r in group_rules
    )
    if Model.search_count(group_domains & Domain('id', 'in', for_records.ids)) == len(for_records):
        group_rules = self.browse(())

    def is_failing(r, ids=for_records.ids):
        dom = Domain(safe_eval(r.domain_force, eval_context) if r.domain_force else [])
        return Model.search_count(dom & Domain('id', 'in', ids)) < len(ids)

    return all_rules.filtered(lambda r: r in group_rules or (not r.groups and is_failing(r))).with_user(self.env.user)
```

Логика другая, чем в `_compute_domain`, и это намеренно (см. docstring \~84–86):

- Групповые правила проверяются **пакетом**: если OR всех групповых доменов всё ещё отфильтровывает хотя бы одну запись, «проваливается» вся группа правил. Их перечислят все, даже если «виновато» одно.
- Глобальные проверяются **по одному**: в список попадает только то правило, которое само не покрывает все id. Глобальное `[(1, '=', 1)]` рядом с падающим `[('val', '=', 42)]` в ошибке не появится (`test_globals_any` в `test_feedback.py`).

Поиск идёт через `search_count` на пустой модели под `sudo()` + `active_test=False`. В конце recordset правил возвращают уже `with_user(self.env.user)`, чтобы не утекал `sudo`.

`_make_access_error` дополнительно:

- пишет в лог только первые 6 id (\~209);
- в обычном режиме (нет `base.group_no_one` или пользователь не внутренний) **не** показывает ни имена записей, ни имена правил — только модель и вежливый текст (\~253–254);
- в debug для внутреннего пользователя с `group_no_one` перечисляет до шести записей и имена провалившихся правил (\~255–260);
- если в `domain_force` хотя бы одного failing-правила встречается строка `'company_id'`, добавляется подсказка сменить компанию и, при необходимости, `exception.context['suggested_company']` (\~232–251);
- в самом конце зовёт `records.invalidate_recordset()` (\~262–263): `filtered_domain` и чтение `display_name` под `sudo()` насорили в кэш, его нельзя оставлять пользователю. Тест `test_ir_rule_cache_after_error` проверяет, что после `AccessError` на пачке записей чтение соседней запрещённой записи всё ещё падает, а не отдаёт значение из кэша.

## 8. Коротко: механика

- Record rules — домен на конкретные id; ACL — право на модель. В 19 оба слоя сходятся в `check_access`, а `search` вешает домен правил в SQL (только `read`).
- Глобальные правила соединяются по **И**, групповые, подходящие пользователю, — по **ИЛИ**, затем блок групп — по **И** с глобальными.
- Нет подходящих правил — нет ограничения (при живом ACL). Правило только на чужую группу вас не прячет.
- `env.su` обходит правила ещё в `_get_rules`.
- Домен считается в `{user, company_id, company_ids}`; у `user` пустой context. В ключе кэша из контекста по умолчанию только `allowed_company_ids`.
- `_inherits` подмешивает домен родителя как `parent_field any ...`, но только если поле хранимое.
- `create` проверяет правила после INSERT; `write` / `unlink` — только до изменения.
- `_get_failing` нужен для текста ошибки, не для решения «можно / нельзя». Групповые правила в ошибке падают пакетом, глобальные — по одному.

## 9. Практическое задание (локальный Odoo 19, `odoo-bin shell`)

Работайте на копии базы, не на проде. Правила в UI лучше не менять: достаточно чтения и `with_user`. Если что-то всё-таки писали, в конце `env.cr.rollback()`.

1. **Посмотрите правила модели глазами исходника.** Например, для `res.partner`:

```python
Rule = env['ir.rule']
rows = Rule.sudo().search([('model_id.model', '=', 'res.partner')])
for r in rows:
    print(r.active, r['global'], [g.name for g in r.groups],
          r.perm_read, r.perm_write, r.perm_create, r.perm_unlink)
    print('   ', r.name, '::', r.domain_force)
```

Какие из них глобальные? Какие сработают для `env.user._get_group_ids()` при `mode='read'`?

2. **Соберите домен так, как это делает фреймворк.** Под обычным внутренним пользователем (не суперпользователь) и под `sudo()`:

```python
uenv = env(user=UID)
Rule = uenv['ir.rule']
print('user read ', Rule._compute_domain('res.partner', 'read'))
print('user write', Rule._compute_domain('res.partner', 'write'))
print('sudo read ', Rule.sudo()._compute_domain('res.partner', 'read'))
print('rules', Rule._get_rules('res.partner', 'read'))
```

Почему `sudo`-домен пустой/TRUE? Совпадает ли набор `_get_rules` с теми строками из пункта 1, которые вы ожидали?

3. **`search` vs проверка конкретной записи.** Возьмите партнёра, который *не* должен быть виден этому пользователю (часто это партнёр другой компании, если включена мультикомпания), и сравните:

```python
Partner = uenv['res.partner']
print('search', Partner.search([('id', '=', REC_ID)]))
rec = env['res.partner'].browse(REC_ID).with_user(UID)  # id известен, search не нужен
print('has_access read', rec.has_access('read'))
try:
    rec.check_access('read')
except Exception as e:
    print(type(e).__name__, e)
    print('failing', uenv['ir.rule']._get_failing(rec, mode='read').mapped('name'))
```

Если такого id нет, достаточно сравнить `Partner.search([], limit=20)` и `Partner.sudo().search([], limit=20)`: чем списки отличаются и какой домен это объясняет.

4. **Откройте исходник `write` и `create`.** В `odoo/orm/models.py` найдите единственный `check_access('write')` около 4384 и два вызова в `create` (4646 и 4957). Устно объясните, почему «записать запись за пределы своего домена» возможно, а «создать запись вне домена `create`» — обычно нет.

## 10. Вопросы уровня эксперта

1. У модели одно глобальное правило `[('company_id', 'in', company_ids)]` и одно групповое правило на Sales: `[('user_id', '=', user.id)]`. Что увидит менеджер из Sales? Что увидит бухгалтер, у которого нет группы Sales, но есть ACL на чтение? Как изменится ответ, если групповое правило сделать глобальным?
2. В домене правила написали `[('type', '=', user.env.context.get('only_media') and 'media' or 'food')]`. Пользователь вызывает `search` с `with_context(only_media=True)` и без него. Может ли результат различаться? Опишите путь через `_eval_context`, ключ `ormcache` и тест `test_no_context_in_ir_rules`. Что *специально* попадает в ключ кэша и зачем?
3. `write` проверяет `check_access('write')` только в начале. Приведите ситуацию, в которой первый `write` проходит, а повторный `write` той же записи тем же пользователем уже поднимает `AccessError`. Почему в `create` симметричная дыра закрыта вторым вызовом после INSERT?
4. У ребёнка `_inherits = {'parent.model': 'parent_id'}`, поле `parent_id` хранимое. На родителе есть глобальное правило. Почему `Child.search([])` под обычным пользователем не вернёт ребёнка, чей родитель правилу не удовлетворяет? Что было бы, если бы `parent_id` не был `store=True`? Какой оператор домена для этого использует `_compute_domain`?
5. `_check_access` уже знает запрещённые id через `filtered_domain`. Зачем тогда `_make_access_error` зовёт `_get_failing`? Почему при провале групповых правил в ошибке могут оказаться *все* групповые правила пользователя, а из глобальных — только часть? И зачем в конце `_make_access_error` делает `records.invalidate_recordset()`?
