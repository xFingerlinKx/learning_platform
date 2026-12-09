---
title: 'Лексика: требования и user stories'
slug: vocabulary-requirements-and-user-stories
direction: english
module: week-5
order: 30
level: intermediate
kind: lesson
est_minutes: 30
summary: 'Лексика IT и работы: требования и user stories. Слова и фразы с примерами, коллокации, упражнения с ключами и письменное задание.'
outcomes:
- Как записать требование
- Как выяснить требования
- Объём и изменения
- Предлоги и русские кальки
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

Тема — **требования и user stories**, то есть то, с чего начинается любая задача: клиент что-то хочет, разработчик уточняет, оценивает, разбивает на задачи и только потом пишет модуль. Хорошая пара к Conditionals 0 и 1: почти каждый критерий приёмки звучит как *If the user does X, the system does Y*. Слова *requirement, stakeholder, estimate, scope, sign off on, edge case* уже встречались в предыдущих уроках — в примерах они есть, но новыми не считаются. Время: 25–30 минут.

::: note
**План урока**. 1) как записать требование (5 слов), 2) как выяснить требования (5 слов), 3) объём и изменения (5 слов), 4) предлоги и русские кальки, 5) шаблон user story + критерии приёмки через conditionals, 6) упражнения A–D, 7) 15 своих предложений.
:::

## Часть 1. Как записать требование

| # | Слово | Значение и заметки | Пример |
| --- | --- | --- | --- |
| 1 | **user story** | пользовательская история: короткое описание требования с точки зрения пользователя. Формула: *As a \[role\], I want \[goal\] so that \[benefit\]*. Мн. число — *user stor**ies***. Глаголы: *write / refine / estimate a user story*. | *I've written **a user story** for the discount approval. We have five **user stories** in this sprint*. |
| 2 | **acceptance criteria** | критерии приёмки: условия, при которых задача считается сделанной. Произношение: \[kraɪˈtɪəriə\]. **criteria — это уже мн. число**, ед. — *criterion*. Поэтому *the criteria **are***, не *criterias*. Глагол: *meet the criteria* (выполнять). | *The story is done only if it **meets all the acceptance criteria**. One **criterion** is still unclear*. |
| 3 | **use case** | сценарий использования: как конкретный пользователь работает с системой. *a use case **for** sth*, *cover a use case*. Произношение: \[juːs keɪs\] — *use* здесь с \[s\], как существительное. Артикль ***a** use case* (звук \[j\]). | *The main **use case for** the portal is that customers download their invoices. Does the module **cover this use case***? |
| 4 | **functional** vs **non-functional requirement** | **functional** — *что* система делает (создать счёт, отправить письмо). **non-functional** — *как*: скорость, безопасность, нагрузка, доступность. Не *functionality requirement*. | *The PDF export is a **functional requirement**. "The report loads in under 3 seconds" is a **non-functional** one*. |
| 5 | **spec** · **specification** | спецификация, ТЗ. *spec* — разговорное. Произношение: \[ˌspesɪfɪˈkeɪʃn\]. Предлоги: ***in** the spec*, ***according to** the spec*, *write a spec **for***. Глагол: *specify* — указать. | ***According to the spec**, the field is required. It isn't mentioned **in the spec**, so let's clarify it*. |

::: tip
**Главная ловушка урока — criteria**. Это латинское мн. число, как *data*: *one criterion → two criteria*. ❌ *acceptance criterias* ❌ *the criteria is clear* ✅ *the acceptance criteria are clear*. И «выполнить требования» — **meet** the requirements / the criteria, не *satisfy to* и не *fulfil to* (*satisfy the requirements* без to — тоже можно, но звучит формальнее).
:::

## Часть 2. Как выяснить требования

