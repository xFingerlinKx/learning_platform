---
title: Batch, wave и cluster picking; упаковки и пакеты в пакетах
slug: inventory-batch-wave-cluster-picking
direction: odoo-functional
module: inventory
order: 80
level: intermediate
kind: lesson
est_minutes: 15
summary: Пакетная, волновая и кластерная комплектация, упаковки и вложенные пакеты. Модуль «Склад и логистика (Inventory)», подготовка к Odoo 19 Functional Certification.
outcomes:
- 'Batch picking: группа целых трансферов'
- 'Wave picking: группа строк'
- 'Cluster picking: batch + пакет на каждый заказ'
- 'Пакет, тип пакета, фасовка: не путать'
prerequisites: []
tags:
- inventory
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Batch picking
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/picking_methods/batch.html
- title: Wave transfers
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/picking_methods/wave.html
- title: Cluster picking
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/picking_methods/cluster.html
- title: Packages
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/configure/package.html
- title: Pack-in-pack
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/configure/pack_in_pack.html
- title: Packaging
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/configure/packaging.html
- title: Multi-package shipments
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/setup_configuration/multipack.html
- title: stock_picking_batch/models/stock_picking.py
  url: https://github.com/odoo/odoo/blob/19.0/addons/stock_picking_batch/models/stock_picking.py
status: published
updated: 2026-12-20
lang: ru
---

::: tip
Методы сборки и упаковки часто встречаются в вопросах-сценариях.
:::

## 1. Зачем этот урок

В уроках 5.3–5.7 мы разобрали путь одного заказа: приёмка, маршруты, размещение, что и когда резервировать. На реальном складе заказов десятки. Если кладовщик идёт по складу отдельно за каждым заказом, он проходит одни и те же стеллажи по много раз. Сегодня две темы:

- **Методы сборки** (picking methods): **batch**, **wave** и **cluster**. Это способы собрать несколько заказов за один проход.
- **Упаковки**: пакет (package), тип пакета (package type), фасовка (packaging) и **пакеты в пакетах** (pack-in-pack). В Odoo 19 эта часть сильно переписана.

> Главная мысль урока: **batch** группирует **целые трансферы**, **wave** группирует **строки** из разных трансферов (и делит трансферы), **cluster** — это batch, в котором товар сразу раскладывают по отдельному пакету на каждый заказ.

## 2. Настройки: что включить и что они меняют

Всё в *Inventory ‣ Configuration ‣ Settings*:

| Настройка | Блок | Что даёт |
| --- | --- | --- |
| **Batch, Wave & Cluster Transfers** | Operations | ставит модуль `stock_picking_batch`: меню Batch Transfers и Wave Transfers, пункты Prepare Batch / Prepare Wave на карточках Overview, действия Add to batch / Add to wave, блок **Batch & Wave Transfers** на типе операции |
| **Packages** | Operations | пакеты: кнопка **Put in Pack**, поле Destination Package, меню *Products ‣ Packages* и *Configuration ‣ Delivery ‣ Package Types*, блок Packages (Set Package Type) на типе операции |
| **Storage Locations** и **Multi-Step Routes** | Warehouse | ячейки и шаг Pick. Документация требует их для всех трёх методов сборки |
| **Units of Measure & Packagings** | Products | фасовки (в Odoo 19 это единицы измерения, см. раздел 7) и поле Reserve Packagings на категории |

::: note
Код 19.0: `res.config.settings.module_stock_picking_batch` («Batch, Wave & Cluster Transfers») ставит модуль, `group_stock_tracking_lot` («Packages») включает группу `stock.group_tracking_lot`. Если стоит модуль доставки `stock_delivery`, вместе с batch автоматически ставится `delivery_stock_picking_batch`: он добавляет группировку по перевозчику и лимит веса.
:::

Меню после включения: *Inventory ‣ Operations* → раздел **Jobs** → **Batch Transfers** и **Wave Transfers**. В документации пишут просто «Operations ‣ Batch Transfers», раздел Jobs не упоминают.

## 3. Batch picking: группа целых трансферов

**Batch transfer** — это группа из нескольких трансферов **одного типа операции**. Один сборщик берёт товар сразу для всех. Потом на выходной локации товар раскладывают по заказам. Подходит, когда товаров немного и их заказывают часто.

Три способа создать batch вручную:

1. *Inventory* (Overview) → карточка типа операции → ⋮ → **Prepare Batch**. На форме: **Responsible** (пусто = любой сотрудник), **Operation Type**, **Scheduled Date**. Во вкладке Transfers через **Add a line** выбрать трансферы (список фильтруется по типу операции), затем **Confirm**.
2. Список трансферов → отметить галками → ⚙ **Actions** → **Add to batch**. В окне: Responsible, **Add to** = существующий или новый batch, **Description**, галка **Draft** (создать черновик, подтвердить позже).
3. Автоматически по правилам типа операции (ниже).

Статусы batch: **Draft** → **In progress** (после Confirm) → **Done** / **Cancelled**. Done и Cancelled ставятся сами, когда все трансферы внутри проведены или отменены.

**Обработка:** *Operations ‣ Batch Transfers* → batch. Вкладка **Detailed Operations** показывает только то, что зарезервировано. Вкладка **Operations** показывает все товары: Demand / Quantity. Если подсвечена кнопка **Check Availability**, а не Validate, значит часть товара не в наличии. **Validate** проводит все трансферы batch сразу.

**Backorder:** если собрано меньше, чем нужно, появится окно Create Backorder?. Документация: трансферы, которые не провели, **убираются из batch**. Backorder-трансферы потом снова проходят автогруппировку, если она включена.

### Автоматические batch

*Inventory ‣ Configuration ‣ Operation Types* → тип (Delivery Orders, Pick, Receipts…) → блок **Batch & Wave Transfers** → галка **Automatic Batches**. Затем отметить хотя бы один критерий **Batch Grouping**:

- **Contact** — один партнёр;
- **Destination Country** — одна страна партнёра;
- **Source Location** / **Destination Location** — видны, если на типе задана исходная / конечная локация по умолчанию и включены Storage Locations;
- **Carrier** — один перевозчик (только с модулем доставки).

Несколько критериев работают как «И»: в batch попадут трансферы, у которых совпадает **всё** отмеченное. Документация: «even if more than one grouping option is selected, only one batch is created». Ограничения: **Maximum lines**, **Maximum transfers**, **Maximum weight** (с модулем доставки), 0 = без лимита. Галка **Auto-confirm** (включена по умолчанию) сразу переводит новый batch в In progress.

::: note
**Важное правило (проверено в коде 19.0):** в автоматический batch попадает только трансфер в статусе **Ready** (зарезервирован). Трансфер в Waiting ждёт: Odoo добавит его в batch, когда он станет Ready. Если включить Automatic Batches без критерия, Odoo покажет ошибку: «at least one 'Group by' option must be selected».
:::

::: note
Код 19.0, `stock_picking_batch/models/stock_picking.py`: `_find_auto_batch()` вызывается при подтверждении, после резервирования и для backorder. Сначала ищется подходящий batch (тот же тип, Draft или In progress, `is_wave = False`, совпадают критерии, не превышены лимиты). Если такого нет, ищется второй Ready-трансфер с теми же критериями, и создаётся новый batch. Если и его нет, создаётся batch из одного трансфера. Описание автоматического batch = значения критериев (например, имя партнёра). Ещё деталь: когда склад создаётся при уже установленном batch-модуле, у его Receipts и Delivery Orders сразу включаются Automatic Batches с группировкой по Contact (`stock_warehouse._get_picking_type_create_values`).
:::

## 4. Wave picking: группа строк

**Wave** в Odoo — это тот же `stock.picking.batch` с флагом `is_wave`. Отличие: в волну берут не целые трансферы, а **отдельные строки** (move lines). Если из трансфера взята только часть строк, Odoo **делит трансфер**: выбранные строки переходят в новый трансфер внутри волны, остальные остаются в исходном.

Пример из документации: SO 1 — яблоко + апельсин, SO 2 — яблоко + банан, SO 3 — яблоко, апельсин и 2 банана. Волна «полка A, B, C»: 3 яблока, 2 апельсина, 3 банана в одну тележку. Потом на столе сортировки товар раскладывают по заказам.

Как создать:

1. Overview → карточка типа → ⋮ → **Prepare Wave**. Откроется список строк, сгруппированный по исходной локации. Отметить строки → **Add to Wave** → в окне «Add to»: существующая или новая волна, Responsible.
2. Из списка трансферов или списка строк: ⚙ Actions → **Add to wave**.
3. Добавить товар в существующую волну: *Operations ‣ Wave Transfers* → волна → Detailed Operations → Add a line.

