---
title: Аналитика закупок, дашборд, отчёт по поставщикам
slug: purchase-analytics-dashboard
direction: odoo-functional
module: purchase
order: 60
level: intermediate
kind: lesson
est_minutes: 15
summary: Аналитика закупок, дашборд, отчёт по поставщикам. Модуль «Закупки (Purchase)», подготовка к Odoo 19 Functional Certification.
outcomes:
- Термины и даты, на которых всё держится
- Дашборд RFQ (новый вид в 19)
- 'Purchase Analysis: как устроен отчёт'
- On-Time Delivery Rate поставщика
prerequisites: []
tags:
- purchase
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Purchase Analysis report
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/advanced/analyze.html
- title: Vendor costs report
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/advanced/vendor_costs_report.html
- title: Purchase & Vendor analysis dashboard
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/advanced/purchase_dashboard.html
- title: RFQ dashboard (в разделе RFQ)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/rfq.html
- title: Reporting essentials
  url: https://www.odoo.com/documentation/19.0/applications/essentials/reporting.html
status: published
updated: 2026-12-09
lang: ru
---

## 1. Зачем этот урок

За пять уроков мы построили всю цепочку закупки: RFQ → PO → приёмка → счёт, цены и сроки поставщиков, соглашения и пополнение. Осталось ответить на вопрос руководителя: **сколько мы тратим, у кого и насколько этим поставщикам можно доверять**.

В Odoo 19 для этого есть четыре инструмента, и на экзамене их легко перепутать:

1. **Дашборд RFQ** — плитки над списком *Purchase ‣ Orders ‣ Requests for Quotation*: оперативная работа «что сделать сегодня».
2. **Purchase Analysis** — *Purchase ‣ Reporting ‣ Purchase*: аналитический отчёт (graph / pivot) по строкам заказов.
3. **On-Time Delivery Rate** поставщика — процент вовремя полученного количества: smart button на карточке поставщика и ссылка в RFQ.
4. **Purchase & Vendor analysis** — готовый дашборд в приложении **Dashboards** (раздел Logistics).

> Главная мысль урока: дашборд RFQ — это **«что горит»** (счётчики документов сейчас), Purchase Analysis — это **«что было»** (суммы, количества и сроки по строкам за период), а On-Time Delivery Rate — это **«можно ли верить поставщику»** (доля количества, полученного не позже Expected Arrival).

## 2. Термины и даты, на которых всё держится

Почти каждая метрика закупок — это разница двух дат. Запомни их точные названия в интерфейсе 19:

- **Order Deadline** (`date_order`) — срок, до которого поставщик должен подтвердить RFQ. В отчёте Purchase Analysis это же поле называется **Order Date**.
- **Confirmation Date** (`date_approve`) — момент подтверждения PO (Confirm Order или утверждение).
- **Expected Arrival** (`date_planned`) — обещанная дата прихода: на строке и на заказе.
- **Arrival** / **Effective Date** (`effective_date`) — когда реально завершена первая приёмка (нужен Inventory).
- **Acknowledged** — флаг «поставщик подтвердил получение PO»: кнопка **Acknowledge** на подтверждённом PO или подтверждение поставщиком на портале.
- **Days to Purchase** — настройка компании: сколько дней обычно уходит на подтверждение PO (урок 4.2, *Inventory ‣ Configuration ‣ Settings*, блок Advanced Scheduling).

## 3. Дашборд RFQ (новый вид в 19)

Открой *Purchase ‣ Orders ‣ Requests for Quotation*. Над списком (и над kanban) стоит панель-дашборд. В Odoo 19 она переделана; в исходниках 19.0 плитки такие:

| Плитка | Что считает | Фильтр после клика |
| --- | --- | --- |
| **New** | RFQ в статусе RFQ (черновик), ещё не отправлены | New |
| **RFQ Sent** | RFQ отправлены поставщику, ждём ответ | Sent |
| **Late RFQ** | RFQ (черновик, отправлен или ждёт утверждения), у которых **Order Deadline** уже в прошлом | Late |
| **Not Acknowledged** | Подтверждённые PO, которые поставщик ещё не подтвердил (Acknowledged не отмечен) | Not Acknowledged |
| **Late Receipt** | Подтверждённые PO, у которых Expected Arrival прошла, а товар получен не полностью | Late Receipts |