| # | Слово | Значение и заметки | Пример |
| --- | --- | --- | --- |
| 6 | **gather requirements** | собирать требования (интервью, созвоны, документы). Синоним — *collect*. *gather requirements **from** the client / stakeholders*. Произношение: \[ˈɡæðə\] — как *father*, не «гейзер». Существительное: *requirements gathering*. | *We spent two days **gathering requirements from** the warehouse team. **Requirements gathering** is part of the estimate*. |
| 7 | **clarify** · **clarification** · **clarifying question** | уточнить / уточнение. Схема: *clarify **sth** **with** sb* — уточнить что-то у кого-то. ❌ *clarify the client*. *ask **for** clarification **on** sth*, *need some clarification on*, *ask a clarifying question*. Произношение: \[ˈklærəfaɪ\]. | *I need to **clarify the delivery rules with** the client. Could I **ask for clarification on** the discount logic*? |
| 8 | **assumption** | допущение, предположение. *make **an** assumption* (не *do*), ***based on the assumption that*** …, *validate / check an assumption*. Глагол — *assume*. Произношение: \[əˈsʌmpʃn\]. | *I've **made an assumption** that all prices are in EUR. The estimate is **based on the assumption that** we use one warehouse*. |
| 9 | **ambiguous** · **ambiguity** | неоднозначный (можно понять двумя способами) / неоднозначность. Произношение: \[æmˈbɪɡjuəs\], \[ˌæmbɪˈɡjuːəti\]. Орфография: ambig**u**ous (не *ambigous*). *remove / resolve an ambiguity*. | "*Make the report faster" is too **ambiguous** — faster for whom? Let's **resolve this ambiguity** before we estimate*. |
| 10 | **mock-up** · **wireframe** | **mock-up** — макет экрана, похожий на реальный; **wireframe** — схема из прямоугольников, без дизайна. *a mock-up **of** the form*, *draw / share a wireframe*, *approve the mock-ups*. | *I'll draw **a wireframe of** the new wizard and share it with you. The client approved **the mock-ups** yesterday*. |

::: note
**Уточняющие вопросы — с conditionals**. *If I understand correctly, the discount applies only to new customers. Is that right*? · *What should happen if the customer cancels a confirmed order*? · *If the stock is zero, should the system block the sale*? После *if* — Present, не will. Именно такие вопросы ты будешь писать в уточняющем письме клиенту.
:::

## Часть 3. Объём и изменения

| # | Слово | Значение и заметки | Пример |
| --- | --- | --- | --- |
| 11 | **must-have** vs **nice-to-have** | обязательно vs «было бы неплохо». Как существительное — с дефисами и артиклем: *a must-have*, *a nice-to-have*. Как прилагательное: *a nice-to-have feature*. | *Login via the portal is **a must-have**. Export to Excel is **a nice-to-have**, so we'll leave it for phase 2*. |
| 12 | **break down** | разбить (большое на части). *break **sth down into** tasks / subtasks*. ❌ *break on tasks*. Существительное — *a breakdown* (разбивка; *a breakdown of the estimate*). | *Let's **break this story down into** four tasks so we can estimate it. I'll send you **a breakdown of** the estimate*. |
| 13 | **constraint** | ограничение (то, что нельзя изменить). Произношение: \[kənˈstreɪnt\]. *a time / budget / technical constraint*, ***under** constraints*, *work **within** constraints*. Не путай с *restriction* (запрет, правило доступа). | *Our main **constraint** is that the client is still on Odoo 16. We have to work **within a tight budget constraint***. |
| 14 | **scope creep** · **out of scope** | **scope creep** — «расползание» объёма: требования тихо добавляются по ходу. **out of scope** — вне объёма задачи (без *the*!). Противоположное — *in scope*. Само *scope* ты знаешь. | *Three "small" extra reports in a week is classic **scope creep**. The mobile app is **out of scope** for this release*. |
| 15 | **change request** | запрос на изменение (официально, после согласования объёма). *submit / raise / approve a change request*, *a change request **for** sth*. Сокращение — *CR*. | *If the client wants a new field after sign-off, they need to **submit a change request**. We'll estimate **the change request for** the new report separately*. |

::: tip
**Бонус (пассивно, без заучивания)**. *definition of done (DoD)* — общий для команды чек-лист «задача готова» (тесты, ревью, деплой на staging); в отличие от acceptance criteria, он одинаковый для всех задач. *feasible* \[ˈfiːzəbl\] — выполнимый: *Is it technically feasible in Odoo 16*?
:::

## Часть 4. Предлоги и русские кальки

