---
title: 'Грамматика: Passive voice (страдательный залог)'
slug: grammar-passive-voice
direction: english
module: week-8
order: 20
level: intermediate
kind: lesson
est_minutes: 30
summary: 'Грамматика: Passive voice во всех временах, by и with, ловушки и пассив в документации и отчётах клиенту. Упражнения с ключами.'
outcomes:
- 'Формула: be + V3'
- by vs with
- Пассив в документации и в отчётах
- A. Поставь глагол в правильную форму пассива (12)
prerequisites: []
tags:
- english
- grammar
- b1-b2
applies_to: []
sources: []
status: published
updated: 2026-12-20
lang: ru
---

Формат урока — грамматика, и тема недели — **пассивный залог (Passive voice)**. Ты уже видел его в доках Odoo ([урок технического чтения](/directions/english/lessons/reading-odoo-docs-recordsets-field-access-cache/)) (*is performed through, must be read*): сегодня разбираем его целиком, во всех временах, с ловушками и примерами из твоей работы.

Время: теория (части 1–6) — около 12 минут, упражнения A–D — около 12, задание E (10 своих предложений) — 10 минут за компьютером.

::: note
**План.** 1) зачем нужен пассив, 2) формула be + V3 во всех временах, 3) вопросы и отрицания, 4) *by* vs *with*, 5) ловушки (непереходные глаголы, *consist of*, Past Perfect, *one of*…), 6) пассив в документации и отчётах клиенту, 7) упражнения A–E.
:::

## Часть 1. Зачем нужен пассив

В активе в центре **кто** делает: *Someone deleted the records.* В пассиве в центре **что** произошло с объектом: *The records **were deleted**.* Исполнитель уходит на второй план или исчезает совсем.

Когда пассив — правильный выбор:

| Ситуация | Пример |
| --- | --- |
| Исполнитель **неизвестен** | *The file **was deleted** last night.* (кто — неизвестно) |
| Исполнитель **неважен или очевиден** | *Backups **are created** every night at 2 a.m.* |
| **Документация** (правила, поведение системы) | *This method **is called** when a record **is created**.* |
| **Отчёт клиенту** — важен результат | *The fix **has been deployed** to production.* |
| **Не обвинять** человека | *A wrong price **was entered** for this product.* (вместо *You entered a wrong price*) |

::: warning
**Когда пассив НЕ нужен.** На собеседовании, когда рассказываешь о своих достижениях, говори активом: *I **found** the root cause and **fixed** it* — а не *The bug was fixed*. Пассив прячет тебя, а интервьюеру важно, что сделал именно ты. И не превращай каждое предложение в пассив: текст становится тяжёлым и бюрократичным.
:::

## Часть 2. Формула: be + V3

Главное правило: **время показывает только глагол be**, а смысловой глагол всегда стоит в третьей форме (V3, past participle). Выучи *be* во всех временах — и ты знаешь весь пассив.

| Время | Формула | Пример из твоей работы |
| --- | --- | --- |
| Present Simple | **am / is / are + V3** | *Invoices **are generated** automatically every night.* |
| Present Continuous | **am / is / are being + V3** | *The server **is being updated** right now — please wait.* |
| Past Simple | **was / were + V3** | *The module **was installed** yesterday.* |
| Past Continuous | **was / were being + V3** | *The database **was being backed up** when the server crashed.* |
| Present Perfect | **has / have been + V3** | *The fix **has been deployed** to production.* |
| Past Perfect | **had been + V3** | *The data **had already been migrated** before the client changed the requirements.* |
| Future (will) | **will be + V3** | *You **will be notified** by email.* |
| going to | **am / is / are going to be + V3** | *The old endpoint **is going to be removed** in the next release.* |
| Модальные | **can / must / should / might be + V3** | *This field **must be filled in** before you confirm the order.* |
| Модальные о прошлом | **should / could / must have been + V3** | *The script **should have been tested** on a copy of the database.* |

::: note
**Связь с прошлыми неделями.** Логика времён та же, что в активе. *Has been deployed* — результат сейчас (неделя 2: Present Perfect). *Was deployed yesterday* — точное время в прошлом, значит Past Simple. **Had been + V3** — только когда в прошлом есть **два момента** и нужно показать, что одно случилось раньше другого (твоя постоянная ловушка — Past Perfect «для солидности»). *Should have been tested* — неделя 7: modal + have + V3, только в пассиве.
:::

## Часть 3. Вопросы и отрицания

Всё делает первый вспомогательный глагол — *do / does / did* в пассиве **не нужны**.

