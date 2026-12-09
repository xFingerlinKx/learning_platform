---
title: Приёмка и отгрузка в 1, 2 и 3 шага
slug: inventory-receipts-deliveries-steps
direction: odoo-functional
module: inventory
order: 30
level: intermediate
kind: lesson
est_minutes: 15
summary: Приёмка и отгрузка в 1, 2 и 3 шага. Модуль «Склад и логистика (Inventory)», подготовка к Odoo 19 Functional Certification.
outcomes:
- 'Включаем функцию: Multi-Step Routes'
- 'Настройка склада: Warehouse Configuration ‣ Shipments'
- 'Как это работает внутри: pull и push'
prerequisites: []
tags:
- inventory
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: One-step receipt and delivery
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/daily_operations/receipts_delivery_one_step.html
- title: Three-step receipt
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/daily_operations/receipts_three_steps.html
status: published
updated: 2026-12-09
lang: ru
---

## 1. Зачем этот урок

В уроке 5.1 мы видели, что у склада есть местоположения (`WH/Stock`) и типы операций (Receipts, Delivery Orders). По умолчанию путь товара самый короткий:

- приёмка: **Vendors → WH/Stock** одним документом `WH/IN`;
- доставка: **WH/Stock → Customers** одним документом `WH/OUT`.

На реальном складе это часто не так. Машина с товаром разгружается в зоне приёмки, кто-то проверяет качество, потом товар раскладывают по полкам. Заказ клиента сначала собирают с полок, потом упаковывают и только потом отдают перевозчику. Odoo моделирует каждый такой шаг **отдельным документом (transfer)** и **промежуточным местоположением**. Это и есть «приёмка и отгрузка в 1, 2 и 3 шага».

> Главная мысль урока: количество шагов задаётся **на складе** (две радиокнопки: Incoming Shipments и Outgoing Shipments), а не на товаре и не в заказе. Odoo сам создаёт нужные местоположения, типы операций и маршрут. Приёмка и доставка настраиваются **независимо**: можно принимать в 1 шаг, а отгружать в 3.

## 2. Включаем функцию: Multi-Step Routes

*Inventory ‣ Configuration ‣ Settings*, блок **Warehouse** → галочка **Multi-Step Routes** → **Save**.

- Без неё на форме склада **не видно** блока **Shipments**: склад работает в 1 шаг.
- При включении Odoo **сам включает Storage Locations** (без местоположений многошаговость невозможна). Это мы уже видели в уроке 5.1.
- Технически это группа `stock.group_adv_location`: блок Shipments на форме склада показан только ей.

::: warning
Для 1 шага Multi-Step Routes **не нужна**: 1 шаг — это значение по умолчанию. Но чтобы **увидеть** настройку Shipments на складе (и, например, вернуть склад с 3 шагов на 1), функция должна быть включена.
:::

## 3. Настройка склада: Warehouse Configuration ‣ Shipments

*Inventory ‣ Configuration ‣ Warehouses* → склад → вкладка **Warehouse Configuration** → блок **Shipments**. Два поля-радиокнопки.

### Incoming Shipments (поле `reception_steps`)

| Вариант в интерфейсе 19 | Технически | Путь товара |
| --- | --- | --- |
| Receive and Store (1 step) | `one_step` (по умолчанию) | Vendors → WH/Stock |
| Receive then Store (2 steps) | `two_steps` | Vendors → WH/Input → WH/Stock |
| Receive, Quality Control, then Store (3 steps) | `three_steps` | Vendors → WH/Input → WH/Quality Control → WH/Stock |

### Outgoing Shipments (поле `delivery_steps`)

| Вариант в интерфейсе 19 | Технически | Путь товара |
| --- | --- | --- |
| Deliver (1 step) | `ship_only` (по умолчанию) | WH/Stock → Customers |
| Pick then Deliver (2 steps) | `pick_ship` | WH/Stock → WH/Output → Customers |
| Pick, Pack, then Deliver (3 steps) | `pick_pack_ship` | WH/Stock → WH/Packing Zone → WH/Output → Customers |