| ❌ Русская калька / частая ошибка | ✅ Как говорят | Комментарий |
| --- | --- | --- |
| acceptance criterias · the criteria is | acceptance **criteria** · the criteria **are** | criteria — уже мн. число |
| clarify the client | clarify **it with** the client | что-то уточняют у кого-то |
| ask a clarification | ask **for** clarification **on** sth | ask for — просить |
| according the spec | according **to** the spec | to обязателен |
| do an assumption | **make** an assumption | make, не do |
| based at the assumption | based **on** the assumption that | как based on the logs |
| break on tasks | break down **into** tasks | into — «на части» |
| out of the scope | out **of** scope · in scope | без артикля |
| satisfy to the requirements | **meet** the requirements | без to |
| gather requirements of the client | gather requirements **from** the client | from — источник |
| ambigous · requirment | ambig**u**ous · requi**re**ment | орфография |

## Часть 5. Шаблон user story + критерии через conditionals

```text
User story
  As a <role>,
  I want <goal>
  so that <benefit>.

Acceptance criteria
  1. If <condition>, the system <does X>.        (Zero: always)
  2. If <condition>, the user can <do Y>.
  3. The system does not <do Z> unless <condition>.
  4. <non-functional: speed / security / load>.

Example (Odoo Sales)
  As a sales manager,
  I want to approve discounts over 20%
  so that we don't lose margin on big orders.

  1. If a salesperson sets a discount over 20%, the order needs approval.
  2. If the manager approves the order, the salesperson can confirm it.
  3. The order cannot be confirmed unless it is approved.
  4. If the manager rejects the order, the salesperson gets a notification.
```

Обрати внимание: критерии — это **Zero Conditional** (Present + Present), потому что это правило поведения системы «всегда». *If a salesperson **sets** a discount, the order **needs** approval* — не *will set*. A **First Conditional** — для обсуждения плана: *If the client **approves** the story today, we'**ll start** on Monday*.

::: warning
**Ловушки в этой теме**. 1) *one of the **requirements** / user **stories** / **assumptions*** — после one of всегда мн. число. 2) *I **would like to** clarify* … — с to. 3) Вчерашний созвон с клиентом — Past Simple: *The client **approved** the spec yesterday*, не *had approved*. 4) Артикли: *in Odoo*, *in Python* — без артикля; ***a** user story, **a** use case* (звук \[j\]), ***an** assumption, **an** ambiguity*. 5) Орфография: **requirement**, **schedule**, **environment**.
:::

> «*Hi Anna, thanks for the spec. Before we estimate, I'd like to clarify a few points with you. One of the requirements is a bit ambiguous: "the report should be fast". Is that a must-have or a nice-to-have? Also, I've made an assumption that you use only one warehouse — is that right? If you send me a mock-up of the report, I'll break the story down into tasks and send you an estimate by Friday. Multi-company support is out of scope for now; if you need it later, we'll handle it as a change request*.»

Прочитай письмо вслух один раз: в нём 11 из 15 слов урока и три условных предложения.

## Упражнения

### A. Вставь слово (10 пропусков)

Слова: *user story · acceptance criteria · gather · clarify · assumption · ambiguous · nice-to-have · break down · constraint · change request*

1. Before we start coding, we need to \_\_\_ requirements from the warehouse team.
2. The ticket just says "make the report faster" — that's too \_\_\_ .
3. Could you \_\_\_ one point for me: does the discount apply to all customers?
4. Let's \_\_\_ this story into smaller tasks so we can estimate it.
5. Export to Excel is a \_\_\_ , not a must-have, so we'll leave it for phase 2.
6. If the client wants a new field after sign-off, they need to submit a \_\_\_ .
7. I've made an \_\_\_ that all prices are in EUR. Is that correct?
8. The task is done only if it meets all the \_\_\_ .
9. "As a sales manager, I want to approve big discounts so that we don't lose margin" — that's a typical \_\_\_ .
10. Our main \_\_\_ is that the client is still on Odoo 16, so we can't use the new API.

### B. Предлог, артикль или форма (10 пропусков)

1. Let's clarify this \_\_\_ the client before we estimate it.
2. I'd like to ask \_\_\_ clarification \_\_\_ the delivery rules. (два пропуска)
3. \_\_\_ \_\_\_ the spec, the field is required. (два слова)
4. The estimate is based \_\_\_ the assumption that the client uses one warehouse.
5. The mobile app is out \_\_\_ scope for this release.
6. Let's break the story down \_\_\_ three tasks.
7. The acceptance criteria \_\_\_ (be) clear now.
8. One of the \_\_\_ (requirement) is still ambiguous.
9. If the client \_\_\_ (send) the mock-up tomorrow, I'll estimate the story on Thursday.
10. We won't start development unless the client \_\_\_ (approve) the wireframes.

