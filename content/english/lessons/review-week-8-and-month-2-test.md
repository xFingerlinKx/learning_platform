---
title: 'Повторение: неделя 8 и тест за месяц 2'
slug: review-week-8-and-month-2-test
direction: english
module: week-9
order: 10
level: intermediate
kind: practice
est_minutes: 30
summary: 'Повторение недели 8 и тест за месяц 2: Passive voice, лексика деплоя и тестов, письма клиентам и ответы на собеседовании, с ключами.'
outcomes:
- Твои ловушки
- Тест Месяца 2 (A–F, 60 баллов)
- Как оценить результат
- 'Passive: be + V3 во всех временах'
prerequisites: []
tags:
- english
- review
- test
- b1-b2
applies_to: []
sources: []
status: published
updated: 2026-12-27
lang: ru
---

Мы закрываем **неделю 8** (Passive voice, лексика деплоя, тестов и интеграций, чтение Odoo docs «Testing Odoo», письмо клиенту о релизе, интервью про тесты и выкатку, Silicon Valley S1E4) и заодно **Месяц 2** целиком (недели 5–8). Нового материала нет: только то, что уже было, плюс твои постоянные ловушки.

::: note
**Месяц 2 в одном абзаце.** Неделя 5 — *Conditionals 0 и 1* (*If the tests fail, we don't deploy · If the client confirms, I'll send an invite*). Неделя 6 — *Second, Third и Mixed Conditional*, постмортемы без поиска виноватых. Неделя 7 — **модальные глаголы** (*must / have to / mustn't / don't have to / should / could / might / can't*, *modal + have + V3*). Неделя 8 — **Passive voice** (*The fix was deployed · has been tested · should have been backed up*). Фоном — Odoo docs (ORM, recordsets, тесты), клиентские письма и созвоны, интервью, Silicon Valley S1E1–S1E4.
:::

Время: части 1–3 — около 10 минут, тест A–F — около 20, письменное задание G — 10–15 минут за компьютером.

::: note
**План.** 1) шпаргалка: Passive и весь Месяц 2 на одном экране, 2) ключевые слова недели 8 по дням, 3) твои ловушки, 4) тест Месяца 2 (A–F, 60 баллов), 5) письменное задание G (10 баллов), 6) как оценить результат, 7) что дальше.
:::

## Часть 1. Шпаргалка

### 1.1. Passive: be + V3 во всех временах

Формула одна: **be** (в нужной форме и времени) + **V3**. Агента (*by …*) называем, только если он важен; инструмент — *with*.

| Время | Форма | Пример из твоей работы |
| --- | --- | --- |
| Present Simple | **am / is / are**  • V3 | *The invoices **are sent** automatically every Monday.* |
| Past Simple | **was / were**  • V3 | *The bug **was fixed** yesterday evening.* |
| Present Continuous | **is / are being**  • V3 | *A new version **is being deployed** to staging right now.* |
| Present Perfect | **has / have been**  • V3 | *Version 2.3 **has been deployed** to production.* |
| Future | **will be**  • V3 | *The patch **will be released** tomorrow at 9 pm.* |
| Модальный | **must / should / can be**  • V3 | *All changes **must be reviewed** before merging.* |
| Модальный, прошлое | **should have been**  • V3 | *The data **should have been backed up** before the migration.* |
| Past Perfect (редко!) | **had been**  • V3 | *When I logged in, the server **had** already **been restarted**.* (два момента в прошлом) |

::: warning
**Пассива нет** у глаголов без объекта: *fail, happen, occur, arrive, seem, work, time out*. ✅ *The test failed · An error occurred · The request timed out.* ❌ *The test was failed · An error was occurred.* И не теряй **been** / **be**: *has **been** deployed*, *should **be** tested*.
:::

### 1.2. Conditionals: пять форм

| Тип | Схема | Когда | Пример |
| --- | --- | --- | --- |
| 0 | If + Present, Present | общий закон, всегда так | *If the tests fail, the pipeline stops.* |
| 1 | If + Present, **will**  • V1 | реальное будущее | *If the client confirms the spec, we'll start on Monday.* |
| 2 | If + **Past**, **would**  • V1 | нереальное / маловероятное сейчас | *If I were you, I'd roll back the release.* |
| 3 | If + **had V3**, **would have** V3 | прошлое, которое не изменить | *If we had tested it on staging, we wouldn't have lost the data.* |
| Mixed | If + **had V3**, **would**  • V1 | прошлая причина → результат сейчас | *If I hadn't cleared the cache, the page would still be slow now.* |

