---
title: 'Общение с клиентом: письмо о релизе и окне техработ'
slug: clients-release-maintenance-window-email
direction: english
module: week-8
order: 50
level: intermediate
kind: lesson
est_minutes: 30
summary: 'Общение с клиентом: письмо о релизе и окне технических работ — структура, готовые фразы и упражнения с ключами.'
outcomes:
- Шаг 1. Скелет письма о релизе
- Шаг 2. Образец письма
- Шаг 3. Фразы (18)
- Шаг 4. Грамматика письма о релизе
prerequisites: []
tags:
- english
- clients
- writing
- b1-b2
applies_to: []
sources: []
status: published
updated: 2026-12-20
lang: ru
---

Формат урока — **общение с клиентом**. Тема — **письмо клиенту о релизе**: предупредить о деплое и окне техработ, коротко рассказать, что нового (release notes), попросить проверить всё на staging, а после релиза отписаться, что всё прошло хорошо (или что-то пошло не так). Это практика сразу для двух тем недели: **пассив** из [урока грамматики недели](/directions/english/lessons/grammar-passive-voice/) (*the update **will be deployed**, a bug **has been fixed***) и слова из [урока лексики](/directions/english/lessons/vocabulary-deploy-tests-integrations/) (*deploy, staging, production, roll back, downtime*).

Время: разбор письма и фраз — около 10 минут, грамматика и ловушки — 7 минут, упражнения A–D — около 12 минут, письмо E — за компьютером.

::: note
**План.** 1) скелет письма о релизе из 6 блоков; 2) образец письма + плохая версия; 3) 18 фраз: окно работ, downtime, release notes, просьба о UAT, письмо после релиза; 4) грамматика: где пассив, а где актив; время и даты; 5) ловушки; 6) упражнения A–E.
:::

## Шаг 1. Скелет письма о релизе

Клиенту важны три вещи: **когда**, **что для него изменится** (будет ли система недоступна) и **что ему нужно сделать**. Всё остальное — коротко.

| Блок | Зачем | Пример фразы |
| --- | --- | --- |
| 1. Heads-up | одной строкой: что за релиз | I'm writing to let you know that we're planning to release version 2.3 of the warehouse module. |
| 2. When | дата, время, часовой пояс | The update will be deployed to production on Friday, 18 December, from 9 to 10 pm (CET). |
| 3. Impact | простой, что нельзя делать | The system will be unavailable for about 30 minutes. Please avoid creating orders during this time. |
| 4. What's new | release notes, 3–5 пунктов | New: … / Fixed: … / Improved: … |
| 5. Action | что нужно от клиента и к какому сроку | Could you please test the changes on staging by Thursday and confirm that everything works as expected? |
| 6. Close | контакт, следующий шаг | If you have any questions, just let me know. I'll confirm once the release is done. |

Тема письма — конкретная, с датой: **Subject: Planned release of v2.3 – Fri, 18 Dec, 9–10 pm CET**.

## Шаг 2. Образец письма

::: note
**Subject:** Planned release of the WMS module v2.3 – Fri, 18 Dec, 9–10 pm CET

Hi Laura,

I'm writing to give you a heads-up about the next release of the warehouse module (v2.3).

**When:** The update will be deployed to production on Friday, 18 December, from 9 to 10 pm CET. A full backup of the database will be taken before the release.

**Impact:** The system will be unavailable for about 30 minutes. Please make sure that no one is creating deliveries or confirming orders during this time.

**What's new:**

- New: a "Reserved by" field has been added to the transfer form.
- Fixed: an issue where some invoices were duplicated after a partial delivery.
- Improved: the stock report now loads about three times faster.
- Changed: the approval limit can now be set separately for each user.

**What we need from you:** The changes have already been deployed to staging. Could you please test them by Thursday, 5 pm, and confirm that everything works as expected? Your sign-off is needed before we go live.

If anything goes wrong during the release, we will roll back to the previous version, so your data is safe.

If you have any questions, just let me know. I'll confirm once the release is done.

Best regards,  
Alex
:::

