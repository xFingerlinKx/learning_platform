---
title: 'Monkey patching: механика, риски, безопасный рецепт и итог модуля 1.2'
slug: monkey-patching
direction: backend
module: metaclasses-imports
order: 120
level: advanced
kind: lesson
est_minutes: 30
summary: Почему monkey patching работает, чем он опасен, где уместен и как писать безопасный патч; итог модуля про метаклассы и импорты.
outcomes:
- Патч как новая привязка имени
- Патч класса против патча экземпляра
- Риски и безопасный рецепт патча
- Где патч уместен, примеры из Odoo
prerequisites: []
tags:
- python
- monkey-patching
- metaprogramming
- odoo
applies_to:
- python-3.13
- odoo-19
sources:
- title: unittest.mock
  url: https://docs.python.org/3/library/unittest.mock.html#where-to-patch
- title: Descriptor HowTo Guide
  url: https://docs.python.org/3/howto/descriptor.html
- title: Data model — Special method lookup
  url: https://docs.python.org/3/reference/datamodel.html#special-method-lookup
- title: The import system — Python Language Reference
  url: https://docs.python.org/3/reference/import.html
- title: gevent — Monkey patching
  url: https://www.gevent.org/api/gevent.monkey.html
- title: odoo/_monkeypatches/__init__.py
  url: https://github.com/odoo/odoo/blob/19.0/odoo/_monkeypatches/__init__.py
status: published
updated: 2026-12-09
lang: ru
---

