---
title: 'Собеседование: «Odoo тормозит после релиза. Что будешь делать?»'
slug: interview-odoo-slow-after-release
direction: english
module: week-7
order: 60
level: intermediate
kind: interview
est_minutes: 30
summary: 'Собеседование: как по-английски структурно ответить на вопрос о деградации производительности Odoo после релиза. Фразы, образец ответа и упражнения.'
outcomes:
- Что на самом деле проверяет интервьюер
- 'Структура: 5 блоков'
- 'Модальные: шкала уверенности'
- Твои ловушки сегодня
prerequisites: []
tags:
- english
- interview
- speaking
- b1-b2
applies_to: []
sources: []
status: published
updated: 2026-12-20
lang: ru
---

---

Вся неделя была про модальные глаголы и ORM: [модальные глаголы](/directions/english/lessons/grammar-modal-verbs-must-should-could-might/) — *must / should / could / might* (и past modals *must have V3*), [слова документации Odoo](/directions/english/lessons/vocabulary-odoo-docs-orm-and-models/) (*recordset, query the database, iterate over, cache, bypass the ORM*), [Odoo docs про recordsets и prefetching](/directions/english/lessons/reading-odoo-docs-recordsets-field-access-cache/) (*1000 partners → 1 query*), [созвон с клиентом по ТЗ](/directions/english/lessons/clients-requirements-call-roleplay/). Здесь собираем всё это в ответ на интервью.

В прошлые пятницы были: роль и рабочий день, сложная техническая проблема, проект, которым гордишься, «где ты через пять лет», неясные требования и сорванный дедлайн. Все они были про **твоё прошлое** (Past Simple). Сегодня новый тип — **ситуационный (situational, hypothetical) вопрос**: тебя просят представить ситуацию и рассказать, **как бы ты действовал**. Такие вопросы любят на технических интервью — особенно на senior-позиции, где важен ход мысли, а не готовый ответ.

::: note
**"Imagine a client calls you and says: 'Since yesterday's release, the sales order list in Odoo takes almost a minute to load.' What would you do?"**
:::

Время: 25–30 минут (теория 12–15, упражнения A–C 8–10, главное задание D — за компьютером).

::: note
**План урока.** 1) что проверяет интервьюер, 2) *would*, а не *will*: грамматика ситуационного ответа, 3) структура из 5 блоков, 4) модальные: шкала уверенности и выводы о прошлом, 5) 15 фраз, 6) образец ответа + разбор, 7) твои ловушки, 8) упражнения A–C, 9) главное задание D: твой ответ на 180–220 слов.
:::

## Часть 1. Что на самом деле проверяет интервьюер

| Что проверяют | Как это звучит в хорошем ответе |
| --- | --- |
| Не паникуешь и не лезешь сразу «чинить» код | *I wouldn't start changing code straight away.* |
| Сначала собираешь факты | *My first step would be to ask the client a few clarifying questions.* |
| Мыслишь гипотезами, а не угадываешь | *It might be a non-stored computed field, or it could be a missing index.* |
| Проверяешь гипотезы инструментами | *I'd reproduce it on staging and turn on the profiler.* |
| Думаешь о клиенте и бизнесе | *I'd keep the client in the loop. If the fix takes long, we could roll back.* |
| Делаешь выводы на будущее | *We should have tested it on realistic data, so I'd add a performance check.* |

::: warning
**Три ответа, которые «убивают» тебя:**  

1. *"I will open the code and fix it."* — ни вопросов, ни плана, и ещё *will* вместо *would*.  

2. *"It is the server problem, I will restart it."* — вывод без доказательств (и нет артикля: *a server problem*).  

3. Лекция на 5 минут про индексы PostgreSQL без слова про клиента — интервьюер слышит «технарь, которого нельзя пускать к клиентам».
:::

## Часть 2. Would, а не will: грамматика ситуационного ответа

