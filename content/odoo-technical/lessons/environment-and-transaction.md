---
title: Environment и Transaction — sudo, with_user, with_context и общий кэш транзакции
slug: environment-and-transaction
direction: odoo-technical
module: orm-core
order: 20
level: advanced
kind: lesson
est_minutes: 20
summary: 'Как устроены Environment и Transaction: интернирование окружений, env(...), sudo, with_user, with_context, общий кэш и его сброс при commit и rollback.'
outcomes:
- Почему Environment интернируется и как вычисляется env(...)
- Что именно меняют sudo, with_user, with_context и with_company
- 'Что общего у всех окружений одного курсора: Transaction и общий кэш'
- Как commit, rollback и savepoint влияют на кэш
prerequisites: []
tags:
- orm
- environment
- transaction
- sudo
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
- title: odoo/sql_db.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/sql_db.py
- title: odoo/orm/registry.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py
- title: odoo/tools/misc.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/misc.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/orm/environments.py`, `odoo/orm/models.py`, `odoo/orm/fields.py`, `odoo/sql_db.py`, `odoo/orm/registry.py`, `odoo/tools/misc.py`.
:::

## 1. Тема и зачем она нужна

В уроке 6 recordset разобрали на три слота: `env`, `_ids`, `_prefetch_ids`. Сегодня разбираем первый слот. `Environment` — это четвёрка `(cr, uid, context, su)`, а за ней стоит объект `Transaction`, где живут кэш, «грязные» поля и очередь пересчёта. Где это важно в реальных проектах:

- `sudo()`, `with_user()`, `with_context()` и `with_company()` не копируют данные. Они только находят или создают другое окружение. Если понимать, какое именно, понятно, почему `sudo()` внезапно «теряет» `default_*` ключи контекста.
- Кэш общий для всех окружений одного курсора. Поэтому значение, прочитанное через `sudo()`, видно и без него. Исключение — поля с `@api.depends_context`.
- `env.cr.commit()` в цикле крона не только фиксирует данные: он **полностью очищает кэш**. После этого любое чтение снова идёт в базу.
- `env.company` проверяет `allowed_company_ids` и может бросить `AccessError`. Но в режиме `su` проверки нет.

## 2. Environment — это интернированный объект

```python
# odoo/orm/environments.py
def __new__(cls, cr: BaseCursor, uid: int, context: dict, su: bool = False):
    assert isinstance(cr, BaseCursor)
    if uid == SUPERUSER_ID:
        su = True

    # determine transaction object
    transaction = cr.transaction
    if transaction is None:
        transaction = cr.transaction = Transaction(Registry(cr.dbname))

    # if env already exists, return it
    for env in transaction.envs:
        if env.cr is cr and env.uid == uid and env.su == su and env.context == context:
            return env

    # otherwise create environment, and add it in the set
    self = object.__new__(cls)
    self.cr, self.uid, self.su = cr, uid, su
    self.context = frozendict(context)
    self.transaction = transaction

    transaction.envs.add(self)
    # the default transaction's environment is the first one with a valid uid
    if transaction.default_env is None and uid and isinstance(uid, int):
        transaction.default_env = self
    return self
```

Построчно:

- `uid == SUPERUSER_ID` (это `1`, пользователь `__system__`, см. `odoo/orm/utils.py`) **всегда** включает `su=True`. Нельзя получить окружение `uid=1` без режима суперпользователя.
- `Transaction` создаётся **лениво, при первом `Environment` на курсоре**. Комментарий в `BaseCursor.__init__` говорит, что его создаёт `registry.cursor()`. Но в 19.0 `Registry.cursor()` просто возвращает `self._db.cursor()`, а `Transaction` создаёт именно эта строка. Это пример того, что комментариям в исходниках не всегда можно верить.
- Поиск существующего окружения — **линейный перебор** `transaction.envs` со сравнением `context == context`. Если вы делаете `with_context(...)` с уникальным значением на каждой итерации (например, `with_context(line_id=line.id)`), каждая итерация создаёт новое окружение, а поиск становится всё дороже.
- `transaction.envs` — это `WeakSet` (поверх `OrderedSet`, см. `Transaction.__init__`): окружение живёт, пока на него кто-то ссылается.
- `context` хранится как `frozendict`. Его нельзя изменить: `__setitem__`, `update`, `pop` и т.д. бросают `NotImplementedError` (`odoo/tools/misc.py`).
- `default_env` — первое окружение с настоящим `uid`. Именно им `Transaction.flush()` сбрасывает изменения в базу.

Плюс два «запрета» в классе:

```python
def __setattr__(self, name: str, value: typing.Any) -> None:
    # once initialized, attributes are read-only
    if name in vars(self):
        raise AttributeError(f"Attribute {name!r} is read-only, call `env()` instead")
    return super().__setattr__(name, value)

