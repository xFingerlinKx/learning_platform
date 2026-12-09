---
title: inverse, search для нехранимых compute и protecting
slug: inverse-search-protecting
direction: odoo-technical
module: fields
order: 50
level: advanced
kind: lesson
est_minutes: 20
summary: 'Как запись и поиск нехранимого compute доходят до реальных колонок: inverse, search и защита от пересчёта через protecting.'
outcomes:
- Как inverse переносит запись в compute-поле на настоящие поля
- Как protecting блокирует пересчёт и инвалидацию
- Как нехранимый compute попадает в домен через search
prerequisites: []
tags:
- orm
- fields
- inverse
- compute
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/orm/fields.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
- title: odoo/orm/environments.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/environments.py
- title: odoo/orm/domains.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/domains.py
- title: odoo/tools/misc.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/tools/misc.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/orm/fields.py`, `odoo/orm/models.py`, `odoo/orm/environments.py`, `odoo/orm/domains.py`, `odoo/tools/misc.py`. Номера строк — по состоянию ветки на момент подготовки урока (HEAD `f898bddc`). `fields.py` и `environments.py` побайтово совпадают со сверкой урока 16; в `models.py` с 16.11 поменялись три несвязанных места (defaults для `properties`, `unique(lazy_groupby)` и `convert_to_record` при выставлении inverse на new-записях). Блоки `write` / `create` / `unlink` / `modified` — без изменений, номера строк те же.
:::

## 1. Тема и зачем она нужна

В [Урок 16: modified, tocompute и когда stored-compute действительно выполняется](/directions/odoo-technical/lessons/modified-tocompute-recompute/) мы разобрали, как ORM *помечает* stored compute и *инвалидирует* нехранимый. Сегодня — две пользовательские стороны того же механизма и замок, без которого обе сломаются.

- **inverse** — как запись в compute-поле доходит до «настоящих» колонок. В интерфейсе это обычный редактируемый виджет: `company_type` на `res.partner`, `datas` у вложения, пароль пользователя. Без inverse такое поле по умолчанию `readonly`, и присваивание не знает, что положить в БД.
- **search** — как домен по нехранимому compute превращается в SQL. Поиск по `display_name`, фильтр по вычисляемому флагу, related без `store`. Если метода нет, условие не переписать в хранимые поля, и SQL собрать нельзя.
- **protecting** — стек «не пересчитывай и не инвалидируй это поле на этих id». Его ставят и вокруг compute, и вокруг inverse. Без него запись в зависимость внутри inverse тут же пересчитает только что записанное значение, а compute, который читает сам себя или пишет зависимость, уйдёт в рекурсию.

В реальном проекте типичные поломки выглядят так: «сохранил `company_type`, а `is_company` не изменился» (забыли inverse или он не вызывается на new-записях); «фильтр по computed-полю падает» (нет `search=`); «после записи значение странно сбросилось» (поле не попало под `protecting`, `modified` снова поставил его в очередь / сбросил кэш).

## 2. inverse: запись в compute доходит до настоящих полей

### 2.1. По умолчанию compute только для чтения

При создании поля, если задан `compute`, ORM выставляет дефолты (`fields.py`, \~443–451):

```python
if attrs.get('compute'):
    # by default, computed fields are not stored, computed in superuser
    # mode if stored, not copied (unless stored and explicitly not
    # readonly), and readonly (unless inversible)
    attrs['store'] = store = attrs.get('store', False)
    attrs['compute_sudo'] = attrs.get('compute_sudo', store)
    if not (attrs['store'] and not attrs.get('readonly', True)):
        attrs['copy'] = attrs.get('copy', False)
    attrs['readonly'] = attrs.get('readonly', not attrs.get('inverse'))
