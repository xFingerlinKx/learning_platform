---
title: Постепенное внедрение типизации в legacy-проект
slug: gradual-typing-legacy-project
direction: backend
module: typing-data-models
order: 370
level: advanced
kind: lesson
est_minutes: 25
summary: 'Как вводить типизацию в большой legacy-проект по шагам: конфигурация mypy и pyright, baseline, stub-файлы, строгость по модулям и проверки в CI.'
outcomes:
- Почему legacy вообще можно типизировать по кусочку
- 'Неаннотированная функция: mypy молчит, pyright — нет'
- 'Per-module overrides: конфиг миграции в pyproject.toml'
- 'pyright: режимы и точечная строгость'
prerequisites: []
tags:
- python
- typing
- mypy
- legacy
applies_to:
- python-3.13
- odoo-19
sources:
- title: https://mypy.readthedocs.io/en/stable/existing_code.html
  url: https://mypy.readthedocs.io/en/stable/existing_code.html
- title: https://mypy.readthedocs.io/en/stable/config_file.html
  url: https://mypy.readthedocs.io/en/stable/config_file.html
- title: https://mypy.readthedocs.io/en/stable/command_line.html
  url: https://mypy.readthedocs.io/en/stable/command_line.html
- title: https://mypy.readthedocs.io/en/stable/stubgen.html
  url: https://mypy.readthedocs.io/en/stable/stubgen.html
- title: https://mypy.readthedocs.io/en/stable/stubtest.html
  url: https://mypy.readthedocs.io/en/stable/stubtest.html
- title: https://mypy.readthedocs.io/en/stable/installed_packages.html
  url: https://mypy.readthedocs.io/en/stable/installed_packages.html
- title: https://mypy.readthedocs.io/en/stable/error_codes.html
  url: https://mypy.readthedocs.io/en/stable/error_codes.html
- title: https://github.com/microsoft/pyright/blob/main/docs/configuration.md
  url: https://github.com/microsoft/pyright/blob/main/docs/configuration.md
status: published
updated: 2026-12-20
lang: ru
---

Модуль 1.5 · типизация и модели данных, урок 9 (последний): как чекеры обращаются с неаннотированным кодом и откуда в legacy берётся `Any`; что на самом деле включает `--strict` и почему `strict = true` нельзя класть в overrides; per-module overrides в `pyproject.toml` и точечная строгость pyright; чужие библиотеки: `ignore_missing_imports`, stubgen, stubtest, пакеты `-stubs`; MonkeyType; `type: ignore[код]`; «храповик» в CI с отчётами покрытия; порядок внедрения от листьев графа; и как поэтапно типизировать свой модуль Odoo 19 · \~25 минут