- Две строки плиток: **All** (вся компания) и **My** (где ты Buyer). Строка My появляется, когда твои цифры отличаются от общих.
- Клик по плитке **сбрасывает текущий поиск** и ставит соответствующий фильтр (для My ещё и My Purchases).
- Справа две метрики без клика: **OTD** (On-Time Delivery, в %) и **Days to Order**.
  - **Days to Order** — среднее число дней от создания RFQ до подтверждения по PO, созданным за последние 3 месяца. Если оно больше настройки **Days to Purchase**, плитка подсвечивается оранжевым.
  - **OTD** (появляется с Inventory) — доля подтверждённых PO с Expected Arrival за последние 3 месяца, у которых первая приёмка была не позже Expected Arrival. Считается **по заказам**, а не по количеству.

::: warning
Страница документации «RFQ dashboard» в 19.0 всё ещё описывает старые кнопки 18-й версии (To Send, Waiting, Late, средний чек, Purchased Last 7 Days). В интерфейсе 19 их уже нет: ориентируйся на плитки выше и помни, что «Late RFQ» — это просроченный **Order Deadline**, а не опоздавшая поставка.
:::

## 4. Purchase Analysis: как устроен отчёт

Путь: *Purchase ‣ Reporting ‣ Purchase*. Меню **Reporting** видят только пользователи с правом **Purchase: Administrator** — обычный User его не увидит.

Что открывается по умолчанию:

- вид **Graph**, **линейный** график, мера **Untaxed Total**, ось X — **Confirmation Date** по дням;
- фильтры **Purchase Orders** (без RFQ и отменённых) и **Confirmation Date: текущий месяц**;
- в действии только два вида: **graph** и **pivot**. В pivot по умолчанию строки **Product Category → Order**, меры Untaxed Total и Total плюс Count.

Одна запись отчёта — это строка PO (точнее, группа строк по заказу, продукту и цене), поэтому можно резать данные и по поставщику, и по продукту.

### Меры (Measures)

- **# of Lines** — число строк заказов.
- **Average Cost** — средняя цена за единицу, **взвешенная по количеству**.
- **Days to Confirm** — среднее число дней между Order Deadline (Order Date) и Confirmation Date.
- **Days to Receive** — среднее число дней между Order Deadline и **Expected Arrival** строки. Это **обещанный** срок, а не фактический.
- **Effective Days To Arrival** (с Inventory) — от Order Deadline до **реально завершённой** первой приёмки; если приёмки ещё нет, берётся Expected Arrival.
- **Qty Ordered**, **Qty Received**, **Qty Billed**, **Qty to be Billed**. Последняя зависит от Bill Control продукта (урок 4.3): для «по заказанному» это заказано − выставлено, для «по полученному» — получено − выставлено.
- **Total** (с налогами), **Untaxed Total** (без налогов, по умолчанию), **Gross Weight**, **Volume**, **Count**.

::: note
**Ловушка экзамена:** в документации пример «сколько дней поставщик везёт товар» строится на мере **Days to Receive**. Но по формуле это разница Order Deadline → **Expected Arrival**, то есть то, что поставщик **обещал**. Чтобы увидеть **фактический** срок, бери **Effective Days To Arrival**, а для дисциплины поставщика — On-Time Delivery Rate.
:::

### Фильтры и группировки

- Filters: **Requests for Quotation**, **Purchase Orders**, **Confirmation Date Last Year**, даты **Order Date** и **Confirmation Date** (месяц / квартал / год).
- Group By: **Vendor**, **Vendor Country**, **Buyer**, **Product**, **Product Category**, **Status**, **Company**, **Order Date**, **Confirmation Date**.
- Поиск по полям: Vendor, Product, Buyer, **Warehouse** (с Inventory), Product Category (с подкатегориями).
- После выбора периода появляется блок **Comparison**: **Previous Period** или **Previous Year**. Одновременно можно выбрать только одно сравнение.

### Приёмы работы (общие для всех отчётов Odoo)

- В **graph** одновременно видна только **одна мера**; в **pivot** — несколько.
- Graph: Bar / Line / Pie, для Bar и Line есть **Stacked**, для Line ещё **Cumulative**.
- Pivot: «+» у заголовка Total добавляет группировку, «−» убирает, **Flip axis** (⇄) меняет строки и колонки местами, клик по названию меры сортирует, **Download xlsx** выгружает в Excel.
- **Insert in Spreadsheet** переносит pivot в редактируемую таблицу в Documents. Кнопка есть только при установленном модуле Documents Spreadsheet (Enterprise).
- Нужную комбинацию сохраняй в **Favorites** (урок 1.1), чтобы не собирать заново.

