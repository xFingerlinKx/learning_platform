---
title: 'Лексика: проблемы, инциденты, сроки'
slug: vocabulary-problems-incidents-deadlines
direction: english
module: week-6
order: 30
level: intermediate
kind: lesson
est_minutes: 30
summary: 'Лексика IT и работы: проблемы, инциденты, сроки. Слова и фразы с примерами, коллокации, упражнения с ключами и письменное задание.'
outcomes:
- Когда всё упало
- Реакция на инцидент
- 'Предлоги срока: by / until / in / within'
- Времена в инциденте — и Past Perfect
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

Тема — **проблемы, инциденты и сроки**. Это язык, который нужен, когда после деплоя что-то упало, клиент пишет «у нас ничего не работает», а тимлид спрашивает «когда будет фикс?». Хорошо сочетается со Second и Third Conditional: постмортем почти целиком состоит из *If we had…, we would have*….

Слова из предыдущих уроков (*root cause, workaround, regression, crash, severity, downtime, roll back, patch, hotfix, postpone, reschedule*) встречаются в примерах, но новыми не считаются. Здесь 15 новых. Время: 25–30 минут.

::: note
**План урока**. 1) когда всё упало (5 слов), 2) реакция на инцидент (5 слов), 3) сроки (5 слов), 4) предлоги срока: by / until / in / within, 5) какие времена в инциденте (и почему не Past Perfect), 6) шаблон incident update, 7) упражнения A–C, 8) 15 своих предложений.
:::

## Часть 1. Когда всё упало

| # | Слово | Значение и заметки | Пример |
| --- | --- | --- | --- |
| 1 | **an incident** | инцидент: любое незапланированное событие, которое ломает сервис или угрожает ему. Глаголы: *report / open / handle / resolve an incident*. Отчёт — *an incident report*. Артикль **an** (гласный звук). | *We **opened an incident** as soon as the first customer complained. The **incident was resolved** in 40 minutes*. |
| 2 | **an outage** | сбой, отключение сервиса (само **событие**). Исчисляемое: *an outage, two outages*; *a partial / full outage*. Сравни: *downtime* — **время** простоя, неисчисляемое (*two hours of downtime*, не *two downtimes*). Произношение: \[ˈaʊtɪdʒ\]. | *There was **a partial outage** last night: the portal worked, but payments didn't. It caused **two hours of downtime***. |
| 3 | **go down** · **be down** · **be back up** | упасть (момент) · лежать (состояние) · снова работать. Прошедшее: *went down* (не *goed*, не *had gone* в простом рассказе). Не путай: *the server **is down*** (не работает) и *the server **is up*** (работает). | *The production server **went down** at 14:05. It **was down** for 20 minutes, and now it's **back up***. |
| 4 | **impact on** · **have an impact on** | влияние, последствия для кого-то. Предлог только **on**: *the impact **on** users*. Глагол *impact sth* — без предлога (как *affect*). В отчётах: *low / high / no impact*. | *The bug **had a big impact on** the sales team: they couldn't confirm orders. Did the outage **impact** other clients*? |
| 5 | **escalate** sth **to** sb · **an escalation** | передать проблему выше (тимлиду, вендору, Odoo support), когда сам не можешь решить или нужен уровень решений. Предлог **to**. Также: *the problem **escalated*** — стало хуже. | *I couldn't find the root cause, so I **escalated it to** our team lead. If it isn't fixed in an hour, we'll **escalate it to** Odoo support*. |

::: tip
**Ловушка: outage vs downtime vs crash**. *crash* — упал конкретный процесс / программа; *outage* — сервис недоступен для пользователей (событие); *downtime* — сколько времени не работал (неисчисляемое, без *a*). ✅ *The worker crashed, which caused an outage and 20 minutes of downtime*.
:::

## Часть 2. Реакция на инцидент

