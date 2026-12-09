---
title: 'Повторение: слова и ошибки недели 2, мини-тест'
slug: review-week-2
direction: english
module: week-3
order: 10
level: intermediate
kind: practice
est_minutes: 30
summary: 'Повторение: слова и ошибки недели 2, мини-тест. Шпаргалка, ключевые слова, упражнения и мини-тест с ключами для самопроверки.'
outcomes:
- 'Грамматика недели: шпаргалка'
- Ключевые слова недели
prerequisites: []
tags:
- english
- review
- b1-b2
applies_to: []
sources: []
lang: ru
status: published
updated: 2026-12-09
---

Урок повторения: никакого нового материала, только то, что было в неделе 2 программы. Время: 25–30 минут.

::: note
**Неделя 2 в одном абзаце**. Грамматика: Past Simple vs Present Perfect. Лексика: задачи, баги, релизы. Чтение: Python docs «Dealing with Bugs». Практика: weekly status update клиенту, ответ на собеседовании «Tell me about a challenging technical problem you've solved recently», The IT Crowd S1E2 «Calamity Jen».
:::

План: 1) шпаргалка по грамматике недели, 2) ключевые слова недели, 3) упражнения A–D, 4) мини-тест на 10 вопросов, 5) короткое письменное задание.

## Часть 1. Грамматика недели: шпаргалка

| Past Simple | Present Perfect |
| --- | --- |
| Действие в **закрытом** прошлом. Есть (или подразумевается) конкретное «когда»: yesterday, last week, on Tuesday, at 3 pm, two days ago, in 2019. | Действие в прошлом, но **важен результат сейчас** или период ещё не закончился. Когда именно — не важно или не сказано. |
| *I fixed the bug yesterday*. | *I've fixed the bug*. (баг починен, можно тестировать) |
| *We deployed the changes on Friday*. | *We've deployed the changes to staging*. (они там сейчас) |
| *The fire broke out at 3 pm*. | *A fire has broken out*. (новость: пожар начался и всё ещё идёт) |
| Рассказ, история, последовательность шагов. | Новость, итог, опыт, состояние «на данный момент». |

::: tip
Простой тест: можешь ли ты задать вопрос «**Когда**?» и в предложении (или в контексте) уже есть ответ? Да → Past Simple. Важнее «Ну и что теперь?» → Present Perfect.
:::

### Четыре случая Present Perfect

1. **Результат сейчас**: *I've updated the estimate, you can check it*.
2. **Опыт (ever / never / before)**: Have you ever worked with `Odoo.sh`?
3. **Период до сейчас (for / since)**: *I've worked with Odoo since 2019*.
4. **Незаконченный отрезок (today / this week / this sprint)**: *I've closed nine tickets this sprint*. Но: *I closed five tickets last sprint*.

::: warning
**Главный запрет**. Present Perfect **никогда** не стоит с точным прошлым временем: yesterday, last week, ago, in 2020, on Monday. ❌ *I've deployed it yesterday*. ✅ *I deployed it yesterday*.
:::

**Формы, которые путаются чаще всего**. Past Simple: *I fixed / I didn't fix / Did you fix it*? Present Perfect: *I've fixed / I haven't fixed / Have you fixed it*? Для Present Perfect нужна третья форма: *I've **written*** (не *wrote*), *has **broken*** (не *broke*), *taken, given, done, begun, chosen*. **been vs gone**: *He's gone to the client's office* (он там сейчас). *He's been to the client's office* (был и вернулся).

::: warning
**Когда Past Perfect действительно нужен**. Только если в прошлом есть **два момента** и одно случилось строго раньше другого: *When the fire brigade arrived, Moss **had already sent** the email*. Для обычной истории шагов хватает Past Simple: *I investigated → I found → I fixed*. Не говори *I had fixed it yesterday*.
:::

### Где какое время на практике

```text
I've recently dealt with a nasty production bug.  <- рамка опыта     -> Present Perfect
Last Tuesday a client reported crashes…           <- когда / факт    -> Past Simple
First I reproduced it on staging.                 <- шаг 1           -> Past Simple
We shipped a hotfix the same day.                 <- исход           -> Past Simple
Since then, nobody has reported the issue.        <- результат до сих пор -> Present Perfect
```