Посмотри, где здесь **пассив**: *will be deployed, will be taken, will be unavailable* (это не пассив, а be + прилагательное, но логика та же), *has been added, were duplicated, can be set, have been deployed, is needed*. Везде, где **важно действие, а не кто его делает**, — пассив. А там, где мы **берём ответственность** или **просим клиента**, — актив: *we will roll back, could you please test, I'll confirm*.

::: warning
**Плохая версия — найди, что не так, прежде чем читать разбор:**

*Hello. We would like inform you that tomorrow we had deployed new version. System will not work some time. There are many changes, one of the change is new field. Please to test it until Thursday. Thanks.*
:::

Разбор: **would like to inform** (без to нельзя); **had deployed** — Past Perfect про будущее вообще невозможен → *we are going to deploy / we will deploy / the new version will be deployed*; нет артиклей → *a new version, the system*; «some time» и «many changes» — непонятно, сколько и какие → *for about 30 minutes* + список; **one of the changes is** (мн. ч. после one of, глагол is); **please test** (без to); **until Thursday** → **by Thursday** (крайний срок, а не «продолжать до»). И нет даты, времени, часового пояса и того, что клиенту нужно не делать во время простоя.

## Шаг 3. Фразы (18)

### 3.1. Предупреждение и окно работ

1. **give sb a heads-up about sth** — заранее предупредить. *I'd like to give you a heads-up about tomorrow's release.*
2. **a planned/scheduled release**, **a maintenance window** — запланированный релиз, окно техработ. *The maintenance window is from 9 to 10 pm.* (spelling: main**tenance**, не maintainance)
3. **be deployed to production / to staging** — выкладывается. *The fix will be deployed to production tonight.*
4. **downtime** (uncountable!) — простой. *We expect about 15 minutes **of** downtime.* Не ~~a downtime~~, не ~~downtimes~~.
5. **be unavailable / be down** — недоступна. *The system will be unavailable from 9 to 9:30 pm.*
6. **avoid + -ing** — избегать. *Please avoid creating orders during the release.* (не ~~avoid to create~~)
7. **a backup will be taken / we will back up the database** — бэкап. Существительное *a backup* слитно, глагол *back up* раздельно.
8. **roll back to the previous version** / **a rollback** — откат. *If anything goes wrong, we will roll back.*

### 3.2. Release notes

9. **New: X has been added to Y** — добавлено. *A discount field has been added to the sales order.*
10. **Fixed: an issue where…** — исправлена ошибка, при которой… *Fixed: an issue where invoices were duplicated.*
11. **Improved: X now loads / works faster** — улучшено. *The stock report now loads three times faster.*
12. **X can now be set / configured per user** — теперь можно настроить. *The approval limit can now be set per user.*
13. **Known issue: X is not supported yet** — известная проблема. *Export to Excel is not supported yet; it will be added in v2.4.*

### 3.3. Просьба о проверке (UAT)

14. **Could you please test it on staging by + день/время?** *Could you please test it by Thursday, 5 pm?*
15. **Please confirm that…** / **Please let us know if…** *Please let us know if you notice anything unusual.*
16. **sign-off** (сущ.) / **sign off on sth** (гл.) — одобрение. *Your sign-off is needed before we go live. / Could you sign off on the release by Thursday?*

### 3.4. После релиза

17. **has been successfully deployed** — успешно выложено. *Version 2.3 has been successfully deployed to production. Everything is working as expected.*
18. **We will be monitoring the system** + **keep you posted** — будем следить, буду держать в курсе. *We will be monitoring the system over the weekend and will keep you posted.*

## Шаг 4. Грамматика письма о релизе

### 4.1. Пассив или актив?

| Ситуация | Форма | Пример |
| --- | --- | --- |
| Что будет сделано (план) | will be + V3 | The update **will be deployed** on Friday. |
| Что уже сделано (результат сейчас) | has/have been + V3 | The changes **have been deployed** to staging. |
| Что было в прошлом с моментом | was/were + V3 | The bug **was reported** on Monday. |
| Возможность | can + be + V3 | The limit **can** now **be set** per user. |
| Обязательство без «кто» | needs to be / must be + V3 | The module **needs to be updated** after the release. |
| Мы берём ответственность | актив | **We will roll back** if anything goes wrong. |
| Просим клиента | актив, вежливо | **Could you please test** it? |

### 4.2. Будущее в письме о релизе

