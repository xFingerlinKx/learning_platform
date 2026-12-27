---
title: 'Грамматика: Reported speech (косвенная речь)'
slug: grammar-reported-speech
direction: english
module: week-9
order: 20
level: intermediate
kind: lesson
est_minutes: 30
summary: 'Грамматика: Reported speech — сдвиг времён, местоимений и указателей времени, косвенные вопросы и просьбы. Упражнения с ключами.'
outcomes:
- say vs tell
- Сдвиг времён (backshift)
- Когда время НЕ сдвигается
- 'Просьбы и указания: to + V1'
prerequisites: []
tags:
- english
- grammar
- b1-b2
applies_to: []
sources: []
status: published
updated: 2026-12-27
lang: ru
---

::: note
**Неделя 9 · Понедельник = грамматика.** Тема недели — **Reported speech** (косвенная речь). Время: 20–30 минут. Правило → примеры → 10 предложений.
:::

## Зачем тебе это

Ты постоянно пересказываешь: что сказал клиент на созвоне, что попросил тимлид, что спросил QA. В статусах и письмах это звучит так: *The client said the report was wrong. The PM asked if we could deliver it by Friday.* Сегодня разберём, как это делать без ошибок.

## 1. say vs tell

- **say** (something) (**to** somebody): *He said (that) the API was down.* · *He said to me that…*
- **tell** somebody (something): *He told **me** (that) the API was down.*
- ❌ *He said me…* ❌ *He told that…* — после **tell** всегда кому, после **say** — нет.

## 2. Сдвиг времён (backshift)

Если глагол-вводка в прошлом (*said, told, asked, mentioned*), время в пересказе обычно делает «шаг назад»:

| Прямая речь | Косвенная речь | Пример |
| --- | --- | --- |
| Present Simple | Past Simple | "The cron job **fails**." → She said the cron job **failed**. |
| Present Continuous | Past Continuous | "I\*\*'m fixing\*\* it." → He said he **was fixing** it. |
| Present Perfect | Past Perfect | "We\*\*'ve merged\*\* the PR." → They said they **had merged** the PR. |
| Past Simple | Past Simple / Past Perfect | "I **deployed** it yesterday." → He said he **deployed / had deployed** it the day before. |
| will | would | "I\*\*'ll send\*\* the estimate." → He said he **would send** the estimate. |
| can | could | "We **can** reuse the module." → She said they **could** reuse the module. |
| may | might | "It **may** take two days." → He said it **might** take two days. |
| must | had to / must | "You **must** update the manifest." → She said I **had to** update the manifest. |

::: note
**Твоя ловушка — Past Perfect.** Past Simple → Past Perfect *не обязателен*. Если порядок событий и так ясен, в разговоре и письмах нормально: *He said he deployed it yesterday.* Не превращай каждое прошлое в *had + V3*.
:::

## 3. Когда время НЕ сдвигается

1. Вводка в настоящем: *The client **says** the report **is** wrong.* (письмо только что пришло)
2. Факт всё ещё верен: *She said Odoo 17 **uses** OWL.* · *He said the server **is** in Frankfurt.*
3. would / could / should / might / had — уже «прошлые», не меняются.

## 4. Вопросы: прямой порядок слов

- Да/нет-вопрос → **if / whether**: "Is the fix deployed?" → *She asked **if** the fix **was** deployed.*
- Wh-вопрос → слово остаётся: "When can you start?" → *He asked **when I could** start.*
- Без *do/does/did* и без «?»: "Where does the error happen?" → *QA asked where the error **happened**.*
- ❌ *He asked when could we start?* ❌ *She asked did it work.*

## 5. Просьбы и указания: to + V1

**asked / told + кого + (not) to + V1**

- "Please review my PR." → *Ivan asked me **to review** his PR.*
- "Don't deploy on Friday." → *The lead told us **not to deploy** on Friday.*

## 6. Время и место

| Было | Стало |
| --- | --- |
| now | then / at that moment |
| today / tonight | that day / that night |
| yesterday | the day before |
| tomorrow | the next day / the following day |
| last week / next week | the week before / the following week |
| here / this | there / that |

Если пересказываешь в тот же день — *today* можно оставить: *He said this morning he would finish it today.*

## 7. Рабочий пример: статус после созвона

```txt
Hi team,
Quick summary of the call with the client:
- Anna said the invoice totals were wrong for multi-currency orders.
- She asked if we could fix it before the release.
- She told us not to change the existing report layout.
- I said I would estimate it by tomorrow.
```

## Упражнения (10 предложений)

Перескажи в косвенной речи. Вводка — в прошлом (если не сказано иное).

1. The client: "The sale order **isn't** confirmed automatically."  → The client said…
2. Tech lead: "I **will review** your PR tomorrow." → The tech lead told me…
3. QA: "**Did** you **test** it on staging?" → QA asked…
4. PM: "How long **will** the migration **take**?" → The PM asked…
5. Client: "Please **don't restart** the server during work hours." → The client asked us…
6. DevOps: "We\*\*'ve deployed\*\* the hotfix to production." → DevOps said…
7. Client: "We would like **to discuss** the estimate." → The client said…
8. Ivan: "One of the tests **is** failing on the CI." → Ivan said…
9. Client (письмо пришло только что): "The report **shows** wrong dates." → The client **says**…
10. Найди и исправь 3 ошибки: *The client said me that he had wanted the new environment until Friday and asked when could we deploy it.*

::: note
Ключи ниже — открывай только после того, как ответишь.
:::

<details>
<summary>🔑 Ключи (открой после ответа)</summary>

1. The client said (that) the sale order **wasn't** confirmed automatically.
2. The tech lead told me (that) he **would review** my PR **the next day**. (Если пересказываешь сегодня — *tomorrow* можно.)
3. QA asked **if / whether I had tested** it on staging. (*if I tested* — тоже приемлемо в разговоре.)
4. The PM asked **how long the migration would take**. (без инверсии!)
5. The client asked us **not to restart** the server during work hours.
6. DevOps said (that) they **had deployed** the hotfix **to** production.
7. The client said (that) they **would like to discuss** the estimate. (*would like* не меняется, **to** обязательно)
8. Ivan said (that) one of the tests **was** failing on the CI. (one of + мн. число → глагол в ед. числе)
9. The client says (that) the report **shows** wrong dates. (вводка в настоящем — без сдвига)
10. The client **told me / said** that he **wanted** the new environment **by** Friday and asked **when we could** deploy it. (told me; wanted без Past Perfect; by = к сроку, until = вплоть до; прямой порядок слов)

</details>