| Тип | Пример |
| --- | --- |
| Отрицание | *The ticket **wasn't assigned** to anyone.* / *The invoice **hasn't been sent** yet.* / *This file **must not be edited** manually.* |
| Вопрос да/нет | ***Has** the fix **been deployed**?* / ***Is** the new version **being tested**?* / ***Will** I **be notified**?* |
| Вопрос с вопросительным словом | *When **was** the module **installed**?* / *Why **wasn't** the client **informed**?* |
| Вопрос с предлогом в конце | *Who **was** this ticket **assigned to**?* (предлог остаётся при глаголе) |

## Часть 4. by vs with

- **by** + **кто** (исполнитель): *The bug was reported **by the client**.* / *The PR was reviewed **by the team lead**.*
- **with** + **чем** (инструмент): *The data was imported **with a script**.* / *The table was created **with a migration**.*
- Чаще всего исполнителя **не указывают вообще**. *by someone, by people, by them* — просто убери: *The server was restarted* (а не *was restarted by someone*).

## Часть 5. Ловушки

**5.1. Непереходные глаголы не бывают в пассиве.** У них нет объекта, поэтому «сделать что-то с ним» нельзя: *happen, occur, appear, disappear, arrive, exist, fail* (в значении «не сработать»).

| ❌ Неправильно | ✅ Правильно |
| --- | --- |
| *The error **was occurred** after the update.* | *The error **occurred** after the update.* |
| *What **was happened** with the server?* | *What **happened to** the server?* |
| *The import **was failed**.* | *The import **failed**.* |

**5.2. consist of — только актив.** *The module **consists of** three models* (не *is consisted of*). Если хочешь пассив — *is made up of / is composed of*.

**5.3. Не теряй be или V3.**

| ❌ | ✅ | Почему |
| --- | --- | --- |
| *The bug **fixed** yesterday.* | *The bug **was fixed** yesterday.* | без *be* это актив: «баг сам починил» |
| *The ticket was **assign** to me.* | *The ticket was **assigned** to me.* | нужна V3 |
| *The task **has done**.* | *The task **has been done**.* | *has done* — актив («задача сделала») |
| *The new version **is testing** on staging.* | *The new version **is being tested** on staging.* | версия не тестирует, её тестируют |

**5.4. Past Perfect «для солидности».** *The fix **had been deployed** yesterday* ❌ → *The fix **was deployed** yesterday* ✅. Один момент в прошлом = Past Simple.

**5.5. one of + множественное число, но глагол — единственное.** *One of the **records was** deleted by the cron* (не *were*). Подлежащее — *one*.

**5.6. Два объекта: человек — в подлежащее.** *They gave **me** access* → ***I was given** access to the repository.* Так же: *I was told, I was asked, I was sent the file, I was offered the job.* Вариант *Access was given to me* грамматически возможен, но звучит неестественно.

**5.7. would like + объект + to be + V3** (твоя ловушка с *would like*): *I would like **the report to be sent** every Monday* (не *I would like that the report is sent*).

**5.8. Орфография V3.** *write → written, choose → chosen, hide → hidden, forbid → forbidden, stop → stopped, plan → planned, commit → committed, refer → referred, apply → applied, copy → copied*, но *deploy → deployed, delay → delayed* (гласная + y — не меняется).

## Часть 6. Пассив в документации и в отчётах

Документация Python и Odoo почти вся написана пассивом в Present Simple: так описывают **поведение системы**, а не действия людей. Пример docstring, как ты сам мог бы написать:

```py
def action_confirm(self):
    """Confirm the sale order.

    This method is called when the user clicks "Confirm".
    A delivery order is created and the products are reserved.
    The order cannot be confirmed if no lines are added.
    """
```

Ещё обороты, которые постоянно встречаются в доках и в рабочих чатах:

- *be supposed to* = «должно по плану/по идее»: *The cron **is supposed to run** every hour, but it doesn't.*
- *need to be + V3*: *The view **needs to be updated** after the upgrade.*
- *It is recommended to…*: ***It is recommended to** run the tests before every deployment.*
- *get + V3* — разговорный пассив, часто о неприятном: *The record **got deleted** somehow.*

А вот так пассив работает в статус-письме клиенту — обрати внимание на Present Simple после *once* (неделя 4):

::: note
*Hi Laura,*

*Quick update on the stock reservation issue. The root cause **has been found**: one of the automated actions **was triggered** twice. The fix **has been deployed** to staging and **is being tested** by our QA team right now. Once it **is approved**, it **will be released** to production — most likely on Thursday. No data **was lost**.*

*Best regards,*  
*Alex*
:::

(Laura — вымышленный клиент из урока 10.12.)

## Упражнения

### A. Поставь глагол в правильную форму пассива (12)