**Правило:** в одной волне только строки трансферов **одного типа операции**.

**Автоматические волны** настраиваются в том же блоке на типе операции (Automatic Batches → **Wave Grouping**):

- **Product** — разделить трансферы по товару и собрать одинаковые товары в одну волну;
- **Product Category** — то же по категории. Нужно перечислить категории (Wave Product Categories), строки других категорий в волну не попадут;
- **Location** — по выбранным локациям (Wave Locations): строка попадает в волну ближайшей из перечисленных родительских локаций.

На форме волны есть поля Dock Location, Vehicle и Vehicle Category. Это dispatch management, тема отдельного урока.

::: warning
Документация 19 в разделе Automatic waves называет только Product и Product Category. В коде 19.0 есть третий критерий **Location** (`wave_group_by_location` + `wave_location_ids`), он виден при включённых Storage Locations. Автоволна срабатывает при резервировании (`stock.move._action_assign` → `move_line._auto_wave()`) и берёт только строки Ready-трансферов.
:::

## 5. Cluster picking: batch + пакет на каждый заказ

Cluster picking — это batch, где сортировка идёт **во время** сборки. На тележке стоят пустые ящики, по одному на заказ. У полки A сборщик кладёт яблоко в ящик каждого заказа, у полки B — апельсины в ящики SO 1 и SO 3, и так далее. На выходе ящики уже разложены по заказам, отдельный шаг сортировки не нужен.

Минусы (по документации): срочный заказ нельзя вставить без очереди, а batch нужно заранее собрать вручную.

Настройка и процесс:

1. Settings: **Packages** + **Batch, Wave & Cluster Transfers** (и Storage Locations + Multi-Step Routes).
2. *Inventory ‣ Products ‣ Packages* → New: ящики тележки, например `CLUSTER-PACK-1…3`. Это **многоразовые** ящики (Package Use = Reusable Box, раздел 6).
3. Отметить первые трансферы потока (Pick при 2–3 шагах, Delivery при 1 шаге) → Actions → **Add to batch**.
4. В batch → Detailed Operations (строки сгруппированы по локациям) → у каждой строки указать **Destination Package** — ящик этого заказа.

::: warning
**Документация против кода 19.0.** Страница Cluster picking пишет «Set the Package Use field to Reusable Box» на форме **пакета**. В Odoo 19 поле `package_use` перенесли с пакета на **тип пакета** (`stock.package.type`), так и пишет страница Packages. Отсюда вывод: создай тип «Ящик тележки» с Reusable Box и назначь его ящикам. В Community-коде 19.0 поле есть в модели, но ни одна форма Community его не показывает. Документация говорит, что оно видно при Batch + Packages; скорее всего, его выводит Enterprise (Barcode). Проверь на своей базе.
:::

## 6. Пакет, тип пакета, фасовка: не путать

|  | Package (пакет) | Package Type (тип пакета) | Packaging (фасовка) |
| --- | --- | --- | --- |
| Что это | конкретная физическая коробка / паллета с номером | шаблон: размеры, вес тары, макс. вес | «упаковка по N шт» конкретного товара |
| Пример | `PACK0000007`, `PAL0000001` | «Паллета EUR», «Короб S» | «Ручка: коробка 12 шт» |
| Где | *Products ‣ Packages* | *Configuration ‣ Delivery ‣ Package Types* | *Configuration ‣ Units & Packagings* или на товаре |
| Настройка | Packages | Packages | Units of Measure & Packagings |
| Зачем | хранить / двигать / отгружать товар вместе | вес для стоимости доставки, ёмкость, префикс номеров, маршруты | продавать / закупать / резервировать кратно |

**Форма пакета** (Odoo 19): Package Reference, Package Type, Location, **Container** (родительский пакет), Shipping Weight, Pack Date. Ниже — **Content**: всё содержимое, включая вложенные пакеты.

**Форма типа пакета**: вкладка Configuration — Barcode, **Sequence Prefix** (префикс `PAL` → первый пакет `PAL0000001`), Routes, Company, Carrier / Carrier Code (с модулем доставки). Вкладка Dimensions — Size (Д × Ш × В, мм), **Weight** (вес пустой тары), **Max Weight**. Вкладка Capacity — сколько таких пакетов вмещает Storage Category (нужен Multi-Step Routes). Вес пакета = вес тары + вес товаров (поле Weight на вкладке Inventory товара).

