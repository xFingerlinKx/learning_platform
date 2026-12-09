---
title: 'Пополнение: min/max, MTO, маршруты на строке заказа, сроки'
slug: inventory-replenishment-min-max-mto
direction: odoo-functional
module: inventory
order: 50
level: intermediate
kind: lesson
est_minutes: 15
summary: 'Пополнение: min/max, MTO (в 19 включается настройкой), несколько маршрутов на строке SO, сроки. Модуль «Склад и логистика (Inventory)», подготовка к Odoo 19 Functional Certification.'
outcomes:
- Три стратегии пополнения
- Replenish on Order (MTO) в Odoo 19
- 'Маршруты на строке заказа: в 19 их можно выбрать несколько'
- Сроки (lead times) и даты
prerequisites: []
tags:
- inventory
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Replenishment (стратегии)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment.html
- title: Lead times
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment/lead_times.html
status: published
updated: 2026-12-09
lang: ru
---

## 1. Зачем этот урок

В уроке 4.5 мы разобрали пополнение глазами закупщика: правила min/max (reordering rules), отчёт Replenishment, Horizon, Suggest. В уроке 5.4 увидели механику: маршруты и правила (pull/push). Сегодня соединяем это в одну картину:

- какие **три стратегии пополнения** есть в Odoo и когда какую выбирать;
- как работает **Replenish on Order (MTO)** в Odoo 19 от настройки до отгрузки, и что будет при отмене заказа;
- как в 19 выбрать **несколько маршрутов на строке заказа** и как Odoo их перебирает;
- как Odoo считает **даты**: Customer Lead Time, Security Lead Time for Sales, Shipping Policy, Vendor Lead Time, Days to Purchase, сроки производства.

> Главная мысль урока: пополнение отвечает на два вопроса. **Что** и **когда** заказывать решает стратегия (min/max, MTO, MPS). **К какой дате** решают сроки (lead times): Odoo считает их **назад** от даты отгрузки клиенту (логика just-in-time).

## 2. Три стратегии пополнения

Документация Odoo 19 называет три способа: правила пополнения (reordering rules), маршрут MTO и Master Production Schedule (MPS). Каждый создаёт или предлагает заказ поставщику (PO) или заказ на производство (MO).

|  | Reordering rules (min/max) | MTO | MPS |
| --- | --- | --- | --- |
| Сигнал | Прогноз (Forecast) упал ниже Min | Подтверждён заказ клиента (SO) | Плановик вводит прогноз продаж в панели |
| Связь SO ↔ PO/MO | Нет | Да, смарт-кнопка | Нет |
| Товар держим на складе | Да | Нет, заказываем под клиента | Да, по плану |
| Когда выбирать | Ходовой товар, стабильный спрос | Товар под заказ, непредсказуемый спрос, мало места, дорогой и редкий товар | Долгосрочное планирование производства |

::: warning
По документации MPS **нельзя** использовать вместе с правилами пополнения: автоматика правил ломает ручное планирование MPS. Это частый вопрос на экзамене.
:::

Ещё одно отличие из документации: при MTO черновик PO/MO создаётся **сразу** при подтверждении SO. При reordering rules черновик создаётся, когда прогноз падает ниже Min, и пока PO/MO не подтверждён, Odoo **дописывает** в него количество при изменении прогноза.

Кратко о min/max (подробно в уроке 4.5): *Inventory ‣ Operations ‣ Replenishment*, поля Min / Max / To Order, Trigger **Auto** или **Manual**, Multiple, Horizon. Если Forecast \< Min, то To Order = Max − Forecast, с округлением вверх до Multiple.

## 3. Replenish on Order (MTO) в Odoo 19

### Включение (новое в 19)

В Odoo 19 маршрут **Replenish on Order (MTO)** по умолчанию **в архиве**. Включить: *Inventory ‣ Configuration ‣ Settings* → блок **Logistics** (в конце страницы) → **Replenish on Order (MTO)** → Save. Галочка просто разархивирует маршрут.

### Настройка товара

1. Карточка товара → вкладка **Inventory** → группа **Operations** → поле **Routes** → отметить **Replenish on Order (MTO)**.
2. **Покупной товар**: галочка **Purchase** под названием, вкладка **Purchase** → поставщик (Vendor) и цена. Без поставщика RFQ не создастся.
3. **Производимый товар**: смарт-кнопка **Bill of Materials** → New. Без спецификации (BoM) MO не создастся.

