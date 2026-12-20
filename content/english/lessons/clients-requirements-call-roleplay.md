---
title: 'Общение с клиентом: созвон по ТЗ (ролевая игра)'
slug: clients-requirements-call-roleplay
direction: english
module: week-7
order: 50
level: intermediate
kind: lesson
est_minutes: 30
summary: 'Общение с клиентом: созвон по ТЗ в формате ролевой игры — уточняющие вопросы, фразы для обсуждения требований и ключи.'
outcomes:
- Структура созвона по ТЗ
- 18 фраз для созвона
- Модальные на созвоне
- Образец диалога
prerequisites: []
tags:
- english
- clients
- speaking
- b1-b2
applies_to: []
sources: []
status: published
updated: 2026-12-20
lang: ru
---

---

Тема — **созвон с клиентом по ТЗ** (ролевая игра). Раньше мы писали клиентам письма: уточняющее, статус, задержка. Сегодня — живой разговор, где нет времени подбирать слова: клиент рассказывает, что хочет, а ты должен по ходу уточнить детали, мягко возразить, предложить стандартное решение Odoo и в конце подвести итог.

Это день, где работают **модальные глаголы** из [урока грамматики недели](/directions/english/lessons/grammar-modal-verbs-must-should-could-might/): *Could you…? Should the system…? Does it have to…? It might… That shouldn't be a problem.* Плюс слова недели: *model, field, constraint, override, record*. Время: 25–30 минут (разбор 12–15, упражнения A–D 8–10, ролевая игра E — 10 минут за компьютером).

::: note
**План урока.** 1) структура созвона по ТЗ (5 этапов), 2) 18 фраз по этапам, 3) модальные на созвоне: просьба, сила требования, риск, мягкое предложение, 4) косвенные вопросы и «выживание» на звонке, 5) образец диалога, 6) упражнения A–D (самопроверка), 7) E1 — ролевая игра письменно, E2 — письмо-итог после созвона.
:::

## Часть 1. Структура созвона по ТЗ

Цель созвона — выйти из него с **понятными требованиями, списком открытых вопросов и следующим шагом**. Не с «ну, вроде договорились».

| Этап | Что делаешь | Типичная фраза |
| --- | --- | --- |
| 1. Open | Приветствие, цель и время | *Thanks for joining. The goal of today's call is to go through the spec for the approval workflow. We have about 30 minutes.* |
| 2. Walk through | Клиент рассказывает, ты слушаешь | *Could you walk me through how purchases are approved now?* |
| 3. Clarify | Уточняешь детали, границы, исключения | *Should the system block the order or just warn the buyer? What should happen if…?* |
| 4. Push back & propose | Возражаешь мягко, предлагаешь стандарт | *I'm afraid that might be difficult by Friday. You might want to consider the standard option first.* |
| 5. Wrap up | Итог, открытые вопросы, следующий шаг | *Let me sum up what we've agreed on. I'll send you a summary after the call.* |

::: warning
Главный навык этапа 3 — **перефразировать**: *So, if I understand correctly, …* Клиент слышит свои требования твоими словами и сразу видит, где вы поняли друг друга по-разному. Это дешевле, чем переделывать модуль после релиза.
:::

## Часть 2. 18 фраз для созвона

### Начать

1. **Thanks for joining.** / **Thanks for making the time.** — спасибо, что подключились. (*make* the time, не *find*.)
2. **The goal of today's call is to + V** — цель сегодняшнего звонка… (*today's call* — притяжательный падеж, артикль не нужен.)
3. **Can everyone see my screen?** / **Let me share my screen.** — видно мой экран? / покажу экран.

### Слушать и направлять

4. **Could you walk me through + noun / how…?** — не могли бы вы рассказать по шагам… (*walk sb through sth*, предлог **through**.)
5. **Could you give me an example?** — пример — лучший способ понять требование.
6. **Sorry, can I jump in here?** — простите, можно вставлю? (вежливо перебить)
7. **Sorry, go ahead.** — заговорили одновременно — уступи.

### Уточнять

8. **So, if I understand correctly, …** / **Let me make sure I've got this right.** — перефразируем.
9. **Should the system + V…, or…?** — как система *должна* себя вести (= чего вы хотите). *Should the system block the order, or just show a warning?*
10. **Does it have to + V…?** / **Is it a must-have or a nice-to-have?** — это обязательно? (вопрос с *Must it…?* звучит книжно — в разговоре *Does it have to…?*)
11. **What should happen if…?** — что должно происходить, если… (после *if* — Present Simple: *if the manager **is** on vacation*.)
12. **Could you tell me who + V / what + S + V…?** — косвенный вопрос: *Could you tell me who approves orders now?* (прямой порядок слов, без *does*.)

