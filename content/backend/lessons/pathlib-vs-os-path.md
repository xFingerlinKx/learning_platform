---
title: pathlib против os.path — PurePath/Path, os.PathLike, безопасность и os.scandir
slug: pathlib-vs-os-path
direction: backend
module: stdlib-senior
order: 430
level: advanced
kind: lesson
est_minutes: 25
summary: Устройство PurePath и Path, протокол os.PathLike, ловушки безопасности при работе с путями и когда os.scandir быстрее.
outcomes:
- Как Path устроен внутри CPython 3.13.5
- Протокол os.PathLike (PEP 519) и почему Path — не str
- Пять ловушек pathlib и os.path в продакшене
- 'Производительность: когда os.path и os.scandir в разы быстрее'
prerequisites: []
tags:
- python
- stdlib
- pathlib
- os-path
applies_to:
- python-3.13
- odoo-19
sources: []
status: published
updated: 2026-12-27
lang: ru
---

> **Модуль 1.6:** Стандартная библиотека для senior (урок 6 из 7)  
**Время чтения:** \~25 минут · **Среда замеров:** CPython 3.13.5, исходники Odoo 19.0 (`odoo/tools/misc.py`)

---

## 1. Зачем вообще `pathlib`, если есть `os.path`

В `os.path` файловый путь — это обычная строка `str`. У строки нет семантики пути: вы можете случайно приклеить к пути лишний суффикс через `+`, забыть `os.sep` при проверке префикса, перепутать порядок аргументов или написать код с `/`, который сломается на Windows. Цепочки преобразований быстро превращаются в «луковицу» вызовов: `os.path.splitext(os.path.basename(os.path.normpath(p)))[0]`.

`pathlib` (PEP 428, в stdlib с Python 3.4) переводит работу с путями на **объектную модель**, разделённую на два чётких слоя:

- **`PurePath` (`PurePosixPath`, `PureWindowsPath`)** — чистая алгебра путей без единого системного вызова. Можно на Linux-сервере разбирать и собирать Windows-пути (`PureWindowsPath(r"C:\Users\artur\report.xlsx")`), и наоборот — без доступа к файловой системе.
- **`Path` (`PosixPath`, `WindowsPath`)** — наследник `PurePath`, который добавляет операции с ОС (`stat`, `exists`, `open`, `iterdir`, `resolve`, `mkdir`, `unlink`, `replace`).

Главное, что должен понимать senior-разработчик: `pathlib` — это правильный выбор **по умолчанию** для бизнес-логики, CLI, конфигов и тестов, но он **не отменяет** `os.scandir` и низкоуровневый `os` в горячих циклах обхода сотен тысяч файлов. Ниже разберём, как он устроен внутри CPython 3.13 и где проходят границы.

---

## 2. Как `Path` устроен внутри CPython 3.13.5

В CPython 3.13 `pathlib` стал пакетом (`Lib/pathlib/` с модулями `_abc.py` и `_local.py`). Его иерархия классов (MRO для `Path`):

```py
Path -> PathBase -> PurePath -> PurePathBase -> object
```

### Диспетчеризация в `Path.__new__` и наследование

Когда вы вызываете `Path("/var/data")`, срабатывает `Path.__new__` в `Lib/pathlib/_local.py`:

```py
def __new__(cls, *args, **kwargs):
    if cls is Path:
        cls = WindowsPath if os.name == 'nt' else PosixPath
    return object.__new__(cls)
```

Обратите внимание на условие `if cls is Path`: начиная с **Python 3.12** (и в 3.13+) от `Path` можно спокойно наследоваться (`class VaultPath(Path): ...`), не ломая `__new__` и внутренний `_flavour`, как это было в 3.11 и раньше.

### `__slots__` и ленивый разбор пути

У `PurePath` жёстко заданы `__slots__`:

```py
('_raw_paths', '_drv', '_root', '_tail_cached',
 '_str', '_str_normcase_cached', '_parts_normcase_cached', '_hash')
```

При создании объекта `p = Path("/var/data/a/b.tar.gz")` CPython **не парсит строку сразу**. Внутри заполняется только `_raw_paths = ['/var/data/a/b.tar.gz']`, а `_str`, `_drv`, `_root`, `_tail_cached` и `_hash` остаются пустыми до первого обращения к `.parts`, `str(p)` или `hash(p)`.

Точно так же работает оператор `/` (`PurePath.__truediv__`):

```py
def __truediv__(self, key):
    try:
        return self.with_segments(self, key)
    except TypeError:
        return NotImplemented
```

Цепочка `base / "2026" / "12" / "report.csv"` просто перекладывает списки `_raw_paths` без промежуточного разбора, пока путь реально не понадобится для I/O или форматирования.