::: note
В Odoo 19 маршруты **Buy** и **Manufacture** по умолчанию скрыты в поле Routes товара: они применяются автоматически, если у товара есть поставщик или BoM. Показать их на товаре можно так: включить Multi-Step Routes → *Configuration ‣ Routes* → маршрут → **Applicable On ‣ Products**.
:::

### Как это работает внутри

Маршрут MTO состоит из одного pull-правила на каждом складе: `WH/Stock → Customers` с Supply Method **Trigger Another Rule** (make\_to\_order). Значит, правило не берёт товар со склада, а говорит: «товар нужен в WH/Stock, найдите правило, которое его туда привезёт». Следующее правило это Buy (RFQ) или Manufacture (MO).

```text
SO Confirm
  └─ доставка WH/Stock → Customers   (правило MTO, Trigger Another Rule)
        └─ «нужно в WH/Stock» → правило Buy → RFQ поставщику   (или Manufacture → MO)
```

::: note
**Правила MTO, которые любят на экзамене:**

1. RFQ/MO создаётся при **каждом** подтверждении SO, **даже если** товар есть на складе.
2. RFQ/MO связан с SO смарт-кнопкой (Purchase / Manufacturing), а пришедший товар зарезервирован под этот SO.
3. MO по умолчанию подтверждается сразу; RFQ остаётся черновиком, его подтверждает закупщик (Confirm Order).
4. Если **отменить RFQ/MO**, Odoo **не** создаст замену. Новый документ можно сделать руками, но связать его с исходным SO смарт-кнопкой нельзя. Поэтому при изменении спроса документ правят, а не отменяют.
5. Если **отменить SO**, доставка отменяется автоматически, а RFQ/MO **остаются**, в их чаттере появляется предупреждение об отмене SO. Их можно отменить руками или использовать для другого заказа.
:::

### MTO или правило 0/0/1

Правило Min 0 / Max 0 с маршрутом Buy тоже заказывает «ровно сколько продали», но товар не зарезервирован под конкретный заказ и связи SO ↔ PO нет (таблица в уроке 4.5). Если нужно «этот товар для этого клиента», выбирай MTO.

### Вариант «сначала со склада»

У pull-правила есть третий Supply Method: **Take From Stock, if unavailable, Trigger Another Rule** (mts\_else\_mto). Правило берёт то, что есть в Source Location, и запускает следующее правило только на недостающее количество. Стандартное MTO-правило в 19 создаётся с **Trigger Another Rule**; поменять способ можно в *Configuration ‣ Rules* (нужен Multi-Step Routes), но помни, что правило общее для всех товаров с этим маршрутом.

## 4. Маршруты на строке заказа: в 19 их можно выбрать несколько

Нужен **Multi-Step Routes**. На строке SO включи колонку **Routes** через Optional Columns (иконка настроек справа в заголовке строк).

- В Odoo 18 на строке было поле **Route** (один маршрут). В Odoo 19 это поле **Routes** (many2many, проверено по коду sale\_stock 19.0): можно отметить несколько маршрутов.
- В списке видны только маршруты с галочкой **Applicable On ‣ Sales Order Lines**. Маршрут Dropship её имеет. У маршрута MTO по умолчанию отмечены только **Products** и **Product Categories**, поэтому для MTO на строке поставь в маршруте галочку **Sales Order Lines**.
- Выбранные маршруты передаются по всей цепочке документов: и доставке, и тому, что она запускает.