- Решённый план с датой: **We are deploying** on Friday (Present Continuous) / **We are going to deploy** / **The update will be deployed**.
- После **if / when / as soon as / once** — Present Simple: *I'll let you know **as soon as** the release **is** done* (не ~~will be done~~). ***If** anything **goes** wrong, we will roll back.*
- **Past Perfect здесь не нужен совсем.** Даже в письме после релиза: *We deployed v2.3 last night* или *v2.3 has been deployed*. Past Perfect — только когда два прошлых момента и важно, что одно случилось раньше: *When the client called, we had already rolled back.*

### 4.3. Время и даты — предлоги

| Предлог | Когда | Пример |
| --- | --- | --- |
| on | день, дата | on Friday, on 18 December |
| at | точное время | at 9 pm, at midnight |
| in | часть дня, месяц | in the evening, in January |
| from … to … | интервал | from 9 to 10 pm |
| for | длительность | for about 30 minutes |
| during | в течение события | during the release / the maintenance window |
| by | крайний срок | by Thursday (не позже) |
| until | до момента, состояние продолжается | The system will be down until 10 pm. |

Без предлога: *this Friday, next week, tonight, tomorrow* (не ~~on this Friday~~ — твоя старая ошибка).

### 4.4. Артикли

- ***a** new version* (первый раз) → ***the** new version* (уже понятно какая).
- ***the** system, **the** database, **the** release* — наша, общая для нас с клиентом.
- ***an** issue, **an** update, **an** ETA* — an перед гласным звуком.
- *downtime, feedback, information* — неисчисляемые, без a и без -s.

## Шаг 5. Ловушки

| ❌ Так не пишем | ✅ Правильно | Почему |
| --- | --- | --- |
| We would like inform you | We would like **to** inform you / I'm writing to let you know | would like + to |
| Tomorrow we had deployed | Tomorrow we **will deploy** / the update **will be deployed** | Past Perfect не про будущее |
| One of the change is… | One of the change**s** is… | one of + мн. ч. |
| Please to test | Please test | после please — голый глагол |
| test it until Thursday | test it **by** Thursday | крайний срок = by |
| a downtime of 30 minutes / downtimes | 30 minutes **of** downtime | неисчисляемое |
| The release was failed | The release **failed** | fail/happen/occur — без пассива |
| The bug was fixed by us | We fixed the bug / The bug has been fixed | by us — лишнее |
| I'll write you when it will be done | I'll let you know **when** it **is** done | после when — Present |
| on this Friday | this Friday | this/next без on |
| maintainance, sheduled, succesfully, unavaliable | maintenance, scheduled, successfully, unavailable | spelling |

## Шаг 6. Упражнения

### A. Вставь слово из списка (10)

*heads-up, downtime, roll back, by, sign-off, avoid, has been added, as soon as, during, unavailable*

1. I'm writing to give you a \_\_\_\_\_\_ about Friday's release.
2. We expect about 20 minutes of \_\_\_\_\_\_.
3. The system will be \_\_\_\_\_\_ from 9 to 9:30 pm.
4. Please \_\_\_\_\_\_ creating new invoices during the release.
5. If anything goes wrong, we will \_\_\_\_\_\_ to the previous version.
6. A new "Delivery date" field \_\_\_\_\_\_ to the order form.
7. Could you please test the changes \_\_\_\_\_\_ Wednesday?
8. Your \_\_\_\_\_\_ is needed before we go live.
9. I'll let you know \_\_\_\_\_\_ the release is done.
10. No one should confirm orders \_\_\_\_\_\_ the maintenance window.

### B. Пассив или актив? Выбери лучший вариант (8)

1. (a) We will deploy the update on Friday. / (b) The update will be deployed on Friday. — для release-анонса, где важна дата.
2. (a) An issue where reports were empty has been fixed. / (b) Our developer Pavel fixed an issue where reports were empty. — для release notes.
3. (a) Could the changes be tested by you? / (b) Could you please test the changes?
4. (a) If anything goes wrong, a rollback will be done. / (b) If anything goes wrong, we will roll back. — когда хочешь показать ответственность.
5. (a) The release was failed because of a migration error. / (b) The release failed because of a migration error.
6. (a) A backup will be taken before the release. / (b) A backup will take before the release.
7. (a) The approval limit can now be set per user. / (b) The approval limit can now set per user.
8. (a) Version 2.3 has been successfully deployed. / (b) Version 2.3 had been successfully deployed. — письмо утром после релиза.