```

Построчно:

1. `store` по умолчанию `False`. Stored compute нужно просить явно.
2. `compute_sudo` по умолчанию совпадает со `store`: хранимое считают от суперпользователя, нехранимое — от текущего.
3. `copy` выключается, кроме случая «хранимое и явно не readonly».
4. Ключевая строка для сегодняшнего урока: `readonly` по умолчанию — `not attrs.get('inverse')`. Есть inverse — поле редактируемое, нет — только чтение. Явный `readonly=True/False` этот дефолт перекрывает.

`readonly` в первую очередь для клиента (форма, RPC-вид). Сам `BaseModel.write` не проверяет этот флаг: он смотрит ACL через `_check_field_access` и дальше идёт к inverse. Иметь inverse и одновременно `readonly=True` можно, но из UI такое поле не запишут.

Канонический пример из `addons/base/models/res_partner.py`:

```python
company_type = fields.Selection(string='Company Type',
    selection=[('person', 'Person'), ('company', 'Company')],
    compute='_compute_company_type', inverse='_write_company_type')

def _compute_company_type(self):
    for partner in self:
        partner.company_type = 'company' if partner.is_company else 'person'

def _write_company_type(self):
    for partner in self:
        partner.is_company = partner.company_type == 'company'
```

Поле не хранится. Compute читает `is_company`, inverse пишет его обратно. В форме это выглядит как обычный Selection.

### 2.2. Три ветки `Field.__set__`

Присваивание `record.company_type = 'company'` — это дескриптор `Field.__set__` (`fields.py`, \~1808–1844). Он раскладывает id на три корзины:

```python
def __set__(self, records: BaseModel, value) -> None:
    """ set the value of field ``self`` on ``records`` """
    protected_ids = []
    new_ids = []
    other_ids = []
    for record_id in records._ids:
        if record_id in records.env._protected.get(self, ()):
            protected_ids.append(record_id)
        elif not record_id:
            new_ids.append(record_id)
        else:
            other_ids.append(record_id)
```

Дальше три разных режима:

- **protected** — запись «сейчас считается или инверсируется». Комментарий прямо говорит: «no business logic, no recomputation». Вызывают только `self.write(protected_records, value)` (это `Field.write`: кэш + при необходимости dirty). Не вызывают `Model.write` и не запускают inverse повторно.
- **new** (ещё без id в БД) — тоже без полного `Model.write`, но уже с `protecting` на группу `field_computed`, `modified` до/после для реляционных и обычный `modified` после. Если поле inherited, значение дополнительно проталкивают на new-родителя.
- **other** (обычные реальные записи) — полная бизнес-логика:

```python
if other_ids:
    # base case: full business logic
    records = records.__class__(records.env, tuple(other_ids), records._prefetch_ids)
    write_value = self.convert_to_write(value, records)
    records.write({self.name: write_value})
```

То есть `partner.company_type = 'company'` на реальной записи — это `partner.write({'company_type': 'company'})`. Inverse живёт уже внутри `Model.write`.

`Field.write` (\~1501–1518) сам по себе inverse не вызывает: снимает поле с `tocompute`, отбрасывает неизменённые id, кладёт значение в кэш. `dirty=True` срабатывает только если `self.column_type and self.store` (\~1626–1629). Для нехранимого `company_type` в PostgreSQL ничего не уйдёт: в кэше новое значение уже есть, а «настоящую» колонку запишет inverse.

### 2.3. Как `Model.write` собирает и вызывает inverse

В `models.py`, `write` (\~4404–4520) поля из `vals` обходят один раз и наполняют несколько коллекций. Для inverse важны такие шаги:

```python
determine_inverses = defaultdict(list)      # {inverse: fields}
protected = set()
for fname, value in vals.items():
    field = self._fields.get(fname)
    ...
    if field.inverse:
        if field.type in ('one2many', 'many2many'):
            # ...поле защитят, поэтому текущее значение иначе
            # вычислится в пустой recordset. Сначала читаем в кэш.
            self[fname]
        determine_inverses[field.inverse].append(field)
    ...
    if field.inverse or (field.compute and not field.readonly):
        if field.store or field.type not in ('one2many', 'many2many'):
            # Protect the field from being recomputed while being inversed.
            protected.update(self.pool.field_computed.get(field, [field]))
