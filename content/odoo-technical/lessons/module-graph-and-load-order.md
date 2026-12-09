---
title: Граф модулей и порядок загрузки
slug: module-graph-and-load-order
direction: odoo-technical
module: registry
order: 10
level: intermediate
kind: lesson
est_minutes: 20
summary: Как Odoo 19 строит граф модулей из манифестов, сортирует его по (phase, depth, имя) и проходит load_modules и load_module_graph при -i и -u.
outcomes:
- 'ModuleNode, depth и phase: как считается порядок загрузки'
- Три шага load_modules и режимы load и update
- 'Жизненный цикл одного модуля в load_module_graph: pre-миграция, registry.load, данные, post-миграция'
- Как порядок загрузки влияет на порядок вызовов super() и на миграции
prerequisites: []
tags:
- orm
- registry
- module-loading
applies_to:
- odoo-19
sources:
- title: odoo/odoo, ветка 19.0
  url: https://github.com/odoo/odoo/tree/19.0
- title: odoo/modules/module_graph.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/modules/module_graph.py
- title: odoo/modules/loading.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/modules/loading.py
- title: odoo/orm/registry.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py
status: published
updated: 2026-12-09
lang: ru
---

## Зачем это нужно

Порядок, в котором Odoo загружает модули, определяет почти всё, что вы потом видите в рантайме: в каком порядке «наслаиваются» классы с одним `_inherit` (а значит, порядок вызовов `super()`), какие XML-записи перетирают друг друга, когда выполняются миграционные скрипты и хуки. Когда в большом проекте два модуля переопределяют один метод и «иногда работает не тот», ответ почти всегда лежит в графе модулей. Сегодня разбираем, как этот граф строится и обходится. В следующем уроке посмотрим, как `add_to_registry` собирает из этого итоговый класс и MRO.

В 19.0 код лежит в трёх файлах: `odoo/modules/module_graph.py` (граф), `odoo/modules/loading.py` (сам процесс загрузки) и `odoo/orm/registry.py` (метод `Registry.load`). Все фрагменты ниже взяты из ветки 19.0 на GitHub.

## 1. Узел графа: ModuleNode

odoo/modules/module\_graph.py

```python
class ModuleNode:
    def __init__(self, name: str, module_graph: ModuleGraph) -> None:
        self.name: str = name
        manifest = Manifest.for_addon(name, display_warning=False)
        ...
        self.state: STATES = 'uninstalled'          # state
        self.installed_version: str | None = None   # latest_version (attention: Incorrect field names !! in ir_module.py)
        self.load_state: STATES = 'uninstalled'     # the state when added to module_graph
        self.load_version: str | None = None        # the version when added to module_graph
        self.depends: OrderedSet[ModuleNode] = OrderedSet()
```

Узел соединяет два источника: манифест на диске (`Manifest.for_addon`) и строку в `ir_module_module` (state, demo, версия). Обратите внимание на `load_state` и `load_version`: это снимок состояния в момент добавления в граф. Он нужен миграциям: `state` в процессе обновления меняется на `installed`, а MigrationManager должен знать, с какой версии модуль обновлялся.

Глубина модуля:

```python
@functools.cached_property
def depth(self) -> int:
    """ Return the longest distance from self to module 'base' along dependencies. """
    if self.name.startswith('test_'):
        last_installed_dependency = max(self.depends, key=lambda m: (m.depth, m.order_name))
        return last_installed_dependency.depth

    return max(module.depth for module in self.depends) + 1 if self.depends else 0
```

- `depth` — это **самый длинный** путь до `base`, а не кратчайший. Модуль, зависящий от `base` и от `sale`, получит глубину `sale.depth + 1`.
- Это `cached_property` с рекурсией. Циклическая зависимость приводит к `RecursionError`, и его ловит `_update_depth`: модуль выкидывается с предупреждением «in a dependency loop, skipped».
- Модули `test_*` получают глубину своей «последней» зависимости, а `order_name` = `order_name` этой зависимости + пробел + имя. Пробел меньше любого допустимого символа имени, поэтому тестовый модуль встаёт сразу после последней зависимости.

Фаза модуля:

```python
@functools.cached_property
def phase(self) -> int:
    if self.name == 'base':
        return 0

    if self.module_graph.mode == 'load':
        return 1

    def not_in_the_same_phase(module: ModuleNode, dependency: ModuleNode) -> bool:
        return (module.state == 'to install') ^ (dependency.state == 'to install')

    return max(
        dependency.phase
        + (1 if not_in_the_same_phase(self, dependency) else 0)
        + (1 if dependency.name == 'base' else 0)
        for dependency in self.depends
    )
```

