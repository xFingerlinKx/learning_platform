---
title: Комиссии продавцов и аналитика продаж
slug: sales-commissions-and-reporting
direction: odoo-functional
module: sales
order: 80
level: intermediate
kind: lesson
est_minutes: 15
summary: Комиссии продавцов и аналитика продаж. Модуль «Продажи (Sales)», подготовка к Odoo 19 Functional Certification.
outcomes:
- 'Комиссии: включение'
- Из чего состоит план комиссий
- Аналитика продаж (Sales ‣ Reporting)
prerequisites: []
tags:
- sales
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Commissions (Sales, Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/sales/commissions.html
- title: Commissions — warrant payslips (Payroll, Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/hr/payroll/commissions.html
- title: 'Reporting: graph и pivot (Essentials, Odoo 19)'
  url: https://www.odoo.com/documentation/19.0/applications/essentials/reporting.html
- title: Manage sales teams — Invoicing Target, дашборд команды (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/crm/pipeline/manage_sales_teams.html
- title: Dashboards (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/productivity/dashboards.html
- title: Odoo 19 Release Notes — Sales
  url: https://www.odoo.com/odoo-19-release-notes
status: published
updated: 2026-12-09
lang: ru
---

## 1. Зачем этот урок

Модуль «Продажи» закрываем двумя темами, которые нужны руководителю отдела продаж:

- **Комиссии** (Commissions) — как вознаграждать продавцов или команды за результат: за выполнение цели (target) или процентом от продаж (achievement).
- **Аналитика продаж** — меню *Sales ‣ Reporting*, отчёт **Sales Analysis** в видах graph/pivot, цели команд (Invoicing Target) и дашборды.

> Главная мысль урока: комиссии включают в *Sales ‣ Configuration ‣ Settings*, раздел **Invoicing**, галочка **Commissions**. План бывает двух видов: **Targets** (процент выполнения цели, уровни, On Target Commission) или **Achievements** (ставка от фактических продаж). Утверждённый (**Approved**) план не редактируют, сначала **Reset to Draft**. Sales Analysis показывает **заказы**, а не выручку по счетам. По умолчанию он показывает только подтверждённые заказы за последние 365 дней.

## 2. Комиссии: включение

Путь: *Sales ‣ Configuration ‣ Settings*, раздел **Invoicing**, галочка **Commissions**, затем **Save**. В верхнем меню Sales появляется пункт **Commissions**. Планы создаются в *Sales ‣ Commissions ‣ Commission Plans* → **New**.

::: warning
Не путай с полями **Referrer** и **Commission Plan** на котировке (урок 3.1). Они относятся к партнёрской программе: комиссию получает внешний партнёр-реселлер. Сегодняшние комиссии — для твоих продавцов и команд продаж.
:::

## 3. Из чего состоит план комиссий

Четыре ключевых поля плана (по документации):

- **Based on** — на чём основан план: **Targets** (прогресс к цели) или **Achievements** (фактические достижения).
- **per** — для кого план: для отдельных продавцов или для всей команды продаж.
- **Target Frequency** — как часто «обнуляется» цель: **Monthly**, **Quarterly** или **Yearly**.
- **Achievements** (вкладка) — что именно измеряем.

Ещё поле **Effective Period** — даты действия плана. Вкладка **Sales People** — кому назначен план.

### 3.1 Что можно измерять (Achievements)

На вкладке **Achievements** → **Add a new achievement**. Метрику можно считать по всем продуктам, по конкретным продуктам или по категории. Типы метрик:

| Метрика | Что считается |
| --- | --- |
| **Amount Sold** | сумма заказов на продажу (SO) |
| **Amount Invoiced** | сумма подтверждённых счетов |
| **Quantity Sold** | количество единиц в SO |
| **Quantity Invoiced** | количество выставленных в счетах единиц |
| **Margin** | маржа (цена продажи − себестоимость), см. урок 3.7 |
| **MRR** | новый ежемесячный регулярный доход от подписок. Только если установлено приложение **Subscriptions** |

::: note
Правило из документации: **независимо от Based on** каждому плану нужны и Achievements, и Targets. На экзамене любят вариант «плану по достижениям цели не нужны» — это неверно.
:::

### 3.2 План по целям (Targets)

Подходит, когда есть понятная цель, например «выставить счетов на X за квартал». Продавца награждают по степени её выполнения.

1. *Sales ‣ Commissions ‣ Commission Plans* → **New**.
2. **Based on** = **Targets**, заполнить **per**.
3. **On Target Commission** — выплата за выполнение цели на **100%**.
4. **Effective Period** — даты действия плана, **Target Frequency** — Monthly / Quarterly / Yearly.
5. После выбора частоты вкладка **Targets** сама заполняется периодами (месяцы, кварталы или год). Для каждого **Period** вводится **Target**.
6. Вкладка **Achievements** — метрики. Вкладка **Sales People** → **Add a new Sales Person** или **Add Multiple Salespersons**.

::: note
Кнопка **Add Multiple Salespersons** видна только в режиме разработчика (debug mode). Классический вопрос «почему я не вижу кнопку».
:::

### 3.3 Уровни (Levels)

Уровни есть только у планов **Targets** и задаются на вкладке **Commissions**. Это шкала: процент выполнения цели → сколько комиссии платим. Уровни начинаются с **0%** и идут по возрастанию. Поэтому продавец получает часть комиссии даже без 100% выполнения и может заработать больше при перевыполнении.

- В примере из документации уровни идут от 0% до **300%**: при перевыполнении выплата растёт до 300%.
- **Нет уровней выше 100%** → больше заявленной комиссии (On Target Commission) получить нельзя, даже при выполнении цели на 150%.

### 3.4 План по достижениям (Achievements)

Продавец получает процент от фактических результатов по фиксированной ставке, без цели. Пример из документации: 5% комиссии со всех выставленных счетов, сколько бы ни продал. Порядок такой же: **Based on** = **Achievements**, **per**, **Effective Period**, **Target Frequency**, вкладки Achievements и Sales People. Поля **On Target Commission** и уровней в инструкции для этого вида нет.

|  | Targets | Achievements |
| --- | --- | --- |
| Основа | % выполнения фиксированной цели | фактические результаты × ставка |
| On Target Commission | да (выплата за 100%) | в инструкции не используется |
| Levels | да, вкладка Commissions | в документации только для Targets |
| Когда выбирать | цели и «вехи» результата | постоянная простая мотивация |

### 3.5 Утверждение плана

После проверки нажимают **Approve**: план переходит из этапа **Draft** в **Approved**. Дальше Odoo сам отслеживает показатели и считает комиссии.

::: warning
План в стадии **Approved** редактировать нельзя. Чтобы изменить цель или ставку, сначала **Reset to Draft**, потом снова **Approve**.
:::

### 3.6 Как комиссию выплачивают

Sales только **считает** комиссию, денег не платит. В документации Payroll выплата идёт отдельной платёжной ведомостью — **warrant payslip**. Путь: *Payroll ‣ Payslips ‣ Batches* → **Generate Warrant Payslips**: Period, Department, сумма **Commission Amount** на каждого сотрудника → **Generate Payslips** или **Export** (CSV). Это тема модуля HR. Пока запомни только, что расчёт и выплата живут в разных приложениях.

## 4. Аналитика продаж (Sales ‣ Reporting)

### 4.1 Меню и права

Меню **Reporting** в Sales видят только пользователи с правами **Administrator** в Sales (группа `sales_team.group_sale_manager`). Пункты в Odoo 19:

- **Sales** — общий отчёт **Sales Analysis** (виды graph, pivot, list).
- **Salespersons** — тот же отчёт, сразу сгруппирован по продавцу (столбчатая диаграмма).
- **Products** — по продуктам (круговая диаграмма).
- **Customers** — по клиентам (столбчатая диаграмма).

Все четыре открывают одну модель `sale.report` с разными группировками по умолчанию.

### 4.2 Что фильтруется по умолчанию — ловушка

При открытии *Sales ‣ Reporting ‣ Sales* сразу действуют:

- фильтр **Sales Orders** — только подтверждённые заказы, без **Quotation**, **Quotation Sent** и **Cancelled**;
- скрытый фильтр **Order Date: Last 365 Days**;
- отменённые заказы исключены самим действием меню. Даже если снять фильтр, Cancelled здесь не появятся.

Чтобы анализировать котировки, сними **Sales Orders** и выбери фильтр **Quotations**. Ещё полезные фильтры: **To Invoice** и **Fully Invoiced** (по статусу счёта строки).

```text
# sale.report, Odoo 19 (sale/report/sale_report_views.xml)
action_order_report_all: domain [('state','!=','cancel')]
  context: search_default_Sales=1  -> state not in (draft, sent, cancel)
           search_default_filter_order_date=1 -> date >= -365d
graph по умолчанию: line, Order Date by month, мера product_uom_qty (Qty Ordered)
pivot по умолчанию: строки Order Date (месяц), колонки Sales Team
```

::: warning
**Sales Analysis ≠ выручка.** В подсказке Odoo сказано: отчёт анализирует котировки и заказы и подходит для продаж, по которым счёт ещё не выставлен. Для анализа оборота (turnover) используй **Invoice Analysis** в Accounting. Суммы в Sales Analysis пересчитаны в **валюту компании**.
:::

### 4.3 Меры и группировки

**Measures** — числовые поля, плюс **Count**. В Sales Analysis это, например: **Qty Ordered**, **Qty Delivered**, **Qty To Invoice**, **Qty Invoiced**, **Untaxed Total**, **Total**, **Untaxed Amount To Invoice**, **Untaxed Amount Invoiced**, **Discount Amount**, **# of Lines**, **Gross Weight**, **Volume**. Если включены Margins (урок 3.7), появляется **Margin**.

**Group By**: Salesperson, Sales Team, Customer, Customer Country, Customer Industry, Product, Product Variant, Product Category, Status, Company (мультикомпания), Order Date.

Общие приёмы графиков и сводных таблиц (документация «Reporting»):

- В **graph** одна мера, в **pivot** можно несколько.
- Pivot: ➕ у заголовка **Total** добавляет группу по строкам или колонкам, ➖ убирает её. ⇄ меняет оси местами. Клик по названию меры сортирует. ⭳ скачивает `.xlsx`.
- Графики: bar (сравнение категорий, большие наборы данных), line (тренд во времени), pie (доли небольшого числа категорий). У bar и line есть опция **stacked** (нужно минимум две группы), у line ещё **cumulative** (накопительный итог).
- Удачный вид сохраняют в **Favorites** (урок 1.1).

### 4.4 Цели команд и дашборды

- **Invoicing Target** — поле на форме команды продаж (*CRM ‣ Configuration ‣ Sales Teams* или *Sales ‣ Configuration ‣ Sales Teams*). Появляется, если установлен Sales. Это цель по выручке на **текущий месяц** («/ Month»). Она заполняет полосу прогресса выставленных счетов на дашборде команды (*Sales ‣ Orders ‣ Sales Teams* или *CRM ‣ Sales ‣ Teams*).
- **Dashboards** — приложение со стандартными дашбордами на основе Odoo Spreadsheet и глобальными фильтрами. Учитываются права пользователя. Например, Sales / User: Own Documents Only увидит в дашборде Sales только свои продажи. Доступ к дашборду: *Dashboards ‣ Configuration ‣ Dashboards*, колонка **Group**.

## 5. Сценарий от начала до конца: «ТехноДом», Минск

Компания продаёт бытовую технику, в ней две команды: «Розница» и «B2B». Руководитель хочет: (а) квартальную цель с бонусом для B2B, (б) 3% со счетов для розничных продавцов, (в) понятный отчёт для пятничной планёрки.

1. **Включение.** *Sales ‣ Configuration ‣ Settings* → Invoicing → **Commissions** → Save. Появилось меню Commissions.
2. **План B2B (цели).** Commission Plans → New: Based on = **Targets**, per = продавец, On Target Commission = 2 000 BYN, Effective Period = 01.01–31.12.2027, Target Frequency = **Quarterly**. На вкладке Targets появились четыре квартала, цель каждого — 60 000 BYN. Achievements: **Amount Invoiced** по всем продуктам. Вкладка Commissions: уровни от 0% до 200%, чтобы перевыполнение оплачивалось. Sales People: Ольга и Сергей. **Approve**.
3. **План Розница (достижения).** New: Based on = **Achievements**, Effective Period, Target Frequency = Monthly. Achievement: **Amount Invoiced**, ставка 3%. Sales People: пять продавцов. Добавлять по одному долго, поэтому руководитель включает debug mode и жмёт **Add Multiple Salespersons**. **Approve**.
4. **Изменение.** В марте B2B-цель на II квартал решили поднять до 70 000. Поле не редактируется, потому что план в стадии Approved → **Reset to Draft** → правка → **Approve**.
5. **Планёрка.** *Sales ‣ Reporting ‣ Salespersons*: столбцы по продавцам. Мера по умолчанию — количество, поэтому руководитель переключает **Measures** на **Untaxed Total**. В pivot добавляет колонки **Order Date › Month** и строки **Sales Team › Salesperson**, сохраняет в Favorites «Планёрка: продажи по продавцам».
6. **Вопрос «где котировки?».** Новая котировка менеджера на 15 000 BYN в отчёт не попала. Причина: по умолчанию стоит фильтр **Sales Orders**. Снимаем его и ставим **Quotations** — котировка видна.
7. **Бухгалтерия спрашивает оборот за квартал.** Это не Sales Analysis (там заказы), а **Invoice Analysis** в Accounting. Комиссии за квартал бухгалтер выплачивает через warrant payslips в Payroll.

## 6. Что изменилось в Odoo 19

- **Commission adjustment** (release notes 19): в корректировке достижения на плане указывают продавца, **которому сумма добавляется**, и продавца, **у которого вычитается**. Одна строка корректировки может перенести достижение от одного продавца к другому, а в 18 строка лишь добавляла или убирала сумму у одного продавца.
- **Commission forecast notes**: продавец может оставить заметку к прогнозу своей комиссии за период прямо в списке комиссий.
- **Sales team notifications for paid invoices**: команда продаж получает уведомление, когда счёт оплачен.
- Отчёт Sales Analysis по сравнению с 18 почти не изменился: те же четыре пункта Reporting и те же фильтры по умолчанию.
- В облачной версии **19.4** (SaaS, июль 2026) появились комиссии от **оплаченной суммы** (Amount paid), комиссии менеджеров (roll-up достижений подчинённых) и редактируемая маржа на строке. Это **не 19.0**: для сертификации по 19.0 опирайся на документацию 19.0.

## 7. Шпаргалка

- Commissions: Sales Settings → **Invoicing** → Commissions.
- Targets: On Target Commission (за 100%) + Targets по периодам + Levels (вкладка Commissions). Нет уровней выше 100% → больше OTC не получить.
- Achievements: фиксированная ставка от метрики, без цели.
- Метрики: Amount Sold / Amount Invoiced / Quantity Sold / Quantity Invoiced / Margin / MRR (MRR только с Subscriptions).
- Нужны и Achievements, и Targets при любом Based on.
- Draft → **Approve** → Approved (редактировать нельзя) → **Reset to Draft**.
- Add Multiple Salespersons — только в debug mode.
- Reporting: Sales / Salespersons / Products / Customers, только для Sales Administrator.
- По умолчанию: Sales Orders + Last 365 Days; Cancelled исключены всегда.
- Sales Analysis — заказы; оборот → Invoice Analysis (Accounting).
- Invoicing Target — месячная цель команды, прогресс-бар на дашборде команды.

## 8. Вопросы в стиле сертификации

1. Где включается функция Commissions в Odoo 19?
   - A. CRM ‣ Configuration ‣ Settings, раздел Pipeline
   - B. Sales ‣ Configuration ‣ Settings, раздел Invoicing
   - C. Accounting ‣ Configuration ‣ Settings, раздел Customer Invoices
   - D. Payroll ‣ Configuration ‣ Settings
2. Какая метрика достижений доступна только при установленном отдельном приложении?
   - A. Margin
   - B. Quantity Invoiced
   - C. MRR
   - D. Amount Sold
3. План с Based on = Targets, On Target Commission = 1 000. Уровни на вкладке Commissions заданы от 0% до 100%. Продавец выполнил цель на 140%. Что верно?
   - A. Он получит 1 400, потому что комиссия пропорциональна выполнению.
   - B. Он получит не больше заявленной комиссии: уровней выше 100% нет.
   - C. Он ничего не получит: план с уровнями платит только при точном попадании в уровень.
   - D. Odoo автоматически добавит уровень 200%.
4. Менеджер утвердил план и теперь хочет изменить цель на следующий квартал, но поле недоступно. Что нужно сделать?
   - A. Архивировать план и создать новый — утверждённый план изменить невозможно.
   - B. Включить debug mode, после чего поле станет редактируемым.
   - C. Нажать Reset to Draft, изменить цель и снова нажать Approve.
   - D. Изменить цель на вкладке Sales People у конкретного продавца.
5. Сценарий: руководитель открывает *Sales ‣ Reporting ‣ Sales* и не видит ни одной из 12 котировок, созданных на этой неделе, а итог «Untaxed Total» меньше, чем сумма котировок и заказов вместе. Объясни почему и что сделать, чтобы увидеть котировки. Попадут ли туда отменённые заказы, если снять все фильтры?
6. Сценарий: финансовый директор просит отчёт «сколько мы фактически выставили клиентам за квартал (оборот)» и предлагает взять Sales Analysis с мерой Untaxed Total. Почему это не лучший источник и какой отчёт Odoo рекомендует? Какая метрика плана комиссий ближе всего к этому показателю?

## Документация

- [Commissions (Sales, Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/sales/commissions.html)
- [Commissions — warrant payslips (Payroll, Odoo 19)](https://www.odoo.com/documentation/19.0/applications/hr/payroll/commissions.html)
- [Reporting: graph и pivot (Essentials, Odoo 19)](https://www.odoo.com/documentation/19.0/applications/essentials/reporting.html)
- [Manage sales teams — Invoicing Target, дашборд команды (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/crm/pipeline/manage_sales_teams.html)
- [Dashboards (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/productivity/dashboards.html)
- [Odoo 19 Release Notes — Sales](https://www.odoo.com/odoo-19-release-notes)
- Исходник отчёта: [sale/report/sale\_report\_views.xml (19.0)](https://github.com/odoo/odoo/blob/19.0/addons/sale/report/sale_report_views.xml)

Модуль 3 «Продажи» завершён.
