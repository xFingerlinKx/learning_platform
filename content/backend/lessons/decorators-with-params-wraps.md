---
title: Декораторы с параметрами, functools.wraps, декоратор-класс и __get__
slug: decorators-with-params-wraps
direction: backend
module: functions-generators
order: 230
level: advanced
kind: lesson
est_minutes: 25
summary: 'Декоратор как вызов: фабрика в три уровня, functools.wraps, декоратор-класс и его поломка на методах, порядок с property и classmethod.'
outcomes:
- Декоратор с параметрами как фабрика
- Что копирует functools.wraps
- Декоратор-класс и протокол __get__
- Кэш на методах держит self
prerequisites: []
tags:
- python
- decorators
- functools
- closures
applies_to:
- python-3.13
- odoo-19
sources:
- title: PEP 318 – Decorators for Functions and Methods
  url: https://peps.python.org/pep-0318/
- title: PEP 3129 – Class Decorators
  url: https://peps.python.org/pep-3129/
- title: PEP 614 – Relaxing Grammar Restrictions On Decorators
  url: https://peps.python.org/pep-0614/
- title: Function definitions (Language Reference 3.13)
  url: https://docs.python.org/3.13/reference/compound_stmts.html#function-definitions
- title: functools — update_wrapper, wraps, lru_cache, cache, cached_property (3.13)
  url: https://docs.python.org/3.13/library/functools.html
- title: inspect — Signature, unwrap (3.13)
  url: https://docs.python.org/3.13/library/inspect.html#introspecting-callables-with-the-signature-object
status: published
updated: 2026-12-09
lang: ru
---