::: warning
Перед каждым «рецептом» из документации сначала **убери фильтры по умолчанию** (Purchase Orders и текущий месяц). Иначе ты анализируешь только этот месяц, и цифры «не сходятся».
:::

### Три готовых рецепта из документации

1. **Сколько дней везёт каждый поставщик**: Graph → Bar, фильтр Confirmation Date = текущий год, Group By **Vendor**, мера **Days to Receive**.
2. **Vendor costs report** (дорогие поставщики, сезонность цен): Pivot, убрать фильтры, период по Order Date или Confirmation Date, Group By **сначала Vendor**, потом Product, мера **Average Cost** (+ Total / Untaxed Total).
3. **Procurement expenses report** (расходы и бюджет): Pivot, период, Group By Vendor → Product Category, **Comparison: Previous Period** или Previous Year, меры Total / Untaxed Total, Average Cost, Days to Confirm / Days to Receive, Qty Ordered / Received, Qty Billed / to be Billed.

## 5. On-Time Delivery Rate поставщика

Нужно приложение Inventory (модуль purchase\_stock). Где видно:

- на карточке контакта-поставщика — smart button **On-time Rate** с процентом. Если данных нет, кнопка скрыта;
- в RFQ рядом с Expected Arrival — ссылка **«NN% On-Time Delivery»** или «No data yet». После подтверждения PO ссылка пропадает;
- клик открывает отчёт **On-time Delivery**: столбики по продуктам, фильтр **Effective Date Last Year**, поиск по Vendor и Product.

Формула (по количеству, а не по заказам):

```text
On-Time Rate = количество, полученное не позже Expected Arrival строки
               ÷ заказанное количество этих строк × 100

Учитываются: строки подтверждённых PO за последние 365 дней
             (системный параметр purchase_stock.on_time_delivery_days),
             только не-услуги и только строки, где уже что-то получено.
Сравниваются даты (без времени): приход в тот же день = вовремя.
```

Пример: в строке заказано 10 кресел, Expected Arrival 10.11. Получено 6 шт. 08.11 и 4 шт. 14.11. Вовремя только 6 из 10, это 60% по строке. Строка, где ещё ничего не получено, в расчёт не попадает: она не тянет процент вниз, пока не придёт первая партия.

::: note
**Что видно в исходниках 19.0** (разработчику; на экзамене достаточно смысла метрик):

