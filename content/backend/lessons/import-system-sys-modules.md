---
title: 'Система импорта: sys.modules, finders/loaders, циклические импорты'
slug: import-system-sys-modules
direction: backend
module: metaclasses-imports
order: 110
level: advanced
kind: lesson
est_minutes: 30
summary: 'Что на самом деле делает import: sys.modules, finders и loaders, __pycache__, стоимость импорта и механизм циклических импортов.'
outcomes:
- Путь import x от байткода до exec
- Почему from x import y хрупче
- Что кэширует __pycache__
- Механизм и решения циклических импортов
prerequisites: []
tags:
- python
- import
- sys-modules
- modules
applies_to:
- python-3.13
- odoo-19
sources:
- title: The import system — Python Language Reference
  url: https://docs.python.org/3/reference/import.html
- title: importlib
  url: https://docs.python.org/3/library/importlib.html
- title: PEP 451 — A ModuleSpec Type for the Import System
  url: https://peps.python.org/pep-0451/
- title: PEP 420 — Implicit Namespace Packages
  url: https://peps.python.org/pep-0420/
- title: PEP 3147 — PYC Repository Directories
  url: https://peps.python.org/pep-3147/
- title: PEP 810 — Explicit lazy imports
  url: https://peps.python.org/pep-0810/
status: published
updated: 2026-12-09
lang: ru
---

Разработчик на Odoo тысячи раз пишет `from odoo import models, fields` и `from odoo.addons.sale.models.sale_order import ...`, и, скорее всего, хотя бы раз сталкивался с `ImportError` на циклическом импорте или «странное» поведение после правки файла без перезапуска. Сегодня разберём, что на самом деле делает строка `import x`: от байткода `IMPORT_NAME` до `exec` тела модуля, почему модуль кладётся в `sys.modules` **до** выполнения (и почему из-за этого вообще возможны циклы), как устроены finders и loaders, что лежит в `__pycache__`, и как Odoo превращает папки из `addons_path` в пакеты `odoo.addons.*`. В конце — практикум: свой import hook.

## 1. Что делает `import x`: путь от байткода до `exec`

```py
import dis
dis.dis("import json.decoder as d")
#  LOAD_CONST   0
#  LOAD_CONST   None
#  IMPORT_NAME  json.decoder
#  IMPORT_FROM  decoder      (для "as d" на подмодуле)
#  STORE_NAME   d
```

`IMPORT_NAME` вызывает `builtins.__import__`, а тот уходит в чистый Python: `importlib._bootstrap._find_and_load` (да, механизм импорта CPython в основном написан на Python и «заморожен» в бинарник интерпретатора). Алгоритм для имени `json.decoder`:

1. **Сначала родитель.** Импортируется `json` (рекурсивно по тому же алгоритму). У пакета есть `__path__` — список каталогов, где искать подмодули.
2. **Проверка кэша.** Если `"json.decoder"` уже в `sys.modules` — вернуть его. Никакого повторного выполнения. Это главный кэш импорта.
3. **Блокировка модуля.** Берётся per-module lock (`_ModuleLockManager`), чтобы два потока не выполнили один модуль дважды. Есть детектор дедлока для циклических импортов между потоками.
4. **Поиск spec.** По очереди опрашиваются объекты из `sys.meta_path`: `finder.find_spec(fullname, path, target)`. Первый, кто вернул `ModuleSpec`, побеждает. По умолчанию там три finder'а: `BuiltinImporter` (модули, вкомпилированные в интерпретатор, например `sys`), `FrozenImporter` (замороженные, например сам `importlib._bootstrap`), `PathFinder` (файлы по `sys.path` или по `__path__` родителя).
5. **Создание модуля.** `loader.create_module(spec)` (обычно `None` = «создай стандартный `ModuleType`»), затем `_init_module_attrs`: `__name__`, `__spec__`, `__loader__`, `__file__`, `__path__` (для пакетов), `__package__`, `__cached__`.
6. **Модуль кладётся в `sys.modules[name]` — ещё пустым.**
7. **`loader.exec_module(module)`** — выполняет код модуля в его `__dict__`. Для `.py` это: прочитать/скомпилировать (или взять `.pyc`) и `exec(code, module.__dict__)`.
8. **Ошибка в теле** — запись удаляется из `sys.modules` (чтобы следующий импорт попробовал заново).
9. **Привязка к родителю:** `setattr(sys.modules["json"], "decoder", module)`. Именно поэтому после `import json.decoder` работает `json.decoder.JSONDecoder`.
10. **Связывание имени** в текущем namespace: `import json.decoder` кладёт в локальные имена `json` (верхний пакет!), а `import json.decoder as d` — сам подмодуль.