def __eq__(self, other):
    return self is other
```

Атрибуты задаются один раз, а равенство окружений — это **идентичность** объектов. Это работает только потому, что `__new__` интернирует окружения: два «одинаковых» окружения на одном курсоре — один и тот же объект.

## 3. `env(...)`: как вычисляется новое окружение

```python
# odoo/orm/environments.py
def __call__(self, cr=None, user=None, context=None, su=None) -> Environment:
    cr = self.cr if cr is None else cr
    uid = self.uid if user is None else int(user)  # type: ignore
    if context is None:
        context = clean_context(self.context) if su and not self.su else self.context
    su = (user is None and self.su) if su is None else su
    return Environment(cr, uid, context, su)
```

*(Сигнатура сокращена: в исходнике у параметров есть аннотации типов и docstring.)*

Две неочевидные строки:

1. **Переход в `su` очищает контекст**, если контекст явно не передан. `clean_context` в `odoo/tools/misc.py` удаляет все ключи, начинающиеся с `default_`:

```python
def clean_context(context: dict[str, typing.Any]) -> dict[str, typing.Any]:
    """ This function take a dictionary and remove each entry with its key
    starting with ``default_``
    """
    return {k: v for k, v in context.items() if not k.startswith('default_')}
```

Логика понятна: `default_*` пришли от клиента и предназначены для одной формы. Не нужно, чтобы они «протекали» в записи, которые создаёт код в режиме суперпользователя (например, `default_type` при создании записей другой модели). Но если вы **рассчитываете** на `default_*` внутри `sudo().create(...)`, их не будет.

2. **Смена пользователя сбрасывает `su`**: `su = (user is None and self.su)`. Если `user` передан, а `su` нет, получится `su=False`. Единственное исключение — `uid=1`, для которого `__new__` снова включит `su`.

## 4. sudo, with\_user, with\_context, with\_company

Все четыре метода в `odoo/orm/models.py` заканчиваются одинаково: `with_env(self.env(...))`, а `with_env` сохраняет `_prefetch_ids`:

```python
def with_env(self, env: Environment) -> Self:
    return self.__class__(env, self._ids, self._prefetch_ids)

def sudo(self, flag: bool = True) -> Self:
    assert isinstance(flag, bool)
    if flag == self.env.su:
        return self
    return self.with_env(self.env(su=flag))

def with_user(self, user: BaseModel | IdType) -> Self:
    if not user:
        return self
    return self.with_env(self.env(user=user, su=False))
```

*(Docstring убраны.)*

- `sudo()` на уже `su`-recordset возвращает **тот же объект** `self`. `sudo(False)` выключает режим. `assert isinstance(flag, bool)` запрещает `sudo(1)`.
- `sudo()` = `env(su=True)` без контекста, значит срабатывает `clean_context` из раздела 3.
- `with_user(False)` / `with_user(env['res.users'])` **молча возвращает `self`** с текущим пользователем. Это ловушка: если `user` пустой из-за ошибки в данных, код продолжит работать от текущего пользователя (часто это `sudo` в контроллере).
- `with_user()` всегда `su=False` (кроме `uid=1`), и контекст **не** очищается.

```python
def with_context(self, ctx=None, /, **overrides) -> Self:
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
    return self.with_env(self.env(context=context))
```

- `with_context({}, ...)` **заменяет** контекст, но `allowed_company_ids` всё равно переносится. Убрать его можно только явно, например `with_context(allowed_company_ids=[])`.
- `force_company` в 19.0 больше не поддерживается, только `DeprecationWarning`. Если в старом коде кастомного модуля есть `with_context(force_company=...)`, после миграции он ничего не делает. Это стоит проверить grep'ом в каждом проекте, который переезжает на 19.
- `with_company(company)` ставит `company_id` первым в `allowed_company_ids` (копирует список, чтобы не трогать текущий контекст) и вызывает `with_context`. Если компания уже первая, возвращается `self`.

## 5. env.user, env.company, env.companies

```python
@functools.cached_property
def user(self) -> BaseModel:
    return self(su=True)['res.users'].browse(self.uid)

