---
title: 'Структурное сопоставление match/case: байткод, __match_args__, ловушки'
slug: structural-pattern-matching
direction: backend
module: functions-generators
order: 270
level: advanced
kind: lesson
est_minutes: 25
summary: 'Что такое match и чем он не является: байткод, sequence-, mapping- и class-паттерны, __match_args__, порядок проверок и производительность.'
outcomes:
- Каркас байткода match
- Sequence- и mapping-паттерны
- Class-паттерн и __match_args__
- Capture против value, guard и порядок проверок
prerequisites: []
tags:
- python
- match
- pattern-matching
- bytecode
applies_to:
- python-3.13
- odoo-19
sources:
- title: 'PEP 634 — Structural Pattern Matching: Specification'
  url: https://peps.python.org/pep-0634/
- title: 'PEP 635 — Structural Pattern Matching: Motivation and Rationale'
  url: https://peps.python.org/pep-0635/
- title: 'PEP 636 — Structural Pattern Matching: Tutorial'
  url: https://peps.python.org/pep-0636/
- title: PEP 617 — New PEG parser for CPython
  url: https://peps.python.org/pep-0617/
- title: 'Справочник языка: The match statement'
  url: https://docs.python.org/3/reference/compound_stmts.html#the-match-statement
- title: dis — Disassembler for Python bytecode (MATCH_CLASS, MATCH_MAPPING, MATCH_SEQUENCE, MATCH_KEYS, GET_LEN)
  url: https://docs.python.org/3/library/dis.html
status: published
updated: 2026-12-09
lang: ru
---

