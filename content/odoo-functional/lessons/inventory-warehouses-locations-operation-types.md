---
title: Склады, местоположения, типы операций
slug: inventory-warehouses-locations-operation-types
direction: odoo-functional
module: inventory
order: 10
level: intermediate
kind: lesson
est_minutes: 15
summary: Склады, местоположения, типы операций. Модуль «Склад и логистика (Inventory)», подготовка к Odoo 19 Functional Certification.
outcomes:
- 'Склады: Inventory ‣ Configuration ‣ Warehouses'
- 'Две ключевые настройки: Storage Locations и Multi-Step Routes'
- Местоположения и их типы
- 'Типы операций: Inventory ‣ Configuration ‣ Operations Types'
prerequisites: []
tags:
- inventory
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: 'Inventory management: склады, местоположения и типы местоположений'
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/inventory_management.html
- title: Warehouses
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/inventory_management/warehouses.html
- title: Reservation methods
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/reservation_methods.html
status: published
updated: 2026-12-09
lang: ru
---

## 1. Зачем этот урок

В модулях «Продажи» и «Закупки» склад уже работал за кадром: подтвердил SO — появилась доставка `WH/OUT/00001`, подтвердил PO — появилась приёмка `WH/IN/00001`. Теперь разберём, откуда берутся эти `WH`, `IN` и `OUT` и что вообще происходит, когда товар «перемещается».

Всё приложение Inventory держится на трёх сущностях:

1. **Склад (Warehouse)** — физическое место с адресом: склад, распределительный центр, магазин.
2. **Местоположение (Location)** — конкретное место внутри склада (стеллаж, зона, полка) или виртуальная «точка учёта» вне склада: поставщики, клиенты, потери.
3. **Тип операции (Operation Type)** — шаблон документа перемещения: приёмка, доставка, внутреннее перемещение. Он задаёт нумерацию, местоположения по умолчанию, резервирование и поведение при частичной обработке.

> Главная мысль урока: в Odoo товар никогда не «появляется» и не «исчезает». Любое движение — это перемещение **из одного местоположения в другое**. Приход = Vendors → WH/Stock, отгрузка = WH/Stock → Customers, недостача = WH/Stock → Inventory adjustment. Остаток на складе — это то, что лежит во **внутренних (Internal)** местоположениях.

## 2. Склады: Inventory ‣ Configuration ‣ Warehouses

В каждой базе уже есть один склад: имя = имя компании, короткое имя `WH`, адрес компании. Меню *Inventory ‣ Configuration ‣ Warehouses* видно администратору Inventory всегда, даже без дополнительных настроек.

Поля формы склада:

- **Warehouse** — полное имя (уникально в пределах компании).
- **Short Name** — короткий код, **не больше 5 символов**, тоже уникален в компании. Он попадает в имя корневого местоположения (`WH` → `WH/Stock`) и в префиксы номеров документов (`WH/IN/`, `WH/OUT/`). Документация советует запоминающийся код вроде `WHA`, `WHB`.
- **Address** — адрес склада, по умолчанию адрес компании.
- **Company** — видна только в мультикомпании.
- Вкладка **Warehouse Configuration**: блок **Shipments** (Incoming / Outgoing Shipments — приёмка и отгрузка в 1, 2 или 3 шага) виден только при включённой настройке **Multi-Step Routes**. Блок **Resupply From** появляется, когда складов больше одного. Галочки Buy to Resupply, Manufacture to Resupply и т.п. добавляют модули Purchase и Manufacturing.
- Smart button **Routes** — маршруты склада (подробно в уроках 5.3–5.4).

Что Odoo делает автоматически при создании склада с кодом `XX`:

```text
XX                      ← корневое местоположение склада, тип Virtual (бывший View)
├── XX/Stock            ← Internal, основной остаток, галочка Replenishments
├── XX/Input            ← архивировано, пока приёмка в 1 шаг
├── XX/Quality Control  ← архивировано, пока приёмка не в 3 шага
├── XX/Output           ← архивировано, пока отгрузка в 1 шаг
└── XX/Packing Zone     ← архивировано, пока отгрузка не в 3 шага

Типы операций (8 штук, префикс номера = XX/<код>/ + 5 цифр):
Receipts IN · Quality Control QC · Storage STOR · Internal Transfers INT
Pick PICK · Pack PACK · Delivery Orders OUT · Cross Dock XD
```

Лишние для текущей схемы местоположения и типы операций не удаляются, а **архивируются**. Когда позже включишь приёмку в 2 шага, Odoo просто разархивирует Input и Storage. Receipts и Delivery Orders сразу указаны друг у друга как **Returns Type** (тип для возвратов).

::: warning
**Правила, которые любят на экзамене:**

• Short Name — максимум 5 символов, уникален в компании.

