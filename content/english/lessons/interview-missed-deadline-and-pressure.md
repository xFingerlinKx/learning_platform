---
title: 'Собеседование: сорванный дедлайн и работа под давлением'
slug: interview-missed-deadline-and-pressure
direction: english
module: week-6
order: 60
level: intermediate
kind: interview
est_minutes: 30
summary: 'Собеседование: сорванный дедлайн и работа под давлением. Структура ответа, фразы, образец ответа с разбором, упражнения и письменное задание.'
outcomes:
- Что на самом деле хочет услышать интервьюер
- 'Структура: STAR + Lesson (5 блоков)'
- 15 фраз для ответа
- Conditionals в ответе — с умом
prerequisites: []
tags:
- english
- interview
- b1-b2
applies_to: []
sources: []
lang: ru
status: published
updated: 2026-12-09
---

Тема про то, что идёт не по плану: Second и Third Conditional (постмортемы), лексика инцидентов и сроков (*outage, mitigate, escalate, an ETA, behind schedule, miss a deadline, slip, an extension*), Python Logging HOWTO, письмо клиенту о задержке. Здесь всё это собирается в один ответ на интервью.

Один из самых частых поведенческих (behavioral) вопросов:

::: note
"**Tell me about a time you missed a deadline — or almost missed one. How do you work under pressure**?"
:::

Это неприятный вопрос: хочется сказать «я никогда не срываю сроки». Не надо. Интервьюер знает, что сроки срываются у всех. Он проверяет, **как** ты себя ведёшь, когда всё идёт плохо. У тебя есть идеальный материал: оценки задач, деплой, срочные баги у клиентов на Odoo. Время: 25–30 минут.

::: note
**План урока**. 1) что проверяет интервьюер и какие ответы «убивают», 2) структура STAR + урок (5 блоков) и карта времён, 3) 15 фраз, 4) Third и Second Conditional в ответе — без упрёков, 5) образец ответа + разбор, 6) упражнения A–C, 7) главное задание D: твой ответ на 180–220 слов.
:::

## Часть 1. Что на самом деле хочет услышать интервьюер

| Что проверяют | Что это значит для твоего ответа |
| --- | --- |
| Честность и ответственность | Ты признаёшь свою часть проблемы: *I underestimated the task*. Не валишь всё на клиента, тестировщика или «легаси». |
| Ранняя коммуникация | Самое важное. Ты предупредил **заранее**, а не в день дедлайна: *As soon as I realized we were behind schedule, I gave the client a heads-up*. Это ровно письмо клиенту о задержке. |
| Действия под давлением | Не паника и не «сидел ночами молча», а план: расставил приоритеты, урезал scope, нашёл workaround, попросил помощи или продления. |
| Выводы | Что ты делаешь **теперь** иначе: буфер в оценках, раннее предупреждение о рисках, деплой не в пятницу вечером. |
| Английский недели | Past Simple для истории, слова из [урока 38](/directions/english/lessons/vocabulary-problems-incidents-deadlines/), Third Conditional для вывода (*If I had flagged the risk earlier*, …), Present Simple для «как я работаю теперь». И частые ловушки: Past Perfect, артикли, предлоги, *one of*  • мн.ч., *would like to*. |

::: tip
**Три ответа, которые «убивают» тебя на интервью**:<br>

1. "*I have never missed a deadline*." — звучит либо как неправда, либо как отсутствие опыта.<br>
2. "*It was the client's fault, they had sent the data too late*." — перекладывание вины (и лишний Past Perfect).<br>
3. "*I worked 16 hours a day and finished it*." — героизм вместо процесса; интервьюер слышит «он не умеет планировать и не просит помощи».
:::

## Часть 2. Структура: STAR + Lesson (5 блоков)

STAR — стандарт для behavioral-вопросов (Situation, Task, Action, Result). Мы добавляем пятый блок — Lesson, и именно он делает ответ сильным. Подробно STAR будет в неделе 10, здесь — первое знакомство.

| Блок | Что сказать | Время | Пример начала |
| --- | --- | --- | --- |
| 1. Situation | контекст в 1–2 предложениях: проект, клиент, дедлайн | **Past Simple** | A couple of years ago I was responsible for a migration from Odoo 14 to Odoo 16 for a retail client. |
| 2. Problem | что пошло не так и почему; твоя часть вины | Past Simple (+ Past Perfect только для «уже к тому моменту») | Halfway through, it turned out that one of the custom modules depended on an old API. I had underestimated that part. |
| 3. Action | что ты сделал: предупредил, приоритизировал, договорился | **Past Simple** | As soon as I realized we were behind schedule, I gave the client a heads-up and suggested two options. |
| 4. Result | чем кончилось — честно, с цифрами | Past Simple + *As a result* | As a result, the deadline slipped by three days, but the critical part went live on time. |
| 5. Lesson | вывод и как ты работаешь теперь | **Third Conditional**  • Present Simple | If I had checked the dependencies before estimating, I would have seen the risk earlier. Now I always… |

