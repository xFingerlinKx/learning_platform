---
title: Области видимости LEGB, замыкания и позднее связывание
slug: scopes-legb-closures-late-binding
direction: backend
module: functions-generators
order: 210
level: advanced
kind: lesson
est_minutes: 25
summary: 'Как Python решает области видимости при компиляции: LEGB, UnboundLocalError, global и nonlocal, cell-объекты, позднее связывание.'
outcomes:
- Области видимости решаются при компиляции
- UnboundLocalError и nonlocal
- 'Замыкания изнутри: cell и LOAD_DEREF'
- Позднее связывание и его ловушки
prerequisites: []
tags:
- python
- scopes
- closures
- legb
applies_to:
- python-3.13
- odoo-19
sources:
- title: 'Execution model: naming and binding'
  url: https://docs.python.org/3.13/reference/executionmodel.html#naming-and-binding
- title: The global / nonlocal statements
  url: https://docs.python.org/3.13/reference/simple_stmts.html#the-global-statement
- title: 'The try statement: except clause'
  url: https://docs.python.org/3.13/reference/compound_stmts.html#except-clause
- title: 'Programming FAQ: why do lambdas defined in a loop all return the same result?'
  url: https://docs.python.org/3.13/faq/programming.html#why-do-lambdas-defined-in-a-loop-with-different-values-all-return-the-same-result
- title: dis — Disassembler for Python bytecode (3.13)
  url: https://docs.python.org/3.13/library/dis.html
- title: symtable — access to the compiler's symbol tables
  url: https://docs.python.org/3.13/library/symtable.html
status: published
updated: 2026-12-09
lang: ru
---

