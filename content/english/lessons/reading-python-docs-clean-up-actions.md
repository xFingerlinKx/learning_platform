---
title: 'Техническое чтение: Python docs «Clean-up Actions»'
slug: reading-python-docs-clean-up-actions
direction: english
module: week-4
order: 40
level: intermediate
kind: lesson
est_minutes: 30
summary: 'Техническое чтение: Python docs «Clean-up Actions». Оригинальный отрывок документации, словарь, вопросы и упражнения с ключами.'
outcomes:
- Глоссарий (12 слов)
- Языковой фокус
prerequisites: []
tags:
- english
- reading
- b1-b2
applies_to: []
sources:
- title: 'Python Tutorial: Errors and Exceptions (8.7–8.8)'
  url: https://docs.python.org/3/tutorial/errors.html
lang: ru
status: published
updated: 2026-12-09
---

Снова настоящая документация Python. Начало главы «8. Errors and Exceptions» (`try` / `except` / `else`, `re-raise`) разобрано в предыдущем чтении, поэтому идём дальше по той же главе: разделы **8.7 Defining Clean-up Actions** и **8.8 Predefined Clean-up Actions**. Это `finally` и оператор `with`. Ими пользуются почти каждый день: закрыть файл при импорте CSV в Odoo, отпустить курсор, не оставить лог открытым на продакшене. Бонус к теме будущего времени: в доке часто встречается *will execute* — и это не «решил сейчас», а гарантия правила. Время: 25–30 минут.

::: note
**План урока**. 1) читаем отрывок два раза (сначала бегло, потом внимательно), 2) глоссарий из 12 новых слов, 3) языковой фокус: *will* в доке, артикли, *whether or not / regardless of*, *useful for + -ing*, 4) упражнения A–D для самопроверки, 5) письменное задание E: объясни junior-коллеге, зачем нужен `with`.
:::

## Часть 1. Текст