### C. Найди и исправь ошибку (9 предложений: лексика + типичные ошибки)

1. The acceptance criterias is not clear yet.
2. I need to clarify the client about the delivery dates.
3. One of the requirement is ambigous.
4. I would like clarify the requirments before I estimate the task.
5. If the client will add new fields, it will be a change request.
6. The client had approved the spec yesterday, so we started today.
7. This feature is out of the scope, it's nice to have.
8. We need to break the story on tasks before we deploy it to the Odoo.
9. The new module must satisfy to all non-functional requirements.

### D. Из размытой просьбы клиента — user story

Клиент написал: «*Our warehouse guys can't see what's running out. Make something simple so they know what to order. Fast, please*.»

1. Напиши **одну user story** по формуле *As a … I want … so that* ….
2. Добавь **3–4 acceptance criteria**: минимум два с *If* (Zero Conditional — правило системы), один с *unless* и один non-functional.
3. Напиши **2 clarifying questions** клиенту (одно — с *What should happen if* …?) и **одну assumption** (*I've made an assumption that* …).

## ✍️ Письменное задание: 15 своих предложений

Напиши **15 предложений, по одному на каждое слово** (1–15), о своих реальных задачах: требования клиента, оценка, модуль Odoo, деплой, баг. Требования:

- Минимум **3 предложения с if**: 2 — Zero Conditional (поведение системы, как в acceptance criteria), 1 — First Conditional (план: *If the client approves …, I'll* …). После *if / unless* — Present, не will.
- *criteria* — с глаголом во мн. числе. Один раз — *one of the …s*. Один раз — *I'd like to* … (не *I would like clarify*).
- Хотя бы 4 предлога из Части 4: *clarify with, ask for clarification on, according to, based on, break down into, out of scope, gather from*.
- Артикли: *a user story, a use case, an assumption, a change request, the spec*; *Odoo, Python* — без артикля.
- Past Perfect только если одно прошлое действительно раньше другого. Для «клиент вчера утвердил» хватает Past Simple.
- Орфография: **requirement**, **ambiguous**, **schedule**, **environment**.

Упражнения A–C проверь сам по ключу ниже.

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A**.

1. gather
2. ambiguous
3. clarify
4. break down
5. nice-to-have
6. change request
7. assumption
8. acceptance criteria
9. user story
10. constraint

**B**.

1. with (clarify sth with sb)
2. for · on (ask for clarification on)
3. According to
4. on (based on the assumption that)
5. of (out of scope — без the)
6. into
7. are (criteria — мн. число)
8. requirements (one of + мн. число)
9. sends (после if — Present, не will send)
10. approves (unless = if not; Present, без второго отрицания)

**C**.

1. The acceptance **criteria are** not clear yet. (criteria — уже мн. число)
2. I need to **clarify the delivery dates with** the client. (clarify sth with sb)
3. One of the **requirements** is **ambiguous**. (one of + мн. число; орфография)
4. I **would like to** clarify the **requirements** before I estimate the task. (would like + to; орфография requirement)
5. If the client **adds** new fields, it will be a change request. (после if — Present)
6. The client **approved** the spec yesterday, so we started today. (Past Simple: события идут по порядку, Past Perfect не нужен)
7. This feature is out of **scope**; it's **a nice-to-have**. (без the; существительное с дефисами и артиклем)
8. We need to break the story **down into** tasks before we deploy it to **Odoo**. (break down into; Odoo без артикля)
9. The new module must **meet** all non-functional requirements. (meet без to; можно satisfy — тоже без to)

**D. Образец (вариант может отличаться — главное формула и if-критерии)**.

*User story*: As a warehouse manager, I want to see all products that are running low on one screen so that I can reorder them before they run out.

*Acceptance criteria*:

1. If a product's on-hand quantity falls below its minimum quantity, it appears on the "Low stock" list.
2. If the user filters by warehouse, the list shows only products from that warehouse.
3. An archived product does not appear on the list unless it still has open purchase orders.
4. The list loads in under 2 seconds for up to 10,000 products. (non-functional)

*Clarifying questions*: Should the minimum quantity come from the existing reordering rules, or do you want to set it manually? What should happen if a product is out of stock in one warehouse but available in another?

*Assumption*: I've made an assumption that only the warehouse team needs access to this screen — is that right?

</details>
