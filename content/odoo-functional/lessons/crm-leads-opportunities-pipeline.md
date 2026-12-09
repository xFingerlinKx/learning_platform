---
title: Лиды и возможности, воронка, этапы, команды продаж
slug: crm-leads-opportunities-pipeline
direction: odoo-functional
module: crm
order: 10
level: intermediate
kind: lesson
est_minutes: 13
summary: Лиды и возможности, воронка, этапы, команды продаж. Модуль «CRM», подготовка к Odoo 19 Functional Certification.
outcomes:
- Лид vs возможность
- Создание лидов и возможностей
- Этапы воронки (Stages)
- Команды продаж (Sales Teams)
prerequisites: []
tags:
- crm
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: CRM overview (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/crm.html
- title: Manage sales teams (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/crm/pipeline/manage_sales_teams.html
- title: Convert leads into opportunities (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/crm/acquire_leads/convert.html
- title: Create leads from email or manually (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/crm/acquire_leads/email_manual.html
- title: Stages (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/essentials/stages.html
- title: Create and send quotations from CRM (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/crm/acquire_leads/send_quotes.html
- title: Pipeline Analysis (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/crm/performance/win_loss.html
- title: Odoo 19 release notes
  url: https://www.odoo.com/odoo-19-release-notes
status: published
updated: 2026-12-09
lang: ru
---

## 1. Зачем CRM и что такое «воронка»

CRM в Odoo — это приложение, где живут потенциальные сделки до того, как из них появится котировка в Sales. Главный экран — **воронка (pipeline)**: колонки-этапы (stages), в каждой — карточки сделок. Карточка двигается слева направо: квалификация → предложение → переговоры → выиграно / проиграно.

Меню: *CRM* (приложение). Основные пункты:

- **My Pipeline** / **Pipeline** — канбан воронки (возможности);
- **Leads** — список лидов (появляется после включения настройки Leads);
- **Sales ‣ Teams** — дашборд команд продаж;
- **Reporting ‣ Pipeline** — анализ воронки;
- **Configuration** — Settings, Sales Teams, Stages, Lost Reasons и т.д.

> Главная мысль урока: **лид** — это ещё не квалифицированный интерес; **возможность (opportunity)** — уже сделка в воронке с этапами, выручкой и вероятностью. Команды продаж и этапы задают, кто и как ведёт карточку.

## 2. Лид vs возможность

В Odoo лид и возможность — **одна и та же модель** (`crm.lead`), но с разным типом:

- **Lead** — запись ещё не в воронке: её квалифицируют (интерес реальный? бюджет? контакт?).
- **Opportunity** — запись уже в pipeline: у неё есть *Stage*, *Expected Revenue*, приоритет, вероятность.

По умолчанию настройка **Leads** выключена: всё, что попадает в CRM (форма сайта, email-алиас, ручное создание), сразу становится возможностью и появляется в My Pipeline. Это удобно для маленькой команды, где отдельной квалификации нет.

### Включение лидов

*CRM ‣ Configuration ‣ Settings* → раздел CRM → флажок **Leads** → *Save*.

После этого:

- в верхнем меню появляется пункт **Leads**;
- настройка применяется **ко всем командам** по умолчанию;
- на форме конкретной команды (*CRM ‣ Configuration ‣ Sales Teams* → команда) можно **снять** флажок Leads — тогда для этой команды входящие сразу идут в pipeline, без списка лидов.

::: warning
Лиды — это **опциональный** шаг квалификации **перед** возможностью. На экзамене часто спрашивают: «что появится после включения Leads?» — меню Leads и возможность конвертировать лид в opportunity.
:::

## 3. Создание лидов и возможностей

### Вручную — лид

*CRM ‣ Leads* → *New*:

- заголовок (title);
- **Contact Name**, **Company Name** — при конвертации Company Name используют, чтобы связать с существующим клиентом или создать нового;
- Email, Phone, Salesperson, Sales Team, Tags и т.д.

Письмо, пришедшее на email-алиас команды, тоже создаёт лид (если Leads включены) или сразу opportunity (если нет). Подробно про алиасы, формы сайта и lead mining — в уроке 2.2.

### Вручную — возможность

*CRM ‣ Sales ‣ My Pipeline* → *New* (карточка в канбане):

- **Organization/Contact** — компания;
- **Opportunity** — название (обязательное поле); хорошая практика — включать продукт и объём, например «5 VP Chairs»;
- Email, Phone;
- **Expected Revenue** — ожидаемая выручка (идёт в отчёты и прогнозы);
- приоритет звёздами: ☆ низкий → ★★★★ очень высокий (в канбане выше приоритет показывается раньше).

Затем *Add*.

### Конвертация Lead → Opportunity (кратко)

На форме лида кнопка **Convert to Opportunity**:

- Conversion Action: *Convert to opportunity* или *Merge with existing opportunities*;
- Salesperson / Sales Team (если выбрал продавца — команда подставится сама);
- Customer: *Create a new customer* или *Link to an existing customer*.

::: note
Нельзя конвертировать лид с вероятностью **100 %** — Odoo выдаст ошибку. При слиянии побеждает **более ранняя** запись; результат всегда opportunity. Подробнее — урок 2.2 и 2.5.
:::

## 4. Этапы воронки (Stages)

Этапы — колонки канбана. Они общие для CRM (и похожий механизм есть в Helpdesk, Project и т.д.), но у CRM свои нюансы.

### Где править

Полный список: включи **Developer mode** (*Settings ‣ General Settings ‣ Developer Tools ‣ Activate the developer mode*), затем *CRM ‣ Configuration ‣ Stages*.

Быстрее из канбана: шестерёнка на колонке → *Edit* / Fold / Delete; порядок колонок меняется перетаскиванием.

На форме этапа:

- **Name**, порядок (sequence / drag);
- **Is Won Stage?** — этап «выиграно»: карточки здесь считаются Won, вероятность уходит в 100 %;
- **Folded in Kanban** — колонка свёрнута. Документация предупреждает: карточки в permanently folded стадии считаются **closed** — так делают только для финальных этапов (Won/Closed);
- **Sales Teams** — каким командам виден этап (можно нескольким);
- **Requirements** — подсказка при наведении на название этапа;
- **Days to rot** (новое/усиленное в 19) — через сколько дней без движения карточка «протухает» (краснеет). `0` = выключено. Подробно в уроке 2.4.

Временное сворачивание колонки из канбана (Fold в меню шестерёнки) **не закрывает** карточки — только прячет их до перезагрузки вида.

### Прогресс-бар над колонкой

Над каждым этапом — цветная полоска со статусами карточек внутри. Наведи курсор — увидишь числа; клик по цвету фильтрует колонку.

### Won и Lost (обзор)

На форме opportunity кнопки **Won** / **Lost**:

- Won → зелёный баннер, карточка уходит в Won-этап;
- Lost → попап с **Lost Reason** (и Closing Note); запись становится неактивной и пропадает из обычного pipeline. Смотреть Lost: фильтр *Lost* или *Archived* в поиске.

Важно для отчётов: чтобы сделка попала в Lost в аналитике, её нужно именно **Mark as Lost**, а не просто заархивировать. Причины потерь и слияние дублей — урок 2.5.

## 5. Команды продаж (Sales Teams)

*CRM ‣ Configuration ‣ Sales Teams* → *New*:

- **Sales Team** — название;
- **Team Leader**;
- **Email Alias** + **Accept Emails From**: Everyone / Authenticated Partners / Followers only / Authenticated Employees — письма на алиас создают лид или opportunity;
- **Company** — в мультикомпании (необязательно);
- флажки **Leads** / pipeline (если глобально Leads включены) — идти ли сначала в лиды;
- **Invoicing Target** (если установлено приложение Sales) — план выручки на месяц, рисует прогресс на дашборде команды.

### Участники

Вкладка **Members**:

- без Rules-Based Assignment: *Add Salespersons* — просто отметить пользователей;
- с Rules-Based Assignment (*CRM ‣ Configuration ‣ Settings*): *Add Sales Team Members* → продавец, правила на вкладке Lead Assignment, поле **Capacity** (лимит за 30 дней; дневной ≈ Capacity / 30), флажок **Pause assignment**.

::: note
Пример из документации: Capacity = 120 → максимум **4 лида в день**. Если за день пришло 10, а в команде один такой продавец — 4 назначатся, 6 останутся без ответственного.
:::

### Multi Teams

По умолчанию продавец в одной команде. Чтобы разрешить несколько: *CRM ‣ Configuration ‣ Settings* → **Multi Teams** → Save.

### Дашборд

*CRM ‣ Sales ‣ Teams* — карточки команд, где ты участник. Меню ⋮ → Configuration — настройки команды.

## 6. Поля карточки, которые любят на экзамене

На opportunity / lead обрати внимание:

- **Salesperson** / **Sales Team**;
- **Expected Revenue** и **Expected Closing** — база для Forecast и Expected Revenue report;
- **Probability %** — ручная или автоматическая (скоринг — урок 2.3); на Won-этапе = 100 %;
- приоритет (звёзды) — сортировка в канбане;
- **Customer** — для котировки обязателен (кнопка New Quotation требует клиента или выбор Create/Link/Do not link);
- smart buttons: Similar Leads, Quotations, Meetings и др.

Из pipeline в котировку: кнопка **New Quotation** (нужно приложение Sales) — детали в модуле 3 и в уроке 2.6.

## 7. Сценарий от начала до конца

Компания «ЛакКраска» (Минск) открывает отдел B2B-продаж мебели для офисов. Два менеджера: Анна (Enterprise) и Борис (SMB).

1. *CRM ‣ Configuration ‣ Settings* → включаем **Leads** и **Multi Teams**. Save.
2. *CRM ‣ Configuration ‣ Sales Teams* → команда **«B2B Office»**: Team Leader = Анна, Email Alias = `office@lakkraska.example`, Accept Emails From = Everyone, Invoicing Target = 50 000 BYN. На вкладке Members добавляем Анну и Бориса.
3. В Developer mode: *CRM ‣ Configuration ‣ Stages* — этапы для команды B2B Office: New → Qualified → Proposition → Negotiation → Won (Is Won Stage, Folded in Kanban). На этапе Negotiation ставим **Days to rot = 7**.
4. Письмо клиента на `office@…` создаёт **лид** «Запрос: 20 кресел VP» (Leads включены). В chatter — исходное письмо; Email заполнен.
5. Анна открывает лид → **Convert to Opportunity** → Create a new customer «ООО СтартОфис», Salesperson = Борис, Sales Team = B2B Office → Create Opportunity.
6. В My Pipeline (фильтр по команде) карточка в этапе New. Борис заполняет Expected Revenue = 12 000, ставит ★★★, перетаскивает в Qualified, потом в Proposition.
7. Из opportunity → **New Quotation** (клиент уже связан) → добавляет 20 кресел → Send by Email.
8. Клиент соглашается → на opportunity кнопка **Won** → карточка в этапе Won (свёрнут). Если отказ — **Lost** с причиной «Price too high».
9. Через 8 дней без движения карточка на Negotiation краснеет (rotting) — сигнал тимлиду.

## 8. Что изменилось в Odoo 19 (CRM, этот урок)

- **Rotting**: на этапе поле Days to rot; «протухшие» карточки краснеют в канбане, в фильтрах Active есть Ongoing / Rotting. Won/Lost не гниют.
- Компактная кнопка добавления этапа в канбане; массовые действия по карточкам (Alt+click / long press).
- Лиды с внешних источников (email-алиас) чаще уходят Team Leader для follow-up.
- AI insights по вероятности выигрыша, сканирование визиток в лиды, quick-create контакта на новой канбан-карточке — детали в следующих уроках модуля 2.
- В Pipeline Analysis фильтр Active явно разделяет Ongoing и Rotting.

## 9. Вопросы в стиле сертификации

1. Что делает настройка *CRM ‣ Configuration ‣ Settings ‣ Leads*? A) Создаёт отдельную модель Lead рядом с Opportunity B) Включает меню Leads и делает лиды опциональным шагом квалификации перед opportunity C) Автоматически конвертирует все лиды в Won D) Включает только email-алиасы команд
2. У команды снят флажок Leads, хотя глобально Leads включены. Письмо пришло на Email Alias этой команды. Что создастся? A) Лид B) Opportunity сразу в pipeline C) Ничего — алиас игнорируется D) Задача в Project
3. Capacity участника команды = 90, Rules-Based Assignment включён. Сколько лидов в день ему максимум назначит Odoo? A) 90 B) 30 C) 3 D) 9
4. Этап с галочкой *Folded in Kanban* (постоянно в настройках этапа). Что верно? A) Карточки только скрыты, сделка активна B) Карточки считаются closed — так делают для финальных этапов C) Этап удаляется из отчётов D) Вероятность всех карточек становится 0 %
5. Сценарий: лид с Probability 100 %. Менеджер нажимает Convert to Opportunity. Что произойдёт? A) Создастся Won-сделка B) Odoo выдаст ошибку C) Лид тихо станет opportunity на этапе New D) Создастся котировка
6. Сценарий: нужно, чтобы Анна была и в команде «B2B Office», и в «Retail». Какую настройку включить и где? Кратко опиши шаги после включения.

## Документация

- [CRM overview (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/crm.html)
- [Manage sales teams (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/crm/pipeline/manage_sales_teams.html)
- [Convert leads into opportunities (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/crm/acquire_leads/convert.html)
- [Create leads from email or manually (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/crm/acquire_leads/email_manual.html)
- [Stages (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/essentials/stages.html)
- [Create and send quotations from CRM (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/crm/acquire_leads/send_quotes.html)
- [Pipeline Analysis (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/crm/performance/win_loss.html)
- [Odoo 19 release notes](https://www.odoo.com/odoo-19-release-notes)