Источник: Python 3 documentation, The Python Tutorial, «8. Errors and Exceptions», разделы 8.7 и 8.8 — [docs.python.org/3/tutorial/errors.html](https://docs.python.org/3/tutorial/errors.html#defining-clean-up-actions). Цитирую дословно, с лёгким сокращением двух примечаний про PEP 765 и чуть укороченным traceback в примере `divide` (абзацы пронумеровал я).

::: note
**Как читать**. 1-й раз — бегло, не останавливаясь: пойми, о чём каждый абзац, и посмотри на код и вывод. 2-й раз — медленно, с глоссарием из части 2. Подчёркнутые места — грамматика из части 3: артикли, *will*, *whether or not*.
:::

### 8.7. Defining Clean-up Actions

> **\[1\]** The `try` statement has another optional clause which is intended to define <u>clean-up actions</u> that must be executed <u>under all circumstances</u>. For example:

```python
>>> try:
...     raise KeyboardInterrupt
... finally:
...     print('Goodbye, world!')
...
Goodbye, world!
Traceback (most recent call last):
  File "<stdin>", line 2, in <module>
    raise KeyboardInterrupt
KeyboardInterrupt
```

> **\[2\]** If <u>a `finally` clause</u> is present, <u>the `finally` clause will execute</u> as the last task before the `try` statement completes. The `finally` clause runs <u>whether or not</u> the `try` statement produces an exception. The following points discuss more complex cases when an exception occurs:
>
> - If an exception occurs during execution of the `try` clause, the exception may be handled by an `except` clause. If the exception is not handled by an `except` clause, the exception is re-raised after the `finally` clause has been executed.
> - An exception could occur during execution of an `except` or `else` clause. Again, the exception is re-raised after the `finally` clause has been executed.
> - If the `finally` clause executes a `break`, `continue` or `return` statement, exceptions are not re-raised. This can be confusing and is therefore <u>discouraged</u>.
> - If the `try` statement reaches a `break`, `continue` or `return` statement, the `finally` clause will execute <u>just prior to</u> the `break`, `continue` or `return` statement's execution.
> - If a `finally` clause includes a `return` statement, <u>the returned value will be</u> the one from the `finally` clause's `return` statement, not the value from the `try` clause's `return` statement. This can be confusing and is therefore discouraged.

> **\[3\]** For example:

```python
>>> def bool_return():
...     try:
...         return True
...     finally:
...         return False
...
>>> bool_return()
False
```

> **\[4\]** A more complicated example:

```python
>>> def divide(x, y):
...     try:
...         result = x / y
...     except ZeroDivisionError:
...         print("division by zero!")
...     else:
...         print("result is", result)
...     finally:
...         print("executing finally clause")
...
>>> divide(2, 1)
result is 2.0
executing finally clause
>>> divide(2, 0)
division by zero!
executing finally clause
>>> divide("2", "1")
executing finally clause
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
    divide("2", "1")
TypeError: unsupported operand type(s) for /: 'str' and 'str'
```

> **\[5\]** As you can see, the `finally` clause is executed <u>in any event</u>. The `TypeError` raised by dividing two strings is not handled by the `except` clause and therefore re-raised after the `finally` clause has been executed.

> **\[6\]** In real world applications, the `finally` clause is <u>useful for releasing</u> external resources (such as files or network connections), <u>regardless of whether</u> the use of the resource was successful.

### 8.8. Predefined Clean-up Actions

> **\[7\]** Some objects define standard clean-up actions <u>to be undertaken</u> when the object is no longer needed, regardless of whether or not the operation using the object succeeded or failed. Look at the following example, which tries to open a file and print its contents to the screen.

```python
for line in open("myfile.txt"):
    print(line, end="")
```

> **\[8\]** The problem with this code is that it <u>leaves the file open</u> for an indeterminate amount of time after this part of the code has finished executing. This is not an issue in simple scripts, but can be a problem for larger applications. The `with` statement allows objects like files to be used in a way that <u>ensures</u> they are always cleaned up <u>promptly and correctly</u>.

```python
with open("myfile.txt") as f:
    for line in f:
        print(line, end="")
```

> **\[9\]** After the statement is executed, the file `f` is always closed, even if <u>a problem was encountered</u> while processing the lines. Objects which, like files, provide predefined clean-up actions will indicate this in their documentation.

::: tip
**Связь с Odoo**. Ровно это ты делаешь, когда читаешь CSV для импорта партнёров, пишешь лог деплоя или работаешь с внешним API. Открыл ресурс — обязан его отпустить, даже если в середине строки вылетел `ValueError`. В современном Python для файлов это почти всегда `with open(...) as f`, а не ручной `f.close()` в конце (его легко забыть, если посередине `raise`).
:::

## Часть 2. Глоссарий (12 слов)

Слова, которые ты уже знаешь с недели 1, здесь специально не считаются новыми: *clause, execute, occur, intend to, re-raise, handle*. Они просто снова встречаются в тексте — опирайся на них.

| # | Слово | Значение и заметки | Пример |
| --- | --- | --- | --- |
| 1 | **a clean-up action** · **clean up** | завершающее действие, «уборка» после работы: закрыть файл, отпустить соединение. В доке существительное часто через дефис: *clean-up actions*. Глагол: *clean up* / *be cleaned up*. | *The `finally` clause defines **a clean-up action**: we close the cursor even if the query fails*. |
| 2 | **under all circumstances** · **in any event** | при любых обстоятельствах / в любом случае. В этом тексте это синонимы. Произношение: circumstance \[ˈsɜːkəmstəns\]. | *The `finally` clause runs **under all circumstances**. As you can see, it is executed **in any event***. |
| 3 | **whether or not** | независимо от того, … или нет. Можно короче: *whether the try statement produces an exception*. На неделе 3 ты уже видел *test whether or not* — та же конструкция, новый контекст. | *The `finally` clause runs **whether or not** the try statement produces an exception*. |
| 4 | **just prior to** | непосредственно перед. Более формально, чем *just before*. Предлог только **to** (не *prior of*). | *The `finally` clause will execute **just prior to** the `return` statement*. |
| 5 | **be discouraged** | не рекомендуется, от этого отговаривают. Это не запрет (`must not`), а сильный совет «лучше не делай — будет путаница». | *Returning from a `finally` clause is **discouraged** because it can be confusing*. |
| 6 | **release** (a resource) | освободить ресурс: файл, соединение, курсор. Существительное то же: *a release* в другом значении («релиз»), его ты уже знаешь с недели 2 — здесь глагол про ресурсы. | *We need to **release** the database cursor after the import, even if it fails*. |
| 7 | **regardless of** | независимо от. Часто: *regardless of whether*…. Предлог только **of**. | *Close the file **regardless of** whether the import was successful*. |
| 8 | **predefined** | заранее определённый, уже встроенный в объект. Произношение: \[ˌpriːdɪˈfaɪnd\]. | *Files provide **predefined** clean-up actions: they close themselves in a `with` block*. |
| 9 | **be undertaken** | быть предпринятым / выполненным. Очень «доковский», формальный глагол. Active: *undertake an action*. | *Some objects define standard clean-up actions **to be undertaken** when the object is no longer needed*. |
| 10 | **leave** (sth open) | оставлять в каком-то состоянии. В тексте: *it leaves the file open*. Не путай с *leave the call* из урока про созвоны («выйти с созвона») — тот же глагол, другой контекст. | *Don't **leave** the log file **open** after the script has finished*. |
| 11 | **promptly** | сразу, без задержки. Произношение: \[ˈprɒmptli\]. Часто в паре: *promptly and correctly*. | *The `with` statement ensures the file is closed **promptly***. |
| 12 | **encounter** (a problem) | столкнуться с проблемой. Произношение: \[ɪnˈkaʊntə\]. Чаще в пассиве в доках: *a problem was encountered*. | *The file is always closed, even if a problem is **encountered** while processing the lines*. |

Ещё два полезных куска, которые не входят в дюжину на заучивание, но стоят пометки: *ensure* (гарантировать, обеспечить: *ensures they are always cleaned up*) и *an indeterminate amount of time* (неопределённо долго).

## Часть 3. Языковой фокус

### 3.1. will в документации — четвёртое значение, не план

В [уроке 23](/directions/english/lessons/grammar-future-will-going-to/) *will* был: решение сейчас, обещание, прогноз-мнение. В доке появляется ещё одно, очень частое значение: **гарантированный результат правила или выполнения кода**. Это не «я сейчас решил» и не *going to* (заранее запланировали).

- *If a `finally` clause is present, the `finally` clause **will execute** as the last task*… — так будет всегда, это устройство языка.
- *The returned value **will be** the one from the `finally` clause*.
- Это то же *will*, что ты уже видел в предыдущем чтении документации: *This will print 5*. На код-ревью так и говорят: *This will leave the file open if the import fails. The cursor will be released in any event*.

Важный нюанс к правилу «после *if / when / as soon as* нет will». Запрет только **внутри** придаточного:

| ✅ | ❌ |
| --- | --- |
| ***If** a `finally` clause **is** present, it **will execute***… | *If a `finally` clause **will be** present*… |
| ***If** an exception **occurs**, it may be handled*… | *If an exception **will occur***… |
| *after this part of the code **has finished** executing* | *after the code **will finish*** |

В главном предложении *will* как раз уместен: условие в Present Simple, результат правила — *will*.

### 3.2. Артикли в этом тексте

| В доке | Почему |
| --- | --- |
| ***a** `finally` clause* | один из возможных clauses, первый раз / «если такой есть» |
| ***the** `finally` clause* | уже понятно, о каком: тот, который присутствует |
| ***the** `try` statement* | конкретная конструкция, о которой речь во всей главе |
| ***an** exception* → ***the** exception* | сначала какая-то, потом та самая |
| ***a** more complicated example* | один из примеров, впервые |
| — *files or network connections* | мн. число в общем смысле, «файлы как класс» |
| ***a** file* → ***the** file `f`* | сначала любой файл, потом уже этот, с именем `f` |
| — *Python* | имя языка, без артикля |

::: warning
**Ловушка** ***one of***. *one of the most important **clean-up actions***, *one of the optional **clauses*** — после *one of the* всегда мн. число. Не *one of the most important clean-up action*.
:::

### 3.3. Present Simple, пассив и одно законное Perfect

- Правило «всегда так» — Present Simple или Present Simple Passive: *The `finally` clause **runs** whether or not*… *The `finally` clause **is executed** in any event*. *The exception **is re-raised***. Не Past Simple (*was executed*) и не Past Perfect: это не рассказ о вчерашнем баге, а устройство языка.
- *after the `finally` clause **has been executed*** — вот здесь Present Perfect уместен: к моменту повторного raise действие already done. Это не та ловушка с лишним Past Perfect (*the last movie I had watched*). Past Perfect здесь был бы ошибкой: нет двух точек в прошлом рассказе.
- **useful for + -ing**: *useful for **releasing** external resources*. Не *useful to release* в этом значении (хотя *useful to + человек* бывает: *This example is useful to beginners*).
- **regardless of whether** и **whether or not** — два способа сказать «независимо от того, … или нет». Предлог у первого только *of*.
- Сокращённый пассив, как в предыдущем чтении документации: *the TypeError **raised** by dividing two strings* = *the TypeError that is/was raised*.

### 3.4. Предлоги из текста

| ❌ Частая калька | ✅ Как в доке / как говорят |
| --- | --- |
| prior of the return | **prior to** the return |
| regardless from / regardless whether | **regardless of** whether |
| useful for release / useful to releasing | useful for **releasing** |
| under all conditions (можно, но в тексте не так) | **under all circumstances** · **in any event** |
| leave the file opened | leave the file **open** (прилагательное, не opened) |
| encounter with a problem | **encounter a problem** (без with) |

## Часть 4. Упражнения для самопроверки

### A. Вопросы по тексту (ответь коротко по-английски)

1. What is a `finally` clause intended to define? (абз. 1)
2. In the first example, what is printed, and is the `KeyboardInterrupt` still raised? (абз. 1)
3. Does the `finally` clause run only when an exception occurs? (абз. 2, 5)
4. If an exception is not handled by an `except` clause, when is it re-raised? (абз. 2)
5. In `bool_return()`, why is the result `False`, not `True`? Is this pattern recommended? (абз. 2–3)
6. In `divide("2", "1")`, what is printed, and why is there still a traceback? (абз. 4–5)
7. In real world applications, what is the `finally` clause useful for? (абз. 6)
8. What is the problem with `for line in open("myfile.txt")`, and how does `with` fix it? (абз. 8–9)

### B. Артикли: a / an / the / — (впиши)

Мини-комментарий к код-ревью. Помни три вопроса: исчисляемое в ед. числе не бывает «голым»; понятно, какой именно — `the`; первый раз / один из — `a/an`.

> If (1) \_\_\_ exception occurs during (2) \_\_\_ CSV import, we still need to close (3) \_\_\_ file. (4) \_\_\_ `finally` clause is useful for releasing (5) \_\_\_ external resources, such as (6) \_\_\_ files or network connections. (7) \_\_\_ `with` statement is (8) \_\_\_ better option: it ensures that (9) \_\_\_ file is always closed. This is one of (10) \_\_\_ most important (11) \_\_\_ (clean-up action / clean-up actions) in Python, and it can save you (12) \_\_\_ hour of debugging on (13) \_\_\_ production server. I would like to rewrite this method before we deploy.

### C. Вставь слово из глоссария (в нужной форме)

*clean-up · under all circumstances · whether or not · just prior to · discouraged · release · regardless of · predefined · be undertaken · leave · promptly · encounter*

1. Close the cursor \_\_\_ the import succeeds or fails.
2. A `finally` clause runs \_\_\_: even if the method returns early or raises.
3. Don't \_\_\_ the log file open after the script has finished.
4. Returning from a `finally` clause is \_\_\_ because the value from `try` is ignored.
5. The `finally` clause will execute \_\_\_ the `return` statement.
6. We must \_\_\_ the database connection after the cron job, even if it fails.
7. Files have \_\_\_ clean-up actions, so `with open(...)` closes them for you.
8. The file is always closed, even if a problem is \_\_\_ while processing the rows.
9. The `with` statement ensures the file is cleaned up \_\_\_ and correctly.
10. Standard clean-up actions are \_\_\_ when the object is no longer needed.
11. This is a typical \_\_\_ action: close the file, then release the cursor.
12. We close the file \_\_\_ whether the import was successful.

### D. Что напечатается и что вернётся?

```python
def import_csv(path, fail=False):
    try:
        print("opening", path)
        if fail:
            raise ValueError("bad row")
        print("imported")
        return "ok"
    except ValueError:
        print("bad row, skipped")
        return "failed"
    finally:
        print("closing the file")
```

Для каждого вызова напиши по-английски: what is printed, and what is returned? (Помни: `finally` выполняется even if there is a `return` in `try` or `except` — just prior to leaving the function.)

1. `import_csv("partners.csv")`
2. `import_csv("partners.csv", fail=True)`

```python
def load_and_return(path):
    try:
        return "data"
    finally:
        return "cleaned"
```

3. What does `load_and_return("x")` return, and why? Is this pattern discouraged?
4. Rewrite this snippet with `with`. One sentence in English: why is the rewrite better?

```python
f = open("invoice_import.csv")
for line in f:
    print(line, end="")
```

## Часть 5. Письменное задание

::: note
Удобнее за компьютером. A–D проверь сам по ключам ниже.
:::

### E. Объясни junior-коллеге, зачем нужен with (6–8 предложений)

Ситуация: на код-ревью ты видишь в модуле импорта партнёров в Odoo такой метод:

```python
def import_partners(path):
    f = open(path)
    for line in f:
        if not line.strip():
            raise ValueError("empty line")
        # create a partner from the line...
```

Напиши комментарий к pull request (или сообщение в Slack) junior-разработчику: в чём проблема, что может произойти на продакшене, как исправить через `with` (или через `try` / `finally`, если хочешь показать оба варианта) и почему это важно. Можешь закончить фразой о том, как ты бы проверил фикс.

**Требования**: минимум 4 слова из глоссария (например, *leave, release, regardless of, promptly, encounter, clean-up, whether or not, under all circumstances*); минимум одно *one of the … + мн. число*; одно *will* для гарантированного результата кода (*This will leave the file open*… / *The file will be closed*…); артикли — осознанно: сначала *a*, потом *the*.

**Чек-лист перед отправкой**: нет Past Perfect без второго, более раннего прошлого действия · правило → Present Simple (*the file is closed*, *the clause runs*), не *was* / не *had been* · *If the import fails*…, а не *If the import will fail*… · *one of the most common mistakes* · *I would like to*, а не *I would to* · *leave the file open*, не *opened* · *regardless of whether*, не *regardless from* · орфография: *successful, encounter, release, occurred, environment*.

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A**. (возможны другие формулировки)

1. It is intended to define clean-up actions that must be executed under all circumstances.
2. It prints `Goodbye, world!`, and yes — the `KeyboardInterrupt` is still raised (after the `finally` clause has been executed).
3. No. It runs whether or not the `try` statement produces an exception / it is executed in any event.
4. It is re-raised after the `finally` clause has been executed.
5. Because if a `finally` clause includes a `return`, the returned value is the one from `finally`, not from `try`. This pattern is discouraged (it can be confusing).
6. It prints `executing finally clause`. There is still a traceback because the `TypeError` is not handled by the `except` clause (which only catches `ZeroDivisionError`) and is therefore re-raised after `finally`.
7. It is useful for releasing external resources (such as files or network connections), regardless of whether the use of the resource was successful.
8. The code leaves the file open for an indeterminate amount of time after that part has finished executing. `with` ensures the file is always cleaned up promptly and correctly, even if a problem was encountered while processing the lines.

**B**.

1. an (exception — гласный звук)
2. the (конкретный импорт, о котором речь)
3. the (тот файл, который открыли)
4. A / The (конструкция языка; оба допустимы, в доке чаще *a finally clause* при первом «если такая есть», *the finally clause* когда уже говорим о ней)
5. — (external resources — мн. число в общем смысле)
6. — (files or network connections — мн. число в общем смысле)
7. The (конструкция `with`, она одна в языке)
8. a (один из вариантов, лучше другого)
9. the (тот самый файл)
10. the (*one of the most*…)
11. clean-up actions (после *one of the* — мн. число!)
12. an (hour — h не читается, \[aʊə\])
13. the / a (*the production server* — «наш, тот самый»; *a production server* — «какой-то продакшен» тоже допустимо)

**C**.

1. whether or not
2. under all circumstances
3. leave
4. discouraged
5. just prior to
6. release
7. predefined
8. encountered
9. promptly
10. undertaken (или *are undertaken* — форма already in the sentence as "are \_\_\_")
11. clean-up
12. regardless of

**D**.

1. Printed: `opening partners.csv` / `imported` / `closing the file`. Returned: `"ok"`. (`finally` still runs after the successful import, just prior to the `return`.)
2. Printed: `opening partners.csv` / `bad row, skipped` / `closing the file`. Returned: `"failed"`. (`finally` still runs after the `except` clause.)
3. It returns `"cleaned"`, not `"data"`, because the returned value is the one from the `finally` clause's `return`. Yes, this pattern is discouraged.
4. Suggested rewrite:

```python
with open("invoice_import.csv") as f:
    for line in f:
        print(line, end="")
```

The file is always closed promptly and correctly, even if a problem is encountered while processing the lines. (Другая допустимая формулировка: it doesn't leave the file open for an indeterminate amount of time.)

</details>
