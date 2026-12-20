---
title: 'Повторение: неделя 7, мини-квиз'
slug: review-week-7
direction: english
module: week-8
order: 10
level: intermediate
kind: practice
est_minutes: 30
summary: 'Повторение недели 7: модальные глаголы, лексика документации Odoo и ключевые фразы, мини-квиз с ключами.'
outcomes:
- 'Шпаргалка: модальные глаголы на одном экране'
- 'Выводы о прошлом: modal + have + V3'
- Твои ловушки
- Мини-квиз (52 балла, ~15 минут)
prerequisites: []
tags:
- english
- review
- b1-b2
applies_to: []
sources: []
status: published
updated: 2026-12-20
lang: ru
---

Формат урока — повторение: подводим черту под **неделей 7** (модальные глаголы, лексика документации Odoo про ORM, чтение про recordsets и кэш, созвон с клиентом по ТЗ, ситуационный вопрос на собеседовании, Silicon Valley S1E3). Нового материала нет: только то, что было на неделе 7, плюс твои постоянные ловушки из прошлых недель.

::: note
**Неделя 7 в одном абзаце.** Грамматика: **модальные глаголы** — *must / have to / mustn't / don't have to / should / could / might / can't*, вывод о настоящем (*must be / can't be*) и о прошлом (*must have / can't have / might have / should have* + V3), *was able to* vs *could*. Лексика: документация Odoo — *recordset, override, inherit from, enforce a constraint, retrieve, cache, bypass the ORM*. Чтение: Odoo docs «Recordsets, field access и record cache». Практика: созвон с клиентом по ТЗ (5 этапов); ответ «Odoo тормозит после релиза. Что будешь делать?»; Silicon Valley S1E3 «Articles of Incorporation».
:::

Неделя 8 · Вс 13.12 — конспект
</pdf>

Время: части 1–4 — около 10 минут, мини-квиз A–E — около 15, письменное задание F — 10–15 минут за компьютером.

::: note
**План.** 1) шпаргалка: шкала модальных глаголов на одном экране, 2) выводы о прошлом: modal + have + V3, 3) ключевые слова недели 7, 4) твои ловушки, 5) мини-квиз A–E (52 балла), 6) письменное задание F, 7) что дальше.
:::

## Часть 1. Шпаргалка: модальные глаголы на одном экране

Модальный глагол показывает **отношение** говорящего: насколько он уверен или насколько настаивает. Две разные шкалы — не путай их.

### 1.1. Шкала «надо / нельзя / можно» (обязанность и совет)

| Модальный | Значение | Пример из твоей работы |
| --- | --- | --- |
| **must** | надо — так считаю я / правило, документация | *When you override create(), you **must** call super().* |
| **have to** | надо — так сложились обстоятельства; **единственная форма для прошлого и будущего** | *I **had to** work late yesterday. We'**ll have to** postpone the release.* |
| **mustn't** | **нельзя**, запрещено | *You **mustn't** deploy to production without a backup.* |
| **don't have to** | **не обязательно**, можно не делать | *The field is optional — users **don't have to** fill it in.* |
| **should** | совет, «правильно было бы» | *You **should** use search\_fetch() here — it's one query.* |
| **could** | вариант, мягкое предложение / вежливая просьба | *We **could** split the task into two releases. **Could** you send me the logs?* |
| **can / can't** | возможность, разрешение | *Users **can** edit the draft, but they **can't** edit a confirmed order.* |

::: warning
**mustn't ≠ don't have to.** *You mustn't fill in this field* — заполнять **запрещено**. *You don't have to fill in this field* — можно не заполнять. По-русски оба звучат как «не надо», поэтому путаница. С клиентом **не говорим** *You must…* — звучит как приказ: *You'll need to… / Could you…? / You might want to…*
:::

### 1.2. Шкала уверенности (вывод о настоящем)

| Уверенность | Модальный | Пример |
| --- | --- | --- |
| \~95% «да» | **must be** | *The report takes 40 seconds. There **must be** a query inside a loop.* |
| \~50% | **might / could / may be** | *It **might be** a missing index. It **could be** the compute field.* |
| \~95% «нет» | **can't be** (не *mustn't be*!) | *It **can't be** the cache — I've already cleared it.* |

