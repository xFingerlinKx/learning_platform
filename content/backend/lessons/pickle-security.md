---
title: Почему pickle небезопасен и чем его заменить
slug: pickle-security
direction: backend
module: stdlib-senior
order: 440
level: advanced
kind: lesson
est_minutes: 25
summary: Почему pickle — это виртуальная машина и его нельзя десериализовать из недоверенных источников, протоколы pickle и безопасные альтернативы.
outcomes:
- 'Главная мысль: pickle — не формат данных, а виртуальная машина'
- 'Как устроен RCE через __reduce__: разбор байткода в CPython 3.13.5'
- Протоколы 0–5, модуль _pickle и реальные замеры
- Четыре проблемы pickle помимо RCE
prerequisites: []
tags:
- python
- stdlib
- pickle
- security
- serialization
applies_to:
- python-3.13
- odoo-19
sources:
- title: https://docs.python.org/3/library/pickle.html
  url: https://docs.python.org/3/library/pickle.html
- title: https://peps.python.org/pep-3154/
  url: https://peps.python.org/pep-3154/
- title: https://peps.python.org/pep-0574/
  url: https://peps.python.org/pep-0574/
- title: https://cheatsheetseries.owasp.org/cheatsheets/Deserialization_Cheat_Sheet.html
  url: https://cheatsheetseries.owasp.org/cheatsheets/Deserialization_Cheat_Sheet.html
status: published
updated: 2026-12-27
lang: ru
---

> **Модуль 1.6:** Стандартная библиотека для senior (урок 7 из 7 — завершающий урок модуля 1.6 и всей Фазы 1)  
**Время чтения:** 20–30 минут · **Среда:** CPython 3.13.5

---

## 1. Главная мысль: `pickle` — не формат данных, а виртуальная машина

В документации Python в самом верху страницы модуля `pickle` висит красное предупреждение: **«The pickle module is not secure. Only unpickle data you trust.»** Многие воспринимают это как формальность — вроде «ну, валидацию добавим и всё». На деле проблема архитектурная.

Когда вы вызываете `json.loads(raw)`, парсер читает **декларативные данные**: числа, строки, списки, словари. Никакой код из JSON не запускается.

Когда вы вызываете `pickle.loads(raw)`, CPython запускает **стековую виртуальную машину** (Pickle VM). У неё есть:

- **стек значений** (`stack`);
- **таблица `memo`** (словарь/массив для повторных ссылок на уже созданные объекты — именно так `pickle` умеет сериализовать циклические графы);
- **маркеры (`MARK`)** на стеке для списков/кортежей/словарей переменной длины;
- **набор опкодов** (в `Lib/pickletools.py` их более 60), среди которых есть опкоды для **импорта произвольного модуля** (`GLOBAL`, `STACK_GLOBAL`) и **вызова произвольной функции** (`REDUCE`, `NEWOBJ`, `NEWOBJ_EX`, `BUILD`).

По уровню риска `pickle.loads(untrusted_bytes)` **эквивалентен `exec(untrusted_code)`**.

---

## 2. Как устроен RCE через `__reduce__`: разбор байткода в CPython 3.13.5

Чтобы произвольный пользовательский класс умел сохраняться и восстанавливаться, в протоколе `pickle` есть метод `__reduce__()` (и `__reduce_ex__(protocol)`). Он возвращает кортеж:

```py
(callable, args[, state[, listitems[, dictitems[, state_setter]]]])
```

Смысл для честного кода: «чтобы меня восстановить, вызови `callable(*args)`, а затем примени состояние `state`».  
Смысл для атакующего: «в `callable` можно подставить **любую** импортируемую функцию, например `os.system`, `subprocess.Popen` или `builtins.eval`».

Посмотрим на минимальный безобидный пример (вызовем `os.getpid()`), собранный и дизассемблированный на **CPython 3.13.5**:

```py
import os
import pickle
import pickletools

class DemoPayload:
    def __reduce__(self):
        # В реальной атаке здесь будет os.system / subprocess / builtins.exec
        return (os.getpid, ())

payload = pickle.dumps(DemoPayload(), protocol=4)
print("Размер:", len(payload), "байт")
pickletools.dis(payload)
```