Шаг 6 — ключ ко всему остальному уроку. Модуль виден в `sys.modules` раньше, чем выполнена хотя бы одна его строка. Это и защита от бесконечной рекурсии при циклах, и источник «частично инициализированных» модулей.

### `PathFinder`, `sys.path_hooks` и `FileFinder`

`PathFinder` сам ничего не читает. Для каждой записи из `sys.path` (или `__path__` пакета) он берёт из `sys.path_importer_cache` (или создаёт через `sys.path_hooks`) **path entry finder** — обычно `FileFinder` для каталога, `zipimporter` для zip-архива. `FileFinder` кэширует листинг каталога (с проверкой mtime каталога) и пробует расширения в порядке: модули-расширения (`.so`/`.pyd`), исходники `.py`, байткод `.pyc` без исходника. Отсюда практические следствия:

- если ты создал файл на лету в уже просканированном каталоге, иногда нужен `importlib.invalidate_caches()`;
- порядок `sys.path` решает, какой `json.py` найдётся: свой файл `email.py` рядом со скриптом затеняет stdlib. В 3.13 Python даже подсказывает «consider renaming ... if it has the same name as a library».

| Уровень | Объект | Где живёт | Что делает |
| --- | --- | --- | --- |
| meta path finder | `BuiltinImporter`, `FrozenImporter`, `PathFinder`, свой hook | `sys.meta_path` | решает «могу ли найти этот fullname» |
| path entry finder | `FileFinder`, `zipimporter` | `sys.path_importer_cache` (создаются через `sys.path_hooks`) | ищет в одном каталоге/архиве |
| loader | `SourceFileLoader`, `ExtensionFileLoader`, свой | `spec.loader` | создаёт и выполняет модуль |
| spec | `ModuleSpec` | `module.__spec__` | паспорт: имя, loader, origin, `submodule_search_locations` |

### Пакеты: обычные и namespace (PEP 420)

- **Обычный пакет** — каталог с `__init__.py`. При импорте `pkg.sub` сначала **выполняется** `pkg/__init__.py`. Тяжёлый `__init__.py` с кучей импортов = медленный импорт любого подмодуля.
- **Namespace-пакет** — каталог без `__init__.py`. Его `__path__` — особый `_NamespacePath`, который может собирать **несколько каталогов** с одним именем из разных мест `sys.path`. Именно на этом построен `odoo.addons` (раздел 5).

## 2. `from x import y` и почему это хрупче, чем `import x`

```py
from odoo.addons.sale.models import sale_order
```

Это `IMPORT_NAME odoo.addons.sale.models` с непустым `fromlist`, а затем `IMPORT_FROM sale_order`. `IMPORT_FROM` делает `getattr(module, "sale_order")`; если атрибута нет, с Python 3.7 пробует `sys.modules["odoo.addons.sale.models.sale_order"]` и, если надо, импортирует подмодуль через `_handle_fromlist`.

Важная разница:

- `import orders` — нужен только **объект модуля** (а он есть в `sys.modules` сразу после шага 6). Атрибуты читаются позже, в момент вызова: `orders.get_order()`.
- `from orders import get_order` — атрибут нужен **прямо сейчас**. Если модуль ещё на середине своего `exec`, имени там нет → `ImportError`.

## 3. `__pycache__` и `.pyc`: что кэшируется, а что нет

`SourceFileLoader` перед выполнением ищет `__pycache__/orders.cpython-313.pyc` (суффикс — `sys.implementation.cache_tag`, разные версии Python не мешают друг другу). Заголовок `.pyc` — 16 байт:

