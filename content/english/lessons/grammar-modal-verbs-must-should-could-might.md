---
title: 'Грамматика: модальные глаголы must, should, could, might'
slug: grammar-modal-verbs-must-should-could-might
direction: english
module: week-7
order: 20
level: intermediate
kind: lesson
est_minutes: 30
summary: 'Грамматика: модальные глаголы must, should, could, might. Правило, примеры из рабочей практики IT, упражнения с ключами и письменное задание.'
outcomes:
- Две оси модальных
- 'Форма: три железных правила'
- Обязанность и совет
- mustn't ≠ don't have to
prerequisites: []
tags:
- english
- grammar
- b1-b2
applies_to: []
sources: []
lang: ru
status: published
updated: 2026-12-09
---

Тема — **модальные глаголы** ***must, should, could, might*** (и их соседи *have to, can, may*). Модальные показывают, **насколько ты уверен** и **насколько ты настаиваешь**. Это ровно то, что нужно на созвоне по ТЗ (*We could add a computed field. That shouldn't take long*.), при разборе бага (*It must be the access rights. Someone must have changed the config*.) и при чтении документации Odoo, где *must* и *should* — это разные уровни требований.

Время: теория — 10–12 минут, упражнения A–D — 10 минут, задание E (10 своих предложений) — 10 минут за компьютером.

::: note
**План**. 1) две оси модальных, 2) форма: три железных правила, 3) обязанность и совет: *must / have to / should / could / might*, 4) *mustn't* против *don't have to*, 5) уверенность: шкала от *must be* до *can't be*, 6) прошлое: *must have / should have / could have / might have* + V3, 7) модальные в документации, 8) как звучать с клиентом, 9) произношение, упражнения A–E.
:::

## Часть 1. Две оси модальных

У каждого модального глагола два «режима». Почти все ошибки — от того, что их путают.

| Глагол | Ось 1: надо / стоит / можно (действие) | Ось 2: насколько я уверен (вывод) |
| --- | --- | --- |
| **must** | обязательно, правило: *You **must** call super() in create()*. | почти уверен, \~95%: *It **must** be the access rights*. |
| **have to** | обязанность извне (клиент, закон, дедлайн): *We **have to** migrate by March*. | — (в разговоре иногда *It has to be*…, но тебе пока не нужно) |
| **should** | совет, рекомендация: *You **should** add a test*. | ожидание, \~80%: *The fix **should** be on production by 6 pm*. |
| **could** | вариант, предложение; вежливая просьба: *We **could** add a computed field*. · ***Could** you send the file*? | возможно, \~50%: *It **could** be a caching issue*. |
| **might / may** | мягкий совет: *You **might** want to check the logs*. · *may* = разрешено (в доках) | возможно, \~30–50%: *It **might** be the timezone*. |
| **can't** | не умею / нельзя | уверен, что НЕТ, \~95%: *It **can't** be the server — other users are fine*. |

Вопрос к себе: **я говорю о том, что нужно сделать, — или о том, что, наверное, правда**? Ответ выбирает значение.

## Часть 2. Форма: три железных правила

1. **Без** ***to*** после модального: *must **restart***, *should **check***, *could **try***. ❌ *must to restart*, ❌ *should to check*. (Исключения — не модальные «настоящие»: ***have to***, ***ought to***, ***be able to***, ***need to***.)
2. **Без -s** в 3-м лице: *He **can** read Python*. ❌ *He cans*, ❌ *She musts*. А вот *have to* меняется: *She **has to***.
3. **Без do/does/did** в вопросах и отрицаниях: ***Should** I send the estimate*? · *You **shouldn't** deploy on Friday*. ❌ *Do I must*…? — правильно ***Do** I **have to***…? или (официально) ***Must** I*…?

::: warning
**У** ***must*** **нет прошедшего и будущего времени**. Вчера — ***had to***: *Yesterday I **had to** restart the server twice*. Завтра — ***will have to***: *We **will have to** rewrite this module for Odoo 19*. ❌ *I musted*, ❌ *I will must*.
:::

Связь с ловушкой *would like*: *would* — тоже модальный, но *like* — обычный глагол, поэтому после него *to*: *I would like **to** ask* ✅. А после самого модального *to* не нужно: *Could you **send***… ✅.

## Часть 3. Обязанность и совет

### must или have to?

- **must** — обязанность «изнутри»: так решил я, так требует правило/спецификация, это написано в документации. *I **must** fix this before the demo* (я сам так считаю). *The method **must** return a recordset*.
- **have to** — обязанность «снаружи»: требует клиент, дедлайн, закон, процесс. *We **have to** send the VAT report by the 20th*. *The client **has to** approve the estimate first*.