• `purchase.report` — SQL-view (`_auto = False`) по `purchase_order_line`; `delay` = age(date\_approve, date\_order), `delay_pass` = age([l.date](http://l.date)\_planned, date\_order). Если PO подтвердили раньше Order Deadline, Days to Confirm будет отрицательным;

• Average Cost в группировке переопределён в `_read_group_select` как Σ(цена × qty) / Σqty, то есть средневзвешенная;

• отчёт не мультивалютный в полном смысле: суммы приводятся к валюте компании через курс PO и таблицу курсов;

• `vendor.delay.report` — SQL-view по stock.move; On-Time Delivery Rate в группе = Σ on-time / Σ total × 100 (тоже взвешенная, а не среднее процентов);

• `res.partner.on_time_rate` = −1, когда данных нет, поэтому кнопка скрыта;

• плитки дашборда считает `purchase.order.retrieve_dashboard()`, OTD добавляет purchase\_stock.
:::

## 6. Дашборд Purchase & Vendor analysis (приложение Dashboards)

*Dashboards ‣ Logistics ‣ Purchase & Vendor analysis*. По умолчанию его видят только **администраторы Inventory**, а права на дашборды настраиваются группами пользователей в самом приложении Dashboards. Период по умолчанию — **All time**, его меняют над дашбордом, а фильтровать по поставщику можно через поиск.

- 8 карточек: Purchased value, Average order value, Number of orders, Quantity ordered, Days to receive, Days to Confirm, **Supplier service level** (получено ÷ заказано, %; на него влияют заказы с будущей датой прихода), **On time deliveries** (% вовремя по Expected Arrival).
- Графики и таблицы: Purchase Value by confirmation date, % On time deliveries by vendor, Top vendors by amount, Top vendors by lead time in days, Average product purchased cost by confirmation week, Top purchase orders by value, Top 10 late receipts, Top purchased products, Purchase Orders by Buyer.
- «Days to receive» и «lead time» здесь тоже считаются от Order Deadline до Expected Arrival строки. Изменение Scheduled Date в самой приёмке на них **не влияет**.

## 7. Сценарий «ОфисКомфорт»: квартальный разбор поставщиков

Начало декабря. Директор «ОфисКомфорта» просит закупщика к пятнице подготовить разбор поставщиков за год и понять, кому отдать заказ на мебель для нового офиса клиента.

**Шаг 1. Утро: дашборд RFQ.** Плитки: New 3, RFQ Sent 2, **Late RFQ 1** (Order Deadline по RFQ «КанцОпту» прошёл вчера), **Not Acknowledged 2**, **Late Receipt 1** (столы Wood Corner). Клик по Late Receipt открывает PO, закупщик пишет поставщику. По Not Acknowledged выясняется, что «БелБумага» ответила по телефону, и закупщик сам нажимает **Acknowledge**. Days to Order = 3,4 при Days to Purchase = 2, поэтому плитка оранжевая: RFQ подтверждаем медленнее нормы.

**Шаг 2. Сколько тратим.** *Purchase ‣ Reporting ‣ Purchase* → Pivot → убрать фильтры по умолчанию → **Purchase Orders** + Confirmation Date **Q4** → Comparison **Previous Period** → Group By **Vendor**, затем **Product Category** → меры Untaxed Total и Average Cost. Видно: «Мебель» у Wood Corner выросла на 40% к Q3, а средняя цена бумаги у «БелБумаги» за квартал не изменилась.

**Шаг 3. Обещания поставщиков.** Graph → Bar, Confirmation Date = 2026, Group By Vendor, мера **Days to Receive**: «БелБумага» 2,0 дня, Wood Corner 7,0. Затем мера **Effective Days To Arrival**: «БелБумага» 2,3, Wood Corner **10,5**. Разница 3,5 дня — это то, на сколько Wood Corner в среднем опаздывает к своему же обещанию.

**Шаг 4. Дисциплина.** Карточка Wood Corner → smart button **On-time Rate**:

```text
Строка 1: кресла 10 шт., Expected Arrival 10.11 → 6 шт. 08.11 (вовремя), 4 шт. 14.11 (поздно)
Строка 2: столы 20 шт., Expected Arrival 20.11 → 20 шт. 19.11 (вовремя)
Строка 3: лампы 5 шт., Expected Arrival 01.12 → ещё ничего не получено (не учитывается)

On-Time Rate = (6 + 20) / (10 + 20) × 100 = 86,7% → кнопка покажет 87%
```

У «БелБумаги» — 98%. В отчёте On-time Delivery по Wood Corner видно, что опаздывают именно кресла.

**Шаг 5. Решение и отчёт.** Заказ на мебель отдаём Wood Corner (лучшая цена), но в RFQ ставим Expected Arrival с запасом 4 дня и поручаем контролировать Late Receipt. Pivot из шага 2 закупщик сохраняет в Favorites «Расходы по поставщикам, квартал» и выгружает в xlsx для директора. Для красивого общего вида директору показывают *Dashboards ‣ Logistics ‣ Purchase & Vendor analysis*, но доступ туда пришлось выдать отдельно: по умолчанию он только у администраторов Inventory.

## 8. Что изменилось в Odoo 19

- **Дашборд RFQ переработан**: вместо 18-х «All RFQs / To Send / Waiting / Late», «Avg Order Value», «Purchased Last 7 Days», «Lead Time to Purchase», «RFQs Sent Last 7 Days» теперь плитки New, RFQ Sent, Late RFQ, **Not Acknowledged**, **Late Receipt** (All и My) и метрики **OTD** и **Days to Order**. Сравнивал шаблоны дашборда в ветках 18.0 и 19.0. Документация по RFQ dashboard пока описывает старый вид.
- Меры Purchase Analysis, Effective Days To Arrival и логика On-Time Delivery Rate по сути те же, что в 18. На экзамене их спрашивают в терминах интерфейса 19 (Order Deadline, Expected Arrival, Confirmation Date).
- Готовый дашборд **Purchase & Vendor analysis** в приложении Dashboards описан в документации 19 (раздел Logistics).

## 9. Вопросы для самопроверки

1. Где открыть Purchase Analysis и кто его увидит?  
   A) Purchase ‣ Reporting ‣ Purchase — пользователи с правом Purchase: Administrator  
   B) Purchase ‣ Reporting ‣ Purchase — любой пользователь Purchase: User  
   C) Inventory ‣ Reporting ‣ Purchase Analysis — администратор Inventory  
   D) Purchase ‣ Orders ‣ Purchase Analysis — все внутренние пользователи