Вопрос задан в **условном наклонении** — *What **would** you do?* Это скрытый Second Conditional (неделя 6): *If this happened, what would you do?* Поэтому весь ответ — на **would + V1** (в речи — **I'd**).

| Ситуация | Форма | Пример |
| --- | --- | --- |
| Что бы ты сделал | **would / I'd + V1** | *First, **I'd ask** the client when exactly it started.* |
| Чего бы ты **не** делал | **wouldn't + V1** | *I **wouldn't restart** the server without checking the logs.* |
| «Я бы начал с…» | **I'd start by + -ing** | *I'd start **by checking** what changed in the release.* (by + -ing, не *by check*) |
| Первый шаг | **My first step would be to + V1** | *My first step would be **to reproduce** the issue.* |
| Условие внутри | **if / when / as soon as + Present Simple** | *If the fix **takes** more than an hour, we'd roll back.* (не *will take*) |
| Пример из жизни | **Past Simple** | *Actually, something similar **happened** last year: we **added** a computed field…* |

::: warning
**Не путай I'd.** *I'd ask* = I **would** ask (дальше V1). *I'd asked* = I **had** asked (дальше V3) — это Past Perfect, твоя вечная ловушка. В ситуационном ответе тебе почти всегда нужен **I'd + V1**. И *would* — это не *would like*: *I'd check* (я бы проверил) ≠ *I'd like **to** check* (я хотел бы проверить).
:::

Можно и иногда нужно переключиться на *will* — когда говоришь про **факт системы** (zero/first conditional, неделя 5): *If you add a non-stored computed field to a list view, Odoo **computes** it for every row.* Здесь Present Simple — это правило, а не твой план.

## Часть 3. Структура: 5 блоков

| Блок | Что сказать | Грамматика | Пример начала |
| --- | --- | --- | --- |
| 1. Clarify | 3–4 уточняющих вопроса клиенту | would + V1, косвенные вопросы | *My first step would be to ask a few questions: is it slow for everyone or only for some users?* |
| 2. Hypotheses | 2–3 возможные причины, от самой вероятной | must / might / could / can't be | *If it started right after the release, the release **must be** the cause.* |
| 3. Check | как проверишь: staging, профайлер, логи | I'd + V1, then / next | *Then I'd reproduce it on staging with a copy of the production database.* |
| 4. Fix + communicate | исправление и общение с клиентом | if + Present, could / would | *If the fix took long, we could roll back and ship a hotfix later.* |
| 5. Prevent | вывод и защита на будущее | should have V3 + I'd suggest | *We should have tested it on realistic data, so I'd add a performance check.* |

::: warning
**Связки, которые держат структуру:** *First of all… / My first step would be… / Next,… / Then I'd… / Once I know the cause,… / As for the client,… / Finally,… / In the long run,…* Не начинай каждое предложение с *Then* — интервьюер начнёт считать.
:::

## Часть 4. Модальные: шкала уверенности

Это ядро понедельничного урока, только теперь в живой задаче — «детектив» по багу.

### Вывод о настоящем (must be / might be / can't be)

| Уверенность | Модальный | Пример про тормозящий список |
| --- | --- | --- |
| \~95% «наверняка» | **must be** | *It was fast before the release, so the problem **must be** in the new code.* |
| \~50% «возможно» | **might / could / may be** | *It **might be** a missing index, or it **could be** a computed field.* |
| \~95% «точно нет» | **can't be** (НЕ *mustn't be*!) | *It **can't be** the network — other pages load normally.* |

### Вывод о прошлом (modal + have + V3)

| Модальный | Значение | Пример |
| --- | --- | --- |
| **must have V3** | наверняка случилось | *Someone **must have added** a computed field to the list view.* |
| **might / could have V3** | возможно, случилось | *The migration script **might have dropped** an index.* |
| **can't have V3** | точно не случилось | *QA **can't have noticed** it — the test database has only 200 orders.* |
| **should have V3** | надо было, но не сделали (сожаление) | *We **should have tested** it on a copy of the production database.* |

