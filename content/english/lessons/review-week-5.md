---
title: 'Повторение: неделя 5, мини-квиз'
slug: review-week-5
direction: english
module: week-6
order: 10
level: intermediate
kind: practice
est_minutes: 30
summary: 'Повторение: неделя 5, мини-квиз. Шпаргалка, ключевые слова, упражнения и мини-тест с ключами для самопроверки.'
outcomes:
- 'Шпаргалка: Conditionals 0 и 1'
- Ключевые слова недели 5
- Мини-квиз (48 баллов, \~15 минут)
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

Урок повторения: никакого нового материала. Повторяем неделю 5: Conditionals 0 и 1, требования и user stories, Odoo docs про computed fields, письмо-уточнение клиенту, ответ на собеседовании про неясные требования, Silicon Valley S1E1.

::: note
**Неделя 5 в одном абзаце**. Грамматика: **Zero Conditional** (так бывает всегда: правило, поведение системы) и **First Conditional** (реальная ситуация в будущем), плюс *unless / as long as / provided that / in case / when*. Лексика: требования — *user story, acceptance criteria, assumption, scope creep, change request*. Чтение: Odoo 18 Server Framework 101, глава 8 «Computed Fields And Onchanges». Практика: письмо клиенту с уточняющими вопросами до оценки; ответ «How do you handle unclear or changing requirements?»; Silicon Valley S1E1 «Minimum Viable Product».
:::

Время: части 1–3 — около 10 минут, мини-квиз A–E — около 15, письменное задание F — 10–15 минут за компьютером.

::: note
**План**. 1) шпаргалка по Conditionals 0 и 1 на одном экране, 2) ключевые слова недели 5, 3) мини-квиз A–E (48 баллов), 4) письменное задание F.
:::

## Часть 1. Шпаргалка: Conditionals 0 и 1

### 1.1. Две схемы

| Тип | if-часть | Главная часть | Когда | Пример из рабочей практики |
| --- | --- | --- | --- | --- |
| **Zero** | Present Simple | Present Simple | всегда так: правило, факт, поведение системы, acceptance criteria | *If a computed field **isn't** stored, Odoo **computes** it on the fly*. |
| **First** | Present Simple | *will / can / may / might / should* / повелительное + V1 | конкретная, реальная ситуация в будущем | *If the client **approves** the estimate tomorrow, I'll start on Monday*. |

Вопрос к себе: «**так бывает всегда**?» → Zero. «**это про конкретный случай впереди**?» → First.

| Ситуация | Тип | Пример |
| --- | --- | --- |
| Так работает модуль всегда | Zero | *If the stock **is** negative, the system **blocks** the delivery*. |
| Конкретная поставка завтра | First | *If the stock **is** negative tomorrow, I'll block the delivery manually*. |
| Правило команды | Zero | *If a PR **has** no tests, we **don't merge** it*. |
| Конкретный PR коллеги | First | *If you **don't add** tests, I **won't merge** your PR*. |
| Acceptance criterion | Zero | *If the customer **has** overdue invoices, the system **shows** a warning*. |
| Вопрос клиенту (что он хочет) | First + should | *If the customer **has** overdue invoices, **should** the system block the order*? |

### 1.2. Что можно поставить в главную часть (First)

| Главная часть | Значение | Пример |
| --- | --- | --- |
| *will / won't* | уверенный результат, обещание | *If it's urgent, I'll fix it tonight*. |
| *can* | возможность | *If you give me access, I can deploy it today*. |
| *may / might* | возможно, не уверен | *If we add this field, it might slow down the report*. |
| *should* | совет / что хочет клиент | *If the error appears again, you should clear the cache*. |
| повелительное | инструкция, просьба | *If you have any questions, let me know*. |

### 1.3. Слова-условия

| Слово | Значение | Пример |
| --- | --- | --- |
| *unless* | если **не** (= if … not), **без второго not** | *We won't deploy unless the tests **pass***. |
| *as long as* | при условии, что | *You can use staging as long as you don't touch the production database*. |
| *provided (that)* | при условии (формально: письма, договоры) | *We'll deliver by Friday provided that the requirements don't change*. |
| *in case* | на случай, если (страховка заранее) | *I'll make a backup in case the migration fails*. |
| *when* | когда (точно случится) | *I'll ping you when the build finishes*. |
| *whenever* | каждый раз, когда (Zero, как в Odoo docs) | *The field is recomputed whenever the amount changes*. |

::: warning
**Четыре правила, на которых спотыкаются чаще всего**.<br>• После *if / unless / when / as soon as / in case / whenever* — **Present Simple**, не *will*: *If the client **confirms**, I'll start*. ❌ *If the client will confirm*.<br>• *unless* уже содержит «не»: *unless the tests **pass***, ❌ *unless the tests don't pass*.<br>• Запятая: если *if*-часть первая — ставим запятую; если вторая — без запятой: *If it fails, I'll roll back*. / *I'll roll back if it fails*.<br>• Косвенный вопрос — прямой порядок слов и без *do/does*: *Could you confirm **whether it applies** to all warehouses*? ❌ *confirm does it apply*. И орфография: **whether** (ли) ≠ **weather** (погода).
:::

