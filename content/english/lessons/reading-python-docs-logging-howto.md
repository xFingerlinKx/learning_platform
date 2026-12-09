---
title: 'Техническое чтение: Python docs «Logging HOWTO: When to use logging»'
slug: reading-python-docs-logging-howto
direction: english
module: week-6
order: 40
level: intermediate
kind: lesson
est_minutes: 30
summary: 'Техническое чтение: Python docs «Logging HOWTO: When to use logging». Оригинальный отрывок документации, словарь, вопросы и упражнения с ключами.'
outcomes:
- Сложные места — разбор на русском
- Грамматика документации
prerequisites: []
tags:
- english
- reading
- b1-b2
applies_to: []
sources:
- title: 'Python HOWTO: Logging — When to use logging'
  url: https://docs.python.org/3/howto/logging.html
lang: ru
status: published
updated: 2026-12-09
---

Читаем текст, который стоит за каждым разбором инцидента: официальный **Python Logging HOWTO**, раздел «*When to use logging*». В каждом модуле Odoo есть `_logger = logging.getLogger(__name__)` — здесь разбираем, как документация описывает уровни логов по-английски. Это готовый словарь для фраз вроде «*I checked the ERROR logs and found the root cause*». Время: 25–30 минут.

::: note
**План урока**. 1) читаем 5 отрывков (≈ 450 слов) с подчёркнутыми ключевыми выражениями, 2) разбор сложных мест на русском, 3) глоссарий — 14 выражений, 4) грамматика документации: Present Simple passive, Present Perfect vs Past Simple, условия без will, 5) упражнения A–D для самопроверки, 6) задание E — письменно.
:::