### 1.3. Формы: три железных правила

- После модального — **V1 без to**: *must **call***, *should **use***, *can **edit*** ❌ *must to call*, *should uses*.
- Нет окончания **-s** и нет **do** в вопросе: *he **can*** ❌ *he cans*; ***Should** the system **send** an email?* ❌ *Should the system sends*; *Does it **have to**…?* ❌ *Do we must…?*
- Исключения — **have to** (обычный глагол: *does he have to, had to, will have to*) и ***would like to*** (здесь **to** обязателен: *I would like **to** discuss* ❌ *I would like discuss*).

## Часть 2. Выводы о прошлом: modal + have + V3

Это главный инструмент для разбора инцидентов и для пересказа серий. Схема одна: **модальный + have + V3**.

| Форма | Значение | Пример |
| --- | --- | --- |
| **must have**  • V3 | наверняка было | *Someone **must have changed** the access rights.* |
| **can't have**  • V3 | точно не было | *Ivan **can't have deployed** it — he was on vacation.* |
| **might / could have**  • V3 | возможно, было | *The cron job **might have failed** because of a timeout.* |
| **should have**  • V3 | надо было, но не сделали (сожаление, постмортем) | *We **should have tested** the migration on staging.* |
| **could have**  • V3 | могло случиться, но не случилось | *We **could have lost** all the data.* |

**could или was able to?** В прошлом *could* — общая способность (*I could read English docs at university*). Для **одной конкретной удачи** — *was / were able to* или *managed to*: *We **were able to** restore the backup in 20 minutes* ❌ *We could restore*. В отрицании можно оба: *We couldn't / weren't able to reproduce it.*

::: warning
**Тест на форму.** После *must / should / might / could / can't* — всегда **have**, никогда **had** и никогда **of**: *must **have** read* ❌ *must had read*; *should **have** tested* ❌ *should of tested* (в речи *should've* звучит как «should of» — это просто сокращение от **have**). И не заменяй вывод на Past Perfect: *The client **must have read** the spec* ≠ *The client had read the spec.*
:::

### 2.1. Модальные в гипотетическом ответе на собеседовании (пятница)

На вопрос «Что ты будешь делать, если…?» отвечаем через **would / I'd + V1**, а внутри — модальные вывода:

*My first step **would be to** clarify the scope. **I'd want to know whether** the slowdown affects all users. **I'd start by reproducing** it on staging with a copy of the production database. If the list **is** slow only for big orders, it **might be** a non-stored computed field. It **can't be** the server itself if other screens are fast.*

Помни: *I'd ask* = I **would** ask (гипотеза) ≠ *I'd asked* = I **had** asked (Past Perfect). После *if* — Present: *If the logs **show**…* ❌ *If the logs will show*.

## Часть 3. Ключевые слова недели 7

Не все слова недели, а те, которые стоит удержать. Предлоги выделены — они теряются чаще всего.

