---
title: 'Повторение: неделя 6, мини-квиз'
slug: review-week-6
direction: english
module: week-7
order: 10
level: intermediate
kind: practice
est_minutes: 30
summary: 'Повторение: неделя 6, мини-квиз. Шпаргалка, ключевые слова, упражнения и мини-тест с ключами для самопроверки.'
outcomes:
- 'Шпаргалка: все Conditionals на одном экране'
- Карта времён для инцидента
- Ключевые слова недели 6
- Мини-квиз (52 балла, \~15 минут)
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

Урок повторения: никакого нового материала. Повторяем неделю 6: Second, Third и Mixed Conditional, лексика инцидентов и сроков, Python Logging HOWTO, письмо клиенту о задержке, вопрос на собеседовании про сорванный дедлайн, Silicon Valley S1E2.

::: note
**Неделя 6 в одном абзаце**. Грамматика: **Second Conditional** (нереально сейчас / маловероятно в будущем), **Third Conditional** (нереальное прошлое — язык постмортемов) и **Mixed** (прошлое → последствие сейчас). Лексика: инциденты и сроки — *an outage, go down, mitigate, escalate, an ETA, behind schedule, miss a deadline, slip, an extension*. Чтение: Python Logging HOWTO «When to use logging». Практика: письмо клиенту о задержке (6 шагов); ответ «Tell me about a time you missed a deadline»; Silicon Valley S1E2 «The Cap Table».
:::

Время: части 1–3 — около 10 минут, мини-квиз A–E — около 15, письменное задание F — 10–15 минут за компьютером.

::: note
**План**. 1) шпаргалка: все пять типов условных предложений на одном экране, 2) карта времён для инцидента, 3) ключевые слова недели 6, 4) мини-квиз A–E (52 балла), 5) письменное задание F.
:::

## Часть 1. Шпаргалка: все Conditionals на одном экране

Zero и First Conditional разобраны раньше, здесь — Second, Third и Mixed. Теперь полная картина.

| Тип | if-часть | Главная часть | Когда | Пример из рабочей практики |
| --- | --- | --- | --- | --- |
| **Zero** | Present Simple | Present Simple | всегда так: правило, поведение системы | *If a record **has** no company, the rule **doesn't apply***. |
| **First** | Present Simple | *will / can / might*  • V1 | реальная ситуация впереди | *If the client **sends** the data by Wednesday, we'll go live on Friday*. |
| **Second** | Past Simple (*were*) | *would / could / might*  • V1 | нереально сейчас, маловероятно в будущем, совет, вежливая просьба | *If we **had** more developers, we **wouldn't be** behind schedule*. |
| **Third** | Past Perfect (*had*  • V3) | *would / could / might have*  • V3 | нереальное прошлое: постмортем, сожаление | *If we **had tested** it on staging, we **wouldn't have broken** production*. |
| **Mixed** | Past Perfect (*had*  • V3) | *would*  • V1 (+ *now*) | прошлое, которого не было → последствие сейчас | *If we **had added** the index last month, the report **wouldn't be** so slow now*. |

Вопросы к себе: «**это правило**?» → Zero · «**реально случится**?» → First · «**нереально / маловероятно**?» → Second · «**прошлое уже не изменить**?» → Third · «**прошлое влияет на сейчас**?» → Mixed.

### 1.1. First или Second — вопрос вероятности

| Ситуация | Тип | Пример |
| --- | --- | --- |
| Клиент, скорее всего, пришлёт данные | First | *If the client **sends** the data tomorrow, I'll start the import*. |
| Клиент почти наверняка не пришлёт | Second | *If the client **sent** the data tomorrow, I **would start** the import — but I doubt it*. |
| Совет коллеге | Second | *If I **were** you, I **wouldn't deploy** on Friday evening*. |
| Вежливое предложение клиенту | Second | ***Would it be OK if** we **moved** the demo to Thursday*? · *It **would help if** you **could** send the logs*. |

### 1.2. Постмортем без упрёков (blameless)

Third Conditional — идеальный язык разбора инцидента, но обвинять надо процесс или «нас», а не клиента и не коллегу:

- ✅ *If **we had had** a staging check for migrations, we **would have caught** the bug*.
- ✅ *If the alert threshold **had been** lower, we **would have noticed** the problem earlier*.
- ❌ *If you had sent us the correct data, nothing would have happened*. — звучит как упрёк, клиенту так не пишем.