• Если изменить Short Name, Odoo переименует корневое местоположение и префиксы нумерации. Новые документы пойдут как `NEW/IN/…`, а уже созданные документы старые номера сохранят.

• Создание **второго** склада автоматически включает настройку **Storage Locations** (форма склада предупреждает об этом). Выключить Storage Locations, пока в компании больше одного склада, нельзя.

• Ненужный склад или местоположение принято архивировать, а не удалять: на них ссылаются движения. Сменить компанию склада или местоположения после создания нельзя, Odoo предложит архивировать запись и создать новую.
:::

## 3. Две ключевые настройки: Storage Locations и Multi-Step Routes

*Inventory ‣ Configuration ‣ Settings* → блок **Warehouse**:

- **Storage Locations** — «хранить товары в конкретных местах склада (стеллажи, ячейки) и вести по ним остатки». После включения появляются меню *Configuration ‣ Locations*, блок **Locations** (Source / Destination Location) на форме типа операции, колонки местоположений в документах, и **активируется тип Internal Transfers**. Без этой настройки внутренние перемещения не видны.
- **Multi-Step Routes** — свои маршруты и приёмка/отгрузка в несколько шагов. Появляются меню *Configuration ‣ Routes* и блок Shipments на складе. **Включение Multi-Step Routes автоматически включает Storage Locations**: шаги — это перемещения между местоположениями, без местоположений они не имеют смысла.

Одношаговые приёмка и отгрузка — это поведение по умолчанию, для них Multi-Step Routes не нужен. Настройка нужна только для того, чтобы увидеть и поменять поля Incoming/Outgoing Shipments.

## 4. Местоположения и их типы

*Inventory ‣ Configuration ‣ Locations* (только при Storage Locations). По умолчанию список отфильтрован **Internal**, поэтому виртуальные местоположения сначала не видны: сними фильтр.

Форма местоположения: **Location Name**, **Parent Location**, блок **Additional Information** (Location Type, Storage Category, Company, Replenishments, Barcode), блок **Cyclic Counting** (Inventory Frequency в днях, 0 = без плановых подсчётов), блок **Logistics** (Removal Strategy). Smart buttons: **Putaway Rules** и **Products**.

Полное имя строится по иерархии: `WH/Stock/Zone A/Refrigerator 1`, где `Refrigerator 1` — имя, а `Zone A` — родитель. Имя **Virtual**-родителя тоже входит в путь, поэтому получается `WH/Stock`.

Семь типов местоположений (поле **Location Type**, в интерфейсе 19 названия укорочены):

- **Vendor** — откуда приходит купленный товар. Это не остаток, в документах — «Vendors».
- **Virtual** (в 18 — **View**) — только для структуры иерархии, например корень склада `WH`. **Не может содержать товар**: Odoo не даст положить товар в такое местоположение и не даст сменить тип на Virtual, если там есть остатки.
- **Internal** — физические места внутри склада. **Только здесь (и в Transit) считается остаток**, и только товар во Internal входит в оценку запасов.
- **Customer** — куда уходит проданный товар, в документах — «Customers».
- **Inventory Loss** — противоположная сторона корректировок: `Inventory adjustment` (инвентаризация) и `Scrap` (списание брака).
- **Production** — здесь потребляются компоненты и «рождается» готовая продукция (MRP).
- **Transit** — товар в пути между складами или компаниями: `Inter-warehouse transit`, `Inter-company transit` (по умолчанию архивированы).

```text
Пример из документации (Inventory Loss):
в WH/Stock по данным 8 шт., при пересчёте нашли 4.
Odoo создаёт движение 4 шт.: WH/Stock → Inventory adjustment.
```

Остаток **склада** = всё, что лежит во Internal-местоположениях под его корнем `WH`, а не только в `WH/Stock`. Внутреннее местоположение `WH/Шоурум` тоже входит в остаток склада WH.

::: note
**Что видно в исходниках 19.0** (разработчику; на экзамене достаточно смысла):

• `stock.location.usage`: supplier / view / internal / customer / inventory / production / transit. Ключи прежние, поменялись только подписи: «Vendor Location» → «Vendor», «View» → «Virtual», «Internal Location» → «Internal» и т.д.;

• в 19 удалено поле `scrap_location` («Is a Scrap Location?»). Местоположение списания — любое местоположение типа Inventory Loss (домен `usage = 'inventory'` у `stock.scrap`);

• в 19 больше не создаются родители «Physical Locations», «Partners», «Virtual Locations»: Vendors, Customers, Inventory adjustment, Scrap, Production и Inter-warehouse transit создаются без родителя. Страница документации Inventory management их ещё упоминает, она отстаёт от кода;

• `stock.quant` ограничен `check_location_id`: quant в местоположении типа view вызывает ValidationError. Документация пишет «не должны содержать, но переместить можно» — ориентируйся на код;

