---
title: 'Техническое чтение: Odoo docs «Testing Odoo»'
slug: reading-odoo-docs-testing-odoo
direction: english
module: week-8
order: 40
level: intermediate
kind: lesson
est_minutes: 30
summary: 'Техническое чтение: документация Odoo «Testing Odoo». Лексика, вопросы на понимание и ключи.'
outcomes:
- Шаг 0. Как читать
- Шаг 1. Отрывок 1 — Testing Python code
- Шаг 2. Отрывок 2 — Running tests и Test selection
- Шаг 3. Глоссарий (15 выражений)
prerequisites: []
tags:
- english
- reading
- b1-b2
applies_to: []
sources: []
status: published
updated: 2026-12-20
lang: ru
---

Формат урока — **техническое чтение**. Читаем настоящую страницу из документации Odoo 18 — **«Testing Odoo»**: как Odoo находит и запускает тесты, чем `TransactionCase` отличается от `SingleTransactionCase` и как работают теги `--test-tags`. Тут сразу сходятся две темы недели: **пассив** из [урока грамматики](/directions/english/lessons/grammar-passive-voice/) (*tests **are run**, test modules **should be imported***) и слова из [урока лексики](/directions/english/lessons/vocabulary-deploy-tests-integrations/) (*unit test, pass/fail, CI, coverage*).

Время: чтение двух отрывков — около 8 минут, глоссарий и грамматика — 8 минут, упражнения A–E — около 12 минут, задание F — за компьютером.

::: note
**План.** 1) как читать: сначала общий смысл, потом детали; 2) отрывок 1 — где лежат тесты и TransactionCase; 3) отрывок 2 — запуск и теги; 4) глоссарий из 15 выражений; 5) грамматика доков: пассив, модальные + be + V3, comma splice; 6) предлоги и артикли; 7) упражнения A–F.
:::

## Шаг 0. Как читать

1. Сначала прочитай отрывок **целиком, не останавливаясь** на незнакомых словах. Цель — ответить себе одной фразой по-английски: *What is this part about?*
2. Потом прочитай ещё раз с глоссарием и найди все формы **be + V3** — подчеркни их мысленно (их больше десяти).
3. Только после этого переходи к упражнениям. Не переводи текст на русский построчно — это замедляет, а для чтения доков нужно понимание «на лету».