### Иммутабельность, равенство и хеш

- `PurePath` и `Path` **неизменяемы** и **хешируемы** (`hash(p)` вычисляется лениво и кэшируется в `_hash`), поэтому пути можно безопасно класть в `set` и использовать как ключи `dict`.
- Сравнение и хеш зависят от платформы: на POSIX `PosixPath("A") != PosixPath("a")`, а на Windows `WindowsPath("A") == WindowsPath("a")` и их хеши совпадают (используется `_str_normcase_cached`).
- Пути разных семейств не равны: `PurePosixPath("a") != PureWindowsPath("a")`.

---

## 3. Протокол `os.PathLike` (PEP 519) и почему `Path` — не `str`

Одна из частых ошибок — думать, что `Path` наследуется от `str`. Это не так:

```py
import os
from pathlib import Path

p = Path("data/report.csv")
isinstance(p, str)          # False
isinstance(p, os.PathLike)  # True
os.fspath(p)                # 'data/report.csv'
```

Чтобы не ломать всю экосистему, в Python 3.6 приняли **PEP 519**: протокол `os.PathLike` с единственным методом `__fspath__() -> str | bytes` и функцией `os.fspath(obj)`. Вся стандартная библиотека — `open()`, `os.path.*`, `os.stat()`, `shutil.*`, `subprocess.*`, `sqlite3.connect()` — вызывает `os.fspath()` под капотом и принимает как `str`, так и `Path`.

**Где `Path` НЕ сработает без явного преобразования:**

- `json.dumps({"path": p})` → `TypeError: Object of type PosixPath is not JSON serializable` (нужен `str(p)` или `p.as_posix()`).
- Параметры SQL-драйверов (`psycopg`, `asyncpg`) и `re.search(pattern, p)` — ждут строку.
- Конкатенация `p + ".bak"` → `TypeError` (нужно `p.with_name(p.name + ".bak")`).
- URL, S3-ключи, кроссплатформенные конфиги — всегда используйте `p.as_posix()`, чтобы гарантировать прямые слеши `/` даже на Windows.

> **Хорошая привычка для публичных функций:** в аннотациях принимать `os.PathLike[str] | str`, на входе делать `path = Path(raw_path)`, а внутри работать уже с `Path`.

---

## 4. Пять ловушек `pathlib` и `os.path` в продакшене

### Ловушка 1. Абсолютный правый операнд сбрасывает базу

```py
Path("/var/data") / "/etc/passwd"
# -> PosixPath('/etc/passwd')
```

Оператор `/` (как и `os.path.join`) при встрече абсолютного пути справа **отбрасывает всю левую часть**. Если правая часть приходит из HTTP-запроса, архива или формы — `base / user_input` вообще не защищает от выхода за пределы каталога.

### Ловушка 2. Path Traversal и классический баг со `startswith`

Частая «защита» на строках:

```py
str(Path("/var/data_evil/x")).startswith("/var/data")  # True! Уязвимость!
Path("/var/data_evil/x").is_relative_to("/var/data")  # False
```

Внутри CPython `PurePath.is_relative_to(other)` (добавлен в Python 3.9) проверяет не префикс строки, а иерархию сегментов:

```py
return other == self or other in self.parents
```

Каталог `/var/data_evil` не является потомком `/var/data`, поэтому `is_relative_to` честно вернёт `False`.

### Ловушка 3. `os.path.normpath` vs `Path.absolute()` vs `Path.resolve()` с симлинками

Предположим, внутри каталога лежит симлинк `link -> a/sub`, и нам пришёл путь `link/../secret.txt`. Сравним три способа:

- `os.path.normpath(".../link/../secret.txt")` — **чисто лексически** схлопывает `link/..` и возвращает `.../secret.txt`. Он вообще не спрашивает файловую систему и не знает про симлинк!
- `Path(...).absolute()` — просто приклеивает `cwd`, если путь относительный; не схлопывает `..` и не разыменовывает симлинки.
- `Path(...).resolve(strict=False)` — внутри вызывает `os.path.realpath(self, strict=strict)`: **сначала разыменовывает симлинк** `link -> a/sub`, и только потом применяет `..`, возвращая реальный путь `.../a/secret.txt`.

При `strict=True` `resolve()` дополнительно бросит `FileNotFoundError`, если путь не существует на диске — удобно для базового каталога песочницы (`base.resolve(strict=True)`).

### Ловушка 4. `.suffix` против `.suffixes` и коварство `with_suffix()`

```py
p = Path("/var/data/archive.tar.gz")
p.suffix               # '.gz'
p.stem                 # 'archive.tar'
p.suffixes             # ['.tar', '.gz']
p.with_suffix(".zip")  # PosixPath('/var/data/archive.tar.zip')
```