В уроке [Урок #22: Аргументы функций — изменяемый default, / и \*, inspect.signature](/directions/backend/lessons/function-arguments-defaults-signature/) мы разобрали, как в функцию попадают аргументы и как `inspect.signature` читает сигнатуру. Сегодня — декораторы, причём не на уровне «обёртка вокруг функции», а на уровне механики: в каком порядке байткод вызывает декораторы, почему фабрика декораторов — это три вложенные функции, что именно копирует `functools.wraps` и как `inspect.signature` проходит сквозь обёртку, почему декоратор-класс ломается на методах и как это чинит `__get__` (прямая связь с дескрипторами из уроков [Урок #1: что на самом деле происходит в obj.attr](/directions/backend/lessons/attribute-lookup-getattribute-descriptors/) и [Урок #2: property, classmethod, staticmethod и методы как дескрипторы](/directions/backend/lessons/property-classmethod-staticmethod-descriptors/)). В конце — как устроены декораторы Odoo 19: `api.depends`/`api.constrains`/`api.onchange`, `api.model`, `tools.ormcache` и `http.route`, с реальными строками из исходников.

Все прогоны — **CPython 3.13.5**; где поведение отличается, я отдельно проверил на 3.12.16 и 3.14.10. Odoo — ветка 19.0, коммит `836db16`.

## 1. Декоратор — это просто вызов

Запись

```py
@a
@b(1)
def f(): ...
```

по смыслу равна `f = a(b(1)(f))` (PEP 318), с одной оговоркой: имя `f` связывается **один раз**, уже с итоговым объектом — промежуточная «голая» функция ни под каким именем не сохраняется. Это видно в байткоде:

```py
import dis
dis.dis(compile("@a\n@b(1)\ndef f(): pass", "<s>", "exec"))
```

```text
  2           LOAD_NAME                0 (a)          # 1) выражения декораторов — сверху вниз
  3           LOAD_NAME                1 (b)
              PUSH_NULL
              LOAD_CONST               0 (1)
              CALL                     1              #    b(1) вызывается ДО создания функции
  4           LOAD_CONST               1 (<code object f ...>)
              MAKE_FUNCTION                           # 2) создаётся функция
  3           CALL                     0              # 3) применение — снизу вверх: b(1)(f)
  2           CALL                     0              #    затем a(...)
  4           STORE_NAME               2 (f)          # 4) имя связывается один раз
```

Два порядка, которые путают на собеседованиях:

- **вычисление выражений** декораторов идёт сверху вниз (`a`, потом `b(1)`), причём до `MAKE_FUNCTION`;
- **применение** — снизу вверх: ближайший к `def` декоратор оборачивает функцию первым. При вызове же обёртки работают снаружи внутрь.

```py
@mk("top")
@mk("bottom")
def g(): order.append("g")
g()
print(order)   # ['bottom', 'top', 'call top', 'call bottom', 'g']
```

В компиляторе это две функции `Python/compile.c` (3.13.5): `compiler_decorators` обходит список декораторов вперёд и кладёт их на стек, `compiler_apply_decorators` идёт циклом `for (i = len - 1; i > -1; i--)` и на каждый эмитит `CALL 0`. Байткод одинаков в 3.12–3.14 (в 3.14 константа `1` грузится через `LOAD_SMALL_INT`, а в 3.12 `PUSH_NULL` стоит перед `LOAD_NAME b`).

Что ещё стоит знать про синтаксис:

- PEP 3129 (Python 3.0) разрешил декораторы классов — это урок #10;
- PEP 614 (Python 3.9) снял грамматическое ограничение: после `@` может стоять любое выражение — `@buttons[0]`, `@registry.get("x")`, `@(lambda f: f)`. До 3.9 разрешалось только `@имя.имя(...)`.

## 2. Декоратор с параметрами — фабрика в три уровня

`@repeat(2)` — это не «декоратор с аргументом», а **вызов**, результат которого и есть декоратор. Отсюда три уровня:

```py
import functools

def repeat(times):                 # уровень 1: фабрика, принимает параметры
    def decorator(fn):             # уровень 2: декоратор, принимает функцию
        @functools.wraps(fn)
        def wrapper(*args, **kw):  # уровень 3: обёртка, работает при каждом вызове
            return [fn(*args, **kw) for _ in range(times)]
        return wrapper
    return decorator

@repeat(2)
def hi(): return "hi"
hi()   # ['hi', 'hi']
```

`times` и `fn` живут в ячейках замыкания (урок #21): `wrapper.__closure__` держит `fn` и `times`, `decorator.__closure__` — `times`. Уровень 1 выполняется один раз при импорте, уровень 2 — один раз на каждую декорируемую функцию, уровень 3 — на каждый вызов. Всё дорогое (разбор параметров, `inspect.signature`, компиляция ключа) — на уровнях 1–2.

**Забытые скобки** — классическая ошибка: `@repeat` без `(2)` передаёт функцию в `times`, и имя `oops` связывается с промежуточным `decorator`:

```py
@repeat
def oops(): return 1
oops          # <function repeat.<locals>.decorator at 0x...>
oops()        # TypeError: repeat.<locals>.decorator() missing 1 required positional argument: 'fn'
```

Ошибка проявится только при вызове — и в Odoo это бывает тише, чем TypeError (раздел 7).

**Трюк «работает и со скобками, и без».** Первый параметр делаем positional-only (урок #22), остальные — keyword-only:

```py
def tag(fn=None, /, *, name="x"):
    if fn is None:                       # вызвали как @tag(name="y") -> вернуть декоратор
        return lambda f: tag(f, name=name)
    fn.tag = name                        # вызвали как @tag -> сразу декорировать
    return fn

@tag
def a(): ...
@tag(name="y")
def b(): ...
a.tag, b.tag   # ('x', 'y')
```

`/` гарантирует, что функцию нельзя передать по имени, `*` — что параметр нельзя спутать с функцией позиционно. Если позиционный параметр всё же нужен (`@retry(3)`), различать придётся по типу: «callable или нет». Именно так сделан `functools.lru_cache` (3.13.5, `Lib/functools.py`):

```py
def lru_cache(maxsize=128, typed=False):
    if isinstance(maxsize, int):
        if maxsize < 0:
            maxsize = 0
    elif callable(maxsize) and isinstance(typed, bool):
        # The user_function was passed in directly via the maxsize argument
        user_function, maxsize = maxsize, 128
        wrapper = _lru_cache_wrapper(user_function, maxsize, typed, _CacheInfo)
        wrapper.cache_parameters = lambda : {'maxsize': maxsize, 'typed': typed}
        return update_wrapper(wrapper, user_function)
    elif maxsize is not None:
        raise TypeError(
            'Expected first argument to be an integer, a callable, or None')

    def decorating_function(user_function):
        ...
```

Поэтому работают и `@lru_cache`, и `@lru_cache(maxsize=2)`, а `@functools.cache` — это просто `return lru_cache(maxsize=None)(user_function)`. Минус такой проверки: если первым параметром может прийти callable как *значение* (например, функция-ключ), «магия» ошибётся.

## 3. `functools.wraps` и `update_wrapper`: что именно копируется

`@functools.wraps(fn)` — это `partial(update_wrapper, wrapped=fn, ...)`. Сама `update_wrapper` короткая (3.13.5, `Lib/functools.py`):

```py
def update_wrapper(wrapper, wrapped,
                   assigned = WRAPPER_ASSIGNMENTS,
                   updated = WRAPPER_UPDATES):
    for attr in assigned:
        try:
            value = getattr(wrapped, attr)
        except AttributeError:
            pass
        else:
            setattr(wrapper, attr, value)
    for attr in updated:
        getattr(wrapper, attr).update(getattr(wrapped, attr, {}))
    # Issue #17482: set __wrapped__ last so we don't inadvertently copy it
    # from the wrapped function when updating __dict__
    wrapper.__wrapped__ = wrapped
    # Return the wrapper so this can be used as a decorator via partial()
    return wrapper
```

| Константа | 3.12.16 / 3.13.5 | 3.14.10 |
| --- | --- | --- |
| `WRAPPER_ASSIGNMENTS` | `__module__`, `__name__`, `__qualname__`, `__doc__`, `__annotations__`, `__type_params__` | то же, но `__annotate__` вместо `__annotations__` (ленивые аннотации, PEP 649) |
| `WRAPPER_UPDATES` | `('__dict__',)` | `('__dict__',)` |

Пять следствий, каждое проверено прогоном:

1. **Без `wraps`** метод выглядит как `wrapper`, `__qualname__` = `plain.<locals>.wrapper`, `__doc__ = None`, сигнатура `(*args, **kwargs)`. С `wraps` — `C.m2`, docstring и `(self, x: int, *, y=2) -> int`. Это важно не только для красоты: по `__qualname__` строятся логи, pickle-ссылки и ключи кэшей.
2. **`__dict__` обновляется, а не подменяется**: атрибуты обёрнутой функции копируются в собственный словарь обёртки (`_compute.__dict__ is _compute.__wrapped__.__dict__` → `False`). Поэтому `@good @depends("partner_id.name")` сохраняет `_depends`, а «голая» обёртка его теряет (`LOST`). Это ровно то, на что опирается Odoo (раздел 7).
3. **`__wrapped__` ставится последним** — иначе при обёртке уже обёрнутой функции он скопировался бы из её `__dict__` и указывал бы «через уровень» (bpo-17482). Цепочка `deep.__wrapped__.__wrapped__` — это и есть то, что раскручивает `inspect.unwrap`.
4. **Отсутствующие атрибуты молча пропускаются** (`except AttributeError: pass`): можно «обернуть» `partial` или C-функцию — у `partial` нет `__name__`, и обёртка останется с именем `w`.
5. **`__type_params__`** (3.12+, PEP 695): для `def first[T](xs: list[T]) -> T` с `wraps` у обёртки `(T,)`, без — `()`. Копирование по умолчанию добавлено именно в 3.12.

**Связь с уроком #22.** `inspect.signature` по умолчанию идёт по цепочке `__wrapped__` (`follow_wrapped=True`), поэтому показывает сигнатуру оригинала. Отсюда три тонкости:

```py
inspect.signature(C.m2)                         # (self, x: int, *, y=2) -> int
inspect.signature(C.m2, follow_wrapped=False)   # (*args, **kwargs) -> int  — аннотация return скопирована wraps!

def lying(fn):
    @functools.wraps(fn)
    def w(a): return fn(a)
    return w
@lying
def two(a, b): ...
inspect.signature(two)   # (a, b)  — но two(1, 2) -> TypeError: two() takes 1 positional argument but 2 were given
```

- `wraps` **обещает**, что обёртка принимает те же аргументы, но не проверяет это. Если обёртка меняет сигнатуру (съедает первый аргумент, добавляет параметр), выставь `__signature__` явно — он главнее `__wrapped__`: `w.__signature__ = sig.replace(parameters=...)` → `(x, y=3)`.
- `bind()` и все инструменты поверх сигнатуры (Odoo `filter_kwargs`, `ormcache.determine_key`) увидят сигнатуру оригинала — это и нужно, пока обёртка честная.

## 4. Декоратор-класс и почему он ломается на методах

Декоратором может быть любой callable, в том числе класс: `@counted` вызывает `counted(fn)` и получает **экземпляр**; вызов `f(2)` — это `counted.__call__`. Удобно, когда у декоратора есть состояние и методы (`calls`, `reset()`):

```py
class counted:
    def __init__(self, fn):
        functools.update_wrapper(self, fn)   # работает и для экземпляра: у него есть __dict__
        self.fn = fn
        self.calls = 0
    def __call__(self, *a, **kw):
        self.calls += 1
        return self.fn(*a, **kw)

@counted
def f(x): return x * 2
f(2), f.calls, f.__name__, inspect.signature(f)   # (4, 1, 'f', <Signature (x)>)
```

На функции всё прекрасно. А на методе:

```py
class Order:
    @counted
    def total(self, k=1): return 10 * k

Order().total()   # TypeError: Order.total() missing 1 required positional argument: 'self'
type(Order().total).__name__   # 'counted' — а не 'method'
```

**Почему.** Вспомни урок #1: `obj.attr` находит `total` в `type(obj).__mro__` и, если у найденного объекта есть `__get__`, вызывает его. У обычной функции он есть — `func_descr_get` в `Objects/funcobject.c` (3.13.5):

```c
static PyObject *
func_descr_get(PyObject *func, PyObject *obj, PyObject *type)
{
    if (obj == Py_None || obj == NULL) {
        return Py_NewRef(func);           // доступ через класс -> сама функция
    }
    return PyMethod_New(func, obj);       // через экземпляр -> bound method с __self__
}
```

У экземпляра `counted` метода `__get__` нет, поэтому `Order().total` возвращает его как есть, и `self` никто не подставляет. Обходной вызов `o.total(o)` работает — это и есть доказательство.

**Починка — сделать декоратор дескриптором (non-data: только `__get__`):**

```py
import types

class counted:
    ...                                       # __init__ и __call__ как выше
    def __get__(self, instance, owner=None):
        if instance is None:                  # Order.total -> сам декоратор (виден .calls)
            return self
        return types.MethodType(self, instance)

class Order:
    @counted
    def total(self, k=1): return 10 * k

o = Order()
o.total(), o.total(k=2)          # (10, 20)
Order.total.calls                # 2
type(o.total).__name__           # 'method', o.total.__self__ is o -> True
inspect.signature(o.total)       # (k=1)  — signature сама убрала self у bound method
```

`types.MethodType(self, instance)` — та же операция, что `PyMethod_New` в C: при вызове bound method подставит `instance` первым аргументом в `counted.__call__`. Вариант `functools.partial(self, instance)` тоже работает (сигнатура `(k=1)`), но возвращает `partial`, а не `method`: у него нет `__self__`/`__func__`, и `inspect.ismethod` вернёт `False` — а Odoo, например, ищет маршруты через `inspect.getmembers(ctrl, inspect.ismethod)`. Поэтому `MethodType` предпочтительнее.

Две детали, которые легко упустить:

- состояние декоратора-класса живёт **в одном экземпляре на класс**, а не на объект: `calls` — общий счётчик всех `Order`. Нужен счётчик на объект — храни его в `instance.__dict__` или в `WeakKeyDictionary` (урок #15);
- стандартные C-обёртки уже умеют это сами: у `_lru_cache_wrapper` есть `lru_cache_descr_get` в `Modules/_functoolsmodule.c`, который делает ровно `PyMethod_New(self, obj)`. А вот `functools.partial` долго дескриптором не был: в 3.12 `partial`, положенный в класс, вызывается без `self`; в 3.13 `partial_descr_get` выдаёт `FutureWarning: functools.partial will be a method descriptor in future Python versions; wrap it in staticmethod() ...`; в 3.14 он **связывается** с экземпляром (`K().p()` → `('x', <K object>)`). Проверено на всех трёх версиях — код, кладущий `partial` в атрибут класса, на 3.14 меняет поведение.

## 5. Порядок со `staticmethod`, `classmethod`, `property`

`staticmethod`, `classmethod` и `property` — дескрипторы, а не функции (урок #2). Отсюда правило: **они должны быть самыми внешними**, а функция-декоратор — под ними.

| Запись | Результат (3.12–3.14) |
| --- | --- |
| `@classmethod` над `@good` | работает: `A.ok()` → `'A'` |
| `@good` над `@classmethod` | `TypeError: 'classmethod' object is not callable` при вызове |
| `@good` над `@staticmethod` | `S.s(5)` работает, а `S().s(6)` → `TypeError: S.s() takes 1 positional argument but 2 were given` |
| `@property` над `@good` | работает: `Q().v` → `42` |

Второй и третий случаи коварны. `wraps` над `classmethod` проходит без ошибки — с 3.10 `classmethod` и `staticmethod` копируют `__name__`/`__doc__` и имеют `__wrapped__`, — а падает только вызов: обёртка зовёт сам объект `classmethod`, который не callable. `staticmethod` с 3.10 callable, поэтому обёртка над ним работает, **но** результат — обычная функция, она снова становится дескриптором и при доступе через экземпляр получает `self`.

**Цепочки `classmethod` удалены в 3.13.** В 3.9 `classmethod` научился оборачивать другие дескрипторы (`@classmethod @property` = «свойство класса»), в 3.11 это объявили устаревшим, в 3.13 убрали (gh-89519: «The core design of this feature was flawed»):

```py
class P:
    @classmethod
    @property
    def name(cls): return "cls-prop " + cls.__name__

P.name
# 3.12.16: 'cls-prop P'
# 3.13.5 / 3.14.10: <bound method name of <class '__main__.P'>>   — молча другой результат, без ошибки
```

Нужно свойство класса — пиши свой дескриптор. В Odoo 19 он есть: `classproperty` в `odoo/tools/func.py` — `__get__` вызывает `self.fget.__get__(None, owner)()`, то есть явно связывает `classmethod` с классом и сразу вызывает.

## 6. `functools.cache` / `lru_cache` на методах: кэш держит `self`

`lru_cache` — декоратор с параметрами (раздел 2) и дескриптор (раздел 4), поэтому формально на методе работает. Проблема в ключе: `self` — часть аргументов, значит, кэш хранит **сильную** ссылку на каждый экземпляр:

```py
class Report:
    def __init__(self, n): self.n = n
    @functools.lru_cache(maxsize=None)
    def heavy(self, k): return self.n * k

r = Report(3); r.heavy(2)
ref = weakref.ref(r)
del r; gc.collect()
ref() is not None                 # True  — объект жив, его держит кэш
Report.heavy.cache_info()         # CacheInfo(hits=0, misses=1, maxsize=None, currsize=1)
Report.heavy.cache_clear(); gc.collect()
ref() is not None                 # False
```

Последствия: утечка памяти (с `maxsize=None` — неограниченная), один общий кэш на все экземпляры (одна запись вытесняет другие), `self` обязан быть хэшируемым, а при изменении состояния объекта кэш вернёт устаревшее значение. Линтер это тоже ловит (B019 в flake8-bugbear/ruff). Варианты:

- значение на объект без аргументов → `functools.cached_property` (кладёт результат в `instance.__dict__`, живёт и умирает вместе с объектом);
- кэш не зависит от объекта → вынести в функцию модуля или `staticmethod` с ключом из «чистых» значений;
- кэш на экземпляр → создавать в `__init__`: `self.heavy = functools.lru_cache()(self._heavy)` (цикл объект ↔ bound method соберёт циклический GC, урок #14).

Odoo решает это иначе, и это хороший пример для архитектурного вопроса — раздел 7.

## 7. Odoo 19: как устроены декораторы ядра

### 7.1. `api.depends`, `api.constrains`, `api.onchange` — не обёртки, а метки

Эти декораторы ничего не оборачивают: они вешают атрибут на саму функцию и возвращают её. Вся «магия» — в `attrsetter`, `odoo/orm/decorators.py`:

```py
def attrsetter(attr, value) -> Decorator:
    """ Return a function that sets ``attr`` on its argument and returns it. """
    def setter(method):
        setattr(method, attr, value)
        return method

    return setter
```

```py
def depends(*args) -> Decorator:
    if args and callable(args[0]):
        args = args[0]
    elif any('id' in arg.split('.') for arg in args):
        raise NotImplementedError("Compute method cannot depend on field 'id'.")
    return attrsetter('_depends', args)
```

`constrains` (стр. 125–127), `onchange` (стр. 235), `ondelete` (стр. 186), `depends_context` (стр. 296) — то же самое с атрибутами `_constrains`, `_onchange`, `_ondelete`, `_depends_context`. `api.model`, `api.private`, `api.readonly`, `api.autovacuum` даже не фабрики — они ставят `method._api_model = True` и т. п. прямо. Метод остаётся обычной функцией: у него родной `__get__`, сигнатура и `__qualname__`, он без потерь участвует в `super()` и `_inherit`.

Кто читает метки:

- `odoo/orm/fields.py`, `Field.get_depends`: `deps = getattr(func, '_depends', ())` → `depends.extend(deps(model) if callable(deps) else deps)` — отсюда поддержка `@api.depends(lambda self: ...)`;
- `odoo/orm/models.py`, `_constraint_methods`: `getmembers(cls, is_constraint)` с `hasattr(func, '_constrains')`; callable-вариант оборачивается в прокси `@api.constrains(*names) def wrapper(self)`;
- `odoo/service/model.py`, `get_public_method`: проходит по `cls.mro()` и проверяет `getattr(cla_method, '_api_private', False)` — метод, помеченный `@api.private` у предка, остаётся приватным для RPC, даже если переопределение метку не повторило; `call_kw` по `_api_model` решает, делать ли `browse(ids)`.

**Ловушка без скобок.** Я загрузил `odoo/orm/decorators.py` напрямую и смоделировал рекордсет со `__slots__` (в Odoo 19 у `BaseModel` `__slots__ = ['env', '_ids', '_prefetch_ids']`, а `MetaModel.__new__` ставит `__slots__ = ()` каждому классу модели — «this prevents assignment of non-fields on recordsets»):

```py
class Partner(Base):        # Base.__slots__ = ['env', '_ids', '_prefetch_ids']
    __slots__ = ()
    @api.depends            # забыли ('name')
    def _compute_bad(self): ...

Partner._compute_bad.__qualname__                 # 'attrsetter.<locals>.setter'
getattr(Partner._compute_bad, '_depends', ())     # ()  — зависимостей нет
Partner()._compute_bad()
# AttributeError: 'Partner' object has no attribute '_depends' and no __dict__ for setting new attributes
```

`callable(args[0])` принимает метод за «функцию-зависимость», и имя метода связывается с `setter`. Импорт модуля проходит без ошибок, `Field.get_depends` видит пустые зависимости (поле не пересчитывается при изменениях), а при первом вычислении `setter(records)` пытается сделать `setattr(records, '_depends', ...)` и падает с `AttributeError`, в котором нет ни слова про декоратор. На 3.12 сообщение ещё короче: `'Partner' object has no attribute '_depends'`.

**Где обёртка всё-таки есть:** `api.model` для метода `create` превращается в `model_create_multi` (стр. 357–372) — настоящую обёртку с `@wraps(method)`, которая приводит `dict` к `[dict]` и ставит `create._api_model = True`. Благодаря `wraps` (`__dict__` + `__wrapped__`) метки и сигнатура оригинала не теряются.

### 7.2. `tools.ormcache` — класс-фабрика, который возвращает функцию

`ormcache` — класс, но **не** декоратор-класс из раздела 4. Его экземпляр — это уровень 2 фабрики: `__init__` принимает параметры (`@ormcache('model_name', 'mode')`), а `__call__` возвращает обычную функцию (`odoo/tools/cache.py`, стр. 90–100):

```py
    def __call__(self, method: C) -> C:
        assert not hasattr(self, 'method'), "ormcache is already bound to a method"
        self.method = method
        self.determine_key()
        assert self.key is not None, "ormcache.key not initialized"

        @functools.wraps(method)
        def lookup(*args, **kwargs):
            return self.lookup(*args, **kwargs)
        lookup.__cache__ = self  # type: ignore
        return lookup
```

Поэтому `__get__` ему не нужен: в класс модели кладётся функция `lookup`, и связывание с `self` делает родной `func_descr_get`. Проверено загрузкой модуля: `type(w).__name__` → `'function'`, `w.__wrapped__ is _compute_domain`, `inspect.signature(w)` → `(self, model_name, mode='read')`, повторное применение того же экземпляра → `AssertionError: ormcache is already bound to a method`.

Остальное — продолжение уроков #21 и #22:

- `determine_key` строит из `str(signature(self.method))` текст лямбды и выполняет его через `eval` (урок #22) — поэтому `f(m, 'res.partner')` и `f(m, model_name='res.partner')` дают один ключ `('ir.rule', <function _compute_domain>, 'res.partner', 'read')`;
- **сам кэш не в декораторе**, а в реестре: `model.pool._Registry__caches[self.cache_name]`. Ключ начинается с `self._name`, а не с `self`: рекордсет в ключ не попадает и не удерживается, кэш общий для всех запросов к этой БД в данном процессе и сбрасывается через `registry.clear_cache()`. Это и есть ответ на ловушку `lru_cache` из раздела 6;
- `lookup.__cache__ = self` — метка, по которой ядро достаёт объект кэша: `self._xmlid_lookup.__cache__.add_value(...)` в `odoo/addons/base/models/ir_model.py` и `self._get_web_translations_hash.__cache__.get_value(...)` в `ir_http.py`. Через bound method работает потому, что доступ к атрибуту у method прозрачно уходит в `__dict__` функции.

**Находка:** `ormcache_context` в этом коммите сломан. Его `__init__(self, *args, keys, skiparg=None, **kwargs)` принимает `keys`, но никуда не сохраняет, а `determine_key` обращается к `self.keys`. Прогон: `ormcache_context('a', keys=('lang',))(f)` → `AttributeError: 'ormcache_context' object has no attribute 'keys'` (плюс `DeprecationWarning: Since 19.0, use ormcache directly ...`). В просмотренной части ядра (`odoo/orm`, `odoo/tools`, `odoo/service`, `odoo/addons/base/models`) его никто не использует — класс устарел; но если в твоём кастомном модуле остался `@ormcache_context`, на 19.0 модуль упадёт при импорте.

### 7.3. `http.route` — фабрика-замыкание с `wraps` и атрибутами

`route(route=None, **routing)` (`odoo/http.py`, стр. 754) — классическая фабрика в три уровня: `route` → `decorator(endpoint)` → `route_wrapper(self, *args, **params)`. Обёртка настоящая:

```py
        @functools.wraps(endpoint)
        def route_wrapper(self, *args, **params):
            params_ok = filter_kwargs(endpoint, params)
            params_ko = set(params) - set(params_ok)
            if params_ko:
                _logger.warning("%s called ignoring args %s", fname, params_ko)

            result = endpoint(self, *args, **params_ok)
            if routing['type'] == 'http':  # _generate_routing_rules() ensures type is set
                return Response.load(result)
            return result

        route_wrapper.original_routing = routing
        route_wrapper.original_endpoint = endpoint
        return route_wrapper
```

- `routing` — словарь `**routing` из уровня 1, живущий в замыкании; `decorator` правит его до создания обёртки (`type='json'` → `'jsonrpc'` с `DeprecationWarning`, `method=` → `methods`);
- `wraps` даёт обёртке имя и docstring контроллера, а `filter_kwargs` (из урока #22) вызывается от `endpoint`, то есть по сигнатуре оригинала;
- `original_routing` и `original_endpoint` — метки, как у `api.*`. `_generate_routing_rules` проходит по MRO контроллера, сливает `original_routing` предков и потомков (поэтому переопределённый маршрут нужно снова декорировать `@route()` — иначе предупреждение «is not decorated by @route(), decorating it myself»), а потом (стр. 947–949):

```py
                endpoint = functools.partial(method)
                functools.update_wrapper(endpoint, method)
                endpoint.routing = merged_routing
```

`partial` от bound method — дешёвая копия с собственным `__dict__`: `update_wrapper` копирует туда `original_routing`, а итоговый `routing` вешается только на копию, не на общую функцию класса (проверено: `hasattr(ep.__func__, "routing")` → `False`).

### 7.4. Ещё два места

- `synchronized(lock_attr='_lock')` в `odoo/tools/func.py` (стр. 83) — учебная трёхуровневая фабрика: `synchronized` → `synchronized_lock(func, /)` → `@functools.wraps(func) def locked(inst, *args, **kwargs)` с `with getattr(inst, lock_attr)`. Плюс `locked = synchronized()` — готовый декоратор, полученный вызовом фабрики с параметрами по умолчанию.
- `conditional(condition, decorator)` там же — декоратор, который возвращает либо `decorator`, либо `lambda fn: fn`.

## 8. Шпаргалка

| Вопрос | Ответ |
| --- | --- |
| Порядок | выражения декораторов — сверху вниз, применение — снизу вверх, имя связывается один раз |
| С параметрами | фабрика → декоратор → обёртка; дорогое — на уровнях 1–2 |
| «И так, и так» | `def deco(fn=None, /, *, opt=...)`; позиционный параметр → различать `callable` |
| `wraps` | 6 атрибутов (3.14: `__annotate__`), `__dict__` обновляется, `__wrapped__` последним |
| `signature` | идёт по `__wrapped__`; обёртка меняет аргументы → свой `__signature__` |
| Декоратор-класс | нужен `__get__` → `types.MethodType(self, instance)` |
| Встроенные дескрипторы | `classmethod`/`staticmethod`/`property` — самые внешние; цепочки `classmethod` удалены в 3.13 |
| `lru_cache` на методе | держит `self`, общий кэш; `cached_property` или ключ без `self` |
| Odoo | `api.*` — метки на функции; `ormcache`/`route` — обёртки с `wraps`  • метки (`__cache__`, `original_routing`) |

## Практика

1. **`@retry`.** Напиши декоратор `retry`, который работает в трёх формах: `@retry`, `@retry(5)` и `@retry(times=5, exceptions=(KeyError,))`. По умолчанию `times=3`, `exceptions=(Exception,)`. После последней неудачной попытки исключение пробрасывается как есть. Требования: `inspect.signature` обёрнутой функции совпадает с оригиналом, `__qualname__` и `__wrapped__` на месте, а метка, повешенная *до* `@retry` (например, `fn._depends = ...`), сохраняется.
2. **`@counted`.** Напиши декоратор-класс `counted`, который считает вызовы и корректно работает на функциях, методах (`o.m()`, `type(o.m).__name__ == 'method'`) и при доступе через класс (`Cls.m.calls`). Проверь, что `@classmethod` над `@counted` тоже работает, и объясни, что произойдёт с `@counted` над `@classmethod`.
3. **Odoo.** Найди в своём проекте (или в `odoo/addons`) любой собственный декоратор без `functools.wraps` и проверь, что у декорированного метода с ним происходит с `__qualname__` и метками `_depends`/`_api_model`. Отдельно поищи `ormcache_context` в кастомных модулях.

Результат: код `retry` и `counted` (коротко), вывод проверок и что нашёл в пункте 3.

## Вопросы для самопроверки

1. В каком порядке вычисляются и применяются декораторы в стеке `@a @b(1) def f`? Что видно в `dis` и почему `f` связывается только один раз? Как сделать декоратор, который работает и с `@deco`, и с `@deco(...)`, и чем опасна проверка «первый аргумент callable»?
2. Что копирует `functools.wraps`, почему `__wrapped__` ставится последним и как через него работает `inspect.signature`? Когда `wraps` «врёт» и как это исправить? Почему метки Odoo вроде `_depends` переживают обёртку с `wraps` и теряются без неё?
3. Почему декоратор-класс с `__call__` ломается на методе, а функция-декоратор — нет? Как это чинит `__get__`, почему `types.MethodType` лучше `partial`? Почему `lru_cache` на методе — утечка, и как эту проблему обходит `ormcache` в Odoo 19?

## Источники

- [PEP 318 – Decorators for Functions and Methods](https://peps.python.org/pep-0318/)
- [PEP 3129 – Class Decorators](https://peps.python.org/pep-3129/)
- [PEP 614 – Relaxing Grammar Restrictions On Decorators](https://peps.python.org/pep-0614/)
- [Function definitions (Language Reference 3.13)](https://docs.python.org/3.13/reference/compound_stmts.html#function-definitions)
- [functools — update\_wrapper, wraps, lru\_cache, cache, cached\_property (3.13)](https://docs.python.org/3.13/library/functools.html)
- [inspect — Signature, unwrap (3.13)](https://docs.python.org/3.13/library/inspect.html#introspecting-callables-with-the-signature-object)
- [Descriptor Guide — Functions and methods (3.13)](https://docs.python.org/3.13/howto/descriptor.html#functions-and-methods)
- [Built-in functions: classmethod, staticmethod (3.13)](https://docs.python.org/3.13/library/functions.html#classmethod)
- [What's New In Python 3.13 — removal of chained classmethod descriptors](https://docs.python.org/3.13/whatsnew/3.13.html)
- [CPython 3.13.5: Lib/functools.py](https://github.com/python/cpython/blob/v3.13.5/Lib/functools.py)
- [CPython 3.13.5: Modules/\_functoolsmodule.c (partial\_descr\_get, lru\_cache\_descr\_get)](https://github.com/python/cpython/blob/v3.13.5/Modules/_functoolsmodule.c)
- [CPython 3.14.0: Modules/\_functoolsmodule.c (partial как method descriptor)](https://github.com/python/cpython/blob/v3.14.0/Modules/_functoolsmodule.c)
- [CPython 3.13.5: Objects/funcobject.c (func\_descr\_get)](https://github.com/python/cpython/blob/v3.13.5/Objects/funcobject.c)
- [CPython 3.13.5: Python/compile.c (compiler\_decorators, compiler\_apply\_decorators)](https://github.com/python/cpython/blob/v3.13.5/Python/compile.c)
- [odoo/orm/decorators.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/orm/decorators.py)
- [odoo/tools/cache.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/tools/cache.py)
- [odoo/http.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/http.py)
- [odoo/tools/func.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/tools/func.py)
- [odoo/service/model.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/service/model.py)