**Package Use:** **Disposable Box** (по умолчанию) — одноразовая тара, уходит клиенту вместе с товаром. **Reusable Box (totes)** — многоразовый ящик или тележка: товар из него вынимают, ящик остаётся на складе.

::: note
Чем Reusable отличается в коде 19.0: когда трансфер забирает **всё** содержимое одноразового пакета, Odoo двигает пакет целиком (`result_package_id` = тот же пакет, `is_entire_pack = True`). Для многоразового этого не делается: товар выходит из ящика, сам ящик никуда не едет (`stock.picking._check_entire_pack`, `stock.package._apply_package_dest_for_entire_packs`).
:::

### Как положить товар в пакет

- На трансфере → строка товара → **Details** → в Detailed Operations указать **Destination Package** и количество. Чтобы разложить по нескольким пакетам, добавить строки через Add a line.
- Кнопка **Put in Pack** на трансфере (и на batch) кладёт в **новый** пакет все строки, где Quantity > 0. Если в трансфере отмечены собранные (picked) строки, берутся только они.
- На типе операции (блок Packages) галка **Set Package Type**: тогда Put in Pack открывает окно, где можно выбрать Package Type и существующий Package (пусто = новый).
- Если на строке заказа выбрана фасовка с типом пакета, Put in Pack без окна возьмёт этот тип.
- На вкладке Hardware типа операции: **Print on "Put in Pack"** → Package Label (печать этикетки сразу).

## 7. Пакеты в пакетах (pack-in-pack) — главное новшество Odoo 19

Задача: четыре коробки по 20 банок нужно поставить на одну паллету и двигать паллету одним сканом, но так, чтобы было видно, что внутри.

1. Settings → **Packages**.
2. Тип операции → блок Packages → **Set Package Type** (документация требует для pack-in-pack).
3. Тип пакета «Pallet» с префиксом `PAL`.
4. На приёмке каждую строку через Details положить в свою коробку → 4 пакета.
5. Нажать **Put in Pack** ещё раз, выбрать Package Type = Pallet. У всех строк в колонке Packages появится `PAL0000001`: коробки стали **дочерними** пакетами паллеты.
6. **Validate**.

Что дальше видно в интерфейсе:

- Смарт-кнопка **Packages** на трансфере: по умолчанию фильтр **Main Packages** (только внешние пакеты). Сними фильтр, чтобы увидеть все. Кнопка **Remove** вынимает пакет из родителя.
- *Products ‣ Packages* → паллета → Content показывает товары и коробки, где они лежат. Имя вложенного пакета показывается цепочкой: `PAL0000001 > PACK0000003`.

```javascript
PAL0000001  (Pallet, Container пусто)
├── PACK0000001  20 × Apple Juice Can
├── PACK0000002  20 × Orange Juice Can
├── PACK0000003  20 × Sparkling Water Can
└── PACK0000004  20 × Soda Can
```

::: note
Код 19.0: модель `stock.quant.package` заменена на `stock.package` с иерархией (`_parent_name = 'parent_package_id'`, `_parent_store`, поле `complete_name` вида «A > B»). Планируемый контейнер хранится в `package_dest_id`, а реальным родителем пакет становится при проведении. Новая модель `stock.package.history` хранит, из какого и в какой контейнер пакет ушёл в каждом трансфере. Модели `stock.package_level` в 19.0 больше нет. Put in Pack на строках, которые уже лежат в пакетах, кладёт их **внешние** пакеты в новый контейнер (`stock.move.line.action_put_in_pack` → `stock.package.action_put_in_pack`).
:::

::: warning
Документация пишет, что Set Package Type **нужно** включить для pack-in-pack. В коде 19.0 вложение работает и без галки. Галка только показывает окно выбора типа и пакета. Без неё внешний пакет создаётся без типа, а это плохо для веса и префикса. На экзамене отвечай по документации: для pack-in-pack нужны Packages + Set Package Type.
:::

### Фасовки (packagings) в Odoo 19

В 19 отдельной модели `product.packaging` больше нет. Фасовка — это **единица измерения** с количеством относительно базовой (Unit Name, Quantity, Reference Unit, Package Type, Barcodes). Включается настройкой **Units of Measure & Packagings**. Задаётся на товаре (вкладка Sales → Packagings; закупочная — вкладка Purchase, поле Unit у поставщика) или в *Configuration ‣ Units & Packagings*.

