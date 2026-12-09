---
title: Пополнение из закупок и предложения количеств по прогнозу (новое в 19)
slug: purchase-replenishment-forecast
direction: odoo-functional
module: purchase
order: 50
level: intermediate
kind: lesson
est_minutes: 15
summary: Пополнение из закупок и предложения количеств по прогнозу (новое в 19). Модуль «Закупки (Purchase)», подготовка к Odoo 19 Functional Certification.
outcomes:
- Подготовка продукта к автопополнению из закупок
- 'Reordering rules: Min, Max, To Order'
- 'Отчёт Replenishment: кнопки и приёмы'
- 'Suggest: количества по историческому спросу (новое в 19)'
prerequisites: []
tags:
- purchase
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Replenishment (Inventory, Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment.html
- title: Reordering rules
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment/reordering_rules.html
- title: Replenishment report
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment/report.html
- title: Configure reordering rules (Purchase)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/products/reordering.html
- title: Suggest quantities based on historical demand
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/advanced/suggest.html
- title: Replenish on order (MTO)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment/mto.html
status: published
updated: 2026-12-09
lang: ru
---

## 1. Зачем этот урок

До сих пор RFQ в наших уроках создавал человек: открыл Purchase, нажал New, выбрал поставщика. На реальном складе так работают только с редкими и дорогими позициями. Расходники, ходовой товар, комплектующие пополняются **по правилам**, а закупщик лишь проверяет и подтверждает то, что Odoo уже подготовил.

В Odoo 19 есть три «двигателя», которые сами создают или предлагают закупки:

1. **Reordering rules** (правила пополнения, min/max) — держат прогнозный остаток между минимумом и максимумом. Бывают **Auto** и **Manual**.
2. **Replenish on Order (MTO)** — закупка под конкретный заказ клиента. Подробно разберём в модуле «Склад», сегодня только сравним с правилом 0/0/1.
3. **Suggest** — новая в 19 кнопка в каталоге продуктов RFQ: Odoo считает, сколько купить у этого поставщика, исходя из **истории спроса** (продажи, расход в производстве) за выбранный период.

> Главная мысль урока: **reordering rule** смотрит в **будущее** (прогнозный остаток, Forecast, ниже Min → докупить до Max), а **Suggest** смотрит в **прошлое** (средний спрос за период × на сколько дней закупаем − что уже есть и едет). Первое — «pull» по порогам, второе — «push» по статистике.

## 2. Термины

- **On Hand** — физический остаток сейчас.
- **Forecast** (прогноз, `virtual_available`) — On Hand + входящие − исходящие движения до даты прогноза.
- **Reordering rule** — запись `stock.warehouse.orderpoint`: продукт, место (Location), **Min**, **Max**, **Trigger** (Auto/Manual), Route, Vendor, Multiple.
- **To Order** — сколько Odoo собирается заказать по правилу. По умолчанию столько, чтобы прогноз дошёл до Max; в отчёте Replenishment можно поправить руками.
- **Replenishment report** — дашборд *Inventory ‣ Operations ‣ Replenishment*: «потребности» (needs), которые пора заказать.
- **Scheduler** — плановое действие, которое раз в день проверяет все правила.
- **Horizon** (horizon days) — на сколько дней вперёд дополнительно смотреть при расчёте прогноза.
- **Suggest** — режим каталога продуктов в RFQ, который предлагает количества по историческому спросу.

## 3. Подготовка продукта к автопополнению из закупок

Чтобы правило создавало именно **RFQ**, продукт должен быть настроен так:

1. Карточка продукта: под названием стоит галочка **Purchase**.
2. Вкладка **General Information**: **Product Type** = **Goods**, галочка **Track Inventory** (без учёта остатков считать прогноз нечего).
3. Вкладка **Purchase**: в прайс-листе поставщиков (Vendor) есть хотя бы одна строка. Правило берёт **верхнего** поставщика списка (порядок строк = приоритет), если в самом правиле не указан Vendor.
4. Вкладка **Inventory**, Routes: маршрут **Buy**. Если отмечены и Buy, и Manufacture, а в правиле маршрут не выбран, Odoo использует сначала Buy, потом Manufacture.

::: warning
Нет поставщика в прайс-листе — нет RFQ. При ручном заказе из Replenishment Odoo покажет предупреждение с кнопкой перехода на карточку продукта, чтобы добавить поставщика.
:::

## 4. Reordering rules: Min, Max, To Order

Создать правило можно двумя путями:

- *Inventory ‣ Operations ‣ Replenishment* → **New**;
- кнопка **Reordering Rules** (иконка ↻) на карточке продукта → **New**. Если кнопок много, она прячется под **More**.

Поля строки: **Product**, **Location** (по умолчанию WH/Stock), **Min**, **Max**, **To Order**. Дополнительные колонки **Trigger**, **Route**, **Vendor**, **Bill of Materials**, **Multiple** скрыты: их включают через иконку настроек колонок справа в заголовке списка.

Логика расчёта:

```text
Если Forecast < Min  →  To Order = Max − Forecast
затем To Order округляется ВВЕРХ до кратного Multiple
```

Пример из документации: Min 10, Max 40, Multiple = упаковка по 6.

- Forecast 10 → нужно 30, это кратно 6 → To Order **30**.
- Forecast 8 → нужно 32, не кратно 6 → округляем вверх до **36**, на складе окажется чуть больше Max. Odoo покажет значок предупреждения о возможном избытке.

В выпадающем списке Multiple видны только упаковки, которые указаны в прайс-листе поставщика продукта (вспомни упаковки из урока 1.7).

### Auto или Manual

- **Auto** (по умолчанию). RFQ создаётся сам: при запуске планировщика, если Forecast ниже Min, и сразу при подтверждении заказа клиента, который опустил прогноз ниже Min. Если у этого поставщика уже есть черновик RFQ, количество обычно добавляется в него, а не в новый документ.
- **Manual**. Ничего не создаётся само. Правило появляется в отчёте Replenishment (фильтр **To Reorder**), когда пришло время заказывать с учётом сроков поставки, и закупщик нажимает **Order**.

Планировщик работает раз в день. Запустить вручную: режим разработчика → *Inventory ‣ Operations ‣ Run Scheduler* → **Run Scheduler**. Помни, что это запускает и другие плановые действия.

## 5. Отчёт Replenishment: кнопки и приёмы

*Inventory ‣ Operations ‣ Replenishment*. По умолчанию показаны ручные правила, которым пора заказывать. Автоматические тоже доступны, но скрыты фильтром.

- **Order** (иконка грузовика) — сразу создать RFQ (или MO) на количество To Order. Появится уведомление «The following replenishment order has been generated» с номером документа.
- **To Order** можно исправить руками перед нажатием Order. Ручное значение хранится отдельно и сбрасывается после заказа.
- **Automate** (иконка ↻) — переводит правило в **Auto** и сразу заказывает.
- **Snooze** (иконка перечёркнутого колокольчика) — спрятать правило на период. Только для **Manual**: автоматическое правило «усыпить» нельзя, Odoo предложит его **архивировать**.
- **Replenish → Order to Max** (выдели строки галочками) — заказать до Max, даже если прогноз ещё выше Min. Полезно, чтобы набрать сумму для скидки или бесплатной доставки.
- Иконка **(i)** — окно **Replenishment Information**: сроки поставки (lead times) и дата прогноза, а при межскладском пополнении — вкладка Warehouses с остатками других складов.
- Колонка **Vendor** позволяет фильтровать и группировать потребности по поставщику и собирать один заказ.

### Horizon days

Без горизонта Odoo проверяет прогноз на дату «сегодня + срок поставки поставщика». С горизонтом:

```text
Forecasted date = Current date + Vendor Lead Time + Horizon Days
```

Пример из документации: сегодня 18 февраля, на складе 10, правило Min 5 / Max 10, срок поставки 1 день, 23 февраля отгрузка 8 шт. Без горизонта потребность появится в отчёте только 22-го. С горизонтом 4+ дня — уже сегодня. Горизонт хранится на уровне компании, в отчёте он задаётся в левой панели (раздел **Manual** → **Horizon**). Предназначен для ручных правил.

### Временные правила (temporary reordering rules)

Если продукт с маршрутом Buy **без** правила пополнения и с нулевым остатком попал в подтверждённый заказ клиента, Odoo сам добавляет в Replenishment временную строку (Manual) с отрицательным прогнозом. Нажал Order → RFQ создан, а временное правило удаляется (по документации — при подтверждении PO). Это способ закупать «редкие» позиции под спрос без постоянного min/max.

### Правило 0/0/1 против MTO

Правило Min 0 / Max 0 / To Order 1 с маршрутом Buy заказывает ровно столько, сколько ушло в минус по прогнозу. Похоже на **Replenish on Order (MTO)**, но:

|  | 0/0/1 | MTO |
| --- | --- | --- |
| Товар зарезервирован под заказ, который вызвал закупку | Нет, может уйти другому клиенту | Да |
| Ссылка (smart button) между SO и PO | Нет | Да |

## 6. Suggest: количества по историческому спросу (новое в 19)

Функция появилась в онлайн-версии saas-18.4, поэтому для LTS-линейки это новинка Odoo 19. В 18.0 её нет.

**Условия** (документация):

- установлены **Purchase**, **Inventory** и **Sales**;
- по продукту есть хотя бы одна **подтверждённая (validated) доставка** — иначе не из чего считать спрос;
- продукт есть в **прайс-листе этого поставщика** с ценой: Suggest работает в разрезе поставщика;
- Product Type = **Goods**, учёт остатков **By Quantity**.

**Где:** Purchase → New (или открыть RFQ) → выбрать **Vendor** → вкладка Products → кнопка **Catalog**. Каталог по умолчанию отфильтрован по поставщику. В левой панели включить переключатель **Suggest**. Под ним появляются:

- **Replenish for … day(s)** — на сколько дней вперёд закупаем;
- **Based on** — период спроса: **Forecasted**, **Last 7 days**, **Last 30 days**, **Last 3 months**, **Last 12 months**, тот же месяц прошлого года, следующий и через месяц прошлого года (в интерфейсе показаны названиями месяцев, например «December 2025»), квартал прошлого года;
- **x … %** — коэффициент к спросу (по умолчанию 100%): 120% на промо, 80% на спад;
- итоговая сумма = цена поставщика × предложенное количество;
- кнопка **Add All** добавляет все предложения в RFQ, затем **Back to Quotation** и правка руками.

### Формула

```text
Average Daily Demand = (доставлено или израсходовано за период / дней периода) × Percentage
Estimated Demand     = Average Daily Demand × Replenish for
Recommended Qty      = Estimated Demand − (On Hand + Incoming), округление вверх, не меньше 0
```

Что считается спросом: выполненные доставки (дата = **Effective Date**), компоненты, израсходованные в MO, и отправка компонентов субподрядчику со склада, указанного в RFQ. В мультискладе учитываются и внутренние перемещения со склада (центральный склад → магазины). Черновики заказов не учитываются, пока не подтверждены.

Пример из документации: орхидеи, 30 дней, 100%, за период доставлено 20 + 20 = 40 шт. Спрос 40/30 ≈ 1,33 в день. Replenish for 14 → 18,67 → **19** шт. по \$3 = **\$57** (остаток и входящие тут нулевые).

::: note
**Что видно в исходниках 19.0** (полезно разработчику, на экзамене достаточно формулы из документации):

• спрос считается как «в месяц» и переводится в дни через 365,25/12 ≈ 30,44 дня, поэтому дробная часть может слегка отличаться от расчёта «÷30», но округление вверх обычно даёт то же число;

• **Forecasted** работает иначе: история не используется, предлагается «минус прогноза» на дату «сегодня + Replenish for» × %; если прогноз не отрицательный — предложение 0;

• Add All записывает параметры (дни, период, %) **на карточку поставщика**: в следующий раз для этого поставщика каталог откроется с ними. По умолчанию 7 дней, Last 30 days, 100%;

• если продукт уже есть в RFQ, Add All не дублирует строку, а ставит в неё предложенное количество.
:::

::: note
**Когда что использовать.** Стабильный ходовой товар с понятным страховым запасом → reordering rule (Auto или Manual). Сезонный товар или закупка «раз в неделю у одного поставщика на всё сразу» → Suggest с периодом прошлого года и %. Товар под конкретного клиента → MTO. Suggest не создаёт RFQ сам: это всегда ручное действие закупщика.
:::

## 7. Сценарий «ОфисКомфорт»: пополнение офисных расходников

Компания «ОфисКомфорт» (наш сквозной пример) продаёт офисную мебель и расходники. Склад WH, основной поставщик расходников — «БелБумага».

**Шаг 1. Бумага A4 (пачка) — автоматический min/max.**

Продукт: Goods, Track Inventory, маршрут Buy, поставщик «БелБумага» 9,50 BYN, срок поставки 2 дня, упаковка «Коробка 5 пачек» в прайс-листе поставщика. Правило: WH/Stock, Min 20, Max 60, Trigger Auto, Multiple = коробка 5.

Подтвердили заказ клиента на 30 пачек при остатке 42 → Forecast 12 \< 20. Нужно 60 − 12 = 48 → вверх до кратного 5 → **50**. RFQ «БелБумаге» на 50 пачек появился сразу, без планировщика.

**Шаг 2. Картриджи — ручное правило и горизонт.**

Картриджи дорогие, закупщик хочет решать сам: Min 5, Max 15, Trigger Manual. Через 6 дней крупная отгрузка, срок поставки 1 день. Без горизонта строка появится в отчёте за день до отгрузки. Закупщик ставит Horizon 7 → потребность видна сегодня, он правит To Order с 12 на 10 и жмёт **Order**.

**Шаг 3. Добираем до бесплатной доставки.**

«БелБумага» везёт бесплатно от 1500 BYN. В Replenishment группировка по Vendor, выделены «Скрепки» (Forecast 40 при Min 30, Max 100) и «Папки» → **Replenish → Order to Max**. Скрепки заказываются на 100 − 40 = 60, хотя по правилу ещё рано.

**Шаг 4. Кофе в зёрнах для офисов клиентов — Suggest.**

Правила нет, спрос «плавает». Понедельник, закупщик открывает RFQ «БелБумаге» → Catalog → Suggest: Replenish for **14**, Based on **Last 30 days**, **100%**. За 30 дней доставлено 90 пачек, на складе 10, в пути 5.

Спрос ≈ 3 в день → на 14 дней ≈ 42 → 42 − (10 + 5) = **27** пачек.

В декабре корпоративы, закупщик ставит **120%**: по формуле документации ≈ 50,4 − 15 = 35,4 → **36**; в самом Odoo из-за деления на 30,44 дня выйдет ≈ 49,7 − 15 → **35** (см. серый блок выше). Нажимает Add All → Back to Quotation → Confirm Order. В следующий понедельник каталог для «БелБумаги» откроется уже с 14 днями и 120%.

**Шаг 5. Кресло под заказ — временное правило.**

Кресло Ergo Chair Pro держат с нулевым остатком, правила нет. Клиент заказал 2 шт. → в Replenishment появилась временная строка с Forecast −2 → Order → RFQ на 2 шт. После подтверждения PO строка исчезла.

## 8. Что изменилось в Odoo 19

- **Suggest** в каталоге RFQ (переключатель, Replenish for, Based on, %, Add All) — новая функция для LTS-версии, в 18.0 её не было.
- Поле **Multiple** в правилах предлагает упаковки из прайс-листа поставщика. Это согласуется с переработкой единиц измерения в 19 (урок 1.7: категорий UoM больше нет, упаковка — это единица с количеством).
- Остальная механика min/max, Auto/Manual, Snooze и Order to Max знакома по прошлым версиям, но на экзамене её спрашивают в терминах интерфейса 19.

## 9. Вопросы для самопроверки

1. Правило: Min 10, Max 40, Multiple = упаковка 6 шт. Forecast упал до 8. Сколько будет To Order?  
   A) 32  
   B) 36  
   C) 30  
   D) 38