- `base` всегда в фазе 0. В режиме `load` (обычный старт сервера без `-i/-u`) всё остальное в фазе 1, и сортировка идёт только по глубине и имени.
- В режиме `update` фаза растёт на 1 при каждом «переключении» между устанавливаемым и неустанавливаемым модулем по цепочке зависимостей (XOR по `'to install'`). Плюс 1 за прямую зависимость от `base`, поэтому всё, что сидит прямо на `base`, начинается с фазы 1.
- Смысл: устанавливаемые модули (нужен init) и уже установленные (обновляются или просто грузятся) не смешиваются в одной фазе. Комментарий в начале файла это формулирует так: нечётные фазы — модули, которым не нужен init, чётные — которым нужен.

## 2. Граф: сортировка и отсев

```python
def __iter__(self) -> Iterator[ModuleNode]:
    return iter(sorted(self._modules.values(), key=lambda p: (p.phase, p.depth, p.order_name)))
```

Это и есть порядок загрузки: **(фаза, глубина, имя)**. Никакой топологической сортировки в классическом смысле: правильность гарантирует то, что глубина зависимости всегда строго меньше глубины зависимого модуля. Важный практический вывод: два модуля одной глубины, не зависящие друг от друга, грузятся **в алфавитном порядке**. Если ваш код полагается на то, что `my_module_b` загружается после `my_module_a`, без явного `depends`, он держится на алфавите.

```python
def extend(self, names: Collection[str]) -> None:
    for module in self._modules.values():
        reset_cached_properties(module)

    names = [name for name in names if name not in self._modules]

    for name in names:
        module = self._modules[name] = ModuleNode(name, self)
        if not module.manifest.get('installable'):
            ...
                _logger.warning('module %s: not installable, skipped', name)
                self._remove(name)

    self._update_depends(names)
    self._update_depth(names)
    self._update_from_database(names)
```

- При каждом расширении графа сбрасываются кэши `depth/phase/order_name` у всех узлов: новые модули могут изменить фазы старых.
- `_update_depends`: если зависимости нет в графе, модуль удаляется («some depends are not loaded»).
- `_update_from_database`: в режиме `load` модули в состоянии `to install` или `uninstalled` выкидываются («not installed, skipped»).
- `_remove` рекурсивный: вместе с модулем уходят все, кто от него зависит, прямо или косвенно. Отсюда классическая картина в логе, когда из-за одного неустанавливаемого модуля пропадает целая ветка.

## 3. load\_modules: три шага

odoo/modules/loading.py. Docstring прямо говорит, что функция — часть `Registry.new()` и не должна вызываться откуда-то ещё.

```python
cr.execute("SET SESSION lock_timeout = '15s'")
...
# STEP 1: LOAD BASE (must be done before module dependencies can be computed for later steps)
graph = ModuleGraph(cr, mode='update' if update_module else 'load')
graph.extend(['base'])
...
load_module_graph(env, graph, update_module=update_module, ...)
```

**Шаг 1.** Сначала граф из одного `base`. Зачем отдельно: модели `ir.module.module` и прочие из base нужны, чтобы вообще вычислить, что ставить дальше. `lock_timeout = 15s` защищает от бесконечного ожидания блокировок при изменении схемы на живой базе.

```python
# STEP 2: Mark other modules to be loaded/updated
if update_module:
    Module = env['ir.module.module']
    Module.update_list()
    ...
    if install_modules:
        modules = Module.search([('state', '=', 'uninstalled'), ('name', 'in', tuple(install_modules))])
        if modules:
            modules.button_install()
    if upgrade_modules:
        modules = Module.search([('state', 'in', ('installed', 'to upgrade')), ('name', 'in', tuple(upgrade_modules))])
        if modules:
            modules.button_upgrade()
```

**Шаг 2.** `-i` и `-u` из командной строки не грузят модули напрямую: они лишь меняют `state` в `ir_module_module` через `button_install`/`button_upgrade`. То есть CLI и кнопка в интерфейсе приходят к одному механизму. `update_list()` заодно перечитывает манифесты с диска.

```python
# STEP 3: Load marked modules (skipping base which was done in STEP 1)
# loop this step in case extra modules' states are changed to 'to install'/'to update' during loading
while True:
    if update_module:
        states = ('installed', 'to upgrade', 'to remove', 'to install')
    else:
        states = ('installed', 'to upgrade', 'to remove')
    env.cr.execute("SELECT name from ir_module_module WHERE state IN %s", [states])
    module_list = [name for (name,) in env.cr.fetchall() if name not in graph]
    if not module_list:
        break
    graph.extend(module_list)
    updated_modules_count = len(registry.updated_modules)
    load_module_graph(env, graph, update_module=update_module, ...)
    if len(registry.updated_modules) == updated_modules_count:
        break
```

