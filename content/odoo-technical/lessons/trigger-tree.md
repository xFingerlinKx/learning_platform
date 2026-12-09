---
title: Дерево триггеров get_trigger_tree
slug: trigger-tree
direction: odoo-technical
module: fields
order: 30
level: advanced
kind: lesson
est_minutes: 20
summary: 'Как registry инвертирует зависимости в _field_triggers и строит TriggerTree: get_field_trigger_tree, транзитивное замыкание, merge и фильтр select.'
outcomes:
- Как resolve_depends превращается в _field_triggers
- 'Как устроен TriggerTree: узлы и рёбра'
- Как get_field_trigger_tree строит транзитивное замыкание
- Как get_trigger_tree объединяет несколько полей через merge
prerequisites: []
tags:
- orm
- fields
- triggers
- recompute
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/orm/registry.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py
- title: odoo/orm/fields.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields.py
- title: odoo/orm/models.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py
status: published
updated: 2026-12-09
lang: ru
---

::: note
Все фрагменты взяты из ветки `19.0` репозитория [odoo/odoo](https://github.com/odoo/odoo/tree/19.0): `odoo/orm/registry.py`, `odoo/orm/fields.py`, `odoo/orm/models.py`. Номера строк — по состоянию ветки на момент подготовки урока (commit `74d39b2f`, ветка живая, могут сдвинуться). `registry.py` и `fields.py` в этом commit побайтово совпадают с копией, с которой сверены фрагменты; в `models.py` с 6.11 поменялись три несвязанных места, блок `modified` / `_modified` — нет.
:::

## 1. Тема и зачем она нужна

В [Урок 14: @api.depends, @api.depends\_context и field\_depends](/directions/odoo-technical/lessons/api-depends-and-field-depends/) мы собрали `registry.field_depends[field]` — прямую карту «поле зависит от этих путей». Это ещё не ответ на вопрос «изменили `res.country.code` — какие stored-compute нужно пересчитать?». Для этого ORM строит **обратную** структуру и сворачивает её в дерево.

Три слоя, снизу вверх:

- `_field_triggers` — инверсия `resolve_depends`: «это поле изменили → вот зависимые поля и путь, который надо пройти назад, чтобы найти их записи»;
- `get_field_trigger_tree(field)` — транзитивное замыкание этой карты плюс склейка путей в одно дерево `TriggerTree`;
- `get_trigger_tree(fields, select)` — слияние деревьев нескольких изменённых полей, с фильтром `select` по узлам.

Дальше по плану М3 идёт `modified` / `_modified`: он как раз берёт это дерево и помечает записи в `transaction.tocompute` (или инвалидирует кэш). Сегодня разбираем само дерево; обход в `modified` — только настолько, чтобы было понятно, зачем дерево устроено именно так.

Где это стреляет в реальных проектах:

- Compute «не обновляется», хотя `@api.depends('partner_id.country_id.code')` написан: путь есть в `field_depends`, но при изменении `code` ORM должен найти заказы через обратный путь. Если в середине пути поле не searchable, `resolve_depends` уже предупреждает — «неизвестно, какие записи пересчитывать».
- Наоборот, одно изменение `res.partner.name` тянет огромное дерево dependents по всей базе. Это не «магия пересчёта», а буквально размер `get_field_trigger_tree(name)`.
- Цепочка `parent_id` / `child_ids` без склейки путей раздула бы обход: вниз к детям и обратно к родителю. В `concat` такие пары сокращаются.
- Нехранимый compute тоже может попасть в дерево — но `_modified` отфильтрует его через `select`, если в кэше нет значений, которые надо сбросить.

## 2. Инверсия: от `resolve_depends` к `_field_triggers`

Напоминание из урока 14: `Field.resolve_depends` (`fields.py`, \~807) разворачивает каждую строку из `field_depends` в **кортежи объектов** `Field`, и yield'ит не только полный путь, но и все префиксы. Для `'partner_id.country_id'` это будет `(partner_id,)` и `(partner_id, country_id)`. У `one2many` дополнительно yield'ится inverse. Сам первый сегмент, совпадающий с полем (`line_ids` в `line_ids.foo`), в триггеры не кладётся.

Эти кортежи — вход в `Registry._field_triggers` (`registry.py`, \~672). Это `cached_property`: считается один раз и живёт в `registry.__dict__`, пока его не сбросят.

```python
@functools.cached_property
def _field_triggers(self) -> defaultdict[Field, defaultdict[tuple[str, ...], OrderedSet[Field]]]:
    """ Return the field triggers, i.e., the inverse of field dependencies,
    as a dictionary like ``{field: {path: fields}}``, where ``field`` is a
    dependency, ``path`` is a sequence of fields to inverse and ``fields``
    is a collection of fields that depend on ``field``.
    """
    triggers: defaultdict[Field, defaultdict[tuple[str, ...], OrderedSet[Field]]] = defaultdict(lambda: defaultdict(OrderedSet))

    for Model in self.models.values():
        if Model._abstract:
            continue
        for field in Model._fields.values():
            try:
                dependencies = list(field.resolve_depends(self))
            except Exception:
                # dependencies of custom fields may not exist; ignore that case
                if not field.base_field.manual:
                    raise
            else:
                for dependency in dependencies:
                    *path, dep_field = dependency
                    triggers[dep_field][tuple(reversed(path))].add(field)

    return triggers
```

Построчно:

1. Абстрактные модели пропускаются: их поля в эту карту не попадают. Конкретный наследник `_inherit` абстрактной модели — обычная модель, его поля обрабатываются как обычно.
2. Для каждого поля вызывается `resolve_depends`. Исключение глотается только у **ручных** (manual) полей — у полей из кода ошибка вроде `Wrong @depends` всплывает.
3. `*path, dep_field = dependency` отрезает **последний** элемент кортежа — это то поле, изменение которого должно сработать как триггер. Остаток `path` — как до него дошли со стороны зависимой модели.
4. В словарь путь кладётся как `tuple(reversed(path))`. Порядок разворачивается, потому что обходить его будут **назад**: от изменённого поля к записям зависимой модели. Если `I` зависит от `W.X.F`, кортеж `(W, X, F)` даст `triggers[F][(X, W)] += I`. Сначала inverse по `X`, потом по `W` — как в комментарии к `TriggerTree`.
5. Аннотация говорит `tuple[str, ...]`, но `dependency` — это `tuple[Field, ...]`, и ключи в рантайме — кортежи **полей**, не строк. Это видно и по `TriggerTree`: рёбра дерева типизированы как `Field`. Аннотацию в 19.0 не поправили.

Зачем префиксы из `resolve_depends`? Для `'partner_id.country_id'` получаются две записи:

- `triggers[partner_id][()] += computed` — сменили партнёра на самой записи, пересчитывать надо её же (путь inverse пустой);
- `triggers[country_id][(partner_id,)] += computed` — сменили страну, записи ищем обратным проходом через `partner_id`.

Без префикса изменение `partner_id` само по себе триггер не задело бы.

Карта строится лениво, при первом обращении к `_field_triggers` после setup. `field_depends` к этому моменту уже заполнен в `_setup_models__`. Сброс: `reset_cached_properties(self)` в `load` и в `_setup_models__` (\~394, \~431) плюс явный `self.__dict__.pop('_field_triggers', None)` в `_discard_fields` (\~612). Кэш деревьев `_field_trigger_trees` — обычный `dict`, его чистят отдельно теми же методами.

## 3. `TriggerTree`: узлы — «что пересчитать здесь», рёбра — «куда идти назад»

Класс живёт в том же файле, \~1229. Это `dict[Field, TriggerTree]` плюс слот `root` — коллекция полей, которые зависят «в этой точке» и пересчитываются на текущих записях.

Документация класса — это и есть вся модель (орфография `when F is # modified` — как в исходнике):

```python
class TriggerTree(dict['Field', 'TriggerTree']):
    """ The triggers of a field F is a tree that contains the fields that
    depend on F, together with the fields to inverse to find out which records
    to recompute.

    For instance, assume that G depends on F, H depends on X.F, I depends on
    W.X.F, and J depends on Y.F. The triggers of F will be the tree:

                                 [G]
                               X/   \Y
                             [H]     [J]
                           W/
                         [I]

    This tree provides perfect support for the trigger mechanism:
    when F is # modified on records,
     - mark G to recompute on records,
     - mark H to recompute on inverse(X, records),
     - mark I to recompute on inverse(W, inverse(X, records)),
     - mark J to recompute on inverse(Y, records).
    """
```

- `root` (у F) = `{G}` — те же записи, на которых изменили F;
- ребро `X` ведёт к узлу с `root={H}`;
- из него ребро `W` — к `{I}`;
- ребро `Y` от корня — к `{J}`.

Методы короткие и ровно про эту форму:

- `__bool__` — дерево истинно, если непустой `root` **или** есть дети. Пустой узел после фильтра можно отбросить.
- `increase(key)` — вернуть (или создать) дочернее дерево по ребру `key`.
- `depth_first()` — сначала сам узел, потом дети. Так `get_dependent_fields` собирает все поля, которые вообще зависят от данного, без учёта пути (\~595–601).
- `merge` — разберём вместе с `get_trigger_tree`.

## 4. `get_field_trigger_tree`: транзитивное замыкание и `concat`

`registry.py`, \~622. Сначала кэш `_field_trigger_trees[field]`. Нет ключа в `_field_triggers` — пустое дерево, **в кэш его не кладут**. Иначе строят так:

```python
def transitive_triggers(field, prefix=(), seen=()):
    if field in seen or field not in triggers:
        return
    for path, targets in triggers[field].items():
        full_path = concat(prefix, path)
        yield full_path, targets
        for target in targets:
            yield from transitive_triggers(target, full_path, seen + (field,))

def concat(seq1, seq2):
    if seq1 and seq2:
        f1, f2 = seq1[-1], seq2[0]
        if (
            f1.type == 'many2one' and f2.type == 'one2many'
            and f1.name == f2.inverse_name
            and f1.model_name == f2.comodel_name
            and f1.comodel_name == f2.model_name
        ):
            return concat(seq1[:-1], seq2[1:])
    return seq1 + seq2
```

Построчно:

1. `transitive_triggers` идёт не только по прямым зависимостям F, но и по зависимостям его dependents: если `G` зависит от `F`, а `H` — от `G`, изменение F должно задеть и H. Путь к H склеивается с путём к G через `concat`.
2. `seen + (field,)` отсекает циклы: если в транзитивном обходе снова встретили то же поле, спуск прекращается. Прямой `yield` уже произошёл, поэтому ребро первого захода в дереве останется.
3. `concat` склеивает два пути и **вычёркивает** пару «many2one, сразу за ним его inverse one2many». Условие жёсткое: имя one2many.inverse\_name равно имени many2one, модели смотрят друг на друга. Типичный случай — `parent_id` и `child_ids`. Если `H` зависит от `parent_id.name`, а `I` — от `child_ids.H`, то путь `(parent_id,) + (child_ids,)` схлопывается в `()`. В дереве триггеров `name` поле `I` оказывается в **корне**: при изменении имени родителя `I` помечают на тех же записях, а не гоняют обход «к детям и обратно».
4. `concat` рекурсивный: после вычёркивания пары он вызывается снова, на случай нескольких таких стыков подряд.

Собранные `(path, targets)` раскладываются в дерево:

```python
tree = TriggerTree()
for path, targets in transitive_triggers(field):
    current = tree
    for label in path:
        current = current.increase(label)
    if current.root:
        assert isinstance(current.root, OrderedSet)
        current.root.update(targets)
    else:
        current.root = OrderedSet(targets)

self._field_trigger_trees[field] = tree
```

Идём по ребрам пути, в конце узла кладём `targets` в `root` (или дополняем уже лежащий `OrderedSet`). Готовое дерево кэшируется.

## 5. `get_trigger_tree` и `merge`: несколько полей и фильтр `select`

Когда за один раз изменили несколько полей, обходить каждое дерево по отдельности незачем — их сливают.

```python
def get_trigger_tree(self, fields: list[Field], select: Callable[[Field], bool] = bool) -> TriggerTree:
    """ Return the trigger tree to traverse when ``fields`` have been modified.
    The function ``select`` is called on every field to determine which fields
    should be kept in the tree nodes.  This enables to discard some unnecessary
    fields from the tree nodes.
    """
    trees = [
        self.get_field_trigger_tree(field)
        for field in fields
        if field in self._field_triggers
    ]
    return TriggerTree.merge(trees, select)
```

Поле, на которое никто не подписан, в список даже не попадает. По умолчанию `select=bool`. У `Field` нет `__bool__`, экземпляр всегда истинен — значит, вызов без своего `select` оставляет в узлах все поля.

`TriggerTree.merge` (\~1277):

```python
root_fields: OrderedSet[Field] = OrderedSet()
subtrees_to_merge = defaultdict(list)

for tree in trees:
    root_fields.update(tree.root)
    for label, subtree in tree.items():
        subtrees_to_merge[label].append(subtree)

result = cls([field for field in root_fields if select(field)])
for label, subtrees in subtrees_to_merge.items():
    subtree = cls.merge(subtrees, select)
    if subtree:
        result[label] = subtree

return result
```

Корни объединяются, одноимённые рёбра сливаются рекурсивно. `select` применяется **только к полям в `root`**, не к рёбрам: ребро — это путь inverse, его не выбрасывают из-за фильтра. Если после фильтра у поддерева пустой `root` и нет детей, `__bool__` ложен, и ребро не добавляют. Так отваливаются целые ветки, в которых не осталось ни одного «интересного» поля.

Где это используется не в абстракции, а в ORM — `_modified` (`models.py`, \~6859). Это уже зацепка следующего урока, но без неё не видно, зачем `select` такой:

```python
def select(field):
    return (field.compute and field.store) or bool(field._get_all_cache_ids(self.env))

tree = self.pool.get_trigger_tree(fields, select=select)
if not tree:
    return ()

return self.sudo().with_context(active_test=False)._modified_triggers(tree, create)
```

В дереве оставляют:

- stored compute — их надо пометить в `tocompute`;
- остальные поля — только если в кэше этой транзакции есть значения, которые стоит инвалидировать.

Нехранимый compute без кэша в дерево не попадёт, и тяжёлый inverse по его ветке не выполняют. Обход самого дерева (`_modified_triggers`: `yield` полей из `root`, затем inverse по рёбрам, рекурсия в поддерево; при `create` рёбра `many2one` / `many2one_reference` пропускаются) — тема следующего урока.

Ещё один потребитель дерева, без обхода записей: `is_modifying_relations` (\~698) смотрит, есть ли у поля (или у его dependents из `get_dependent_fields`) реляционные поля или inverses. Это уже про то, может ли изменение поля поменять *набор* связанных записей, а не про пересчёт конкретного compute.

## 6. Коротко: ключевые механизмы

- `field_depends` — прямая карта путей. `_field_triggers` — её инверсия: `{изменённое поле: {путь inverse: зависимые поля}}`. Путь разворачивается (`reversed`), потому что идти будут от зависимости к записям dependents.
- `resolve_depends` yield'ит префиксы, поэтому `@api.depends('partner_id.country_id')` ставит триггер и на смену `partner_id` (пустой inverse), и на смену `country_id` (обратный проход через `partner_id`).
- Аннотация `_field_triggers` обещает `tuple[str, ...]`, в рантайме ключи — кортежи `Field`. Абстрактные модели в карту не входят; ошибка `resolve_depends` глушится только у manual-полей.
- `TriggerTree`: `root` — кого пересчитывать на текущих записях, рёбра — поля, по которым делать inverse. Документация класса совпадает с тем, как `_modified_triggers` будет ходить по дереву.
- `get_field_trigger_tree` строит транзитивное замыкание, кэширует результат в `_field_trigger_trees`. `concat` вычёркивает стык many2one с его inverse one2many (например `parent_id` + `child_ids`). `seen` рвёт циклы.
- Кэши сбрасываются при `load`, `_setup_models__` и `_discard_fields`.
- `get_trigger_tree` сливает деревья нескольких полей и фильтрует узлы через `select`. Дефолтный `bool` оставляет всё; `_modified` передаёт свой `select`: stored compute всегда, остальное — только при наличии кэша.

## 7. Практическое задание (локальный Odoo 19, `odoo-bin shell`)

Пункты 1–2 можно сделать сразу на стандартной базе. Для 3–5 нужен короткий тестовый модуль.

1. **Обратная карта на живом поле.** В shell:

```python
reg = env.registry
name = env['res.partner']._fields['name']
print(name in reg._field_triggers)
for path, fields in list(reg._field_triggers[name].items())[:8]:
    print(tuple(f'{f.model_name}.{f.name}' for f in path), '->', len(fields),
          [f'{f.model_name}.{f.name}' for f in list(fields)[:5]])
```

Ключи путей — это поля или строки? Есть ли среди путей пустой кортеж `()`? Что он означает? Сверьте пару записей с `list(env['res.partner']._fields['display_name'].resolve_depends(reg))` из урока 14: прямая и обратная карты должны сходиться.

2. **Размер дерева.** Не печатайте дерево `name` целиком — на базе с Sale/Account оно большое:

```python
tree = reg.get_field_trigger_tree(name)

def walk(t, depth=0, acc=None):
    acc = acc or []
    acc.append((depth, len(t.root), len(t)))
    for sub in t.values():
        walk(sub, depth + 1, acc)
    return acc

nodes = walk(tree)
print('узлов', len(nodes), 'в корне', len(tree.root), 'рёбер из корня', len(tree),
      'макс. глубина', max(d for d, _, _ in nodes))
print([f'{f.model_name}.{f.name}' for f in list(tree.root)[:15]])
```

Сравните с деревом более «узкого» поля, например `res.country.code`. Почему одно изменение имени партнёра может быть дороже, чем кажется из `@api.depends` одного модуля?

3. **Дерево из документации класса.** Модуль `x_lesson15`, модель `x.lesson15.thing` с полями `f`, `x_id`, `y_id`, `w_id` (все Many2one на ту же модель) и stored compute:

- `g` — `@api.depends('f')`;
- `h` — `@api.depends('x_id.f')`;
- `i` — `@api.depends('w_id.x_id.f')`;
- `j` — `@api.depends('y_id.f')`.

После установки:

```python
F = env['x.lesson15.thing']._fields['f']
print(env.registry.get_field_trigger_tree(F))
```

Должно получиться дерево как в docstring: `[g]` в корне, ребро `x_id` к `[h]`, из него `w_id` к `[i]`, из корня ребро `y_id` к `[j]`. Нарисуйте его и сверьте с `reg._field_triggers[F]`. Почему у `h` в триггерах `x_id` есть ещё и запись с пустым путём?

4. **Склейка `concat`.** Во втором модели `x.lesson15.node`: `parent_id` / `child_ids`, `name`, stored `h` с `@api.depends('parent_id.name')`, stored `i` с `@api.depends('child_ids.h')`. Посмотрите `get_field_trigger_tree` для `name`. Где лежит `i` — в корне или за двумя рёбрами `parent_id` / `child_ids`? Свяжите результат с условием в `concat` (\~648–654).
5. **`select` и слияние.** Добавьте на `x.lesson15.thing` нехранимый compute `k` с `@api.depends('f')`. Сравните:

```python
F = env['x.lesson15.thing']._fields['f']
print(reg.get_trigger_tree([F]))
print(reg.get_trigger_tree([F], select=lambda f: bool(f.store)))
```

Почему `k` есть в первом дереве и нет во втором? В каком случае `_modified` всё-таки оставил бы `k` (посмотрите `select` в `models.py` \~6872)?

## 8. Вопросы уровня эксперта

1. Почему в `_field_triggers` путь пишется как `tuple(reversed(path))`, а не как исходный кортеж из `resolve_depends`? Что окажется в карте для поля с `@api.depends('partner_id.country_id.code')` — сколько ключей, какие пути, на изменение каких полей оно отреагирует? Что пропало бы, если бы `resolve_depends` yield'ил только полный путь, без префиксов?
2. Аннотация `_field_triggers` обещает `defaultdict[tuple[str, ...], ...]`. Что лежит в ключах на самом деле и как это видно из построения дерева? Если в `shell` напечатать `reg._field_triggers[some_field]` «как есть», почему это плохо читается и как аккуратно вывести пути?
3. `H` зависит от `parent_id.name`, `I` — от `child_ids.H` (оба stored, обычное дерево parent/children). Опишите дерево триггеров поля `name` после `concat`. Что пошло бы не так в `_modified_triggers`, если бы `concat` просто делал `seq1 + seq2` без вычёркивания пары many2one / inverse one2many?
4. `G` зависит от `F` на той же модели, `H` зависит от `X.G`. Как `transitive_triggers` соберёт дерево для `F`? Зачем в рекурсии передаётся `seen`, и чем это отличается от флага `recursive=True` на поле (который обрабатывает уже `modified`, не построение дерева)?
5. `_modified` вызывает `get_trigger_tree(fields, select=select)` со своим `select`. Почему фильтр смотрит на `field._get_all_cache_ids(self.env)`, а не на `field.store` в одиночку? В каком случае нехранимый compute останется в слитом дереве, и что будет, если в одной ветке после `select` не останется ни одного поля — попадёт ли ребро в результат `merge`?