| Байты | Содержимое |
| --- | --- |
| 0–3 | magic number версии байткода (`importlib.util.MAGIC_NUMBER`) |
| 4–7 | флаги (PEP 552): 0 = проверка по времени, иначе hash-based |
| 8–15 | mtime + размер исходника **или** SipHash исходника |

Дальше — `marshal`-дамп code object. Если magic или mtime/размер не совпали — исходник перекомпилируется и `.pyc` переписывается (если есть права на запись; иначе просто компилируется в память).

Что важно понимать на senior-уровне:

- `.pyc` ускоряет **только загрузку** (пропускаем парсинг и компиляцию), но не выполнение. Тело модуля всё равно исполняется при каждом старте процесса.
- Сравнение по mtime может обмануть при деплое, где время файлов сохраняется/обнуляется (reproducible builds, некоторые Docker-слои). Для этого есть hash-based `.pyc`: `python -m compileall --invalidation-mode checked-hash`.
- `PYTHONDONTWRITEBYTECODE=1` или `-B` отключает запись (часто ставят в Docker-образах, но тогда каждый старт компилирует заново — для Odoo с тысячами модулей это заметные секунды; лучше прогреть `compileall` на этапе сборки образа).
- Импорт `.pyc` без исходника возможен, только если `.pyc` лежит **рядом** (не в `__pycache__`) — «sourceless distribution».

## 4. Что выполняется при импорте и как это измерить