2. Что показывает мера **Days to Receive** в Purchase Analysis?  
   A) Дни от Confirmation Date до фактического завершения приёмки  
   B) Дни от Order Deadline до Expected Arrival строки заказа  
   C) Дни от создания RFQ до подтверждения PO  
   D) Дни от приёмки до регистрации счёта поставщика
3. Поставщик Wood Corner за последний год: строка A — заказано 10, вовремя получено 6, позже ещё 4; строка B — заказано 20, все 20 получены вовремя; строка C — заказано 5, ещё ничего не получено. Какой On-Time Delivery Rate покажет карточка поставщика?  
   A) 74%  
   B) 87%  
   C) 100%  
   D) 60%
4. Закупщик открыл *Purchase ‣ Reporting ‣ Purchase* и ничего не менял. Что он видит?  
   A) Pivot по поставщикам за всё время  
   B) Линейный график Untaxed Total по Confirmation Date с фильтрами Purchase Orders и текущий месяц  
   C) Столбчатый график Total по поставщикам за текущий год, включая RFQ  
   D) Список строк заказов, сгруппированный по продуктам
5. На дашборде RFQ плитка **Not Acknowledged** показывает 2. Что это за документы и как убрать их из плитки?  
   A) RFQ, не отправленные поставщику; нажать Send by Email  
   B) Подтверждённые PO без подтверждения от поставщика; нажать Acknowledge на PO или дождаться подтверждения поставщиком на портале  
   C) PO с опоздавшей приёмкой; провести приёмку  
   D) RFQ с прошедшим Order Deadline; перенести Order Deadline
6. Сценарий: директор «ОфисКомфорта» хочет сравнить расходы Q4 с Q3 по каждому поставщику с разбивкой по категориям продуктов, видеть средневзвешенную цену и отдать таблицу бухгалтеру в Excel. Опиши по шагам, что ты сделаешь в Purchase Analysis (вид, фильтры, сравнение, группировки, меры, выгрузка) и какую одну типичную ошибку нужно не допустить в самом начале.

## Документация

- [Purchase Analysis report](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/advanced/analyze.html) — меры и два сценария (Days to Receive по поставщикам, расходы по поставщику)
- [Vendor costs report](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/advanced/vendor_costs_report.html) · [Procurement expenses report](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/advanced/procurement_expenses_report.html)
- [Purchase & Vendor analysis dashboard](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/advanced/purchase_dashboard.html)
- [RFQ dashboard (в разделе RFQ)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/rfq.html) — описание устарело относительно интерфейса 19
- [Reporting essentials](https://www.odoo.com/documentation/19.0/applications/essentials/reporting.html) · [Search, filter and group](https://www.odoo.com/documentation/19.0/applications/essentials/search.html) · [Lead times (Days to Purchase)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment/lead_times.html)
- Исходники 19.0: [purchase/report/purchase\_report.py](https://github.com/odoo/odoo/blob/19.0/addons/purchase/report/purchase_report.py) · [purchase/report/purchase\_report\_views.xml](https://github.com/odoo/odoo/blob/19.0/addons/purchase/report/purchase_report_views.xml) · [purchase\_stock/report/purchase\_report.py](https://github.com/odoo/odoo/blob/19.0/addons/purchase_stock/report/purchase_report.py) · [purchase\_stock/report/vendor\_delay\_report.py](https://github.com/odoo/odoo/blob/19.0/addons/purchase_stock/report/vendor_delay_report.py) · [purchase\_stock/models/res\_partner.py (on\_time\_rate)](https://github.com/odoo/odoo/blob/19.0/addons/purchase_stock/models/res_partner.py) · [purchase/static/src/views/purchase\_dashboard.xml](https://github.com/odoo/odoo/blob/19.0/addons/purchase/static/src/views/purchase_dashboard.xml) · [purchase/models/purchase\_order.py (retrieve\_dashboard)](https://github.com/odoo/odoo/blob/19.0/addons/purchase/models/purchase_order.py)

Модуль 4 «Закупки» завершён.