На категории товара (блок Logistics) поле **Reserve Packagings**: **Reserve Only Full Packagings** или **Reserve Partial Packagings** (по умолчанию). Пример из документации: фасовка 12 шт, заказ 2 фасовки, в наличии 22 → «только полные» резервирует 12, «частичные» — 22.

::: warning
Страница Packaging пишет, что для поля Reserve Packagings нужна галка «Product Packagings». В 19.0 такой настройки нет. Поле видно с группой `uom.group_uom`, то есть при включённой **Units of Measure & Packagings**.
:::

## 8. Сценарий: склад MSK «ОфисКомфорт»

Склад MSK работает с доставкой в 3 шага: `MSK/PICK` → `MSK/PACK` → `MSK/OUT`. Включены Storage Locations, Multi-Step Routes, Packages, Batch, Wave & Cluster Transfers. Сегодня 14.12.2026, утро.

**А. Мелкие заказы — cluster.** Три заказа интернет-клиентов: S00101 (ручки + блокноты), S00102 (ручки + степлер), S00103 (ручки, блокноты, степлер). Тип пакета «Ящик тележки» (Reusable Box, префикс `TOTE`), ящики `TOTE0000001…3`.

1. Overview → Pick → отметить MSK/PICK/00101–00103 → Actions → Add to batch → новый, Responsible = Ирина, Description «Тележка 1».
2. Ирина в batch идёт по Detailed Operations (сгруппированы по ячейкам A-01, A-02, B-01). Каждой строке ставит Destination Package — ящик своего заказа. Validate.
3. На шаге PACK товар вынимают из ящиков (они многоразовые, пакетом целиком не уходят) и кладут в одноразовые коробки «Короб S» через Put in Pack. Ящики возвращаются на тележку.

**Б. Бумага A4 — wave.** Бумага есть в 12 заказах, но стоит отдельно в зоне C. Кладовщик открывает Pick → ⋮ → Prepare Wave, фильтрует строки по товару «Бумага A4», отмечает все → Add to Wave. Odoo **делит** PICK-трансферы: строки бумаги уходят в новые трансферы внутри волны, остальные товары остаются в исходных. Чтобы это шло само: Pick → Automatic Batches → Wave Grouping → **Product Category** = «Бумага».

**В. Отгрузка по перевозчикам — auto batch.** На Delivery Orders MSK: Automatic Batches, Batch Grouping = **Carrier**, Maximum transfers = 20, Auto-confirm. Каждая Ready-доставка сама попадает в batch своего перевозчика. Водитель СДЭК получает один batch, а 21-я доставка начнёт новый.

**Г. Крупный клиент — пакет в пакете.** Заказ «ТехноПарк»: 40 коробок бумаги. На PACK упаковщик раскладывает по 10 коробов «Короб L» (Details → Destination Package), затем нажимает Put in Pack с типом «Паллета EUR» (префикс `PAL`, Max Weight 800 кг) → `PAL0000001` содержит 4 короба. На OUT паллета уходит одной строкой, а в Content видны все короба и бумага.

## 9. Что изменилось в Odoo 19

- Пакеты могут лежать в пакетах (pack-in-pack). `stock.quant.package` заменён на иерархическую `stock.package` с полем Container. Добавлены история пакетов (`stock.package.history`), фильтр Main Packages и кнопка Remove. Модель `stock.package_level` удалена.
- **Package Use** (Disposable / Reusable) перенесено с пакета на **тип пакета**.
- Фасовки стали единицами измерения: настройка **Units of Measure & Packagings**, меню *Units & Packagings*. Отдельной модели `product.packaging` и настройки «Product Packagings» больше нет.
- Настройка называется **Batch, Wave & Cluster Transfers**, cluster picking описан отдельной страницей документации. Меню Batch/Wave Transfers лежат в разделе **Jobs** меню Operations.
- Критерии авто-batch / авто-волн и лимиты (lines, transfers, weight, Auto-confirm) в коде те же, что в 18.0. Я сверил `stock_picking_batch` 18.0 и 19.0: по полям изменений нет.

## 10. Вопросы для самопроверки