### Возражать и предлагать

13. **I'm afraid that might be difficult within this sprint.** — «боюсь» + *might* = мягкое «нет».
14. **You might want to consider + -ing / noun** — возможно, стоит рассмотреть… (самая вежливая рекомендация).
15. **That shouldn't be a problem.** / **That should be fine.** — ожидание: это, скорее всего, ок.
16. **That's outside the current scope, but we could handle it as a change request.** — вне объёма, но можем оформить отдельным запросом.

### Завершить

17. **Let me sum up what we've agreed on.** — подведу итог (*agree **on*** sth; Present Perfect — результат сейчас).
18. **I'll send you a summary after the call, and we'll get back to you with an estimate by Friday.** — следующий шаг + срок (*by* = не позже).

## Часть 3. Модальные на созвоне

| Задача | Модальный | Пример на звонке |
| --- | --- | --- |
| Вежливая просьба | **Could you / Would you mind + -ing** | *Could you share the current form? Would you mind sending the spec again?* |
| Сила требования | **must / has to** (обязательно) → **should** (желательно, ожидается) → **could** (можно, опция) | *It must work for all three companies. It should send an email. It could also post to the chatter.* |
| Что хочет клиент | **Should the system…?** | *Should the system block the confirmation?* |
| Факт о системе | **Will / Does the system…?** | *Will the approval reset if the order is edited?* (вопрос о поведении) |
| Риск, неуверенность | **might / could** | *This might affect the estimate. The order could get stuck.* |
| Ожидание | **should / shouldn't** | *That shouldn't take long — it's a standard setting.* |
| Вывод (дедукция) | **must be / can't be** | *That must be the old version of the spec. That can't be right — the limit was 5,000.* |
| Мягкий совет | **You might want to… / We could… / I'd suggest + -ing** | *I'd suggest starting with the standard approval.* |

::: warning
**Ловушка 1.** *mustn't* = **запрещено**; *don't have to* = **не обязательно**. *Buyers mustn't confirm orders above 20,000* (нельзя) ≠ *Buyers don't have to fill in the vendor reference* (можно не заполнять).  
**Ловушка 2.** Клиенту не говорим *You must…* — звучит как приказ. Лучше: *You'll need to… / It would help if you could…*  
**Ловушка 3.** После модального — голый глагол: *could **walk***, *should **send***, *must **work***. Никаких *to*, *-s*, *-ed*. Исключение — *have to* и *would like **to***.
:::

### Косвенные вопросы: прямой порядок слов

На звонке вопросы звучат мягче через *Could you tell me… / Do you know… / I'm not sure whether…*. Внутри — **порядок как в утверждении**, без *do/does*:

| Прямой вопрос | Косвенный (вежливый) |
| --- | --- |
| *Who approves the orders?* | *Could you tell me who **approves** the orders?* |
| *What happens if the order is edited?* | *Do you know what **happens** if the order is edited?* |
| *Does it apply to all companies?* | *Could you confirm **whether it applies** to all companies?* |
| *When does the director travel?* | *I'm not sure **when the director travels**.* |

### «Выживание» на звонке

- *Sorry, you're breaking up. Could you say that again?* — связь пропадает.
- *Sorry, I didn't catch that last part.* — не расслышал конец.
- *Could you slow down a little, please?* — помедленнее.
- *I'm not sure I follow. Could you give me an example?* — не понимаю, приведите пример.
- *Let me take a note of that.* — запишу.

### Предлоги и артикли дня

- **on** the call (не *in*), **walk** sb **through** sth, **agree on** sth, **in** the spec, **sign off on** sth, **depend on**, **by** Friday, orders **over / above** 5,000.
- **approve** the order (утвердить — без предлога) vs **approve of** sth (одобрять морально). Нам почти всегда нужен первый.
- **discuss** the rules (без *about*), **ask** the client (без *to*).
- **the** spec, **the** director (известные обоим), **a** change request, **an** approval rule, **an** estimate (первое упоминание; *an* перед гласным звуком).

## Часть 4. Образец диалога

Клиент — Mark, руководитель закупок у дистрибьютора (вымышленный пример). Задача: согласование заказов на закупку в Odoo 18.

::: note
Прочитай вслух, по ролям. Найди в диалоге все модальные глаголы и определи, к какой строке таблицы Части 3 относится каждый.
:::