::: warning
**Форма — только have + V3.** ❌ *must had been*, ❌ *might has caused*, ❌ *should of tested* (так слышится *should've*), ❌ *must have went* → ✅ *must have **been***, *might have **caused***, *should **have tested***, *must have **gone***.
:::

### Необходимость: must / have to / mustn't / don't have to

- *We **have to** fix it today — the sales team can't work.* (необходимость из-за обстоятельств; в речи чаще, чем must)
- *We **mustn't** deploy the fix without testing it.* = **нельзя**.
- *We **don't have to** restart the server — upgrading the module is enough.* = **не обязательно**.
- Клиенту не говори *You must…* ([урок о созвоне по ТЗ](/directions/english/lessons/clients-requirements-call-roleplay/)) — *Could you send me…? / It would help if you could…*

## Часть 5. 15 фраз для ответа

Многие слова ты уже знаешь (неделя 2: *reproduce, root cause, workaround, roll back, hotfix*; неделя 7: *query, recordset, prefetch, cache*). Сегодня — как они складываются в связную речь.

| # | Фраза | Заметки | Пример |
| --- | --- | --- | --- |
| 1 | **My first step would be to**  • V1 / **I'd start by**  • -ing | два способа начать; после *by* — *-ing* | *I'd start by checking what changed in yesterday's release.* |
| 2 | **ask a few clarifying questions** | clarify → clar**i**fying (spelling!) | *Before touching the code, I'd ask the client a few clarifying questions.* |
| 3 | **Is it… or…?** / **I'd want to know whether**… | в косвенном вопросе прямой порядок слов | *I'd want to know whether **it is** slow for all users.* (не *whether is it*) |
| 4 | **narrow down** the cause | сузить круг причин; phrasal verb (неделя 10 — подробнее) | *Then I'd narrow down the cause: the view, the server or the database.* |
| 5 | **reproduce** the issue **on staging** | *on* staging / *on* production / *on* a test server | *I'd reproduce the issue on staging with a copy of the production database.* |
| 6 | **a realistic volume of data** | volume — объём (данных); *a large amount of data* (data неисчисляемое) | *A problem like this only shows up with a realistic volume of data.* |
| 7 | **turn on the profiler** / **profile** the request | в Odoo есть встроенный профайлер (developer mode); или `--log-level=debug_sql` | *I'd turn on the Odoo profiler to see how many queries the list issues.* |
| 8 | **check the logs** | logs — мн. ч.; *in the logs* | *I'd check the logs for slow queries and errors.* |
| 9 | **a non-stored computed field** | неделя 5: *store=False* → вычисляется на лету для каждой строки | *A non-stored computed field in a list view is computed for every row.* |
| 10 | **a query inside a loop** / **the N+1 problem** | читается «N plus one»; среда: *search() in a loop* | *A `search()` inside a loop can turn one query into thousands.* |
| 11 | **a missing index** | мн. ч. *indexes* (в доках также *indices*); `index=True` | *The new field is used in a filter, but there's a missing index on it.* |
| 12 | **roll back** the release / **ship a hotfix** | глагол — два слова (*roll back*), сущ. — одно (*a rollback*) | *If the fix takes longer, we could roll back and ship a hotfix tomorrow.* |
| 13 | **keep** the client **in the loop** | держать в курсе; = *keep sb posted* (неделя 6) | *As for the client, I'd keep them in the loop and give them a realistic ETA.* |
| 14 | **put a safeguard in place** / **prevent** it **from happening again** | prevent sth **from**  • -ing | *I'd put a safeguard in place to prevent it from happening again.* |
| 15 | **In my experience,**… / **As for**… | показать опыт / сменить тему | *In my experience, it's usually one of a few things.* |

## Часть 6. Образец ответа + разбор

Прочитай вслух 2 раза. Время — примерно 1 минута 40 секунд, нормальная длина для интервью.

```txt
First of all, I wouldn't start changing code straight away. My first step would
be to ask the client a few clarifying questions: Is it slow for all users or only
for some? Is it only the sales order list, or other views as well? When exactly
did it start? If it started right after the release, the release must be the most
likely cause, and it can't be a general server problem if other pages load normally.

Next, I'd try to reproduce the issue on staging with a copy of the production
database, because a problem like this might not show up on a small test database.
Then I'd narrow down the cause. I'd turn on the Odoo profiler and check how many
queries the list issues. In my experience, it's usually one of a few things:
a non-stored computed field that has been added to the list view, a search()
inside a loop, or a missing index on a new field.

As for the client, I'd keep them in the loop and give them a realistic ETA.
If the fix took more than a couple of hours, we could roll back the release and
ship a hotfix later. Finally, I'd think about prevention. We should have tested
the change on realistic data, so I'd suggest adding a performance check to our
release process.
```

**Разбор:**

- **would / I'd + V1** везде, где ты описываешь план: *I wouldn't start, I'd try, I'd turn on, I'd keep, I'd suggest*.
- **Модальные-выводы**: *must be the most likely cause* (уверенно), *can't be a general server problem* (точно нет), *might not show up* (возможно).
- **Present Simple для фактов системы**: *if other pages **load** normally*, *the list **issues*** queries.
- **Present Perfect Passive**: *a field that **has been added*** — результат релиза виден сейчас (кстати, пассив — тема следующей недели).
- **Second Conditional**: *If the fix **took**…, we **could** roll back* — гипотеза внутри гипотезы. Можно и *If the fix takes…, we'll roll back* — но тогда звучит как реальный план.
- **should have V3** — честный вывод без поиска виноватых: *We should have tested…* (не *The QA should have…*).
- **Артикли**: *a copy of **the** production database* (конкретная база клиента), *a non-stored computed field* (один из), ***the** Odoo profiler* (тот самый, встроенный), *Odoo* без артикля.
- **suggest + -ing**: *I'd suggest **adding*** (не *suggest to add*).

## Часть 7. Твои ловушки сегодня

- **will вместо would.** ❌ *First, I will ask the client…* → ✅ *First, **I'd** ask…* На вопрос *What would you do?* отвечаешь *would*.
- **Past Perfect в рассказе.** Если вставляешь реальный пример: ❌ *Last year we had deployed a module and the list had become slow.* → ✅ *Last year we **deployed** a module, and the list **became** slow.*
- **would like + to.** ❌ *I would like check the logs* → ✅ *I'd like **to** check the logs.*
- **one of + мн. ч. + глагол в ед. ч.** ❌ *One of the field in the list are computed* → ✅ *One of the **fields** in the list **is** computed.*
- **Предлоги.** *discuss **it*** (без about), *explain the reason **to** him* (не *explain him*), *on staging*, *in the logs*, *prevent sth **from** happening*, *start **by** checking*.
- **mustn't ≠ can't.** Вывод «не может быть» — *can't be*. *mustn't* — только запрет.
- **Спеллинг дня:** *clarifying, reproduce, profiler, environment, separately, immediately, performance, index → indexes, query → queries*.

## Часть 8. Упражнения для самопроверки

### A. Выбери модальный (10 предложений)

1. The list was fast before the release, so the problem \_\_\_ be related to the new code. (must / might)
2. It \_\_\_ be the network — the other pages load normally. (mustn't / can't)
3. I'm not sure yet. It \_\_\_ be a missing index, or a non-stored computed field. (might / must)
4. In the interview: "First, I \_\_\_ ask the client a few questions." (will / would)
5. We \_\_\_ roll back on Friday evening without telling the client. (mustn't / don't have to)
6. The only change in the list is a new column, so someone \_\_\_ have added a computed field there. (must / can't)
7. QA \_\_\_ have noticed it — the test database has only 200 orders. (can't / must)
8. We \_\_\_ have run a performance test before the release. Lesson learned. (should / must)
9. The fix is small, so we \_\_\_ be able to ship a hotfix today. (should / mustn't)
10. You \_\_\_ restart the server — upgrading the module is enough. (mustn't / don't have to)

### B. Исправь ошибки (9 предложений)

1. First I would to ask the client when the problem started.
2. It must had been the new computed field.
3. The release might has caused this problem.
4. One of the field in the list view are computed on the fly.
5. I would like check the logs and profile the request.
6. Yesterday we had deployed the new version, and after that the list had become slow.
7. I would discuss about it with the client and explain him the reason.
8. We should of tested it on a copy of production database.
9. If the client will send me the logs, I will look at them immediatly.

### C. Переведи на английский

1. Скорее всего, проблема в новом вычисляемом поле — до релиза список работал быстро.
2. Это не может быть сеть: остальные страницы открываются нормально.
3. Сначала я бы воспроизвёл проблему на стейджинге с копией продакшен-базы.
4. Нам следовало проверить это на реальном объёме данных.
5. Если исправление займёт больше часа, мы можем откатить релиз.

## Часть 9. Главное задание D: твой ответ (лучше за компьютером)

Напиши свой ответ на вопрос **"Imagine a client says that since yesterday's release the sales order list in Odoo takes almost a minute to load. What would you do?"**, 180–220 слов. Как на настоящем интервью.

- Пройди все 5 блоков: Clarify → Hypotheses → Check → Fix + communicate → Prevent.
- Не копируй образец: используй **свои** инструменты и привычки (как ты реально ищешь медленные места в Odoo — логи, `debug_sql`, профайлер, `EXPLAIN ANALYZE`, что-то ещё?).
- Минимум 3 вывода с модальными: *must be*, *might / could be*, *can't be*; и одно *must / might have + V3*.
- Минимум 6 фраз из части 5 и 3 слова недели (*query, recordset, prefetch, cache, iterate over, bypass the ORM…*).
- Одно *should have + V3* в блоке Prevent — без упрёков коллегам.
- Бонус: одно-два предложения с реальным примером из твоей практики в Past Simple (*Something similar happened last year: …*).

### Чек-лист перед отправкой

- [ ] план — *would / I'd + V1*, не *will*; *I'd start by + -ing*
- [ ] *must be / might be / can't be*; прошлое — *modal + have + V3* (не *had*, не *of*)
- [ ] после *if / when / as soon as* — Present Simple, не *will*
- [ ] реальный пример — Past Simple; Past Perfect только для «уже к тому моменту»
- [ ] *one of the* + мн. ч. + глагол в ед. ч.; *I'd like **to*** + V1
- [ ] *discuss it*, *explain sth to sb*, *on staging*, *in the logs*, *prevent sth from + -ing*, *suggest + -ing*
- [ ] артикли: *a copy of the production database*, *a missing index*, *the release* (известный), *Odoo* без артикля
- [ ] спеллинг: clarifying, reproduce, profiler, performance, immediately, queries

A, B и C проверь сам по ключу ниже. Задание D удобнее делать за компьютером.

Следующий урок: [Аудирование: Silicon Valley, S1E3 «Articles of Incorporation»](/directions/english/lessons/listening-silicon-valley-s1e3/).

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A.**

1. must (было быстро до релиза → уверенный вывод)
2. can't (вывод «точно нет»; *mustn't* — это запрет)
3. might (не уверен → возможность)
4. would (ответ на *What would you do?*)
5. mustn't (= нельзя; *don't have to* = не обязательно — смысл другой)
6. must (единственное изменение → наверняка)
7. can't (200 заказов — точно не могли заметить)
8. should (надо было, но не сделали)
9. should (ожидание: «должны успеть»)
10. don't have to (не обязательно; *mustn't* = запрещено)

**B.**

1. First I **would ask** the client when the problem started. (would + V1 без to)
2. It must **have been** the new computed field. (modal + have + V3)
3. The release might **have caused** this problem. (might have + V3)
4. One of the **fields** in the list view **is** computed on the fly. (one of + мн. ч., глагол в ед. ч.)
5. I would like **to** check the logs and profile the request. (would like + to)
6. Yesterday we **deployed** the new version, and after that the list **became** slow. (простой рассказ — Past Simple, без Past Perfect)
7. I would discuss **it** with the client and explain the reason **to him**. (discuss без about; explain sth to sb)
8. We should **have** tested it on a copy of **the** production database. (should have, не should of; артикль)
9. If the client **sends** me the logs, I will look at them **immediately**. (после if — Present; спеллинг immediately)

**C.** (возможные варианты)

1. The problem must be in the new computed field — the list was fast before the release.
2. It can't be the network: the other pages load normally.
3. First, I'd reproduce the issue on staging with a copy of the production database.
4. We should have tested it on a realistic volume of data.
5. If the fix takes more than an hour, we can (could) roll back the release.

</details>