Вот точный вывод `pickletools.dis(payload)` (всего **34 байта**):

```txt
    0:  PROTO      4
    2:  FRAME      23
   11:  SHORT_BINUNICODE 'posix'
   18:  MEMOIZE    (as 0)
   19:  SHORT_BINUNICODE 'getpid'
   27:  MEMOIZE    (as 1)
   28:  STACK_GLOBAL
   29:  MEMOIZE    (as 2)
   30: )    EMPTY_TUPLE
   31: R    REDUCE
   32:  MEMOIZE    (as 3)
   33: .    STOP
```

Проследите шаг за шагом, что делает Pickle VM на этих 34 байтах:

1. `SHORT_BINUNICODE 'posix'` и `SHORT_BINUNICODE 'getpid'` кладут две строки на стек.
2. `STACK_GLOBAL` снимает их со стека и вызывает `Unpickler.find_class('posix', 'getpid')` — внутри делается `__import__('posix')` и `getattr(module, 'getpid')`. Ссылка на функцию оказывается на стеке.
3. `EMPTY_TUPLE` кладёт на стек пустой кортеж аргументов `()`.
4. `REDUCE` снимает со стека `args` и `func` и **немедленно выполняет `func(*args)`**!
5. `STOP` возвращает вершину стека вызывающему коду.

> **Критическая деталь:** вызов `func(*args)` происходит **внутри `pickle.loads()`** — до возврата управления и до любых ваших проверок вроде `if not isinstance(obj, dict): raise ValueError(...)`. Если атакующий положил внутрь `os.system("...")`, команда уже выполнилась, даже если `loads()` в итоге выбросит исключение или вернёт `int` вместо `dict`.

### Где `pickle` прячется неявно

Недостаточно просто не писать `import pickle` — уязвимость наследуют все обёртки вокруг него:

- **`shelve`** (стандартная библиотека) — поверх `dbm` сериализует значения через `pickle`.
- **`joblib.load()`** — использует расширенный `pickle` для numpy-массивов.
- **`pandas.read_pickle()`** — прямой вызов `pickle`.
- **`torch.load(..., weights_only=False)`** — классический вектор RCE через ML-чекпоинты (поэтому в новых версиях PyTorch по умолчанию включили `weights_only=True`, а индустрия перешла на `safetensors`).
- **`multiprocessing` / Celery / RQ** — если брокер (Redis/RabbitMQ) или канал передачи не изолирован, а сериализатор настроен на `pickle`.

---

## 3. Протоколы 0–5, модуль `_pickle` и реальные замеры

В CPython 3.13.5:

- `pickle.DEFAULT_PROTOCOL == 4`
- `pickle.HIGHEST_PROTOCOL == 5`

| Протокол | Появился | Главная особенность |
| --- | --- | --- |
| 0 | Python 1.x | Текстовый ASCII, исторический, самый медленный и большой |
| 1 | Python 1.x | Старый бинарный формат |
| 2 | Python 2.3 | Поддержка new-style классов (`NEWOBJ`, PEP 307) |
| 3 | Python 3.0 | Явный тип `bytes`, несовместим с Python 2 |
| 4 | Python 3.4 | Фрейминг (`FRAME`), большие объекты >4 GiB, `STACK_GLOBAL` (PEP 3154) |
| 5 | Python 3.8 | Out-of-band буферы `PickleBuffer` для zero-copy `bytes`/`memoryview` (PEP 574) |

Модуль `pickle` автоматически использует C-ускорение `_pickle` (наследник `cPickle` из Python 2). Он действительно быстрее встроенного `json` на чистых словарях и списках. Вот реальный замер на **CPython 3.13.5** (100 типовых записей со словарями, списками, числами и флагами, 2000 итераций):

```txt
pickle (protocol=5):  5 298 байт | dumps:  31.8 мкс | loads: 38.1 мкс
json   (stdlib)    : 13 652 байт | dumps: 113.1 мкс | loads: 83.9 мкс
```

Но это **не аргумент в пользу `pickle`**:

1. C-реализация `_pickle` выполняет **ту же самую** небезопасную стековую VM.
2. Современные безопасные сериализаторы на Rust/C — например, `orjson` и `msgspec` (`msgspec.json`, `msgspec.msgpack`) — на типовых структурах данных работают **быстрее `pickle`** и при этом не исполняют код.

---

## 4. Четыре проблемы `pickle` помимо RCE

Даже если вам кажется, что «данные полностью доверенные, это наш внутренний кэш», `pickle` создаёт четыре инженерные ловушки:

1. **Хрупкость при рефакторинге.** `pickle` не сохраняет код класса — он сохраняет его **путь импорта** (`module.ClassName`). Вы перенесли `InvoiceDTO` из `app/billing.py` в `app/billing/dto.py` или переименовали атрибут — при деплое старые ключи в Redis или задачи в очереди взрываются с `ModuleNotFoundError` / `AttributeError`. Во время rolling deploy (когда одновременно работают старые и новые воркеры) это почти гарантированный инцидент.
2. **Привязка к Python и его версиям.** Другой сервис на Go, TypeScript или Rust не сможет прочитать `pickle`. Даже обновление Python или библиотеки (например, смена внутренней структуры класса в `pandas` / `pydantic`) способно сломать чтение старых дампов.
3. **Обход `__init__` и инвариантов.** Вспомните уроки #9 и #40: при восстановлении обычного класса `pickle` вызывает `cls.__new__(cls)` (`NEWOBJ`) и затем записывает состояние напрямую в `obj.__dict__` (`BUILD` / `__setstate__`), **минуя `__init__`**. Валидация, нормализация полей и проверки инвариантов не запускаются.
4. **DoS через «pickle bombs».** С помощью `memo` и вложенных ссылок маленький payload может раздуть потребление памяти (аналог billion laughs в XML) или переполнить стек интерпретатора.

---

## 5. Почему `RestrictedUnpickler` и HMAC — плохие костыли

Первая реакция разработчика, который узнал об RCE: «А я переопределю `Unpickler.find_class()` и запрещу `os` и `subprocess`!»

```py
import io
import pickle

# ПЛОХОЙ ПРИМЕР (blacklist): легко обходится
class NaiveRestrictedUnpickler(pickle.Unpickler):
    BLOCKED = {"os", "posix", "nt", "subprocess", "sys"}

    def find_class(self, module: str, name: str):
        if module in self.BLOCKED or name in {"eval", "exec", "__import__"}:
            raise pickle.UnpicklingError(f"Blocked: {module}.{name}")
        return super().find_class(module, name)
```

### Почему blacklist всегда пробивается

В стандартной библиотеке Python десятки «гаджетов», которые добираются до `__import__` или `os` без прямого упоминания заблокированных модулей:

- `builtins.getattr` + `builtins.globals` / цепочка `__subclasses__()`;
- `operator.attrgetter` и `functools.partial`;
- `importlib.import_module`, `runpy`, `webbrowser`, `pydoc.locate`, `code.InteractiveInterpreter`;
- опкод `BUILD`, который позволяет менять атрибуты уже созданных объектов и модулей.

### Почему даже allowlist — только временная мера для легаси

Если в `find_class` разрешить строгий белый список вроде `{("builtins", "dict"), ("datetime", "datetime")}`, вектор атаки резко сужается. Но:

- `BUILD` всё равно умеет вызывать `__setstate__` и писать в `__dict__` разрешённых классов;
- как только через полгода кто-то добавит в allowlist ещё пару классов проекта или библиотеки, там легко появится гаджет;
- проблемы рефакторинга, версионности и обхода `__init__` никуда не деваются.

### А если подписывать `pickle` через HMAC-SHA256?

Проверка подписи **до** вызова `pickle.loads()` с помощью `hmac.compare_digest()` гарантирует целостность и подлинность источника: сторонний атакующий без секретного ключа не сможет подменить байты. Но:

- **Утечка секретного ключа мгновенно превращается в RCE** (в случае JSON утечка ключа позволяет подделать данные, но не исполнить произвольный код на сервере).
- Хрупкость при рефакторинге, rolling deploy и межъязыковая несовместимость остаются.