> **Alex:** Hi Mark, thanks for making the time. The goal of today's call is to go through the spec for purchase approvals. We have about thirty minutes.  
**Mark:** Great. Basically, every big order should be approved by a manager.  
**Alex:** Could you walk me through how it works now?  
**Mark:** Right now buyers just send an email and wait. It's a mess.  
**Alex:** I see. And what counts as a "big" order? Could you give me a number?  
**Mark:** Anything over 5,000 euros. Over 20,000, the director has to approve it too.  
**Alex:** So, if I understand correctly, there are two levels: a manager above 5,000 and the director above 20,000. Should the system block the confirmation until the order is approved, or just warn the buyer?  
**Mark:** Block it. Buyers mustn't confirm big orders on their own.  
**Alex:** Got it. Does it have to work for all three companies, or only for the main one?  
**Mark:** All three, with the same limits.  
**Alex:** OK. What should happen if someone edits the order after it's approved?  
**Mark:** Hmm, good question. I guess it should go back for approval.  
**Alex:** That makes sense. I'd suggest resetting the approval only if the total goes up. Otherwise managers might get too many requests.  
**Mark:** Agreed. Oh, and we'd like approvals in Telegram. Can you do that by next Friday?  
**Alex:** I'm afraid that might be difficult within this sprint. It's outside the current scope, but we could handle it as a change request. For now, managers could approve from the email notification or the mobile app.  
**Mark:** Fine, let's do it later.  
**Alex:** By the way, Odoo already has a standard setting for one-level approval. You might want to consider starting with it — that shouldn't take long, and we'll add the second level on top.  
**Mark:** Sounds good.  
**Alex:** Let me sum up what we've agreed on: two approval levels, blocking confirmation, all three companies, and a reset only when the total goes up. The open question is who approves when the director is travelling. I'll send you a summary after the call, and we'll get back to you with an estimate by Friday.  
**Mark:** Perfect. Thanks, Alex.

::: note
Обрати внимание: Alex ни разу не сказал *You must* и *It's impossible*. Отказ по Telegram — это *I'm afraid… might… but we could…*: «нет» + альтернатива. И каждое уточнение начинается с перефразирования или конкретного вопроса *Should…? / Does it have to…? / What should happen if…?*
:::

## Часть 5. Упражнения (самопроверка, ключ внизу)

### A. Вставь модальный (10)

Используй: *must, should, shouldn't, could, might, can't, would* (некоторые — несколько раз).

1. \_\_\_ you walk me through the approval process?
2. \_\_\_ the system block the order, or just warn the buyer?
3. Is this a must-have, or \_\_\_ it wait until phase 2?
4. Approval \_\_\_ be required for every order above 5,000 — it's a company policy, no exceptions.
5. If the manager is on vacation, the order \_\_\_ get stuck for a week.
6. That \_\_\_ be a problem — Odoo already has a standard setting for this.
7. You \_\_\_ want to consider the standard option first.
8. The total \_\_\_ be 20,000 — you said this order was under 10,000.
9. We \_\_\_ not need a separate module if the standard flow covers it.
10. \_\_\_ it be OK if we sent you the summary tomorrow morning?

### B. Сделай вежливым (8)

Перепиши так, как сказал бы на созвоне с клиентом.

1. Repeat that.
2. You must send us the access today.
3. This is impossible by Friday.
4. Your spec is wrong here.
5. That's not in the scope.
6. Wait, I want to say something.
7. I don't understand.
8. Do it the standard way.

### C. Найди и исправь ошибку (10)

1. Could you to walk me through the process?
2. We must to discuss the deadline.
3. Should the system sends an email to the manager?
4. One of the manager have to approve it.
5. I would like discuss the spec with you.
6. Let's discuss about the approval rules.
7. Before the call I had read the spec, and then I had written five questions.
8. It must be ready until Friday.
9. Can you tell me what does happen if the order is edited?
10. We will discuss it in the call, and I'll send you a sumary.

### D. Переведи на английский (5)

1. Не могли бы вы рассказать по шагам, как сейчас согласуются закупки?
2. Это обязательное требование или «желательно»?
3. Если менеджер в отпуске, заказ может зависнуть.
4.
5. Подводя итог: мы договорились о двух уровнях согласования, и я пришлю оценку до пятницы.

## Часть 6. Задание E

### E1. Ролевая игра письменно

Новый клиент — Laura (вымышленная), владелица интернет-магазина. Она хочет, чтобы в Odoo **заказ клиента автоматически резервировал товар, а если товара нет — предлагал аналог**. Ниже её реплики. Напиши свою реплику на каждую (1–3 предложения).

**Требования:** ≥5 разных модальных; ≥2 косвенных вопроса (*Could you tell me…*); 1 перефразирование (*So, if I understand correctly…*); 1 мягкий отказ + альтернатива; финальный итог со следующим шагом и сроком.

1. *Hi Alex! Thanks for joining. So, where do we start?*
2. *When a customer orders something, we want the product to be reserved right away.*
3. *And if it's out of stock, Odoo should offer something similar.*
4. *Similar? Well… same brand, same price, more or less.*
5. *It must also work on the website, not only for our sales team.*
6. *What if the customer doesn't pay for three days? We can't keep the product forever.*
7. *Oh, and can you add AI recommendations? We'd love that by Monday.*
8. *Great. So what happens next?*