| Тема | Слова и фразы |
| --- | --- |
| ORM и модели (Вт) | **ORM** — *map* a model **to** a table, **a model** (*define / extend*), **a schema**, **a record** / **a recordset**, **query** the database, **an attribute**, **a relational field** — *refer to / point to*, **inherit from** · **inheritance**, **override** a method + **call super()**, **enforce a constraint**, **retrieve** / **fetch**, **iterate over** / **loop through**, **the cache** — *invalidate*, **a singleton** — *ensure\_one()*, **bypass the ORM** |
| Ловушки Вт | **override** (переопределить метод) ≠ **overwrite** (перезаписать файл/данные) · **retrieve** (достать данные) ≠ **receive** (получить письмо) |
| Чтение (Ср) | **be performed through**, **contrary to**, **imply** (подразумевать — пишущий) vs **infer** (делать вывод — читающий), **yield** (*iterating yields records*), **much like**, **an interface**, **issue a query**, **terrible for performance**, **prefetch**, **heuristics**, **once**  • Present, **altogether** (полностью) vs **all together** (все вместе), **correspond to**, **populate** the cache, **in cases where** |
| Созвон по ТЗ (Чт) | **Thanks for making the time**, **Could you walk me through**…, **Can I jump in here?**, **So if I understand correctly**…, ***Does it have to***…? (не *Must it*), **a must-have** vs **a nice-to-have**, **What should happen if**…, **I'm afraid that might be difficult**, **You might want to consider**…, **That shouldn't be a problem**, **a change request**, **sum up what we've agreed on**; **on** the call, **approve** sth (без *of*), **discuss** sth (без *about*), **by** Friday |
| Собеседование (Пт) | **My first step would be to**…, **clarifying questions**, **I'd want to know whether**… (прямой порядок слов), **narrow down**, **reproduce** on staging **with a copy of** the production database, **a realistic volume of data**, **turn on the profiler**, **check the logs**, **a non-stored computed field**, **a query inside a loop** / **N+1**, **a missing index**, **roll back** / **ship a hotfix**, **keep** sb **in the loop**, **put a safeguard in place**, **prevent** sth **from**  • -ing |
| Silicon Valley (Сб) | **incorporate** / **articles of incorporation**, **a legal entity**, **a trademark** — *register a trademark*, the name **is taken** / **already in use**, **own the rights to**, a cheque **made out to**, **negotiate with** · **a tough negotiator**, **a handshake deal** · **seal a deal**, **back out of** a deal, **raise the price**, **talk** sb **into / out of**  • -ing, **brainstorm**, **a pep talk**, **beat** sb **to market** |

## Часть 4. Твои ловушки

Список собран из типичных ошибок уровня B1 (частые слабые места: времена и лишний Past Perfect, артикли, *would like*, орфография, *one of*, предлоги) и типичных ошибок на материале недели 7.

| ❌ Как не надо | ✅ Как правильно | Почему |
| --- | --- | --- |
| You must to call super(). | You must **call** super(). | после модального — V1 без *to* |
| He cans fix it today. | He **can** fix it today. | у модальных нет -s |
| Do we must deploy it today? | **Do we have to** deploy it today? | *must* не дружит с *do*; в вопросе — *have to* |
| Should the system sends an email? | Should the system **send** an email? | после модального — V1 |
| The bug mustn't be in the module — I checked it. | The bug **can't be** in the module. | вывод «точно нет» — *can't* |
| Someone must had deleted the records. | Someone must **have deleted** the records. | modal + **have**  • V3 |
| We should of tested it. | We should **have** tested it. | *should've* = should **have** |
| Finally we could fix the bug on Friday night. | Finally we **were able to** fix the bug… | одна удача в прошлом |
| You don't must change this field. | You **mustn't** change this field. / You **don't have to**… | запрет vs «не обязательно» |
| One of the module has a broken dependency. | One of the **modules** has a broken dependency. | one of + мн. ч. (глагол — *has*) |
| I would like discuss the spec. | I would like **to discuss** the spec. | would like + **to** |
| Can we discuss about the deadline? | Can we **discuss the deadline**? | *discuss* без *about* |
| The manager has to approve of the order. | The manager has to **approve the** order. | *approve* sth (без *of*) |
| I'll send the summary until Friday. | I'll send the summary **by** Friday. | разовое действие — *by* |
| in the call | **on** the call | созвон — *on* |
| Yesterday I had found the root cause. | Yesterday I **found** the root cause. | один момент в прошлом — Past Simple |
| I'd want to know whether does it affect all users. | …whether **it affects** all users. | косвенный вопрос — прямой порядок |
| We need to overwrite the write() method. | We need to **override** the write() method. | метод — *override* |
| The model inherits sale.order. | The model **inherits from** sale.order. | *inherit from* |
| shedule · sumary · negociate · immediatly · recieve | **schedule** · **summary** · **negotiate** · **immediately** · **receive** | орфография |

## Часть 5. Мини-квиз (52 балла, \~15 минут)

Делай письменно, без подглядывания в части 1–4. Потом сверься с ключами внизу и посчитай баллы.