Как Odoo выбирает правило на каждом шаге цепочки (код stock\_[rule.py](http://rule.py) 19.0):

```text
1. маршруты строки SO (сначала те, что есть и на товаре, затем по Sequence маршрута)
2. если там нет правила для этого места: маршруты Package Type упаковки строки
3. затем маршруты товара + его категории
4. затем маршруты склада
```

Это тот же приоритет, что в уроке 5.4, только на первом уровне теперь набор маршрутов, а не один.

::: note
Типичный приём: товар обычно продаётся со склада (пополняется min/max), но для одного крупного заказа нужно закупить партию **под этого клиента**. Не меняй товар: выбери MTO только на строке этого SO.
:::

## 5. Сроки (lead times) и даты

Документация перечисляет сроки в порядке, в котором Odoo считает их **назад** от даты отгрузки:

| Срок | Где задаётся | Что делает |
| --- | --- | --- |
| Customer Lead Time | Товар → вкладка **Inventory** → Customer Lead Time (дни) | Дни от подтверждения SO до отгрузки со склада. Копируется в Lead Time строки SO |
| Security Lead Time for Sales | *Inventory ‣ Configuration ‣ Settings* → **Advanced Scheduling** | Запас для всей компании: дата доставки (Scheduled Date) ставится на N дней **раньше** |
| Shipping Policy | Заказ → вкладка **Other Info** | **As soon as possible**: по самому короткому сроку; **When all products are ready**: по самому длинному |
| Manuf. Lead Time | BoM → вкладка **Miscellaneous** | Дни на производство; начало MO = дата отгрузки − этот срок |
| Days to prepare Manufacturing Order | BoM → Miscellaneous (кнопка **Compute**) | Дни на компоненты: Compute берёт самый длинный срок среди компонентов |
| Vendor Lead Time | Товар → вкладка **Purchase** → строка поставщика → Lead Time | Дни от подтверждения PO до прихода. Берётся верхняя строка прайс-листа поставщика |
| Days to Purchase | Settings → **Advanced Scheduling** → Days to Purchase | Дни, пока поставщик подтвердит RFQ. Работает только для pull (min/max и MTO): расширяет окно прогноза, но **не** меняет разрыв Order Deadline → Expected Arrival |

::: warning
Все сроки считаются в **календарных** днях: выходные, праздники и загрузка рабочих центров не учитываются. Если на заказе указана **Delivery Date** (commitment\_date, вкладка Other Info), доставка планируется от неё, а не от сроков товаров. Если поставить дату раньше расчётной, Odoo покажет предупреждение.
:::

Примеры из документации Odoo 19:

- **Запас для продаж.** Security Lead Time for Sales = 1 день: доставка, которая планировалась на 6 апреля, получает Scheduled Date 5 апреля.
- **Shipping Policy.** Сегодня 2 апреля, коврик 8 дней, резинка 5 дней. As soon as possible → 7 апреля; When all products are ready → 10 апреля.
- **Закупка.** Сегодня 21 апреля, Vendor Lead Time 1, Days to Purchase 2 → Order Deadline 23 апреля, Expected Arrival 24 апреля.

Ключевые даты RFQ/PO: **Order Deadline** (последний день, чтобы подтвердить RFQ) и **Expected Arrival** (= Order Deadline + Vendor Lead Time). PO с прошедшей Expected Arrival считается просроченным и попадает в блок **Late** на панели Purchase.

Посмотреть, из чего Odoo сложил сроки, можно в Replenishment → иконка **(i)** → окно Replenishment Information (урок 4.5).

## 6. Сценарий: «ОфисКомфорт» продаёт стол на заказ

Компания «ОфисКомфорт», склад MSK с доставкой в 1 шаг. Новый товар: подъёмный стол **Wood Corner Lift 160**. Его делают под размер клиента, держать на складе смысла нет → стратегия **MTO**.

1. **Настройки.** Inventory Settings → Logistics → **Replenish on Order (MTO)** → Save. В Advanced Scheduling включить **Security Lead Time for Sales** = 1 день.
2. **Товар.** Goods, Track Inventory, галочки Sales и Purchase. Вкладка Purchase: поставщик Wood Corner, цена, **Lead Time 10** дней. Вкладка Inventory: Routes → **Replenish on Order (MTO)**; **Customer Lead Time 14** дней.
3. **Заказ.** 10.12.2026 менеджер создаёт SO клиенту на 3 стола и нажимает Confirm. Lead Time строки = 14 → ожидаемая дата 24.12, а Scheduled Date доставки MSK/OUT = **23.12** (минус 1 день запаса).
4. **Документы.** На SO появились смарт-кнопки **Delivery** и **Purchase**. RFQ поставщику Wood Corner на 3 стола создан сразу, хотя Forecast не трогали и min/max нет. Odoo планирует его назад от даты доставки: приход к 23.12, а Order Deadline около 13.12 (23.12 − 10 дней).
5. **Закупщик** проверяет, что поставщик успевает, и нажимает **Confirm Order**. Когда столы приходят: **Receive** → Validate. Столы сразу резервируются под доставку этого SO.
6. **Отгрузка.** На SO → Delivery → Validate. Delivered = 3, можно выставлять счёт.
7. **Что если клиент передумал до прихода?** Если отменить SO, доставка отменится сама, а PO останется, в его чаттере будет предупреждение. Закупщик решает: отменить PO у поставщика или оставить столы под другой заказ. А если клиент уменьшил заказ до 2 столов, правят количество в PO, а не отменяют его: замену Odoo не создаст.

## 7. Что изменилось в Odoo 19

- Маршрут MTO по умолчанию в архиве; включается настройкой **Replenish on Order (MTO)** в блоке Logistics.
- Buy и Manufacture скрыты в Routes товара и применяются автоматически по поставщику / BoM.
- На строке SO поле **Routes** (несколько маршрутов) вместо одного **Route** в 18.
- В Replenishment появился **Suggest**: количество по истории продаж (урок 4.5).
- Документация 19 описывает Shipping Policy и Days to prepare Manufacturing Order как отдельные виды сроков.

## 8. Типичные ловушки

- «Включил MTO на товаре, а товар есть на складе, почему RFQ?» → так и задумано: MTO всегда заказывает под SO.
- RFQ не создаётся → у товара нет поставщика (или у производимого нет BoM).
- MTO нет в Routes строки SO → у маршрута не отмечено Applicable On ‣ Sales Order Lines.
- Отменили RFQ, созданный MTO → новый документ уже не будет связан с SO.
- MPS и reordering rules на одних товарах → по документации так делать нельзя.
- Ждут, что сроки учтут выходные → нет, только календарные дни.

## 9. Вопросы для самопроверки

1. В новой базе Odoo 19 в поле Routes товара нет варианта Replenish on Order (MTO). Что сделать?
   - A) Включить Multi-Step Routes
   - B) Включить Replenish on Order (MTO) в Inventory Settings → Logistics: маршрут в 19 по умолчанию в архиве
   - C) Установить модуль Dropshipping
   - D) Создать правило пополнения Min 0 / Max 0