::: note
**Названия вариантов.** В коде 19.0 (и уже в 18) варианты называются так, как в таблицах выше. Страницы документации 19 местами ещё используют старые названия из 17-й версии: *Receive goods directly (1 step)*, *Receive goods in input and then stock (2 steps)*, *Receive goods in input, then quality and then stock (3 steps)*, *Deliver goods directly (1 step)*, *Send goods in output and then deliver (2 steps)*, *Pack goods, send goods in output and then deliver (3 steps)*. На экзамене узнавай оба варианта по смыслу: число шагов и промежуточные зоны одинаковые.
:::

### Что Odoo создаёт сам при смене шагов

**Местоположения** (внутренние, внутри склада). Создаются вместе со складом, но **архивированы**, пока не нужны, и активируются при выборе шагов:

- `WH/Input` — при приёмке в 2 или 3 шага;
- `WH/Quality Control` — только при приёмке в 3 шага;
- `WH/Output` — при доставке в 2 или 3 шага;
- `WH/Packing Zone` — только при доставке в 3 шага.

Переименовать их можно в *Inventory ‣ Configuration ‣ Locations*.

**Типы операций** (тоже создаются со складом и включаются по шагам), с префиксами нумерации:

| Тип операции | Префикс | Когда активен | Откуда → куда по умолчанию |
| --- | --- | --- | --- |
| Receipts | `WH/IN/` | всегда | Vendors → Stock (1 шаг) или → Input (2–3 шага) |
| Quality Control | `WH/QC/` | приёмка в 3 шага | Input → Quality Control |
| Storage | `WH/STOR/` | приёмка в 2–3 шага | Input (2 шага) или Quality Control (3 шага) → Stock |
| Pick | `WH/PICK/` | доставка в 2–3 шага | Stock → Output (2 шага) или Packing Zone (3 шага) |
| Pack | `WH/PACK/` | доставка в 3 шага | Packing Zone → Output |
| Delivery Orders | `WH/OUT/` | всегда | Stock (1 шаг) или Output (2–3 шага) → Customers |
| Cross Dock | `WH/XD/` | приёмка ≥ 2 шагов и доставка ≥ 2 шагов | Input → Output (тема урока о маршрутах) |

Каждый активный тип появляется карточкой на *Inventory Overview* с кнопкой **# To Process**.

**Маршруты**. Склад получает маршрут приёмки и маршрут доставки (их видно по смарт-кнопке **Routes** на форме склада). При смене шагов Odoo **переписывает правила** этих маршрутов, руками их трогать не нужно. Подробно маршруты и правила разберём в уроке 5.4.

## 4. Как это работает внутри: pull и push

Для разработчика это самая полезная часть: она объясняет, **когда** появляется каждый документ.

```py
# addons/stock/models/stock_warehouse.py, 19.0 (get_rules_dict, сокращено)
'two_steps': [
    Routing(supplier_loc, lot_stock, in_type, 'pull'),
    Routing(wh_input, lot_stock, store_type, 'push')],
'three_steps': [
    Routing(supplier_loc, lot_stock, in_type, 'pull'),
    Routing(wh_input, wh_qc, qc_type, 'push'),
    Routing(wh_qc, lot_stock, store_type, 'push')],
'pick_ship': [
    Routing(lot_stock, customer_loc, pick_type, 'pull'),
    Routing(wh_output, customer_loc, out_type, 'push')],
'pick_pack_ship': [
    Routing(lot_stock, customer_loc, pick_type, 'pull'),
    Routing(wh_pack, wh_output, pack_type, 'push'),
    Routing(wh_output, customer_loc, out_type, 'push')],
```

Что это значит на практике:

1. **Первый документ** цепочки создаётся сразу при подтверждении заказа: `WH/IN` при подтверждении PO, `WH/PICK` при подтверждении SO (при 1 шаге — сразу `WH/OUT`).
2. **Следующие документы** создаются push-правилами **только после Validate** предыдущего: товар «пришёл» в WH/Input → правило толкает его дальше и создаёт `WH/STOR` (или `WH/QC`). Так же после Validate PICK появляется PACK или OUT.
3. Поэтому сразу после подтверждения SO при доставке в 3 шага смарт-кнопка **Delivery** на заказе показывает **1** документ, а после прохождения сборки и упаковки — **3** (PICK, PACK, OUT).

