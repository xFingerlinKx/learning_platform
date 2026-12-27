---
title: Даты и часовые пояса — naive и aware, zoneinfo, fold и gap, UTC в Odoo
slug: datetime-timezones-zoneinfo
direction: backend
module: stdlib-senior
order: 420
level: advanced
kind: lesson
est_minutes: 25
summary: naive и aware datetime, zoneinfo, переходы на летнее время (fold и gap), хранение в UTC и часовой пояс пользователя в Odoo.
outcomes:
- Что на самом деле лежит в datetime
- 'zoneinfo: как зона превращается в смещение'
- 'Арифметика: два мира'
- 'PostgreSQL: timestamp против timestamptz'
prerequisites: []
tags:
- python
- stdlib
- datetime
- zoneinfo
- timezones
applies_to:
- python-3.13
- odoo-19
sources: []
status: published
updated: 2026-12-27
lang: ru
---

> **Модуль 1.6:** Стандартная библиотека для senior (урок 5 из 7)  
**Время чтения:** \~25 минут · **Среда замеров:** CPython 3.13.5, tzdata 2026f, исходники Odoo 19.0 (коммит 88d9e5df)

---

## 1. Что на самом деле лежит в datetime

`datetime.datetime` в CPython — C-структура: 10 байт «данных» (год — 2 байта, месяц, день, час, минута, секунда — по байту, микросекунды — 3 байта) плюс флаг `fold` и необязательный указатель на `tzinfo`. Ни зоны, ни «смещения» внутри нет: **aware-объект — это те же настенные цифры плюс ссылка на объект, который умеет сказать `utcoffset()` для этих цифр**. Отсюда главная мысль урока: смещение вычисляется *из* настенного времени, а не хранится рядом с ним.

```py
import datetime as dt
from zoneinfo import ZoneInfo

naive = dt.datetime(2026, 1, 1)
aware = dt.datetime(2026, 1, 1, tzinfo=dt.UTC)
print(naive.utcoffset(), aware.utcoffset())   # None 0:00:00

# naive и aware — разные «миры»:
naive == aware        # False  — молча, без ошибки!
naive < aware         # TypeError: can't compare offset-naive and offset-aware datetimes
```

Асимметрия `==` (молча `False`) против `<` (`TypeError`) — источник тихих багов: фильтр «события, которые уже наступили» упадёт сразу, а проверка «такое событие уже есть» просто никогда не сработает.

Вторая ловушка — **naive не значит «UTC»**. Метод `astimezone()` у naive-объекта считает, что это *локальное время процесса*, и берёт зону из `TZ`:

```py
import os, time
os.environ["TZ"] = "Europe/Minsk";       time.tzset()
n = dt.datetime(2026, 6, 1, 12)
n.astimezone(dt.UTC)       # 2026-06-01 09:00:00+00:00
n.timestamp()              # 1780304400.0

os.environ["TZ"] = "America/New_York";   time.tzset()
n.timestamp()              # 1780329600.0   — тот же объект, другой момент времени
```

Один и тот же naive-объект в двух процессах с разной `TZ` — это два разных момента (разница 7 часов). Поэтому `utcnow()` и `utcfromtimestamp()` объявлены deprecated с 3.12 (проверено: `DeprecationWarning`): они возвращают **naive**, который выглядит как UTC, но следующий же `.timestamp()` или `.astimezone()` интерпретирует его как локальный. Замена: `dt.datetime.now(dt.UTC)` и `dt.datetime.fromtimestamp(ts, dt.UTC)`.

**Правило «сэндвича»:** на входе (API, форма, файл) превращаем строку в aware, внутри держим UTC, на выходе (UI, письмо, отчёт) делаем `astimezone(tz_пользователя)`. С 3.11 `fromisoformat` понимает суффикс `Z` и смещения вида `+0300`:

```py
dt.datetime.fromisoformat("2026-12-22T05:18:22.225Z")
# 2026-12-22 05:18:22.225000+00:00
dt.datetime.fromisoformat("2026-12-22T05:18:22.225Z").timestamp()   # 1797916702.225
dt.datetime(2026, 12, 22, 5, 18, 22, 225000, tzinfo=dt.UTC).isoformat(timespec="milliseconds")
# '2026-12-22T05:18:22.225+00:00'
```

## 2. zoneinfo: как зона превращается в смещение

`zoneinfo` (PEP 615, Python 3.9+) читает бинарные файлы базы IANA tz (TZif). Источник — системный каталог (`zoneinfo.TZPATH`: `/usr/share/zoneinfo` и др.), а если его нет (Windows, минимальный образ) — пакет `tzdata` из PyPI. В нашей среде это `tzdata 2026f`. Важное следствие: **правила зон меняются по решению правительств**, и обновление `tzdata` меняет поведение уже написанного кода. Минск — живой пример (замер): в январе 2010 смещение `+2:00`, в 2012 и 2026 — `+3:00`, а перевод часов отменён.

```py
ny = ZoneInfo("America/New_York")
mi = ZoneInfo("Europe/Minsk")

ZoneInfo("Europe/Minsk") is mi             # True  — объекты кэшируются по ключу
ZoneInfo.no_cache("Europe/Minsk") is mi    # False — отдельный экземпляр
dt.datetime(2026, 7, 1, tzinfo=ny).tzname()  # 'EDT'
```

Кэш важен: замер `ZoneInfo("Europe/Minsk")` — около 0,04 мкс на вызов (возврат из кэша), а `astimezone(mi)` — около 0,3 мкс. Конвертация дешёвая; дорогая она только в виде парсинга строк. Ключ — **IANA-идентификатор** (`Europe/Minsk`), а не смещение (`+03:00`) и не аббревиатура (`MSK`, `EST` неоднозначны).

### Gap и fold — как Python моделирует перевод часов

При переводе вперёд часть настенного времени *не существует* (gap), при переводе назад — часть *встречается дважды* (fold). `datetime` с 3.6 (PEP 495) имеет атрибут `fold` ∈ \{0, 1\}: какой из двух вариантов имеется в виду.

```py
# Нью-Йорк, 2026-11-01: часы переводят с 02:00 EDT на 01:00 EST — 01:30 бывает дважды
x0 = dt.datetime(2026, 11, 1, 1, 30, tzinfo=ny)           # fold=0 → первый раз
x1 = x0.replace(fold=1)                                    # второй раз
x0.utcoffset(), x1.utcoffset()      # (-4:00, -5:00)
x0.astimezone(dt.UTC), x1.astimezone(dt.UTC)
# 05:30Z и 06:30Z — между ними ровно час
x0 == x1                            # True!   hash(x0) == hash(x1)  → True

# 2026-03-08, 02:30 в Нью-Йорке не существует (02:00 → 03:00)
g = dt.datetime(2026, 3, 8, 2, 30, tzinfo=ny)
g.astimezone(dt.UTC)                # 07:30Z  — Python «сдвигает» по смещению до перехода (-5)
```

Две неочевидные вещи, которые я проверил запуском. Во-первых, **`x0 == x1` даёт `True`**, хотя это разные моменты: сравнение внутри одной зоны (один и тот же `tzinfo`) идёт по настенным цифрам и игнорирует `fold` — и хэш у них одинаковый. Во-вторых, для времени из gap `utcoffset()` тоже зависит от `fold`, так что тест «неоднозначно ли время» вида `utcoffset(fold=0) != utcoffset(fold=1)` вернёт `True` и для gap. Правильная проверка: сначала «существует ли» (round-trip через UTC возвращает те же цифры), потом «неоднозначно ли».