• `complete_name` не добавляет префикс родителя, если сама запись имеет тип view.
:::

## 5. Типы операций: Inventory ‣ Configuration ‣ Operations Types

Каждый перевод (`stock.picking`) относится к одному типу операции. Карточки типов операций — это и есть главный экран приложения **Inventory Overview** (кнопка To Process / To Receive / To Deliver и счётчики Waiting, Late). Галочка-«звёздочка» **Show Operation in Overview** решает, показывать ли карточку.

Вкладка **General**:

- **Type of Operation** — **Receipt** / **Delivery** / **Internal Transfer** (Manufacturing и др. добавляют свои модули). От него зависят местоположения по умолчанию: Receipt — из Vendors в Stock, Delivery — из Stock в Customers, Internal — из Stock в Stock.
- **Sequence Prefix** — код в номере. Если у типа есть склад, Odoo создаёт последовательность `КОД_СКЛАДА/ПРЕФИКС/` с 5 цифрами: `WH/IN/00001`. Без склада префикс используется как есть: `SHR00001`. При смене Sequence Prefix меняется префикс будущих номеров.
- **Warehouse** — склад типа (поле видно, когда складов несколько).
- **Reservation Method** — когда резервировать товар под перевод: **At Confirmation** (по умолчанию), **Manually**, **Before scheduled date** (+ поля «days before / days before when starred»). Для типа **Receipt поле скрыто**: на приёмке резервировать нечего. Подробно — в уроке 5.7.
- **Returns Type** — каким типом оформлять возврат по документам этого типа.
- **Create Backorder** — что делать с непоставленным остатком при Validate: **Ask** (по умолчанию), **Always**, **Never** (остаток отменяется).
- **Shipping Policy** (`move_type`, на форме только у Internal) — отправлять по мере готовности или когда готово всё.
- Блок **Lots/Serial Numbers** (при включённых лотах): **Create New** / **Use Existing ones**. У Receipts по умолчанию только создание, у Delivery — только выбор существующих (урок 5.2).
- Блок **Packages** (при Packages): **Set Package Type**.
- Блок **Locations** (при Storage Locations): **Source Location** и **Destination Location** по умолчанию.

Вкладка **Hardware**: автопечать при Validate (Delivery Slip, Return Slip, Product Labels, Lot/SN Labels, Reception Report, Package Content), печать при Put in Pack. С приложением Barcode появляется вкладка **Barcode App**.

::: note
**Местоположения по умолчанию — именно «по умолчанию».** Они подставляются, когда перевод создают вручную. Перевод, созданный из SO/PO, берёт местоположения из маршрутов и правил (урок 5.4), а в самом документе их можно поменять до проведения.
:::

## 6. Сценарий «ОфисКомфорт»: второй склад и шоурум

«ОфисКомфорт» до сих пор работал с одним складом `WH` в Минске и открывает склад в Бресте, а в Минске — шоурум, куда со склада возят образцы мебели.

**Шаг 1. Переименовать основной склад.** *Configuration ‣ Warehouses* → склад компании: Warehouse = «Склад Минск», Short Name = `MSK`. Корневое местоположение становится `MSK`, остаток — `MSK/Stock`. Новые приёмки нумеруются `MSK/IN/…`, а старые документы остаются `WH/IN/00012` и т.п.

**Шаг 2. Создать второй склад.** New → «Склад Брест», Short Name `BRS`, Address — брестский адрес. При сохранении Odoo создаёт `BRS`, `BRS/Stock`, 8 типов операций со своим цветом карточек и **сам включает Storage Locations**. В Overview появляются карточки «Склад Брест: Receipts», «Склад Брест: Delivery Orders» и т.д., а у Минска — Internal Transfers.

**Шаг 3. Местоположения.** *Configuration ‣ Locations* → New:

```text
MSK/Stock/Стеллаж A   Internal, Parent = MSK/Stock
MSK/Stock/Стеллаж B   Internal, Parent = MSK/Stock
MSK/Шоурум            Internal, Parent = MSK   (вне Stock, но внутри склада)
```

Образцы в шоуруме по-прежнему считаются остатком склада MSK (Internal под корнем `MSK`), но в остатке `MSK/Stock` их уже нет.

**Шаг 4. Свой тип операции.** *Configuration ‣ Operations Types* → New: Operation Type = «Выдача в шоурум», Type of Operation = Internal Transfer, Sequence Prefix = `SHR`, Warehouse = Склад Минск, Reservation Method = **Manually** (кладовщик сам решает, какие экземпляры отдать на витрину), Source Location = `MSK/Stock`, Destination Location = `MSK/Шоурум`.

**Шаг 5. Работа.** На карточке «Выдача в шоурум» нажать New → местоположения уже подставлены → добавить кресло Ergo Chair, 2 шт. → **Mark as Todo** → **Check Availability** (при Manually резерв делают руками) → Validate. Номер документа — `MSK/SHR/00001`. В Moves History видно движение 2 шт. `MSK/Stock` → `MSK/Шоурум`.