### A. Выбери модальный глагол (10 баллов)

*must · mustn't · have to / has to / had to · don't have to · should · could · might · can't*

1. You \_\_\_ deploy to production without a backup — it's company policy.
2. The client says the field is optional, so users \_\_\_ fill it in.
3. The report takes 40 seconds for 200 orders. There \_\_\_ be a query inside a loop somewhere.
4. It \_\_\_ be a cache issue — I've already restarted the server and cleared the cache.
5. I'm not sure what's wrong yet. It \_\_\_ be a missing index, or maybe the compute field.
6. You \_\_\_ use read\_group() here instead of a loop — it's much faster. (совет)
7. When you override create(), you \_\_\_ call super(), otherwise the record won't be created.
8. \_\_\_ you walk me through the approval flow once more? (вежливая просьба)
9. Does the purchase order \_\_\_ be approved by two managers, or is one enough?
10. Yesterday I \_\_\_ stay late because the client's server went down.

### B. Перепиши с modal + have + V3 или was able to (8 баллов)

Используй *must have / can't have / might have / should have / could have / was (were) able to*.

1. I'm sure someone changed the access rights.
2. It's impossible that Ivan deployed it — he was on vacation.
3. Maybe the cron job failed because of a timeout.
4. We didn't test the migration on staging, and that was a mistake.
5. There was a real risk of losing all the data, but luckily we didn't.
6. We managed to restore the backup in 20 minutes.
7. I'm sure the client didn't read the spec — he asked about things on page 1.
8. It was a good idea to warn the client before the release, but we didn't.

### C. Вставь слово из списка (10 баллов)

*recordset · override · enforce · bypass · singleton · invalidate · prefetch · yields · populates · retrieve · schema · inheritance*

Два слова лишние.

1. self is not always one record — it's a \_\_\_, and it can contain many records.
2. When you \_\_\_ a method, don't forget to call super().
3. We added an SQL constraint to \_\_\_ unique invoice numbers.
4. Raw SQL lets you \_\_\_ the ORM, but then access rights are not checked.
5. ensure\_one() raises an error if the recordset is not a \_\_\_.
6. After a raw SQL UPDATE you need to \_\_\_ the cache, otherwise you'll read old values.
7. Odoo tries to \_\_\_ fields for all records in the recordset, so 1,000 partners cost one query.
8. Iterating over a recordset \_\_\_ new recordsets of size one.
9. The first access to a field \_\_\_ the cache for the whole recordset.
10. Use search\_fetch() to \_\_\_ records and their fields in a single query.

### D. Предлог или ничего (—) (12 баллов)

1. Each model is mapped \_\_\_ a table in the database.
2. A Many2one field points \_\_\_ a record of another model.
3. Our custom model inherits \_\_\_ sale.order.
4. Let's iterate \_\_\_ the order lines and check the taxes.
5. This is contrary \_\_\_ what the documentation says.
6. Each stored field corresponds \_\_\_ a column.
7. Thanks for making the time. Let's discuss \_\_\_ the approval flow.
8. I'll send you a short summary \_\_\_ Friday. (не позже)
9. I'll mention it \_\_\_ the call tomorrow.
10. The manager has to approve \_\_\_ the purchase order.
11. I'll keep you \_\_\_ the loop.
12. Richard has to negotiate \_\_\_ the owner of the name.

### E. Найди и исправь ошибку (12 баллов)

В каждом предложении одна ошибка.

1. You must to call super() in your override.
2. Do we must deploy it today?
3. The bug mustn't be in our module — I've checked it twice.
4. Someone must had deleted the records last night.
5. We should of tested the migration on staging.
6. Finally, we could fix the bug on Friday night.
7. One of the module has a broken dependency.
8. I would like discuss the specification with you.
9. Can we discuss about the new deadline?
10. Yesterday I had found the root cause after lunch.
11. If the logs will show an error, I'll know more.
12. Should the system sends an email to the manager?

