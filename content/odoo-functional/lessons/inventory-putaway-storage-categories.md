---
title: Стратегии размещения (putaway) и категории хранения
slug: inventory-putaway-storage-categories
direction: odoo-functional
module: inventory
order: 60
level: intermediate
kind: lesson
est_minutes: 15
summary: Правила размещения (putaway), категории хранения и ограничения вместимости местоположений. Модуль «Склад и логистика (Inventory)», подготовка к Odoo 19 Functional Certification.
outcomes:
- 'Правило размещения: поля'
- Какое правило победит
- 'Категории хранения: «поместится ли»'
- 'Сценарий: «ОфисКомфорт», склад MSK'
prerequisites: []
tags:
- inventory
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Putaway rules
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/daily_operations/putaway.html
- title: Storage categories
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/daily_operations/storage_category.html
- title: Locations
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/inventory_management/use_locations.html
- title: Receipts in 1/2/3 steps
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/daily_operations/receipts_three_steps.html
- title: stock/models/product_strategy.py
  url: https://github.com/odoo/odoo/blob/19.0/addons/stock/models/product_strategy.py
- title: stock/models/stock_location.py
  url: https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_location.py
- title: stock/models/stock_storage_category.py
  url: https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_storage_category.py
status: published
updated: 2026-12-20
lang: ru
---

## 1. Зачем этот урок

В уроках 5.3–5.5 мы разобрались, **как** товар попадает на склад: приёмка в 1–3 шага, маршруты, пополнение. Сегодня отвечаем на вопрос **куда именно** его положить внутри склада: на какой стеллаж, в какую ячейку, на какое паллетное место.

- **Правила размещения (putaway rules)**: «если товар X пришёл в локацию A, положи его в подлокацию B».
- **Категории хранения (storage categories)**: ёмкость ячеек по весу, по количеству товара, по числу упаковок, и можно ли смешивать товары.
- Как Odoo выбирает правило, если подходят сразу несколько, и как выбирает ячейку.

> Главная мысль урока: putaway rule отвечает на вопрос **«куда класть»**, storage category отвечает на вопрос **«поместится ли сюда»**. Правило без категории всегда шлёт в одно место. Правило с категорией (**Closest Location**) выбирает свободную ячейку среди подлокаций.

## 2. Что включить

1. *Inventory ‣ Configuration ‣ Settings* → блок **Warehouse** → **Multi-Step Routes** (вместе с ним включится **Storage Locations**) → Save. Так велит документация.
2. Для ёмкости по упаковкам (паллеты, коробки) дополнительно включи **Packages** в блоке **Operations**.
3. После этого в *Inventory ‣ Configuration* появятся меню **Putaway Rules** и **Storage Categories**.

::: note
Для разработчика: в коде 19.0 оба меню требуют только группу `stock.group_stock_multi_locations` (Storage Locations), а не Multi-Step Routes. Putaway работает и при приёмке в 1 шаг. На экзамене отвечай по документации: Multi-Step Routes, который включает Storage Locations.
:::

Правила ещё открываются со смарт-кнопки **Putaway Rules** на карточке товара, на категории товара и на форме локации.

## 3. Правило размещения: поля

*Inventory ‣ Configuration ‣ Putaway Rules* → **New**. Это редактируемый список, одна строка = одно правило.

| Поле | Что значит |
| --- | --- |
| **When product arrives in** | Локация, при поступлении в которую срабатывает правило, например `WH/Stock`. У неё должны быть подлокации. |
| **Product** / **Product Category** | Для какого товара или категории правило. Пусто и там, и там = правило для **всех** товаров. |
| **Package type** | Тип упаковки (виден при включённом Packages), например Pallet. |
| **Store to** | Куда класть. Обязательно та же локация или её **подлокация**, например `WH/Stock/Fruits`. |
| **Sublocation** | **No** / **Last Used** / **Closest Location**, см. ниже. |
| **Having Category** | Категория хранения. Обязательна, когда Sublocation = Closest Location. |
| Ручка слева (Priority) | Порядок правил одного уровня: перетаскиванием. |