Источник: [Odoo 18 docs → Developer → Reference → Testing Odoo](https://www.odoo.com/documentation/18.0/developer/reference/backend/testing.html). Отрывки ниже — оригинальный текст документации (сокращения отмечены «…»).

## Шаг 1. Отрывок 1 — Testing Python code

::: note
Odoo provides support for testing modules using Python’s unittest library.

To write tests, simply define a `tests` sub-package in your module, it will be automatically inspected for test modules. Test modules should have a name starting with `test_` and should be imported from `tests/__init__.py`.

**Warning:** test modules which are not imported from `tests/__init__.py` will not be run.

The test runner will simply run any test case, as described in the official unittest documentation, but Odoo provides a number of utilities and helpers related to testing Odoo content (modules, mainly):

**class odoo.tests.TransactionCase** — Test class in which all test methods are run in a single transaction, but each test method is run in a sub-transaction managed by a savepoint. The transaction’s cursor is always closed without committing.

The data setup common to all methods should be done in the class method `setUpClass`, so that it is done once for all test methods. This is useful for test cases containing fast tests but with significant database setup common to all cases (complex in-db test data).

After being run, each test method cleans up the record cache and the registry cache. However, there is no cleanup of the registry models and fields. If a test modifies the registry (custom models and/or fields), it should prepare the necessary cleanup (`self.registry.reset_changes()`).

**class odoo.tests.SingleTransactionCase** — TestCase in which all test methods are run in the same transaction, the transaction is started with the first test method and rolled back at the end of the last.
:::

Структура модуля из доки:

```javascript
your_module
├── ...
├── tests
|   ├── __init__.py
|   ├── test_bar.py
|   └── test_foo.py

# tests/__init__.py
from . import test_foo, test_bar
```

## Шаг 2. Отрывок 2 — Running tests и Test selection

::: note
Tests are automatically run when installing or updating modules if `--test-enable` was enabled when starting the Odoo server.

In Odoo, Python tests can be tagged to facilitate the test selection when running tests.

Subclasses of `odoo.tests.BaseCase` (usually through `TransactionCase` or `HttpCase`) are automatically tagged with `standard` and `at_install` by default.

`--test-tags` can be used to select/filter tests to run on the command-line. It implies `--test-enable`, so it’s not necessary to specify `--test-enable` when using `--test-tags`.

**Danger:** `tagged()` is a class decorator, it has no effect on functions or methods.

Tags can be prefixed with the minus (`-`) sign, to remove them instead of add or select them e.g. if you don’t want your test to be executed by default you can remove the `standard` tag: … This test will not be selected by default, to run it the relevant tag will have to be selected explicitly. … On the command-line, values are additive (you’re selecting all tests with any of the specified tags).

When you write a test that does not inherit from the `BaseCase`, this test will not have the default tags, you have to add them explicitly to have the test included in the default test suite. This is a common issue when using a simple `unittest.TestCase` as they’re not going to get run. … Multiple modules, classes and functions can be specified at once separated by a `,` … if the name of the test is unambiguous.
:::

Код и команды из доки:

```py
from odoo.tests import TransactionCase, tagged

@tagged('-standard', 'nice')
class NiceTest(TransactionCase):
    ...
```

```bash
$ odoo-bin --test-tags nice              # only tests tagged "nice"
$ odoo-bin --test-tags nice,standard     # values are additive
$ odoo-bin --test-tags 'standard,-slow'  # standard, but not slow
$ odoo-bin --test-tags /stock_account    # one module
# full format: [-][tag][/module][:class][.method]
```

## Шаг 3. Глоссарий (15 выражений)

| # | Выражение | Значение и нюансы | Пример из твоей работы |
| --- | --- | --- | --- |
| 1 | **provide support for** sth | Поддерживать что-то. После *for* — существительное или -ing: *support **for testing***. Не *support of*. | *Odoo **provides support for** multi-company rules out of the box.* |
| 2 | **be inspected for** sth | Проверяется на наличие чего-то. Пассив + *for*. | *Every pull request **is inspected for** missing tests.* |
| 3 | **a sub-transaction** · **a savepoint** | Вложенная транзакция и точка, к которой можно откатиться (*roll back to a savepoint*). В Odoo ты встречал `self.env.cr.savepoint()`. | *Each test **is run in a sub-transaction**, so its data **is rolled back** after it.* |
| 4 | **commit** · **without committing** | Зафиксировать транзакцию. После предлога (*without, after, before, by*) — всегда **-ing**. Орфография: commi**tt**ing, commi**tt**ed (ударение на 2-м слоге → удваиваем t). | *The cursor **is closed without committing**, so the database stays clean.* |
| 5 | **set up** (v) · **a setup** (n) | Глагол — два слова: *set up the test data*. Существительное — одно слово: *the data **setup***. Отсюда `setUp` / `setUpClass` в коде. | *I **set up** three partners in `setUpClass`; the **setup** takes 2 seconds.* |
| 6 | **once for all** test methods | Один раз для всех. Не путай с идиомой **once and for all** — «раз и навсегда». | *The data is created **once for all** tests in the class.* · *Let's fix this flaky test **once and for all**.* |
| 7 | **significant** | \[sɪɡˈnɪfɪkənt\] — значительный, заметный. *a significant amount of time/data*. Орфография: signi**f**i**c**ant. | *The migration needs a **significant** amount of test data.* |
| 8 | **clean up** (v) · **cleanup** (n) | Та же пара, что set up / setup: глагол из двух слов, существительное — одно слово. *Prepare the necessary **cleanup**.* | *Each test **cleans up** the cache.* · *There is no **cleanup** of the registry.* |
| 9 | **facilitate** sth | \[fəˈsɪlɪteɪt\] — облегчать, упрощать. Прямое дополнение, **без to**: *facilitate the selection*, не *facilitate to select*. | *Tags **facilitate** test selection in CI.* |
| 10 | **be prefixed with** sth | Иметь префикс. Предлог **with**. | *Tags **prefixed with** a minus are removed.* |
| 11 | **have no effect on** sth | Не влиять на. **Effect** (сущ.) **on**; **affect** (глагол) — без предлога: *it doesn't affect methods*. | *The decorator **has no effect on** methods.* = *It doesn't **affect** methods.* |
| 12 | **explicitly** vs **implicitly** | Явно / неявно. *tagged standard (explicitly or implicitly)*. Орфография: explicit**ly**. | *You have to select the tag **explicitly**; `--test-tags` **implicitly** turns on `--test-enable`.* |
| 13 | **additive** | \[ˈædɪtɪv\] — складывающийся: значения не заменяют друг друга, а добавляются. | *Values in `--test-tags` are **additive**: `nice,standard` runs both.* |
| 14 | **select / deselect / filter** tests | Выбрать / исключить / отфильтровать. *filter **out*** — отсеять. | *I **deselected** slow tests with `-slow` to speed up CI.* |
| 15 | **unambiguous** / **ambiguous** | \[ˌʌnæmˈbɪɡjuəs\] — однозначный / двусмысленный. Полезно с клиентами: *The requirement is **ambiguous** — could you clarify…?* | *You can use `.method` alone if the test name is **unambiguous**.* |

::: warning
**Повтор из прошлых уроков.** *imply* (неделя 7: текст **подразумевает**) — здесь в новом смысле: *`--test-tags` **implies** `--test-enable`* = «включает автоматически». *unit test, fail/pass, in CI, a pipeline* — из [урока лексики](/directions/english/lessons/vocabulary-deploy-tests-integrations/).
:::

## Шаг 4. Грамматика документации

### 4.1. Пассив — главный «голос» доков

Документация описывает, **что происходит с объектом**, а не кто действует, поэтому пассив тут на каждом шагу. Найди в тексте все эти формы:

| Форма | Пример из текста | Конструкция |
| --- | --- | --- |
| Present Simple passive | *all test methods **are run** in a single transaction* | am/is/are + V3 |
| Future passive | *it **will be** automatically **inspected*** · *will not **be run*** | will be + V3 |
| Modal passive | *should **be imported*** · *should **be done*** · *can **be tagged*** | modal + be + V3 |
| have to + passive | *the relevant tag **will have to be selected*** | (will) have to be + V3 |
| V3 как определение | *a sub-transaction **managed** by a savepoint* · *values **separated** by a comma* | V3 после существительного = «который …» |
| Passive после предлога | *After **being run**, each test method cleans up…* | being + V3 |

::: warning
**run — ran — run.** V3 от *run* = **run**: *tests are **run***, не *are runned / are ran*. Так же *set — set — set*, *put — put — put*. А **fail** и **pass** — без пассива: *The test **failed***, не *was failed* (это было в уроке лексики).
:::

### 4.2. should в доках = «рекомендуется», must = «обязательно»

- *Test modules **should** have a name starting with `test_`* — правило-соглашение.
- *Test methods **must** start with `test_`* — жёсткое требование: иначе метод не запустится.
- Это та же шкала модальных глаголов, что на неделе 7. В README своего модуля пиши так же: *must* — для того, без чего не работает, *should* — для рекомендаций.

### 4.3. Comma splice — как в доке писать НЕ надо

В доке несколько раз два полных предложения склеены одной запятой:

- *define a `tests` sub-package in your module*\*,\*\* it will be automatically inspected…\*
- *`tagged()` is a class decorator*\*,\*\* it has no effect on functions or methods.\*

В живой документации так бывает, но в письме клиенту или в README это ошибка (**comma splice**). Как исправить:

1. точка с запятой: *…in your module*\*;\*\* it will be…\*
2. союз: *…in your module*\*, and\*\* it will be…\*
3. два предложения: *…in your module. **It** will be…*
4. связь по смыслу: *`tagged()` is a class decorator, **so** it has no effect on methods.*

### 4.4. «if … was enabled» — почему тут Past Simple, а не Past Perfect?

*Tests are automatically run … if `--test-enable` **was enabled** when starting the server.* Флаг включили **раньше** (при старте сервера), чем запустились тесты (при установке модуля), но автор **не** пишет *had been enabled*: последовательность и так ясна из *when starting*. Это прямо про твою привычку: Past Perfect нужен, только если без него непонятно, что было раньше.

## Шаг 5. Предлоги и артикли в тексте

| Предлоги | Артикли |
| --- | --- |
| start **with** `test_` | **a** `tests` sub-package — первое упоминание |
| imported **from** `tests/__init__.py` | **the** transaction’s cursor — у этой транзакции он один |
| inherit **from** `BaseCase` | **the** registry, **the** record cache — одни на базу |
| run **in** a single transaction | **a** sub-transaction **managed by a** savepoint — одна из многих |
| tagged **with** `standard` | **the** first test method / **the** end of **the** last — порядковые |
| prefixed **with** a minus | Test methods must start… — общее правило, мн. ч., без артикля |
| no effect **on** methods | **an** issue — гласный звук; **a** unit test — звук \[j\] |
| **on** the command line | **the** default test suite — один такой |

## Шаг 6. Упражнения

### A. Понимание текста (ответь по-английски полными предложениями)

1. Where should you put your test files, and how should they be named?
2. What happens to a test module that is not imported from `tests/__init__.py`?
3. In a `TransactionCase`, what is each test method run in?
4. Why is the data setup done in `setUpClass` and not in each test method?
5. What is *not* cleaned up automatically after a test, and what should you do about it?
6. How is `SingleTransactionCase` different from `TransactionCase`?
7. Which tags does a `TransactionCase` subclass get by default?
8. Why don't you need `--test-enable` when you use `--test-tags`?
9. You decorate a single method with `@tagged('slow')`. What happens and why?
10. Why might a test written with plain `unittest.TestCase` never run?

### B. True or False? (если False — исправь)

1. Odoo uses pytest as its testing library.
2. Test modules are discovered even if they are not imported in `tests/__init__.py`.
3. In a `TransactionCase`, the transaction is committed at the end.
4. Each test method cleans up the record cache after it is run.
5. In `SingleTransactionCase`, all methods share one transaction.
6. `--test-tags nice,standard` runs only the tests that have both tags.
7. `'standard,-slow'` runs all standard tests except the slow ones.
8. Tags are not inherited by subclasses.

### C. Заполни пропуски словами из глоссария

*provide(s) support for · inspected for · without committing · set up · setup · once for all · significant · cleanup · facilitate · prefixed with · has no effect on · explicitly · additive · deselect · unambiguous*

1. The test runner closes the cursor \_\_\_\_\_\_, so nothing is saved.
2. Tags \_\_\_\_\_\_ the selection of tests in our CI pipeline.
3. A tag \_\_\_\_\_\_ a minus sign removes it.
4. I \_\_\_\_\_\_ the demo partners in `setUpClass`, so they are created \_\_\_\_\_\_ test methods.
5. The \_\_\_\_\_\_ takes a \_\_\_\_\_\_ amount of time because the test data is complex.
6. The `tagged()` decorator \_\_\_\_\_\_ methods — use it on the class.
7. Values in `--test-tags` are \_\_\_\_\_\_: each new tag adds more tests.
8. If a test adds a custom field, it should prepare the necessary \_\_\_\_\_\_.
9. You can call a test by its method name only if the name is \_\_\_\_\_\_.
10. Odoo \_\_\_\_\_\_ testing modules with Python’s unittest.
11. Use `-slow` to \_\_\_\_\_\_ the slow tests.
12. If you remove the `standard` tag, you have to select your tag \_\_\_\_\_\_.
13. The `tests` package is automatically \_\_\_\_\_\_ test modules.

### D. Найди и исправь ошибки (одна-две в каждом)

1. One of the test module in our project are not imported.
2. The tests are runned automatically after the module update.
3. The data setup should be do in `setUpClass`.
4. Tags facilitate to select tests on the command-line.
5. The decorator has no effect to methods.
6. I would like run only my tests on staging enviroment.
7. Yesterday the pipeline had failed because I had forgot to import the test file.
8. The test was failed after commiting the changes.

### E. Перепиши в пассиве (агент не нужен, если он не важен)

1. Odoo runs the tests when you install the module.
2. You should import every test module from `tests/__init__.py`.
3. The test runner will not run this test by default.
4. A savepoint manages each sub-transaction.
5. You have to select the tag explicitly.
6. Somebody tagged these tests as `slow` last year.

### F. Главное задание (за компьютером)

**F1. What am I doing wrong?”* Ответь ему по-английски: назови **две возможные причины** из текста (файл не импортирован в `tests/__init__.py`; класс унаследован от `unittest.TestCase` без тегов или тег `standard` убран) и объясни, как запустить только его тесты через `--test-tags`. Используй минимум **3 пассивные формы**, **should** и **must** в правильных значениях и **without + -ing**.

**F2. README-раздел «How to run the tests» (60–90 слов)** для своего модуля: где лежат тесты, какие у них теги, какие команды запускать. Проверь себя: нет ли **comma splice**, правильные ли артикли (*the module, a test, the tests*).

::: tip
Удобнее за компьютером.
:::

Следующий урок: [Общение с клиентом: письмо о релизе и окне техработ](/directions/english/lessons/clients-release-maintenance-window-email/).

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A.** (возможны варианты)

1. You should put them in a `tests` sub-package of your module; their names should start with `test_`.
2. It is not run.
3. Each test method is run in a sub-transaction managed by a savepoint (inside one transaction for the whole class).
4. Because it is done once for all test methods, which saves time when the database setup is significant.
5. The registry models and fields are not cleaned up; if a test modifies the registry, it should prepare the cleanup (`self.registry.reset_changes()`).
6. In `SingleTransactionCase` all methods run in the same transaction, which is rolled back only at the end of the last method; in `TransactionCase` each method is isolated by a savepoint.
7. `standard` and `at_install`.
8. Because `--test-tags` implies `--test-enable`.
9. Nothing: `tagged()` is a class decorator and has no effect on methods.
10. Because it does not inherit from `BaseCase`, so it has no default tags and is not included in the default test suite.

**B.** 1 F — Odoo uses Python’s **unittest** library. · 2 F — they **will not be run**. · 3 F — the cursor is closed **without committing**. · 4 T · 5 T · 6 F — values are additive: it runs tests with **any** of the tags. · 7 T · 8 F — tags **are** inherited.

**C.** 1 without committing · 2 facilitate · 3 prefixed with · 4 set up, once for all · 5 setup, significant · 6 has no effect on · 7 additive · 8 cleanup · 9 unambiguous · 10 provides support for · 11 deselect · 12 explicitly · 13 inspected for

**D.**

1. One of the test **modules** in our project **is** not imported.
2. The tests **are run** automatically after the module update.
3. The data setup should **be done** in `setUpClass`.
4. Tags **facilitate the selection of tests** / make it easier to select tests on the command line.
5. The decorator has no effect **on** methods.
6. I would like **to** run only my tests **on the staging environment** / **on staging**.
7. Yesterday the pipeline **failed** because I **forgot** to import the test file. (Past Simple — порядок и так ясен; *had forgotten* допустимо, но *had forgot* — неправильная форма: forget–forgot–**forgotten**.)
8. The test **failed** after **committing** the changes. (fail — без пассива; commi**tt**ing)

**E.**

1. The tests **are run** when the module **is installed**.
2. Every test module **should be imported** from `tests/__init__.py`.
3. This test **will not be run** by default.
4. Each sub-transaction **is managed** by a savepoint. (здесь агент нужен — *by a savepoint* несёт смысл)
5. The tag **has to be selected** explicitly.
6. These tests **were tagged** as `slow` last year.

**F1 — пример ответа (одна из возможных версий):**

*Hi! There are two common reasons. First, test modules must be imported from `tests/__init__.py`: if test\_*[*invoice.py*](http://invoice.py) *is not imported there, it will not be run at all. Second, check the base class. If your class inherits from a plain `unittest.TestCase`, it doesn’t get the default `standard` and `at_install` tags, so it is skipped. You should inherit from `TransactionCase` instead. To check it locally without running the whole suite, use `odoo-bin -u your_module --test-tags /your_module`. Let me know if it still isn’t picked up.*

</details>
