---
title: 'Лексика: задачи, баги, релизы'
slug: vocabulary-tasks-bugs-releases
direction: english
module: week-2
order: 30
level: intermediate
kind: lesson
est_minutes: 30
summary: 'Лексика IT и работы: задачи, баги, релизы. Слова и фразы с примерами, коллокации, упражнения с ключами и письменное задание.'
outcomes:
- '15 слов: путь бага от репорта до релиза'
- 'Коллокации: с какими глаголами дружат эти слова'
- Ловушки для русскоговорящих
- Шаблон хорошего баг-репорта
prerequisites: []
tags:
- english
- vocabulary
- b1-b2
applies_to: []
sources: []
lang: ru
status: published
updated: 2026-12-09
---

Тема: **задачи, баги, релизы**. Это словарь, которым пользуешься почти каждый день: в тикетах, на стендапе, в письмах клиенту и на собеседовании («Tell me about a difficult bug you fixed»). Слова из предыдущих уроков (ticket, backlog, blocker, follow up, hotfix) здесь не повторяются: урок строится поверх них. Бонус: все примеры написаны на теме Past Simple vs Present Perfect, так что грамматика тренируется заодно. Время: 25–30 минут.

::: note
**План урока**. 1) жизненный цикл бага: 15 слов по шагам, 2) коллокации и предлоги, 3) «ложные друзья» и частые ошибки, 4) шаблон хорошего баг-репорта, 5) упражнения A–C для самопроверки, 6) письменное задание D: свои предложения + мини-отчёт о баге.
:::

## Часть 1. 15 слов: путь бага от репорта до релиза

Слова идут в том порядке, в котором баг живёт в реальном проекте: нашли → разобрались → починили → выкатили → (иногда) откатили.

| # | Слово | Значение и заметки | Примеры | Связки / предлоги |
| --- | --- | --- | --- | --- |
| 1 | **reproduce** (a bug) | воспроизвести баг. Ударение: ree-pro-DUCE. Сущ.: reproduction, а в тикетах чаще *repro*. | I've reproduced the issue on staging.<br>I can't reproduce it locally. Could you send me the steps? | **steps to reproduce** (раздел баг-репорта), reproduce **on** staging / **in** production |
| 2 | **investigate** / **look into** | расследовать, разбираться в проблеме | I'm looking into the issue right now.<br>We investigated the error logs yesterday and found nothing. | look **into** sth (не look at — это «посмотреть глазами»). investigate — без предлога: investigate the issue |
| 3 | **root cause** | первопричина (а не симптом) | We haven't found the root cause yet.<br>The root cause was a missing index on the stock\_move table. | find / identify the root cause, **root cause analysis** (RCA) |
| 4 | **edge case** | крайний, редкий случай, который легко забыть | The code fails on an edge case: an order with zero quantity.<br>Have you tested the edge cases? | handle an edge case, **cover** edge cases with tests |
| 5 | **workaround** | обходной путь (временное решение, пока нет нормального фикса) | Until we fix it, there's a workaround: create the invoice manually.<br>We found a workaround, but it's not a permanent solution. | a temporary workaround, a workaround **for** sth. Глагол: work around sth |
| 6 | **regression** | регрессия: то, что раньше работало, сломалось после изменения | This is a regression: the report worked fine before the last release.<br>We added a test to prevent regressions. | regression **testing**, introduce a regression, «It's a regression **from** version 2.3» |
| 7 | **crash** | падение, «упасть» (программа, сервер) | The server crashed twice last night.<br>The app crashes when you upload a large file. | crash **on** startup, crash **when**  • действие. Сравни: *the build **failed*** (сборка не падает, а «фейлится») |
| 8 | **severity** | серьёзность бага (насколько всё плохо). Не путай с priority (как срочно делать). | The client marked it as high severity.<br>What's the severity of this bug? | critical / major / minor severity. **a critical bug**, **a minor issue** |
| 9 | **known issue** | известная проблема (уже в списке, решение планируется) | This is a known issue in Odoo 16; it's fixed in 17.<br>We've added it to the known issues in the release notes. | Сочетается с a/the как обычное сущ.: **a** known issue, **the** known issues |
| 10 | **patch** | патч, небольшое исправление; глагол «пропатчить» | We've released a patch for the security issue.<br>I patched the module and restarted the server. | apply a patch, a security patch, patch **version** (2.3.**1**) |
| 11 | **ship** | выпустить, отдать пользователям (разговорное, очень частое) | We shipped the new feature last Friday.<br>When can we ship it? | ship a feature / a fix / a release. *ship it*! — «выкатывай!» |
| 12 | **roll out** | постепенно выкатить, внедрить (на всех или по частям) | We're rolling out the new checkout to 10% of users first.<br>The update has been rolled out to all servers. | roll out **to** users / servers. Сущ.: **a rollout** (слитно) |
| 13 | **roll back** | откатить изменения / версию | The deployment broke the login page, so we rolled it back.<br>Can we roll back to the previous version? | roll back **to** version X. Сущ.: **a rollback** (слитно). Rollback plan — план отката |
| 14 | **downtime** | время простоя (система недоступна) | The update will cause about 10 minutes of downtime.<br>We had no downtime during the migration. | **scheduled** downtime, minimize downtime. Неисчисляемое: *some downtime*, не *a downtime* |
| 15 | **release notes** | описание релиза: что нового, что починили | I've written the release notes for version 3.2.<br>Please check the release notes before you update. | Всегда во мн. числе: the release notes **are** ready. **in** the release notes |