```py
UTC = dt.UTC

def exists(naive, tz):
    a = naive.replace(tzinfo=tz)
    return a.astimezone(UTC).astimezone(tz).replace(tzinfo=None) == naive

def is_ambiguous(naive, tz):
    return (naive.replace(tzinfo=tz, fold=0).utcoffset()
            != naive.replace(tzinfo=tz, fold=1).utcoffset())

for s in ("2026-03-08T02:30", "2026-03-08T03:30", "2026-11-01T01:30", "2026-11-01T02:30"):
    n = dt.datetime.fromisoformat(s)
    print(s, "exists" if exists(n, ny) else "GAP", "ambiguous" if is_ambiguous(n, ny) else "-")
# 2026-03-08T02:30 GAP ambiguous     <- ловушка: gap тоже «ambiguous»
# 2026-03-08T03:30 exists -
# 2026-11-01T01:30 exists ambiguous
# 2026-11-01T02:30 exists -
```

## 3. Арифметика: два мира

Это самая частая ошибка senior-уровня. Если у обоих операндов **один и тот же** `tzinfo`, сложение и вычитание идут по настенным часам, а смещение игнорируется. Если разные — Python приводит оба к UTC.

```py
a = dt.datetime(2026, 3, 7, 12, tzinfo=ny)          # суббота, 12:00 EST
b = a + dt.timedelta(days=1)                         # воскресенье, 12:00 EDT — «то же время завтра»
b - a                                                # 1 day, 0:00:00         (настенные часы)
b.astimezone(UTC) - a.astimezone(UTC)                # 23:00:00               (реальное время)

(a + dt.timedelta(days=1)).isoformat()                          # 2026-03-08T12:00:00-04:00
(a.astimezone(UTC) + dt.timedelta(hours=24)).astimezone(ny)     # 2026-03-08T13:00:00-04:00
```

Выбор не «правильный/неправильный», а зависит от смысла. «Срок оплаты через 24 часа» — это *реальные секунды*: считаем в UTC. «Созвон каждый понедельник в 10:00» — это *настенное время*: считаем в локальных цифрах и заново привязываем зону (иначе после перевода часов встреча уедет на час). И третья категория: **дата без времени** (день рождения, срок поставки в днях) — это `date`, зона тут вообще не нужна.

Что хранить в базе — прямое следствие:

- **Прошедшее событие** (платёж, запись в журнал): момент в UTC.
- **Будущее событие в человеческом времени** (встреча 10:00 в Минске): локальное время + ключ зоны. Смещение или UTC сохранять нельзя: если правила зоны изменятся до события, сохранённый UTC укажет не туда.
- **Смещение вместо зоны** (`+03:00`) — почти всегда ошибка: потерян DST и история.

Диапазоны: `datetime.min.replace(tzinfo=UTC).astimezone(mi)` падает с `OverflowError`, потому что результат не помещается в 0001–9999. Ещё мелочи: `strptime` с `%z` возвращает aware-объект; `dt.UTC` (3.11+) — это `timezone.utc`.

## 4. PostgreSQL: timestamp против timestamptz

Название обманывает. `timestamptz` (`timestamp with time zone`) **не хранит зону**: значение приводится к UTC при записи и хранится как 8-байтовое число (микросекунды); при выводе оно преобразуется в `TimeZone` *сессии*. `timestamp` (`without time zone`) — просто настенные цифры без интерпретации: при вставке строки со смещением смещение отбрасывается.

```sql
SET TimeZone = 'Europe/Minsk';
SELECT now();                                              -- 2026-12-22 08:18:00+03
SELECT '2026-12-22 05:18'::timestamp  AT TIME ZONE 'UTC';  -- timestamptz: считает цифры UTC
SELECT now() AT TIME ZONE 'Europe/Minsk';                  -- timestamp без зоны: «настенные» цифры Минска

-- наивное UTC-значение колонки показать в локальном времени (так делает Odoo):
SELECT timezone('Europe/Minsk', timezone('UTC', create_date)) FROM res_partner LIMIT 1;
```