В речи *have to* встречается гораздо чаще, и он работает во всех временах (*had to, will have to, have had to*). Если сомневаешься — бери ***have to***, не ошибёшься. Разговорный вариант: ***have got to*** / *gotta* — услышишь в сериалах: *I've got to go*.

### should — совет и «по-хорошему так»

- совет: *You **should** add an index on this field*.
- как правильно: *Every model **should** have a \_description*.
- ожидание: *The import **should** take about ten minutes*. · *That **shouldn't** be a problem*.
- предложить помощь вопросом: ***Should** I send you the estimate today*? (= «Мне прислать?»)
- *ought to* = *should*, но формальнее и реже. Пассивно знай, активно используй *should*.

### could и might — варианты и мягкость

- вариант решения: *We **could** use a scheduled action instead of a button*. · *Alternatively, we **could** split the task in two*.
- вежливая просьба: ***Could** you send me an example of the file*? — сильнее и вежливее, чем *Can you*…, и проще, чем *I would like you to*…
- мягкий совет: *You **might** want to clear the browser cache*. · *It **might** be better to wait for the client's answer*.

### can / could / be able to — умение

- *can* — умею сейчас: *I **can** write SQL queries, but I **can't** read Rust*.
- *could* — умел вообще в прошлом: *I **could** read English documentation even at university*.
- **один конкретный успешный случай в прошлом** — ***was able to / managed to***, не *could*: *The server went down, but we **were able to** restore it in ten minutes*. ✅ ❌ *we could restore it in ten minutes*. В отрицании *couldn't* нормально: *We **couldn't** reproduce the bug*.

## Часть 4. mustn't ≠ don't have to

Самая коварная пара. По-русски обе — «не надо», а смысл противоположный.

| Фраза | Смысл | Пример |
| --- | --- | --- |
| **mustn't** | **нельзя**, запрещено | *You **mustn't** push directly to master*. |
| **don't have to** / **don't need to** | **не обязательно**, можно, но не нужно | *You **don't have to** restart the server — the module reloads automatically*. |
| **shouldn't** | не стоит (совет) | *You **shouldn't** deploy on Friday evening*. |
| **needn't** | = don't need to (британское, книжное) | *You **needn't** send the logs, I've found the problem*. |

Проверка: подставь «запрещено». Подходит — *mustn't*. Если смысл «можно не делать» — *don't have to*.

## Часть 5. Уверенность: шкала от «точно да» до «точно нет»

Это язык отладки. Когда ищешь причину бага, ты всё время делаешь выводы — и модальные показывают, насколько ты уверен.

| Уверенность | Как сказать | Пример |
| --- | --- | --- |
| 100% да | *is* | *It **is** the access rights — I checked the groups*. |
| \~95% да | ***must** be* | *He isn't in the Accounting group, so it **must** be the access rights*. |
| \~80%, ожидаю | ***should** be* | *I restarted the worker, so the cron **should** run now*. |
| \~50% | ***could / might / may** be* | *It **might** be the timezone. It **could** also be a caching issue*. |
| \~50% нет | ***might not / may not** be* | *The client **might not** have access to this menu*. |
| \~95% нет | ***can't / couldn't** be* | *It **can't** be the server — other users can open the report*. |
| 100% нет | *isn't* | *It **isn't** the cache — I cleared it twice*. |