@functools.cached_property
def company(self) -> BaseModel:
    company_ids = self.context.get('allowed_company_ids', [])
    if company_ids:
        if not self.su:
            user_company_ids = self.user._get_company_ids()
            if set(company_ids) - set(user_company_ids):
                raise AccessError(self._("Access to unauthorized or invalid companies."))
        return self['res.company'].browse(company_ids[0])
    return self.user.company_id.with_env(self)
```

*(Docstring убраны.)*

- `env.user` **всегда в режиме суперпользователя**: `self(su=True)`. Поэтому `self.env.user.some_field` читается без проверки прав. А всё, что вы получите по цепочке (`env.user.partner_id.child_ids`), тоже будет в `su`. Отдать это в ответ контроллера — классическая утечка.
- Все свойства — `functools.cached_property`, то есть считаются один раз **на окружение**. Окружения интернированы, поэтому кэш свойства живёт столько же, сколько окружение. `Environment.clear()` и `Transaction.reset()` сбрасывают их через `reset_cached_properties`.
- `env.company` проверяет `allowed_company_ids` только при `not self.su`. В `sudo` можно подставить любую компанию: так задумано (межкомпанийные операции, это прямо написано в docstring), но это и дыра, если `allowed_company_ids` пришёл от клиента.
- Без `allowed_company_ids` `company` = главная компания пользователя, а `companies` = **все** компании пользователя (комментарий в коде объясняет, что это для «внеконтекстных» запросов вроде `/web/image`).

## 6. Transaction: что общее у всех окружений курсора

```python
class Transaction:
    """ A object holding ORM data structures for a transaction. """
    __slots__ = (
        '_Transaction__file_open_tmp_paths', 'cache',
        'default_env', 'envs', 'field_data', 'field_data_patches', 'field_dirty',
        'protected', 'registry', 'tocompute',
    )

    def __init__(self, registry: Registry):
        self.registry = registry
        # weak OrderedSet of environments
        self.envs = WeakSet[Environment]()
        self.envs.data = OrderedSet()  # type: ignore[attr-defined]
        # default environment (for flushing)
        self.default_env: Environment | None = None
        self.field_data = defaultdict["Field", typing.Any](dict)
        self.field_dirty = defaultdict["Field", OrderedSet["IdType"]](OrderedSet)
        self.field_data_patches = defaultdict["Field", defaultdict["IdType", list["IdType"]]](lambda: defaultdict(list))
        self.protected = StackMap["Field", OrderedSet["IdType"]]()
        self.tocompute = defaultdict["Field", OrderedSet["IdType"]](OrderedSet)
        self.cache = Cache(self)
```

*(Комментарии к полям сокращены.)*

| Структура | Что хранит | Кто пользуется |
| --- | --- | --- |
| `field_data` | `{field: {id: value}}` — сам кэш значений | `Field._get_cache` |
| `field_dirty` | `{field: ids}` — изменено в кэше, ещё не записано в БД | `flush_model`, `flush_all` |
| `field_data_patches` | id, которые надо добавить к x2many, когда их значение появится в кэше | x2many-поля |
| `protected` | `{field: ids}` — защищённые от пересчёта/инвалидации | `env.protecting()` |
| `tocompute` | `{field: ids}` — очередь пересчёта stored compute | `_recompute_all` (М3) |
| `cache` | `Cache` — «обратно совместимое представление кэша» | старый API |

В 19.0 сам кэш — это `field_data` транзакции, а класс `Cache` только обёртка над ним. Отсюда главное следствие: **`sudo()`, `with_user()`, `with_context()` не создают новый кэш**. Они читают и пишут в те же словари.

## 7. Где кэш всё-таки разделяется: depends\_context

```python
# odoo/orm/fields.py
def _get_cache_impl(self, env: Environment) -> MutableMapping[IdType, typing.Any]:
    cache = env.transaction.field_data[self]
    if self in env._field_depends_context:
        cache = cache.setdefault(env.cache_key(self), {})
    return cache
```

Для обычного поля кэш — `{id: value}`, общий для всех окружений. Для поля из `registry.field_depends_context` появляется ещё один уровень: `{cache_key: {id: value}}`. Ключ строит `Environment.cache_key`:

```python
def cache_key(self, field: Field) -> typing.Any:
    def get(key, get_context=self.context.get):
        if key == 'company':
            return self.company.id
        elif key == 'uid':
            return self.uid if field.compute_sudo else (self.uid, self.su)
        elif key == 'lang':
            return get_context('lang') or None
        elif key == 'active_test':
            return get_context('active_test', field.context.get('active_test', True))
        elif key.startswith('bin_size'):
            return bool(get_context(key))
        else:
            val = get_context(key)
            if type(val) is list:
                val = tuple(val)
            try:
                hash(val)
            except TypeError:
                raise TypeError(...) from None
            else:
                return val

    return tuple(get(key) for key in self.registry.field_depends_context[field])