Драйвер `psycopg2` соответствует типам: `timestamptz` → aware `datetime`, `timestamp` → naive `datetime`. Если колонка `timestamp` и в неё вставляют aware-значение, PostgreSQL молча отбросит смещение — это ещё один путь к «поплывшему» времени.

## 5. Мост в Odoo 19: naive UTC и [env.tz](http://env.tz)

Я прочитал исходники Odoo 19.0 (`odoo/orm/fields_temporal.py`, `odoo/orm/environments.py`, `odoo/orm/domains.py`). Картина целиком:

- **Хранение:** `Datetime` — колонка `timestamp` (`_column_type = ('timestamp', 'timestamp')`), в Python это **naive datetime, подразумеваемый UTC**. `Date` — колонка `date`, без зоны вообще. `Datetime.to_datetime` **бросает** `ValueError("Datetime field expects a naive datetime")`, если ему подсунули aware-объект. Это защита целостности: «внутри ORM — только naive UTC».
- **Текущее время:** `Datetime.now()` — это `datetime.now().replace(microsecond=0)`, то есть **naive по `TZ` процесса**, а `Date.today()` — `date.today()`. Я поискал в `odoo/` вызовы `tzset` и `environ['TZ']` — их нет. Значит корректность держится на том, что процесс сервера живёт в UTC (так в типовых Docker-образах). Запустите Odoo с `TZ=Europe/Minsk` — и `create_date`/`Datetime.now()` разойдутся с `NOW()` из PostgreSQL. Это вывод из кода, а не цитата из документации: проверьте на своём стенде.
- **Зона пользователя** живёт не в данных, а в окружении: `env.tz` берёт `context['tz']` или `user.tz` и возвращает `pytz.timezone(...)`; при невалидной зоне молча (на уровне debug-лога) отдаёт `pytz.utc`.
- **Конвертация для показа:** `Datetime.context_timestamp(record, ts)` → `pytz.utc.localize(ts, is_dst=False).astimezone(env.tz)`. А `Date.context_today(record)` — «какая сейчас дата у пользователя» (не у сервера!): вечером в Минске 22.12 на сервере в UTC ещё тоже 22.12, но в Токио или Сан-Франциско разница в дату возможна.
- **Группировка:** `read_group` по дню/месяцу строит SQL `timezone(%s, timezone('UTC', col))` с зоной из контекста — поэтому «продажи за день» зависят от `tz` пользователя, а на невалидную зону пишется warning `Grouping in unknown / legacy timezone`.
- **Домены:** aware-значение в домене превращается в naive UTC с `warnings.warn("Use naive datetimes in domains")`; дата из datetime переводится в `env.tz` перед сравнением с `Date`.
- **`pytz` вместо `zoneinfo`.** Odoo 19 по-прежнему использует `pytz` (`import pytz` в `fields_temporal.py`, `environments.py`, `res_partner.py`). Отсюда `localize(..., is_dst=False)`: в `pytz` нельзя передать `tzinfo=` в конструктор (получите историческое LMT-смещение), нужны `tz.localize()` и `tz.normalize()` после арифметики; `is_dst=None` бросает `AmbiguousTimeError`/`NonExistentTimeError`. В новом коде вне Odoo используйте `zoneinfo`.
- В исходниках ещё осталось несколько `datetime.utcnow()` (например, `odoo/tools/translate.py`, `ir_mail_server.py`) — это именно те deprecated-вызовы, о которых шла речь выше.

Практический вывод для тебя, как для 7-летнего Odoo-разработчика: у Odoo все «магические» часы — это договорённость «в БД UTC, показываем в `env.tz`». Баги появляются там, где её нарушают: `datetime.now()` вместо `fields.Datetime.now()`, сравнение `create_date` с локальным временем пользователя, `Date` против `Datetime` без `context_today`, парсинг строки из внешнего API без указания зоны.

## 6. Практическая задача

Напиши модуль `schedule.py` (стандартная библиотека, Python 3.13) и pytest-тесты к нему:

1. Функции `exists(naive, tz)` и `is_ambiguous(naive, tz)` как в разделе 2 и `resolve(naive, tz, *, gap="later", fold=0)`, которая превращает локальное время в aware: для gap либо сдвигает вперёд на размер дыры (`"later"`), либо бросает `ValueError` (`"raise"`); для fold выбирает `fold`-значение или бросает ошибку (`"raise"`).
2. Функцию `weekly(first_local: datetime, tz: ZoneInfo, count: int)`, которая генерирует aware-даты еженедельной встречи **в одно и то же настенное время**. Тесты для `America/New_York` (первая встреча 2026-02-22 02:30, переход 2026-03-08 и 2026-11-01) и `Europe/Minsk` (смещение не меняется). В тестах проверь UTC-время каждой встречи.
3. Сравни три способа «через неделю»: `+ timedelta(weeks=1)` на aware с `ZoneInfo`, то же через UTC (`hours=168`), и пересоздание из настенных цифр. Покажи таблицу на 5 переходах.
4. Mini-сервис «Datetime как в Odoo»: функции `to_db(aware) -> naive_utc` и `from_db(naive_utc, tz) -> aware`, которые ломаются (ValueError), если получен aware там, где нужен naive, и наоборот. Покажи тест «TZ процесса не влияет на результат» (меняй `os.environ["TZ"]` + `time.tzset()` в subprocess).
5. Прогон по PostgreSQL: создай таблицу с колонками `timestamp` и `timestamptz`, вставь `'2026-06-01 12:00:00+03'` в обе при `SET TimeZone='America/New_York'` и сравни, что вернёт `SELECT` и что увидит psycopg2 (aware/naive).

## 7. Вопросы как на собеседовании

1. Чем отличаются naive и aware `datetime`? Что даёт `naive == aware`, `naive < aware` и `naive.astimezone(UTC)` и почему `datetime.utcnow()` объявлен deprecated? Как должен выглядеть «сэндвич» из UTC внутри и локальной зоны на краях?
2. Объясни gap и fold на примере Нью-Йорка: что делает `fold`, почему `x0 == x0.replace(fold=1)` — `True`, и чем отличается `a + timedelta(days=1)` от `(a.astimezone(UTC) + timedelta(hours=24))` в день перевода часов. Какой из способов выбрать для «каждую неделю в 10:00» и для «через 24 часа»?
3. Как Odoo 19 хранит, считает и показывает `Datetime` и `Date`: тип колонки, что лежит в кэше ORM, откуда берётся `env.tz`, зачем нужны `context_timestamp` и `context_today`, где в `read_group` применяется зона и от чего зависит корректность `Datetime.now()`? Как бы ты сохранял «встреча 10:00 в Минске в следующем году» в новом сервисе на PostgreSQL?

---

### Источники

- Документация Python: [модуль ](https://docs.python.org/3/library/datetime.html)[`datetime`](https://docs.python.org/3/library/datetime.html) и [модуль ](https://docs.python.org/3/library/zoneinfo.html)[`zoneinfo`](https://docs.python.org/3/library/zoneinfo.html).
- [PEP 495 — Local Time Disambiguation](https://peps.python.org/pep-0495/) (`fold`) и [PEP 615 — Support for the IANA Time Zone Database](https://peps.python.org/pep-0615/).
- PostgreSQL: [Date/Time Types](https://www.postgresql.org/docs/current/datatype-datetime.html) и [AT TIME ZONE](https://www.postgresql.org/docs/current/functions-datetime.html#FUNCTIONS-DATETIME-ZONECONVERT).
- Документация [pytz](https://pythonhosted.org/pytz/) (`localize`, `normalize`, `is_dst`).
- Исходный код Odoo 19.0: `odoo/orm/fields_temporal.py`, `odoo/orm/environments.py`, `odoo/orm/domains.py`, `odoo/addons/base/models/res_partner.py`.