::: tip
**Связь с грамматикой недели**. Посмотри на примеры: *I've reproduced*, *We haven't found the root cause yet*, *We've released a patch* — это результат сейчас (Present Perfect). А *The server crashed twice last night*, *We shipped it last Friday*, *The root cause was*… — закрытое прошлое с «когда» (Past Simple). Баг-репорты и отчёты почти всегда строятся так: новость в Present Perfect → детали в Past Simple.
:::

## Часть 2. Коллокации: с какими глаголами дружат эти слова

Носитель говорит не просто «баг», а «**fix** a bug», «**file** a bug». Выучи пары целиком.

| Что делаем | По-английски |
| --- | --- |
| завести баг | **file** / **report** / **log** a bug |
| найти причину | **find** / **identify** / **track down** the root cause |
| починить | **fix** a bug, **resolve** an issue (не *solve a bug*) |
| выпустить | **ship** / **release** / **deploy** a fix |
| откатить | **roll back** a deployment / a change |
| сломать что-то новым кодом | **introduce** a bug / a regression (не *make a bug*) |
| закрыть тикет | **close** a ticket, mark it **as** resolved / fixed |
| подстраховаться | **cover** sth **with** tests, add a **regression test** |

Пример в контексте Odoo:

> *A client **reported** a bug: the invoice total was wrong for orders with a 100% discount. I **reproduced** it on staging, **tracked down** the root cause (a rounding issue in the tax computation) and **fixed** it. I've also **added a regression test** for this edge case. We'll **ship** the fix in tomorrow's release*.

Заметь времена: история с конкретными шагами в прошлом → Past Simple; *I've also added* → результат сейчас; *We'll ship* → план.

## Часть 3. Ловушки для русскоговорящих

| ❌ Так говорят по-русски | ✅ Правильно | Почему |
| --- | --- | --- |
| I solved the bug. | I **fixed** the bug. / I **resolved** the issue. | solve — про задачу, загадку (solve a problem). Баг fix-ят. |
| I made a bug. | I **introduced** a bug. | make a bug звучит как «смастерил жука». |
| I looked at the problem and found the reason. | I **looked into** the problem and found the **root cause**. | look at = посмотреть; look into = разобраться. reason — ок, но root cause точнее. |
| We will have a downtime. | There will be **some downtime**. | downtime неисчисляемое → без a. |
| The release note is ready. | The release notes **are** ready. | Всегда мн. число. |
| We rollbacked it. | We **rolled** it **back**. | Глагол из двух слов: roll back → rolled back. Слитно — только существительное. |
| One of the edge case failed. | One of the edge **cases** failed. | Частая ошибка: **one of + мн. число**. |
| I had reproduced the bug yesterday. | I **reproduced** the bug yesterday. | Одно действие + yesterday → Past Simple, без had. |

::: warning
**Произношение и орфография**. severity \[sɪˈverəti\] — ударение на VE. regression — **ss**. workaround — одним словом. reproduce — **re-pro**, не «repr<u>a</u>duce». rollout / rollback — существительные слитно, глаголы раздельно (roll out / roll back).
:::

## Часть 4. Шаблон хорошего баг-репорта

Это пригодится и для клиентов, и для коллег, и на собеседовании. Структура, которую понимает любая команда в мире:

```text
Title: Invoice total is wrong for orders with a 100% discount

Environment: Odoo 16, staging server, module sale_discount v2.3
Severity: Major

Steps to reproduce:
1. Create a sales order with one product.
2. Set the discount to 100%.
3. Confirm the order and create the invoice.

Expected result: The invoice total is 0.00.
Actual result: The invoice total is 0.01.

Workaround: Edit the invoice line manually before posting.
Notes: This is a regression: it worked in v2.2.
```