`with_suffix()` меняет только **последний** суффикс. На файле `release_v1.2` вызов `with_suffix(".json")` молча отрежет `.2` и даст `release_v1.json`! Если нужно дописать расширение, не трогая точки в имени, пишите `p.with_name(p.name + ".json")`.

### Ловушка 5. `read_text()` / `write_text()`: кодировка и неатомарность

1. **Кодировка по умолчанию:** `p.read_text()` без `encoding="utf-8"` берёт системную локаль (`locale.getencoding()`). В Docker-контейнере с `LANG=C` чтение файла с кириллицей упадёт с `UnicodeDecodeError`. Всегда указывайте `encoding="utf-8"` (см. PEP 597).
2. **Неатомарность записи:** `p.write_text(data, encoding="utf-8")` открывает файл в режиме `'w'` (сразу обнуляя старое содержимое) и пишет поверх. Если процесс убьют по OOM/SIGKILL или кончится место на диске — на диске останется обрезанный битый файл. Для конфигов, кэшей и артефактов пишите во временный файл **в том же каталоге** (той же файловой системе) + `os.fsync` + `tmp_path.replace(target)` (POSIX-атомарный `rename(2)`).

> **Новое в Python 3.12–3.13:** в 3.12 появился `Path.walk()` (замена `os.walk`), а в 3.13 — `Path.full_match("**/*.gz")` с полноценной поддержкой рекурсивного `**`, в отличие от старого `Path.match()`, который сверяет паттерн только с правого конца пути.

---

## 5. Производительность: когда `os.path` и `os.scandir` в разы быстрее

Реальные замеры на **CPython 3.13.5** (Linux):

| Операция | `os.path` / `os.scandir` | `pathlib.Path` | Разница |
| --- | --- | --- | --- |
| 200 000 склеек 3 сегментов | `os.path.join`: **0.068 с** | `Path(...) / ... / ...`: **0.380 с** (`base / ...`: **0.265 с**) | **5.6×** (3.9×) |
| 50 проходов по 1000 файлов с `is_file()` | `os.scandir`: **0.014 с** | `Path.iterdir()`: **0.123 с** | **8.6×** |

Почему `Path.iterdir()` проигрывает почти на порядок? Заглянем прямо в исходник `Path.iterdir` в `Lib/pathlib/_local.py` (CPython 3.13.5):

```py
def iterdir(self):
    root_dir = str(self)
    with os.scandir(root_dir) as scandir_it:
        paths = [entry.path for entry in scandir_it]
    if root_dir == '.':
        paths = map(self._remove_leading_dot, paths)
    return map(self._from_parsed_string, paths)
```

Здесь происходят **три важные вещи**:

1. **Материализация в список:** `paths = [entry.path for entry in scandir_it]` целиком вычитывает каталог в память, чтобы немедленно закрыть файловый дескриптор каталога (защита от утечки FD, если итерацию прервали через `break`). На каталоге с 200 000 файлов это сразу ощутимый пик по RAM.
2. **Потеря `DirEntry`:** объекты `os.DirEntry` выбрасываются вместе с их кэшем типа записи (`d_type`), который ядро Linux (ext4/XFS) уже вернуло в системном вызове `getdents64`.
3. **Лишний `stat()` на каждый файл:** когда вы затем вызываете `p.is_file()` или `p.stat()` на каждом `Path`, CPython делает отдельный syscall `stat()` на каждый файл. А `entry.is_file()` у `os.scandir()` берёт тип прямо из кэша `DirEntry` без лишнего системного вызова!

**Правило senior-разработчика:** используйте `pathlib.Path` везде по умолчанию, а при массовом обходе десятков и сотен тысяч файлов (индексаторы, бэкапы, сборка мусора в filestore) переходите на `os.scandir()`.

---

## 6. Мост к твоему опыту в Odoo 19 (`odoo/tools/misc.py`)

Если открыть исходники **Odoo 19** (`odoo/tools/misc.py`), видно, что ядро до сих пор работает через `os.path` — и в его коде задокументированы ровно те же грабли, что мы только что разобрали:

```py
# odoo/tools/misc.py, file_path() (строки 235–249)
for addons_dir in addons_paths:
    # final path sep required to avoid partial match
    parent_path = os.path.normpath(os.path.normcase(addons_dir)) + os.sep
    if is_abs:
        fpath = normalized_path
    else:
        fpath = os.path.normpath(os.path.join(parent_path, normalized_path))
    if fpath.startswith(parent_path) and (
        (not check_exists and (is_abs or len(addons_paths) == 1))
        or os.path.exists(fpath)
    ):
        return fpath
```

Обрати внимание на три детали из реального продакшен-кода Odoo 19:

1. **Комментарий `# final path sep required to avoid partial match`** — это та самая ручная защита от бага `/opt/odoo/addons_evil`. На `pathlib` она заменяется на читаемое `fpath.is_relative_to(parent_path)` без ручного приклеивания `+ os.sep`.
2. **Почему в `file_path()` используется `os.path.normpath`, а не `realpath` / `Path.resolve()`?** Потому что в Odoo-инсталляциях кастомные аддоны очень часто подключают в `addons_path` через симлинки. Если бы `file_path()` вызывал `realpath`, он разыменовал бы симлинк в реальный путь вне `addons_dir`, и проверка `startswith(parent_path)` отклонила бы легитимный модуль. Но важно помнить обратную сторону: если ты пишешь свой модуль импорта, который распаковывает пользовательский ZIP-архив или сохраняет файлы от клиента на диск, `normpath` **недостаточно** — там нужен `Path.resolve()` + `is_relative_to()`, чтобы защититься от symlink escape.
3. **Принудительная кодировка в `file_open()`** (рядом в `odoo/tools/misc.py`): Odoo явно задаёт `encoding="utf-8"` для текстового режима с комментарием, что системная локаль контейнера может сломать кодировку по умолчанию — ровно то же правило, что и для `Path.read_text(encoding="utf-8")`.

---

## 7. Пример кода: безопасное разрешение пути + атомарная запись

```py
from __future__ import annotations
import os
import tempfile
from pathlib import Path

def safe_resolve(base: Path, user_rel: str) -> Path:
    base_real = base.resolve(strict=True)
    # Явно блокируем абсолютные пути: base / "/etc/passwd" == Path("/etc/passwd")
    if Path(user_rel).is_absolute():
        raise ValueError(f"Absolute path not allowed: {user_rel!r}")
    target = (base_real / user_rel).resolve()
    if not target.is_relative_to(base_real):
        raise ValueError(f"Path traversal blocked: {user_rel!r} -> {target}")
    return target

def atomic_write_text(path: Path, text: str, encoding: str = "utf-8") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding=encoding) as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        tmp_path.replace(path)  # атомарный os.replace внутри той же ФС
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
```

---

## 8. Практическая задача

Напиши модуль `safe_storage.py` (и набор `pytest`-тестов к нему), реализующий небольшое файловое хранилище с базовым каталогом `root: Path`:

1. `put(rel_path: str, data: bytes) -> Path` — безопасно вычисляет путь внутри `root` (блокируя абсолютные пути, `../`, префикс-ловушку `root_evil` и симлинки, ведущие наружу) и **атомарно** записывает файл через временный файл в том же каталоге + `os.fsync` + `Path.replace`.
2. `get(rel_path: str) -> bytes` — безопасно читает файл, не допуская чтения через симлинк за пределы `root`.
3. `disk_usage() -> tuple[int, int]` — рекурсивно считает `(количество_файлов, суммарный_размер_в_байтах)` **без следования по симлинкам** через `os.scandir()` (а не `rglob`) и сравни скорость с `Path.rglob("*")` на дереве из 5 000 файлов.
4. Покрой тестами все 4 атаки: `"/etc/passwd"`, `"../root_evil/x"`, `"a/../../outside"`, и симлинк внутри `root`, указывающий на файл вне `root`.

---

## 9. Вопросы в стиле собеседования

1. Почему выражения `Path("/var/data") / user_path` и `str(p).startswith(str(base))` не защищают от Path Traversal, и в чём конкретная разница между `os.path.normpath`, `Path.absolute()` и `Path.resolve()` при наличии симлинков?
2. Почему обход каталога через `Path.iterdir()` с вызовом `p.is_file()` в \~8 раз медленнее `os.scandir()`, и что при этом происходит внутри CPython 3.13 с системными вызовами и памятью?
3. Как устроен протокол `os.PathLike` (PEP 519), почему `Path` не наследуется от `str`, и в каких реальных сценариях backend-проекта (включая Odoo) оправдано оставлять `os.path` или `os.scandir` вместо `pathlib`?

---

### Источники

- [Python 3.13 Documentation — ](https://docs.python.org/3.13/library/pathlib.html)[`pathlib`](https://docs.python.org/3.13/library/pathlib.html)
- [PEP 428 — The pathlib module](https://peps.python.org/pep-0428/)
- [PEP 519 — Adding a file system path protocol (](https://peps.python.org/pep-0519/)[`os.PathLike`](https://peps.python.org/pep-0519/)[)](https://peps.python.org/pep-0519/)
- [PEP 471 — ](https://peps.python.org/pep-0471/)[`os.scandir()`](https://peps.python.org/pep-0471/)[ function](https://peps.python.org/pep-0471/)