Три варианта **Sublocation**:

- **No**: класть ровно в Store to.
- **Last Used**: в ту подлокацию Store to, куда этот товар последний раз положили (последнее выполненное перемещение). Если такого ещё не было, то в Store to.
- **Closest Location**: в подлокацию Store to с категорией хранения из **Having Category**, где товар помещается. Если подходящие ячейки заполнены, по документации товар идёт в Store to.

::: tip
Лучшая практика из документации: заведи **пустое правило** (без товара и категории) с Sublocation = **Last Used**. Тогда Odoo будет предлагать каждому товару его привычное место.
:::

## 4. Какое правило победит

Если подходят несколько правил, Odoo берёт первое по приоритету (документация, сверху вниз):

1. Тип упаковки + товар
2. Тип упаковки + категория товара
3. Тип упаковки
4. Товар
5. Категория товара

Что добавляет код 19.0 (`stock.location._get_putaway_strategy`):

- правило на **саму** категорию товара сильнее, чем правило на её **родительскую** категорию (правило на `All` тоже подходит всем товарам ниже);
- пустое правило (без товара, категории и упаковки) имеет **самый низкий** приоритет;
- внутри одного уровня решает порядок строк (Priority);
- если правило не нашло места (например, все ячейки полны), Odoo пробует следующее подходящее правило. Если не подошло ни одно, товар остаётся в локации назначения приёмки.

> Запомни главный пример из документации: банка лимонада пришла **на паллете**. Правило «любая паллета → WH/Stock/Pallets» (уровень 3) **сильнее**, чем правило «Lemonade can → Shelf 2» (уровень 4). Упаковка всегда важнее товара.

## 5. Категории хранения: «поместится ли»

Шаги из документации: включить настройки → создать категорию с ограничениями → назначить категорию **подлокациям** → указать её в правиле (Having Category).

*Inventory ‣ Configuration ‣ Storage Categories* → **New**:

- **Storage Category**: название, например «Паллетное место».
- **Allow New Product**: когда в ячейку можно положить товар:
  - **If the location is empty**: только в пустую ячейку;
  - **If all products are same**: только если там уже лежит этот же товар (или ячейка пуста);
  - **Allow mixed products** (по умолчанию): разные товары вместе.
- **Max Weight**: предел веса на **каждую** ячейку с этой категорией.
- Вкладка **Capacity by Product**: товар + максимальное количество в одной ячейке.
- Вкладка **Capacity by Package** (нужен Packages): тип упаковки + максимум упаковок, например 2 паллеты.
- Смарт-кнопка **Locations**: каким локациям назначена категория.

Назначить категорию: *Inventory ‣ Configuration ‣ Locations* → открыть подлокацию → поле **Storage Category** (только для типа Internal).

::: warning
**Ловушка Max Weight.** Если у товара задан вес, а Max Weight у категории оставлен **0**, Odoo считает, что ничего не помещается, и в ячейки с этой категорией товар не пойдёт. Документация прямо советует: не работает Closest Location → проверь, что Max Weight больше 0. В коде вес проверяется так: вес в ячейке (с учётом ожидаемых приходов) + вес новой партии ≤ Max Weight.
:::

::: warning
**Odoo не делит количество по ячейкам сам.** Одна строка приёмки → одно предложенное место. Если нужно разложить по двум ячейкам: **Details** справа от количества → **Detailed Operations** → **Add a line**, разбить количество по локациям → Save. Документация добавляет, что 12 шт. при ёмкости 10 всё равно уйдут в эту ячейку. В коде 19.0 такая ячейка по Capacity by Product будет отклонена, и Odoo пойдёт к следующей. На экзамене держись правила «автоматически не делит».
:::

Как Closest Location выбирает ячейку (код 19.0):