**Шаг 6. Доставки.** В типе «Склад Минск: Delivery Orders» ставим Reservation Method = **Before scheduled date**: 2 days before / 5 days before when starred. Тогда склад не «замораживает» товар под заказы, которые уезжают только через месяц.

## 7. Что изменилось в Odoo 19

- **Подписи типов местоположений**: Vendor, Virtual (было View), Internal, Customer, Inventory Loss, Production, Transit. Технические ключи те же. В вопросах экзамена жди формулировки 19-й версии, например «Virtual».
- **Нет флага «Is a Scrap Location?»**: списание идёт в местоположение типа Inventory Loss (по умолчанию — `Scrap`).
- **Нет служебных родителей** Physical Locations / Partners / Virtual Locations у системных местоположений. Сверял `res_company.py` и `stock_data.xml` в ветках 18.0 и 19.0.
- В блоке **Packages** типа операции вместо «Move Entire Packages» теперь **Set Package Type**, а Move Entire Packages переехал на вкладку Barcode App.
- Набор типов операций склада, префиксы и настройки Storage Locations / Multi-Step Routes по сути те же, что в 18.

## 8. Вопросы для самопроверки

1. Что верно о поле **Short Name** склада?  
   A) До 10 символов, используется только в отчётах  
   B) До 5 символов, уникально в компании, входит в имя корневого местоположения и в префиксы номеров документов  
   C) Необязательное поле; если пустое, номера документов идут без префикса склада  
   D) До 5 символов, но может повторяться у разных складов одной компании
2. В `WH/Stock` по данным Odoo 8 стульев, при пересчёте нашли 4. Куда Odoo переместит 4 стула при применении инвентаризации?  
   A) В местоположение типа Customer  
   B) В `WH/Output`  
   C) В `Inventory adjustment` (тип Inventory Loss)  
   D) Никуда: Odoo просто перезапишет число в карточке товара без движения
3. Какой тип местоположения **не может** содержать товар и служит только для построения иерархии?  
   A) Transit  
   B) Virtual  
   C) Inventory Loss  
   D) Vendor
4. В компании один склад и выключен Storage Locations. Администратор создаёт второй склад. Что произойдёт?  
   A) Odoo запретит сохранение, пока не включишь Storage Locations вручную  
   B) Склад создастся, но без местоположений и типов операций  
   C) Odoo предупредит и автоматически включит Storage Locations, у второго склада появятся свой корень, Stock и свои типы операций  
   D) Включится Multi-Step Routes, а Storage Locations останется выключенным
5. Ты создаёшь тип операции с Type of Operation = Internal Transfer, Sequence Prefix = `SHR`, Warehouse = склад с Short Name `MSK`. Какой номер получит первый перевод этого типа, и почему на форме типа «Receipts» нет поля Reservation Method?  
   A) `SHR00001`; Reservation Method у приёмок спрятан в настройках  
   B) `MSK/SHR/00001`; для Receipt резервировать нечего, поэтому поле скрыто  
   C) `MSK/INT/00001`; у приёмок резервирование всегда At Confirmation  
   D) `SHR/MSK/0001`; поле видно только в режиме разработчика
6. Сценарий: у «ОфисКомфорта» склад `BRS`. Нужно отдельно учитывать товар на стеллаже «Холодный угол» и на витрине магазина при складе, а витринные образцы выдавать отдельным документом с собственной нумерацией и только вручную, без автоматического резерва. Опиши по шагам: какие настройки включить, какие местоположения создать (тип, родитель), какой тип операции настроить (ключевые поля) и войдут ли витринные образцы в остаток склада `BRS` и в остаток `BRS/Stock`.

## Документация

- [Inventory management: склады, местоположения и типы местоположений](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/inventory_management.html) — местами описывает иерархию 18-й версии (Physical Locations, Partners)
- [Warehouses](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/inventory_management/warehouses.html) · [Locations](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/inventory_management/use_locations.html) · [Operation types](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/inventory_management/operation_type.html)
- [Reservation methods](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/reservation_methods.html) · [One-step receipt and delivery (про Multi-Step Routes)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/daily_operations/receipts_delivery_one_step.html)
- Исходники 19.0: [stock/models/stock\_warehouse.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_warehouse.py) · [stock/models/stock\_location.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_location.py) · [stock/models/stock\_picking.py (stock.picking.type)](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_picking.py) · [stock/models/res\_company.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/res_company.py) · [stock/models/res\_config\_settings.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/res_config_settings.py) · [stock/views/stock\_picking\_type\_views.xml](https://github.com/odoo/odoo/blob/19.0/addons/stock/views/stock_picking_type_views.xml)