## Часть 2. Ключевые слова недели 5

Не все слова недели, а те, которые стоит удержать. Предлоги выделены — они теряются чаще всего.

| Тема | Слова и фразы |
| --- | --- |
| Требования (Вт) | **user story** (*As a…, I want… so that*…), **acceptance criteria** (мн. ч.! *the criteria **are***; ед. ч. — *criterion*), **use case for**, **functional** vs **non-functional** requirement, **spec** (*in / according **to** the spec*), **gather** requirements **from** the client |
| Уточнения (Вт) | **clarify** sth **with** sb · ask **for** clarification **on**, **make** (не *do*) an **assumption** · based **on** the assumption that, **ambiguous** (орфография: ambig**u**ous), **mock-up** / **wireframe** |
| Объём (Вт) | **must-have** vs **nice-to-have**, **break** sth **down into** tasks, **constraint** (work **within** constraints), **scope creep** · **out of scope** (без *the*), **change request** |
| Odoo docs (Ср) | **on the fly**, **by default** (не *on default*), **depend on** (не *from*) · dependenc**ies**, **trigger** a recomputation, **whenever**, **be beyond the scope of**, **pay attention to**, **at the cost of**, **keep in mind**, **beforehand**, **a pitfall**, **it's up to** sb **whether** |
| Письмо клиенту (Чт) | I've **gone through** your request · **As I understand it**, … · **Am I right in thinking that** …? · it's **not entirely clear whether** … · **double-check** · **Suppose** / Let's say … · **apply to** X as well or only **to** Y · **Unless you tell us otherwise**, … · **affect** the estimate / an **impact on** · **It would help a lot if you could** send … · **Once** these points are clear / **In the meantime** |
| Собеседование (Пт) | **In my experience**, … · **My first step is to** … · **I'd rather ask** … **than build** … · **make assumptions explicit** · **confirm in writing** · **pin down** · **It turned out that** … · **agree on** sth **with** sb · **explain the trade-offs to** · **keep everyone in the loop** |
| Silicon Valley (Сб) | **an MVP** (*an* — по звуку \[em\]), **algorithm** (орфография!), **lossless compression**, **pitch** sth **to** sb, **invest in**, **a stake in**, **acquire** / **acquisition**, **make / accept / turn down an offer** (an offer **for**), **be worth** \$10 million (без *of*), **bidding war** / **outbid**, **make** (не *do*) **a decision**, **weigh the pros and cons**, panic → pani**ck**ed |

::: tip
**affect vs effect**. *affect* — глагол «влиять» (без предлога!): *This change will **affect** the estimate*. *effect* — существительное «эффект»: *It has an **effect on** the estimate*. А *impact* — *an impact **on***.
:::

## Часть 3. Мини-квиз (48 баллов, \~15 минут)

Делай письменно, без подглядывания в части 1–3. Потом сверься с ключами внизу и посчитай баллы.

### A. Zero или First? Раскрой скобки (8 баллов)

1. In Odoo, if a computed field isn't stored, the framework (compute) it on the fly every time you read it.
2. If the client (approve) the estimate tomorrow, I (start) on Monday.
3. In Odoo, if you (not / add) a field to @api.depends, the computed value (not / update) when that field changes.
4. If the migration (fail) tonight, I (roll back) and (write) to you in the morning.
5. In our team, if a PR (have) no tests, we never (merge) it.
6. I (send) you the mock-up as soon as the designer (finish) it.
7. If the requirements (change) again next week, we (need) to move the deadline.
8. If you (need) access to the staging server, (let) me know.

### B. unless / in case / as long as / when / whenever (6 баллов)

Каждое слово можно использовать больше одного раза.

1. We won't deploy \_\_\_ the tests pass.
2. I'll make a backup \_\_\_ the migration fails.
3. The field is recomputed \_\_\_ the price changes.
4. You can use the staging server \_\_\_ you don't touch the production database.
5. I'll ping you \_\_\_ the build finishes. (он точно закончится)
6. \_\_\_ you tell us otherwise, we'll apply the discount only to new customers.

### C. Вставь слово из списка (10 баллов)

*ambiguous · out of scope · change request · break down · assumption · acceptance criteria · scope creep · by default · pitfall · turned down · beforehand · worth*

Два слова лишние.