2. У товара маршрут MTO и поставщик, на складе 5 шт. Подтверждён SO на 2 шт. Что произойдёт?
   - A) Доставка из остатка, RFQ не создаётся
   - B) Создаётся RFQ на 2 шт., связанный с SO смарт-кнопкой, хотя остаток есть
   - C) RFQ создаётся, только если остаток станет ниже Min
   - D) Odoo покажет ошибку: у MTO-товара не должно быть остатка
3. По MTO-заказу клиента уже создан RFQ. Клиент отменил заказ, менеджер отменил SO. Что верно?
   - A) Отменятся и доставка, и RFQ
   - B) Доставка отменится, RFQ останется с предупреждением в чаттере
   - C) Доставка и RFQ останутся, их надо отменять руками
   - D) RFQ автоматически превратится в правило пополнения
4. Customer Lead Time товара 7 дней, Security Lead Time for Sales 2 дня, Delivery Date на заказе не указана. SO подтверждён 1 марта. Какая Scheduled Date будет у доставки?
   - A) 8 марта
   - B) 10 марта
   - C) 6 марта
   - D) 1 марта
5. В заказе два товара: срок одного 3 дня, другого 9 дней. Shipping Policy = When all products are ready, сегодня 10 мая. Какая Scheduled Date доставки?
   - A) 13 мая
   - B) 19 мая
   - C) 22 мая
   - D) Две доставки: 13 и 19 мая
6. Сценарий (ответ текстом). «ОфисКомфорт» продаёт кресло Ergo Chair со склада MSK, оно пополняется правилом min/max. Корпоративный клиент заказал 40 кресел, и их нужно закупить у поставщика **именно под этот заказ**, со связью SO ↔ PO, не меняя обычные продажи. Опиши для Odoo 19: что включить в настройках; что поменять в маршруте MTO и почему; что сделать на строке SO; какие документы появятся и как они связаны; почему здесь не подходит отметить MTO на карточке товара.

## Документация

- [Replenishment (стратегии)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment.html) · [Replenish on order (MTO)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment/mto.html) · [Reordering rules](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment/reordering_rules.html)
- [Lead times](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment/lead_times.html) · [Routes and push/pull rules](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/daily_operations/use_routes.html)
- Исходники 19.0: [sale\_stock/models/sale\_order\_line.py](https://github.com/odoo/odoo/blob/19.0/addons/sale_stock/models/sale_order_line.py) (Routes на строке, Lead Time) · [stock/models/stock\_rule.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_rule.py) (поиск правила, Supply Method) · [stock/data/stock\_data.xml](https://github.com/odoo/odoo/blob/19.0/addons/stock/data/stock_data.xml) (маршрут MTO) · [purchase\_stock/models/stock\_rule.py](https://github.com/odoo/odoo/blob/19.0/addons/purchase_stock/models/stock_rule.py) (Vendor Lead Time, Days to Purchase)