::: note
Обрати внимание на время в шаблоне: **Steps** — повелительное наклонение (Create, Set, Confirm), **Expected / Actual result** — Present Simple (The total **is**…), а не прошедшее. Это стандарт: баг описывается как то, что происходит каждый раз.
:::

## Часть 5. Упражнения для самопроверки

### A. Вставь слово из списка (в нужной форме). Одно слово лишнее.

*reproduce · root cause · edge case · workaround · regression · crash · severity · roll back · downtime · release notes · ship*

1. The server \_\_\_ at 3 a.m. and restarted automatically.
2. I can't \_\_\_ the bug on my machine. Does it happen only in production?
3. The new version broke the login page, so we \_\_\_ the deployment.
4. It isn't a new bug, it's a \_\_\_: everything worked before the last update.
5. We've finally found the \_\_\_: a cron job ran twice and created duplicate records.
6. Customers can use a \_\_\_ for now: export the report to Excel and filter it there.
7. The migration will take about an hour of \_\_\_, so let's do it on Sunday night.
8. Have you described the changes in the \_\_\_?
9. What happens if the customer has no email address? That's an \_\_\_ we didn't think about.
10. We \_\_\_ the feature last week, and the client is already happy with it.

### B. Вставь предлог или частицу (into / to / with / on / back / out / for / as).

1. I'm looking \_\_\_ the problem with the PDF reports.
2. We rolled the change \_\_\_ because it broke the checkout.
3. Can we roll back \_\_\_ version 2.2?
4. We'll roll the feature \_\_\_ to all users next week.
5. Please mark the ticket \_\_\_ resolved.
6. Cover this edge case \_\_\_ a unit test.
7. Is there a workaround \_\_\_ this issue?
8. The app crashes \_\_\_ startup.

### C. Найди и исправь ошибки (в каждом предложении 1–2).

1. I solved the bug and made a hotfix yesterday.
2. We had found the root cause yesterday, so we have fixed it.
3. The update will cause a downtime of 10 minutes.
4. The release note is ready, you can send it to the client.
5. One of the edge case wasn't covered with tests.
6. We rollbacked the deployment because of a regresion.
7. I looked at the issue for two hours and I have found nothing.
8. I would to ship the fix today, but the client hasn't signed off it yet.

## Часть 6. Письменное задание

::: note
Удобнее за компьютером.
:::

### D1. 10 своих предложений

Возьми 10 слов из 15 и напиши по одному предложению **про свою реальную работу** (Odoo, Python, твои клиенты, деплой). Условие: минимум 3 предложения в Present Perfect и минимум 3 в Past Simple с маркером времени (yesterday, last week, two days ago).

### D2. Мини-отчёт о баге (6–8 предложений)

Вспомни реальный баг, который ты чинил (можно слегка изменить детали). Опиши его так, будто пишешь апдейт клиенту или тимлиду:

1. Что случилось и когда (Past Simple).
2. Как ты его воспроизвёл и что было root cause.
3. Был ли workaround.
4. Что сделано сейчас (Present Perfect: *I've fixed / I've added a test / We've deployed*…).
5. Что дальше и когда релиз.

**Чек-лист перед отправкой**: нет *had + V3* без второго прошлого действия · нет Present Perfect рядом с yesterday / ago / last · **fix**, а не solve, a bug · release notes во мн. числе · downtime без a · one of + мн. число · *would like to*, а не *would to*.

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A**. Лишнее слово: *severity*.

1. crashed
2. reproduce
3. rolled back
4. regression
5. root cause
6. workaround
7. downtime
8. release notes
9. edge case (an edge case — перед гласным звуком an)
10. shipped (last week → Past Simple; already happy — сейчас)

**B**.

1. into
2. back
3. to
4. out
5. as
6. with
7. for
8. on

**C**.

1. I **fixed** the bug and **released** (shipped / deployed) a hotfix yesterday. (make a hotfix — можно сказать в разговоре, но release/ship/deploy звучит естественнее.)
2. We **found** the root cause yesterday, so we **fixed** it. (Оба действия в закрытом прошлом с yesterday. Вариант: …, and we've already fixed it — если важен результат сейчас.)
3. The update will cause **10 minutes of downtime**. / There will be **some** downtime.
4. The release **notes are** ready, you can send **them** to the client.
5. One of the edge **cases** wasn't covered **by** / **with** tests. (оба предлога встречаются; with — чаще в «cover with tests».)
6. We **rolled back** the deployment because of a **regression**.
7. I **looked into** the issue for two hours and **found** nothing. (Рассказ про закрытый эпизод → Past Simple. Если ты всё ещё разбираешься: I've been looking into it for two hours and I haven't found anything yet.)
8. I **would like to** ship the fix today, but the client hasn't signed off **on** it yet.

</details>