### C. Исправь ошибки (10)

1. We would like inform you about the new release.
2. One of the fix is related to invoices.
3. The update will be deploy on Friday.
4. Please to confirm that everything works.
5. We need your feedback until Thursday.
6. We expect a downtime of 30 minutes.
7. I will write you when the release will be finished.
8. Yesterday we had deployed the hotfix to production.
9. The maintainance window is sheduled on this Saturday.
10. The migration was failed, so we rolled back.

### D. Переведи (5)

1. Обновление будет выложено на продакшн в пятницу с 21:00 до 22:00.
2. Система будет недоступна примерно 15 минут.
3. Не могли бы вы проверить изменения на staging до среды?
4. Исправлена ошибка, при которой некоторые счета дублировались.
5. Версия 2.3 успешно выложена. Мы будем следить за системой в выходные и будем держать вас в курсе.

### E. Письмо (за компьютером)

**E1 (150–200 слов).** Напиши клиенту письмо-анонс релиза. Факты: клиент — Mark (вымышленный), проект — модуль закупок в Odoo 17. Релиз v1.4 во вторник, 22 декабря, с 20:00 до 21:00 CET; простой около 20 минут; в это время нельзя подтверждать purchase orders. Что нового: двухуровневое согласование PO (new), исправлена ошибка с неправильной валютой в RFQ (fixed), отчёт по поставщикам грузится быстрее (improved), экспорт в Excel пока не поддерживается (known issue). Изменения уже на staging — попроси протестировать и дать sign-off до понедельника, 21 декабря, 17:00. Используй минимум **6 пассивных форм**, **one of the…**, **would like to**, **as soon as / if + Present**.

**E2 (60–90 слов).** Письмо после релиза: релиз прошёл, но одна из миграций упала, вы откатились, система работает на старой версии, новая попытка — в четверг. Без паники, честно, с новым планом. Следи за Past Simple (не Past Perfect) и fail без пассива.

::: warning
**Как сдавать.** A–D проверь сам по ключам ниже. Удобнее за компьютером.
:::

Следующий урок: [Собеседование: как ты тестируешь и безопасно выкатываешь изменения](/directions/english/lessons/interview-testing-and-safe-deployment/).

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A.** 1 heads-up · 2 downtime · 3 unavailable · 4 avoid · 5 roll back · 6 has been added · 7 by · 8 sign-off · 9 as soon as · 10 during

**B.** 1 b · 2 a (в release notes не важно, кто чинил) · 3 b (пассив в просьбе звучит странно) · 4 b · 5 b (fail без пассива) · 6 a · 7 a (can be set) · 8 a (результат сейчас — Present Perfect)

**C.**

1. We would like **to** inform you about the new release.
2. One of the **fixes** is related to invoices.
3. The update will be **deployed** on Friday.
4. Please **confirm** that everything works.
5. We need your feedback **by** Thursday.
6. We expect **30 minutes of downtime** / downtime of about 30 minutes.
7. I will **let you know** when the release **is** finished.
8. Yesterday we **deployed** the hotfix to production.
9. The **maintenance** window is **scheduled for this Saturday**.
10. The migration **failed**, so we rolled back.

**D.** (возможны варианты)

1. The update will be deployed to production on Friday from 9 to 10 pm.
2. The system will be unavailable for about 15 minutes.
3. Could you please test the changes on staging by Wednesday?
4. Fixed: an issue where some invoices were duplicated.
5. Version 2.3 has been successfully deployed. We will be monitoring the system over the weekend and will keep you posted.

**E2 — пример (одна из возможных версий):**

*Hi Mark, a quick update on last night's release. The deployment started on time, but one of the data migrations failed, so we rolled back to the previous version. No data was lost, and the system is working normally on v1.3. We have already found the cause and fixed it on staging. We would like to try again on Thursday, 24 December, at 8 pm CET, if that works for you. I'll confirm as soon as the release is done. Sorry for the inconvenience.*

</details>