Модуль 1.3 закрыт уроком [Урок #20: GIL — что он защищает и чего нет, free-threaded сборка](/directions/backend/lessons/gil-free-threaded-build/) про GIL. Начинаем модуль 1.4 «Функции, замыкания, декораторы, генераторы». Сегодня фундамент для всего модуля: как CPython решает, *где* искать имя. Спойлер: решает он это не во время выполнения, а **при компиляции**, и из этого следуют `UnboundLocalError`, «невидимые» переменные класса в методах, `[2, 2, 2]` вместо `[0, 1, 2]` у лямбд в цикле и то, почему в серверном действии Odoo нельзя написать замыкание.

Все прогоны ниже — **CPython 3.13.5** (как в уроках #19–#20). Вывод `dis` в 3.12 и 3.14 местами отличается названиями инструкций, но механизм тот же.

## 1. Области видимости решаются при компиляции

Распространённое объяснение «Python ищет имя по LEGB: Local → Enclosing → Global → Builtins» верное, но неполное. Ключевое правило из раздела «Execution model» документации:

> Если имя **связывается** где угодно внутри блока (присваивание, `for`, `import`, `def`, `class`, `with ... as`, `except ... as`, параметр функции), оно локально для **всего** этого блока, если нет `global`/`nonlocal`.

«Всего блока» — значит и строк *до* присваивания. Компилятор строит таблицу символов (модуль `symtable` показывает её из Python) и для каждого имени выбирает **инструкцию** загрузки:

| Где имя по таблице символов | Инструкция | Где ищется во время выполнения |
| --- | --- | --- |
| локальное в функции | `LOAD_FAST` / `STORE_FAST` | слот в массиве fast-locals фрейма, по индексу |
| локальное, но захвачено вложенной функцией (cell) | `LOAD_DEREF` / `STORE_DEREF` | объект `cell` в слоте фрейма |
| свободное (из охватывающей функции) | `LOAD_DEREF` | `cell`, скопированный из `func.__closure__` |
| глобальное (или явно `global`) | `LOAD_GLOBAL` / `STORE_GLOBAL` | `f_globals`, затем `f_builtins` |
| тело модуля, тело класса, `exec` | `LOAD_NAME` / `STORE_NAME` | `f_locals` → `f_globals` → builtins |

Важное следствие: внутри функции **нет динамического поиска по LEGB**. `LOAD_FAST` не «откатывается» в глобалы, если локальная переменная пуста: он падает. Перебор по словарям делают только `LOAD_NAME` (модуль/класс/exec) и `LOAD_GLOBAL` (две ступени: globals и builtins). Enclosing вообще не словарь: это ячейки, привязанные к функции при её создании.

Посмотреть решение компилятора можно прямо так:

```py
import symtable

src = """
def a():
    v = 1
    def b():
        return v + len([])
    return b
"""
b = symtable.symtable(src, "<s>", "exec").get_children()[0].get_children()[0]
for s in b.get_symbols():
    print(s.get_name(), "free" if s.is_free() else "global" if s.is_global() else "local")
# v free
# len global
```

Бонус из урока [Урок #19: байткод, dis и специализирующий интерпретатор](/directions/backend/lessons/bytecode-dis-specializing-interpreter/): `LOAD_GLOBAL` специализируется (PEP 659) в `LOAD_GLOBAL_MODULE` / `LOAD_GLOBAL_BUILTIN`, которые проверяют версию ключей словаря globals/builtins и берут значение по закэшированному индексу. Поэтому старый совет «копируй `len` в локальную переменную ради скорости» в 3.11+ почти ничего не даёт.

## 2. UnboundLocalError: локальная, но ещё пустая

```py
x = "global"

def f():
    print(x)      # LOAD_FAST x — слот пуст
    x = "local"   # из-за этой строки x локальна во всей f

f()
# UnboundLocalError: cannot access local variable 'x'
#   where it is not associated with a value
```

`UnboundLocalError` — подкласс `NameError`. Это не «Python не нашёл x», а «x — локальная по таблице символов, но в слоте фрейма пока ничего нет». Тот же эффект бывает в менее очевидных местах:

- `count += 1` в функции без `global` — `+=` тоже связывание, значит `count` локальна, а читается до записи;
- переменная, присвоенная только в одной ветке `if`, или только внутри `try`, где исключение случилось до присваивания;
- `except ValueError as err:` — по спецификации в конце блока `except` выполняется неявный `del err` (чтобы разорвать цикл «исключение → traceback → фрейм → исключение», см. урок [Урок #14: циклический сборщик мусора](/directions/backend/lessons/cyclic-garbage-collector/)). После блока `err` в функции — пустой слот, в модуле — `NameError`. Нужен объект — сохрани в другую переменную.

А вот переменная цикла **не** удаляется: после `for j in range(3): pass` в функции `j == 2`. В отличие от list comprehension: её переменная не утекает наружу (в 3.12+ comprehension инлайнится в функцию по PEP 709, но изоляция переменной сохранена).

## 3. global и nonlocal

- `global name` — все использования `name` в блоке компилируются в `LOAD_GLOBAL`/`STORE_GLOBAL`. Объявлять нужно до использования: `x = 1; global x` в одной функции даёт `SyntaxError: name 'x' is assigned to before global declaration`.
- `nonlocal name` (PEP 3104) — имя связывается с **ближайшей охватывающей функцией**, где оно уже есть. Модуль и класс не считаются: `nonlocal q` без подходящей переменной снаружи — `SyntaxError: no binding for nonlocal 'q' found`. Это ошибка компиляции, а не выполнения.

`global` на практике — запах: состояние процесса, которое не видно в сигнатуре. В Odoo это ещё и ловушка, потому что модуль общий для всех баз и всех запросов воркера (как monkey patching в уроке [Урок #12: monkey patching — механика, риски, безопасный рецепт и итог модуля 1.2](/directions/backend/lessons/monkey-patching/)). `nonlocal` — нормальный инструмент для счётчиков и аккумуляторов в замыканиях и декораторах.

## 4. Тело класса — не охватывающая область

Тело класса выполняется как обычный блок с `LOAD_NAME`/`STORE_NAME` во временном пространстве имён (то самое, что возвращает `__prepare__`, урок [Урок #8: как рождается класс — метаклассы, prepare и init\_subclass](/directions/backend/lessons/metaclasses-class-creation/)). Но для вложенных функций оно **не** является enclosing scope:

```py
class K:
    y = 1
    def m(self):
        return y          # LOAD_GLOBAL y, а не «переменная класса»

K().m()   # NameError: name 'y' is not defined

class C:
    y = 10
    a = [k for k in range(y)]       # OK: первый iterable вычисляется в теле класса
    b = [y * k for k in range(2)]   # NameError: name 'y' is not defined
```

Отсюда `self.y` / `type(self).y` в методах. Правило про comprehension в классе PEP 709 сознательно сохранил: инлайнинг comprehension в 3.12 не сделал переменные класса видимыми внутри неё.

## 5. Замыкания изнутри: cell, **closure**, LOAD\_DEREF

Если вложенная функция читает локальную переменную внешней, компилятор помечает её как **cell variable** у внешней и как **free variable** у внутренней:

```py
def outer():
    n = 0
    def inc():
        nonlocal n
        n += 1
        return n
    return inc

inc = outer()
outer.__code__.co_cellvars    # ('n',)
inc.__code__.co_freevars      # ('n',)
inc.__closure__               # (<cell at 0x...: int object at ...>,)
inc.__closure__[0].cell_contents  # 0
```

`dis` на 3.13.5 (сокращено):

```text
outer:
  MAKE_CELL                1 (n)        # слот n теперь хранит cell, а не int
  LOAD_CONST               1 (0)
  STORE_DEREF              1 (n)        # пишем В ячейку
  LOAD_FAST                1 (n)        # грузим саму ячейку (в 3.12 это был LOAD_CLOSURE)
  BUILD_TUPLE              1
  LOAD_CONST               2 (<code object inc>)
  MAKE_FUNCTION
  SET_FUNCTION_ATTRIBUTE   8 (closure)  # tuple ячеек -> inc.__closure__

inc:
  COPY_FREE_VARS           1            # ячейки из __closure__ -> слоты фрейма
  LOAD_DEREF               0 (n)
  LOAD_CONST               1 (1)
  BINARY_OP               13 (+=)
  STORE_DEREF              0 (n)
```

Три вывода, которые спрашивают на собеседовании:

1. **Замыкание захватывает переменную, а не значение.** `cell` — это маленький объект-коробка с одним указателем. Внешняя и внутренняя функции разделяют одну и ту же коробку; кто бы ни записал в неё последним, все увидят новое значение.
2. **Ячейка живёт, пока жива функция.** Фрейм `outer` давно уничтожен, а `n` жива через `inc.__closure__`. Это тоже ссылка (урок [Урок #13: PyObject и счётчик ссылок](/directions/backend/lessons/pyobject-reference-counting/)): замыкание, захватившее `self` или большой recordset, держит их в памяти столько, сколько живёт функция. А если функция сама лежит в атрибуте этого объекта — получаем цикл для GC (урок #14).
3. **Доступ быстрый:** `LOAD_DEREF` — это слот фрейма плюс разыменование ячейки, без поиска по словарям.

## 6. Позднее связывание

Самая частая ловушка с замыканиями:

```py
fs = [lambda: i for i in range(3)]
print([f() for f in fs])            # [2, 2, 2]

def make():
    hs = []
    for i in range(3):
        hs.append(lambda: i)
    return hs

hs = make()
hs[0].__closure__[0] is hs[2].__closure__[0]   # True — одна ячейка на всех
```

Лямбда не «запоминает» `i` в момент создания. Она запоминает **ячейку** `i`, а значение читает в момент **вызова** — когда цикл уже закончился и в ячейке лежит 2. Для модульного уровня (`for` вне функции) ячейки нет вовсе: лямбды читают глобальную `i` через `LOAD_GLOBAL`, результат тот же.

Три способа связать значение раньше:

```py
# 1. аргумент по умолчанию: вычисляется ОДИН раз, в момент def/lambda
fs = [lambda i=i: i for i in range(3)]          # [0, 1, 2]

# 2. functools.partial: значение кладётся в объект partial
from functools import partial
def show(i): return i
fs = [partial(show, i) for i in range(3)]       # [0, 1, 2]

# 3. фабрика: каждый вызов make_f создаёт свою ячейку
def make_f(i):
    return lambda: i
fs = [make_f(i) for i in range(3)]              # [0, 1, 2]
```

У способа 1 есть цена: `i` становится частью сигнатуры, и вызывающий может её случайно переопределить (`f(5)`). В библиотечном коде чище `partial` или фабрика. А ещё это та же механика, что у знаменитого «изменяемый default — ошибка» (разберём в следующем уроке): default вычисляется **однажды**, при выполнении `def`.

## 7. locals(), exec и два словаря

Два факта, которые ломают «интуитивный LEGB»:

- **PEP 667 (3.13):** в функции `locals()` возвращает независимый снимок. Запись в него ничего не меняет: `loc = locals(); loc["a"] = 99; return a` вернёт старое значение. Для отладчиков есть `frame.f_locals` — в 3.13 это write-through прокси.
- **`exec(code, globals, locals)` с двумя разными словарями** выполняет код «как тело класса»: верхнеуровневые присваивания уходят в `locals`, а функции, определённые в этом коде, ищут свободные имена через `LOAD_GLOBAL`, то есть в `globals`:

```py
code = """
rate = 2
def calc(v):
    return v * rate
result = calc(5)
"""
g = {}
exec(code, g)            # один словарь: result == 10
g, l = {}, {}
exec(code, g, l)         # NameError: name 'rate' is not defined
```

## 8. Мост в Odoo 19

**`safe_eval` и серверные действия.** В `odoo/tools/safe_eval.py` (ветка 19.0) функция `safe_eval` строит `globals_dict` из контекста и вызывает `unsafe_eval(c, globals_dict, None)` с комментарием «empty locals dict makes the eval behave like top-level code». Это ровно случай «один словарь» из раздела 7: в коде серверного действия `def` на верхнем уровне видит переменные, присвоенные выше (`env`, `records`, свои константы), через `LOAD_GLOBAL`. После выполнения `context.update(globals_dict)` — так `action` возвращается из кода наружу.

**Замыкания там запрещены.** Перед выполнением `assert_valid_codeobj` сравнивает множество опкодов (рекурсивно, включая вложенные code objects из `co_consts`) с белым списком `_SAFE_OPCODES`. В этом файле нет `MAKE_CELL`, `COPY_FREE_VARS` и `LOAD_DEREF`, а `STORE_GLOBAL`/`DELETE_GLOBAL` явно лежат в `_BLACKLIST` с пометкой «no reason to allow this». На 3.13 функция-фабрика `def make(limit): return lambda v: v > limit` компилируется ровно в эти опкоды (проверено через `dis`), значит такой код должен упасть с `ValueError: forbidden opcode(s) in ...`. А вот comprehension внутри `def`, ссылающаяся на параметр, на 3.12+ ячеек не создаёт (PEP 709) и проходит. Проверь это сам — это практическая задача ниже.

**«Когда вычисляется» в полях.** Та же логика раннего/позднего вычисления, что у default-аргументов:

```py
date = fields.Date(default=fields.Date.today())               # вычислено ОДИН раз при импорте модуля
date = fields.Date(default=lambda self: fields.Date.today())  # вычисляется при каждом создании
date = fields.Date(default=fields.Date.context_today)          # функция, вызывается с record
```

Первый вариант — классический баг: дата «застывает» на момент старта воркера. Лямбда здесь — это именно позднее связывание, которое нам и нужно. И обратная ситуация: если ты в цикле генерируешь лямбды/методы (например, `setattr(cls, f"_compute_{name}", lambda self: ...)` для нескольких полей), без `name=name` или фабрики все методы будут смотреть на последнее имя из цикла.

## Пример: счётчик вызовов и его ловушки

```py
import functools

def counted(func):
    calls = 0                          # cell variable декоратора

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        nonlocal calls                 # без этого: UnboundLocalError на calls += 1
        calls += 1
        return func(*args, **kwargs)

    wrapper.calls = lambda: calls      # ещё одно замыкание на ту же ячейку
    return wrapper

@counted
def ping():
    return "pong"

ping(); ping()
print(ping.calls())                                   # 2
print(ping.__code__.co_freevars)                      # ('calls', 'func')
print([c.cell_contents for c in ping.__closure__][0]) # 2
```

Порядок ячеек в `__closure__` совпадает с порядком имён в `co_freevars` (здесь `('calls', 'func')`), поэтому `[0]` — это `calls`. Обрати внимание: `calls += 1` в `wrapper` не атомарно (уроки #19–#20): с потоками счётчик может терять инкременты.

## Практическая задача

1. Создай файл `scopes.py` и воспроизведи: `UnboundLocalError` из раздела 2; `[2, 2, 2]` из раздела 6 и все три способа исправления; `NameError` для метода и comprehension в теле класса из раздела 4. Для каждой функции выведи `dis.dis` и подпиши, где `LOAD_FAST`, `LOAD_DEREF`, `LOAD_GLOBAL`, `LOAD_NAME`.
2. В Odoo 19 (серверное действие с типом «Execute Code») проверь три варианта кода:
   - `def big(r): return r.amount_total > limit` с `limit = 1000` выше — должен работать;
   - `def make(limit): return lambda r: r.amount_total > limit` — ожидаю `forbidden opcode(s)`. Какие именно опкоды назовёт сообщение на твоей версии Python?
   - `def g(lim): return [r for r in records if r.amount_total > lim]` — пройдёт ли? Объясни через PEP 709 и версию Python, на которой у тебя крутится Odoo.
3. Найди в своём коде Odoo хотя бы один `default=...` или лямбду в цикле, где важно, *когда* вычисляется выражение, и проверь, что выбран правильный вариант.

Что нужно выяснить:

1. Какие опкоды назвал `safe_eval` во втором варианте и прошёл ли третий? На какой версии Python?
2. Что нашёл в своём коде в пункте 3?

## Вопросы для самопроверки

1. Почему в коде из раздела 2 `UnboundLocalError`, а не печать `"global"`? Когда компилятор решает, что имя локальное, и какой инструкцией байткода оно читается? Чем `LOAD_FAST`, `LOAD_DEREF`, `LOAD_GLOBAL` и `LOAD_NAME` отличаются по тому, *где* ищут имя?
2. Что такое замыкание в терминах CPython (`cell`, `co_cellvars`, `co_freevars`, `__closure__`)? Почему `[lambda: i for i in range(3)]` даёт `[2, 2, 2]`, и какие три способа это исправить? Чем плох способ с default-аргументом в публичном API?
3. Почему метод класса не видит переменную, объявленную в теле класса, и почему `[y * k for k in range(2)]` в теле класса падает, а `[k for k in range(y)]` — нет? И почему `exec(code, g, l)` с двумя словарями ломает `def`, который читает переменную верхнего уровня, а `safe_eval` в Odoo 19 — нет?

## Источники

- [Execution model: naming and binding](https://docs.python.org/3.13/reference/executionmodel.html#naming-and-binding)
- [The global / nonlocal statements](https://docs.python.org/3.13/reference/simple_stmts.html#the-global-statement)
- [The try statement: except clause](https://docs.python.org/3.13/reference/compound_stmts.html#except-clause)
- [Programming FAQ: why do lambdas defined in a loop all return the same result?](https://docs.python.org/3.13/faq/programming.html#why-do-lambdas-defined-in-a-loop-with-different-values-all-return-the-same-result)
- [dis — Disassembler for Python bytecode (3.13)](https://docs.python.org/3.13/library/dis.html)
- [symtable — access to the compiler's symbol tables](https://docs.python.org/3.13/library/symtable.html)
- [PEP 227 – Statically Nested Scopes](https://peps.python.org/pep-0227/)
- [PEP 3104 – Access to Names in Outer Scopes](https://peps.python.org/pep-3104/)
- [PEP 709 – Inlined comprehensions](https://peps.python.org/pep-0709/)
- [PEP 667 – Consistent views of namespaces](https://peps.python.org/pep-0667/)
- [odoo/tools/safe\_eval.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/tools/safe_eval.py)
