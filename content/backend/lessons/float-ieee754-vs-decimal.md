---
title: float и IEEE 754 против decimal.Decimal — почему 0.1 + 0.2 != 0.3 и деньги
slug: float-ieee754-vs-decimal
direction: backend
module: stdlib-senior
order: 410
level: advanced
kind: lesson
est_minutes: 25
summary: Как устроен float по IEEE 754, откуда берётся 0.1 + 0.2 != 0.3, чем отличается decimal.Decimal и как Odoo считает деньги через float_round и точность валюты.
outcomes:
- Что на самом деле лежит в float
- Три способа потерять точность (и один, который только кажется багом)
- 'decimal.Decimal: как устроен и где подводит'
- Как хранить и считать деньги
prerequisites: []
tags:
- python
- stdlib
- float
- decimal
- money
applies_to:
- python-3.13
- odoo-19
sources: []
status: published
updated: 2026-12-27
lang: ru
---

> **Модуль 1.6:** Стандартная библиотека для senior (урок 4 из 7)  
**Время чтения:** \~25 минут · **Среда замеров:** CPython 3.13.5, libmpdec 2.5.1, исходники Odoo 19.0 (коммит 88d9e5df)

---

## 1. Что на самом деле лежит в `float`

`float` в CPython — это C-тип `double` (IEEE 754 binary64): **1 бит знака, 11 бит порядка, 52 бита мантиссы** (плюс неявная единица, итого 53 значащих бита). Значение: `(-1)^s × 1.m × 2^(e-1023)`. Ключевое следствие: число хранится как **двоичная** дробь `p / 2^k`. Любая десятичная дробь, знаменатель которой содержит простой множитель 5 (`0.1 = 1/10`), в двоичной системе периодична и **не может быть представлена точно** — так же как 1/3 в десятичной.

```py
import sys
from decimal import Decimal
from fractions import Fraction

print(sys.float_info.mant_dig, sys.float_info.dig, sys.float_info.epsilon)
# 53 15 2.220446049250313e-16

print((0.1).hex())              # 0x1.999999999999ap-4
print((0.1).as_integer_ratio()) # (3602879701896397, 36028797018963968)  -> знаменатель 2**55
print(Decimal(0.1))             # 0.1000000000000000055511151231257827021181583404541015625
print(Fraction(0.1))            # 3602879701896397/36028797018963968
```

То, что вы пишете в коде как `0.1`, — это ближайшее к 0.1 число вида `p/2^k`. `Decimal(0.1)` показывает его **точное** значение, и это лучший способ «увидеть» ошибку представления. Отсюда классика:

```py
0.1 + 0.2             # 0.30000000000000004
0.1 + 0.2 == 0.3      # False
(0.1).hex(), (0.1 + 0.2).hex(), (0.3).hex()
# 0x1.999999999999ap-4  0x1.3333333333334p-2  0x1.3333333333333p-2  -> разница в 1 ulp
```

Две цифры, которые стоит помнить: относительная точность \~1.1e-16 (`epsilon / 2`), а **целые точно представимы только до 2\^53** (`float(2**53 + 1) == 2.0**53`). Поэтому `float` для id, счётчиков и больших денежных сумм в минимальных единицах — плохая идея.

## 2. Три способа потерять точность (и один, который только кажется багом)

**Накопление ошибки.** Каждая операция округляет результат к ближайшему представимому числу, и ошибки суммируются:

```py
s = 0.0
for _ in range(10):
    s += 0.1
print(s)                       # 0.9999999999999999
print(sum([0.1] * 10))         # 1.0  <- с Python 3.12 встроенный sum() использует компенсированное суммирование
import math
print(math.fsum([0.1] * 10))   # 1.0  (точная сумма с одним округлением в конце)
```

Нюанс, на котором часто ловят на собеседованиях: ручной цикл `+=` и `sum()` на 3.12+ дают **разные** результаты. `sum()` компенсирует ошибку для `float`, а `Decimal`/`Fraction`/`int` складывает как обычно. `math.fsum` точен, но медленнее.

**Поглощение (absorption).** Прибавляя маленькое к большому, теряем маленькое: `1e16 + 1 - 1e16 == 0.0`, а `1e16 - 1e16 + 1 == 1.0`. Поэтому сложение во float **не ассоциативно**, и порядок суммирования меняет результат — а значит, результат `SUM(float8)` в PostgreSQL может зависеть от порядка строк и параллельного плана.

**Усечение при приведении к int.** Самая вредная в деньгах ловушка:

```py
19.99 * 100        # 1998.9999999999998
int(19.99 * 100)   # 1998 -> потеряли копейку
round(19.99 * 100) # 1999
```