В [Урок #29: зачем аннотации — \_\_annotations\_\_ в рантайме, mypy и pyright, рантайм-валидация в pydantic и FastAPI](/directions/backend/lessons/annotations-mypy-pyright-pydantic/) мы разобрали, как устроен чекер, и я пообещал отдельный урок про legacy: «per-module overrides, `--check-untyped-defs`, baseline». Сегодня этот урок. На собеседовании на senior его задают так: «У вас 200 000 строк без аннотаций. Как вы внедрите mypy, чтобы команда не взбунтовалась?» Плохой ответ — «включим `--strict` и починим». Хороший — это план из пяти шагов, у каждого шага есть механизм, и ты знаешь, где этот механизм подводит. Механизмы мы сегодня проверим на живом мини-проекте, а потом перенесём всё на кастомный модуль Odoo 19.

Окружение: CPython **3.14.10** (venv урока), **3.13.5** (для MonkeyType), mypy **2.4.1** (compiled), pyright **1.1.414**, MonkeyType **23.3.0**. Odoo — ветка 19.0, коммит `c647cc9`. Весь вывод ниже — из реальных прогонов, пути укорочены.

## 1. Почему legacy вообще можно типизировать по кусочку

Основу мы прошли в [Урок #29: зачем аннотации — \_\_annotations\_\_ в рантайме, mypy и pyright, рантайм-валидация в pydantic и FastAPI](/directions/backend/lessons/annotations-mypy-pyright-pydantic/): `Any` совместим с любым типом **в обе стороны**, а `object` — только «снизу вверх». Сегодня важно другое: именно это свойство `Any` делает миграцию возможной. Нетипизированная функция для чекера — это `def (x: Any) -> Any`. Типизированный код может её вызывать, она может вызывать типизированный код, и ни одна сторона не ломается. На этом держится постепенная типизация (теория — PEP 483): если убрать аннотацию, программа, которая проходила проверку, продолжит её проходить.

Обратная сторона та же: `Any` **заражает** всё, что из него получено, и ошибки в этой цепочке не видны.

```py
def infect(data: dict[str, Any]) -> int:
    total = data["qty"] * data["price"]   # Any * Any = Any
    reveal_type(total)
    return total.round()                   # ошибки нет

def take_object(v: object) -> None:
    v.whatever()                           # error: "object" has no attribute "whatever"
    s: str = v                             # error: Incompatible types in assignment
```

```txt
exp1/gradual.py:19: error: "object" has no attribute "whatever"  [attr-defined]
exp1/gradual.py:20: error: Incompatible types in assignment (expression has type "object", variable has type "str")  [assignment]
exp1/gradual.py:25: note: Revealed type is "Any"
exp1/gradual.py:31: note: Revealed type is "def (x: Any) -> Any"     # reveal_type(legacy)
```

Практическое правило для миграции: если на границе ты **не знаешь** тип, пиши `object`, а не `Any`. Тогда чекер заставит сузить тип (`isinstance`, `TypeIs` из [Урок #34: типизация декораторов — ParamSpec, Concatenate; Self, Literal, Final, @override, TypeIs против TypeGuard](/directions/backend/lessons/typing-decorators-paramspec-self-typeis/)) до того, как с ним что-то делать. `Any` — это осознанное «здесь не проверяй».

Откуда `Any` берётся в реальном проекте, mypy умеет посчитать: отчёт `--any-exprs-report` (файл `types-of-anys.txt`) раскладывает все `Any` по происхождению: `Unannotated` (функции без аннотаций), `Explicit` (написан руками), `Unimported` (модуль не анализировался, например из-за `ignore_missing_imports`), `Omitted Generics` (голый `dict`), `Error` и `Special Form`. Это первая метрика для плана: доминирует `Unimported` — начинай со стабов, `Unannotated` — с аннотаций, `Omitted Generics` — с `disallow_any_generics`.

## 2. Неаннотированная функция: mypy молчит, pyright — нет

У mypy правило жёсткое: **функция, у которой нет ни одной аннотации, считается непроверяемой, и её тело не проверяется**. Но стоит добавить хоть одну аннотацию, даже `-> None`, и проверяться начинает всё тело:

```py
def g(n) -> None:            # только возврат: тело уже проверяется
    n.foo()                  # n — Any, тут молчит
    y: int = "s"

def k(n):
    y: int = "s"
```

```txt
$ mypy c.py
c.py:3: error: Incompatible types in assignment (expression has type "str", variable has type "int")  [assignment]
c.py:7: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
```

Обрати внимание на `note` с кодом `annotation-unchecked`: mypy заметил аннотацию **внутри** непроверяемой функции и честно предупредил, что она ни на что не влияет. Отсюда три флага, которые надо различать:

- `check_untyped_defs` — проверять тела неаннотированных функций (их параметры остаются `Any`, но явные ошибки внутри уже видны). Это самый дешёвый и самый полезный флаг на старте.
- `disallow_untyped_calls` — запрещает **из аннотированной** функции звать неаннотированную. Так заражение `Any` не протекает в новый код.
- `disallow_untyped_defs` / `disallow_incomplete_defs` — требуют аннотаций везде / запрещают «половинчатые» сигнатуры.

pyright устроен иначе: он проверяет тела всегда, а тип возврата нетипизированной функции **выводит из тела**. На том же файле `exp1` он показал `Type of "legacy" is "(x: Unknown) -> Unknown"` и ошибку внутри `untyped_inside.py`, которую mypy без флага пропустил. Если в legacy pyright шумит слишком сильно, есть обратный рычаг: настройка `analyzeUnannotatedFunctions = false` или флаг `--skipunannotated`.

## 3. Что именно включает --strict — и где он подводит

Полный список флагов `--strict` для mypy 2.4.1 (13 штук, `mypy --help`) был в [Урок #29: зачем аннотации — \_\_annotations\_\_ в рантайме, mypy и pyright, рантайм-валидация в pydantic и FastAPI](/directions/backend/lessons/annotations-mypy-pyright-pydantic/). Он меняется между версиями, поэтому в CI его фиксирует закреплённая версия mypy, а не память. Для legacy эти флаги полезно разложить по фазам. Порядок ниже повторяет рекомендацию документации mypy («Using mypy with an existing codebase»), а в третьей колонке — что каждый флаг ловит:

| Фаза | Флаги | Что ловят |
| --- | --- | --- |
| 0. гигиена | `warn_unused_configs`, `warn_redundant_casts`, `warn_unused_ignores` | мёртвые секции конфига, лишние `cast` и `# type: ignore` |
| 1. дёшево | `strict_equality`, `check_untyped_defs` | `str == int`, явные ошибки в телах без аннотаций |
| 2. библиотеки | `disallow_subclassing_any`, `disallow_untyped_decorators`, `disallow_any_generics` | наследование от `Any`, декоратор, стирающий сигнатуру, голый `dict` |
| 3. аннотации | `disallow_untyped_calls`, `disallow_incomplete_defs`, `disallow_untyped_defs` | новый код без типов и протечку `Any` |
| 4. добивание | `no_implicit_reexport`, `warn_return_any`, `extra_checks` | неявный реэкспорт, `return` значения `Any` из `-> int` |

Теперь две ловушки, которые я нашёл на прогонах.

**Ловушка 1: `strict = true` внутри overrides действует на весь проект.** Конфиг с намерением «строго только листовой модуль»:

```toml
[tool.mypy]

[[tool.mypy.overrides]]
module = ["shop_leaf"]
strict = true
```

```txt
$ mypy shop_legacy.py   # проверяем только legacy-модуль
shop_legacy.py:1: error: Function is missing a type annotation  [no-untyped-def]
```

Модуль `shop_legacy` в override не входит, а `disallow_untyped_defs` сработал. И никакого предупреждения о том, что опция «не на своём месте», mypy не выдал. Вывод: **в overrides перечисляй отдельные флаги**, а `strict = true` держи только в глобальной секции.

**Ловушка 2: inline-конфигурация не умеет strict.** Отдельные флаги в начале файла работают (`# mypy: disallow-untyped-defs` дал `no-untyped-def` в этом файле), а `# mypy: strict` даёт ошибку: `Setting "strict" not supported in inline configuration: specify it in a configuration file instead, or set individual inline flags`.

## 4. Per-module overrides: конфиг миграции в pyproject.toml

Возьмём мини-проект `shop` из трёх модулей. `money.py` — лист графа (никого не импортирует), `pricing.py` — середина, `orders.py` — старый код без единой аннотации, который зовёт нетипизированную библиотеку `erpclient` (я собрал её как обычный пакет без `py.typed` и поставил в venv).

```toml
[tool.mypy]
python_version = "3.13"
files = ["shop"]
warn_unused_configs = true
warn_unused_ignores = true
warn_redundant_casts = true
# глобально — мягкие умолчания mypy: legacy пока не трогаем

[[tool.mypy.overrides]]
# лист графа: «strict» по флагам (strict = true здесь действует глобально!)
module = ["shop.money"]
disallow_untyped_defs = true
disallow_incomplete_defs = true
disallow_untyped_calls = true
disallow_any_generics = true
warn_return_any = true
check_untyped_defs = true

[[tool.mypy.overrides]]
# середина: запрещаем «половинчатые» сигнатуры и смотрим в тела
module = ["shop.pricing"]
disallow_incomplete_defs = true
check_untyped_defs = true

[[tool.mypy.overrides]]
module = ["erpclient", "erpclient.*"]
ignore_missing_imports = true
```

```txt
$ mypy
shop/pricing.py:7: error: Function is missing a return type annotation  [no-untyped-def]
shop/pricing.py:7: error: Function is missing a type annotation for one or more parameters  [no-untyped-def]
pyproject.toml: note: unused section(s): module = ['erpclient.*']
Found 2 errors in 1 file (checked 4 source files)
```

Что здесь видно:

1. `pricing.line_total(price: Decimal, qty, discount=0)` — половинчатая сигнатура, и `disallow_incomplete_defs` её поймал.
2. Ошибка `apply_tax(total, "0.2")` в `orders.py` **не видна**: модуль под глобальными мягкими правилами, тело не проверяется.
3. `warn_unused_configs` нашёл паттерн `erpclient.*`, которому не соответствует ни один модуль. На больших конфигах это спасает от секций-призраков после переименований.

Если модулю подходит несколько секций, побеждает **самая конкретная** (`shop.money` сильнее `shop.*`). Опции, которые бывают только глобальными (`files`, `mypy_path`, `exclude`), в overrides не работают. Есть и обратная стратегия из документации mypy: глобально `ignore_errors = true`, а для готовых модулей `ignore_errors = false`. Я проверил: модуль под `ignore_errors = true` с явной ошибкой дал ноль сообщений. Удобно в первый день, но опасно: новые модули по умолчанию попадают в «невидимые».

## 5. pyright: режимы и точечная строгость

Режимы pyright мы видели в [Урок #29: зачем аннотации — \_\_annotations\_\_ в рантайме, mypy и pyright, рантайм-валидация в pydantic и FastAPI](/directions/backend/lessons/annotations-mypy-pyright-pydantic/). Для миграции важно, как они ведут себя на legacy-файле. Я прогнал один и тот же файл (функция без аннотаций, голый `list`, вызов нетипизированного `erpclient`, нарушение LSP в переопределении метода) в трёх режимах:

| Режим | Ошибок | Что добавилось |
| --- | --- | --- |
| `basic` | 0 | — |
| `standard` (по умолчанию) | 1 | `reportIncompatibleMethodOverride` |
| `strict` | 12 | `reportMissingTypeStubs`, `reportUnknownParameterType`, `reportUnknownMemberType`, `reportMissingTypeArgument`, `reportUnknownArgumentType` и др. |

Строгость можно включать по кусочкам тремя способами:

- `typeCheckingMode = "standard"` глобально и `strict = ["shop/money.py", "shop/pricing.py"]` в `[tool.pyright]` — список путей, которые проверяются строго;
- комментарий `# pyright: strict` в начале файла (на том же файле при глобальном `standard` дал те же 12 ошибок) или `# pyright: basic`, чтобы понизить строгость одному старому файлу;
- выключение отдельного правила в файле: `# pyright: reportUnknownMemberType=false`.

Главное отличие от mypy на границе с нетипизированными библиотеками: pyright **читает исходник библиотеки без `py.typed` и выводит типы из него**. В strict-режиме он показал `Type of "connect" is "(url: Unknown, db: Unknown) -> Client"` и `write -> Literal[True]`. mypy в той же ситуации либо пишет `import-untyped`, либо, с `ignore_missing_imports`, считает всё `Any`. Поэтому один и тот же legacy может быть «чистым» для mypy и «грязным» для pyright, и наоборот. В CI выбирай один основной чекер.

## 6. Чужие библиотеки: ignore\_missing\_imports, свои стабы, PEP 561

Три способа справиться с `import-untyped` (кратко — в [Урок #29: зачем аннотации — \_\_annotations\_\_ в рантайме, mypy и pyright, рантайм-валидация в pydantic и FastAPI](/directions/backend/lessons/annotations-mypy-pyright-pydantic/)) сильно отличаются по последствиям:

| Способ | Что видит чекер | Цена |
| --- | --- | --- |
| `ignore_missing_imports = true` | всё из модуля — `Any` (категория `Unimported`) | ноль работы, ноль проверки |
| `follow_untyped_imports = true` | анализирует исходник без `py.typed` | ошибки и `Any` из чужого кода |
| свой `.pyi` (`mypy_path`) или пакет `-stubs` | ровно те сигнатуры, что ты написал | поддержка стабов |

Рабочий процесс со стабами — три команды. Сначала `stubgen` делает черновик:

```txt
$ stubgen -p erpclient -o stubs
Processed 1 modules
Generated stubs/erpclient/__init__.pyi
```

```py
from _typeshed import Incomplete

class Client:
    url: Incomplete
    db: Incomplete
    timeout: Incomplete
    def __init__(self, url, db, timeout: int = 30) -> None: ...
    def search_read(self, model, domain, fields=None, limit=None): ...
    def write(self, model, ids, vals): ...

def connect(url, db): ...
```

`Incomplete` — это алиас `Any` из typeshed с говорящим именем: «тип ещё не выписан». stubgen вывел только то, что видно из дефолтов (`timeout: int = 30`). Дальше ты уточняешь стаб руками (`def connect(url: str, db: str) -> Client`, `search_read(...) -> list[dict[str, Any]]`, домен как алиас `type _Domain = list[tuple[str, str, object]]`), кладёшь его в `stubs/` и добавляешь `mypy_path = "stubs"` в глобальную секцию.

Третья команда — `stubtest`: она импортирует **настоящий** модуль и сверяет его со стабом. Стаб, который врёт, хуже, чем отсутствие стаба. Я специально испортил стаб:

```txt
$ MYPYPATH=stubs stubtest erpclient
error: erpclient.Domain is not present at runtime
error: erpclient.connect is inconsistent, runtime does not have parameter "timeout"
error: erpclient.disconnect is not present at runtime
Found 3 errors (checked 1 module)
```

Отсюда правило: вспомогательные алиасы в стабе называй с подчёркиванием (`_Domain`), их stubtest не требует в рантайме. После исправления: `Success: no issues found in 1 module`. `stubtest` стоит запускать в CI рядом с mypy, иначе стабы тихо разойдутся с библиотекой после обновления.

Если стаб нужен в нескольких проектах, оформи его по **PEP 561** как отдельный дистрибутив `erpclient-stubs` с папкой `erpclient-stubs/__init__.pyi`. Я собрал такой пакет и поставил в venv. mypy подхватил его без всякого `mypy_path`:

```txt
$ mypy exp8/use.py
exp8/use.py:4: note: Revealed type is "def (model: str, domain: list[tuple[str, str, object]], fields: list[str] | None =, limit: int | None =) -> list[dict[str, Any]]"
exp8/use.py:5: error: Argument 2 to "write" of "Client" has incompatible type "int"; expected "list[int]"  [arg-type]
```

Порядок поиска по PEP 561 и спецификации «Distributing type information»: `mypy_path`/`stubPath` → код проекта → пакеты `*-stubs` → inline-типы пакетов с `py.typed` → typeshed. Хороший стаб для открытой библиотеки стоит отдать PR-ом в typeshed (`stubs/`, на PyPI это пакеты `types-*`).

## 7. Типы из рантайма: MonkeyType

Статически вывести `def total(lines, tax)` невозможно, а вот посмотреть, что туда реально приходит, можно. **MonkeyType** (Instagram, `github.com/Instagram/MonkeyType`) ставит трассировщик через `sys.setprofile`, записывает типы аргументов и результатов каждого вызова в SQLite (`monkeytype.sqlite3`), а потом генерирует стаб или вписывает аннотации прямо в исходник через libcst.

```txt
$ monkeytype run run_sample.py      # Python 3.13.5
$ monkeytype stub billing
def label(partner: Dict[str, str], prefix: Optional[str] = ...) -> str: ...
def total(lines: List[Dict[str, Union[Decimal, int]]], tax: Decimal) -> Decimal: ...
$ monkeytype apply billing          # аннотации вписаны в billing.py
$ mypy --strict billing.py
Success: no issues found in 1 source file
```

Три наблюдения:

1. **Тип — это то, что пришло, а не то, что задумано.** `Dict[str, Union[Decimal, int]]` — честный, но плохой тип строки заказа. Правильный тип — `TypedDict` ([Урок #33: TypedDict, Required, NotRequired, ReadOnly — словари с фиксированными ключами, ReadOnly и ковариантность, Unpack для \*\*kwargs и vals в Odoo](/directions/backend/lessons/typeddict-required-readonly-unpack/)) с полями `price: Decimal`, `qty: int`. MonkeyType даёт черновик, а не дизайн.
2. **Покрытие = покрытие тестов.** Ветка, которую тесты не прошли, останется без типов или получит слишком узкий тип.
3. **Инструмент стареет.** Последний релиз 23.3.0 (2023). На Python 3.14.10 `monkeytype run` отработал, а `monkeytype stub` упал с `TypeError: 'member_descriptor' object is not iterable` в `rewrite_Union`: в 3.14 `typing.Union` стал другим объектом. На 3.13.5 всё работает. Вывод: запускай его в отдельном venv на 3.13 и не включай в обязательный CI.

## 8. type: ignore\[код\], warn\_unused\_ignores и reveal\_type

`# type: ignore` в legacy неизбежен, но у него две болезни: он глушит **все** ошибки строки и остаётся навсегда. Лечение:

- всегда писать код: `# type: ignore[arg-type]`; включить `enable_error_code = ["ignore-without-code"]`, чтобы голый `ignore` стал ошибкой;
- `warn_unused_ignores = true`: когда ошибку починили, сам `ignore` становится ошибкой.

```txt
$ mypy --enable-error-code ignore-without-code
shop/orders.py:15: error: Unused "type: ignore" comment  [unused-ignore]
shop/orders.py:15: error: Argument 2 to "apply_tax" has incompatible type "str"; expected "Decimal"  [arg-type]
shop/orders.py:15: note: Error code "arg-type" not covered by "type: ignore[attr-defined]" comment
shop/orders.py:19: error: Unused "type: ignore" comment  [unused-ignore]
```

Строка 15 — `ignore` с чужим кодом: он не только не помог, но и сам помечен лишним. Строка 19 — `# type: ignore[no-untyped-def]` на функции в модуле, где `disallow_untyped_defs` не включён: глушить нечего. У pyright то же самое делает правило `reportUnnecessaryTypeIgnoreComment` (проверил: ловит и `# type: ignore`, и `# pyright: ignore[reportAssignmentType]`).

`reveal_type(x)` — главный инструмент миграции: он показывает, что чекер **думает** о выражении (с 3.11 импортируется из `typing` и работает в рантайме). После стаба он показал, что `client.search_read(...)` стал `list[dict[str, Any]]`, а не `Any`. А когда я дописал сигнатуру `sync_order(url: str, db: str, order: dict[str, Any]) -> Decimal`, mypy сразу нашёл баг, который в разделе 4 был спрятан в непроверяемом теле:

```txt
shop/orders.py:13: note: Revealed type is "list[dict[str, Any]]"
shop/orders.py:15: error: Argument 2 to "apply_tax" has incompatible type "str"; expected "Decimal"  [arg-type]
```

## 9. «Храповик» в CI

Храповик (ratchet) — это правило «можно только лучше». Он складывается из трёх механизмов.

**Механизм 1: проверять только изменённые файлы.** Простое `git diff --name-only origin/main -- '*.py' | xargs mypy` работает не так, как ждут. mypy **идёт по импортам** и показывает ошибки и в них:

```txt
$ mypy shop/orders.py          # pricing.py сломан, проверяем только orders
shop/pricing.py:13: error: Incompatible return value type (got "Decimal", expected "int")  [return-value]
Found 2 errors in 2 files (checked 1 source file)
$ mypy --follow-imports=silent shop/orders.py
Found 1 error in 1 file (checked 1 source file)
```

С `--follow-imports=silent` импортированные модули анализируются (типы из них известны), но их ошибки не печатаются. Для режима «только изменённые файлы» это то, что нужно. Ночью полезно гонять полный прогон без этого флага.

**Механизм 2: метрика.** У mypy есть отчёты (`--txt-report` и `--html-report` требуют `lxml`):

```txt
$ mypy --txt-report rep/txt --any-exprs-report rep/any --linecount-report rep/lc
| shop.orders  |  31.58% imprecise | 19 LOC |      # txt-report: доля «неточных» строк
| Total        |  15.38% imprecise | 39 LOC |
 shop.orders      4      39     89.74%            # any-exprs: Any / всего выражений / покрытие
       Total      4      80     95.00%
     29      39      4      5 total               # linecount: строк «под аннотациями» / всего / функций с аннотациями / всего
```

Есть ещё `--lineprecision-report`, `--cobertura-xml-report` (для GitLab/Jenkins) и `--html-report`. В `linecount` «строки под аннотациями» — оценка: строки модуля × доля аннотированных функций, а модули с `ignore_errors` считаются неаннотированными. Для храповика удобнее всего `any-exprs`: одно число на модуль и на проект.

**Механизм 3: baseline.** Встроенного baseline в mypy нет. Мой `ratchet.py` (30 строк) запускает mypy с `--any-exprs-report` во временную папку, берёт число ошибок и итоговое покрытие и сравнивает с закоммиченным `.typing-baseline.json`: нет файла — сохранить, хуже — `exit 1`, лучше — подтянуть baseline.

```txt
$ python ratchet.py   # первый запуск
baseline saved: {'errors': 0, 'coverage': 95.0}
# добавили в pricing.py нетипизированный parse_rate(raw) и rate_from(cfg: dict) -> Decimal
$ python ratchet.py
baseline: {'errors': 0, 'coverage': 95.0} now: {'errors': 0, 'coverage': 93.18}
FAIL: типизация стала хуже
```

Обрати внимание: ошибок **ноль**, конфиг такое разрешает, а храповик всё равно остановил PR, потому что выросла доля `Any`. Это и есть смысл метрики покрытия. Готовые инструменты тоже есть: например, пакет `mypy-baseline` на PyPI (0.7.4) сохраняет текущие ошибки в файл и падает только на новых. Для pyright-библиотек с `py.typed` есть `pyright --verifytypes имя_пакета`: он считает процент полностью типизированных публичных символов.

## 10. Порядок внедрения: от листьев графа и через границы

Документация mypy советует в первую очередь аннотировать **широко импортируемые** модули: утилиты и модели. На графе зависимостей это обычно **листья**: они никого не импортируют, зато их импортируют все. Типизировать лист можно сразу и полностью, ведь его не заражает чужой `Any`. А каждый типизированный лист повышает точность у всех, кто его импортирует. Порядок получается топологической сортировкой графа импортов (`graphlib.TopologicalSorter` из stdlib, это будет в задании).

План, который я бы озвучил на собеседовании:

1. **День 1.** Мягкие глобальные настройки + фаза 0 из раздела 3, `ignore_missing_imports` только поимённо, версия mypy закреплена, CI зелёный (что не чинится сразу — `ignore` с кодом).
2. **Храповик.** Новые и изменённые файлы проверяются с `--follow-imports=silent` и строгими флагами, а метрика `any-exprs` не может падать.
3. **Листья.** `check_untyped_defs`, потом `disallow_untyped_defs` в overrides, модуль за модулем вверх по графу. Модуль, доведённый до конца, «запирается» флагами, чтобы не откатился.
4. **Границы.** DTO на `dataclass` ([Урок #36: dataclass, attrs или pydantic — как dataclass генерирует \_\_hash\_\_](/directions/backend/lessons/dataclass-attrs-pydantic-hash/)), `TypedDict` для словарей из JSON и ORM ([Урок #33: TypedDict, Required, NotRequired, ReadOnly — словари с фиксированными ключами, ReadOnly и ковариантность, Unpack для \*\*kwargs и vals в Odoo](/directions/backend/lessons/typeddict-required-readonly-unpack/)), `Protocol` для внешних клиентов ([Урок #31: Protocol против ABC — структурная и номинальная типизация, ABCMeta изнутри и runtime_checkable](/directions/backend/lessons/protocol-vs-abc/)). Граница, типизированная один раз, останавливает `Any` для всего, что за ней.
5. **Стабы** для самых используемых нетипизированных зависимостей и `stubtest` в CI.
6. **Глобальный strict**, когда в overrides остались только исключения. Дальше исключения убираются по одному.

## 11. Мост к Odoo 19

**Насколько типизирован сам Odoo.** Я посчитал функции через `ast` по всему дереву `c647cc9` (без тестов и `_vendor`): «есть аннотация» — хотя бы одна у параметра или возврата, «полностью» — возврат и все параметры кроме `self`/`cls`.

| Часть | Функций | Есть аннотация | Полностью |
| --- | --- | --- | --- |
| `odoo/orm` | 970 | 505 (52,1%) | 378 (39,0%) |
| прочее ядро `odoo/` | 2201 | 500 (22,7%) | 379 (17,2%) |
| `odoo/addons/base` | 1599 | 66 (4,1%) | 42 (2,6%) |
| `addons/` (все приложения) | 25149 | 318 (1,3%) | 131 (0,5%) |

То есть Odoo — классический legacy, который сам находится на шаге 3 нашего плана: типизируют ORM-ядро (лист для всех приложений), а приложения почти не тронуты. `py.typed` для `odoo` нет, конфигурации mypy или pyright в репозитории нет. Единственный `py.typed` в дереве лежит у вендоренной библиотеки `addons/auth_passkey/_vendor/webauthn`.

**Почему всё превращается в `BaseModel` или `Any`.** `Environment.__getitem__` объявлен как `def __getitem__(self, model_name: str) -> BaseModel` (`odoo/orm/environments.py:105`). По строке `'res.partner'` чекер не может узнать класс: класс модели **собирается в рантайме** реестром из всех `_inherit` всех установленных модулей. Поэтому `self.env["res.partner"]` — это `BaseModel`, у которого нет ни `name`, ни твоих `x_` полей. Поля, которые ты добавил через `_inherit`, чекер не видит и у `ResPartner`. Дженерики `Field[T]` из [Урок #9: new и init, class_getitem, ABCMeta](/directions/backend/lessons/new-init-class-getitem-abcmeta/) спасают только тогда, когда чекер знает **конкретный класс** записи.

**Настройка mypy для своего модуля.** Исходники Odoo лежат рядом (в `mypy_path`), а ядро анализируется молча:

```toml
[tool.mypy]
python_version = "3.13"
mypy_path = "/path/to/odoo-src"
explicit_package_bases = true
files = ["x_delivery"]

[[tool.mypy.overrides]]
module = ["odoo", "odoo.*"]
follow_imports = "silent"
```

Без последней секции тот же прогон на маленьком модуле дал `Found 852 errors in 90 files` — почти все в ядре Odoo. С ней — только ошибки модуля. Типичный код `partners = self.env["res.partner"].search([])` и вызов `build_payload(p, 1.0)` с параметром `partner: ResPartner` дали:

```txt
mypy:    Revealed type is "odoo.orm.models.BaseModel"
mypy:    error: Argument 1 to "build_payload" has incompatible type "BaseModel"; expected "ResPartner"  [arg-type]
pyright: error: Type "Literal['stock.picking']" is not assignable to declared type "list[str] | None" (reportAssignmentType)
```

Последняя строка — сюрприз pyright на `_inherit = "stock.picking"`: у метакласса `MetaModel` в `odoo/orm/models.py:223` объявлено `_inherit: list[str] | None`, и pyright сверяет с этим объявлением **каждое** `_inherit = "x"` в твоих модулях. mypy этого не делает. Зато mypy ругается, если наследоваться от `ResPartner`, у которого `_inherit` — список. Решение для обоих чекеров: **в типизированных модулях пиши `_inherit = ["res.partner"]`** — Odoo принимает обе формы.

**Рецепт: свой модуль с типами по шагам.** Рабочий приём для расширений — «двойная» база: для чекера твой класс наследует `ResPartner`, в рантайме — `models.Model`:

```py
from typing import TYPE_CHECKING, cast

from odoo import fields, models

if TYPE_CHECKING:
    from odoo.addons.base.models.res_partner import ResPartner as _PartnerBase
else:
    _PartnerBase = models.Model

class ResPartnerExt(_PartnerBase):
    _inherit = ["res.partner"]
    x_courier_code = fields.Char()

class StockPicking(models.Model):
    _inherit = ["stock.picking"]

    def _partners(self) -> ResPartnerExt:
        return cast(ResPartnerExt, self.env["res.partner"])

    def action_send_typed(self) -> list[str]:
        partners = self._partners().search([("x_courier_code", "!=", False)])
        return [p.x_courier_code or "" for p in partners]
```

```txt
$ mypy x_delivery2            # и pyright: 0 errors
note: Revealed type is "x_delivery2.models.delivery.ResPartnerExt"     # partners
note: Revealed type is "str | Literal[False]"                          # partners.x_courier_code
note: Revealed type is "odoo.addons.base.models.res_country.ResCountry" # partners.country_id
Success: no issues found in 3 source files
```

`search` возвращает `Self`, поэтому тип протягивается по цепочке. Видны и твоё поле (`Char` → `str | Literal[False]`), и поля ядра. `cast` — это обещание, которое никто не проверяет. Держи его **в одном месте**, в аксессоре `_partners()`, а не по всему коду. Порядок для своего модуля:

1. Сервисный слой (клиенты API, мапперы, парсеры) — обычный Python, его типизируй полностью и сразу. Это листья.
2. Граница с ORM: `vals` как `TypedDict`, recordset через аксессоры с `cast` и «двойной» базой.
3. Методы моделей: начать с `-> None`/`-> bool` на action-методах, чтобы mypy начал проверять их тела (раздел 2).
4. Compute- и onchange-методы — последними: там больше всего магии `api.depends`.

**Стабы сообщества.** Самый известный проект — `odoo-ide/odoo-stubs` (раньше `trinhanhngoc/odoo-stubs`) с ветками от 10.0 до 18.0. Ветки 19.0 нет, а README в `master` прямо пишет: *«These stubs are no longer needed for Odoo >= 19»* — из-за inline-типов ядра. Реестр (какой класс стоит за `'res.partner'`) понимает **OdooLS** самой Odoo (`github.com/odoo/odoo-ls`, language server для VS Code, PyCharm, Neovim, Zed), но это IDE-инструмент, а не замена mypy в CI. Пакет `odoo-stubs` на PyPI — посторонний `0.1.dev0`, его не ставь.

## 12. Практическое задание (60–90 минут)

Мини-миграция legacy-пакета `inventory` целиком, от графа до храповика. Исходник:

```py
# inventory/units.py
FACTORS = {"kg": 1000, "g": 1, "t": 1_000_000}

def to_grams(qty, uom):
    return qty * FACTORS[uom]

# inventory/stock.py
from inventory.units import to_grams

def total_weight(rows):
    return sum(to_grams(r["qty"], r["uom"]) for r in rows)

def heaviest(rows):
    best = None
    for r in rows:
        grams = to_grams(r["qty"], r["uom"])
        if best is None or grams > best["grams"]:
            best = {"sku": r["sku"], "grams": grams}
    return best["sku"]

# inventory/sync.py
import legacy_rpc
from inventory.stock import heaviest, total_weight

def report(url):
    rows = legacy_rpc.fetch(url, "stock.quant", limit="100")
    return f"{heaviest(rows)}: {total_weight(rows) / 1000} kg"
```

`legacy_rpc` — нетипизированный пакет: `def fetch(url, model, limit=80)` возвращает список словарей `{"sku": ..., "qty": ..., "uom": ...}`. Оформи его как отдельный дистрибутив с `pyproject.toml` и поставь в venv через `pip install ./legacy_rpc`, чтобы mypy увидел его так же, как в разделе 6.

1. `leaves.py`: через `ast` построй граф импортов пакета и выведи модули в порядке миграции (`graphlib.TopologicalSorter`).
2. `pyproject.toml`: мягкие глобальные настройки + фаза 0 + `ignore-without-code`. Overrides по флагам (без `strict = true`!): строгие для листьев, `disallow_incomplete_defs` + `check_untyped_defs` для `sync`.
3. Стаб `stubs/legacy_rpc/__init__.pyi` через stubgen с уточнением типов. `stubtest legacy_rpc` должен пройти.
4. Аннотируй модули снизу вверх. Строку описывай через `TypedDict` с `uom: Literal["kg", "g", "t"]`. mypy должен найти **оба** спрятанных бага: перечисли, какие именно и на каком шаге они появились, и почини.
5. `ratchet.py` с baseline. Покажи, что откат одной аннотации роняет его.
6. Бонус: пять строк плана для одного твоего реального Odoo-модуля: что лист, что граница, какие overrides, что останется под `cast`.

## 13. Вопросы для самопроверки

1. Почему mypy не проверяет тело `def f(order): ...`, а pyright проверяет? Какие флаги mypy управляют этим поведением и чем `check_untyped_defs` отличается от `disallow_untyped_calls`? Что изменится, если дописать функции только `-> None`?
2. Тебе дали 200 000 строк без аннотаций и одну неделю. Опиши пошаговый план внедрения mypy с храповиком: что будет в конфиге в первый день, как проверять только изменённый код, чем мерить прогресс и почему `strict = true` не стоит класть в `[[tool.mypy.overrides]]`.
3. `self.env["res.partner"].search([])` — какой тип видит чекер в Odoo 19 и почему? Как сделать, чтобы чекер знал и поля ядра, и твоё поле `x_courier_code`, и где в этом решении «обещание без проверки»?

## Шпаргалка

| Что | Как запомнить |
| --- | --- |
| Функция без аннотаций | mypy: тело не проверяется; одна аннотация (`-> None`) включает проверку |
| `check_untyped_defs` | первый флаг на legacy: смотреть в тела |
| `--strict` (mypy 2.4.1) | 13 флагов; в overrides — только по флагам, inline не работает |
| Overrides | самая конкретная секция побеждает; `warn_unused_configs` |
| pyright | `strict = [пути]`, `# pyright: strict/basic`, читает исходники без `py.typed` |
| Чужой пакет | `ignore_missing_imports` = всё `Any`; stubgen → правка → stubtest |
| MonkeyType | `sys.setprofile` → SQLite → stub/apply; черновик, на 3.14 `stub` падает |
| `type: ignore` | всегда с кодом; `warn_unused_ignores`, `ignore-without-code` |
| Только изменённые файлы | `--follow-imports=silent` |
| Метрика | `--any-exprs-report`, `--txt-report`, `--linecount-report` |
| Порядок | листья графа → границы (DTO, TypedDict, Protocol) → глобальный strict |
| Odoo 19 | `env[...]` → `BaseModel`; «двойная» база + `cast` в одном месте; `_inherit` списком |

## Источники

- mypy — Using mypy with an existing codebase: [https://mypy.readthedocs.io/en/stable/existing\_code.html](https://mypy.readthedocs.io/en/stable/existing_code.html)
- mypy — The mypy configuration file и command line: [https://mypy.readthedocs.io/en/stable/config\_file.html](https://mypy.readthedocs.io/en/stable/config_file.html), [https://mypy.readthedocs.io/en/stable/command\_line.html](https://mypy.readthedocs.io/en/stable/command_line.html)
- mypy — stubgen, stubtest, installed packages, error codes: [https://mypy.readthedocs.io/en/stable/stubgen.html](https://mypy.readthedocs.io/en/stable/stubgen.html), [https://mypy.readthedocs.io/en/stable/stubtest.html](https://mypy.readthedocs.io/en/stable/stubtest.html), [https://mypy.readthedocs.io/en/stable/installed\_packages.html](https://mypy.readthedocs.io/en/stable/installed_packages.html), [https://mypy.readthedocs.io/en/stable/error\_codes.html](https://mypy.readthedocs.io/en/stable/error_codes.html)
- pyright — configuration и comments: [https://github.com/microsoft/pyright/blob/main/docs/configuration.md](https://github.com/microsoft/pyright/blob/main/docs/configuration.md), [https://github.com/microsoft/pyright/blob/main/docs/comments.md](https://github.com/microsoft/pyright/blob/main/docs/comments.md)
- PEP 483 (теория gradual typing), PEP 484, PEP 561: [https://peps.python.org/pep-0483/](https://peps.python.org/pep-0483/), [https://peps.python.org/pep-0484/](https://peps.python.org/pep-0484/), [https://peps.python.org/pep-0561/](https://peps.python.org/pep-0561/)
- Спецификация «Distributing type information»: [https://typing.python.org/en/latest/spec/distributing.html](https://typing.python.org/en/latest/spec/distributing.html)
- typeshed: [https://github.com/python/typeshed](https://github.com/python/typeshed)
- MonkeyType: [https://github.com/Instagram/MonkeyType](https://github.com/Instagram/MonkeyType)
- Odoo: исходники 19.0 (`odoo/orm/environments.py`, `odoo/orm/models.py`), [https://github.com/odoo-ide/odoo-stubs](https://github.com/odoo-ide/odoo-stubs), [https://github.com/odoo/odoo-ls](https://github.com/odoo/odoo-ls)