- После *if / when / unless / as soon as* — **никакого will**: *If the client **confirms**…* ❌ *If the client will confirm…*
- *unless* = *if … not*: *Unless you send the logs, I can't find the cause.*
- В Conditional 2 с глаголом *be* после *I / he / she / it* — **were**: *If it **were** faster…*
- *would* + *had V3* в одной части — частая путаница: ❌ *If we would have tested* ✅ *If we **had** tested*.

### 1.3. Модальные: что не перепутать

- **mustn't** = нельзя, **don't have to** = не обязательно. С клиентом вместо *You must…* лучше *You'll need to… / Could you…?*
- **Вывод о настоящем:** *must be* (\~95% «да»), *might / could be* (50%), *can't be* (\~95% «нет»; не *mustn't be*).
- **О прошлом:** *must / can't / might / should have* + V3. В речи *should've* звучит как «should of», но писать надо **have**.
- Разовая удача в прошлом — *was able to / managed to*, не *could*: *We **were able to** reproduce the bug.*
- После модального — V1 без *to*; в вопросе без *do*: *Should we deploy today?* ❌ *Do we should…*

## Часть 2. Ключевые слова недели 8

Не все слова недели, а те, которые стоит удержать. Предлоги важны — они теряются чаще всего.

| День | Слова и фразы |
| --- | --- |
| Пн · Passive | **be supposed to** · **needs to be**  • V3 · **It is recommended to** · **by** (кто сделал) vs **with** (чем сделали) · **get**-passive (*get promoted*) |
| Вт · деплой, тесты, API | **deploy sth to** · **an environment** (орфография!) · **merge sth into** · **a pipeline** · **a dependency** / **depend on** · **a unit test** (a!) · **an integration test** · **pass / fail** (активный залог) · **coverage** (неисчисл.) · **a mock** · **a flaky test** · **an API** / **an endpoint** · **request / response / payload** · **a webhook** · **authenticate with** · **time out** (глагол) / **a timeout** · **retry** |
| Ср · Testing Odoo | **provide support for** · **be inspected for** · **a savepoint** · **without committing** (committing!) · **set up** (гл.) / **a setup** (сущ.) · **once for all** vs **once and for all** · **facilitate sth** (без to) · **be prefixed with** · **have no effect on** / **affect** · **explicitly** · **additive** · **select / deselect tests** · **(un)ambiguous** |
| Чт · письмо о релизе | **give sb a heads-up about** · **a maintenance window** (maintenance!) · **downtime** (неисчисл.) · **be unavailable** · **avoid + -ing** · **back up** (гл.) / **a backup** · **roll back** / **a rollback** · **release notes**: *New / Fixed: an issue where… / Improved / can now be set* · **test it by Thursday** · **sign off on** · **keep you posted** |
| Пт · интервью | **Nothing is deployed to production without…** · **Before a PR is merged into main…** · **are run automatically in CI** · **are mocked** · **We wait for the client's sign-off** · **A backup is taken before every release** · **can be rolled back** · **are closely monitored** · **I would like to automate…** |
| Сб · Silicon Valley S1E4 | **fiduciary duty** · **a seat on the board** · **equity / a stake in** · **go back on a promise** · **regret + -ing** · **be promoted to** · **be put in charge of** · **step up** · **stand up for** · **pitch** · **be distracted by** · **to spite sb** |

::: warning
**Три пары, которые ты уже видел в тестах и релизах.** Глагол из двух слов, существительное — одним: *set up → a setup · back up → a backup · clean up → a cleanup · roll back → a rollback*. И ещё: *affect* (глагол, без предлога) — *effect on* (существительное).
:::

## Часть 3. Твои ловушки

Проверяй по ним каждый свой текст.

