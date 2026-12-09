---
title: 'Аргументы функций: изменяемый default, / и *, inspect.signature'
slug: function-arguments-defaults-signature
direction: backend
module: functions-generators
order: 220
level: advanced
kind: lesson
est_minutes: 25
summary: Как def вычисляет defaults, почему изменяемый default — баг, пять видов параметров, / и * в дизайне API и inspect.signature.
outcomes:
- Механизм бага с изменяемым default
- Пять видов параметров
- Как CPython раскладывает аргументы
- inspect.signature и валидирующий декоратор
prerequisites: []
tags:
- python
- functions
- arguments
- inspect
applies_to:
- python-3.13
- odoo-19
sources:
- title: Function definitions (Language Reference 3.13)
  url: https://docs.python.org/3.13/reference/compound_stmts.html#function-definitions
- title: 'Tutorial: Default Argument Values и Special parameters'
  url: https://docs.python.org/3.13/tutorial/controlflow.html#default-argument-values
- title: 'Programming FAQ: Why are default values shared between objects?'
  url: https://docs.python.org/3.13/faq/programming.html#why-are-default-values-shared-between-objects
- title: inspect — Introspecting callable objects with the Signature object
  url: https://docs.python.org/3.13/library/inspect.html#introspecting-callables-with-the-signature-object
- title: dataclasses — mutable default values
  url: https://docs.python.org/3.13/library/dataclasses.html#mutable-default-values
- title: PEP 570 – Python Positional-Only Parameters
  url: https://peps.python.org/pep-0570/
status: published
updated: 2026-12-09
lang: ru
---