**Шаг 3.** Цикл нужен, потому что загрузка модуля может пометить новые модули на установку (например, data-файл или хук вызвал установку, или auto\_install подтянулся). Цикл крутится, пока появляются новые модули и пока хоть что-то реально обновилось.

## 4. load\_module\_graph: жизнь одного модуля

```python
for index, package in enumerate(graph, 1):
    module_name = package.name
    if module_name in registry._init_modules:
        continue
    update_operation = (
        'install' if package.state == 'to install' else
        'upgrade' if package.state == 'to upgrade' else
        'reinit' if module_name in registry._reinit_modules else
        None
    ) if update_module else None
```

Обход идёт в порядке `ModuleGraph.__iter__`. Уже загруженные (`_init_modules`) пропускаются: поэтому при повторном вызове на шаге 3 base и ранее загруженные не грузятся второй раз. Без режима update `update_operation` всегда `None` — модуль просто регистрирует свои классы.

```python
if update_operation:
    if update_operation == 'upgrade' or module_name in registry._force_upgrade_scripts:
        if package.name != 'base':
            registry._setup_models__(env.cr, [])  # incremental setup
        migrations.migrate_module(package, 'pre')
    if package.name != 'base':
        env.flush_all()

load_openerp_module(package.name)

if update_operation == 'install':
    py_module = sys.modules['odoo.addons.%s' % (module_name,)]
    pre_init = package.manifest.get('pre_init_hook')
    if pre_init:
        registry._setup_models__(env.cr, [])  # incremental setup
        getattr(py_module, pre_init)(env)

model_names = registry.load(package)
```

Ключевой порядок, который стоит выучить наизусть:

1. **pre-миграция** выполняется **до** импорта Python-кода новой версии модуля и до `registry.load`. Реестр в этот момент знает модели только уже загруженных модулей (их настраивает `_setup_models__`), моделей самого модуля в новой версии там ещё нет. Поэтому в pre-скриптах работают SQL-ем.
2. `load_openerp_module` импортирует Python-пакет `odoo.addons.<name>`. В этот момент классы моделей только «объявляются» и запоминаются метаклассом, в реестр они ещё не попали.
3. `pre_init_hook` — только при установке, тоже до регистрации моделей модуля.
4. `registry.load(package)` — классы модуля добавляются в реестр.

odoo/orm/registry.py, Registry.load

```python
for cache in self.__caches.values():
    cache.clear()

reset_cached_properties(self)
self._field_trigger_trees.clear()
self._is_modifying_relations.clear()

model_names = []
for model_def in models.MetaModel._module_to_models__.get(module.name, []):
    # models register themselves in self.models
    model_cls = model_classes.add_to_registry(self, model_def)
    model_names.append(model_cls._name)

return model_names
```

Связка «импорт → реестр»: при импорте метакласс `MetaModel` раскладывает определения классов по модулям в `_module_to_models__`, а `Registry.load` для текущего модуля прогоняет каждое через `add_to_registry`. Поэтому порядок, в котором модули проходят этот цикл, и есть порядок слоёв в итоговом классе модели. Кэши и деревья триггеров сбрасываются, так как состав полей мог измениться. Возвращаются только **напрямую** затронутые модели; docstring предупреждает, что для полного списка нужен `descendants`.

```python
if update_operation:
    model_names = registry.descendants(model_names, '_inherit', '_inherits')
    models_updated |= model_names
    models_to_check -= model_names
    registry._setup_models__(env.cr, [])  # incremental setup
    registry.init_models(env.cr, model_names, {'module': package.name}, update_operation == 'install')
elif update_module and package.state != 'to remove':
    # The current module has simply been loaded. The models extended by this module
    # and for which we updated the schema, must have their schema checked again.
    ...
    model_names = registry.descendants(model_names, '_inherit', '_inherits')
    models_to_check |= model_names & models_updated
```

- `descendants` расширяет список: если модуль добавил поле в `res.partner`, затронуты и все модели, которые наследуют `res.partner` через `_inherit` с новым именем или через `_inherits`.
- `_setup_models__` — настройка полей (детально в уроке 3), `init_models` — создание и изменение таблиц и колонок, запись в `ir.model`/`ir.model.fields`.
- Ветка `elif` — тонкое место: модуль не обновляется, но он расширяет модель, схему которой только что поменял другой модуль. Тогда схема проверяется ещё раз позже (`models_to_check`), например, чтобы применить `required=True`, добавленный этим расширением.