1. Our backups \_\_\_ (create) every night at 2 a.m.
2. Right now the new version \_\_\_ (test) on staging.
3. The bug \_\_\_ (report) by the client last Friday.
4. Good news: the fix \_\_\_ already \_\_\_ (deploy) to production.
5. The invoice \_\_\_ (not / send) yet.
6. You \_\_\_ (notify) by email when the export is ready.
7. This field must \_\_\_ (fill in) before you confirm the order.
8. When I joined the project, the database \_\_\_ already \_\_\_ (migrate) to the new version.
9. The server \_\_\_ (restart) when I tried to log in, so I got a 502 error.
10. The migration script should \_\_\_ (test) on a copy of the database. Now it's too late.
11. The old endpoint \_\_\_ (remove) in the next release — we've already decided.
12. Who \_\_\_ this ticket \_\_\_ (assign) to?

### B. Перепиши в пассив; исполнителя убери, если он неважен (8)

1. Someone changed the access rights last night.
2. The client has approved the estimate.
3. We are rewriting the import module.
4. They will release the new version on Monday.
5. You must not edit this file manually.
6. Odoo calls this method every time it saves a record.
7. The team lead gave me access to the repository.
8. Nobody has tested this feature.

### C. Найди и исправь ошибку (10)

1. The error was occurred after the update.
2. The fix had been deployed yesterday evening.
3. The task has done, you can check it.
4. One of the records were deleted by the cron.
5. The module is consisted of three models.
6. The ticket was assign to me this morning.
7. What was happened with the server?
8. The new version is testing on staging right now.
9. The data was imported by a script.
10. I would like that the report is sent every Monday.

### D. Переведи на английский, используя пассив (6)

1. Задача уже оценена, и оценка отправлена клиенту.
2. Сервер сейчас обновляется, подожди, пожалуйста, 10 минут.
3. Этот метод вызывается при создании записи.
4. Мне сказали, что баг исправят до пятницы.
5. Изменения должны быть протестированы перед деплоем.
6. Ошибка произошла, потому что поле не было заполнено.

### E. Главное задание: 10 своих предложений

Напиши **10 предложений о своём реальном проекте** (что сделано за последний спринт, что сейчас в работе, что будет дальше). Каждое — в пассиве, и каждое в своей форме:

1. is / are + V3 (что делается регулярно)
2. is / are being + V3 (что делается прямо сейчас)
3. was / were + V3 (с точным временем: *yesterday, last week*)
4. has / have been + V3 (результат к сегодняшнему дню)
5. will be + V3
6. must / should be + V3
7. should have been + V3 (что надо было сделать, но не сделали)
8. I was given / told / asked…
9. needs to be + V3
10. вопрос в пассиве (*Has … been …? / When was …?*)

Бонус: хотя бы одно предложение с *one of the … was …* и одно с *by* или *with*.

::: tip
Удобнее за компьютером.
:::

Следующий урок: [Лексика: деплой, тесты, интеграции](/directions/english/lessons/vocabulary-deploy-tests-integrations/).

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A.**

1. are created
2. is being tested
3. was reported
4. has already been deployed
5. hasn't been sent / has not been sent
6. will be notified
7. be filled in
8. had already been migrated (здесь Past Perfect уместен: два момента — миграция раньше, чем я пришёл)
9. was being restarted (процесс в момент, когда я пытался войти)
10. have been tested (should have been tested — надо было, но не сделали)
11. is going to be removed (решение уже принято)
12. was … assigned (Who was this ticket assigned to?)

**B.**

1. The access rights were changed last night.
2. The estimate has been approved (by the client).
3. The import module is being rewritten.
4. The new version will be released on Monday.
5. This file must not be edited manually.
6. This method is called every time a record is saved.
7. I was given access to the repository (by the team lead).
8. This feature hasn't been tested (yet).

**C.**

1. The error **occurred** after the update. (occur — непереходный)
2. The fix **was deployed** yesterday evening. (один момент — Past Simple)
3. The task **has been done**, you can check it.
4. One of the records **was** deleted by the cron. (подлежащее — one)
5. The module **consists of** three models.
6. The ticket was **assigned** to me this morning.
7. What **happened to** the server? (happen — без пассива; happen to sth)
8. The new version **is being tested** on staging right now.
9. The data was imported **with** a script. (инструмент — with)
10. I would like **the report to be sent** every Monday.

**D.** (возможны варианты)

1. The task has already been estimated, and the estimate has been sent to the client.
2. The server is being updated right now — please wait ten minutes.
3. This method is called when a record is created.
4. I was told (that) the bug would be fixed by Friday. (*by*, не *until*; *would* — согласование времён, тема следующей недели; *will* тоже поймут)
5. The changes must / should be tested before they are deployed. / …before deployment.
6. The error occurred because the field wasn't filled in / hadn't been filled in.

</details>