Импорт = выполнение **всего верхнего уровня** модуля: `def` и `class` создают объекты (для классов — вся цепочка из уроков #8–#10: `__prepare__`, `MetaModel.__new__`, `__set_name__`, `__init_subclass__`), плюс любые побочные эффекты: подключение к БД, чтение конфигов, регистрация в глобальных реестрах.

Отсюда правило: верхний уровень модуля должен быть **дешёвым и детерминированным**. Побочные эффекты — в функции, которые явно вызывает точка входа.

Измерить, кто тормозит старт:

```bash
python -X importtime -c "import requests" 2> imports.log
# import time: self [us] | cumulative | imported package
# import time:       ...  |      ...   |   urllib3
```

Для Odoo попробуй `python -X importtime odoo-bin --help 2> odoo-import.log` и посмотри, какие библиотеки на верхнем уровне тянут больше всего (часто это тяжёлые зависимости кастомных модулей, импортированные «на всякий случай»).

## 5. Циклические импорты: механизм и решения

```py
# orders.py
from partners import get_partner
def get_order(): return "SO001"

# partners.py
from orders import get_order
def get_partner(): return "Azure"
```

`import orders` → `orders` в `sys.modules` (пустой) → выполняется строка 1 → `import partners` → `partners` в `sys.modules` → его строка 1: `from orders import get_order` → `orders` **найден в кэше**, но его `exec` остановился на строке 1, `get_order` ещё не определён → `ImportError`. На Python 3.8–3.12 сообщение `cannot import name 'get_order' from partially initialized module 'orders' (most likely due to a circular import)`; на 3.13 я получил `cannot import name 'get_order' from 'orders' (consider renaming ...)` — текст зависит от версии, механизм тот же.

Цикл сам по себе не ошибка: если бы в `partners.py` было `import orders`, а `orders.get_order()` вызывался внутри функции, всё бы работало (проверено на 3.13). Ломает цикл **использование имени во время импорта**.

**Тактические решения** (лечат симптом):

1. `import module` вместо `from module import name`, и обращение `module.name` в момент вызова.
2. Локальный импорт внутри функции (дёшево после первого раза: это просто поиск в `sys.modules`).
3. Импорт только для типов: `from __future__ import annotations` + `if TYPE_CHECKING: from orders import Order`.
4. Ленивые импорты: `importlib.util.LazyLoader` сегодня; PEP 810 (явный `lazy import`) принят для Python 3.15.

**Архитектурные решения** (лечат причину — цикл в графе зависимостей = два модуля на самом деле одна единица или границы проведены неверно):

1. Вынести общее в третий модуль, от которого зависят оба (`common/types.py`).
2. Инверсия зависимостей: нижний слой определяет интерфейс (`Protocol`), верхний его реализует.
3. **Связывание по имени через реестр** вместо прямого импорта класса — ровно то, что делает Odoo.
4. События/хуки вместо прямых вызовов «вверх».

На собеседовании ответ «переставлю импорт в функцию» — middle. Senior показывает граф: «цикл говорит, что `orders` и `partners` знают друг о друге; вынесу контракт в отдельный модуль или свяжу их через реестр».

## 6. Мост в Odoo 19: как папка из `addons_path` становится `odoo.addons.sale`

**`odoo.addons` — namespace-пакет.** При старте `odoo.modules.module.initialize_sys_path()` расширяет `odoo.addons.__path__` каталогами из `--addons-path` (плюс встроенный `odoo/addons` и data dir). Поэтому твой `custom_addons/my_module` импортируется как `odoo.addons.my_module`, хотя физически лежит совсем в другом месте: `PathFinder` ищет подмодуль по `__path__` родителя, а не по `sys.path`. Порядок путей в `addons_path` = порядок поиска: два модуля с одинаковым именем в разных каталогах — выигрывает первый. (В старых версиях, до перехода на чистый namespace-пакет, Odoo ставил свой meta path finder в `sys.meta_path`, например чтобы алиас `openerp.addons.*` вёл на `odoo.addons.*`.)

**Импорт модуля = регистрация моделей.** При загрузке реестра `odoo/modules/loading.py` проходит граф модулей в порядке зависимостей (`depends` из манифеста) и для каждого вызывает `load_openerp_module(name)` из `odoo/modules/module.py`: тот делает `__import__('odoo.addons.<name>')`, а затем, если в манифесте задан `post_load`, вызывает эту функцию модуля. Выполнение `__init__.py` → `from . import models` → выполняются `class SaleOrder(models.Model)` → `MetaModel.__new__` кладёт класс в `_module_to_models` (урок #8). Затем `Registry.load()` собирает финальные классы по `_inherit`. То есть порядок импорта напрямую определяет порядок баз в MRO собранной модели (урок #3).

**Почему в Odoo почти не бывает циклических импортов между аддонами:** модели связаны **по строковому имени** — `fields.Many2one("res.partner")`, `self.env["sale.order"]`, `_inherit = "account.move"`. Модуль `sale` не импортирует класс `ResPartner` — он просит реестр. Это архитектурное решение №3 из раздела 5 в чистом виде. Циклы возникают, когда в кастомном коде начинают делать `from odoo.addons.other_module.models.x import SomeHelper` в обе стороны или импортировать классы моделей напрямую ради наследования.

**`post_load` и monkey patching.** Ключ `post_load` в манифесте — имя функции, которую `load_openerp_module` вызывает сразу после импорта модуля (для server-wide модулей — до создания реестров). Это официальное место для monkey patching. Опасность patching'а напрямую следует из механики импорта: `from x import f` копирует **ссылку** в чужой namespace; если ты пропатчил `x.f` позже — у тех, кто уже сделал `from x import f`, остался старый объект. Патчить нужно атрибут там, где его **ищут в момент вызова**, и как можно раньше.

**Почему после правки `.py` нужен рестарт** (или `--dev=reload`): модуль в `sys.modules` уже выполнен, классы уже в реестре. `importlib.reload()` повторно выполняет код в **том же** объекте модуля, но старые классы, на которые ссылается реестр и экземпляры, никуда не деваются — для ORM с метаклассом это рецепт хаоса. Поэтому `--dev=reload` перезапускает весь процесс.

## 7. Пример: свой meta path finder

Модули из словаря вместо файлов (код проверен на Python 3.13):

```py
import sys, importlib.abc, importlib.util

SOURCES = {
    "plugins.hello": "GREETING = 'привет'\nprint('exec', __name__)",
}

class DictFinder(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path, target=None):
        if fullname == "plugins":   # пакет-контейнер
            return importlib.util.spec_from_loader(fullname, DictLoader(""), is_package=True)
        if fullname in SOURCES:
            return importlib.util.spec_from_loader(fullname, DictLoader(SOURCES[fullname]))
        return None                 # «не моё» — пусть ищут следующие finder'ы

class DictLoader(importlib.abc.Loader):
    def __init__(self, src): self.src = src
    def create_module(self, spec): return None      # стандартный ModuleType
    def exec_module(self, module):
        code = compile(self.src, f"<dict:{module.__name__}>", "exec")
        exec(code, module.__dict__)

sys.meta_path.insert(0, DictFinder())
import plugins.hello        # exec plugins.hello
import plugins.hello        # тишина: взято из sys.modules
print(plugins.hello.GREETING)                     # привет
print([type(f).__name__ for f in sys.meta_path])  # ['DictFinder', 'type', 'type', 'type']
```

Обрати внимание: три стандартных finder'а — это **классы** (`BuiltinImporter`, `FrozenImporter`, `PathFinder` используются как classmethod-объекты), поэтому `type(f).__name__` даёт `type`.

## 8. Практическое задание

Файл `lesson11.py`, по шагам:

1. **Трассировщик импорта.** Напиши `MetaPathFinder`, который ничего не находит сам (`return None`), а только логирует `fullname`, `path` и время. Вставь его первым в `sys.meta_path`, затем сделай `import json, decimal` и объясни, почему ты видишь не только `json`, но и `json.decoder`, `json.scanner`, `_json`, а при повторном `import json` — ничего.
2. **Цикл на практике.** Создай пакет `shop/` с модулями `orders.py` и `partners.py`, которые импортируют друг друга через `from ... import ...`. Получи `ImportError`, затем почини **тремя** способами: (a) `import module`, (b) локальный импорт, (c) вынос общего контракта в `shop/contracts.py`. Для каждого — одна строка, почему работает.
3. **Плагины для мини-ORM.** Доработай `DictFinder`, чтобы он отдавал модули `addons.<name>` из словаря исходников, где каждый исходник объявляет модель мини-ORM (урок #10) с `_inherit`. Импортируй их в порядке «зависимостей» и покажи, что финальный класс в реестре меняется в зависимости от порядка импорта — так же, как в Odoo порядок загрузки влияет на MRO.
4. **Бонус:** `python -X importtime` на своём Odoo (`odoo-bin --help` или старт с твоей базой) — выпиши топ-5 самых дорогих импортов по `cumulative` и что из них можно сделать ленивым.

## Вопросы как на собеседовании

1. Опиши по шагам, что происходит при `import a.b.c`, если ни один из модулей ещё не импортирован. Когда модуль попадает в `sys.modules` и почему именно тогда?
2. Почему `import orders` в циклической паре часто работает, а `from orders import get_order` падает? Какие решения ты назовёшь тактическими, а какие архитектурными, и как эту проблему обходит Odoo?
3. Ты пропатчил `requests.get` в `post_load` своего модуля, но часть кода всё равно ходит в оригинальный `get`. Почему, и как сделать патч надёжным?

## Источники

- [The import system — Python Language Reference](https://docs.python.org/3/reference/import.html)
- [`importlib`](https://docs.python.org/3/library/importlib.html)[ — The implementation of import](https://docs.python.org/3/library/importlib.html)
- [PEP 451 — A ModuleSpec Type for the Import System](https://peps.python.org/pep-0451/)
- [PEP 420 — Implicit Namespace Packages](https://peps.python.org/pep-0420/)
- [PEP 3147 — PYC Repository Directories](https://peps.python.org/pep-3147/), [PEP 552 — Deterministic pycs](https://peps.python.org/pep-0552/)
- [PEP 810 — Explicit lazy imports](https://peps.python.org/pep-0810/)
- [CPython ](https://github.com/python/cpython/blob/main/Lib/importlib/_bootstrap.py)[`Lib/importlib/_bootstrap.py`](https://github.com/python/cpython/blob/main/Lib/importlib/_bootstrap.py) и [`_bootstrap_external.py`](https://github.com/python/cpython/blob/main/Lib/importlib/_bootstrap_external.py)
- [odoo/modules/module.py](https://github.com/odoo/odoo/blob/19.0/odoo/modules/module.py), [odoo/modules/loading.py](https://github.com/odoo/odoo/blob/19.0/odoo/modules/loading.py) (ветка 19.0)