2. Закупщик хочет на месяц спрятать из Replenishment правило с Trigger = Auto и нажимает Snooze. Что произойдёт?  
   A) Правило скроется до указанной даты  
   B) Правило переключится в Manual и скроется  
   C) Odoo выдаст ошибку: «усыплять» можно только ручные правила, автоматическое лучше архивировать  
   D) Правило будет удалено
3. Чем правило 0/0/1 с маршрутом Buy отличается от маршрута Replenish on Order (MTO)? Выбери верное.  
   A) Правило 0/0/1 резервирует закупленный товар под исходный заказ клиента  
   B) При MTO PO связан с заказом клиента smart button-ом и товар зарезервирован под этот заказ; при 0/0/1 связи и резерва нет  
   C) Разницы нет, это два названия одного механизма  
   D) 0/0/1 работает только с Trigger = Manual
4. Suggest: Based on **Last 3 months**, за период доставлено 180 шт. (≈ 2 в день), Replenish for **30** дней, 100%. На складе 20, во входящих 10. Сколько предложит Odoo?  
   A) 60  
   B) 30  
   C) 40  
   D) 0, потому что на складе есть остаток
5. Что из перечисленного НЕ обязательно для работы Suggest?  
   A) Хотя бы одна подтверждённая доставка продукта  
   B) Строка прайс-листа выбранного поставщика с ценой  
   C) Product Type = Goods с учётом остатков по количеству  
   D) Настроенное правило пополнения (reordering rule) на продукте