1. Компания хочет cluster picking: сборщик везёт тележку с ящиками и сразу раскладывает товар по заказам. Какие настройки Inventory нужно включить по документации Odoo 19?
   - A) Только Batch, Wave & Cluster Transfers
   - B) Packages и Batch, Wave & Cluster Transfers, а также Storage Locations и Multi-Step Routes
   - C) Packages и Units of Measure & Packagings
   - D) Batch, Wave & Cluster Transfers и Barcode, без Packages
2. Чем wave transfer отличается от batch transfer в Odoo?
   - A) Wave объединяет трансферы разных типов операций, batch — только одного
   - B) Wave всегда создаётся автоматически, batch — только вручную
   - C) Wave состоит из отдельных строк (move lines) и при необходимости делит исходные трансферы, batch состоит из целых трансферов
   - D) Разницы нет, это два названия одного меню
3. У типа Delivery Orders: Automatic Batches, Batch Grouping = Contact, Maximum transfers = 3. Для клиента «Альфа» подтверждено 5 доставок. 4 из них Ready, одна в статусе Waiting (нет товара). Других batch нет. Что получится?
   - A) Один batch из 5 доставок
   - B) Batch из 3 Ready-доставок и batch из 1 Ready-доставки. Доставка в Waiting попадёт в batch, когда станет Ready
   - C) Batch из 3 доставок и batch из 2 доставок, включая Waiting
   - D) Ничего: автоматические batch создаются только при Validate
4. Товар «Ручка» продают коробками по 12 шт. Менеджер выбирает «Коробка 12» на строке заказа. Что это в терминах Odoo 19 и какая настройка нужна?
   - A) Package; настройка Packages
   - B) Package Type; настройка Packages
   - C) Packaging, то есть единица измерения с количеством 12 относительно Units; настройка Units of Measure & Packagings
   - D) Product Variant; настройка Variants
5. На приёмке 4 товара разложены по 4 коробкам (PACK1–PACK4). На типе операции включён Set Package Type. Кладовщик нажимает Put in Pack и выбирает тип Pallet (префикс PAL). Что произойдёт в Odoo 19?
   - A) Содержимое 4 коробок перенесётся в новый пакет PAL0000001, а коробки удалятся
   - B) Ошибка: строка уже лежит в пакете
   - C) Создастся PAL0000001, и PACK1–PACK4 станут его дочерними пакетами (Container = PAL0000001). У строк в колонке Packages будет паллета, содержимое коробок сохранится
   - D) Odoo создаст отдельный внутренний трансфер для перекладки коробок на паллету
6. Сценарий (ответ текстом). «ОфисКомфорт», склад MSK, отгрузка в 2 шага (Pick → Ship). Каждое утро 30–40 мелких заказов. Руководитель хочет, чтобы: (а) картриджи (категория «Картриджи», лежат в отдельной зоне) собирал один человек за один проход по всем заказам; (б) остальные товары собирали тележкой с 4 ящиками, по ящику на заказ; (в) на шаге Ship доставки сами группировались по перевозчику, максимум 15 на batch. Опиши для Odoo 19: какие настройки включить, что настроить на типах Pick и Delivery, какие пакеты или типы пакетов создать и как кладовщик проводит (б) в интерфейсе. Объясни, почему для (а) нужна волна, а не batch.

## Документация

- [Batch picking](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/picking_methods/batch.html) · [Wave transfers](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/picking_methods/wave.html) · [Cluster picking](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/picking_methods/cluster.html)
- [Packages](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/configure/package.html) · [Pack-in-pack](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/configure/pack_in_pack.html) · [Packaging](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/configure/packaging.html) · [Multi-package shipments](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/setup_configuration/multipack.html)
- Исходники 19.0: [stock\_picking\_batch/models/stock\_picking.py](https://github.com/odoo/odoo/blob/19.0/addons/stock_picking_batch/models/stock_picking.py) (критерии, \_find\_auto\_batch) · [stock\_picking\_batch/models/stock\_move\_line.py](https://github.com/odoo/odoo/blob/19.0/addons/stock_picking_batch/models/stock_move_line.py) (\_add\_to\_wave, \_auto\_wave) · [stock/models/stock\_package.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_package.py) (stock.package, вложенность) · [stock/models/stock\_package\_type.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_package_type.py) (package\_use) · [stock/models/stock\_move\_line.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_move_line.py) (action\_put\_in\_pack)

Следующий урок: [Инвентаризация, циклические подсчёты, списание](/directions/odoo-functional/lessons/inventory-physical-count-cycle-scrap/).