1. Сначала ячейки нужной категории, где этот товар (или упаковка этого типа) **уже лежит**, если туда ещё помещается.
2. Потом остальные ячейки этой категории по порядку (по полному имени локации), первая, где проходят все проверки: Allow New Product, вес, ёмкость.

«Closest» означает не физическое расстояние, а «рядом с тем, что уже лежит». Учитываются и остатки, и **ещё не выполненные** перемещения в ячейку.

## 6. Сценарий: «ОфисКомфорт», склад MSK

Склад MSK принимает товар в 1 шаг (урок 5.3) в `MSK/Stock`. Хотим: бумагу и канцелярию на стеллаж канцелярии, кресла Ergo Chair в ячейки кресел не больше 16 шт. в ячейке, остальное на привычное место.

**Шаг 1. Настройки.** Multi-Step Routes (+ Storage Locations) → Save.

**Шаг 2. Локации** (Configuration ‣ Locations, тип Internal):

- `MSK/Stock/Канцелярия`
- `MSK/Stock/Кресла` и в ней `K1` и `K2`

**Шаг 3. Категория хранения** «Ячейка кресел»: Allow New Product = **If all products are same**, Max Weight = **300 кг**, Capacity by Product: Ergo Chair = **16**. Назначаем её на K1 и K2 (не на родителя «Кресла»). Вес Ergo Chair на карточке товара 15 кг.

**Шаг 4. Правила** (все When product arrives in = `MSK/Stock`):

| # | Товар / категория | Store to | Sublocation | Having Category |
| --- | --- | --- | --- | --- |
| 1 | Категория «Канцелярия» | MSK/Stock/Канцелярия | No | — |
| 2 | Товар Ergo Chair | MSK/Stock/Кресла | Closest Location | Ячейка кресел |
| 3 | Пусто (все товары) | MSK/Stock | Last Used | — |

**Шаг 5. Приёмки** (подтверждаем PO, открываем приёмку MSK/IN):

1. 10 кресел. Подходят правила 2 и 3, побеждает 2 (товар сильнее пустого). K1 и K2 пусты → **K1** (первая по имени). Вес 150 кг ≤ 300, 10 ≤ 16.
2. Ещё 5 кресел. Сначала проверяется K1, где кресла уже лежат: 10 + 5 = 15 ≤ 16, вес 225 кг ≤ 300 → **K1**.
3. Ещё 4 кресла. K1: 15 + 4 = 19 > 16, не помещается. K2 пуста → **K2**.
4. 50 пачек бумаги A4 (категория «Канцелярия») → правило 1 → **MSK/Stock/Канцелярия**.
5. Новый товар «Кулер для воды», своего правила нет → правило 3, Last Used. Товар ещё ни разу не принимали → **MSK/Stock**. Кладовщик кладёт его на стеллаж `MSK/Stock/Техника`. Следующая приёмка кулера предложит уже **MSK/Stock/Техника**.

Место назначения на строке приёмки можно поправить вручную до Validate. Odoo только предлагает.

::: note
**Если приёмка в 2 или 3 шага** (урок 5.3): товар сначала приходит в `WH/Input`. Правило «When product arrives in WH/Stock» сработает на внутреннем перемещении Input → Stock (или QC → Stock). Значит, пиши правила для той локации, куда товар реально попадает на последнем шаге.
:::

## 7. Что изменилось в Odoo 19

Логика putaway и категорий хранения **не изменилась**: я сверил модели 18.0 и 19.0 (`product_strategy.py`, `stock_location.py`, `stock_storage_category.py`), там только технический рефакторинг. Новое рядом:

- тип локации **View** переименован в **Virtual** (урок 5.1). Если товар направлен в Virtual-локацию и правило не нашло места, Odoo берёт её первую внутреннюю подлокацию;
- в 19 упаковки товара объединены с единицами измерения (урок 1.7), а **Package Type** для putaway и ёмкости остался прежним.

## 8. Типичные ошибки