Вывод senior-уровня: **не «чините» `pickle` — замените его декларативным форматом.**

---

## 6. Чем заменить `pickle`: матрица выбора

| Формат / инструмент | Когда выбирать | Плюсы | На что обратить внимание |
| --- | --- | --- | --- |
| **JSON** (`json`, `orjson`, `msgspec.json`) | HTTP API, веб-сессии, Redis-кэш, конфиги, очереди задач | Безопасен, читаем, межъязыковой, `orjson`/`msgspec` очень быстры | Явные адаптеры для `Decimal` (строка), `datetime` (UTC ISO-8601), `UUID`, `bytes` (base64) |
| **MessagePack** (`msgpack`, `msgspec.msgpack`) | Компактный бинарный кэш в Redis, внутренние воркеры | Нативный `bytes`, компактнее и быстрее JSON, без RCE | Не читаем глазами в логах; нет встроенной эволюции схемы |
| **Protobuf / Avro** | gRPC, Kafka, межсервисные контракты между командами | Строгая схема, версионирование (backwards/forwards compatibility), кодогенерация | Нужна дисциплина схем (schema registry / `.proto` файлы) |
| **Parquet / Arrow / Safetensors** | Аналитические датасеты, DataFrame, веса ML-моделей | Колоночное хранение, сжатие, zero-copy, нулевой риск RCE | Не для мелких key-value записей |
| **SQLite / PostgreSQL `jsonb`** | Вместо `shelve` и локальных `.pkl`-хранилищ | Транзакции, индексы, миграции, безопасный доступ | Требует чуть больше кода на старте |

### Единственный случай, когда `pickle` допустим

Строго **внутри одной доверенной границы безопасности** с одинаковым кодом и одинаковой версией Python — например, когда `multiprocessing` передаёт аргументы и результаты между родительским и дочерним процессом на одном сервере по локальному pipe. На границе сети, браузера, общей базы/очереди или долговременного хранения `pickle` быть не должно.

---

## 7. Мост к Odoo 19: как Odoo избавилась от `pickle` в сессиях

Если ты работал с более старыми версиями Odoo (или Werkzeug), то мог встречать историю с файловыми сессиями: исторически `FilesystemSessionStore` в Werkzeug сериализовал объект сессии на диск через **`pickle`**. Это создавало опасную связку: любая уязвимость записи файла или компрометация общего хранилища сессий (например, открытый Redis-кластер, куда выносят сессии при горизонтальном масштабировании Odoo) мгновенно превращалась в **RCE на воркере Odoo**.

Посмотрим на реальный код **Odoo 19** — файл `odoo/tools/_vendor/sessions.py` (строки 191–235):

```py
# odoo/tools/_vendor/sessions.py (Odoo 19)
def save(self, session):
    fn = self.get_session_filename(session.sid)
    fd, tmp = tempfile.mkstemp(suffix=_fs_transaction_suffix, dir=self.path)
    f = os.fdopen(fd, "w", encoding="utf-8")
    try:
        json.dump(dict(session), f)
    finally:
        f.close()
    try:
        rename(tmp, fn)
        os.chmod(fn, self.mode)
    except (IOError, OSError):
        pass
```

И чтение в `get(self, sid)`:

```py
data = json.load(f)
return self.session_class(data, sid, False)
```

Обрати внимание сразу на две вещи:

1. Вместо `pickle` используется **`json.dump` / `json.load`** с явным `encoding="utf-8"`. Во всём ядре Odoo 19 (`odoo/` и `addons/`) не осталось ни одного рабочего вызова `pickle` (единственное упоминание во всей кодовой базе — исторический комментарий в `odoo/tests/result.py:163`).
2. Запись идёт через атомарный паттерн `tempfile.mkstemp(..., dir=self.path)` + `rename(tmp, fn)` — тот самый, который мы разбирали в [уроке #43](/directions/backend/lessons/pathlib-vs-os-path/)!

**Практическое правило для твоих проектов на Odoo:** когда выносишь кэш отчётов в Redis, прикручиваешь Celery/RQ для тяжёлых фоновых задач или сохраняешь промежуточное состояние интеграций в `ir.config_parameter` / вложения — используй JSON (или MessagePack) с версией схемы и строгой валидацией полей. И помни про «близнеца» `pickle` в мире конфигов — `yaml.load()` без `SafeLoader` (всегда только `yaml.safe_load()`).

---

## 8. Практическая задача: `safe_cache.py`

Напиши небольшой модуль `safe_cache.py` (только стандартная библиотека Python 3.13) и тесты к нему:

1. **Безопасный сериализатор кэша с версионированием:**
   - Принимает `dataclass` (например, `InvoiceSnapshot(invoice_id: UUID, amount: Decimal, created_at: datetime, lines: list[str])`), где `created_at` обязательно aware UTC.
   - Кодирует в JSON-конверт вида `{"schema_version": 1, "payload": {...}}` с явными адаптерами: `Decimal` → строка, `datetime` → ISO-8601 UTC, `UUID` → строка.
   - Добавляет опциональную проверку целостности через **HMAC-SHA256** (`hmac.new` + `hmac.compare_digest`).
   - При чтении проверяет подпись (если включена), версию схемы (если неизвестна — понятный `CacheSchemaError`, а не `AttributeError`) и типы полей (валидирует инварианты, не обходя `__init__`).
2. **Исследовательская часть (`pickle_lab.py`):**
   - Создай безобидный класс с `__reduce__`, возвращающим `(os.getpid, ())`, и выведи его байткод через `pickletools.dis()`.
   - Реализуй `NaiveRestrictedUnpickler`, который блокирует `os` / `posix` / `subprocess`, и покажи, как через разрешённый `builtins.getattr` или `operator.attrgetter` всё равно можно добраться до функции вне списка (или обоснуй в комментарии, почему blacklist принципиально не полон).
3. **Тесты:**
   - Проверка round-trip для `InvoiceSnapshot` (точность `Decimal` сохраняется без потерь, `created_at` возвращается aware UTC).
   - Проверка, что подмена 1 байта в payload при включённом HMAC вызывает ошибку подписи.
   - Проверка, что передача мусора / JSON со структурой атаки даёт контролируемую ошибку валидации и никогда не исполняет код.

---

## 9. Вопросы в стиле собеседования

1. **Механика RCE:** Почему `pickle.loads(data)` опасен, даже если следующей строкой ты проверяешь `if not isinstance(obj, dict): raise TypeError()`? Опиши, что делают опкоды `STACK_GLOBAL` и `REDUCE`.
2. **Костыли защиты:** Почему `RestrictedUnpickler` с чёрным списком модулей почти всегда пробивается, и какие проблемы `pickle` **не решает** даже криптографическая подпись HMAC?
3. **Архитектурный выбор:** Коллега предлагает кешировать тяжёлые расчёты Odoo-отчётов в общий Redis через `pickle.dumps(report_objects)`, потому что «это быстро и не надо писать сериализацию `Decimal` и `datetime`». Какие 3 конкретных аргумента против ты приведёшь на код-ревью и какую замену предложишь?

---

## Источники

- Python 3.13 Documentation — `pickle` & `pickletools`: [https://docs.python.org/3/library/pickle.html](https://docs.python.org/3/library/pickle.html)
- PEP 3154 — Pickle protocol version 4: [https://peps.python.org/pep-3154/](https://peps.python.org/pep-3154/)
- PEP 574 — Pickle protocol 5 with out-of-band data: [https://peps.python.org/pep-0574/](https://peps.python.org/pep-0574/)
- OWASP Deserialization Cheat Sheet: [https://cheatsheetseries.owasp.org/cheatsheets/Deserialization\_Cheat\_Sheet.html](https://cheatsheetseries.owasp.org/cheatsheets/Deserialization_Cheat_Sheet.html)

---

🎉 **Итог модуля 1.6 и всей Фазы 1 («Python глубоко»):** ты прошёл все 6 модулей Фазы 1 (уроки #1–#44). Следующий шаг — **Фаза 2 «PostgreSQL глубоко»**, модуль 2.1: [Устройство PostgreSQL на диске — страницы (8 КБ), heap, TOAST и B-tree](/directions/backend/lessons/postgres-pages-heap-toast-btree/).