| Ловушка | ❌ | ✅ |
| --- | --- | --- |
| **one of**  • мн. число + глагол в **ед.** числе | *One of the tests are failing.* | *One of the tests **is** failing.* |
| **would like**  • **to**  • V1 | *I would like discuss the estimate.* | *I would like **to** discuss the estimate.* |
| **Past Perfect** без двух моментов в прошлом | *We had deployed the fix yesterday.* | *We **deployed** the fix yesterday.* |
| Пассив от глаголов без объекта | *The pipeline was failed.* | *The pipeline **failed**.* |
| **discuss** без предлога | *Can we discuss about the deadline?* | *Can we **discuss** the deadline?* |
| Предлоги деплоя | *deployed on production · merge into · depend from* | *deployed **to**/**in** production · merge **into** · depend **on*** |
| Артикли | *a API · a downtime · a feedback* | ***an** API · some **downtime** · some **feedback*** |
| Неисчисляемые и мн. число | *downtimes · feedbacks · advices* | *downtime · feedback · advice* |
| Орфография | *enviroment · maintainance · authentification · dependancy* | *environment · maintenance · authentication · dependency* |
| **should have**, не *of* | *We should of tested it.* | *We should **have** tested it.* |
| **will** после if | *If the client will confirm…* | *If the client **confirms**…* |
| **can't be**, не *mustn't be* | *It mustn't be the cache.* | *It **can't be** the cache.* |

## Часть 4. Тест Месяца 2 (A–F, 60 баллов)

Делай **без подсказок и без заглядывания в ключи**: цель — увидеть, что реально осталось в голове. Ключи — в самом низу, в закрытом блоке.

### A. Conditionals (10 баллов)

Поставь глагол в скобках в нужную форму.

1. If the tests \_\_\_ (fail), the pipeline stops. (общее правило)
2. If you \_\_\_ (deploy) now, we won't have time to test.
3. If I \_\_\_ (be) you, I would roll back the release.
4. If we \_\_\_ (test) it on staging, we wouldn't have lost the data.
5. If the client \_\_\_ (confirm) the spec by Friday, we'll start on Monday.
6. We \_\_\_ (finish) earlier if the API weren't so slow.
7. If I \_\_\_ (know) about the deadline, I would have started earlier.
8. Unless you \_\_\_ (send) me the logs, I can't find the cause.
9. If we had more QA engineers, we \_\_\_ (release) every week.
10. If I hadn't cleared the cache, the page \_\_\_ (still / be) slow now.

### B. Модальные глаголы (8 баллов)

Выбери правильный вариант.

1. You \_\_\_ fill in this field — it's optional. a) mustn't b) don't have to c) can't
2. The server \_\_\_ be the problem — all the other pages are fast. a) mustn't b) can't c) don't have to
3. We \_\_\_ tested the migration on staging. Now the data is lost. a) should have b) should had c) should of
4. After two hours we finally \_\_\_ reproduce the bug. a) could b) were able to c) can
5. \_\_\_ we deploy today or on Monday? a) Should b) Do we should c) Are we should
6. You \_\_\_ deploy to production without a backup. It's against the rules. a) mustn't b) don't have to c) needn't to
7. Yesterday I \_\_\_ stay late to fix the bug. a) must b) had to c) musted
8. Nobody could log in. Someone \_\_\_ changed the access rights. a) must have b) must had c) must of

### C. Passive (10 баллов)

Поставь глагол в нужную форму. В **одном** предложении пассив **не нужен**.

1. The release \_\_\_ (schedule) for Thursday night. (Present Simple)
2. The invoices \_\_\_ (send) automatically every Monday.
3. The bug \_\_\_ (fix) yesterday evening.
4. A new version \_\_\_ (deploy) to staging right now.
5. The module \_\_\_ (already / test). (Present Perfect)
6. The patch \_\_\_ (deploy) tomorrow evening. (will)
7. All changes \_\_\_ (must / review) before merging.
8. When I logged in, the server \_\_\_ (already / restart). (два момента в прошлом)
9. The data should \_\_\_ (back up) before the migration, but it wasn't.
10. The test \_\_\_ (fail) after my change.

### D. Лексика недель 7–8 (10 баллов)

Вставь слово или фразу. В банке есть **два лишних**.

::: note
**Банк:** maintenance window · flaky · roll back · payload · webhook · downtime · release notes · sign off on · retrieve · override · coverage · authenticate
:::

1. We expect about 15 minutes of \_\_\_ on Saturday night.
2. The test fails once in ten runs without any code change — it's a \_\_\_ test.
3. If the release breaks invoices, we will \_\_\_ to the previous version.
4. The request failed because the \_\_\_ didn't contain the field "sku".
5. The payment provider sends us a \_\_\_ when an invoice is paid.
6. Our test \_\_\_ is about 70%.
7. To change the behaviour of create(), you \_\_\_ the method in your module.
8. Could you \_\_\_ the release by Thursday, 5 pm?
9. The \_\_\_ is from 9 to 10 pm on Saturday.
10. Use search\_fetch() to \_\_\_ records and their fields in a single query.

### E. Предлоги и артикли (10 баллов)

Вставь предлог, артикль или прочерк (—).

1. We'll deploy the fix \_\_\_ production tonight.
2. Please test it on staging \_\_\_ Thursday, 5 pm. (не позже)
3. Our module depends \_\_\_ stock and sale.
4. Merge your branch \_\_\_ main after the review.
5. He was put in charge \_\_\_ the migration.
6. Version 2.3 was released \_\_\_ Friday.
7. The client's system has \_\_\_ API with an endpoint for stock levels.
8. I got \_\_\_ feedback from the client this morning.
9. It works on staging but fails \_\_\_ production.
10. Can we discuss \_\_\_ the new deadline?

### F. Найди и исправь ошибку (12 баллов)

В каждом предложении одна ошибка.

1. One of the tests are failing again.
2. I would like discuss the estimate with you.
3. The error was occurred after the update.
4. If the client will confirm, we start on Monday.
5. We had deployed the fix yesterday evening.
6. We should of tested it on staging.
7. The pipeline was failed because of a missing dependency.
8. Version 2.3 has been deployed on production.
9. There will be a downtime on Saturday night.
10. The data must be backuped before the migration.
11. The bug mustn't be in our module — I've checked everything twice.
12. Can we discuss about the new requirements?

## Часть 5. Письменное задание G (10 баллов, 130–170 слов, за компьютером)

**Ситуация.** Вчера вечером был релиз, после него синхронизация со складом не работала два часа. Заказы не уходили на склад, пока ты не откатил изменения. Напиши **тимлиду** короткий отчёт об инциденте.

В тексте должны быть:

- минимум **3 глагола в Passive** (что было сделано: *was rolled back, was restored, has been fixed*);
- одно **условное предложение** типа 3 или 2 (*If we had tested… / If we were to…*);
- *should have / must have / might have* + V3 (причина и что надо было сделать);
- *one of the* + мн. число + глагол в ед. числе, и *I would like to* (что предлагаешь);
- Past Perfect — **не больше одного раза**, и только если есть два момента в прошлом;
- без *discuss about*, без *a downtime*, *in production*, *on staging* — проверь по списку ловушек.

::: warning
**Скелет:** 1) что случилось и когда (Past Simple), 2) влияние (*No orders were sent…*), 3) что было сделано (Passive), 4) вероятная причина (*must have / might have*), 5) что надо было сделать иначе (*If we had… / We should have…*), 6) предложение на будущее (*I would like to…*).
:::

## Часть 6. Как оценить результат

| Баллы A–F | Что это значит | Что делать |
| --- | --- | --- |
| 54–60 | Месяц 2 усвоен отлично | Идём в Reported speech без остановки |
| 45–53 | Хорошо, есть пара слабых мест | Посмотри, в каком разделе больше ошибок, и перечитай урок этой темы |
| 36–44 | Фундамент шатается | Перечитай части 1 и 3 и через пару дней перепройди слабый раздел |
| меньше 36 | Нужен повтор | Выпиши, какие разделы провалились, и повтори их отдельно |

Запиши баллы по каждому разделу A–F, предложения, где ошибся, и письмо G.

Следующий урок: [Грамматика: Reported speech (косвенная речь)](/directions/english/lessons/grammar-reported-speech/).
  

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A.**

1. fail (Present Simple)
2. deploy (после if — Present Simple)
3. were
4. had tested
5. confirms (без will)
6. would finish
7. had known
8. send (unless + Present)
9. would release
10. would still be (Mixed: прошлая причина → сейчас)

**B.**

1. b) don't have to
2. b) can't
3. a) should have
4. b) were able to (одна конкретная удача)
5. a) Should
6. a) mustn't
7. b) had to
8. a) must have

**C.**

1. is scheduled
2. are sent
3. was fixed
4. is being deployed
5. has already been tested
6. will be deployed
7. must be reviewed
8. had already been restarted (Past Perfect оправдан: два момента в прошлом)
9. have been backed up (should have been backed up)
10. failed (fail — без пассива!)

**D.**

1. downtime
2. flaky
3. roll back
4. payload
5. webhook
6. coverage
7. override
8. sign off on
9. maintenance window
10. retrieve  
Лишние: release notes, authenticate.

**E.**

1. to (deploy to production; in production тоже допустимо)
2. by
3. on
4. into
5. of
6. on
7. an (API — гласный звук)
8. — (feedback неисчисляемое)
9. in
10. — (discuss без предлога)

**F.**

1. One of the tests **is** failing again.
2. I would like **to** discuss the estimate with you.
3. The error **occurred** after the update. (нет пассива)
4. If the client **confirms**, we start on Monday. / …we'll start on Monday.
5. We **deployed** the fix yesterday evening. (Past Simple)
6. We should **have** tested it on staging.
7. The pipeline **failed**… (нет пассива)
8. …has been deployed **to** production.
9. There will be **some downtime** on Saturday night. (неисчисляемое)
10. …must be **backed up** before the migration. (глагол из двух слов)
11. The bug **can't be** in our module…
12. Can we **discuss** the new requirements?

</details>