**«Баг» с round().** `round(2.675, 2)` даёт `2.67`, и это не ошибка `round`: в памяти лежит `2.67499999999999982236431605997495353221893310546875`, и `round` корректно округляет **именно это** значение. Ошибка была внесена в момент записи литерала. Плюс Python 3 округляет ничьи **к чётному** (banker's rounding): `round(0.5) == 0`, `round(1.5) == 2`, `round(2.5) == 2`. Для бухгалтерии почти всегда нужен `ROUND_HALF_UP`, а не это.

`float` при этом — прекрасный выбор для физики, статистики, ML и всего, где важна относительная погрешность и скорость. Проблема только там, где **абсолютная** точность до копейки обязана совпадать с тем, что посчитает бухгалтер.

## 3. decimal.Decimal: как устроен и где подводит

В CPython модуль `decimal` — это C-расширение `_decimal` поверх библиотеки **libmpdec** (на нашей машине 2.5.1), которая реализует *General Decimal Arithmetic Specification*. Число хранится как знак + целый коэффициент + десятичная экспонента, поэтому `Decimal("0.1")` точен. Поведение определяет **контекст** (по умолчанию он свой на каждый поток):

```py
from decimal import getcontext
getcontext()
# Context(prec=28, rounding=ROUND_HALF_EVEN, Emin=-999999, Emax=999999, capitals=1, clamp=0,
#         flags=[], traps=[InvalidOperation, DivisionByZero, Overflow])
```

Что важно знать:

1. **Конструировать из строки (или int), а не из float.** `Decimal("0.1")` — точный; `Decimal(0.1)` — те самые 55 цифр. Если включить ловушку `FloatOperation`, то `Decimal(0.1)` бросит исключение — это хороший защитный механизм для финансового кода (`getcontext().traps[FloatOperation] = True`).
2. **`prec` — это количество значащих цифр, а не знаков после запятой.** Точность 28 относится к результату операции, и `quantize` — это отдельный шаг для приведения к «копейкам»: `x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)`. Если результат не помещается в `prec` для `quantize`, получите `InvalidOperation`.
3. **Decimal не «точный» для деления.** `Decimal(1) / Decimal(3) * 3 == Decimal("0.9999999999999999999999999999")`. Он точен для сложения, вычитания и умножения (пока хватает `prec`) и десятичных дробей, но 1/3 в любой системе счисления периодична.
4. **Смешивать `Decimal` и `float` в арифметике нельзя:** `Decimal("0.1") + 0.1` → `TypeError`. При этом сравнения работают: `Decimal("0.5") == 0.5` — `True` (сравнивается точное значение), `Decimal("0.1") == 0.1` — `False`, а `hash(Decimal("0.5")) == hash(0.5)` — `True`, чтобы ключи словарей вели себя согласованно.
5. **Сериализация:** `json.dumps(Decimal("0.1"))` → `TypeError`; обратно читаем через `json.loads(s, parse_float=Decimal)`. Типичный источник багов в API.
6. **Округление по умолчанию — `ROUND_HALF_EVEN`.** Для чеков и налогов обычно нужен `ROUND_HALF_UP`: задавайте его явно (`localcontext()` или параметр `quantize`).

Цена: измерения на CPython 3.13.5 (одна машина, `timeit`, порядок величины важнее цифр).

| Операция | float | Decimal |
| --- | --- | --- |
| умножение `x * y` | \~33 нс | \~63 нс |
| `sum` по списку из 1000 элементов | \~6.7 мкс | \~49 мкс |
| создание `Decimal("1.10")` | — | \~119 нс |
| `quantize(Decimal("0.01"))` | — | \~235 нс |
| `sys.getsizeof` одного значения | 24 байта | 120 байт |

Итого: на C-реализации `Decimal` дороже `float` в 2–7 раз на арифметике и заметно дороже по памяти. В старой микрозамерке в комментарии `__main__`-блока `odoo/tools/float_utils.py` (Python 2.6, чисто «с decimal» против «без») разрыв составлял порядка 15 раз — C-реализация `decimal` его сильно сократила, но не убрала.

## 4. Как хранить и считать деньги

Три рабочие схемы:

1. **Целое число минимальных единиц** (копейки, центы): `int`, никаких проблем с представлением, быстрое, удобно в БД и API (Stripe хранит суммы так). Минус: нужно знать «экспоненту» валюты (JPY — 0 знаков, KWD — 3), а проценты/курсы всё равно требуют правил округления.
2. **`Decimal` с явной политикой округления** — читаемо, безопасно с точки зрения представления, но надо следить за контекстом и `float`-«утечками».
3. **`float` + дисциплина округления и сравнения** — так живёт Odoo (см. ниже). Работает, если **всегда** округлять в одном месте и сравнивать через допуск, но это дисциплина людей, а не гарантия типа.

Главный вопрос в любой схеме не «какой тип», а **«где и как мы округляем»**. Сумма округлённых слагаемых не равна округлённой сумме: `3 × Decimal("0.125")` — построчное округление до копеек даёт 0.39, а округление итога — 0.38. Налоги и скидки — это именно про такую политику (по строкам или по итогу), и расхождение в одну копейку между вашей системой и бухгалтерией/налоговой — это баг уровня инцидента.

Ещё одна классическая задача — **разделить сумму без потери копеек**:

```py
from decimal import Decimal, ROUND_DOWN

def allocate(total: Decimal, weights: list[int], places: str = "0.01") -> list[Decimal]:
    q = Decimal(places)
    total = total.quantize(q)
    s = sum(weights)
    parts = [(total * w / s).quantize(q, rounding=ROUND_DOWN) for w in weights]
    rest = int((total - sum(parts)) / q)        # сколько копеек не раздали
    for i in range(rest):
        parts[i % len(parts)] += q              # раздаём остаток по одной копейке
    assert sum(parts) == total
    return parts

allocate(Decimal("100.00"), [1, 1, 1])   # [33.34, 33.33, 33.33]  (сумма ровно 100.00)
# наивно: [round(100/3, 2)] * 3 -> сумма 99.99
```

**PostgreSQL.** Тип `numeric(p, s)` хранит десятичные цифры точно (до 131072 цифр до запятой и 16383 после, по документации PostgreSQL), арифметика над ним программная и медленнее. `double precision` (`float8`) — это тот же IEEE 754, что и в Python, аппаратная арифметика, быстрее, с теми же эффектами. Драйвер `psycopg2` по умолчанию возвращает `numeric` как `decimal.Decimal`, а `float8` как `float`.

## 5. Мост в Odoo 19: float с дисциплиной

В ядре Odoo 19 нет работы с `decimal.Decimal` в ORM-полях: деньги — это `float`, а точность обеспечивается **округлением на границах** и **сравнением через допуск**. Реальные места (ветка 19.0, коммит 88d9e5df):

- `odoo/sql_db.py:51–58`: `undecimalize` и `DECIMAL_TO_FLOAT_TYPE = psycopg2.extensions.new_type((1700,), 'float', undecimalize)` — тип PostgreSQL `numeric` (OID 1700) **глобально** регистрируется как `float`. Поэтому даже колонка `numeric(16,2)` приходит в Python как `float`, а не `Decimal`.
- `odoo/orm/fields_numeric.py`: `Float` с `digits` создаёт колонку `numeric`, без `digits` — `float8` («FLOAT8 type is still the default when there is no precision because it is faster for most operations (sums, etc.)» — комментарий в коде). `Float.convert_to_cache` вызывает `float_round(value, precision_digits=...)`, чтобы кэш не хранил «неокруглённое» значение; `convert_to_column` пишет в БД строку из `float_repr`.
- `Monetary` (`fields_numeric.py`): колонка `numeric`; `convert_to_column_insert` возвращает `float_repr(currency.round(value), currency.decimal_places)`; в кэше лежит `float`, округлённый `currency.round()`.
- `odoo/addons/base/models/res_currency.py`: `rounding = 0.01` (`Float(digits=(12, 6))`), `decimal_places = ceil(log10(1 / rounding))`, `round()` = `tools.float_round(amount, precision_rounding=self.rounding)`, плюс `compare_amounts` и `is_zero`.
- `odoo/tools/float_utils.py`: `float_round` делает **normalize → round → denormalize**, умножая на обратное к `rounding` (через `float_invert`, чтобы уменьшить ошибку), и прибавляет к значению `epsilon = 2**(log2(|x|) - 50)` в сторону знака, чтобы «слегка недотянувшая» до ничьей величина вроде 2.675 всё же округлилась как положено. Режим по умолчанию — `HALF-UP`.

```py
from odoo.tools.float_utils import float_round, float_compare, float_is_zero, float_repr

float_round(2.675, precision_digits=2)    # 2.68   (round(2.675, 2) -> 2.67)
float_round(1.005, precision_digits=2)    # 1.01   (round(1.005, 2) -> 1.0)
float_round(2.5, precision_digits=0)      # 3.0    (round(2.5) -> 2)
float_compare(0.1 + 0.2, 0.3, precision_digits=2)  # 0  (равны с точностью до копейки)
float_is_zero(1e-9, precision_digits=2)   # True
float_repr(0.1 + 0.2, 2)                  # '0.30'
```

(значения получены прогоном `float_utils.py` из исходников 19.0 на этой же машине). Правило, которому учит Odoo: **никогда не сравнивать деньги через `==` и `if amount:`**, а использовать `float_compare`/`float_is_zero`/`currency.compare_amounts`; и округлять через `currency.round`/`float_round`, а не через `round`. Цена такого дизайна — зависимость от дисциплины разработчиков: один `if total == 0` или `sum(l.price_total for l in lines)` без округления — и копейка «уплыла». Цена `Decimal` в ORM была бы производительностью на горячих путях (сводные суммы, `read_group`) и обратной совместимостью с миллионами строк кода.

## 6. Практическая задача

Напиши модуль `money.py` (без внешних зависимостей, Python 3.13) и тесты к нему:

1. Класс `Money` (frozen dataclass) с полями `amount: Decimal` и `currency: str`, конструктор-фабрика `Money.of("19.99", "USD")`, который **отвергает `float`** (бросает `TypeError`), приводит значение через `quantize` к `places` валюты (словарь `{"USD": 2, "JPY": 0, "KWD": 3}`) с `ROUND_HALF_UP`.
2. Операции `+`, `-` (только одинаковая валюта, иначе `ValueError`), `*` на `Decimal`/`int` с повторным округлением и метод `allocate(weights)`, который делит без потери минимальных единиц (как в примере выше).
3. Тесты: `Money.of("100", "USD").allocate([1, 1, 1])` суммируется ровно в 100.00; `Money.of("0.125", "USD")` округляется в 0.13; строки счёта 3 × 0.125 — сравни «округлять по строкам» и «округлять итог» (0.39 против 0.38) и добавь параметр политики; `Money.of(0.1, "USD")` → `TypeError`.
4. Сверка с Odoo: для 20 000 случайных значений в диапазоне 0–1000 с 3 знаками (`random.Random(42)`) сравни `float_round(x, precision_digits=2)` из `odoo/tools/float_utils.py` с `Decimal(str(x)).quantize(Decimal("0.01"), ROUND_HALF_UP)` — найди расхождения (если они есть) и объясни, откуда они берутся (подсказка: сравнивай именно `repr(x)`-строку, а не точное значение `Decimal(x)`).
5. Замерь `timeit` для суммирования 100 000 значений: `sum` по `float`, `math.fsum`, `sum` по `Decimal`, `sum` по `int` копеек — и запиши таблицу.

## 7. Вопросы как на собеседовании

1. Объясни, как устроено значение `float` в CPython и почему `0.1 + 0.2 != 0.3`. Чем отличаются `Decimal(0.1)` и `Decimal("0.1")`, и почему `round(2.675, 2) == 2.67`, а `sum([0.1] * 10) == 1.0` на 3.12+, хотя цикл с `+=` даёт `0.9999999999999999`?
2. В Odoo 19 суммы хранятся и считаются как `float`, а колонка `Monetary` в PostgreSQL — `numeric`. Как данные проходят путь БД → Python → кэш → БД, где именно происходит округление (`sql_db.py`, `Monetary.convert_to_cache`, `currency.round`) и зачем в `float_round` добавляется `epsilon`? Почему `float_compare` лучше `==`?
3. Тебе нужно разделить сумму счёта 100.00 между тремя получателями и посчитать НДС по строкам, чтобы копейки сошлись с бухгалтерией. Опиши алгоритм, выбери между `int` в копейках, `Decimal` и `float` для нового сервиса вне Odoo, и назови 2–3 подводных камня каждого варианта (включая сериализацию в JSON и хранение в PostgreSQL).

---

### Источники

- Документация Python: [Floating-Point Arithmetic: Issues and Limitations](https://docs.python.org/3/tutorial/floatingpoint.html) и модуль [`decimal`](https://docs.python.org/3/library/decimal.html).
- David Goldberg, [What Every Computer Scientist Should Know About Floating-Point Arithmetic](https://docs.oracle.com/cd/E19957-01/806-3568/ncg_goldberg.html) (ACM Computing Surveys, 1991).
- IEEE 754-2019, *Standard for Floating-Point Arithmetic*; Mike Cowlishaw, [General Decimal Arithmetic Specification](https://speleotrove.com/decimal/decarith.html).
- PostgreSQL: [Numeric Types](https://www.postgresql.org/docs/current/datatype-numeric.html).
- Исходный код Odoo 19.0: `odoo/tools/float_utils.py`, `odoo/orm/fields_numeric.py`, `odoo/sql_db.py`, `odoo/addons/base/models/res_currency.py`.