В weekly update то же самое: **Done** = Present Perfect (итог) + Past Simple (если есть «когда»: *We deployed it on Tuesday*). **In progress** = Present Continuous / Present Perfect. **Blockers** = Present Continuous / Present Simple (*We're waiting for API access*). **Next week** = *going to / plan to / expect to*. В доке Python пассив звучит так: *The problem **has already been reported** / **has already been fixed***.

## Часть 2. Ключевые слова недели

За неделю было больше 50 слов и фраз. Вот 24 самых рабочих. Прочитай каждую строку вслух и попробуй сразу придумать свой пример про Odoo, не глядя в колонку «пример».

### Баги и релизы

| Слово / фраза | Значение | Пример |
| --- | --- | --- |
| reproduce / steps to reproduce | воспроизвести / шаги для воспроизведения | I've reproduced the issue on staging. |
| look into / investigate | разобраться, расследовать | I'm looking into the error logs right now. |
| root cause | первопричина (не симптом) | We haven't found the root cause yet. |
| edge case | редкий крайний случай | The code fails on an edge case: zero quantity. |
| workaround | временный обходной путь | There's a workaround: create the invoice manually. |
| regression | то, что раньше работало, сломалось | This is a regression from the last release. |
| severity | серьёзность бага (не priority) | The severity was high — the warehouse couldn't ship. |
| patch | небольшое исправление; пропатчить | I've written a patch and added a regression test. |
| ship | выпустить пользователям | We shipped a hotfix the same day. |
| roll out / roll back | постепенно выкатить / откатить | We rolled back the release and then rolled out a fix. |
| downtime (uncountable) | простой системы | The update will cause about 10 minutes of downtime. |
| release notes (plural) | описание релиза | Please check the release notes before you update. |

### Документация, отчёт клиенту, интервью, сериал

| Слово / фраза | Значение | Пример |
| --- | --- | --- |
| streamline | упростить и ускорить процесс | The new CI pipeline has streamlined our deployments. |
| contribute (patches) to | внести вклад, прислать патч | I've contributed a few fixes to OCA modules. |
| determine whether | выяснить, … ли | First, determine whether the bug is in core or in our module. |
| you are welcome to + V | можете смело… | You're welcome to test it on staging before we deploy. |
| (an) update on / live on production | апдейт по… / уже на проде | Here's a quick update on this week. The feature is live on production. |
| make good progress on | хорошо продвинуться по… | We've made good progress on the picking report. |
| flag a risk / from your side | подсветить риск / с вашей стороны | I'd like to flag one risk: we're waiting for API access from your side. |
| expect to finish by | рассчитываем закончить к… | We expect to finish the report by Wednesday. |
| I've recently dealt with / dig into (dug, dug) | недавно разбирался с… / полез в… | I've recently dealt with a crash. First I dug into the logs. |
| hotfix / put a workaround in place | срочный фикс / поставить временное решение | I put a workaround in place, then we shipped a hotfix. |
| attend a meeting (без предлога) | присутствовать на встрече | I attended the sprint planning yesterday. |
| stressed / stressful; inform sb of; put out fires | в стрессе / напряжённый (о дне); официально сообщить о; тушить пожары | I'm stressed after a stressful release. I'd like to inform you of some downtime. I spent the week putting out fires. |

::: tip
**Коллокации, которые стоит помнить целиком**. *fix a bug* (не *solve a bug*), *resolve an issue*, *introduce a regression* (не *make a bug*), *file / report a bug*, *roll it back* (глагол раздельно; существительное — *a rollback*).
:::

## Часть 3. Упражнения

### A. Вставь слово из части 2

Используй: *reproduce, looking into, root cause, edge case, workaround, regression, downtime, release notes, streamlined, determine whether, flag, attended*. Иногда нужно изменить форму.

1. I can't \_\_\_ the issue on my local machine. Could you send me the steps?
2. I'm \_\_\_ the error logs right now.
3. We haven't found the \_\_\_ yet — we only see the symptom.
4. The invoice total is wrong for an \_\_\_: an order with a 100% discount.
5. Until we ship a proper fix, there's a temporary \_\_\_: create the invoice manually.
6. This is a \_\_\_: the report worked fine before the last release.
7. The update will cause about ten minutes of \_\_\_.
8. Please read the \_\_\_ before you update the module.
9. The new CI pipeline has \_\_\_ our deployments.
10. First we need to \_\_\_ the bug is in Odoo core or in our custom module.
11. I'd like to \_\_\_ one risk: we still don't have API access from your side.
12. I \_\_\_ the sprint planning yesterday and estimated three tasks.

### B. Past Simple или Present Perfect?

Раскрой скобки.

1. I \_\_\_ (fix) the crash yesterday evening.
2. I \_\_\_ (fix) the crash — you can test it now.
3. We \_\_\_ (deploy) the barcode feature on Tuesday.
4. We \_\_\_ (close) nine of the twelve tickets this sprint.
5. \_\_\_ you ever \_\_\_ (contribute) a patch to an OCA module?
6. The fire \_\_\_ (break) out at 3 pm.
7. I'm writing to inform you of a fire which \_\_\_ (break) out at our office.
8. Since the hotfix, nobody \_\_\_ (report) the issue.

### C. Найди и исправь ошибку

В каждом предложении одна ошибка из части 3.

1. One of our edge case failed on production.
2. I would like discuss the root cause with you.
3. I've deployed the hotfix yesterday.
4. Yesterday I had investigated the logs and found nothing.
5. I solved the bug this morning.
6. We rollbacked the broken release.
7. There will be a downtime during the migration.
8. The release note is ready; please read it.
9. I attended to the meeting and took notes.
10. I'm working with Odoo since 2019.

### D. Предлоги и устойчивые сочетания

1. I'm looking \_\_\_ the issue in the payment module.
2. I'd like to inform you \_\_\_ a short downtime tonight.
3. We're waiting \_\_\_ API access \_\_\_ your side.
4. We've made good progress \_\_\_ the picking report.
5. We expect to finish the report \_\_\_ Wednesday.
6. Have you contributed any patches \_\_\_ the OCA modules?
7. First I reproduced the bug \_\_\_ staging.
8. Can we roll back \_\_\_ the previous version?

## Часть 4. Мини-тест (10 вопросов)

Выбери один вариант. Засеки 5 минут. 9–10 правильных: неделя усвоена отлично, 7–8: хорошо, повтори часть 1, меньше 7: перечитай части 1 и 2 ещё раз.

1. "I \_\_\_ the bug yesterday." — a) 've fixed b) fixed c) had fixed
2. "One of the toughest \_\_\_ I've fixed recently was a production crash." — a) bug b) bugs c) bug's
3. "The update will cause \_\_\_." — a) a downtime b) some downtime c) downtimes
4. "I \_\_\_ the planning meeting on Monday." — a) attended to b) attended c) have been attend
5. "I would like \_\_\_ the estimate with you." — a) discuss b) to discuss c) discussing
6. "The report worked before this release. This is a \_\_\_." — a) workaround b) regression c) severity
7. Который вариант правильный? — a) We rollbacked it. b) We rolled it back. c) We have rollback it.
8. "I'm writing to inform you \_\_\_ an issue which \_\_\_ the invoicing module." — a) of / has affected b) about / had affected c) of / had affected
9. "I'm \_\_\_ after that \_\_\_ release day." — a) stressful / stressed b) stressed / stressful c) stressed / stressing
10. "Please check the release \_\_\_ before you update." — a) note b) notes c) noting