В Odoo ты почти наверняка видел (а может, и писал) код вида `SomeClass.method = my_method` в `post_load` или прямо на уровне модуля аддона, чтобы поправить поведение библиотеки или ядра. Это monkey patching: замена атрибута чужого модуля или класса во время выполнения. Сегодня разберём, **почему он вообще работает** (это прямое следствие уроков #1, #4 и #11), почему он «работает не везде», как писать патч, который не стыдно показать на ревью, и как устроен ленивый патчер в самом Odoo 19, который построен ровно на `MetaPathFinder` из прошлого урока. В конце — итог модуля 1.2.

## 1. Механика: патч — это просто новая привязка имени

В Python нет отдельной сущности «метод класса», зашитой при компиляции. Есть пространства имён — словари: `module.__dict__`, `cls.__dict__`, `obj.__dict__`. Вызов `json.dumps(x)` компилируется в `LOAD_GLOBAL json` → `LOAD_ATTR dumps` → `CALL`. Поиск атрибута происходит **в момент вызова**. Значит, если между импортом и вызовом кто-то сделал `json.dumps = other`, то вызов найдёт `other`.

Отсюда главное правило, которое стоит запомнить дословно (так оно сформулировано и в документации `unittest.mock`, раздел «Where to patch»):

> Патчить нужно там, где имя **ищут**, а не там, где объект **определён**.

Патч меняет одну привязку в одном словаре. Все, кто идёт к объекту через этот словарь, видят новое значение. Все, кто уже держит ссылку на старый объект, — нет.

```py
import json
from json import dumps            # копия ссылки в globals() нашего модуля

orig = json.dumps
json.dumps = lambda *a, **k: "PATCHED"

print(json.dumps({}))  # PATCHED: поиск идёт через json.__dict__
print(dumps({}))       # {}: у нас своя ссылка на старую функцию
json.dumps = orig
```

### Где «прячутся» старые ссылки

- `from x import f` — копия ссылки в `globals()` импортирующего модуля (урок #11). Именно поэтому `gevent.monkey.patch_all()` требуют вызывать **первой строкой** программы: всё, что успело сделать `from socket import socket` раньше, останется с оригиналом.
- Значения аргументов по умолчанию: `def f(cb=json.loads)` вычисляется один раз при `def`.
- Замыкания и уже созданные объекты: callback, сохранённый в словаре обработчиков, связанный метод `handler = obj.method`, `functools.partial`.
- Реестры: если библиотека при импорте положила функцию в свой dict (`HANDLERS["json"] = parse_json`), патч `module.parse_json` её не затронет — патчить надо сам реестр.

## 2. Патч класса vs патч экземпляра

Здесь работает алгоритм `obj.attr` из урока #1 и поиск спецметодов на типе из урока #4:

```py
class P:
    def __init__(self, x): self.x = x
    def __eq__(self, o): return self.x == o.x
    def hello(self): return "orig"
    @property
    def name(self): return "prop"

a, b = P(1), P(1)
a.__eq__ = lambda o: False
print(a == b)          # True: == ищет __eq__ на type(a), экземпляр игнорируется
P.__eq__ = lambda s, o: False
print(a == b)          # False: setattr на типе обновил C-слот (update_slot)

a.hello = lambda: "inst"
print(a.hello(), P(2).hello())   # inst orig: функция — non-data дескриптор,
                                 # __dict__ экземпляра её перекрывает
a.name = "x"           # AttributeError: property — data-дескриптор, он главнее __dict__

str.upper = lambda s: s
# TypeError: cannot set 'upper' attribute of immutable type 'str'
```

Выводы:

- Патч на **классе** виден всем экземплярам, включая уже созданные, и всем подклассам, которые этот метод не переопределили (поиск идёт по MRO).
- Патч на **экземпляре** работает только для обычных методов и только для явных вызовов `obj.m()`; спецметоды (`__eq__`, `__len__`, `__iter__`…) через экземпляр не подменить. Функция, положенная в экземпляр, не связывается: `self` не передаётся.
- Встроенные и статические C-типы (`str`, `dict`, `datetime.datetime`) неизменяемы. Обходной путь — патчить ссылку на тип в модуле-потребителе (`mymodule.datetime = FakeDatetime`), так делает, например, библиотека freezegun.

## 3. Чем monkey patching опасен

1. **Глобальность.** Патч живёт на уровне процесса: все потоки, все запросы, все базы данных в этом процессе. Для Odoo это особенно важно: код аддона попадает в `sys.modules` один раз на процесс, и патч на уровне модуля или в `post_load` действует и на базы, где аддон **не установлен**.
2. **Невидимость.** Читая код библиотеки, ты видишь одно поведение, а работает другое. Трассировка ошибки ведёт в чужой файл.
3. **Хрупкость к обновлениям.** Патч зависит от внутренней структуры чужого кода: переименовали приватный метод, поменяли сигнатуру, вынесли логику в другой метод — патч молча перестал работать или начал ломать.
4. **Двойное применение.** Модуль импортировали дважды под разными именами, `post_load` вызвался повторно, тесты перезапустили инициализацию — и обёртка обернула обёртку.
5. **Конфликты.** Два аддона патчат один и тот же метод. Если оба вызывают сохранённый «оригинал», то второй сохранит уже пропатченную версию — цепочка получится, но её порядок определяется порядком импорта. Если хоть один не вызывает оригинал, патч другого исчезает.
6. **Потокобезопасность.** Подмена атрибута — атомарная операция, но последовательность «прочитать оригинал → записать обёртку» нет. А временный патч на время одного запроса (`with mock.patch(...)`) в многопоточном сервере затронет **все** параллельные запросы.

## 4. Где патч уместен

- **Тесты.** Основная легальная зона: `unittest.mock.patch`, с гарантированным откатом.
- **Исправление бага в зависимости**, которую нельзя быстро обновить: точечно, с комментарием, ссылкой на issue и проверкой версии.
- **Инструментирование**: трассировка, метрики (OpenTelemetry instrumentations для `requests`, `psycopg` и др. устроены именно как обёртки над методами библиотек).
- **Сознательные «платформенные» патчи**, как у gevent или у самого Odoo (раздел 6), — в одном месте, в начале процесса, с документацией.

И почти всегда сначала стоит проверить альтернативы: подкласс и внедрение зависимости (передать свой `Session`, свой `json_encoder`), адаптер-обёртку, точки расширения библиотеки (hooks, сигналы, entry points, настройки), а в Odoo — `_inherit` и `super()`.

## 5. Безопасный рецепт патча

```py
import functools, threading

_MISSING = object()
_lock = threading.Lock()

def wrap_method(owner, name, *, marker="_mentor_patched"):
    """Декоратор: заворачивает owner.name, вызывая оригинал. Идемпотентен."""
    def decorator(wrapper):
        with _lock:
            original = owner.__dict__.get(name, _MISSING)
            if original is _MISSING:
                raise AttributeError(f"{owner.__name__}.{name} не определён на самом классе")
            if getattr(original, marker, False):
                return original                   # уже пропатчено: не оборачиваем второй раз
            @functools.wraps(original)
            def patched(*args, **kwargs):
                return wrapper(original, *args, **kwargs)
            setattr(patched, marker, True)
            patched.__wrapped_original__ = original
            setattr(owner, name, patched)
            return patched
    return decorator

import requests

@wrap_method(requests.Session, "request")
def logged(original, self, method, url, *args, **kwargs):
    print("->", method, url)
    return original(self, method, url, *args, **kwargs)
```

Что здесь важно и о чём спрашивают на ревью:

- Патчим **класс** `requests.Session.request`, а не функцию `requests.get`: все пути (`requests.get`, `requests.post`, любая `Session`) в итоге идут в `Session.request`, а ссылку на метод класса никто не копирует через `from ... import`.
- Берём оригинал из `owner.__dict__`, а не через `getattr`: `getattr` вернул бы унаследованный атрибут или уже связанный/обёрнутый дескриптором объект (для `classmethod` и `staticmethod` это критично).
- Вызываем оригинал, а не копию его логики — так патч переживает обновление библиотеки.
- Маркер делает патч идемпотентным; `functools.wraps` сохраняет имя, docstring и `__wrapped__` для отладки и `inspect.signature`.
- Если поведение зависит от версии библиотеки, проверь её явно (`importlib.metadata.version("requests")`) и падай громко, а не молча.
- Для временного патча — только контекстный менеджер или `mock.patch` с откатом в `finally`, и только там, где нет параллельных потоков.

## 6. Мост в Odoo 19

### 6.1. `odoo/_monkeypatches`: ленивый патчер на import hook

В Odoo 19 все патчи сторонних и стандартных библиотек собраны в пакет `odoo/_monkeypatches/`: `csv.py`, `requests.py`, `werkzeug.py`, `num2words.py`, `lxml.py`, `zeep.py`, `pytz.py` и другие. Каждый файл назван по имени модуля, который он патчит, и определяет функцию `patch_module()`. Запускает всё `odoo/init.py`: `from . import _monkeypatches; _monkeypatches.patch_init()`.

Самое интересное — как патч применяется. Упрощённо (по `odoo/_monkeypatches/__init__.py`, ветка 19.0):

```py
class PatchImportHook:
    def __init__(self):
        self.hooks = set()

    def add_hook(self, fullname):
        self.hooks.add(fullname)
        if fullname in sys.modules:        # модуль уже импортирован —
            patch_module(fullname)         # патчим сразу

    def find_spec(self, fullname, path=None, target=None):
        if fullname not in self.hooks:
            return None                    # не наш модуль — пусть ищут другие finders
        idx = sys.meta_path.index(self)
        for finder in sys.meta_path[idx + 1:]:
            spec = finder.find_spec(fullname, path, target)
            if spec is not None:
                def exec_module(module, exec_module=spec.loader.exec_module):
                    exec_module(module)                 # сначала тело модуля
                    patch_module(module.__name__)       # потом патч
                spec.loader = SimpleNamespace(create_module=spec.loader.create_module,
                                              exec_module=exec_module)
                return spec
        raise ImportError(...)

HOOK_IMPORT = PatchImportHook()
sys.meta_path.insert(0, HOOK_IMPORT)
```

Это ровно практикум урока #11: свой finder в начале `sys.meta_path`, который делегирует поиск остальным finders и подменяет loader. Выигрыш: тяжёлые библиотеки (`zeep`, `xlsxwriter`, `num2words`) не импортируются на старте сервера ради патча — патч применится в момент первого импорта, сразу после выполнения тела модуля и **до** того, как кто-то получит ссылку на его функции. А если модуль уже был импортирован раньше, `add_hook` пропатчит его немедленно.

Два примера, что внутри:

- `csv.py`: `csv.field_size_limit(500 * 1024 * 1024)` (по умолчанию лимит поля 128 КиБ, а при импорте картинок в CSV этого мало) и регистрация диалекта `"UNIX"`.
- `requests.py`: если установлен `simplejson`, `requests.Response.json` заменяется обёрткой, которая перевыбрасывает `simplejson.JSONDecodeError` как стандартный `json.JSONDecodeError`. Обрати внимание: патчится **метод класса** и вызывается сохранённый оригинал — тот же рецепт, что в разделе 5.

### 6.2. `_inherit` — «санкционированный» monkey patching

Наследование моделей по `_inherit` решает ту же задачу «поменять поведение чужого кода», но без глобальной подмены: реестр каждой базы собирает свой класс модели из классов установленных в ней аддонов, порядок задаёт граф `depends`, а `super()` идёт по MRO (уроки #3 и #8). Поэтому:

- методы моделей — только через `_inherit` и `super()`, никогда не `SaleOrder.action_confirm = ...` на классе из `odoo.addons.sale.models.sale_order`: такой патч действует на все базы процесса, игнорирует `depends` и ломается при апгрейде;
- `post_load` и патчи на уровне модуля — только для кода вне ORM (библиотеки, контроллеры, утилиты), и с пониманием, что они глобальны для процесса.

### 6.3. Тесты Odoo

В `odoo/tests/common.py` у `BaseCase` есть обёртки над `unittest.mock`: `self.patch(obj, key, val)` делает `patch.object(obj, key, val).start()` и регистрирует `addCleanup(patcher.stop)`; есть классовые варианты `classPatch` и `startClassPatcher` с `addClassCleanup`. Это правильный способ патчить в тестах: откат гарантирован даже при упавшем assert.

## 7. Итог модуля 1.2

Модуль 1.2 закрыт уроками #8–#12. Короткая шпаргалка, которую стоит уметь рассказать без подсказок:

| Тема | Что нужно помнить | Урок |
| --- | --- | --- |
| Создание класса | выбор метакласса → `__prepare__` → тело в namespace → `type.__new__` (там `__set_name__`, затем `__init_subclass__`) → `Meta.__init__` | #8 |
| Объект | `type.__call__` → `__new__` → `__init__` (только если вернулся экземпляр класса) | #9 |
| Без метакласса | декоратор класса, `__init_subclass__`, `__set_name__` закрывают большинство задач | #10 |
| Импорт | модуль в `sys.modules` **до** exec; finders → spec → loader; `from x import y` требует готовый атрибут | #11 |
| Monkey patching | патчить там, где ищут; класс, а не экземпляр; вызывать оригинал; идемпотентность и откат | #12 |
| Odoo | `MetaModel` собирает классы по модулям, реестр строит итоговый класс из `_inherit`, `odoo.addons` — namespace-пакет, `_monkeypatches` — ленивый import hook | #8–#12 |

Практика модуля (реестр мини-ORM через метакласс и через `__init_subclass__`, механизм `_inherit` по имени) была в уроках #8 и #10. Если она ещё не доделана — сейчас хороший момент, потому что дальше модуль 1.3 (CPython: объекты, память, GC, GIL) уйдёт от метапрограммирования в устройство интерпретатора.

## Практическое задание

1. **Ловушка `from`-импорта.** Сделай пакет `shop/` с модулями `prices.py` (функция `get_rate()`), `report_a.py` (`import prices` и вызов `prices.get_rate()`) и `report_b.py` (`from prices import get_rate`). Из `main.py` пропатчь `prices.get_rate` и покажи, что видит только `report_a`. Затем сделай так, чтобы патч увидели оба, **тремя** способами: патчем в `report_b`, патчем до импорта `report_b`, и переделкой `report_b` без изменения тестового кода. Какой способ ты выбрал бы в продакшне и почему?
2. **Свой ленивый патчер.** Повтори схему `PatchImportHook` из Odoo: finder, который применяет `patch_module()` к модулю `slowlib` сразу после его импорта (и сразу, если он уже импортирован). Проверь двумя сценариями: хук ставится до `import slowlib` и после. Добавь идемпотентность через маркер из раздела 5.
3. **Ревью.** Найди в своих Odoo-проектах (или в OCA-модулях, которые используешь) один monkey patch вне `_inherit`. Ответь: что он патчит, глобален ли он для всех баз процесса, вызывает ли оригинал, переживёт ли апгрейд — и как его переписать безопаснее.

## Вопросы как на собеседовании

1. Что такое «патчить там, где ищут, а не там, где определено»? Приведи два случая, когда `mock.patch("pkg.module.func")` не влияет на код, который вызывает `func`, и как это исправить.
2. Почему `obj.__eq__ = ...` не меняет результат `obj == other`, а `obj.method = ...` меняет результат `obj.method()`? Что произойдёт, если попробовать подменить `property` на экземпляре?
3. Коллега в аддоне Odoo в `post_load` заменил `SaleOrder._prepare_invoice` на свою функцию. Назови минимум три проблемы этого решения на многобазовом сервере и предложи правильную реализацию.

## Источники

- [`unittest.mock`](https://docs.python.org/3/library/unittest.mock.html#where-to-patch)[ — Where to patch](https://docs.python.org/3/library/unittest.mock.html#where-to-patch)
- [Descriptor HowTo Guide](https://docs.python.org/3/howto/descriptor.html)
- [Data model — Special method lookup](https://docs.python.org/3/reference/datamodel.html#special-method-lookup)
- [The import system — Python Language Reference](https://docs.python.org/3/reference/import.html)
- [gevent — Monkey patching](https://www.gevent.org/api/gevent.monkey.html)
- [odoo/\_monkeypatches/\_\_init\_\_.py](https://github.com/odoo/odoo/blob/19.0/odoo/_monkeypatches/__init__.py), [odoo/\_monkeypatches/requests.py](https://github.com/odoo/odoo/blob/19.0/odoo/_monkeypatches/requests.py), [odoo/tests/common.py](https://github.com/odoo/odoo/blob/19.0/odoo/tests/common.py) (ветка 19.0)