| # | Слово | Значение и заметки | Пример |
| --- | --- | --- | --- |
| 6 | **be on call** · **an on-call engineer** | дежурить (быть на связи вне рабочих часов). Предлог **on**: *I'm on call this week* (не *in call*, не *on the call* — это «на созвоне»!). Как прилагательное с дефисом: *on-call rotation, on-call engineer*. | *I'm **on call** this weekend, so I can't go out of town. The **on-call engineer** got the alert at 3 a.m*. |
| 7 | **mitigate** · **mitigation** | смягчить последствия, уменьшить ущерб — **ещё не исправить**. Сначала mitigate (откатить, выключить cron, поднять воркеры), потом fix (найти root cause). Произношение: \[ˈmɪtɪɡeɪt\]. | *We **mitigated** the issue by disabling the scheduled action. The real fix will come tomorrow. **Mitigation**: we rolled back to the previous version*. |
| 8 | **a bottleneck** | узкое место, «горлышко бутылки»: то, что тормозит всю систему или процесс. *a performance bottleneck*; *the bottleneck **is** / **in** sth*. | *The **bottleneck is** a computed field without `store=True` — it's recalculated for every record. Code review has become **a bottleneck in** our process*. |
| 9 | **a blocker** · **be blocked by** | блокер: то, без чего нельзя двигаться дальше. *I'm **blocked by** sth* (не *blocked from*, не *blocked because of* в этом смысле). На стендапе: *Any blockers*? — *No blockers*. / *One blocker*: … | *My only **blocker** is access to the client's server. I'm **blocked by** the missing API credentials*. |
| 10 | **an ETA** | estimated time of arrival → в IT «когда будет готово». Читается по буквам \[iː tiː eɪ\], поэтому **an** ETA. *an ETA **for** the fix*, *give sb an ETA*, *What's the ETA*? | *The client asked for **an ETA for** the fix. I can't **give you an ETA** yet, but I'll send an update in an hour*. |

::: tip
**mitigate ≠ fix ≠ solve**. С клиентом честно разделяй: *We've **mitigated** the issue* (последствия убрали, но причина ещё есть) → *We've **fixed** the bug* (причину устранили). И помни из недели 2: баг **fix**, а не *solve*; *solve* — для проблемы или задачи (*solve a problem*).
:::

## Часть 3. Сроки

| # | Слово | Значение и заметки | Пример |
| --- | --- | --- | --- |
| 11 | **behind / on / ahead of schedule** | отстаём / по плану / опережаем. **Без артикля**: *behind schedule*, не *behind the schedule*. Spelling: **schedule** (не *shedule*). Глагол: *fall behind (schedule)* — начать отставать. | *We're two days **behind schedule** because of the migration. The rest of the project is **on schedule**. We **fell behind** after the requirements changed*. |
| 12 | **meet / miss a deadline** | уложиться в срок / сорвать срок. Не *keep a deadline*, не *fail a deadline*, не *break a deadline*. Также: *a tight deadline* — жёсткий срок. | *We **met the deadline**, but only because we cut two nice-to-haves. If we had started earlier, we wouldn't have **missed the deadline***. |
| 13 | **slip** | (о сроке, релизе) сдвинуться, «уплыть» — само, без явного решения. *The release **slipped** by a week / **to** Friday*. Прошедшее: **slipped** (удвоение p — spelling). | *The go-live **slipped by** a week because the client's data wasn't ready. Let's not let the deadline **slip** again*. |
| 14 | **an extension** · **extend the deadline** | продление срока. *ask for / get / grant an extension*; *extend the deadline **to** Friday / **by** two days*. Спеллинг: exten**s**ion (не *extention*). | *Could we **ask for an extension** until Friday? The client agreed to **extend the deadline by** three days*. |
| 15 | **push back** · **bring forward** | **push back** = перенести на позже; **bring forward** = перенести на раньше. *push the release back **to** Monday / **by** a week*. (Второе значение *push back on sth* — возражать, спорить с требованием.) | *We had to **push the release back** to next Monday. The client wants to **bring the demo forward** to Wednesday*. |