::: note
**Это изменилось в 18 и осталось в 19.** До 17-й версии включительно внутренние шаги приёмки в 2–3 шага шли обычным типом *Internal Transfers* (`WH/INT`) по правилам `pull_push`, а варианты назывались по-старому. Начиная с 18, для них есть отдельные типы **Storage** и **Quality Control**, а следующие шаги создаются push-правилами после Validate. Документация 19 в тексте всё ещё говорит «internal transfer» и карточка «Internal Transfers», но в базе 19 это документ `WH/STOR` на карточке **Storage**. Для 19 по сравнению с 18 в логике шагов изменений нет: это проверено по исходникам обеих версий.
:::

### Где товар «доступен»

Товар в `WH/Input` или `WH/Quality Control` уже на складе: эти местоположения внутренние, поэтому количество входит в On Hand склада. Но **сборка (PICK) резервирует товар только из WH/Stock** (источник типа Pick). Пока `WH/STOR` не проведён, клиентский заказ этот товар не зарезервирует. Документация так и пишет: товар недоступен для дальнейших операций, пока его не переместят в Stock.

### Несколько складов и поле Deliver To на PO

Если у компании несколько складов с разными шагами, на PO важно поле **Deliver To** (тип операции приёмки): выбирай вариант нужного склада с меткой `Receipts`. Именно тип операции определяет, в какое местоположение придёт приёмка: при 2–3 шагах тип Receipts этого склада ведёт в его `Input`.

## 5. Сценарий: «ОфисКомфорт», склад MSK

Компания продаёт кофемашины Barista Pro. Клиенты жаловались на брак, а крупные заказы уходили без нормальной упаковки. Решение: принимать в 3 шага с контролем качества, отгружать в 3 шага.

**Настройка.**

1. *Inventory ‣ Configuration ‣ Settings* → **Multi-Step Routes** → Save (Storage Locations включится сам).
2. *Configuration ‣ Warehouses* → склад **MSK** → Warehouse Configuration:
   - Incoming Shipments = **Receive, Quality Control, then Store (3 steps)**;
   - Outgoing Shipments = **Pick, Pack, then Deliver (3 steps)**.
3. Save. Появились активные местоположения `MSK/Input`, `MSK/Quality Control`, `MSK/Packing Zone`, `MSK/Output` и карточки Quality Control, Storage, Pick, Pack на Overview.

**Приёмка: PO на 10 кофемашин.**

1. Purchase → New → поставщик, 10 × Barista Pro → **Confirm Order**. Смарт-кнопка **Receipt**: `MSK/IN/00012`, Vendors → `MSK/Input`.
2. Товар пришёл → в приёмке Validate. На PO колонка **Received** = 10 (для закупки товар уже получен, это важно для счёта по полученному количеству из урока 4.3).
3. Push-правило создаёт `MSK/QC/00001`: Input → Quality Control. Карточка **Quality Control** → # To Process → Validate.
4. Создаётся `MSK/STOR/00001`: Quality Control → Stock. Карточка **Storage** → Validate. Только теперь машины лежат в `MSK/Stock` и доступны для продаж.

**Отгрузка: SO на 2 кофемашины.**

1. Sales → New → клиент, 2 × Barista Pro → **Confirm**. Создан `MSK/PICK/00005`: Stock → Packing Zone, Odoo резервирует товар.
2. Кладовщик собирает: карточка **Pick** → Validate. Создаётся `MSK/PACK/00003`: Packing Zone → Output.
3. Упаковщик: карточка **Pack** → Validate. Создаётся `MSK/OUT/00020`: Output → Customers.
4. Перевозчик забрал: Validate доставки. На SO колонка **Delivered** = 2, смарт-кнопка Delivery показывает 3 документа.