```

Группировка по `field.inverse` (имя метода или callable) не случайна: одна функция может инверсировать сразу несколько полей, как пара `password` / `new_password` на `res.users`. Её вызовут один раз на группу.

Дальше, ещё до записи, если в группе `field_computed` есть соседние compute, которых нет в `vals`, их досчитывают через `_recompute_recordset` (\~4438–4444). Иначе inverse/защита оставили бы соседа в противоречивом состоянии.

Сам inverse вызывается **внутри** `with env.protecting(protected, self)`, **после** всех `field.write` и `modified`:

```python
# validate non-inversed fields first
inverse_fields = [f.name for fs in determine_inverses.values() for f in fs]
real_recs._validate_fields(vals, inverse_fields)

for fields in determine_inverses.values():
    # write again on non-stored fields that have been invalidated from cache
    for field in fields:
        if not field.store and (not field.inherited or field.type not in ('one2many', 'many2many')) and any(field._cache_missing_ids(real_recs)):
            field.write(real_recs, vals[field.name])

    # inverse records that are not being computed
    try:
        fields[0].determine_inverse(real_recs)
    except AccessError as e:
        ...
# validate inversed fields
real_recs._validate_fields(inverse_fields)
```

Порядок важен:

1. Значение compute-поля уже лежит в кэше (`field.write` сделал это раньше). Inverse читает `partner.company_type` и видит новое значение, а не результат compute.
2. Constraints на inversed-полях проверяют *после* inverse: к этому моменту `is_company` уже записан.
3. Если нехранимое поле успели выбить из кэша (например, `modified` по зависимости), его ещё раз кладут в кэш из `vals`, и только потом зовут inverse. Иначе `_write_company_type` прочитал бы compute и вертел бы старое значение.
4. Inverse зовут только на `real_recs = self.filtered('id')`. New-записи в этом цикле `write` не инверсируют — для них путь идёт через ветку `new_ids` в `__set__` или через `create`.

`determine_inverse` — тонкая обёртка (`fields.py`, \~1923–1925):

```python
def determine_inverse(self, records):
    """ Given the value of ``self`` on ``records``, inverse the computation. """
    determine(self.inverse, records)
```

`determine` (\~66–86) принимает либо имя метода на recordset, либо callable. Имя с `__` в середине (обычные `_write_company_type`) вызывается как `records._write_company_type()`; callable — как `fn(records)`.

В `create` логика та же идея, другой тайминг (`models.py`, \~4667–4739): поля с inverse, которые не были precomputed, складывают в `inversed`, INSERT делают только по stored, затем под `protecting` кладут нехранимые значения в кэш и вызывают `determine_inverse`. После x2many-inverse кэш с NewId сбрасывают — иначе в нём остались бы черновые строки от команд create.

Related без явного `inverse=` получает его сам: в `_setup_related_full` (\~631–637), если поле inherited или ни оно, ни цель не readonly, ставят `self.inverse = self._inverse_related`. Метод проходит по цепочке и пишет последнее поле (`fields.py`, \~724–733). Это тот же механизм, что и ручной inverse, только ORM сгенерировал его за вас (урок 13).

## 3. `protecting`: замок против пересчёта и инвалидации

### 3.1. Где живёт замок

Как и `tocompute`, карта защищённых полей лежит в транзакции, не в Environment (`environments.py`, \~579–580):

```python
# fields to protect {field: ids}
self.protected = StackMap["Field", OrderedSet["IdType"]]()
```

`Environment._protected` — это просто `self.transaction.protected`. Все `env` с одним курсором видят один стек.

`StackMap` (`odoo/tools/misc.py`, \~1021–1059) — стопка словарей, которая ведёт себя как один mapping. Поиск идёт сверху вниз, изменения трогают только верхний слой. `pushmap()` кладёт новый пустой слой, `popmap()` его снимает. Так вложенные `protecting` (compute внутри inverse, inverse внутри compute) не затирают внешнюю защиту и гарантированно снимают свою в `finally`.

Контекстный менеджер (`environments.py`, \~410–433):

```python
@contextmanager
def protecting(self, what, records=None) -> Iterator[None]:
    """ Prevent the invalidation or recomputation of fields on records.
    The parameters are either:

    - ``what`` a collection of fields and ``records`` a recordset, or
    - ``what`` a collection of pairs ``(fields, records)``.
    """
    protected = self._protected
    try:
        protected.pushmap()
        if records is not None:  # convert first signature to second one
            what = [(what, records)]
        ids_by_field = defaultdict(list)
        for fields, what_records in what:
            for field in fields:
                ids_by_field[field].extend(what_records._ids)

        for field, rec_ids in ids_by_field.items():
            ids = protected.get(field)
            protected[field] = ids.union(rec_ids) if ids else frozenset(rec_ids)
        yield
    finally:
        protected.popmap()