```python
    if update_operation == 'install':
        load_data(env, idref, 'init', kind='data', package=package)
        if install_demo and package.demo_installable:
            package.demo = load_demo(env, package, idref, 'init')
    else:  # 'upgrade' or 'reinit'
        module.write(module.get_values_from_terp(package.manifest))
        mode = 'update' if update_operation == 'upgrade' else 'init'
        load_data(env, idref, mode, kind='data', package=package)
    ...
    migrations.migrate_module(package, 'post')
...
registry._init_modules.add(package.name)
if update_operation:
    if update_operation == 'install':
        post_init = package.manifest.get('post_init_hook')
        if post_init:
            getattr(py_module, post_init)(env)
    ...
    module.write({'state': 'installed', 'latest_version': ver})
    package.state = 'installed'
    module.env.flush_all()
    module.env.cr.commit()
```

- Данные (`data`, потом demo) грузятся после создания схемы. При upgrade режим `'update'`, при reinit — `'init'`.
- **post-миграция** идёт после загрузки данных модуля, но **до** `post_init_hook`.
- После каждого установленного или обновлённого модуля — `commit()`. Значит, при падении на десятом модуле первые девять уже закоммичены в состоянии `installed`. Это объясняет «полуобновлённые» базы после неудачного `-u all`.
- Там же: предупреждение о моделях без `ir.model.access` с готовой CSV-строкой, а при `test_enable` — запуск тестов `at_install` сразу после модуля, до загрузки следующих.

## Коротко

::: tip
- Порядок загрузки = сортировка по `(phase, depth, order_name)`; depth — самый длинный путь до base; при равной глубине решает алфавит.
- В режиме load фаз две (base и всё остальное), в режиме update устанавливаемые и неустанавливаемые модули разводятся по разным фазам.
- `-i/-u` только меняют state в `ir_module_module`; грузит модули цикл шага 3.
- Для одного модуля: pre-миграция → импорт Python → pre\_init\_hook → `registry.load` → setup + init\_models → data/demo → post-миграция → post\_init\_hook → commit.
- `registry.load` через `add_to_registry` накладывает классы модуля на реестр в порядке обхода графа. Это фундамент для MRO, который разберём в следующем уроке.
:::

## Практика (на локальном Odoo 19)

1. Создайте три пустых модуля: `zz_alpha` (depends: `base`), `aa_beta` (depends: `base`) и `mm_gamma` (depends: `zz_alpha`, `contacts`). В каждом унаследуйте `res.partner` и переопределите `_compute_display_name` (или любой свой метод) с `_logger.info` до и после `super()`.
2. Установите все три одной командой `-i` и запустите с `--log-handler=odoo.modules.loading:DEBUG`, чтобы видеть строки «Loading module X (n/N)». Сначала запишите на бумаге ожидаемый порядок (фаза, глубина, имя), потом сравните с логом.
3. Перезапустите без `-i` (режим load) и сравните порядок. Затем сделайте `-u zz_alpha` и посмотрите, что изменилось.
4. В `odoo-bin shell` выполните `[c.__module__ for c in type(env['res.partner']).__mro__][:10]` и вызовите переопределённый метод. Сопоставьте порядок логов с порядком загрузки.

## Вопросы

1. Модуль `x` зависит от `base` и `sale`, модуль `y` — только от `mail`. Оба установлены, сервер стартует без `-u`. Какой из них загрузится раньше и почему? Что изменится, если они окажутся на одной глубине?
2. Запуск с `-u a -i b`, где установленный `a` добавляет в `depends` новый модуль `b`. В каких фазах окажутся `a` и `b` и почему это важно для того, что `a` видит во время своего обновления?
3. Почему в pre-миграции модуля нельзя рассчитывать на поля и методы, которые этот модуль определяет в новой версии? Опирайтесь на порядок вызовов в `load_module_graph`.
4. Зачем `load_module_graph` вызывает `registry.descendants(model_names, '_inherit', '_inherits')`, и что сломалось бы в схеме БД, если бы обновлялись только модели из `registry.load`?
5. `-u all` падает с ошибкой в post-миграции 40-го модуля из 120. В каком состоянии окажется база (какие модули `installed`, что откатится) и почему?

Источники: ветка 19.0 репозитория odoo/odoo — [module\_graph.py](https://github.com/odoo/odoo/blob/19.0/odoo/modules/module_graph.py), [loading.py](https://github.com/odoo/odoo/blob/19.0/odoo/modules/loading.py), [registry.py](https://github.com/odoo/odoo/blob/19.0/odoo/orm/registry.py).