**Оценка:** 46–52 — отлично, смело идём в пассив · 38–45 — хорошо, перечитай части 1, 2 и 4 · меньше 38 — пройди ещё раз [урок о модальных глаголах](/directions/english/lessons/grammar-modal-verbs-must-should-could-might/) и [урок лексики](/directions/english/lessons/vocabulary-odoo-docs-orm-and-models/) и перепиши раздел квиза, где было больше всего ошибок.

## Часть 6. ✍️ Письменное задание F (130–170 слов)

Ситуация: ночной cron импорта заказов упал, и утром клиент не увидел вчерашние заказы. Ты разобрался: в переопределённом методе *create()* кто-то забыл вызвать *super()* для одного типа заказов, а цикл по заказам делал запрос к базе на каждой итерации и упёрся в таймаут. Напиши сообщение своему **тимлиду** (Slack или письмо): что ты выяснил, что предлагаешь и что нужно от клиента.

Обязательно используй:

- **два вывода о прошлом**: *must have* + V3 и *can't have* + V3, плюс одно *might have* + V3;
- **один** *should have* + V3 (без упрёков конкретному человеку — *we*, процесс);
- **was able to** для того, что тебе удалось сделать;
- правило: *has to / must* и запрет *mustn't*, плюс *don't have to* (что делать не обязательно);
- **вежливую просьбу** к клиенту через *Could you… / Would you mind + -ing*;
- минимум 4 слова из Вт/Ср: *override, call super(), iterate over / loop through, recordset, query, cache, retrieve*;
- *one of the* + мн. ч. и *would like to*.

::: tip
**Чек-лист перед отправкой.** После модального — V1 без *to* · modal + **have** + V3 (не *had*, не *of*) · *can't have*, а не *mustn't have* для вывода · *was able to* для одной удачи · Past Simple для хронологии, Past Perfect только при двух моментах в прошлом · *one of the orders* · *would like **to*** · *override* (не *overwrite*), *inherit from*, *iterate over* · орфография: *schedule, summary, immediately, receive*.
:::

Если есть силы, напиши и ответ на вопрос «Odoo тормозит после релиза» из [урока-собеседования](/directions/english/lessons/interview-odoo-slow-after-release/): это почти готовый текст для настоящего интервью.

Следующий урок: [Грамматика: Passive voice (страдательный залог)](/directions/english/lessons/grammar-passive-voice/).

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A.**

1. mustn't (запрет)
2. don't have to (не обязательно)
3. must (вывод \~95% «да»)
4. can't (вывод \~95% «нет»; не *mustn't*)
5. might / could
6. should
7. must / have to
8. Could
9. have to (после *does* — только *have to*)
10. had to (прошлое — только *had to*)

**B.**

1. Someone **must have changed** the access rights.
2. Ivan **can't have deployed** it — he was on vacation.
3. The cron job **might / could have failed** because of a timeout.
4. We **should have tested** the migration on staging.
5. We **could have lost** all the data.
6. We **were able to restore** the backup in 20 minutes.
7. The client **can't have read** the spec.
8. We **should have warned** the client before the release.

**C.**

1. recordset
2. override
3. enforce
4. bypass
5. singleton
6. invalidate
7. prefetch
8. yields
9. populates
10. retrieve

Лишние: schema, inheritance.

**D.**

1. to
2. to
3. from
4. over
5. to
6. to
7. — (discuss без about)
8. by
9. on
10. — (approve без of)
11. in
12. with

**E.**

1. You must **call** super() in your override. (V1 без to)
2. **Do we have to** deploy it today? (must не используется с do)
3. The bug **can't be** in our module. (вывод «точно нет» — can't)
4. Someone must **have deleted** the records last night. (modal + have + V3)
5. We should **have tested** the migration on staging. (should've = should have)
6. Finally, we **were able to fix** the bug on Friday night. (одна удача)
7. One of the **modules** has a broken dependency. (one of + мн. ч.)
8. I would like **to discuss** the specification with you. (would like + to)
9. Can we **discuss the new deadline**? (discuss без about)
10. Yesterday I **found** the root cause after lunch. (один момент — Past Simple)
11. If the logs **show** an error, I'll know more. (после if — Present)
12. Should the system **send** an email to the manager? (после модального — V1)

</details>