```

Две сигнатуры: `protecting(fields, records)` в `write`/`compute_value` и `protecting([(fields, records), ...])` в `create`, где у каждой new-записи свой набор полей. Id **добавляют** к уже защищённым (`union`), а не заменяют их. Снятие — целиком верхний слой, точечно id не вычитают.

Проверки: `is_protected(field, record)` — `record.id in self._protected.get(field, ())`; `protected(field)` возвращает recordset защищённых id этой модели.

### 3.2. Где ставят защиту и что она даёт

**В `compute_value`** (`fields.py`, \~1910–1916) — вокруг вызова compute, на всю группу `field_computed`:

```python
with records.env.protecting(fields, records):
    records._compute_field_value(self)
```

Зачем. Compute почти всегда пишет `record.foo = ...`. Если `foo` — зависимость другого compute (или того же), `modified` захочет снова поставить поле в очередь или сбросить кэш. Защита это отсекает. Вторая роль — чтение самого поля, пока метод ещё не присвоил значение. В `Field.__get__` при cache miss для compute (\~1737–1741):

```python
elif self.compute:
    # non-stored field or new record without origin: compute
    if env.is_protected(self, record):
        value = self.convert_to_cache(False, record, validate=False)
        self._update_cache(record, value)
    else:
        recs = record if self.recursive else self._to_prefetch(record)
        ...
        self.compute_value(recs)
```

Если поле уже под `protecting`, ORM **не** вызывает compute повторно, а кладёт в кэш пустое значение. Это разрывает рекурсию «compute прочитал себя → снова compute». После присваивания в методе кэш перезапишется настоящим значением. (Для stored путь в `__get__` сначала идёт в `recompute`; от повторного входа дополнительно спасает `remove_to_compute` *до* вызова метода — это урок 16.)

**В `write` / `create`.** Защищают поле, которое сейчас инверсируют, и его соседей из `field_computed`. Смысл прямо написан в комментарии (\~4426–4436): пока идёт inverse, поле не должны пересчитать. Иначе типичный сценарий:

1. `partner.write({'company_type': 'company'})` кладёт `'company'` в кэш.
2. Inverse делает `partner.is_company = True`.
3. `modified(['is_company'])` находит зависимость `company_type` и либо ставит его в очередь, либо сбрасывает кэш.
4. Без защиты compute снова выведет `company_type` из `is_company`. В этом примере значения совпадут, но кэш/очередь уже «дёргаются»; для x2many комментарий описывает хуже: в значении могут быть new-записи от команды 0, нужные inverse, которые после пересчёта должны исчезнуть. Поэтому нехранимые x2many как раз *не* защищают — их намеренно инвалидируют, чтобы пересчитать, когда зависимости уже в кэше.

**В `unlink`** (\~4233–4236) защищают *все* поля удаляемых записей и зовут `modified(..., before=True)`: dependents (суммы, агрегаты) помечают по ещё живым связям, но сами удаляемые записи в пересчёт не берут.

### 3.3. Место, где замок срабатывает: `modified`

Вся защита сходится в одну строку урока 16 (`models.py`, \~6826–6829):

```python
for field, records, create in itertools.chain.from_iterable(todo):
    records -= self.env.protected(field)
    if not records:
        continue