::: note
**Как читать**. Сначала прочитай каждый отрывок целиком, не останавливаясь на незнакомых словах. Потом второй раз — медленно, с глоссарием. Источник: [Python 3 documentation · Logging HOWTO · Basic Logging Tutorial](https://docs.python.org/3/howto/logging.html). Текст приведён дословно, с небольшими сокращениями.
:::

## Часть 1. Текст

### When to use logging

> **\[1\]** You can access logging functionality by creating a logger via `logger = logging.getLogger(__name__)`, and then calling the logger's `debug()`, `info()`, `warning()`, `error()` and `critical()` methods. <u>To determine</u> when to use logging, and to see which logger methods to use when, see the table below. It states, for each of a set of common tasks, the best tool to use for that task.

| Task you want to perform | The best tool for the task |
| --- | --- |
| Display console output for ordinary usage of a command line script or program | `print()` |
| Report events that occur during normal operation of a program (e.g. for status monitoring or <u>fault investigation</u>) | A logger's `info()` (or `debug()` method for very detailed output for <u>diagnostic</u> purposes) |
| <u>Issue a warning regarding</u> a particular runtime event | `warnings.warn()` in library code if the issue is <u>avoidable</u> and the client application should be modified to <u>eliminate</u> the warning. A logger's `warning()` method if there is nothing the client application can do about the situation, but the event should still <u>be noted</u> |
| Report an error regarding a particular runtime event | Raise an exception |
| Report <u>suppression</u> of an error without raising an exception (e.g. error handler in a long-running server process) | A logger's `error()`, `exception()` or `critical()` method <u>as appropriate</u> for the specific error and application domain |

### Levels

> **\[2\]** The logger methods <u>are named after</u> the level or severity of the events they are used to track. The standard levels and their applicability are described below (<u>in increasing order of</u> severity):

| Level | When it's used |
| --- | --- |
| `DEBUG` | Detailed information, typically <u>of interest</u> only when <u>diagnosing</u> problems. |
| `INFO` | Confirmation that things are working as expected. |
| `WARNING` | An indication that something unexpected happened, or <u>indicative of</u> some problem in the near future (e.g. 'disk space low'). The software is still working as expected. |
| `ERROR` | Due to a more serious problem, the software has not been able to perform some function. |
| `CRITICAL` | A serious error, indicating that the program itself may be unable to continue running. |

> **\[3\]** The default level is `WARNING`, which means that only events of this severity and higher will be tracked, <u>unless</u> the logging package is configured to do otherwise. Events that are tracked can be handled in different ways. The simplest way of handling tracked events is to print them to the console. Another common way is to write them to a disk file.

### A simple example

```python
import logging
logging.warning('Watch out!')  # will print a message to the console
logging.info('I told you so')  # will not print anything
```

> **\[4\]** If you type these lines into a script and run it, you'll see `WARNING:root:Watch out!` printed out on the console. The `INFO` message doesn't appear because the default level is `WARNING`. \[…\] In larger programs you'll usually want to control the logging configuration explicitly however — so for that reason as well as others, it's better to create loggers and call their methods.

### Logging to a file

```python
import logging
logger = logging.getLogger(__name__)
logging.basicConfig(filename='example.log', encoding='utf-8', level=logging.DEBUG)
logger.debug('This message should go to the log file')
logger.info('So should this')
logger.warning('And this, too')
```

> **\[5\]** This example also shows how you can set the logging level which acts as the <u>threshold</u> for tracking. In this case, because we set the threshold to `DEBUG`, all of the messages were printed. \[…\] If you run the above script several times, the messages from successive runs <u>are appended to</u> the file `example.log`. If you want each run to start <u>afresh</u>, not remembering the messages from earlier runs, you can specify the `filemode` argument \[…\]. The output will be the same as before, but the log file is no longer appended to, so the messages from earlier runs are lost.

## Часть 2. Сложные места — разбор на русском

**\[1\] which logger methods to use when**. Сжатый вопрос: «какие методы логгера использовать *в каком случае*». В конце стоит *when* без продолжения — так в английском можно спросить сразу о двух вещах: *who did what, which tool to use when*. В разговоре: *We need to agree on who deploys what*.

**\[1\] for each of a set of common tasks**. *a set of* = «набор». *each of* + существительное во множественном (*each of the tasks*), но глагол — в единственном: *Each of the tasks **has** a tool*. Та же ловушка, что у тебя с *one of*: **one of the tasks**, **each of the levels**.

**\[1\] issue a warning regarding a runtime event**. *issue* здесь глагол: «выдавать, выпускать» (*issue a warning, issue an invoice, issue a refund* — в Odoo ты это видишь постоянно). *regarding* = «касательно», без предлога после: *regarding the deadline*, не <s>regarding about</s>.

**\[1\] there is nothing the client application can do about the situation, but the event should still be noted**. *be noted* — «быть зафиксированным, отмеченным». Пассив с модальным: *should + be + V3*.

**\[1\] Report suppression of an error**. *suppress an error* — «подавить, проглотить ошибку» (поймали в `except` и не пробросили дальше). Тогда её обязательно нужно залогировать — иначе при разборе инцидента ты её не найдёшь. Знакомо по `except Exception: pass` в чужих модулях, правда?

**\[2\] The logger methods are named after the level**. *be named after* = «назван в честь / по». Предлог **after**, не *by* и не *from*: *The module is named after the client*.

**\[2\] WARNING — something unexpected happened**. Past Simple: событие уже произошло. А теперь **ERROR — the software has not been able to perform some function**. Present Perfect: важен *результат сейчас* — функция не выполнена, и это актуально в момент записи лога. Обрати внимание: **ни одного Past Perfect**. Носители используют Past Perfect только когда есть два момента в прошлом и один раньше другого. Это главная ловушка — смотри, как документация обходится без него.

**\[3\] unless the logging package is configured to do otherwise**. *unless* = *if not*, и после него — Present (здесь пассив *is configured*), никакого *will*. *to do otherwise* = «поступить иначе». Полезно клиенту: *We'll deploy on Friday unless you tell us otherwise*.

**\[4\] I told you so**. Шутка документации: «я же говорил». Фраза живая и разговорная, её часто услышишь в сериалах.

**\[4\] for that reason as well as others**. «по этой причине, а также по другим». *as well as* = «а также» — в середине фразы; *as well* = «тоже» — в конце.

**\[5\] the messages are appended to the file / the log file is no longer appended to**. Пассив с предлогом в конце: *append sth to the file* → *the file is appended to*. В английском предлог остаётся при глаголе даже в пассиве: *This issue must be looked into. The client should be replied to*.

## Часть 3. Глоссарий

| Выражение | Значение | Пример из рабочей практики |
| --- | --- | --- |
| **determine** when / whether / which | определить, выяснить | We need to determine whether the bug affects all companies. |
| (be) **of interest** (to sb) | представлять интерес | These logs are of interest only to the dev team. |
| **diagnose** a problem / **diagnostic** output | диагностировать / диагностический | It took me an hour to diagnose the problem. |
| **fault investigation** | расследование сбоя | We keep INFO logs for 30 days for fault investigation. |
| **issue** a warning / an invoice | выдать, выпустить | Odoo issues a warning if the product has no tax. |
| **regarding** sth | касательно (без about) | I have a question regarding the estimate. |
| **avoidable** / **eliminate** | которого можно избежать / устранить | The downtime was avoidable. We eliminated the bottleneck. |
| should **be noted** | должно быть отмечено | It should be noted that the fix requires a module update. |
| **suppress** an error / **suppression** | подавить (проглотить) ошибку | The cron suppressed the error, so nobody noticed it. |
| be **named after** | назван по / в честь | The log levels are named after their severity. |
| in **increasing** / decreasing **order of** | в порядке возрастания / убывания | Sort the tickets in decreasing order of priority. |
| (be) **indicative of** | указывать на, быть признаком | Slow queries are often indicative of a missing index. |
| a **threshold** | порог (spelling: thre**sh**old, одна h в середине) | We set the alert threshold to 90% disk usage. |
| **afresh** / **be appended to** | заново / дописываться в конец | New messages are appended to odoo.log. Let's start afresh. |

::: note
**Уже знакомые слова в тексте**: *severity* (неделя 2), *as appropriate* (неделя 2, текст «Dealing with Bugs»), *occur* (неделя 1). Найди их в тексте — хорошее повторение.
:::

## Часть 4. Грамматика документации

### 1. Правила — Present Simple (часто passive)

Документация описывает то, что верно всегда: *The default level **is** WARNING. Events that **are tracked** can **be handled**… The standard levels **are described** below*. Пассив = **am/is/are + V3**. Никакого will для правил: <s>The message will be always printed</s> → *The message is always printed*.

### 2. Past Simple vs Present Perfect — и где Past Perfect

| Время | Пример из текста | Почему |
| --- | --- | --- |
| Past Simple | something unexpected **happened**; we **set** the threshold, all of the messages **were printed** | событие в прошлом, по порядку |
| Present Perfect | the software **has not been able to** perform some function | результат важен сейчас |
| Past Perfect | — (в тексте нет!) | только если одно прошлое раньше другого |

Для инцидентов: *The server **went down** at 14:05. We **have** already **restored** it*. Past Perfect уместен только так: *When I opened the logs, the cron **had** already **failed** three times*. (сначала падения, потом я открыл логи).

### 3. Условия: if / unless + Present, will — только в главной части

*only events of this severity and higher **will be tracked**, unless the package **is configured** to do otherwise*. Это First Conditional из недели 5. А для постмортема — Third Conditional из урока про Conditionals 2 и 3:

```text
If we had logged the error, we would have found the root cause in minutes.
If the cron hadn't suppressed the exception, we would have noticed the problem on Monday.
```

## Часть 5. Упражнения для самопроверки

### A. Вопросы к тексту (ответь полными предложениями по-английски)

1. Which tool does the documentation recommend for ordinary console output of a command line script?
2. When should you use `debug()` instead of `info()`?
3. What is the difference between `warnings.warn()` and a logger's `warning()` method?
4. What should you do if you want to report an error regarding a runtime event?
5. Why is it important to log an error that you suppress in a long-running server process?
6. In what order are the levels described, and what is the default level?
7. Why doesn't the message 'I told you so' appear on the console?
8. What happens to the messages from earlier runs if you set `filemode='w'`?

### B. Вставь выражение из глоссария

*determine · of interest · diagnose · regarding · eliminate · be noted · suppressed · named after · indicative of · threshold*

1. DEBUG messages are usually \_\_\_ only to developers.
2. I have a few questions \_\_\_ the deployment plan.
3. It took us two hours to \_\_\_ the problem on the staging server.
4. The cron job \_\_\_ the exception, so the error never reached the logs.
5. A sudden increase in WARNING messages is often \_\_\_ a bigger problem.
6. We need to \_\_\_ whether the issue affects all users or only one company.
7. It should \_\_\_ that the module update will take about 20 minutes.
8. If disk usage goes above the \_\_\_, the monitoring system sends an alert.
9. The `warning()` method is \_\_\_ the WARNING level.
10. After the fix, we managed to \_\_\_ the warning completely.

### C. Найди и исправь ошибку (по одной в каждом предложении — типичные ловушки)

1. Yesterday I had checked the logs and found the root cause.
2. One of the log level is not enabled on production.
3. The message will not appear if the level will be WARNING.
4. I would like add more logging to this module.
5. Please explain me why the error is suppressed.
6. The error occured after we deployed the new version.
7. We need to discuss about the log retention policy.
8. The logs are of the interest only to our team.
9. The levels are named by their severity.
10. If we would have logged the error, we would have noticed it earlier.

### D. Переведи на английский

1. По умолчанию сообщения уровня INFO не выводятся.
2. Если ошибку проглотили, её нужно залогировать.
3. Медленные запросы часто указывают на отсутствующий индекс.
4. Мне нужно выяснить, затрагивает ли баг всех пользователей.
5. Если бы мы установили порог DEBUG, мы бы увидели эту ошибку вчера.

### E. Письменное задание

Джун в вашей команде спрашивает: «*Какой уровень логов использовать в нашем модуле Odoo — и почему вчера мы не нашли ошибку в логах*?» Напиши ему ответ на английском, **8–12 предложений**:

- объясни 3–4 уровня (*DEBUG / INFO / WARNING / ERROR*) своими словами — когда какой использовать в Odoo-модуле;
- минимум **2 предложения в пассиве** (*is printed, are appended to, should be noted*);
- одно предложение с **unless** + Present;
- **история инцидента** (3–4 предложения в Past Simple): что упало и почему в логах ничего не было (например, ошибку проглотили в `except` или уровень был ниже порога);
- минимум **1 Third Conditional** (*If we had…, we would have*…) и 1 совет во Second Conditional (*If I were you, I would*…);
- минимум **6 выражений из глоссария**.

Следи за ловушками: *one of the level**s***, *regarding* без about, *explain **to** me*, *would like **to***, артикли (*a logger, the root logger, the default level*; *Odoo* и *Python* — без артикля), орфография **occurred**, **threshold**, **severity**. Past Perfect — только если есть два прошлых момента.

B–D проверь сам по ключу ниже.

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A. Образцы ответов** (формулировки могут отличаться)

1. It recommends `print()`.
2. You should use `debug()` when you need very detailed output for diagnostic purposes.
3. `warnings.warn()` is used in library code if the issue is avoidable and the client application should be changed to eliminate the warning. A logger's `warning()` is used if the client can do nothing about it, but the event should still be noted.
4. You should raise an exception.
5. Because otherwise nobody will know that the error occurred, and it will be very hard to investigate the fault later.
6. They are described in increasing order of severity: DEBUG, INFO, WARNING, ERROR, CRITICAL. The default level is WARNING.
7. Because it is an INFO message and the default level is WARNING, so it is below the threshold.
8. The log file is no longer appended to (it is overwritten), so the messages from earlier runs are lost.

**B**.

1. of interest
2. regarding
3. diagnose
4. suppressed
5. indicative of
6. determine
7. be noted
8. threshold
9. named after
10. eliminate

**C**.

1. Yesterday I **checked** the logs and found the root cause. (Past Simple: события по порядку)
2. One of the log **levels** is not enabled on production. (one of + мн. число)
3. The message will not appear if the level **is** WARNING. (после if — Present)
4. I would like **to add** more logging to this module.
5. Please explain **to me** why the error is suppressed.
6. The error **occurred** after we deployed the new version. (две r)
7. We need to discuss the log retention policy. (discuss без about)
8. The logs are **of interest** only to our team. (без артикля)
9. The levels are named **after** their severity.
10. If we **had logged** the error, we would have noticed it earlier. (Third: had V3 в if-части, без would)

**D**.

1. By default, INFO messages are not printed (displayed).
2. If an error is suppressed, it should be logged.
3. Slow queries are often indicative of a missing index.
4. I need to determine whether the bug affects all users.
5. If we had set the threshold to DEBUG, we would have seen this error yesterday.

**E. Образец** (часть ответа):

*Use DEBUG for detailed information that is of interest only when you diagnose a problem. INFO is for normal events, for example when a cron job starts and finishes. Use WARNING when something unexpected happens but the module still works. ERROR means that Odoo has not been able to perform some function. On our production server the threshold is set to INFO, so DEBUG messages are not printed unless you change the log level. Yesterday the invoice cron failed, but we found nothing in odoo.log. It turned out that someone had wrapped the code in try/except and suppressed the exception. If we had logged the error, we would have found the root cause in five minutes. If I were you, I would always call \_logger.exception() in an except block*.

</details>