::: warning
**Пять правил, на которых спотыкаются чаще всего**.<br>• **will и would не бывает в if-части**: *If I **knew***… ❌ *If I would know*; *If I **had known***… ❌ *If I would have known*.<br>• После *would* — **have**, никогда не *had*: *would **have** noticed* ❌ *would had noticed*. В разговоре *would've*, но никогда не *would of*.<br>• **Past Perfect законный только в if-части Third и Mixed** (и когда в прошлом два момента и важно, что одно раньше другого). В обычном рассказе о вчерашнем инциденте — Past Simple.<br>• *If I **were** you* — в письме и на собеседовании *were* для всех лиц.<br>• *would* + V1 (*I would refactor it*) ≠ *would like **to*** + V1 (*I would like **to** refactor it*) ≠ *would have* + V3 (*I would have refactored it*). И сокращение *I'd* = *I would* **или** *I had*: *I'd known* = *I had known*, *I'd know* = *I would know*.
:::

## Часть 2. Карта времён для инцидента

Лексика инцидентов, чтение Python Logging HOWTO и письмо о задержке разбирали одно и то же с разных сторон: как рассказать об инциденте или задержке и не утонуть в Past Perfect.

| Что говорю | Время | Пример |
| --- | --- | --- |
| Новость без времени, результат важен сейчас | Present Perfect | *We **have found** the root cause*. · *The release **has slipped** by two days*. |
| Событие с конкретным временем | Past Simple | *The server **went down** at 14:05. We **rolled back** at 14:25*. |
| То, что идёт прямо сейчас | Present Continuous | *We're still **waiting for** the client's data*. |
| Правило, поведение системы, документация | Present Simple (часто passive) | *The default level **is** WARNING. New messages **are appended** to the log file*. |
| Будущее после *as soon as / when / once / if* | Present Simple | *I'll send an update as soon as the fix **is** ready*. |
| Одно прошлое раньше другого (редко!) | Past Perfect | *When I **logged in**, the cron **had** already **deleted** the records*. |
| Нереальное прошлое | Past Perfect в if-части | *If we **had monitored** disk usage, we **would have avoided** the outage*. |

::: tip
**Тест на Past Perfect**. Спроси себя: «есть ли в этом предложении **второй** момент в прошлом, раньше которого случилось действие?» Нет второго момента → Past Simple. *Yesterday I had fixed the bug* — ❌ (момент один). *Yesterday I **fixed** the bug* — ✅.
:::

## Часть 3. Ключевые слова недели 6

Не все слова недели, а те, которые стоит удержать. Предлоги выделены — они теряются чаще всего.

| Тема | Слова и фразы |
| --- | --- |
| Инцидент (Вт) | **an incident** (*open / handle / resolve*), **an outage** (событие, исч.) vs **downtime** (время, неисч.: *two hours of downtime*), **go down** – went down · **be down** · **be back up**, **impact on** (*have an impact on*; глагол *impact sth* без предлога), **escalate** sth **to** sb |
| Реакция (Вт) | **be on call** (≠ *on the call* — на созвоне), **mitigate** (смягчить, ещё не исправить), **a bottleneck** (*the bottleneck is / in*), **a blocker** · **be blocked by**, **an ETA for** the fix (читается по буквам → **an**) |
| Сроки (Вт) | **behind / on / ahead of schedule** (без артикля; spelling: **schedule**), **meet / miss** a deadline (не *break*, не *fail*), **slip by** two days / **to** Friday, **an extension** (spelling: exten**s**ion) · **extend** the deadline **by** / **to**, **push back** (позже) / **bring forward** (раньше) |
| Предлоги срока (Вт) | **by** Friday (не позже) · **until** Friday (всё время до) · **in** two days (через) · **within** two hours (в пределах) · сдвиг **на сколько** — *by*, **на когда** — *to* |
| Logging HOWTO (Ср) | **determine whether**, **diagnose** a problem, **fault investigation**, **issue** a warning, **regarding** sth (без *about*), **avoidable** / **eliminate**, it **should be noted** that, **suppress** an error, be **named after**, in **increasing order of**, **indicative of**, **a threshold** (spelling!), **be appended to**, **afresh** |
| Письмо о задержке (Чт) | **give** sb **a heads-up**, **won't be able to deliver by**, **due to**  • noun, **It turned out that**, **still waiting for**, **In the meantime** we have…, **affect** (без *on*), **Would it be OK if we moved**…, **Alternatively, we could**…, **It would help if you could**…, **apologize for** / **sorry for the inconvenience**, **keep** you **posted**, **a two-day delay** |
| Собеседование (Пт) | **a tight deadline**, **work under pressure**, **I was responsible for**, **I underestimated**, **Halfway through** the project (без *of*), **fell behind** (fall – fell, не *felt*), **As soon as I realized**, **flag a risk** / **raise** the issue **with** sb, **prioritize** / **cut** the scope, **push back on** an unrealistic date, **take responsibility for**, **Since then, I always**… |
| Silicon Valley (Сб) | **be overwhelmed by**, **draw up a business plan**, **a cap table** / **equity** (неисч.), **a co-founder** (*found – founded* ≠ *find – found*), **compete with** a rival, **beg** sb **to**, **hire** sb **as**, **expertise in** (неисч., без *an*), **evaluate** (качество) vs **estimate** (время), **mediocre**, **bring** sth **to the table**, **let** sb **go** / **lay off**, **get a raise** / **get promoted**, **loyal to**, **reverse-engineer** |

