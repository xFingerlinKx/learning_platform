---
title: Активности, планы активностей и «залежавшиеся» карточки
slug: crm-activities-and-plans
direction: odoo-functional
module: crm
order: 40
level: intermediate
kind: lesson
est_minutes: 15
summary: Активности и планы активностей, «залежавшиеся» карточки (новое в 19). Модуль «CRM», подготовка к Odoo 19 Functional Certification.
outcomes:
- 'Активность: что это и где её создать'
- Типы активностей
- Планы активностей
- 'Rotting: «залежавшиеся» карточки (новое в Odoo 19)'
prerequisites: []
tags:
- crm
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: CRM activities and activity plans (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/crm/optimize/utilize_activities.html
- title: Activities — Essentials (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/essentials/activities.html
- title: Stages, Days to rot (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/essentials/stages.html
- title: Odoo 19 release notes
  url: https://www.odoo.com/odoo-19-release-notes
status: published
updated: 2026-12-09
lang: ru
---

## 1. Зачем CRM активности и «гниение»

В 2.3 Odoo научился сам оценивать и раздавать лиды. Но opportunity двигается к Won только тогда, когда продавец что-то с ней **делает**. Сегодня три инструмента, которые отвечают на вопрос «что дальше и не забыли ли мы про сделку»:

- **Активности (activities)** — запланированные задачи на записи: позвонить, написать, встретиться, загрузить документ;
- **Планы активностей (activity plans)** — готовые цепочки активностей, которые запускаются одной кнопкой;
- **Rotting («гниение»)** — новое в Odoo 19: карточка, которая слишком долго стоит на одном этапе, подсвечивается красным.

> Главная мысль урока: активности показывают, **что запланировано** (зелёный / оранжевый / красный по сроку), а rotting показывает, что сделка **застряла на этапе**. Это два разных сигнала, и на экзамене их любят путать.

## 2. Активность: что это и где её создать

Активность — follow-up задача, привязанная к записи (модель `mail.activity`). У неё есть **тип**, **Summary**, **Due Date**, **Assigned to** и заметка. Создать её можно:

- из **chatter** — кнопка **Activity** над лентой сообщений;
- из **канбана** — значок часов (clock) внизу карточки → *+ Schedule an activity*;
- из **списка** — колонка Activities (если скрыта — включить через значок настроек колонок справа);
- из **вида Activity** — значок часов среди переключателей видов; наведи на ячейку и нажми **+**.

Форма **Schedule Activity**: выбираешь **Activity Type**, затем **Summary** (например «Discuss Proposal»), **Due Date**, **Assigned to** (по умолчанию — ты сам), *Log a note*. Кнопки:

- **Save** — активность попадает в chatter в блок *Planned Activities*;
- **Mark Done** — сразу записать как выполненную (в chatter появится сообщение о выполнении);
- для типа **Meeting** кнопка **Schedule** открывает календарь: выбираешь слот, Summary становится названием события.

### Цвета и где смотреть все активности

| Цвет | Значение |
| --- | --- |
| 🟢 зелёный | срок в будущем (Planned) |
| 🟠 оранжевый | срок сегодня (Today) |
| 🔴 красный | просрочено (Overdue / Late) |

Цвета одинаковы во всём Odoo. В канбане CRM над каждой колонкой — **полоса прогресса по активностям**: клик по цвету фильтрует карточки этапа (например, только просроченные).

Где видеть свои задачи:

- значок часов в верхней панели — сводка по всем приложениям: Late / Today / Future;
- *CRM ‣ Sales ‣ My Activities* — opportunities, где у тебя есть активности;
- фильтры в поиске пайплайна по активностям (мои, просроченные, на сегодня, будущие);
- *CRM ‣ Reporting ‣ Activities* — анализ **выполненных** активностей: по типу, продавцу, команде, этапу, дате выполнения.

::: note
**Для разработчика:** при Mark Done в Odoo 19 активность не удаляется, а **архивируется** (`active = False`, заполняется `date_done`), а в chatter постится сообщение с подтипом Activities. На этих сообщениях построен отчёт `crm.activity.report`. Состояние в канбане — поле `activity_state` (planned / today / overdue) из `mail.activity.mixin`.
:::

## 3. Типы активностей

*CRM ‣ Configuration ‣ Activity Types* — типы для CRM; полный список всех приложений: *Settings ‣ Discuss ‣ Activity Types*. Готовые типы CRM: **Email**, **Call**, **Meeting**, **To Do**, **Upload Document** (другие приложения добавляют свои).

Поля формы типа (кнопка **New**):

- **Action** — что делает активность: *Upload Document* (ссылка на загрузку файла прямо в активности), *Phonecall* / *Meeting* (можно открыть календарь), *Request Signature* (нужен Sign);
- **Default User** — кому назначать по умолчанию; пусто = тому, кто создаёт;
- **Default Summary** — заголовок, который подставится в активность;
- **Schedule** — срок по умолчанию: число + days / weeks / months, отсчёт *after previous activity deadline* (по умолчанию) или *after previous activity completion date*;
- **Default Note** — инструкция, которая попадёт в активность;
- **Email templates** — шаблоны, которые предлагаются рядом с активностью в chatter.

Все значения по умолчанию можно поменять перед сохранением активности.

::: warning
**Deadline vs completion date.** «after previous activity deadline» считает от **плановой даты** предыдущей активности, даже если её выполнили с опозданием. Если важно, чтобы следующий шаг отсчитывался от фактического выполнения, — выбирай «after previous activity completion date». Классический вопрос.
:::

### Цепочки: Suggest vs Trigger

Блок **Next Activity** → поле **Chaining Type**:

- **Suggest Next Activity** → поле **Suggest**: после выполнения Odoo только **предлагает** следующие типы, продавец выбирает сам;
- **Trigger Next Activity** → поле **Trigger**: при Mark Done следующая активность **создаётся автоматически**.

Срок следующей активности берётся из поля **Schedule** её типа. Для Action = Upload Document поле Chaining Type не показывается.

## 4. Планы активностей

План — готовая последовательность активностей. *CRM ‣ Configuration ‣ Activity Plans* → **New** → форма *Lead Activity Plans*:

- **Plan Name**;
- вкладка **Activities To Create** → *Add a line*: **Activity Type**, **Summary** (пусто = Default Summary типа), **Assignment**, **Interval** + **Units** (days / weeks / months), **Trigger** (*Before Plan Date* / *After Plan Date*).

Assignment:

- **Ask at launch** — ответственный выбирается при запуске плана (поле Responsible); по умолчанию это **тот, кто запускает план**, даже если он не продавец этой opportunity;
- **Default user** — всегда конкретный пользователь (поле **Assigned to** обязательно).

В одном плане можно смешивать оба вида назначения.

### Запуск плана

На opportunity → кнопка **Activity** → в окне вверху выбрать **план** (над списком типов) → появляется **Plan Summary** со всеми шагами → указать **Due Date** (это и есть **дата плана**, сроки шагов пересчитываются от неё) → **Responsible** (для шагов Ask at launch) → **Schedule**. В chatter появляются все активности плана; запускаются и активности, которые срабатывают от них через Trigger.

```javascript
Дата плана = 20.11 (встреча)
Email        2 дня  Before Plan Date -> 18.11
Meeting      0 дней Before Plan Date -> 20.11
Make quote   3 дня  After Plan Date  -> 23.11
```

::: note
Под капотом: `mail.activity.plan` (поле `res_model` = `crm.lead`) и строки `mail.activity.plan.template` (`delay_count`, `delay_unit`, `delay_from` = before/after\_plan\_date, `responsible_type` = on\_demand/other). Запуск — визард `mail.activity.schedule`. Тип активности в плане должен подходить к модели плана, иначе ValidationError.
:::

## 5. Rotting: «залежавшиеся» карточки (новое в Odoo 19)

На каждом этапе есть поле **Days to rot**. Если opportunity стоит на этапе дольше этого числа дней, карточка становится **«гниющей»**: подсвечивается красным, на ней видно количество дней, а заголовок этапа показывает, сколько карточек гниёт.

Как включить:

- в канбане пайплайна: значок настроек (шестерёнка) у этапа → **Edit** → **Days to rot** → **Save**;
- или в режиме разработчика: *CRM ‣ Configuration ‣ Stages* → этап → Days to rot;
- **0** = функция выключена для этапа (значение по умолчанию).

Что важно знать (проверено по коду Odoo 19):

- отсчёт идёт от **последней смены этапа** (`date_last_stage_update`), а не от любого изменения: сообщение, заметка или выполненная активность карточку **не «оживляют»** — только перемещение на другой этап;
- гниют только **opportunities** в статусе **Ongoing**: лиды, Won и Lost не гниют;
- изменение Days to rot не сбрасывает дату последней смены этапа: если поставить 7 дней, сразу «покраснеют» все, кто стоит больше 7 дней;
- в поиске пайплайна фильтры **Ongoing** / **Rotting** / **Won** / **Lost**; Rotting работает и в отчётах.

::: note
**Не путай:** красная **иконка активности** = просрочена запланированная задача. Красная (гниющая) **карточка** = сделка слишком долго на этапе. Сделка может гнить, имея активность на завтра, и наоборот — иметь просроченную активность, но не гнить.
:::

## 6. Сценарий: «ЛакКраска» не теряет сделки

Команда «B2B Office» (Анна и Борис) из урока 2.3 получает opportunities автоматически. Директор хочет, чтобы каждая горячая сделка шла по одному сценарию и ни одна не застревала.

1. *CRM ‣ Configuration ‣ Activity Types* → **New** «Отправить КП»: Action = *Upload Document*, Default Summary «Загрузить коммерческое предложение», Schedule = 1 day.
2. Тип **Call**: Chaining Type = *Trigger Next Activity*, Trigger = **Email**, Schedule у Email = 2 days *after previous activity completion date* → после каждого звонка автоматически появляется письмо-резюме через 2 дня после фактического звонка.
3. *CRM ‣ Configuration ‣ Activity Plans* → **New** «Горячий B2B-лид»: Email — 2 days *Before Plan Date* (Ask at launch); Meeting — 0 days *Before Plan Date* (Ask at launch); «Отправить КП» — 3 days *After Plan Date* (Ask at launch); To Do «Проверить кредитный лимит» — 1 day *After Plan Date*, Default user = бухгалтер Ольга.
4. Анна получила opportunity «Ремонт ТЦ Galleria»: **Activity** → план «Горячий B2B-лид» → Due Date = 20.11 (день встречи) → Responsible = Анна → **Schedule**. В chatter: Email 18.11, Meeting 20.11, To Do Ольге 21.11, КП 23.11.
5. Этап Negotiation: шестерёнка → Edit → **Days to rot = 10**; Proposition — 7.
6. Через 12 дней сделка всё ещё на Negotiation. Анна каждый день пишет заметки в chatter, но карточка **красная** — заметки не сбрасывают таймер. Тимлид открывает пайплайн с фильтром **Rotting**, видит сделку и просит Анну либо продвинуть её на следующий этап, либо закрыть как Lost (урок 2.5).
7. В конце месяца *CRM ‣ Reporting ‣ Activities*, группировка Salesperson + Activity: видно, сколько звонков и встреч реально выполнил каждый.

## 7. Что важно в Odoo 19 по этой теме

- **Rotting** (поле Days to rot на этапе, фильтр Rotting, красные карточки и счётчик на этапе) — новое в 19, есть в CRM и Helpdesk;
- выполненные активности **больше не удаляются**, а архивируются (история остаётся); флажка *Keep Done* на типе в коде 19 уже нет, хотя страница документации о типах активностей его ещё упоминает;
- упрощённое окно создания активности; новые фильтры по сроку в виде Activity (завтра, на этой неделе, в этом месяце); активность можно создать из My Activities без привязки к записи; быстрый перенос срока на сегодня / завтра / следующую неделю;
- механика типов, цепочек Suggest/Trigger и планов **не изменилась**.

## 8. Вопросы в стиле сертификации

1. У типа «Call» Chaining Type = *Trigger Next Activity*, Trigger = Email. Что происходит, когда продавец отмечает звонок как выполненный? A) Odoo предлагает несколько вариантов следующей активности на выбор B) Активность Email создаётся автоматически C) Ничего, пока менеджер не запустит план D) Отправляется email клиенту
2. У типа Schedule = 3 days, *after previous activity deadline*. Предыдущая активность имела срок 10-го, а выполнена 12-го. Какой срок будет у следующей? A) 13-е B) 15-е C) 12-е D) 10-е
3. В плане активностей у строки Assignment = *Ask at launch*, а при запуске поле Responsible не меняли. Кому назначится активность? A) Продавцу, назначенному на opportunity B) Администратору базы C) Пользователю, который запускает план D) Тому, у кого меньше всего активностей
4. На этапе Negotiation стоит Days to rot = 5. Opportunity перешла на этап 8 дней назад; вчера продавец оставил заметку в chatter и отметил звонок выполненным. Что видно в канбане? A) Карточка не гниёт — была активность B) Карточка гниёт — отсчёт идёт от последней смены этапа C) Карточка гниёт, только если у неё есть просроченная активность D) Rotting не работает, пока не включена настройка в CRM Settings
5. Какие записи CRM **не** могут стать «гниющими»? (выбери самое полное) A) Только Won B) Лиды (type = lead), Won и Lost C) Только Lost D) Opportunities без активностей
6. Сценарий: менеджеру нужно, чтобы для каждой новой крупной сделки одной кнопкой создавались: звонок за 2 дня до встречи (назначить тому, кто запускает), сама встреча в «день X», и через 3 дня после неё задача юристу Петру проверить договор (всегда Петру). Опиши, что и где настроить (меню, поля, значения Assignment/Interval/Trigger) и как запустить это на opportunity.

## Документация

- [CRM activities and activity plans (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/crm/optimize/utilize_activities.html)
- [Activities — Essentials (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/essentials/activities.html)
- [Stages, Days to rot (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/essentials/stages.html)
- [Odoo 19 release notes](https://www.odoo.com/odoo-19-release-notes)
- Исходный код: [mail\_tracking\_duration\_mixin.py (19.0, rotting)](https://github.com/odoo/odoo/blob/19.0/addons/mail/models/mail_tracking_duration_mixin.py) · [mail\_activity\_plan\_template.py (19.0)](https://github.com/odoo/odoo/blob/19.0/addons/mail/models/mail_activity_plan_template.py)