В уроке [Урок #19: байткод, dis и специализирующий интерпретатор](/directions/backend/lessons/bytecode-dis-specializing-interpreter/) мы научились читать байткод, в [Урок #18: is против ==, кэш малых целых и интернирование строк](/directions/backend/lessons/is-vs-eq-small-ints-interning/) разобрали `is` против `==`, а в [Урок #6: свой контейнер и протоколы collections.abc](/directions/backend/lessons/custom-container-collections-abc/) — протоколы `collections.abc`. Сегодня все три темы сходятся в `match`/`case`. Его часто называют «switch для Python», и это главное заблуждение: в Python нет таблицы переходов, `case` проверяются строго по очереди, а каждая проверка — это набор обычных операций (`isinstance`, `len`, `==`, `getattr`, `dict.get`), которые могут выполнять твой код и падать. Разберём, какие инструкции генерирует компилятор, почему `str` не подходит под `case [*_]`, почему `case RED:` тихо ловит всё подряд, откуда берётся `__match_args__` у dataclass и почему `case (True, _, 0)` не совпадёт с `(1, 0, 0)`. Мост к Odoo 19: где ядро уже использует `match` (cron, тесты, `Form`, домены), какие там тонкости, и где `match` был бы уместен — разбор x2many-команд `Command` вроде `(0, 0, vals)`.

Все прогоны — **CPython 3.13.5**; где вывод отличается, я отдельно проверил на 3.12.16 и 3.14.10. Odoo — ветка 19.0, коммит `c647cc9` (30.11.2026); номера строк — по нему. Исходники CPython — теги v3.13.5 и v3.14.0.

## 1. Что такое `match` и чем он не является

- Появился в **3.10** по трём PEP: **PEP 634** — спецификация, **PEP 635** — мотивация и обоснование, **PEP 636** — учебник. Odoo 19 поддерживает Python 3.10–3.14 (`MIN_PY_VERSION = (3, 10)` в `odoo/release.py`, строка 39), так что `match` в Odoo-коде разрешён.
- `match` и `case` — **мягкие ключевые слова** (soft keywords): `match = [1]` и `match match:` — валидный код. Это сделано, чтобы не сломать миллионы строк, где `match` — имя переменной (например, `re.match`). Такой контекстный разбор стал практичным благодаря PEG-парсеру (PEP 617), который заменил старый LL(1)-парсер в 3.9.
- Выражение после `match` (subject) вычисляется **один раз**. Дальше `case` проверяются **сверху вниз**, выполняется первый подошедший блок; если не подошёл ни один, ничего не происходит — никакого исключения, в отличие от `match` в Rust/Scala.
- **Нет таблицы переходов.** Даже `case 1: ... case 2: ...` компилируется в цепочку сравнений `==`. По скорости это `if/elif`, а не `switch` из C.
- Главная идея — **деструктуризация**: проверить форму данных и одновременно достать из них части в переменные.

Карта паттернов (PEP 634):

| Паттерн | Пример | Как проверяется |
| --- | --- | --- |
| литерал | `case 0:`, `case "char":` | `subject == 0` |
| синглтон | `case None:`, `case True:` | `subject is None` |
| capture | `case x:` | всегда успех, связывает имя |
| wildcard | `case _:` | всегда успех, ничего не связывает |
| value (dotted) | `case Command.CREATE:` | `subject == Command.CREATE` |
| sequence | `case [a, b, *rest]:` | флаг типа + `len`  • распаковка |
| mapping | `case {"type": t, **rest}:` | флаг типа + `len`  • `.get(key, dummy)` |
| class | `case Point(x=0, y=yy):` | `isinstance`  • `getattr` |
| OR | `case 1 \| 2:` | альтернативы слева направо |
| AS | `case [_, _] as pair:` | паттерн + связывание всего значения |

## 2. Что генерирует компилятор: общий каркас

Возьмём функцию со всеми видами паттернов (полный вывод — в файлах `out1-python3.1x.txt` прогона):

```py
def f(cmd):
    match cmd:
        case (0, _, vals):
            return "create", vals
        case {"type": t, **rest}:
            return t, rest
        case Point(x=0, y=yy):
            return yy
        case Point(a, b) if a > b:
            return a
        case Color.RED | Color.GREEN:
            return "c"
        case [first, *others]:
            return first, others
        case _:
            return None
```

Первый `case` в **CPython 3.13.5**:

```py
  3            LOAD_FAST                0 (cmd)        # subject на стек — один раз
  4            COPY                     1              # копия для этого case
               MATCH_SEQUENCE                          # флаг Py_TPFLAGS_SEQUENCE?
               POP_JUMP_IF_FALSE       21 (to L2)
               GET_LEN                                 # len(subject)
               LOAD_CONST               1 (3)
               COMPARE_OP              72 (==)
               POP_JUMP_IF_FALSE       15 (to L2)
               UNPACK_SEQUENCE          3              # разложить на 3 элемента
               LOAD_CONST               2 (0)
               COMPARE_OP              88 (bool(==))   # элемент[0] == 0
               POP_JUMP_IF_FALSE        7 (to L1)
               POP_TOP                                 # "_" — просто выбросить
               STORE_FAST               1 (vals)       # связывание — в самом конце
               POP_TOP                                 # убрать subject
  5            LOAD_CONST               3 ('create')
               ...
  4    L1:     POP_TOP                                 # неудача: чистим стек
       L2:     POP_TOP
  6            COPY                     1              # следующий case
```

Что здесь важно понять:

- **Subject живёт на стеке** всё время `match`. Каждый `case` начинается с `COPY 1` — работает с копией ссылки, а при неудаче ветка `L1/L2` снимает со стека всё, что успела положить, и переходит к следующему `case`. Последний «настоящий» `case` перед `case _` копию уже не делает: в конце функции `MATCH_SEQUENCE` идёт без `COPY 1`. В `compiler_match_inner` (`Python/compile.c` 3.13.5, строки 7448–7461) так и написано: «Only copy the subject if we're *not* on the last case».
- **Литерал — это `==`** (`COMPARE_OP ... (==)`), а синглтоны `None`/`True`/`False` — это `is`. Для `case True:` все три версии дают `LOAD_CONST True` + `IS_OP 0`, для `case None:` — даже без `IS_OP`, одной инструкцией `POP_JUMP_IF_NOT_NONE`.
- **Связывание имён откладывается** до момента, когда весь паттерн совпал: компилятор копит имена в списке `pc->stores` и делает `STORE_FAST` в самом конце. Поэтому `(0, _, vals)` сначала проверяет `элемент[0] == 0`, и только потом записывает `vals`.

Отличия версий — только в деталях кодогенерации, сами `MATCH_*` одинаковы:

- **3.12.16:** `COMPARE_OP 40 (==)` без пометки `bool(...)`, адреса в байтах, `STORE_FAST` по одному.
- **3.13.5:** `COMPARE_OP 88 (bool(==))` — сравнение сразу даёт `bool` для перехода (новое в 3.13); суперинструкции `STORE_FAST_STORE_FAST`/`LOAD_FAST_LOAD_FAST`; `RETURN_CONST`.
- **3.14.10:** после каждого условного перехода — `NOT_TAKEN` (маркер для мониторинга ветвлений), малые целые грузятся `LOAD_SMALL_INT 3` вместо `LOAD_CONST`, `LOAD_FAST_BORROW` вместо `LOAD_FAST`, `RETURN_CONST` удалён (`LOAD_CONST` + `RETURN_VALUE`), а `BINARY_SUBSCR` заменён на `BINARY_OP 26 ([])`.

## 3. Sequence-паттерн: `MATCH_SEQUENCE`, `GET_LEN`, распаковка

`MATCH_SEQUENCE` в `Python/bytecodes.c` (3.13.5) — это одна проверка бита в типе, без вызова методов:

```py
inst(MATCH_SEQUENCE, (subject -- subject, res)) {
    int match = Py_TYPE(subject)->tp_flags & Py_TPFLAGS_SEQUENCE;
    res = match ? Py_True : Py_False;
}
```

Дальше всё зависит от формы паттерна (функция `compiler_pattern_sequence` в `Python/compile.c` 3.13.5; в 3.14 она называется `codegen_pattern_sequence` и живёт в `Python/codegen.c`):

- **Без звёздочки** `[a, b, c]`: `GET_LEN` + `== 3`, потом `UNPACK_SEQUENCE 3`.
- **Со звёздочкой-именем** `[first, *others]`: `GET_LEN` + `>= 1`, потом `UNPACK_EX 1` — `others` всегда будет **списком**, даже если subject — кортеж или `range`.
- **Со звёздочкой-wildcard** `[first, *_, last]`: распаковывать всё незачем, и компилятор (`pattern_helper_sequence_subscr`) берёт элементы по индексу. Индекс с конца он вычисляет сам — `len(s) - 1`, потому что, как сказано в комментарии, «the subject may not support negative indexing»:

```py
  5           MATCH_SEQUENCE
              POP_JUMP_IF_FALSE       24 (to L1)
              GET_LEN
              LOAD_CONST               1 (2)
              COMPARE_OP             172 (>=)
              POP_JUMP_IF_FALSE       18 (to L1)
              COPY                     1
              LOAD_CONST               2 (0)
              BINARY_SUBSCR                      # s[0]
              SWAP                     2
              COPY                     1
              GET_LEN
              LOAD_CONST               3 (1)
              BINARY_OP               10 (-)
              BINARY_SUBSCR                      # s[len(s) - 1]
```

В 3.14.10 на месте `BINARY_SUBSCR` стоит `BINARY_OP 26 ([])`. Практический вывод: `[first, *_, last]` на списке в миллион элементов — O(1), а `[first, *rest, last]` — O(n), потому что строит `rest`.

- **Только wildcard-ы** `[]`, `[_, _]`, `[*_]` — только проверка флага и длины, без распаковки.

Обрати внимание: `GET_LEN` вызывает `len()` **в каждом case заново**. В моём прогоне со списком-шпионом `__len__` вызвался трижды для трёх sequence-кейсов подряд. Спецификация разрешает реализации кэшировать такие значения, но CPython этого не делает — и полагаться нельзя ни на то, ни на другое.

## 4. Что считается последовательностью и отображением

Правило из справочника языка: последовательность — это класс, унаследованный от `collections.abc.Sequence` или зарегистрированный в нём, встроенный класс с битом `Py_TPFLAGS_SEQUENCE` или наследник любого из них. С отображениями так же: `Mapping` и `Py_TPFLAGS_MAPPING`. Прогон `kind(x)` с `case [*_]` / `case {}`:

| Тип | Результат | Почему |
| --- | --- | --- |
| `list`, `tuple`, `range`, `memoryview` | sequence | бит выставлен в C (`Objects/listobject.c` и др.) |
| `array.array`, `collections.deque` | sequence | бит выставлен в C-модулях |
| **`str`, `bytes`, `bytearray`** | **other** | бита нет — сознательное решение PEP 634 |
| итератор, генератор | other | не `Sequence`: длины и индексации нет |
| класс с `__len__`/`__getitem__` | other | утиная типизация не работает |
| тот же класс + `Sequence.register(...)` | sequence | `register` ставит бит |
| наследник `collections.abc.Sequence` | sequence | `__abc_tpflags__` при создании класса |
| `dict`, `OrderedDict`, `defaultdict`, `Counter`, `mappingproxy` | mapping | бит / регистрация в `Mapping` |
| `set`, `frozenset` | other | множество — не sequence и не mapping |

Почему `str` исключили: строка — последовательность строк, и `case [x, *rest]` на строке рекурсивно разбирал бы символы. Почти всегда это ошибка: ждали список токенов, пришла строка `"abc"` — и она бы «совпала». PEP 635 прямо объясняет это исключение.

Как работает механика флагов. В `Lib/_collections_abc.py` у `Sequence` есть `__abc_tpflags__ = 1 << 5` (это `Py_TPFLAGS_SEQUENCE`), у `Mapping` — `1 << 6`. При создании класса `_abc._abc_init` переносит эти биты в `tp_flags` наследника (`Modules/_abc.c`, строки 511–536), а `_abc_register` ставит бит регистрируемому классу и всем его подклассам через `_PyType_SetFlagsRecursive`. Тонкость: в `_collections_abc.py` есть строка `Sequence.register(str)`, но `set_flags_recursive` в `Objects/typeobject.c` пропускает типы с `Py_TPFLAGS_IMMUTABLETYPE` — встроенный `str` неизменяем, поэтому `isinstance("ab", Sequence)` истинно, а sequence-паттерн строку всё равно не берёт. Это хороший вопрос на собеседовании: `isinstance` и `match` смотрят на разные вещи.

## 5. Mapping-паттерн: `MATCH_MAPPING`, `MATCH_KEYS` и `**rest`

```py
  8            COPY                     1
               MATCH_MAPPING                           # бит Py_TPFLAGS_MAPPING?
               POP_JUMP_IF_FALSE       30 (to L6)
               GET_LEN
               LOAD_CONST               4 (1)
               COMPARE_OP             172 (>=)          # ключей не меньше, чем в паттерне
               POP_JUMP_IF_FALSE       24 (to L6)
               LOAD_CONST               9 (('type',))
               MATCH_KEYS                              # кортеж значений или None
               COPY                     1
               POP_JUMP_IF_NONE        17 (to L5)
               UNPACK_SEQUENCE          1
               ...
               BUILD_MAP                0              # **rest: копия словаря...
               SWAP                     3
               DICT_UPDATE              2
               ...
               DELETE_SUBSCR                           # ...минус сопоставленные ключи
               STORE_FAST_STORE_FAST   67 (rest, t)
```

Детали из `_PyEval_MatchKeys` (`Python/ceval.c` 3.13.5, строки 358–434):

- Значения достаются через **двухаргументный `map.get(key, dummy)`**, где `dummy = object()`. Комментарий в исходнике объясняет два мотива: атомарно проверить ключ и взять значение без обработки исключений, и **не создавать ключи** в подклассах вроде `defaultdict`, у которых есть `__missing__`. Проверено: после `case {"missing": v}` на пустом `defaultdict(list)` словарь остался пустым. Следствие: если у твоего подкласса `dict` переопределён `get`, `match` вызовет именно его (в прогоне `LogMap.get` напечатал `get a`, `get b`), а `__getitem__` — нет.
- **Лишние ключи игнорируются**: `{"type": t}` совпадёт с `{"type": "x", "extra": 1}`. Это противоположность sequence-паттерну, где длина должна совпасть точно. Нужно «ровно эти ключи» — пиши `{"type": t, **rest}` и `if not rest`.
- `**rest` — всегда новый `dict` (копия минус сопоставленные ключи), даже если subject — `OrderedDict` или `mappingproxy`. `**_` запрещён синтаксисом — он ничего бы не добавил.
- `case {}:` совпадает с **любым** отображением, а `case []:` — только с пустой последовательностью.
- Дубликаты ключей: литералы ловит компилятор (`SyntaxError: mapping pattern checks duplicate key ('k')`), а для value-паттернов `{K.a: 1, K.b: 1}` с одинаковыми значениями — тот же текст, но уже `ValueError` во время выполнения.

## 6. Class-паттерн: `MATCH_CLASS` и `__match_args__`

```py
 10            COPY                     1
               LOAD_GLOBAL              0 (Point)
               LOAD_CONST               6 (('x', 'y'))    # имена keyword-подпаттернов
               MATCH_CLASS              0                 # oparg = число позиционных
               COPY                     1
               POP_JUMP_IF_NONE        11 (to L7)
               UNPACK_SEQUENCE          2                 # кортеж атрибутов
```

`MATCH_CLASS` вызывает `_PyEval_MatchClass` (`Python/ceval.c` 3.13.5, строки 462–573). Алгоритм:

1. Если `Point` — не класс, `TypeError: called match pattern must be a class`. Поэтому `case f():` компилируется (синтаксически это class-паттерн), но падает во время выполнения, если `f` — функция.
2. **`PyObject_IsInstance(subject, Point)`** — значит, работают `__instancecheck__` и ABC: `case collections.abc.Sized():` совпадает со списком (вспомни `ABCMeta` из [Урок #9: new и init, class\_getitem, ABCMeta](/directions/backend/lessons/new-init-class-getitem-abcmeta/)).
3. Позиционные подпаттерны переводятся в имена через **`Point.__match_args__`** — он обязан быть кортежем строк (`TypeError: BadArgs.__match_args__ must be a tuple (got list)`). Позиционных больше, чем имён, — `TypeError: Plain() accepts 0 positional sub-patterns (1 given)`.
4. Для каждого имени — **`getattr`** через `PyObject_GetOptionalAttr`: нет атрибута (`AttributeError`) — просто «не совпало», а **любое другое исключение летит наружу**. В прогоне `property`, бросающий `ValueError`, прервал весь `match`.
5. Одно имя дважды (`Point(1, x=1)`, где `__match_args__ = ('x', 'y')`) — `TypeError: Point() got multiple sub-patterns for attribute 'x'`.
6. Полученные атрибуты кладутся в кортеж, дальше по ним идут обычные подпаттерны (`== 0`, связывание `yy`).

**Откуда `__match_args__`.** `@dataclass` генерирует его сам (`Lib/dataclasses.py` 3.14.0, строки 1178–1181) из полей, которые попадают в `__init__` позиционно: `tuple(f.name for f in std_init_fields)`. Поля `kw_only=True` и `init=False` туда не входят — у `@dataclass(kw_only=True) class KW: a: int` будет `KW.__match_args__ == ()`, и `case KW(1)` упадёт. Отключить генерацию можно через `match_args=False`; если класс задал `__match_args__` сам, dataclass его не трогает. `namedtuple` тоже генерирует `__match_args__`.

**Самосопоставляемые встроенные типы.** `case int(n):` связывает с `n` сам subject — без `__match_args__`. Это флаг `_Py_TPFLAGS_MATCH_SELF` у `bool`, `bytearray`, `bytes`, `dict`, `float`, `frozenset`, `int`, `list`, `set`, `str`, `tuple`. Он наследуется (`inherit_special` в `Objects/typeobject.c`, строки 7497–7499): `case int(n)` на `MyInt(7)` даёт `n` типа `MyInt`. Но комментарий в `_PyEval_MatchClass` говорит, что флаг учитывается, только если класс **не определил** `__match_args__`: подкласс `int` с `__match_args__ = ("real",)` сопоставляется уже по атрибуту `real`.

Ловушка порядка: `bool` — подкласс `int`, поэтому `case int(n):` перед `case bool(b):` заберёт и `True`. Конкретный тип всегда ставь выше общего.

## 7. Capture против value, guard, OR, wildcard

**Голое имя — это всегда capture**, а не сравнение с константой:

```py
RED = 1
match color:
    case RED:        # НЕ "color == RED", а "RED = color"!
        ...
    case 2:
        ...
# SyntaxError: name capture 'RED' makes remaining patterns unreachable
```

Компилятор спасает, только если после такого `case` есть ещё ветки. Если `case RED:` последний, код молча работает «неправильно» — ловит всё и присваивает `RED` значение subject: внутри функции это новая локальная переменная, на уровне модуля — перезапись глобальной (правила областей видимости — из [Урок #21: области видимости LEGB, замыкания и позднее связывание](/directions/backend/lessons/scopes-legb-closures-late-binding/)). Чтобы сравнить с константой, нужна **точка в имени**: `Color.RED`, `Command.CREATE`, `self.STATE_DONE` — это value-паттерн, `LOAD_GLOBAL Color` + `LOAD_ATTR RED` + `==`. Именно поэтому Enum и константы класса так хорошо дружат с `match`.

**Guard** (`case Point(a, b) if a > b:`) вычисляется после успешного паттерна, когда имена **уже связаны**. Если guard ложен — переход к следующему `case`, а `a`, `b` остаются связанными (в 3.13 при неудачном guard переход идёт на `L9` без снятия связей). Порядок guard-ов гарантирован: сверху вниз, по одному, и только для кейсов, чей паттерн совпал.

**OR-паттерн** `Color.RED | Color.GREEN` проверяет альтернативы слева направо (две цепочки `COPY` + `==` + `JUMP_FORWARD`) до первой удачной. Все альтернативы обязаны связывать **одинаковые имена** — иначе `SyntaxError: alternative patterns bind different names`. Причина очевидна: после `case [a] | (a, b):` непонятно, существует ли `b`. `str() | bytes() as s` работает, потому что `as` связывает имя один раз на весь OR.

**Wildcard `_`** не связывает ничего (в байткоде — `POP_TOP`), и его можно повторять: `(_, _, x)`. А вот `case [a, a]:` — `SyntaxError: multiple assignments to name 'a' in pattern`: «одинаковые элементы» так не проверяются, нужен guard `case [a, b] if a == b`.

**Irrefutable** (неопровержимый) — паттерн, который совпадает с чем угодно: capture, `_`, их OR и группы. Такой `case` без guard допустим только последним: `case _:` выше других даёт `SyntaxError: wildcard makes remaining patterns unreachable`. Компилятор знает, что это `case _`, и вместо проверки генерирует `NOP`.

Ещё ограничения грамматики: в паттерне нельзя писать выражения (`case 1 + 1:` — `SyntaxError`, разрешено только `+`/`-` для комплексных литералов вроде `1 + 2j`), вызовы функций (`case f(x)` — это class-паттерн, не вызов) и две звёздочки (`multiple starred names in sequence pattern`).

## 8. Порядок проверок и побочные эффекты

Паттерны выглядят декларативно, но на деле они выполняют пользовательский код. Что я увидел в прогоне `exp3.py`:

- Subject вычисляется **один раз** — даже если совпал второй `case`.
- `__len__` вызывается в **каждом** sequence/mapping-кейсе заново.
- `__eq__` вызывается с subject **слева**: `элемент == значение`. Для `case [_, V.v]` и `int` слева `int.__eq__` вернул `NotImplemented`, и сработал отражённый `V.__eq__(2)` — тот же протокол, что в [Урок #18: is против ==, кэш малых целых и интернирование строк](/directions/backend/lessons/is-vs-eq-small-ints-interning/).
- Guard-ы — обычные выражения; в них можно (но не стоит) иметь побочные эффекты.
- `isinstance` может дёрнуть `__instancecheck__`, `getattr` — свойство или `__getattr__` (в Odoo это могло бы быть ленивое вычисление поля с запросом в БД!).

**Связывание при неудаче.** Справочник прямо пишет: при неудачном сопоставлении часть подпаттернов могла успеть совпасть, «do not rely on bindings being made for a failed match», и наоборот — не рассчитывай, что переменные не изменились. В CPython 3.13 это выглядит так:

```py
def partial(x):
    match x:
        case [a, 2]: return "pair"
        case [b, c] if c > 100: return "big"
        case _: return {k: v for k, v in locals().items() if k in "abc"}

partial([1, 3])   # {'b': 1, 'c': 3}  — 'a' НЕ связан, 'b' и 'c' — связаны
```

`a` не связан, потому что CPython откладывает `STORE_FAST` до конца паттерна, а `b`, `c` связаны, потому что guard проверяется после связывания. Другая реализация (PyPy) имеет право вести себя иначе.

## 9. Производительность: `match` против `if/elif`

Микробенчмарк `exp5.py`: 6000 x2many-команд, `Command` — `IntEnum`, лучшее из 5 повторов:

| Вариант | 3.12.16 | 3.13.5 | 3.14.10 |
| --- | --- | --- | --- |
| `if c[0] == Command.CREATE: ... elif` | 0,39 мс | 0,43 мс | 0,44 мс |
| `match c[0]: case Command.CREATE:` | 0,40 мс | 0,38 мс | 0,42 мс |
| `match c: case (Command.CREATE, _, _):` | 0,59 мс | 0,66 мс | 0,59 мс |

Вывод: `match` по значению — это те же сравнения, что и `if/elif` (разница в пределах шума). Полный структурный разбор примерно в 1,3–1,5 раза дороже, потому что каждый `case` заново делает `MATCH_SEQUENCE`, `GET_LEN` и распаковку. Для бизнес-логики это несущественно; в горячем цикле ORM на миллионах записей — уже повод подумать. `match` выбирают ради читаемости и проверки формы данных, а не ради скорости.

## 10. Мост к Odoo 19

### Где ядро уже использует `match`

В этом срезе исходников (пакет `odoo/` ветки 19.0 вместе с `odoo/addons/base`; остальные аддоны в срезе отсутствуют) — **11 операторов `match`**, то есть он используется точечно, а основной стиль Odoo по-прежнему `if/elif`:

- `odoo/tools/float_utils.py`, строка 134 — `match rounding_method:` по строкам `'HALF-UP'`, `'HALF-EVEN'`… с `case _: raise ValueError`;
- `odoo/tools/convert.py`, строка 141 — тип `<value type="...">` при загрузке XML-данных;
- `odoo/orm/fields_temporal.py`, строка 48 — `match property_name:` для `year_number`, `quarter_number`…;
- `odoo/tools/populate.py`, строки 210, 269, 421 — `match field.type:` с OR-паттернами `'char' | 'text'`;
- `odoo/orm/domains.py`, строка 1885 — оптимизация домена `a ANY (id IN X)`;
- `odoo/addons/base/models/ir_actions_report.py`, строка 620 — код возврата wkhtmltopdf;
- `odoo/addons/base/models/ir_cron.py`, строка 512; `odoo/tests/common.py`, строка 711; `odoo/tests/form.py`, строка 624 — разберём ниже.

Большинство из них — «switch по строке», и это нормальное, но самое слабое применение `match`. Три места интереснее.

### `ir_cron._run_job`: кортеж как subject и `True` через `is`

```py
success = False
try:
    cron._callback(...)
    success = True
except Exception:
    ...
finally:
    done, remaining = progress.done, progress.remaining
    match (success, done, remaining):
        case (False, d, r) if d and r:
            pass                                   # упал, но успел закоммитить прогресс
        case (False, _, _):
            status = CompletionStatus.FAILED
        case (True, _, 0):
            status = CompletionStatus.FULLY_DONE
        case (True, 0, _) if loop_count == 0:
            status = CompletionStatus.PARTIALLY_DONE
        case (True, 0, _):
            status = CompletionStatus.PARTIALLY_DONE
        case (True, _, _):
            pass                                   # обработал часть — следующий круг
```

Это хороший пример «таблицы решений»: шесть строк читаются как таблица истинности, и порядок кейсов здесь — часть логики (`(True, _, 0)` проверяется раньше `(True, 0, _)`). Что происходит под капотом:

- компилятор **строит кортеж** `BUILD_TUPLE 3` только ради `match`, а потом каждый `case` снова делает `MATCH_SEQUENCE` + `GET_LEN == 3` + `UNPACK_SEQUENCE 3` — я проверил `dis` на всех трёх версиях;
- `False`/`True` в паттерне — это `IS_OP`, а не `==`. Код корректен, потому что `success` всегда настоящий `bool`. Но если кто-то перепишет на `success = 1` или `success = result_count`, то `case (True, _, 0)` молча перестанет совпадать: `f(1, 0, 0)` в моём прогоне вернул `"other"`, а `f(True, 0, 0)` — `"done"`;
- `0` в паттерне — это `==`, поэтому `remaining = 0.0` тоже подойдёт.

### `assertRecordValues`: class-паттерны и walrus в guard

```py
match record._fields[field_name]:
    case odoo.fields.Many2one():
        record_value = record_value.id
    case odoo.fields.One2many() | odoo.fields.Many2many():
        record_value = sorted(record_value.ids)
    case odoo.fields.Float() as field if digits := field.get_digits(record.env):
        record_value = Approx(record_value, digits[1], decorate=False)
    case odoo.fields.Monetary() as field if currency_field_name := field.get_currency_field(record):
        ...
```

Здесь `match` используется как диспетчер по типу поля. `Many2one()` без аргументов — это чистый `isinstance` (`MATCH_CLASS 0` с пустым кортежем имён), `__match_args__` не нужен. `as field` связывает сам объект поля, а guard с `:=` одновременно проверяет условие и сохраняет результат. Обрати внимание на порядок: в Odoo 19 `Monetary` — не подкласс `Float` (оба объявлены как `Field[float]` в `odoo/orm/fields_numeric.py`, строки 60 и 185), иначе ветка `Monetary` была бы недостижима для полей с digits. Если завтра иерархию поменяют, порядок кейсов станет багом — и ни компилятор, ни линтер об этом не скажут.

### `Form._apply_onchange_`: `Command` как value-паттерн

```py
for cmd in value:
    match cmd[0]:
        case Command.CREATE:
            ...
        case Command.UPDATE:
            ...
        case Command.DELETE | Command.UNLINK:
            field_value.remove(cmd[1])
        case Command.LINK:
            field_value.add(cmd[1], convert_read_to_form(cmd[2], subfields))
        case c:
            raise ValueError(f"Unexpected onchange() o2m command {c!r}")
```

`Command` — это `enum.IntEnum` (`odoo/orm/commands.py`, строка 11), поэтому `case Command.CREATE` — value-паттерн с `==`, и он совпадает и с `Command.CREATE`, и с голым `0` из JSON (`0 == Command.CREATE` истинно для `IntEnum`). Последний `case c:` — осознанный capture как «всё остальное» с именем для сообщения об ошибке. Это правильная альтернатива `case _:`, когда значение нужно в теле.

### `domains.py`: неисчерпывающий `match`

В `_optimize_m2o_bypass_comodel_id_lookup` (строки 1885–1895) у `match suboperator:` четыре кейса и **нет** `case _`. Если бы пришёл пятый оператор, `domain` остался бы несвязанным, и следующая строка упала бы с `UnboundLocalError`. Код корректен только потому, что выше условие `suboperator in ('in', 'not in', 'any!', 'not any!')` гарантирует один из четырёх вариантов. Python не проверяет исчерпываемость во время выполнения; для `Enum` и `Literal` её умеют проверять mypy и pyright — через `case _: typing.assert_never(x)` (3.11+).

### Где `match` был бы уместен: x2many-команды

Обработка команд в ORM написана цепочками `if command[0] == Command.CREATE: ... elif`: `_RelationalMulti.convert_to_cache` (`odoo/orm/fields_relational.py`, строки 615–637) и `Many2many.write_real` (строки 1480–1497). Вот как выглядел бы разбор `convert_to_cache` через `match` — короткий пример на сегодня:

```py
from odoo.fields import Command

def apply_commands(ids: set, value, new, browse):
    for command in value:
        match command:
            case dict() as vals:                         # голый словарь = CREATE
                ids.add(new(vals))
            case (Command.CREATE, ref, dict() as vals):
                ids.add(new(vals, ref=ref))
            case (Command.UPDATE, line_id, dict()):
                ids.add(browse(line_id))
            case (Command.DELETE | Command.UNLINK, line_id, *_):
                ids.discard(browse(line_id))
            case (Command.LINK, line_id, *_):            # и (4, id), и (4, id, 0)
                ids.add(browse(line_id))
            case (Command.CLEAR, *_):                    # и (5,), и (5, 0, 0)
                ids.clear()
            case (Command.SET, _, [*new_ids]):
                ids.clear()
                ids.update(browse(i) for i in new_ids)
            case int() as line_id:
                ids.add(browse(line_id))
            case _:
                raise ValueError(f"invalid x2many command: {command!r}")
```

Что мы получаем по сравнению с `if/elif`:

- **форма проверяется явно**: `(Command.UPDATE, 5)` без словаря больше не упадёт с `IndexError` глубоко внутри, а попадёт в `ValueError` с понятным сообщением;
- **старые и новые формы команд** (`(5,)` и `(5, 0, 0)`, `(4, id)` и `(4, id, 0)`) описываются одним паттерном со `*_`;
- **списки из JSON-RPC и кортежи из Python** обрабатываются одинаково — sequence-паттерн не различает `list` и `tuple`, но строку `"abc"` за команду не примет;
- `case (Command.SET, _, [*new_ids])` проверяет, что третий элемент — последовательность, и копирует её в список. `(6, 0, "12")` отвергается: строка — не sequence-паттерн (проверено на 3.12–3.14).

Но это **не эквивалентная** замена, и на код-ревью я бы потребовал это обсудить: оригинал молча пропускает неизвестные значения (в `write_real` — `continue` для не-кортежей), а новый код падает; `case dict()` — это `isinstance(x, dict)`, а не `Mapping`, — `frozendict` из `odoo/tools/misc.py` (подкласс `dict`) пройдёт, а `mappingproxy` — нет; полный разбор кортежа дороже (раздел 9). Переписывать ядро ради стиля не нужно, а в своих модулях — при парсинге входящих JSON-вебхуков, команд и доменов — `match` даёт и читаемость, и валидацию формы.

Ещё одно естественное место — разбор **старых списочных доменов**: элемент — либо оператор `'&'`/`'|'`/`'!'`, либо триплет. `case '&' | '|' | '!' as op:` и `case (str() as field, str() as op, value):` против `case _: raise ValueError`. В Odoo 19 для этого уже есть классы `Domain`, но в интеграциях с внешними системами такой разбор встречается постоянно.

## 11. Итоговая шпаргалка

| Вопрос | Ответ |
| --- | --- |
| Это switch? | Нет: линейная проверка `case` сверху вниз, без таблицы переходов |
| Литерал / синглтон | `==` / `is` (`case True` не совпадёт с `1`, а `case 1` совпадёт с `True`) |
| Sequence | бит `Py_TPFLAGS_SEQUENCE` → `MATCH_SEQUENCE`, `GET_LEN`, `UNPACK_SEQUENCE`/`UNPACK_EX`/индексы; `str`/`bytes`/`bytearray` — нет |
| Mapping | бит `Py_TPFLAGS_MAPPING` → `MATCH_MAPPING`, `GET_LEN >=`, `MATCH_KEYS` через `.get(key, dummy)`; лишние ключи игнорируются |
| Class | `MATCH_CLASS`: `isinstance` → `__match_args__` → `getattr`; нет атрибута = не совпало, другое исключение летит |
| `__match_args__` | dataclass: позиционные поля `__init__`; `kw_only` — не входят; встроенные — `_Py_TPFLAGS_MATCH_SELF` |
| Голое имя | capture, ловит всё; константа — только через точку (`Color.RED`) |
| OR | одинаковые имена во всех альтернативах |
| Связывание | отложено до конца паттерна; guard видит связанные имена; при неудаче — не полагаться |
| Odoo 19 | точечно (11 мест в ядре); `ir_cron` — таблица решений, `Form` — `Command` как value-паттерн |

## Практическое задание

Без Odoo, только stdlib. Напиши `parse_command(cmd)` для x2many-команд, который возвращает нормализованный кортеж `(Command, id | None, payload)` или бросает `ValueError` с понятным текстом.

1. Определи `class Command(enum.IntEnum)` с семью значениями, как в `odoo/orm/commands.py`. Поддержи все формы: голый `dict`, `int`, `(0, ref, vals)`, `(1, id, vals)`, `(2, id[, 0])`, `(3, id[, 0])`, `(4, id[, 0])`, `(5[, 0, 0])`, `(6, 0, ids)`; и `list`, и `tuple`.
2. Отвергай: строки (`"abc"` не должна стать командой), `(1, 5)` без словаря, `(6, 0, "12")`, `True` вместо id (подсказка: `bool` — подкласс `int`; какой паттерн и в каком месте это решает?).
3. Добавь `@dataclass(frozen=True) class Cmd` и второй `match` по `Cmd(...)` с позиционными подпаттернами. Выведи `Cmd.__match_args__`, затем сделай поле `payload` `kw_only` и объясни, что сломалось.
4. Напиши 10+ тестов на `unittest` (по одному на форму и на каждый отказ) и прогони их на 3.12 и 3.13 (или 3.14, если есть).
5. `dis.dis(parse_command)`: найди в выводе `MATCH_SEQUENCE`, `GET_LEN`, `MATCH_CLASS` и место, где для паттерна вида `[x, *_]` используется `BINARY_SUBSCR` (или `BINARY_OP [])` в 3.14). Посчитай, сколько раз вызывается `len()` для команды `(6, 0, [1])`, если её кейс последний.

Результат: код, вывод тестов и одна фраза: где в своих модулях стоит заменить `if/elif` на `match`, а где оставить как есть и почему.

## Вопросы для самопроверки

1. Что делает CPython на `case (0, _, vals):` и на `case {"type": t, **rest}:` — какие опкоды, в каком порядке и что с ними происходит при неудаче? Почему `str` не совпадает с `case [*_]`, хотя `isinstance("ab", collections.abc.Sequence)` истинно? Почему `defaultdict` не получает новый ключ при неудачном mapping-паттерне?
2. Объясни разницу между `case RED:`, `case Color.RED:` и `case True:`. Как работает `case Point(1, y=2)`: откуда берётся `__match_args__` у dataclass, что будет с `kw_only` полем, и какое исключение получится, если у класса нет `__match_args__` или свойство падает с `ValueError`? Почему `case int(n):` перед `case bool(b):` — баг?
3. Разбери `match (success, done, remaining)` в `ir_cron._run_job`: почему порядок кейсов — часть логики, что сломается, если `success` станет целым числом, и чего стоит построение кортежа? Стоит ли переписывать обработку x2many-команд в `fields_relational.py` на `match`? Назови выигрыш и как минимум два места, где поведение изменится.

## Источники

- [PEP 634 — Structural Pattern Matching: Specification](https://peps.python.org/pep-0634/)
- [PEP 635 — Structural Pattern Matching: Motivation and Rationale](https://peps.python.org/pep-0635/)
- [PEP 636 — Structural Pattern Matching: Tutorial](https://peps.python.org/pep-0636/)
- [PEP 617 — New PEG parser for CPython](https://peps.python.org/pep-0617/)
- [Справочник языка: The match statement](https://docs.python.org/3/reference/compound_stmts.html#the-match-statement)
- [dis — Disassembler for Python bytecode (MATCH\_CLASS, MATCH\_MAPPING, MATCH\_SEQUENCE, MATCH\_KEYS, GET\_LEN)](https://docs.python.org/3/library/dis.html)
- [dataclasses — match\_args и kw\_only](https://docs.python.org/3/library/dataclasses.html)
- [typing.assert\_never](https://docs.python.org/3/library/typing.html#typing.assert_never)
- [CPython 3.13.5: Python/ceval.c (\_PyEval\_MatchKeys, \_PyEval\_MatchClass)](https://github.com/python/cpython/blob/v3.13.5/Python/ceval.c)
- [CPython 3.13.5: Python/bytecodes.c (MATCH\_\*, GET\_LEN)](https://github.com/python/cpython/blob/v3.13.5/Python/bytecodes.c)
- [CPython 3.13.5: Python/compile.c (compiler\_pattern\_\*, pattern\_helper\_sequence\_subscr)](https://github.com/python/cpython/blob/v3.13.5/Python/compile.c)
- [CPython 3.14.0: Python/codegen.c](https://github.com/python/cpython/blob/v3.14.0/Python/codegen.c)
- [CPython 3.13.5: Modules/\_abc.c (](https://github.com/python/cpython/blob/v3.13.5/Modules/_abc.c)[**abc\_tpflags**](https://github.com/python/cpython/blob/v3.13.5/Modules/_abc.c)[, COLLECTION\_FLAGS)](https://github.com/python/cpython/blob/v3.13.5/Modules/_abc.c)
- [CPython 3.13.5: Objects/typeobject.c (set\_flags\_recursive, \_Py\_TPFLAGS\_MATCH\_SELF)](https://github.com/python/cpython/blob/v3.13.5/Objects/typeobject.c)
- [CPython 3.14.0: Lib/dataclasses.py (](https://github.com/python/cpython/blob/v3.14.0/Lib/dataclasses.py)[**match\_args**](https://github.com/python/cpython/blob/v3.14.0/Lib/dataclasses.py)[)](https://github.com/python/cpython/blob/v3.14.0/Lib/dataclasses.py)
- [odoo/addons/base/models/ir\_cron.py (ветка 19.0): \_run\_job](https://github.com/odoo/odoo/blob/19.0/odoo/addons/base/models/ir_cron.py)
- [odoo/tests/common.py (ветка 19.0): assertRecordValues](https://github.com/odoo/odoo/blob/19.0/odoo/tests/common.py)
- [odoo/tests/form.py (ветка 19.0): ](https://github.com/odoo/odoo/blob/19.0/odoo/tests/form.py)[*apply\_onchange*](https://github.com/odoo/odoo/blob/19.0/odoo/tests/form.py)
- [odoo/orm/domains.py (ветка 19.0)](https://github.com/odoo/odoo/blob/19.0/odoo/orm/domains.py)
- [odoo/orm/fields\_relational.py (ветка 19.0): convert\_to\_cache, Many2many.write\_real](https://github.com/odoo/odoo/blob/19.0/odoo/orm/fields_relational.py)
- [odoo/orm/commands.py (ветка 19.0): Command](https://github.com/odoo/odoo/blob/19.0/odoo/orm/commands.py)