## Часть 5. Письменное задание (10 минут, за компьютером)

Напиши team lead короткое сообщение в Slack, **100–120 слов**: что ты сделал на этой неделе (хотя бы один баг или фича), что ещё в работе и есть ли блокер.

Требования:

- Минимум **6 слов/фраз** из части 2 (выдели их).
- Present Perfect для итогов без точного времени; Past Simple, если есть «когда» (on Tuesday, yesterday).
- Хотя бы одно предложение с **one of our / the** … (множественное число!) и одно с **would like to**.
- Никакого *had + V3*, если в тексте нет двух моментов в прошлом.
- Перед отправкой пройди чек-лист: downtime без *a*, release notes во множественном числе, *fix* а не *solve* a bug, *wait for*, *attend* без *to*, орфография requirement / experience / environment.

A–D и тест проверь сам по ключу ниже.

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A**.

1. reproduce
2. looking into
3. root cause
4. edge case
5. workaround
6. regression
7. downtime
8. release notes
9. streamlined
10. determine whether
11. flag
12. attended

**B**.

1. fixed
2. 've fixed / have fixed
3. deployed
4. 've closed / have closed
5. Have · contributed
6. broke
7. has broken
8. has reported

**C**.

1. One of our edge **cases** failed…
2. I would like **to** discuss…
3. I **deployed** the hotfix yesterday. (Past Simple, не Present Perfect)
4. Yesterday I **investigated**… (Past Simple, не Past Perfect)
5. I **fixed** the bug… (не solved)
6. We **rolled** the broken release **back**. / We rolled it back.
7. There will be **some downtime**… (без a)
8. The release **notes are** ready…
9. I **attended** the meeting… (без to)
10. I'**ve been working** / I'**ve worked** with Odoo since 2019.

**D**.

1. into
2. of
3. for · from
4. on
5. by
6. to
7. on
8. to

**Мини-тест**. 1 b · 2 b · 3 b · 4 b · 5 b · 6 b · 7 b · 8 a · 9 b · 10 b

</details>
