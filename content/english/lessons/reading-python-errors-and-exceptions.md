---
title: 'Техническое чтение: Python Errors and Exceptions'
slug: reading-python-errors-and-exceptions
direction: english
module: week-1
order: 40
level: intermediate
kind: lesson
est_minutes: 30
summary: 'Техническое чтение: Python Errors and Exceptions. Оригинальный отрывок документации, словарь, вопросы и упражнения с ключами.'
outcomes:
- Зачем читать доку «грамматически»
- Текст (оригинал, без изменений)
- Словарь из текста (12 слов)
prerequisites: []
tags:
- english
- reading
- b1-b2
applies_to: []
sources:
- title: 'Python 3 documentation: Errors and Exceptions'
  url: https://docs.python.org/3/tutorial/errors.html
lang: ru
status: published
updated: 2026-12-09
---

Берём настоящий кусок официальной документации Python, раздел «8. Errors and Exceptions» ([https://docs.python.org/3/tutorial/errors.html](https://docs.python.org/3/tutorial/errors.html)). Тема близка каждому, кто чинит баги и читает трейсбеки. Задача не только понять текст (как работает try/except, разработчик и так знает), а заметить, КАК он написан: какие времена, артикли и конструкции использует документация. Это ровно то, что потом понадобится в письмах клиентам и на собеседовании. Время: 25–30 минут.

## Часть 1. Зачем читать доку «грамматически»

Документация почти целиком написана в Present Simple. Это прямое продолжение нашей темы недели: Present Simple описывает то, что верно всегда (общие факты, правила, поведение системы). Обрати внимание на три вещи:

1. **Present Simple для правил**: «The try statement works as follows», «If no exception occurs, the except clause is skipped». Не «is working», не «will work». Система ВСЕГДА так себя ведёт.
2. **В придаточных с if/when будущее НЕ ставится**: «If an exception occurs...» (а не «If an exception will occur»). Это ловушка для русскоязычных: «если возникнет» хочется перевести через will. Не надо.
3. **Пассив в Present Simple (is/are + V3)**: «is executed», «is skipped», «is passed on». Документация описывает, что ПРОИСХОДИТ с кодом, а не кто это делает. Пассив подробно будет в неделе 8, сейчас просто замечай его.

И артикли: впервые упоминаем «an exception» (какое-то, одно из многих), дальше «the exception» (то самое, о котором уже говорили). «The try clause», «the except clause» — с the, потому что в конструкции он один конкретный.

## Часть 2. Текст (оригинал, без изменений)

Прочитай сначала целиком, не заглядывая в словарь. Потом второй раз со словарём ниже.

> The try statement works as follows.
>
> - First, the try clause (the statement(s) between the try and except keywords) is executed.
> - If no exception occurs, the except clause is skipped and execution of the try statement is finished.
> - If an exception occurs during execution of the try clause, the rest of the clause is skipped. Then, if its type matches the exception named after the except keyword, the except clause is executed, and then execution continues after the try/except block.
> - If an exception occurs which does not match the exception named in the except clause, it is passed on to outer try statements; if no handler is found, it is an unhandled exception and execution stops with an error message.
>
> A try statement may have more than one except clause, to specify handlers for different exceptions. At most one handler will be executed. Handlers only handle exceptions that occur in the corresponding try clause, not in other handlers of the same try statement.
>
> \[...\]
>
> Exception can be used as a wildcard that catches (almost) everything. However, it is good practice to be as specific as possible with the types of exceptions that we intend to handle, and to allow any unexpected exceptions to propagate on.
>
> The most common pattern for handling Exception is to print or log the exception and then re-raise it (allowing a caller to handle the exception as well).
>
> \[...\]
>
> The use of the else clause is better than adding additional code to the try clause because it avoids accidentally catching an exception that wasn't raised by the code being protected by the try … except statement.

## Часть 3. Словарь из текста (12 слов)

| # | Слово | Перевод | Пример |
| --- | --- | --- | --- |
| 1 | clause | часть конструкции, блок (try clause, except clause). Также «пункт» в договоре. | a clause in the contract |
| 2 | execute / execution | выполнять / выполнение | The query is executed on the server. |
| 3 | occur | происходить, возникать (формальнее, чем happen) | The error occurs when the user saves the invoice. |
| 4 | skip | пропускать | The validation step is skipped for archived records. |
| 5 | match | совпадать, соответствовать | The domain doesn't match any records. |
| 6 | pass on (to) | передавать дальше | The exception is passed on to the caller. |
| 7 | outer | внешний (inner — внутренний) | An outer loop, an outer try statement. |
| 8 | handler / handle | обработчик / обрабатывать. Мы уже учили handle в [уроке 1](/directions/english/lessons/intro-my-job-and-team/). | I handle client requests. |
| 9 | corresponding | соответствующий | Each model has a corresponding view. |
| 10 | intend to | намереваться, собираться (формально) | We intend to deploy the fix on Friday. |
| 11 | propagate | распространяться, «всплывать» вверх по стеку | Let the error propagate to the top level. |
| 12 | re-raise | выбросить исключение повторно | Log the error and re-raise it. |

Бонус: **wildcard** — «джокер», то, что подходит под всё. И фраза «**it is good practice to**...» — «хорошей практикой считается...». Очень полезна в код-ревью и на собеседовании.

## Часть 4. Упражнения

### A. Понимание текста

Ответь на вопросы по-английски полными предложениями (по 1–2 предложения).

1. What happens to the except clause if no exception occurs?
2. What happens to the rest of the try clause when an exception occurs in it?
3. Where does an exception go if it doesn't match the except clause?
4. How many handlers can be executed in one try statement?
5. Why is it bad practice to catch Exception everywhere, according to the text?
6. What is the most common pattern for handling Exception?
7. Why is the else clause better than adding more code to the try clause?

### B. Present Simple или will?

Выбери правильный вариант (подсказка: часть 1, пункт 2).

1. If the server (returns / will return) a 500 error, the module logs it.
2. When the user (clicks / will click) Confirm, Odoo creates a delivery order.
3. I think the fix (solves / will solve) the problem, but QA needs to test it first.
4. The cron job (runs / is running) every night at 2 a.m.
5. If the client (approves / will approve) the estimate, we start on Monday.
6. Right now the migration (runs / is running) on the staging server, so please don't deploy anything.

### C. Артикли a / an / the / — (ноль)

Вставь, где нужно.

1. If \_\_\_ exception occurs, \_\_\_ rest of \_\_\_ try clause is skipped.
2. I found \_\_\_ bug in \_\_\_ invoicing module. \_\_\_ bug appears only for \_\_\_ multi-company setups.
3. \_\_\_ Python is \_\_\_ main language I use at \_\_\_ work.
4. Please send me \_\_\_ traceback from \_\_\_ server log.
5. It is \_\_\_ good practice to write \_\_\_ tests before \_\_\_ deployment.

### D. Найди и исправь ошибку

По одной в каждом предложении.

1. One of the most common error in Odoo is a missing access right.
2. When I opened the log, I saw that the server had crashed at 3 a.m., and I had restarted it immediately.
3. I would to ask you a few questions about the requirements.
4. The exception is passed on the outer try statement.
5. Handlers only handle exceptions that occurs in the try clause.
6. We intend deploying the fix tomorrow.

### E. Перевод на английский

Используй слова из словаря.

1. Ошибка возникает, только когда пользователь импортирует большой файл.
2. Если исключение не обработано, оно передаётся вызывающему коду.
3. Хорошей практикой считается логировать ошибку и выбрасывать её повторно.
4. Мы собираемся исправить этот баг до конца спринта.
5. Этот шаг пропускается для архивных записей.

## Часть 5. Письменное задание (лучше за компьютером)

Представь, что новый джуниор в команде спрашивает тебя: «How should I handle errors in Odoo code?» Напиши ему ответ на 6–8 предложений по-английски. Используй минимум 5 слов из словаря (occur, handle, propagate, re-raise, it is good practice to...). Можно упомянуть UserError и ValidationError, logging, и почему не стоит писать голый except. Пиши в Present Simple для общих правил и следи за артиклями.

B и C проверь сам по ключу ниже.

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**B**.

1. returns (if + Present Simple)
2. clicks (when + Present Simple)
3. will solve (это не if-придаточное, а мнение о будущем: I think ... will)
4. runs (расписание, регулярное действие)
5. approves (if + Present Simple, хотя смысл будущий)
6. is running (прямо сейчас, временно)

**C**.

1. an exception, the rest, the try clause
2. a bug, the invoicing module, The bug, — multi-company setups (мн. число в общем смысле, без артикля)
3. — Python (без артикля перед названием языка, как «English is...»), the main language, — work (at work, устойчивое выражение)
4. the traceback, the server log
5. — good practice (it is good practice to: practice тут неисчисляемое; «a good practice» тоже встречается, но в тексте доки именно без артикля), — tests, — deployment (в общем смысле; «the deployment» если про конкретный)

</details>