```

Защищённые id вычитают *до* пометки в `tocompute` и *до* `_invalidate_cache`. Пока блок `protecting` открыт, `modified` для этих пар (поле, id) — no-op. Как только `popmap()` снял слой, следующие `modified` снова видят записи.

Итого три роли одного замка: не пересчитать поле, пока его считает compute; не пересчитать/не сбросить, пока его пишет inverse; не считать удаляемую запись, помечая тех, кто от неё зависел.

## 4. `search`: как нехранимый compute попадает в домен

### 4.1. Что такое «поле ищут»

Искабельность поля — одно булево свойство (`fields.py`, \~906–907):

```python
def _description_searchable(self) -> bool:
    return bool(self.store or self.search)
```

Хранимое поле ищут по колонке. Нехранимое — только если задан `search=` (имя метода или callable). Документация поля (\~145–162) подчёркивает две вещи, которые часто упускают:

- метод получает уже слегка нормализованные `operator` и `value` (например, `'='` уже превратили в `'in'`, для boolean оператор будет `'in'`/`'not in'`, значение — `[True]`);
- метод должен вернуть **домен**, который *заменяет* тройку `(field, operator, value)`, либо `NotImplemented`, если этот оператор он не поддерживает;
- search бывает и у *хранимого* поля: тогда им переписывают/санитизируют условие, а не «включают поиск».

Сигнатура такая же, как у helper `determine`: `_search_foo(self, operator, value)`.

### 4.2. Кто вызывает search: оптимизация домена, не `_search` модели

В Odoo 19 домен — объект `Domain` (`odoo/orm/domains.py`). Перед SQL его прогоняют через `optimize_full` (\~436–446): «мы разрешаем inherited и нехранимые поля (через их search method)». На уровне `OptimizationLevel.FULL` `DomainCondition._optimize_step` (\~946–967) делает следующее:

```python
# handle searchable fields
if field.search and field.name == self.field_expr:
    if field.type == 'boolean' and isinstance(domain := _optimize_boolean_in_all(self, model), DomainBool):
        # apply the tautology before trying the search method
        return domain
    domain = self._optimize_field_search_method(model)
    # The domain is optimized so that value data types are comparable.
    # Only simple optimization to avoid endless recursion.
    domain = domain.optimize(model)
    if domain != self:
        return domain
```

Важные детали:

1. Search вызывают, только если выражение условия — **само имя поля**, не путь `foo.bar`. Для пути раньше (уровень BASIC) условие уже должны были разложить в `('foo', 'any', [('bar', op, value)])`.
2. Метод зовут не напрямую, а через `Field.determine_domain` (\~1927–1929) → `determine(self.search, records, operator, value)`.
3. Результат сразу оптимизируют ещё раз (уже как новый домен). Если метод вернул то же условие, цикл не должен зациклиться: сравнивают `domain != self`.

`_optimize_field_search_method` (\~986–1055) — совместимость операторов вокруг вашего метода:

- для реляционного поля и оператора `any`/`not any` (и `any!`) сначала может свернуть поддомен в Query;
- основной вызов: `field.determine_domain(model, operator, value)`;
- если метод вернул `NotImplemented` (или бросил `NotImplementedError`/`UserError`), ORM пробует **противоположный** оператор и отрицает результат (`~Domain(...)`);
- отдельно — совместимость `any!` (через `sudo()`, с warning) и разворот `'in'` в дизъюнкцию `'='` / `'not in'` в конъюнкцию `'!='`;
- если ничего не вышло, будет `UserError`: «Unsupported operator on …».

Это не «достать все записи и отфильтровать в Python». Хороший search переписывает условие на хранимые (или уже искабельные) поля, и уже их `_to_sql` собирает SQL. Плохой search, который внутри делает `self.search([...]).ids` и возвращает `[('id', 'in', ids)]`, работает, но на большой таблице это обход всего набора в Python — как раз то, чего доменный слой старается избежать.

Эталон — `display_name` на `BaseModel` (`models.py`, \~473–477, \~1454–1503): поле не хранится, но

```python
display_name = Char(
    string='Display Name',
    compute='_compute_display_name',
    search='_search_display_name',
)
```

`_search_display_name` собирает домен по `_rec_names_search` или `_rec_name` (часто просто `name`) и комбинирует через `Domain.OR` / `Domain.AND` в зависимости от знака оператора. Поэтому `search([('display_name', 'ilike', 'Acme')])` в SQL уходит как поиск по `name` (и другим полям, если модель их объявила), а не как вычисление `display_name` на каждой строке.

Ещё два коротких примера из `res.users`: `_search_all_group_ids` возвращает `[('group_ids.all_implied_ids', operator, value)]`, `_search_res_users_settings_id` — `Domain('res_users_settings_ids', operator, operand)`. Оба только переименовывают условие в уже искабельную цепочку.

### 4.3. Related и случай «search нет»

Нехранимый related, у которого *все* поля цепочки искабельны, получает search автоматически (`fields.py`, \~635–637):

```python
if not self.store and all(f._description_searchable for f in field_seq):
    # allow searching on self only if the related field is searchable
    self.search = self._search_related