- Категорию хранения назначили родительской локации, а не ячейкам → Closest Location ничего не находит.
- Max Weight = 0 при заданном весе товара → ячейки «всегда полны».
- Ищут в Store to локацию «сбоку»: поле предлагает только саму «When product arrives in» и её подлокации.
- Ждут, что 30 шт. разложатся на две ячейки → нет, разбивать вручную в Detailed Operations.
- Забыли, что правило на тип упаковки сильнее правила на товар.

## 9. Вопросы для самопроверки

Ответы я не привожу специально.

1. Для товара Ergo Chair есть три правила с When product arrives in = WH/Stock: (1) категория «Мебель» → WH/Stock/Зал; (2) товар Ergo Chair → WH/Stock/Ряд B; (3) тип упаковки Pallet, без товара и категории → WH/Stock/Паллеты. Пришла паллета (Package Type = Pallet) с креслами Ergo Chair. Куда Odoo предложит её положить?
   - A) WH/Stock/Зал
   - B) WH/Stock/Ряд B
   - C) WH/Stock/Паллеты
   - D) WH/Stock
2. При каком значении поля Sublocation у правила обязательно заполнять Having Category?
   - A) No
   - B) Last Used
   - C) Closest Location
   - D) При любом
3. У категории хранения Allow New Product = If the location is empty, Capacity by Product = 16. В ячейке P1 лежат 3 кресла, ячейка P2 пуста, у обеих эта категория. Правило с Closest Location. Пришло 5 кресел. Куда Odoo их предложит?
   - A) P1, там тот же товар и хватает места
   - B) P2, потому что P1 не пустая
   - C) Поровну в P1 и P2
   - D) Ошибка при проверке приёмки
4. Кладовщик настроил категорию «Полка 20 шт.» (Capacity by Product = 20, Max Weight не заполнен, то есть 0), назначил её ячейкам и правилу Closest Location. Вес товара на карточке 1,2 кг. Товар всё равно не попадает в ячейки. Почему?
   - A) Нужно включить Packages
   - B) Max Weight = 0: при заданном весе товара ячейки считаются заполненными. Нужно поставить Max Weight больше 0
   - C) Closest Location работает только с паллетами
   - D) Нужно отметить Allow mixed products
5. Есть одно пустое правило: When product arrives in = WH/Stock, Store to = WH/Stock, Sublocation = Last Used. Пришёл товар, которого раньше никогда не принимали. Куда его предложат?
   - A) В первую по имени подлокацию WH/Stock
   - B) В WH/Stock
   - C) В локацию, куда последний раз клали любой товар
   - D) Правило не сработает, приёмка остановится с ошибкой
6. Сценарий (ответ текстом). «ОфисКомфорт» на складе BRS (приёмка в 1 шаг) хочет: зерновой кофе (категория «Кофе») всегда класть в `BRS/Stock/Холодный угол`; кофемашины Barista Pro класть в ячейки `BRS/Stock/Техника/T1–T3`, не больше 4 машин в ячейке и только этот товар в ячейке; всё остальное на последнее использованное место. Опиши для Odoo 19: какие настройки включить; какие локации и какую категорию хранения создать (с какими полями) и кому её назначить; какие правила размещения завести. И что предложит Odoo, если в T1 уже 3 машины, T2 и T3 пусты, а пришло 2 машины одной строкой?

## Документация

- [Putaway rules](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/daily_operations/putaway.html) · [Storage categories](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/daily_operations/storage_category.html)
- [Locations](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/inventory_management/use_locations.html) · [Receipts in 1/2/3 steps](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/daily_operations/receipts_three_steps.html)
- Исходники 19.0: [stock/models/product\_strategy.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/product_strategy.py) (stock.putaway.rule, выбор ячейки) · [stock/models/stock\_location.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_location.py) (\_get\_putaway\_strategy, \_check\_can\_be\_used) · [stock/models/stock\_storage\_category.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_storage_category.py)

Следующий урок: [Стратегии изъятия FIFO/LIFO/FEFO и методы резервирования](/directions/odoo-functional/lessons/inventory-removal-strategies-reservation/).