::: note
Связь с прошлыми уроками: при политике «Invoice what is delivered» (урок 3.4) счёт клиенту можно выставить только после проведения **последнего** шага, `WH/OUT`. Проведённые PICK и PACK ещё не меняют Delivered на заказе.
:::

## 6. Типичные ловушки

- Ищешь блок Shipments на складе и не находишь → не включены **Multi-Step Routes**.
- «Почему товар на складе, а заказ клиента не резервируется?» → товар застрял в `Input` или `Quality Control`, не проведён `STOR`.
- «Почему после подтверждения SO нет документа OUT?» → при 2–3 шагах сначала создаётся только PICK, OUT появится после проведения предыдущих шагов.
- Шаги задаются **на склад целиком**. Разные процессы для разных товаров одного склада — это уже маршруты на товаре или категории (урок 5.4).
- Названия вариантов в доке и в интерфейсе 19 различаются (см. callout в разделе 3).

## 7. Вопросы для самопроверки

1. В новой базе ты открываешь склад WH и не видишь блок **Shipments** на вкладке Warehouse Configuration. Что нужно сделать?
   - A) Установить приложение Purchase
   - B) Включить **Multi-Step Routes** в настройках Inventory
   - C) Включить **Storage Locations**, Multi-Step Routes включится сам
   - D) Создать второй склад
2. Склад переведён на «Receive, Quality Control, then Store (3 steps)». Какие местоположения при этом начинают использоваться?
   - A) WH/Input и WH/Output
   - B) WH/Quality Control и WH/Packing Zone
   - C) WH/Input и WH/Quality Control
   - D) только WH/Quality Control
3. Склад отгружает в 2 шага (Pick then Deliver). Менеджер только что подтвердил SO. Какие складские документы существуют **в этот момент** в Odoo 19?
   - A) WH/PICK и WH/OUT, оба ждут обработки
   - B) Только WH/PICK (Stock → Output); WH/OUT появится после проведения PICK
   - C) Только WH/OUT (Output → Customers)
   - D) WH/PICK, WH/PACK и WH/OUT
4. Сценарий. Склад принимает в 2 шага. Приёмка `WH/IN` на 50 штук проведена утром. Днём продавец подтверждает заказ на 20 штук, остаток у товара на складе 50, но сборка в статусе Waiting и ничего не резервирует. Что наиболее вероятно?
   - A) Нужно включить Expiration Dates
   - B) Не проведён документ `WH/STOR`: товар лежит в WH/Input, а сборка резервирует из WH/Stock
   - C) На SO не указан склад
   - D) Приёмку надо отменить и провести заново в 1 шаг
5. Какой путь проходит товар при «Pick, Pack, then Deliver (3 steps)»?
   - A) Stock → Output → Packing Zone → Customers
   - B) Stock → Packing Zone → Output → Customers
   - C) Stock → Input → Output → Customers
   - D) Stock → Packing Zone → Customers
6. Сценарий (ответ текстом). Склад «ОфисКомфорт Минск» (код MIN) хочет принимать товар в 2 шага (разгрузка в зоне приёмки, потом раскладка по полкам), а отгружать в 3 шага. Опиши: что включить в настройках; что выбрать на складе; какие местоположения и типы операций станут активны (с префиксами документов); и какие документы по очереди появятся для одного PO и одного SO, в какой момент каждый создаётся и откуда куда двигает товар.

## Документация

- [One-step receipt and delivery](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/daily_operations/receipts_delivery_one_step.html) · [Two-step receipt and delivery](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/daily_operations/receipts_delivery_two_steps.html)
- [Three-step receipt](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/daily_operations/receipts_three_steps.html) · [Three-step delivery](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/daily_operations/delivery_three_steps.html)
- Исходники 19.0: [stock/models/stock\_warehouse.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_warehouse.py) (reception\_steps, delivery\_steps, get\_rules\_dict, типы операций) · [purchase\_stock/models/purchase\_order.py](https://github.com/odoo/odoo/blob/19.0/addons/purchase_stock/models/purchase_order.py) (куда идёт приёмка с PO)