::: warning
**Противоположность** ***must be*** **(вывод) — это** ***can't be***, **а не** ***mustn't be***. ✅ *It **can't** be a bug in Odoo — it works on the demo database*. ❌ *It mustn't be a bug in Odoo*. (*mustn't* = «запрещено», а багам ничего не запретишь 🙂)
:::

Про процесс, который идёт сейчас: модальный + ***be + -ing***: *Don't call him now — he **must be deploying** the release*. · *The cron **might be running** right now*.

***Could*** **в утвердительном выводе — «возможно», а** ***couldn't*** — «**не может быть**»: *It **could** be the network* (может быть) vs *It **couldn't** be the network* (никак не может).

## Часть 6. Прошлое: модальный + have + V3

Для выводов и сожалений о прошлом у модальных одна форма: **modal + have + V3** (*have* не меняется, даже с *he/she*). Это родственник Third Conditional, который разбирался в предыдущих уроках.

| Форма | Смысл | Пример |
| --- | --- | --- |
| ***must have*** V3 | наверняка было (вывод) | *The config is different from yesterday. Someone **must have changed** it*. |
| ***can't / couldn't have*** V3 | точно не было | *Ivan **can't have deployed** it — he was on vacation all week*. |
| ***might / may / could have*** V3 | возможно, было | *The email **might have gone** to spam*. |
| ***should have*** V3 | надо было, но не сделали (сожаление) | *We **should have tested** the migration on a copy of the database*. |
| ***shouldn't have*** V3 | не надо было, но сделали | *I **shouldn't have deployed** it on Friday evening*. |
| ***could have*** V3 | могло случиться, но не случилось / был вариант | *That was close — we **could have lost** all the orders*. · *We **could have used** a computed field instead*. |

::: tip
**Связь с Third Conditional**. *If we **had tested** it on staging, we **wouldn't have broken** production*. = *We **should have tested** it on staging*. Короче и звучит естественно на постмортеме. И снова blameless: ***We** should have*…, а не *You should have*… клиенту или коллеге.
:::

::: warning
**Past Perfect здесь не нужен**. После модального — только ***have*** + V3: ✅ *must have changed*, ❌ *must had changed*, ❌ *must have had changed*. И не пиши ***should of*** — это ошибка «на слух»: *should've* звучит как \[ˈʃʊdəv\], но пишется ***should have***.
:::

## Часть 7. Модальные в документации

Технические тексты используют модальные как уровни требований. В спецификациях это даже стандартизировано — **RFC 2119**: MUST, MUST NOT, SHOULD, SHOULD NOT, MAY.

| В доках | Значит | Как читать |
| --- | --- | --- |
| **must / must not** | обязательно / запрещено | нарушишь — сломается |
| **should / should not** | настоятельно рекомендуется | можно отступить, если точно знаешь зачем |
| **may** | разрешено, по желанию | опционально |
| **can** | возможно, умеет | описание возможности |

Пример из Odoo Coding Guidelines (раздел про транзакции): «*You should NEVER call cr.commit() yourself, UNLESS you have created your own database cursor explicitly*!» — здесь *should NEVER* капсом почти равно *must not*. В текстах «в стиле Odoo docs» ты встретишь фразы вроде *The method **must** return a recordset*, *Fields **may** be computed*, *Overridden methods **should** call super()*. В следующем уроке, при чтении документации ORM, обращай внимание, какой модальный стоит — это подсказка, насколько строгое правило.

## Часть 8. Как звучать на созвоне с клиентом

*must* в адрес клиента звучит как приказ. Смягчай:

| Жёстко ❌ | Мягко ✅ |
| --- | --- |
| *You must send the data by Friday*. | ***Could** you send the data by Friday*? · *We'**ll need** the data by Friday*. |
| *You must test it yourself*. | *It **might** be a good idea to test it on your side too*. |
| *This is wrong*. | *I think there **might** be a misunderstanding here*. |
| *We will do it with a computed field*. | *One option: we **could** use a computed field*. |
| *It will take two days*. | *It **should** take about two days*. |
| *I would like that you check it*. | ***Could** you check it, please*? / *I'**d like you to** check it*. |

Вопросы-предложения: ***Should** I share my screen*? · ***Shall** we start*? (*shall* — только в вопросах-предложениях с I/we, звучит вежливо и чуть по-британски).

## Часть 9. Произношение

- **mustn't** \[ˈmʌsnt\] — первое *t* не произносится.
- **could / should / would** — *l* немая: \[kʊd\], \[ʃʊd\], \[wʊd\].
- **should've / could've / must've** \[ˈʃʊdəv\], \[ˈkʊdəv\], \[ˈmʌstəv\] — в речи сливаются; пишем полностью: *should have*.
- **can** \[kən\] в утверждении безударное, **can't** \[kɑːnt\] (брит.) / \[kænt\] (амер.) — ударное. Различай по ударению, а не по «t».

## Упражнения

### A. Выбери модальный (12)

Варианты: *must, mustn't, have to / has to / had to, don't have to, should, could, might, can't*. Иногда подходят два — напиши оба.

1. You \_\_\_ call super() when you override create(), otherwise the record won't be created.
2. Tomorrow is a public holiday, so you \_\_\_ come to the daily stand-up.
3. You \_\_\_ push directly to the master branch. Always open a pull request.
4. He isn't in the Accounting group, so it \_\_\_ be the access rights.
5. It \_\_\_ be a server problem — the other users can open the report without any issues.
6. I'm not sure why the cron didn't run. It \_\_\_ be the timezone.
7. You look tired. You \_\_\_ go home — I'll finish the deployment.
8. Our support contract ends in March, so we \_\_\_ migrate to Odoo 18 before then.
9. If the client can't decide, we \_\_\_ offer two options: a quick fix now or a full refactor later.
10. The fix is already on staging, so it \_\_\_ be on production by 6 pm.
11. Last year we \_\_\_ work on weekends because of the big release.
12. \_\_\_ I send you the estimate today, or after the call?

### B. Прошлое: modal + have + V3 (8)

Раскрой скобки, выбери *must have / can't have / might have / should have / could have*.

1. The config file is different from yesterday. Someone \_\_\_ (change) it.
2. Ivan \_\_\_ (deploy) the fix — he was on vacation all week.
3. I'm not sure why the client didn't get the invoice. It \_\_\_ (go) to spam.
4. Running the migration directly on production was a mistake. We \_\_\_ (test) it on a copy of the database.
5. That was close! We \_\_\_ (lose) all the orders from the weekend.
6. The client \_\_\_ (read) my email — he's asking the same question again.
7. Now we have to redo the report. I \_\_\_ (ask) the client about the currency at the start.
8. The pipeline is green, so all the tests \_\_\_ (pass).

### C. Найди и исправь ошибку (10)

1. You must to restart the server after you install the module.
2. He cans read Python, but he can't write it yet.
3. Do we must update the documentation after every release?
4. It mustn't be a bug in Odoo — everything works on the demo database.
5. Someone must had deleted the record before the import.
6. We should of tested it on staging first.
7. The server went down, but luckily I could fix it in ten minutes.
8. One of the module might be broken after the upgrade.
9. I would like ask you a few questions about the requirements.
10. You don't must send the logs, I've already found the problem.

### D. Переведи (5)

1. Тебе не обязательно переписывать весь модуль — достаточно исправить один метод.
2. Может быть, это проблема с кэшем: можешь попробовать очистить ассеты.
3. Это не может быть ошибка клиента — он ничего не менял в настройках.
4. Нам надо было сделать бэкап перед обновлением.
5. Не могли бы вы прислать пример файла для импорта до пятницы?

### E. 10 своих предложений (главное задание)

Напиши 10 предложений про **свою реальную работу** (проект, баги, клиенты, деплой). Схема:

1–2. Два правила на твоём проекте: одно с ***must***, одно с ***have to*** (обязанность извне).<br>3. Что ***mustn't*** делать на проекте (запрещено).<br>4. Что ***don't have to*** делать (необязательно).<br>5–6. Два совета с ***should***: один коллеге-джуну, один — ожидание (*It should take*…).<br>7. Вариант решения для клиента с ***could***.<br>8. Гипотеза о причине бага с ***might*** или ***must be / can't be***.<br>9. Вывод о прошлом инциденте с ***must have*** или ***can't have*** + V3.<br>10. Сожаление о прошлом проекте с ***should have*** + V3 (blameless: *we*).

Проверь себя перед отправкой: нет *to* после модального? нет *-s*? нет Past Perfect после *must/should*? *one of* + мн. ч.?

::: note
Удобнее за компьютером.
:::

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A**.

1. must (правило из документации / кода)
2. don't have to (не обязательно)
3. mustn't (запрещено)
4. must (вывод \~95%)
5. can't (вывод «точно нет»)
6. might / could (гипотеза \~50%)
7. should (совет)
8. have to (обязанность извне — контракт)
9. could (вариант решения); *might* тоже возможно
10. should (ожидание)
11. had to (у *must* нет прошедшего)
12. Should (предложение: «Мне прислать…?»)

**B**.

1. must have changed
2. can't have deployed / couldn't have deployed
3. might have gone / may have gone / could have gone
4. should have tested
5. could have lost
6. can't have read / couldn't have read
7. should have asked
8. must have passed

**C**.

1. You must **restart** the server… (без to)
2. He **can** read Python… (без -s)
3. **Do we have to** update… / **Must we** update… (без do с must)
4. It **can't** be a bug in Odoo… (вывод «точно нет»)
5. Someone must **have deleted**… (modal + have + V3)
6. We should **have** tested it… (не *of*)
7. …luckily I **was able to / managed to** fix it in ten minutes. (один успешный случай)
8. One of the **modules** might be broken… (one of + мн. ч.)
9. I would like **to ask** you… (или *Could I ask you*…?)
10. You **don't have to / don't need to** send the logs… (не обязательно)

**D**. (возможны варианты)

1. You don't have to rewrite the whole module — it's enough to fix one method. / …you only need to fix one method.
2. It might be a caching issue — you could try clearing the assets.
3. It can't be the client's mistake — he didn't change anything in the settings.
4. We should have made a backup before the upgrade.
5. Could you send (me) an example of the import file by Friday?

</details>