1. "Send me the report" is too \_\_\_: which report, for which period?
2. The integration with the bank wasn't in the original spec, so it's \_\_\_.
3. If you want it anyway, please submit a \_\_\_ and we'll estimate it separately.
4. Let's \_\_\_ this epic into smaller tasks before we estimate it.
5. I've made an \_\_\_ that the discount applies only to new customers. Please confirm.
6. The task is done only when it meets all the \_\_\_.
7. Every week the client adds one more "small" request — this is classic \_\_\_.
8. \_\_\_, computed fields are not stored in the database.
9. A common \_\_\_ is putting business logic into an onchange method.
10. Richard \_\_\_ Gavin's offer and chose Peter Gregory's investment instead.

### D. Предлог или ничего (—) (12 баллов)

1. Let's clarify it \_\_\_ the client.
2. I'd like to ask \_\_\_ clarification on point 3.
3. According \_\_\_ the spec, the report is monthly.
4. The total depends \_\_\_ the currency rate.
5. Please pay attention \_\_\_ the edge cases.
6. We gathered the requirements \_\_\_ the sales team.
7. We need to discuss \_\_\_ the estimate before Friday.
8. Peter Gregory wants to invest \_\_\_ Pied Piper.
9. Richard pitched his idea \_\_\_ the investors.
10. The company is worth \_\_\_ ten million dollars.
11. Can you explain the trade-offs \_\_\_ me?
12. Let's break the task down \_\_\_ three subtasks.

### E. Найди и исправь ошибку (12 баллов)

В каждом предложении одна ошибка.

1. The acceptance criterias is ready for review.
2. If the client will confirm the scope, I'll start tomorrow.
3. We won't release the module unless the tests don't pass.
4. Could you confirm does the discount apply to all warehouses?
5. One of our client asked for a new sales report.
6. I would like clarify a few points before I estimate the task.
7. Yesterday I had sent the clarifying email to the client.
8. This change will affect on the estimate.
9. We need to discuss about the scope on Monday.
10. Sorry, but this feature is out of the scope.
11. We need to do a decision by Friday.
12. I'm not sure weather this rule applies to old invoices.

**Оценка**: 43–48 — отлично, можно смело идти в Conditionals 2 и 3 · 36–42 — хорошо, перечитай части 1 и 2 · меньше 36 — пройди ещё раз урок про Conditionals 0 и 1 и перепиши раздел, где было больше всего ошибок.

## Часть 4. ✍️ Письменное задание F (100–150 слов)

Клиент пишет: "*Can you also add an integration with our bank to the current sprint? It should be easy*." Интеграции в согласованном объёме нет. Напиши ему ответ.

Обязательно используй:

- *out of scope* и *change request*;
- минимум **два First Conditional** (*If we add it to this sprint*, …) и **один Zero** (о том, как работает система или ваш процесс);
- *unless* и *in case*;
- одну фразу из письма [урока 33](/directions/english/lessons/clients-clarifying-requirements-email/) (*As I understand it… / It would help a lot if you could… / Unless you tell us otherwise*…);
- *one of the + мн. ч*. и *would like to*.

::: note
**Чек-лист перед отправкой**. Нет *will* после *if / unless / when* · после *unless* нет второго *not* · *affect* и *discuss* без предлога · *criteria* — мн. ч. · *would like* **to** · нет *had + V3*, если в прошлом только один момент · орфография: *requirement, whether, ambiguous, schedule*.
:::

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A**.

1. computes (Zero: так работает всегда)
2. approves, will start / 'll start (First)
3. don't add, doesn't update (Zero: поведение фреймворка)
4. fails, will roll back / 'll roll back, (will) write (First)
5. has, merge (Zero: правило команды)
6. will send / 'll send, finishes (после as soon as — Present Simple)
7. change, will need / 'll need (First: конкретная ситуация)
8. need, let (повелительное в главной части)

**B**.

1. unless
2. in case
3. whenever
4. as long as
5. when
6. Unless

**C**.

1. ambiguous
2. out of scope
3. change request
4. break down
5. assumption
6. acceptance criteria
7. scope creep
8. By default
9. pitfall
10. turned down

Лишние: beforehand, worth.

**D**.

1. with
2. for
3. to
4. on
5. to
6. from
7. — (discuss без about)
8. in
9. to
10. — (be worth без of)
11. to
12. into

**E**.

1. The acceptance **criteria are** ready for review. (criteria — мн. ч.)
2. If the client **confirms** the scope, I'll start tomorrow. (после if — Present)
3. We won't release the module unless the tests **pass**. (unless = if not)
4. Could you confirm **whether the discount applies** to all warehouses? (косвенный вопрос)
5. One of our **clients** asked for a new sales report. (one of + мн. ч.)
6. I would like **to clarify** a few points before I estimate the task. (would like + to)
7. Yesterday I **sent** the clarifying email to the client. (один момент в прошлом — Past Simple)
8. This change will **affect the estimate**. (affect без on)
9. We need to **discuss the scope** on Monday. (discuss без about)
10. Sorry, but this feature is **out of scope**. (без the)
11. We need to **make** a decision by Friday.
12. I'm not sure **whether** this rule applies to old invoices. (whether = ли)

</details>