::: tip
**evaluate vs estimate**. *estimate* — оценить **сколько** (время, деньги): *I estimate the task at three days*. *evaluate* — оценить **насколько хорошо**: *We evaluated two backup solutions*. По-русски оба «оценить» — отсюда путаница.
:::

## Часть 4. Мини-квиз (52 балла, \~15 минут)

Делай письменно, без подглядывания в части 1–4. Потом сверься с ключами внизу и посчитай баллы.

### A. Раскрой скобки: какой тип условного? (10 баллов)

Одно предложение — один балл (обе формы должны быть верными).

1. If I (be) you, I (not / deploy) the module on Friday evening.
2. If we (test) the migration on staging, we (not / break) production last night.
3. If the client (send) the data by Wednesday, we (go) live on Friday.
4. If we (have) more developers, we (not / be) behind schedule now.
5. If I (know) about the scheduled action, I (disable) it before the update.
6. If we (add) the index last month, the report (not / be) so slow now.
7. In Odoo, if a record (have) no company, the record rule (not / apply).
8. If the server (go) down again tonight, the on-call engineer (roll) back the release.
9. If Richard (fire) Big Head, Big Head (not / work) at Hooli now.
10. Would it be OK if we (move) the demo to Thursday?

### B. by / until / in / within / to (8 баллов)

1. Please send me the API credentials \_\_\_ Wednesday.
2. The server will be down for maintenance \_\_\_ 6 p.m.
3. Don't worry, the fix will be ready \_\_\_ two days.
4. According to our SLA, we respond to critical incidents \_\_\_ two hours.
5. The release slipped \_\_\_ a week. (на сколько)
6. The release slipped \_\_\_ Friday. (на когда)
7. I'll be on call \_\_\_ Sunday, so I can't leave town.
8. The client agreed to extend the deadline \_\_\_ three days.

### C. Вставь слово из списка (10 баллов)

*outage · mitigated · escalated · bottleneck · blocker · an ETA · behind schedule · threshold · heads-up · indicative · equity · let go*

Два слова лишние.

1. There was a partial \_\_\_ last night: the portal worked, but payments didn't.
2. We \_\_\_ the issue by disabling the scheduled action; the real fix will come tomorrow.
3. I couldn't find the root cause, so I \_\_\_ it to our team lead.
4. The \_\_\_ is a computed field without store=True: it's recalculated for every record.
5. My only \_\_\_ is access to the client's server.
6. The client asked for \_\_\_ for the fix.
7. We're two days \_\_\_ because of the data migration.
8. We set the alert \_\_\_ to 90% disk usage.
9. I just wanted to give you a \_\_\_: the go-live might slip.
10. Slow queries are often \_\_\_ of a missing index.

### D. Предлог или ничего (—) (12 баллов)

1. The outage had a big impact \_\_\_ the sales team.
2. I'm blocked \_\_\_ the missing API credentials.
3. I'm \_\_\_ call this weekend.
4. This change will affect \_\_\_ the go-live date.
5. I raised the issue \_\_\_ my team lead.
6. On that project I was responsible \_\_\_ the data migration.
7. We had to work \_\_\_ a lot of pressure.
8. I have a question regarding \_\_\_ the estimate.
9. Big Head is loyal \_\_\_ Richard.
10. Pied Piper has to compete \_\_\_ Hooli.
11. Richard hired Jared \_\_\_ head of business development.
12. Gilfoyle has real expertise \_\_\_ network security.