```

`_search_related` переписывает `('x.y.z', op, value)` в вложенные `any` (\~735–741) и отдельно аккуратно обрабатывает NULL на nullable many2one. Если какое-то поле цепочки неискабельно, related search не ставят.

Если у обычного нехранимого compute нет `search=`, ветка `if field.search` не срабатывает, условие остаётся как есть и доходит до `DomainCondition._to_sql` (\~1107–1116). Тот требует полной оптимизации и зовёт `field.condition_to_sql` → `model._field_to_sql` → `field.to_sql`. А `to_sql` для нехранимого поля обрывается явно (`fields.py`, \~1209–1216):

```python
def to_sql(self, model: BaseModel, alias: str) -> SQL:
    ...
    if not self.store or not self.column_type:
        raise ValueError(f"Cannot convert {self} to SQL because it is not stored")
```

Исключение — нехранимый *related*: `_field_to_sql` (\~2929–2932) сначала проходит по цепочке джойнами и уже у цели вызывает `to_sql`. Обычный compute такого обхода не имеет: нет `search=` — нет поиска. Это не баг, а граница SQL.

## 5. Коротко: ключевые механизмы

- Inverse — способ записать compute. Дефолт `readonly = not inverse`. На реальной записи `record.foo = v` уходит в `Model.write`, который группирует поля по методу inverse и вызывает `determine_inverse` **после** `field.write` и `modified`, уже под `protecting`. Метод читает новое значение из кэша и пишет зависимости.
- `Field.__set__` разделяет protected / new / real: у первых двух нет полного `Model.write` (и повторного inverse). New-записи в цикле inverse у `write` отфильтровываются; их обрабатывают `create` или ветка `new_ids`.
- `transaction.protected` — `StackMap` `{Field: ids}`. `protecting` кладёт слой, добавляет id, в `finally` снимает слой. `modified` делает `records -= env.protected(field)`.
- Замок нужен в трёх местах: compute не должен пересчитать сам себя; inverse не должен потерять только что записанное значение из-за `modified` по зависимости; `unlink` не должен считать удаляемые id.
- Если compute под защитой ещё не присвоил значение, `__get__` кладёт в кэш пустое, а не входит в `compute_value` повторно.
- Нехранимый compute ищут только через `search=`. Метод подменяет условие доменом по искабельным полям. Его вызывает `Domain.optimize_full`, не «фильтр после SELECT \*». Нет метода — `to_sql` поднимает `ValueError`. Related часто получает `_search_related` сам.

## 6. Практическое задание (локальный Odoo 19, `odoo-bin shell`)

Работайте на копии базы, не на проде. Цель — увидеть три механизма, а не построить модуль.

1. **Inverse `company_type`.** Возьмите партнёра-физлицо и выполните:

```python
p = env['res.partner'].search([('is_company', '=', False)], limit=1)
print(p.is_company, p.company_type)
p.company_type = 'company'
print(p.is_company, p.company_type)
env.flush_all()
# тот же id другим browse — значение должно быть в БД (колонка is_company)
print(env['res.partner'].browse(p.id).is_company)
```

Затем в исходнике ещё раз пройдите путь `__set__` → `write` → `_write_company_type`. Почему сразу после присваивания, ещё до `flush_all`, `p.is_company` уже `True`? (Где именно inverse пишет зависимость — в кэш или в SQL?)

2. **Замок вокруг inverse.** Временным логированием или отладчиком встаньте в `modified` на строке `records -= self.env.protected(field)` и снова выполните `p.company_type = 'person'`. Поймайте момент, когда `field` — это `company_type` (зависимость от `is_company`): какой recordset вычитают? Что было бы в `tocompute`/кэше, если бы вычитания не было?
3. **Search `display_name`.** Включите лог SQL (`--log-sql` или смотрите SQL в логе) и выполните:

```python
env['res.partner'].search([('display_name', 'ilike', 'admin')], limit=5)
```

В SQL не должно быть колонки `display_name`. Найдите, во что `_search_display_name` переписал условие (обычно `name` и, если задано, `_rec_names_search`). Затем соберите нехранимый Char без `search=` (небольшое `_inherit` на тестовой модели или transient) и повторите `search([(имя, '=', 'x')])`. Должен всплыть `ValueError: Cannot convert ... to SQL because it is not stored`. Добавьте `search=`, который возвращает домен по хранимому полю, и убедитесь, что поиск проходит.

4. **Чтение себя под `protecting`.** На своём нехранимом compute в начале метода сделайте `for rec in self: print(rec.id, rec.foo)` (то же поле, которое считаете). Затем присвойте значение. Что печатается до присваивания и почему это не рекурсия? Свяжите наблюдение со строками 1739–1741 в `fields.py`.

## 7. Вопросы уровня эксперта

1. В `write` inverse вызывают *после* `field.write` и `modified`, уже внутри `protecting`. Что прочитал бы `_write_company_type`, если бы его вызвали до `field.write`? Зачем тогда ещё раз дописывают нехранимое поле в кэш, если `any(field._cache_missing_ids(real_recs))` (\~4501–4503)? Опишите сценарий, в котором без этой дозаписи inverse взял бы старое значение.
2. `Field.__set__` для protected-записей вызывает только `Field.write` и не идёт в `Model.write`. Кто в таком случае уже должен был вызвать inverse — и что сломалось бы, если бы `__set__` из compute снова запускал полный `write` с inverse? Как эта ветка связана с `compute_value` → `protecting` → `record.foo = value`?
3. Нехранимые x2many с inverse в `write` *намеренно* не кладут в `protected` (условие `field.store or field.type not in ('one2many', 'many2many')`). Что, по комментарию в исходнике, осталось бы в кэше, если бы их защитили? Почему many2one/скаляры в той же ситуации защищают?
4. `DomainCondition._optimize_step` вызывает search, только если `field.search and field.name == self.field_expr`. Почему недостаточно `field.search`? Что уже должно было случиться с условием `('partner_id.display_name', 'ilike', 'Acme')` к моменту `FULL`? Куда уйдёт поиск, если на `display_name` метода нет — и чем этот случай отличается от нехранимого related без `search=`, у которого `_field_to_sql` умеет идти по цепочке?
5. Метод search вернул `NotImplemented` для оператора `'not ilike'`. Какой путь пройдёт `_optimize_field_search_method` и какой домен получится, если для `'ilike'` метод уже умеет отвечать? Зачем в документации отдельно разрешают `search=` на *хранимом* поле, если колонку и так можно написать в SQL?