::: tip
**Сдвиг на сколько — by, сдвиг на когда — to**. *The release slipped **by** two days* (на два дня) · *The release slipped **to** Friday* (на пятницу). То же с *push back, extend, delay*. По-русски «на» в обоих случаях — отсюда ошибка.
:::

## Часть 4. Предлоги срока: by / until / in / within

Это одна из самых частых ошибок русскоговорящих: «до пятницы» переводят как *until* всегда. А в английском это два разных смысла.

| Предлог | Смысл | Пример | Вопрос-проверка |
| --- | --- | --- | --- |
| **by** Friday | **не позже** пятницы, результат к моменту | *I'll fix it **by** Friday*. | Действие одноразовое (сделать, прислать, закончить)? → by |
| **until** Friday | **всё время до** пятницы, процесс длится | *I'll be on call **until** Friday. The server will be down **until** 6 p.m*. | Действие длится и потом прекращается? → until |
| **in** two days | **через** два дня (от сейчас) | *The fix will be ready **in** two days*. | Не *after two days* про будущее! |
| **within** two hours | **в пределах** двух часов, не позже | *We respond to critical incidents **within** two hours*. | Обещание / SLA |

- ❌ *Please send me the requirements until Monday*. → ✅ …***by** Monday*.
- ❌ *I will fix it after two days*. → ✅ *I'll fix it **in** two days*.
- ✅ *Not **until** Monday* — «не раньше понедельника»: *We can't deploy **until** the client approves*.

## Часть 5. Времена в инциденте — и Past Perfect

Инцидент описывается тремя временами. Past Perfect здесь почти не нужен — по умолчанию рассказывай **Past Simple** по порядку.

| Что | Время | Пример |
| --- | --- | --- |
| Хронология (что случилось) | **Past Simple** | *At 14:05 the server **went down**. We **rolled back** at 14:20*. |
| Текущий статус (результат сейчас) | **Present Perfect** | *We **have mitigated** the issue. The server **has been** stable since 14:25*. |
| Что делаем прямо сейчас | **Present Continuous** | *We **are investigating** the root cause*. |
| Выводы постмортема | **Third Conditional** (из [урока 37](/directions/english/lessons/grammar-conditionals-2-and-3/)) | *If we **had had** an alert on disk space, we **would have noticed** it earlier*. |

::: warning
❌ *Yesterday the server had gone down and we had rolled back*. — так нельзя: это обычная последовательность событий, без «предпрошлого». ✅ *Yesterday the server **went down**, and we **rolled back***. Past Perfect — только если нужно показать, что одно случилось **раньше** другого, и это не видно из порядка: *When I logged in, the cron job **had already deleted** the records*.
:::

## Часть 6. Шаблон: incident update для клиента

Короткое сообщение клиенту во время инцидента. Пять блоков — запомни порядок.

```javascript
Subject: [Incident] Order confirmation unavailable – update 1

Hi Maria,

What happened: At 14:05 one of our servers went down after the deployment.
Impact: Your sales team couldn't confirm orders for about 20 minutes.
Status: We have rolled back the release and mitigated the issue.
        The system has been back up since 14:25.
        We are still investigating the root cause.
ETA: We expect a permanent fix by 6 p.m. today.
Next update: I'll send you another update in two hours, or earlier
             if anything changes.

Sorry for the inconvenience.
Best regards,
Alex
```

Обрати внимание: *one of our **servers*** (после *one of* — мн. число), *the deployment* (известный, тот самый), *for about 20 minutes*, ***by** 6 p.m*., ***in** two hours*.

## Часть 7. Упражнения

### A. Вставь слово или предлог (12)

Слова: *outage, went down, impact, escalate, on call, mitigated, bottleneck, blocked, ETA, behind, missed, slipped, by, until, in, within, to*