### E. Найди и исправь ошибку (12 баллов)

В каждом предложении одна ошибка.

1. If I would know the root cause, I would fix it today.
2. If we had tested it on staging, we would had noticed the bug.
3. Yesterday the production server had gone down at 14:05.
4. One of our server went down last night.
5. I would like help you with the Odoo 18 migration.
6. Unfortunately, we are two days behind the schedule.
7. Please send me the logs until Monday.
8. The fix will be ready after two days.
9. It was a two-days delay, not a disaster.
10. Sorry for the inconvenience, we will keep you post.
11. He has a great expertise in Odoo accounting.
12. The release was sheduled for Friday.

**Оценка**: 46–52 — отлично, можно смело идти в модальные глаголы · 38–45 — хорошо, перечитай части 1 и 2 · меньше 38 — пройди ещё раз уроки про Conditionals 2 и 3 и про лексику инцидентов и сроков и перепиши раздел квиза, где было больше всего ошибок.

## Часть 5. ✍️ Письменное задание F (130–170 слов)

Ситуация: вчера после обновления модуля продакшн-сервер клиента лежал 40 минут. Ты откатил релиз, нашёл причину (миграционный скрипт заблокировал таблицу *stock\_move*), а постоянный фикс будет готов в четверг. Напиши клиенту короткий **incident summary**.

Структура: что случилось и когда → влияние → что вы сделали (mitigation) → root cause → чему научились → следующий шаг и сроки.

Обязательно используй:

- Past Simple для хронологии (*went down, rolled back, found*) и **никакого Past Perfect** без второго момента в прошлом;
- *an outage* и *downtime* (правильно: исчисляемое и неисчисляемое), *impact on*, *mitigate*, *root cause*;
- **два Third Conditional** без упрёков клиенту (*If we had…, we would have*…) и **один Mixed** (*If we had…, we wouldn't be… now*);
- *by* или *within* для срока фикса и *an ETA* или *keep you posted*;
- *one of the* + мн. ч. и *would like to*.

::: note
**Чек-лист перед отправкой**. Нет *would* в if-части · после *would* — *have*, не *had* · Past Perfect только в if-части Third/Mixed · *affect* без предлога, *impact on* · *by* (не *until*) для разового срока · *one of the servers* · *would like **to*** · орфография: *schedule, threshold, extension, realized, whether*.
:::

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A**.

1. were, wouldn't deploy (Second: совет)
2. had tested, wouldn't have broken (Third)
3. sends, will go / 'll go (First)
4. had, wouldn't be (Second: нереально сейчас)
5. had known, would have disabled (Third)
6. had added, wouldn't be (Mixed: прошлое → сейчас)
7. has, doesn't apply (Zero: поведение системы)
8. goes, will roll / 'll roll (First)
9. had fired, wouldn't work / wouldn't be working (Mixed)
10. moved (Second: вежливая просьба)

**B**.

1. by
2. until
3. in
4. within
5. by
6. to
7. until
8. by

**C**.

1. outage
2. mitigated
3. escalated
4. bottleneck
5. blocker
6. an ETA
7. behind schedule
8. threshold
9. heads-up
10. indicative

Лишние: equity, let go.

**D**.

1. on
2. by
3. on
4. — (affect без предлога)
5. with
6. for
7. under
8. — (regarding без about)
9. to
10. with
11. as
12. in

**E**.

1. If I **knew** the root cause, I would fix it today. (в if-части нет would)
2. …we would **have noticed** the bug. (would + have + V3)
3. Yesterday the production server **went down** at 14:05. (один момент — Past Simple)
4. One of our **servers** went down last night. (one of + мн. ч.)
5. I would like **to help** you with the Odoo 18 migration. (would like + to)
6. Unfortunately, we are two days **behind schedule**. (без the)
7. Please send me the logs **by** Monday. (разовое действие — by)
8. The fix will be ready **in** two days. (через — in)
9. It was a **two-day** delay, not a disaster. (без s)
10. Sorry for the inconvenience, we will keep you **posted**.
11. He has **great expertise** in Odoo accounting. (неисчисляемое, без a)
12. The release was **scheduled** for Friday. (орфография)

</details>