### Карта времён

```text
A couple of years ago I was responsible for a migration.   <- фон истории          -> Past Simple
It turned out that one module depended on an old API.      <- что выяснилось       -> Past Simple, НЕ had turned out
We were testing the module when the client called.         <- процесс + событие    -> Past Continuous + Past Simple
By the time we found the issue, we had already lost a week. <- "уже к тому моменту" -> Past Perfect (оправдан!)
As a result, the deadline slipped by three days.           <- результат            -> Past Simple
If I had checked it earlier, I would have seen the risk.   <- нереальное прошлое   -> Third Conditional
Now I always add a buffer for integrations.                <- привычка сейчас      -> Present Simple
If it happened again, I would raise the risk on day one.   <- гипотеза             -> Second Conditional
```

::: warning
**Past Perfect — главная ловушка**. В этом вопросе он встречается законно ровно в двух местах:<br><br>• *By the time…, we had already*… — «к тому моменту уже»;<br><br>• в if-части Third Conditional: *If I had checked*…<br><br>Всё остальное — Past Simple: *The client asked → I estimated → we started → it turned out → I told them*. Если сомневаешься — Past Simple почти всегда безопаснее.<br><br>И помни: никогда *would had*, никогда *If I would have known*.
:::

## Часть 3. 15 фраз для ответа

Возьми в свой ответ минимум 7. Слова из [урока 38](/directions/english/lessons/vocabulary-problems-incidents-deadlines/) (*behind schedule, miss / meet a deadline, slip, an extension, an ETA, escalate, mitigate, a workaround, a blocker*) — уже твои, используй их.