1. The server \_\_\_\_ at 3 a.m., and nobody noticed it until the morning.
2. I'm \_\_\_\_ this week, so I have to keep my laptop with me.
3. The sales team was \_\_\_\_ by the bug: they couldn't confirm any orders.
4. What's the \_\_\_\_ for the fix? The client is asking.
5. We \_\_\_\_ the issue by disabling the cron job, but we still haven't found the root cause.
6. The slow SQL query in the report is the main \_\_\_\_.
7. Please send me the test data \_\_\_\_ Thursday, so I can finish the import on Friday.
8. The production database will be read-only \_\_\_\_ the migration is finished.
9. The release \_\_\_\_ by a week because of the Odoo upgrade.
10. We're three days \_\_\_\_ schedule, so let's cut the nice-to-haves.
11. If I can't fix it \_\_\_\_ an hour, I'll \_\_\_\_ it to the team lead.
12. The \_\_\_\_ had no \_\_\_\_ on our other clients.

### B. Найди и исправь ошибку (8)

1. Yesterday the server had gone down and we had restarted it.
2. I'll finish the estimate until Monday.
3. One of our server is down since the morning.
4. We kept the deadline, but it was very tight.
5. I'm blocked from the missing access to the server.
6. There were two downtimes last week.
7. The client agreed to extend the deadline on two days.
8. We are behind the shedule, so I would like ask for a extention.

### C. Переведи (5)

1. Сервер упал после деплоя, но сейчас он снова работает.
2. Я дежурю до пятницы.
3. Можешь назвать примерные сроки (ETA) исправления? Клиент спрашивает.
4. Если бы мы добавили мониторинг, мы бы не сорвали срок. (Third)
5. Мы уменьшили последствия, но ещё ищем первопричину. Отправлю обновление через час.

### D. 15 своих предложений

Напиши по одному предложению с каждым из 15 слов **о своей реальной работе**: деплой на сервер клиента, баг в модуле, оценка задачи, уточнение требований. Условия:

- минимум 3 предложения с conditionals из урока про Conditionals 2 и 3 (1 Second, 2 Third — как в постмортеме);
- минимум 2 предложения с *by* и 1 с *until*;
- одно предложение с *one of our* …;
- бонус: напиши свой incident update (60–100 слов) по шаблону из части 6 о реальном или выдуманном сбое.

Перед отправкой проверь: Past Simple в хронологии, а не Past Perfect? *by* или *until*? Артикли (*an* outage, *an* ETA, *an* incident, behind schedule без артикля)? После *would like* есть *to*? Спеллинг *schedule, extension, slipped*?

Упражнения A–C проверь сам по ключу ниже.

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A**.

1. went down
2. on call
3. blocked
4. ETA
5. mitigated
6. bottleneck
7. by (результат к сроку)
8. until (процесс длится до момента)
9. slipped
10. behind
11. within (или in) · escalate
12. outage · impact

**B**.

1. Yesterday the server **went down** and we **restarted** it. (обычная хронология — Past Simple)
2. I'll finish the estimate **by** Monday. (результат к сроку)
3. One of our **servers has been** down since the morning. (one of + мн. ч.; since → Present Perfect)
4. We **met** the deadline, but it was very tight.
5. I'm blocked **by** the missing access to the server.
6. There were two **outages** last week. / We had two hours of **downtime**. (downtime неисчисляемое)
7. …to extend the deadline **by** two days. (на сколько — by)
8. We are behind **schedule**, so I would like **to** ask for **an extension**. (без the; spelling; would like to; an)

**C**. (возможны варианты)

1. The server went down after the deployment, but now it's back up.
2. I'm on call until Friday.
3. Could you give me an ETA for the fix? The client is asking.
4. If we had added monitoring, we wouldn't have missed the deadline.
5. We've mitigated the issue, but we're still looking for the root cause. I'll send an update in an hour.

</details>