```

*(Текст сообщения `TypeError` сокращён.)*

- `'company'` берёт `self.company.id`. Это **вызывает проверку `allowed_company_ids`** из раздела 5: чтение такого поля в окружении с «чужой» компанией бросит `AccessError`, даже если само поле безобидное.
- `'uid'` для поля с `compute_sudo=True` — только `uid`. Без него — пара `(uid, su)`: в `sudo` и без `sudo` значения кэшируются отдельно, потому что вычисляются с разными правами.
- Списки превращаются в кортежи, нехешируемые значения запрещены (`TypeError`). Если положить `dict` в ключ контекста, от которого зависит поле, получите ошибку.
- `Field._get_cache` дополнительно запоминает результат в `env._field_cache_memo`. Это `cached_property` окружения, и `Transaction.invalidate_field_data()` удаляет его у всех окружений.

## 8. commit, rollback и savepoint очищают кэш

```python
# odoo/sql_db.py, class Cursor
def commit(self) -> None:
    """ Perform an SQL `COMMIT` """
    self.flush()
    self._cnx.commit()
    self.clear()
    self._now = None
    self.prerollback.clear()
    self.postrollback.clear()
    self.postcommit.run()

def rollback(self) -> None:
    """ Perform an SQL `ROLLBACK` """
    self.clear()
    self.postcommit.clear()
    self.prerollback.run()
    self._cnx.rollback()
    self._now = None
    self.postrollback.run()
```

`BaseCursor.flush()` до 10 раз подряд вызывает `transaction.flush()` и `precommit.run()`, пока precommit-хуки не перестанут добавлять работу. `BaseCursor.clear()` вызывает `transaction.clear()`:

```python
def clear(self):
    """ Clear the caches and pending computations and updates in the transactions. """
    self.invalidate_field_data()
    self.field_data_patches.clear()
    self.field_dirty.clear()
    self.tocompute.clear()
    for env in self.envs:
        env.cr.cache.clear()
        break  # all envs of the transaction share the same cursor
```

Что это значит на практике:

- После `cr.commit()` кэш пуст. В кроне вида «`for batch in ...: process(batch); self.env.cr.commit()`» каждая следующая итерация перечитывает из базы всё, что читала раньше, включая поля `env.user` и `env.company`. Кэши уровня registry (`@ormcache`) при этом не очищаются: `commit` их не трогает.
- `rollback()` сначала очищает **ORM**-состояние (включая `field_dirty` и `tocompute`), а потом делает SQL `ROLLBACK`. Незаписанные изменения просто теряются, никакой ошибки не будет.
- `cr.savepoint()` по умолчанию возвращает `_FlushingSavepoint`:

```python
class _FlushingSavepoint(Savepoint):
    def __init__(self, cr: BaseCursor):
        cr.flush()
        super().__init__(cr)

    def rollback(self):
        assert isinstance(self._cr, BaseCursor)
        self._cr.clear()
        super().rollback()
```

При входе — flush (иначе изменения из кэша попадут в базу уже **после** точки сохранения, и откат их не затронет). При откате — `cr.clear()`, то есть **весь** кэш транзакции, а не только то, что менялось внутри savepoint. Каждая неудачная попытка в цикле `with cr.savepoint(): ...` стоит полной инвалидации кэша.

## 9. Ключевая механика коротко

- `Environment(cr, uid, context, su)` интернирован на транзакции: одинаковые параметры дают тот же объект, а `==` — это `is`.
- `uid=1` всегда `su=True`; переход в `su` без явного контекста удаляет `default_*`; смена пользователя сбрасывает `su`.
- `sudo()`, `with_user()`, `with_context()`, `with_company()` = `with_env(env(...))`, prefetch сохраняется, данные не копируются.
- `with_context` всегда переносит `allowed_company_ids`; `force_company` в 19.0 не работает.
- `env.user` всегда в `su`; `env.company` проверяет компании только без `su`.
- Кэш живёт в `Transaction.field_data` и общий для всех окружений курсора. Отдельный кэш по ключу контекста есть только у полей с `depends_context`.
- `commit`, `rollback` и откат `_FlushingSavepoint` полностью очищают ORM-кэш.

```text
flowchart LR
  CR["cursor cr"] --> TX["Transaction: field_data, field_dirty, tocompute, protected"]
  E1["env(uid=7)"] --> TX
  E2["env(uid=7, su=True)"] --> TX
  E3["env(uid=7, ctx lang=fr)"] --> TX
  TX --> FD["field_data[field]: id → value"]
  TX --> FDC["field_data[field с depends_context]: cache_key → id → value"]