| # | Фраза | Зачем / ловушка |
| --- | --- | --- |
| 1 | **miss / meet** a deadline | Не *break a deadline*, не *fail a deadline*. «Уложиться в срок» — *meet the deadline* или *deliver on time*. |
| 2 | **a tight** deadline / **work under** pressure | Предлог **under**: *under pressure*, *under a tight deadline*. Не *in pressure*. И **a** tight deadline — исчисляемое. |
| 3 | **I was responsible for**  • noun / V-ing | *responsible **for** the migration*, *for testing*. Не *responsible of*, не *for to test*. |
| 4 | **I underestimated** the task / the complexity | Честное признание. Пишется слитно: **underestimated**. Существительное — *an underestimate*. |
| 5 | **Halfway through** the project, … | «На полпути». Без *of*: *halfway through the project*, не *halfway through of the project*. Можно и коротко: *Halfway through*, … |
| 6 | we **fell behind** schedule | *fall — fell — fallen*. Без артикля перед *schedule*. Не *felt behind* (feel — felt!). |
| 7 | **As soon as I realized** …, I … | Показывает скорость реакции. Орфография: **realized** (амер.) / realised (брит.) — выбери одну. |
| 8 | **flag a risk** early / **raise** the issue **with** sb | «поднять флажок». *I raised the issue **with** my team lead* — не *to my team lead*. |
| 9 | **give** sb **a heads-up** | Фраза из предыдущего урока. *I gave the client a heads-up two days before the deadline*. |
| 10 | **prioritize** the critical part / **cut** the scope | *We cut the scope to the features they needed for go-live*. *cut — cut — cut*. |
| 11 | **ask for** an extension | *ask **for** sth* — попросить что-то. Но *ask the client* — без предлога. |
| 12 | **push back on** an unrealistic date | «вежливо возразить». *I pushed back on the date and explained the trade-offs*. Хороший знак зрелости. |
| 13 | the deadline **slipped by** two days | **by** = на сколько. *a two-day delay* (через дефис, без *s*). |
| 14 | **take responsibility for** / **own** the mistake | *I took responsibility for the delay*. *own* как глагол — «взять на себя». |
| 15 | **Since then, I** always… | Мостик к выводу. После *Since then* — Present Simple для привычки (*I always add a buffer*) или Present Perfect для изменений (*I've started adding a buffer*). |

## Часть 4. Conditionals в ответе — с умом

| Тип | Где в ответе | Пример |
| --- | --- | --- |
| Third — про себя ✅ | Lesson: что ты сделал бы иначе | *If I **had checked** the old API before estimating, I **would have seen** the risk on day one*. |
| Third — про клиента ❌ | звучит как упрёк, на интервью — красный флаг | <s>*If the client had sent the data on time, we would have finished*.</s> → *The test data arrived later than planned, so*… |
| Mixed | прошлое → результат сейчас | *If I hadn't learned that lesson, I **would** still **be** giving optimistic estimates*. |
| Second | вопрос-продолжение: *What would you do if it happened again*? | *If it **happened** again, I **would** raise the risk with the client in the first week*. |
| First | финал про новую команду (по желанию) | *If I see a risk to the deadline, I'll flag it right away*. |

## Часть 5. Образец ответа

::: note
*Yes, it has happened to me. A couple of years ago I was responsible for a migration from Odoo 14 to Odoo 16 for a retail client, and we had a tight deadline before their busy season*.

*Halfway through, it turned out that one of the custom modules depended on an old API that no longer existed. Honestly, I had underestimated that part: I estimated the migration without checking the dependencies of every module*.

*As soon as I realized we were behind schedule, I raised the issue with my team lead and gave the client a heads-up. I didn't promise to "do it ASAP". Instead, I suggested two options: go live on time with the core sales and inventory flows, or move the whole release by three days. The client chose the first option, so we prioritized the critical part and moved the custom reports to the next week*.

*As a result, the main deadline slipped by only one day, and the reports went live three days later without any incidents*.

*If I had checked the dependencies before estimating, I would have seen the risk in the first week. Since then, I always review the custom code before I give an estimate, and I add a buffer for anything that touches old integrations*.
:::

### Разбор образца

- **Начало** — *Yes, it has happened to me*. Present Perfect: опыт в жизни без даты. Сразу честно, без оправданий.
- **История** — Past Simple: *was, had, turned out, estimated, realized, raised, gave, suggested, chose, prioritized, moved*. Обрати внимание: *didn't promise* (did + V1).
- *I had underestimated that part* — здесь Past Perfect **оправдан**: недооценка случилась **до** того момента, когда «выяснилось». Два момента в прошлом, порядок важен. Но *I estimated the migration* в той же фразе уже Past Simple — это пояснение, а не «раньше-раньше». Если сомневаешься, *I underestimated that part* тоже будет правильно.
- *one of the custom **modules*** — мн.ч. после *one of*. Ловушка.
- *a migration* (впервые) → *the migration* (уже известная); *a tight deadline*; *the client*; *Odoo 16* без артикля.
- *raised the issue **with** my team lead*, *moved the reports **to** the next week*, *slipped **by** one day* — предлоги.
- **Lesson** — Third Conditional про **себя**, затем *Since then, I always*… (Present Simple, привычка) и *before I give* — после *before* Present Simple, не *will give*.

## Часть 6. Упражнения на самопроверку

### A. Поставь правильную форму

1. A couple of years ago I \_\_\_\_\_\_\_ (be) responsible for a tricky deployment.
2. Halfway through the sprint, it \_\_\_\_\_\_\_ (turn out) that the API was deprecated.
3. By the time we \_\_\_\_\_\_\_ (find) the root cause, we \_\_\_\_\_\_\_ (already / lose) two days.
4. As soon as I \_\_\_\_\_\_\_ (realize) we were behind schedule, I \_\_\_\_\_\_\_ (give) the client a heads-up.
5. We \_\_\_\_\_\_\_ (fall) behind schedule because one of the \_\_\_\_\_\_\_ (integration) was blocked.
6. If I \_\_\_\_\_\_\_ (check) the dependencies earlier, I \_\_\_\_\_\_\_ (see) the risk in the first week.
7. If it \_\_\_\_\_\_\_ (happen) again, I \_\_\_\_\_\_\_ (raise) the issue on day one.
8. Since then, I always \_\_\_\_\_\_\_ (add) a buffer before I \_\_\_\_\_\_\_ (give) an estimate.
9. I'd like \_\_\_\_\_\_\_ (tell) you about a time when I missed a deadline.
10. The deadline \_\_\_\_\_\_\_ (slip) by two days, but the critical part \_\_\_\_\_\_\_ (go) live on time.

### B. Найди и исправь ошибку

В каждой фразе одна-две ошибки — из типичных ошибок и фраз урока.

1. I have never broke a deadline.
2. We felt behind schedule and I had told the client about it.
3. I was responsible of one of the biggest module in the project.
4. We worked in a big pressure because of tight deadline.
5. If the client would have sent the data, we would had finished on time.
6. I raised this issue to my team lead and asked an extension.
7. When I will see a risk, I will flag it immediately.
8. As result, deadline slipped on two days.

### C. Переведи на английский

1. Я недооценил сложность задачи и честно сказал об этом тимлиду.
2. Как только я понял, что мы не успеваем, я предупредил клиента.
3. Мы урезали scope и сначала выпустили самую важную часть.
4. Если бы я проверил старый код до оценки, я бы увидел риск раньше.
5. С тех пор я всегда закладываю буфер на интеграции.

## Часть 7. Главное задание D: твой ответ (лучше за компьютером)

Напиши свой ответ на вопрос "**Tell me about a time you missed a deadline (or almost missed one). How do you work under pressure**?", 180–220 слов. Как на настоящем интервью.

- Пройди все 5 блоков: Situation → Problem → Action → Result → Lesson.
- Возьми **реальную** историю из своей работы: оценка, которая оказалась слишком оптимистичной; деплой, после которого что-то упало; срочный баг у клиента; миграция Odoo.
- Признай свою часть: *I underestimated*… / *I didn't check*…. Без упрёков клиенту.
- Покажи раннюю коммуникацию: *As soon as I realized…, I gave … a heads-up*.
- Минимум 7 фраз из части 3 и 3 слова из [урока 38](/directions/english/lessons/vocabulary-problems-incidents-deadlines/) (*behind schedule, slip, an ETA, a workaround, mitigate, escalate*…).
- Lesson: одно Third Conditional про себя + *Since then, I*….
- Бонус: ответь ещё одним предложением на follow-up "*What would you do if it happened again*?" (Second Conditional).

### Чек-лист перед отправкой

- ☐ 5 блоков на месте; есть реальная история и честное признание
- ☐ история — Past Simple; Past Perfect только для «к тому моменту уже» или в if-части Third
- ☐ Third Conditional: *If I had V3, I would have V3* — не *would had*, не *If I would have*
- ☐ после *if / when / as soon as / before* про будущее/привычку — Present Simple, не *will*
- ☐ *miss / meet a deadline*; *fell* (не felt) *behind schedule*; *slipped by*
- ☐ *under pressure*, *responsible for*, *raise sth with sb*, *ask for an extension*, *ask the client*
- ☐ *a tight deadline* → *the deadline*; *one of the* + мн.ч.; *I'd like to* + V1
- ☐ Орфография: deadline, schedule, underestimated, realized, priority, responsible, immediately

A, B и C проверь сам по ключу ниже. Задание D удобнее делать за компьютером.

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A**.

1. was (фон истории — Past Simple)
2. turned out (Past Simple; не *had turned out*)
3. found / had already lost (*by the time* + Past Simple, «к тому моменту уже» — Past Perfect)
4. realized / gave (две последовательные реакции — Past Simple)
5. fell / integrations (*fall — fell*, не *felt*; *one of the* + мн.ч.)
6. had checked / would have seen (Third Conditional)
7. happened / would raise (Second Conditional — гипотеза)
8. add / give (привычка — Present Simple; после *before* не *will*)
9. to tell (*would like* + **to** + V1)
10. slipped / went (Past Simple; *go — went*)

**B**.

1. I have never **missed** a deadline. (miss, не break; и *have + V3*: missed, а не *broke*) — но на интервью лучше так не говорить 🙂
2. We **fell** behind schedule, and I **told** the client about it. (fall-fell; Past Simple, не Past Perfect)
3. I was responsible **for** one of the biggest **modules** in the project. (responsible for; one of the + мн.ч.)
4. We worked **under a lot of** pressure because of **a** tight deadline. (under pressure; *a big pressure* — неисчисляемое, нельзя с *a*; артикль перед deadline)
5. **If we had received the data earlier, we would have finished on time**. (Third: had V3 / would have V3; плюс без упрёка клиенту)
6. I raised this issue **with** my team lead and asked **for** an extension. (raise with; ask for)
7. When I **see** a risk, I flag it immediately. (после when — Present; для привычки и в главной части Present Simple; *I'll flag* тоже допустимо как обещание)
8. As **a** result, **the** deadline slipped **by** two days. (as a result; the deadline; slip by)

**C**. (возможные варианты)

1. I underestimated the complexity of the task and told my team lead about it honestly.
2. As soon as I realized we were behind schedule, I gave the client a heads-up.
3. We cut the scope and released the most important part first.
4. If I had checked the old code before estimating, I would have seen the risk earlier.
5. Since then, I always add a buffer for integrations.

</details>