В уроке [Урок #21: области видимости LEGB, замыкания и позднее связывание](/directions/backend/lessons/scopes-legb-closures-late-binding/) мы разобрали, *где* функция ищет имена. Сегодня — как в функцию *попадают* значения: где хранятся значения по умолчанию, почему `def f(x, acc=[])` «копит» данные между вызовами, что делают `/` и `*` в сигнатуре, как CPython раскладывает аргументы по слотам фрейма и как `inspect.signature` читает всё это обратно. В конце — пять мест в Odoo 19, где ядро опирается на сигнатуры: `with_context`, `ormcache`, `http.route`, проверка кнопок в view и скрипты миграций.

Все прогоны — **CPython 3.13.5**; где поведение отличается, я отдельно проверил на 3.12.16 и 3.14.10.

## 1. `def` — исполняемая инструкция, default вычисляется один раз

`def` не «объявление», а инструкция: при её выполнении интерпретатор вычисляет выражения default-ов и создаёт объект функции. Позиционные default-ы лежат в кортеже `func.__defaults__` (в C: `func_defaults`), keyword-only — в словаре `func.__kwdefaults__`:

```py
import dis
dis.dis(compile("def h(x, y=[], *, z={}): pass", "<s>", "exec"))
```

```text
BUILD_LIST               0              # [] создаётся ЗДЕСЬ, при выполнении def
BUILD_TUPLE              1              # -> кортеж defaults ([],)
BUILD_MAP                0              # {} для z
LOAD_CONST               0 (('z',))
BUILD_CONST_KEY_MAP      1              # -> kwdefaults {'z': {}}
LOAD_CONST               1 (<code object h ...>)
MAKE_FUNCTION
SET_FUNCTION_ATTRIBUTE   2 (kwdefaults)
SET_FUNCTION_ATTRIBUTE   1 (defaults)
STORE_NAME               0 (h)
```

На 3.12 вместо пары инструкций был один `MAKE_FUNCTION 3 (defaults, kwdefaults)`; с 3.13 функция создаётся «голой», а атрибуты навешиваются отдельными `SET_FUNCTION_ATTRIBUTE` (в 3.14 то же, меняется только сборка словаря). Сам список `[]` создаётся **один раз** — когда выполняется `def`, то есть обычно при импорте модуля.

## 2. Изменяемый default: механизм бага

```py
def append_to(item, bucket=[]):
    bucket.append(item)
    return bucket

append_to(1); append_to(2)
print(append_to(3))                       # [1, 2, 3]
print(append_to.__defaults__)             # ([1, 2, 3],)
print(append_to(4) is append_to.__defaults__[0])   # True
```

Почему так — видно в исходнике. Аргументы раскладывает функция `initialize_locals` в `Python/ceval.c`, и для недостающего позиционного аргумента она делает буквально:

```c
PyObject *def = defs[i];                 // defs = func->func_defaults
localsplus[m+i] = Py_NewRef(def);        // положить в слот ТОТ ЖЕ объект, +1 к refcount
```

Никакого копирования: слот параметра `bucket` получает ссылку на тот же список, что лежит в `__defaults__`. `bucket.append` мутирует этот единственный объект. Для keyword-only всё так же, только объект берётся из `func_kwdefaults` через `PyDict_GetItemRef`. Это осознанное решение языка — см. FAQ «Why are default values shared between objects?».

**Правильные паттерны:**

```py
def append_to(item, bucket=None):         # 1. None как «не передано»
    if bucket is None:
        bucket = []
    ...

_MISSING = object()                       # 2. свой sentinel, если None — допустимое значение
def get(key, default=_MISSING): ...

def _read_group(self, domain, groupby=(), aggregates=()):   # 3. неизменяемый default
    ...
```

Вариант 3 — ровно то, что делает Odoo 19: у `BaseModel._read_group` в `odoo/orm/models.py` параметры `groupby`, `aggregates` и `having` по умолчанию равны `()`. Кортеж нельзя испортить, поэтому разделять его безопасно. А в `odoo/tools/misc.py` sentinel сделан через `enum`: `class Sentinel(enum.Enum): SENTINEL = -1` — так его можно указать в аннотации типа (`string: str | Sentinel = SENTINEL` у `Field.__init__`), чего не позволяет голый `object()`.

Ещё три факта, которые стоит знать:

- `__defaults__` можно присвоить (только кортеж или `None`). Setter `func_set_defaults` в `Objects/funcobject.c` при этом вызывает `_PyFunction_SetVersion(op, 0)` — сбрасывает версию функции, и специализированные вызовы этой функции перестают срабатывать (раздел 5).
- `@dataclass` запрещает изменяемые default-ы: `tags: list = []` → `ValueError: mutable default <class 'list'> for field tags is not allowed: use default_factory`. С 3.11 проверка идёт не по типу (`list`/`dict`/`set`), а по нехэшируемости. Экземпляр обычного класса хэшируем по `id`, поэтому проходит — и **разделяется** между всеми экземплярами (проверено: `E().h is E().h` → `True`).
- Линтеры ловят паттерн статически: правило B006 из flake8-bugbear (оно же есть в ruff).

## 3. Пять видов параметров и что о них знает code object

```py
def f(a, b, /, c, d=4, *args, e, g=7, **kw):
    loc = 1
```

| Вид (`inspect.Parameter.kind`) | Здесь | Как передать |
| --- | --- | --- |
| `POSITIONAL_ONLY` | `a`, `b` (до `/`, PEP 570, Python 3.8) | только позиционно |
| `POSITIONAL_OR_KEYWORD` | `c`, `d` | как угодно |
| `VAR_POSITIONAL` | `*args` | лишние позиционные → кортеж |
| `KEYWORD_ONLY` | `e`, `g` (после `*`/`*args`, PEP 3102) | только по имени |
| `VAR_KEYWORD` | `**kw` | лишние именованные → dict |

В code object это закодировано числами и флагами (вывод на 3.13, на 3.12 и 3.14 одинаковый):

```text
co_argcount       4      # a, b, c, d — ВКЛЮЧАЯ positional-only
co_posonlyargcount 2     # a, b
co_kwonlyargcount 2      # e, g
co_varnames  ('a', 'b', 'c', 'd', 'e', 'g', 'args', 'kw', 'loc')
co_flags 0xf             # CO_OPTIMIZED|CO_NEWLOCALS|CO_VARARGS|CO_VARKEYWORDS
__defaults__  (4,)       # относится к ПОСЛЕДНИМ позиционным: d
__kwdefaults__ {'g': 7}
```

Обрати внимание на порядок слотов: сначала все позиционные, потом keyword-only, потом `*args`, потом `**kw`, потом обычные локальные. Именно в этом порядке `initialize_locals` заполняет массив `localsplus` фрейма (те самые fast-locals из урока #21).

## 4. Как CPython раскладывает аргументы

Вызов на уровне байткода (3.13): позиционные значения и значения именованных кладутся на стек подряд, а **имена** именованных — отдельным кортежем-константой:

```text
g(1, x=2)  ->  LOAD_NAME g; PUSH_NULL; LOAD_CONST 1; LOAD_CONST 2;
               LOAD_CONST ('x',); CALL_KW 2
g(*a, **k) ->  ... DICT_MERGE 1; CALL_FUNCTION_EX
```

Это протокол vectorcall (PEP 590): функция получает массив аргументов и кортеж `kwnames`, без промежуточного `dict` — словарь создаётся, только если у функции есть `**kwargs`. На 3.12 вместо `CALL_KW` было `KW_NAMES` + `CALL`.

Дальше `initialize_locals` (`Python/ceval.c`, 3.13) работает по шагам:

1. Если есть `**kwargs` — создаёт пустой `dict` и кладёт в его слот.
2. Копирует первые `min(argcount, co_argcount)` позиционных в слоты `0..n`.
3. Остаток позиционных упаковывает в кортеж `*args` (если пусто — синглтон пустого кортежа). Если `*args` нет — запоминает ошибку на потом.
4. Для каждого имени из `kwnames` ищет слот среди `co_varnames[co_posonlyargcount : argcount+kwonlyargcount]`. Сначала **сравнением указателей** (имена интернированы, урок #18), потом медленно через `==`. Не нашёл → кладёт в `**kwargs`, а если его нет — ошибка. Нашёл, но слот уже занят → `got multiple values for argument`.
5. Проверяет лишние позиционные → `takes 2 positional arguments but 3 were given`.
6. Заполняет недостающие позиционные из `func_defaults` (выравнивание по **хвосту**: m = co\_argcount − len(defaults)), затем keyword-only из `func_kwdefaults`. Пусто → `missing 1 required positional argument`.

Ключевая деталь шага 4: поиск начинается с `co_posonlyargcount`, то есть **positional-only имена в нём не участвуют**. Отсюда два поведения:

```py
def p(a, /, b): ...
p(a=1, b=2)   # TypeError: p() got some positional-only arguments passed as keyword arguments: 'a'

def q(a, /, **kw): return a, kw
q(1, a=2)     # (1, {'a': 2})  — имя 'a' спокойно уходит в **kw
```

Начиная с 3.13 в сообщение добавляется подсказка: `p(1, bb=2)` → `got an unexpected keyword argument 'bb'. Did you mean 'b'?` (на 3.12 подсказки нет — проверено).

## 5. Специализация вызова: простая сигнатура быстрее

Специализирующий интерпретатор (PEP 659, урок #19) смотрит на сигнатуру вызываемой функции. В `Python/specialize.c` функция `function_kind` возвращает `SIMPLE_FUNCTION`, только если у code object нет `*args`, `**kwargs` и keyword-only параметров. Дальше:

- простая функция **и** число переданных позиционных == `co_argcount` → `CALL_PY_EXACT_ARGS`: аргументы копируются прямо в новый фрейм, `initialize_locals` не вызывается; guard — совпадение `func_version` и `co_argcount`;
- иначе → `CALL_PY_GENERAL`: фрейм создаётся через `_PyEvalFramePushAndInit` → полный `initialize_locals`.

Проверка через `dis.get_instructions(run, adaptive=True)` после 100 вызовов `exact(1, 2)`, `withdef(1)` (у которой `b=2` по умолчанию), `kwonly(1, b=3)`:

|  | `exact(1, 2)` | `withdef(1)` | `kwonly(1, b=3)` |
| --- | --- | --- | --- |
| 3.12.16 | `CALL_PY_EXACT_ARGS` | `CALL_PY_WITH_DEFAULTS` | `CALL` |
| 3.13.5 | `CALL_PY_EXACT_ARGS` | `CALL_PY_GENERAL` | `CALL_KW` |
| 3.14.10 | `CALL_PY_EXACT_ARGS` | `CALL_PY_GENERAL` | `CALL_KW_PY` |

Вывод практический, а не «перепиши все API»: в горячих внутренних функциях (вызываемых миллионы раз в цикле) простая позиционная сигнатура и передача всех аргументов дают самый короткий путь. Для публичного API читаемость важнее наносекунд.

## 6. Зачем `/` и `*` в дизайне API

**Positional-only (`/`, PEP 570):**

- имя параметра не становится частью контракта — его можно переименовать, не сломав вызывающий код;
- параметр не конфликтует с `**kwargs`: функция может принять в `**kw` **любой** ключ, включая совпадающий с именем первого параметра (как `q(1, a=2)` выше). Классика — `dict(mapping, /, **kwargs)`;
- так ведут себя встроенные функции на C: `inspect.signature(len)` → `(obj, /)`.

**Keyword-only (`*`, PEP 3102):**

- флаги и опции не перепутать позиционно: `sorted(xs, key=..., reverse=True)` вместо `f(xs, None, True)`;
- новые опции можно добавлять в конец без риска, что кто-то передаёт их позиционно.

Хорошая форма сигнатуры публичной функции: `def search(domain, /, limit=None, *, order=None, strict=False)` — «что» позиционно, «как» по имени.

## 7. `inspect.signature`: как читается сигнатура

`inspect.signature(obj)` (PEP 362) собирает объект `Signature` из разных источников:

- **Python-функция** — из `__code__` (счётчики и `co_varnames` из раздела 3), `__defaults__`, `__kwdefaults__`, `__annotations__`.
- **Обёртка** — если у объекта есть `__wrapped__` (его ставит `functools.wraps`), `signature` идёт по цепочке к оригиналу. `signature(target)` → `(x, y=1, *, z)`, а `signature(target, follow_wrapped=False)` → `(*args, **kwargs)`. Без `wraps` — всегда `(*args, **kwargs)`.
- **Явный `__signature__`** — если он задан, используется он: так можно «нарисовать» сигнатуру для `*args, **kwargs`-обёртки.
- **`functools.partial`** — вычитает связанные аргументы: `partial(f, 10, z=3)` → `(y=1, *, z=3)`.
- **Bound method** — отбрасывает `self`: `signature(C().m)` → `(a, b=2)`.
- **Встроенная на C** — из `__text_signature__`, которую генерирует Argument Clinic: `len.__text_signature__` → `'($module, obj, /)'`. Если её нет — `ValueError` (у `dict.pop` на 3.12–3.14: `builtin has invalid signature`).

Главные методы — `bind` / `bind_partial`: они применяют те же правила раскладки, что и интерпретатор, но к объекту `BoundArguments`:

```py
sig = inspect.signature(lambda x, y=1, *, z: None)
ba = sig.bind(1, z=5)       # {'x': 1, 'z': 5}
ba.apply_defaults()         # {'x': 1, 'y': 1, 'z': 5}
ba.args, ba.kwargs          # (1, 1), {'z': 5}
sig.bind(1)                 # TypeError: missing a required argument: 'z'
```

Тексты ошибок у `bind` свои (не те, что у интерпретатора), но правила совпадают.

**Цена:** на 3.13.5 `inspect.signature(f)` для простой функции занимает около **4 мкс**, а сам вызов `f(1, 2)` — около **0,03 мкс** (замер `timeit` на box). Сигнатуру вычисляют **один раз**, при декорировании, а не на каждый вызов.

## 8. Мост в Odoo 19

**`with_context(ctx=None, /, **overrides)`.** В `odoo/orm/models.py` (19.0) сигнатура именно такая. `/` здесь работает ровно как `q(1, a=2)`: имя `ctx` не участвует в поиске по ключевым словам, поэтому `records.with_context(ctx=...)` не перехватит первый параметр — ключ `ctx` уйдёт в `overrides` и станет обычным ключом контекста. Внутри `context = dict(ctx if ctx is not None else self.env.context, **overrides)` — None-sentinel из раздела 2: «не передан» ≠ «передан пустой dict» (`with_context({})` заменяет контекст пустым; ядро лишь сохраняет `allowed_company_ids`, если его не передали).

**`safe_eval(expr, /, context=None, *, mode="eval", filename=None)`** (`odoo/tools/safe_eval.py`): выражение — только позиционно, режим — только по имени. В том же стиле `Registry.cursor(self, /, readonly=False)`.

**`http.route` и `filter_kwargs`.** Декоратор в `odoo/http.py` оборачивает контроллер в `route_wrapper(self, *args, **params)`, который вызывает `filter_kwargs(endpoint, params)` из `odoo/tools/func.py`. Та проходит по `signature(func).parameters`: имена `POSITIONAL_OR_KEYWORD` и `KEYWORD_ONLY` оставляет, а если у эндпоинта есть `**kwargs` (`VAR_KEYWORD`) — пропускает всё. Остальное отбрасывается с логом `"%s called ignoring args %s"`. Моя репродукция той же логики:

```py
q = {'page': '2', 'search': 'chair', 'utm_source': 'mail'}
filter_kwargs(shop, q)      # def shop(self, page=0, category=None, search='')
# {'page': '2', 'search': 'chair'}          — utm_source молча выброшен (+ warning в логе)
filter_kwargs(shop_kw, q)   # def shop_kw(self, page=0, **post)
# {'page': '2', 'search': 'chair', 'utm_source': 'mail'}
```

Следствие: `**post` в контроллере — это не «просто удобно», а решение, получит ли метод неизвестные параметры. И positional-only параметр контроллера через query-string не передать вообще.

**`ormcache` генерирует функцию из сигнатуры.** В `odoo/tools/cache.py` метод `ormcache.determine_key` берёт `signature(self.method).parameters`, убирает аннотации (`params.replace(annotation=Parameter.empty)`), склеивает `str(param)` в строку и через `unsafe_eval` создаёт лямбду с **той же сигнатурой**, что у метода. Репродукция для `@ormcache('model_name', 'mode')` над `def _compute_domain(self, model_name, mode="read")`:

```text
lambda self, model_name, mode='read': (self._name,method,model_name,mode,)
```

Зачем: вызовы `f(m, 'res.partner')`, `f(m, model_name='res.partner')` и `f(m, 'res.partner', mode='read')` раскладываются интерпретатором одинаково и дают **один** ключ кэша — default подставляется так же, как при обычном вызове. Ловушка: default попадает в код через `repr`. Если default — `object()`, строка становится `x=<object object at 0x...>`, и в моей репродукции это `SyntaxError` уже при декорировании. Для кэшируемых методов default должен иметь `repr`, который является валидным Python-выражением (`None`, числа, строки, кортежи).

**Кнопки в view: `inspect.signature(func).bind()`.** В `odoo/addons/base/models/ir_ui_view.py` для `<button type="object" name="...">` берётся `getattr(model, name)` (bound method, `self` уже отброшен) и вызывается `signature(func).bind()` без аргументов. `TypeError` → предупреждение `"%s on %s has parameters and cannot be called from a button"`. То есть метод кнопки не должен иметь обязательных параметров, кроме `self`.

**Миграции: `migrate(cr, version)`.** `odoo/modules/migration.py` проверяет `inspect.signature(mod.migrate)`: кортеж имён должен быть одним из `VALID_MIGRATE_PARAMS` (`cr`/`_cr` × `version`/`_version`), а все параметры — `POSITIONAL_ONLY` или `POSITIONAL_OR_KEYWORD`. Иначе `TypeError` со строкой сигнатуры.

**`MetaModel.__init__`** в `odoo/orm/models.py` предупреждает, если класс модели определяет `__init__`, у которого `len(inspect.signature(...).parameters) != 4` — ожидается `(self, env, ids, prefetch_ids)`, как у `BaseModel.__init__`.

**Default у полей — это замыкание.** В `odoo/orm/fields.py` (`Field._setup_attrs__`): если `default` не вызываемый, Odoo превращает его в `lambda model: value` — ячейка из урока #21. Каждая новая запись получает **тот же объект** `value`. Для строк, чисел и `False` это безопасно; для изменяемого значения используй `default=lambda self: [...]`, чтобы объект создавался заново.

## Пример: валидирующий декоратор, который не ломает сигнатуру

```py
import functools, inspect

def validate(**checks):
    def deco(func):
        sig = inspect.signature(func)          # один раз, при декорировании
        unknown = set(checks) - set(sig.parameters)
        if unknown:
            raise TypeError(f"{func.__qualname__}: нет параметров {unknown}")

        @functools.wraps(func)                 # __wrapped__ -> signature() видит оригинал
        def wrapper(*args, **kwargs):
            bound = sig.bind(*args, **kwargs)  # те же правила, что у вызова
            bound.apply_defaults()
            for name, check in checks.items():
                if not check(bound.arguments[name]):
                    raise ValueError(f"{func.__qualname__}: {name}={bound.arguments[name]!r}")
            return func(*bound.args, **bound.kwargs)
        return wrapper
    return deco

@validate(limit=lambda v: v is None or v > 0)
def fetch(domain, /, limit=None, *, order="id"):
    return domain, limit, order

fetch([("active", "=", True)], 10)    # ([('active', '=', True)], 10, 'id')
fetch([], order="name desc")          # ([], None, 'name desc')
inspect.signature(fetch)              # (domain, /, limit=None, *, order='id')
fetch([], 0)                          # ValueError: fetch: limit=0
fetch(domain=[])                      # TypeError: missing a required positional-only argument: 'domain'
fetch([], 5, "name")                  # TypeError: too many positional arguments
```

Обрати внимание: опечатка в имени проверки (`@validate(limt=...)`) падает **при импорте**, а не при первом вызове в проде; `bound.args`/`bound.kwargs` правильно раскладывают positional-only и keyword-only обратно.

## Практическая задача

1. Создай `args.py`:
   - воспроизведи `append_to` из раздела 2, выведи `__defaults__` после трёх вызовов и почини двумя способами (None и свой sentinel);
   - для `def f(a, b, /, c, d=4, *args, e, g=7, **kw)` выведи `co_argcount`, `co_posonlyargcount`, `co_kwonlyargcount`, `co_varnames`, `co_flags`;
   - вызови `f` так, чтобы получить каждую из ошибок: positional-only по имени, лишний позиционный, `multiple values`, `missing ... keyword-only`. Для каждой подпиши номер шага `initialize_locals` из раздела 4.
2. В своём проекте Odoo:
   - найди изменяемые default-ы: `rg -n "def \w+\(.*=(\[\]|\{\}|set\(\))" your_addons/` — есть ли реальные баги или все случаи только читают значение?
   - заведи тестовый контроллер `@http.route('/t/args', auth='public', type='http')` с `def t(self, page=0)` и открой `/t/args?page=2&foo=1`. Найди в логе строку `called ignoring args`. Добавь `**kw` — что изменилось?
3. Повесь `validate` из примера на функцию с `*args` и `**kwargs` и проверь, что `bound.arguments` содержит их как кортеж и словарь.

Результат: что нашёл поиском в пункте 2, точная строка из лога и что изменилось после `**kw`.

## Вопросы для самопроверки

1. Почему `def f(x, acc=[])` «копит» значения между вызовами? Где хранится default, когда он вычисляется и что именно делает с ним `initialize_locals`? Когда `None` не годится как sentinel и что тогда использовать? Что изменилось в проверке `@dataclass` в 3.11?
2. Назови пять видов параметров и как они отражены в code object. Почему `q(1, a=2)` для `def q(a, /, **kw)` не ошибка, и как этим пользуется `with_context` в Odoo 19? Какая сигнатура даёт `CALL_PY_EXACT_ARGS` и почему он быстрее `CALL_PY_GENERAL`?
3. Откуда `inspect.signature` берёт сигнатуру для обычной функции, для обёртки с `functools.wraps`, для `partial` и для встроенной функции на C? Почему её считают один раз при декорировании? Как Odoo использует сигнатуры в `ormcache`, `http.route` и проверке кнопок — и какая ловушка у каждого из этих мест?

## Источники

- [Function definitions (Language Reference 3.13)](https://docs.python.org/3.13/reference/compound_stmts.html#function-definitions)
- [Tutorial: Default Argument Values и Special parameters](https://docs.python.org/3.13/tutorial/controlflow.html#default-argument-values)
- [Programming FAQ: Why are default values shared between objects?](https://docs.python.org/3.13/faq/programming.html#why-are-default-values-shared-between-objects)
- [inspect — Introspecting callable objects with the Signature object](https://docs.python.org/3.13/library/inspect.html#introspecting-callables-with-the-signature-object)
- [dataclasses — mutable default values](https://docs.python.org/3.13/library/dataclasses.html#mutable-default-values)
- [PEP 570 – Python Positional-Only Parameters](https://peps.python.org/pep-0570/)
- [PEP 3102 – Keyword-Only Arguments](https://peps.python.org/pep-3102/)
- [PEP 362 – Function Signature Object](https://peps.python.org/pep-0362/)
- [PEP 590 – Vectorcall](https://peps.python.org/pep-0590/)
- [CPython 3.13.5: Python/ceval.c (initialize\_locals)](https://github.com/python/cpython/blob/v3.13.5/Python/ceval.c)
- [CPython 3.13.5: Python/specialize.c (function\_kind, specialize\_py\_call)](https://github.com/python/cpython/blob/v3.13.5/Python/specialize.c)
- [CPython 3.13.5: Objects/funcobject.c (func\_set\_defaults)](https://github.com/python/cpython/blob/v3.13.5/Objects/funcobject.c)
- [odoo/tools/cache.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/tools/cache.py)
- [odoo/tools/func.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/tools/func.py)
- [odoo/http.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/http.py)
- [odoo/orm/models.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/orm/models.py)