```

## 10. Практическое задание (локальный Odoo 19, `odoo-bin shell -d <db>`)

1. **Интернирование.** Выполните `e1 = env(context=dict(env.context, x=1))` и `e2 = env(context=dict(env.context, x=1))`. Проверьте `e1 is e2`, `e1 == env`, `len(env.transaction.envs)`. Потом в цикле сделайте `for i in range(200): env['res.partner'].with_context(tmp=i)` и снова посмотрите `len(env.transaction.envs)`. Сразу после цикла и после `import gc; gc.collect()` — объясните разницу.
2. **sudo и default\_\*.** `P = env['res.partner'].with_context(default_comment='from ctx')`. Сравните `P.env.context`, `P.sudo().env.context`, `P.sudo().with_context(default_comment='x').env.context`. Создайте запись через `P.create({'name': 'A'})` и `P.sudo().create({'name': 'B'})` и посмотрите `comment` у обеих.
3. **with\_user и su.** `u = env.ref('base.user_demo')`. Выведите `(env.su, P.with_user(u).env.su, P.sudo().with_user(u).env.su, P.with_user(1).env.su)` и `P.with_user(env['res.users']).env.uid`.
4. **Общий кэш.** `p = env['res.partner'].search([], limit=1)`, прочитайте `p.name`. Затем проверьте `p.sudo()._fields['name']._get_cache(p.sudo().env) is p._fields['name']._get_cache(p.env)`. Повторите для поля с `depends_context` (например, найдите такое через `env.registry.field_depends_context`, выберите одно с ключом `'company'` или `'uid'`).
5. **commit очищает кэш.** Включите `--log-sql`. Прочитайте `p.name` дважды (второй раз без SQL), затем выполните `env.cr.commit()` и прочитайте ещё раз. Повторите с `with env.cr.savepoint(): p.name = 'tmp'; raise ValueError` внутри `try/except`, затем прочитайте `p.name` и `p.email`. Опишите, какие SELECT'ы появились и почему.
6. **Компании.** Если в базе есть две компании, попробуйте `env['res.partner'].with_company(<id компании, к которой у demo нет доступа>).with_user(u).env.company` и то же самое с `.sudo()`. Объясните результат по коду `company`.

Запишите вывод (числа и кусочки лога) — он понадобится для ответа.

## 11. Вопросы уровня эксперта

1. Почему `Environment.__eq__` можно реализовать как `self is other`, и что сломается, если в каком-то кастомном коде создать окружение через `object.__new__(Environment)` в обход `__new__`? Свяжите ответ с `transaction.envs`, `default_env` и `cached_property` (`user`, `company`).
2. Модуль вызывает `record.sudo().create(vals)` из формы, открытой с `default_partner_id` в контексте, и в результате `partner_id` остаётся пустым, хотя без `sudo` всё работало. Объясните построчно, где теряется значение, и предложите два корректных исправления с плюсами и минусами.
3. В контроллере с `auth='public'` написано `request.env['sale.order'].sudo().with_user(order.user_id).browse(oid)`, и у некоторых заказов `user_id` пуст. От чьего имени и в каком режиме прав выполнится дальнейший код? Почему? Как переписать безопасно?
4. Крон обрабатывает 50 000 записей пачками по 500 и делает `env.cr.commit()` после каждой. Профайлер показывает, что после каждого commit растёт число SELECT'ов по `res.users` и `res.company`. Объясните, что именно очищает `commit` (ORM-кэш, `cr.cache`, `cached_property` окружений, `@ormcache`?) и что из этого **не** очищается. Как уменьшить лишние чтения, не убирая commit?
5. Поле `price_for_company` зависит от `@api.depends_context('company')`. Пользователь с доступом только к компании A вызывает метод, где код делает `records.with_company(B).mapped('price_for_company')` без `sudo`. Что произойдёт и на какой строке? Почему для обычного (не `depends_context`) поля этой ошибки не было бы? Чем опасен «лёгкий» фикс через `sudo()`?