### E2. Письмо-итог после созвона (120–160 слов)

Напиши Laura письмо по итогам созвона из E1: **Thanks / What we agreed on / Open questions / Next steps**. Используй *should* для поведения системы, *might* для риска, Present Perfect для *we've agreed on*, *by* + дата для срока. Без *You must*.

::: tip
**Чек-лист перед отправкой:** после модальных — голый глагол? *would like **to***? *one of the + мн. ч.*? Past Simple, а не Past Perfect в простой хронологии? *on the call*, *agree on*, *by Friday*? артикли *the spec / a change request / an estimate*? спеллинг *summary, requirement, approval, inventory*?
:::

Следующий урок: [Собеседование: «Odoo тормозит после релиза. Что будешь делать?»](/directions/english/lessons/interview-odoo-slow-after-release/).

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A.**

1. Could (вежливая просьба)
2. Should (что хочет клиент)
3. could (опция: можно подождать)
4. must (обязательно, без исключений)
5. might / could (риск)
6. shouldn't (ожидание)
7. might (мягкий совет)
8. can't (вывод: невозможно)
9. might (возможно, не понадобится; *may* тоже верно)
10. Would (Second Conditional: *if we sent*)

**B.** (возможны варианты)

1. Sorry, could you say that again? / Could you repeat that, please?
2. It would help a lot if you could send us the access today. / We'll need the access today, if possible.
3. I'm afraid that might be difficult by Friday. We could deliver the first part by Friday and the rest next week.
4. I think there might be a gap in the spec here. Could we go through this part again?
5. I'm afraid that's outside the current scope, but we could handle it as a change request.
6. Sorry, can I jump in here?
7. I'm not sure I follow. Could you give me an example?
8. You might want to consider the standard Odoo option first. / I'd suggest starting with the standard option.

**C.**

1. Could you **walk** me through the process? (после модального — без *to*)
2. We **must discuss** / **need to discuss** the deadline.
3. Should the system **send** an email to the manager? (голый глагол)
4. One of the **managers has** to approve it. (one of + мн. ч., глагол ед. ч.)
5. I would like **to** discuss the spec with you.
6. Let's **discuss the** approval rules. (без *about*)
7. Before the call I **read** the spec, and then I **wrote** five questions. (простая хронология — Past Simple)
8. It must be ready **by** Friday. (*by* = не позже; *until* = длится до)
9. Can you tell me what **happens** if the order is edited? (косвенный вопрос — прямой порядок)
10. We will discuss it **on** the call, and I'll send you a **summary**.

**D.**

1. Could you walk me through how purchase orders are approved now?
2. Is this a must-have or a nice-to-have? / Does it have to be done, or is it optional?
3. If the manager is on vacation, the order might (could) get stuck.
4. Let me make sure I've got this right. / Let me check that I understood correctly.
5. To sum up, we've agreed on two approval levels, and I'll send you the estimate by Friday.

**E1.** Пример (не единственный правильный):

1. Hi Laura, thanks for making the time. The goal of today's call is to go through your requirements for reservations. Could you walk me through how orders are processed now?
2. So, if I understand correctly, the stock should be reserved as soon as the order is confirmed. Could you tell me whether it applies to all products or only to some of them?
3. Got it. Should the system replace the product automatically, or just suggest an alternative to the salesperson?
4. OK. We could define alternatives on each product, so the rules are clear. Could you tell me who would maintain that list?
5. That shouldn't be a problem — website orders use the same sales flow in Odoo. Does it have to work for all warehouses?
6. Good point. We could release the reservation automatically if the order isn't paid within three days. Otherwise the stock might be blocked for too long.
7. I'm afraid that might be difficult by Monday — it's outside the current scope. We could handle it as a change request in the next phase.
8. Let me sum up what we've agreed on: reservation on confirmation, alternatives defined on products, the same flow on the website, and automatic release after three days. I'll send you a summary today and an estimate by Thursday.

**E2.** Пример:

*Hi Laura, Thank you for the call today. Here is a short summary. What we've agreed on: the stock should be reserved as soon as a sales order is confirmed, both by the sales team and on the website. If a product is out of stock, the system should suggest an alternative from a list defined on each product. Unpaid orders should release their reservation after three days. Open questions: could you tell me who will maintain the list of alternatives? Also, should the rule apply to all warehouses? AI recommendations are outside the current scope, but we could handle them as a change request in the next phase. Next steps: once we receive your answers, we'll send you an estimate by Thursday, December 17. Please note that the estimate might change if more product rules are added. Best regards, Alex*

</details>