6. Сценарий: у тонера ручное правило Min 20 / Max 60, Forecast 35, сроки поставки в норме. Поставщик даёт скидку 5% на заказ от 30 шт., и закупщик хочет заказать сейчас. Почему строки тонера нет в отчёте Replenishment с фильтром To Reorder, что нужно нажать, чтобы заказать, и на какое количество будет RFQ?

## Документация

- [Replenishment (Inventory, Odoo 19)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment.html) — обзор стратегий
- [Reordering rules](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment/reordering_rules.html) — Min/Max, Auto/Manual, 0/0/1, Multiple, Route, Horizon
- [Replenishment report](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment/report.html) — Order, Snooze, Order to Max, Horizon, Replenishment Information
- [Configure reordering rules (Purchase)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/products/reordering.html) · [Temporary reordering rules](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/products/temporary_reordering.html)
- [Suggest quantities based on historical demand](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/advanced/suggest.html)
- [Replenish on order (MTO)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment/mto.html)
- Исходники 19.0: [purchase\_stock/models/product.py (suggested\_qty, monthly\_demand)](https://github.com/odoo/odoo/blob/19.0/addons/purchase_stock/models/product.py) · [purchase\_stock/models/purchase\_order.py (action\_purchase\_order\_suggest)](https://github.com/odoo/odoo/blob/19.0/addons/purchase_stock/models/purchase_order.py) · [purchase\_stock/models/res\_partner.py](https://github.com/odoo/odoo/blob/19.0/addons/purchase_stock/models/res_partner.py) · [stock/models/stock\_orderpoint.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_orderpoint.py)
