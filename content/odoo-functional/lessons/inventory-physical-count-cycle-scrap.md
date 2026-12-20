---
title: Инвентаризация, циклические подсчёты, списание
slug: inventory-physical-count-cycle-scrap
direction: odoo-functional
module: inventory
order: 90
level: intermediate
kind: lesson
est_minutes: 15
summary: Физическая инвентаризация, циклические подсчёты, корректировки остатков и списание (scrap). Модуль «Склад и логистика (Inventory)», подготовка к Odoo 19 Functional Certification.
outcomes:
- Квант — основа всего
- Страница Physical Inventory
- Как работает Apply
- Циклические подсчёты (по локациям)
prerequisites: []
tags:
- inventory
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Inventory adjustments
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/inventory_management/count_products.html
- title: Cycle counts
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/inventory_management/cycle_counts.html
- title: Scrap inventory
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/inventory_management/scrap_inventory.html
- title: Odoo 19 release notes
  url: https://www.odoo.com/odoo-19-release-notes
- title: stock/models/stock_quant.py
  url: https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_quant.py
- title: stock/models/stock_location.py
  url: https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_location.py
- title: stock/models/stock_scrap.py
  url: https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_scrap.py
- title: stock/wizard/stock_request_count.py
  url: https://github.com/odoo/odoo/blob/19.0/addons/stock/wizard/stock_request_count.py
status: published
updated: 2026-12-20
lang: ru
---

::: tip
Инвентаризация и списание — частая тема вопросов-сценариев («что произойдёт, если…»).
:::

## 1. Зачем этот урок

Остаток в базе и остаток на полке со временем расходятся: бой, пересорт, кража, ошибки при приёмке. Сегодня три инструмента, которые это исправляют:

- **Инвентаризация** (physical inventory / inventory adjustment): пересчитать товар и привести базу к факту.
- **Циклические подсчёты** (cycle counts): считать не всё раз в год, а отдельные локации по своему графику.
- **Списание** (scrap): убрать из запаса испорченный товар, о котором ты знаешь заранее, без пересчёта.

> Главная мысль урока: в Odoo нет отдельного документа «Инвентаризация». Подсчёт хранится прямо в **квантах** (`stock.quant`): поле Counted. Кнопка **Apply** создаёт обычное движение товара между складом и виртуальной локацией **Inventory adjustment**. Списание (scrap) — это тоже движение, только в локацию типа Inventory Loss и через отдельный документ **Scrap Order**.

## 2. Квант — основа всего

**Квант** (quant) — запись «сколько товара лежит в этой локации», с разрезом по лоту/серийному номеру, пакету и владельцу. Вся страница инвентаризации — это редактируемый список квантов внутренних (internal) и транзитных (transit) локаций.

| Поле в списке | Поле в коде | Смысл |
| --- | --- | --- |
| **On Hand** | `quantity` | что сейчас записано в базе |
| **Counted** | `inventory_quantity` | что насчитали (пусто, пока не ввели) |
| **Difference** | `inventory_diff_quantity` | Counted − On Hand: зелёным плюс, красным минус |
| **Scheduled** | `inventory_date` | когда этот квант нужно посчитать |
| **User** | `user_id` (Assigned To) | кто должен считать |
| **Inventory Frequency** | частота локации | скрытая колонка, берётся с локации |
| **Last Count Date** | `last_count_date` | скрытая колонка, дата последнего подсчёта |

::: note
Код 19.0, `stock/models/stock_quant.py`: подсчёт — это только «черновик» на кванте. Флаг `inventory_quantity_set` говорит, что Counted введён. Пока ты не нажал Apply, On Hand не меняется, резервы и прогноз считаются по старому количеству. Поэтому Counted можно вводить хоть неделю: склад продолжает работать.
:::

## 3. Страница Physical Inventory

Меню: *Inventory ‣ Operations ‣ Adjustments ‣ Physical Inventory*. В документации пишут короче: «Operations ‣ Physical Inventory», подраздел Adjustments не упоминают. Списание лежит рядом: *Operations ‣ Adjustments ‣ Scrap*.

На странице видны все товары с историей движения, даже с отрицательным остатком. Товар без истории здесь не появится: добавь строку кнопкой **New** (Product, Lot/Serial Number, Counted). Колонка Location видна только с включёнными **Storage Locations**.

**Кнопки в шапке:**

- **Apply All** — применить все строки с введённым Counted (с учётом фильтра).
- **Apply** — появляется, когда отмечены строки; применяет только их.
- **Clear** — сбросить введённые подсчёты (только Inventory Administrator).
- **Request a Count** — назначить подсчёт (только администратор, см. раздел 5).

**Кнопки в строке:** **History** (история инвентаризаций этого кванта), **Apply** и **Clear** (видны, когда Counted введён).

**Меню ⚙ Actions** (при отмеченных строках): **Set to quantity on hand** — Counted = On Hand (товар посчитан, расхождений нет); **Set to 0** — обнулить; **Relocate** — переместить в другую локацию / пакет.

::: warning
В задании к уроку упоминается кнопка «Set» в строке. В Odoo 19 такой кнопки в строке нет (я проверил вид `view_stock_quant_tree_inventory_editable`). Её роль выполняет действие **Actions ‣ Set to quantity on hand**. Если в вопросе экзамена встретится «Set», имеется в виду именно это.
:::

**Фильтры**, которые нужны на практике: **My Counts**, **To Count** (Scheduled ≤ сегодня), **To Apply** (Counted введён), **Conflicts**, **Negative Stock**, **Internal Locations**. Группировки: Location, Product Category, Storage Category и другие. Пользователь без прав администратора склада по умолчанию сразу видит фильтр **My Counts**.

## 4. Как работает Apply

1. Вводишь Counted, кликаешь вне строки → Difference пересчитывается.
2. **Apply All** или групповой **Apply** открывают окно (заголовок «Inventory Adjustment» или «Physical Inventory», форма одна): **Inventory Reason** (по умолчанию «Physical Inventory») и **Counting Date** (дата, которой будут датированы движения). Кнопка **Update Quantities**. Кнопка Apply в строке применяет сразу, без окна и без причины.
3. Для каждого кванта Odoo создаёт и сразу проводит движение:

```javascript
Difference > 0 (нашли лишнее):   Inventory adjustment  →  MSK/Stock/C-01
Difference < 0 (не хватает):     MSK/Stock/C-01        →  Inventory adjustment
движение помечено is_inventory = True, Counted очищается
```

**Затем** Odoo запускает резервирование ожидающих трансферов (`moves._trigger_assign()`). Нашли товар — Waiting-доставка может сразу стать Ready. В release notes Odoo 19 это пункт «Reservation upon adjustment validation».

::: note
**Откуда берётся локация-«противовес».** Это поле **Inventory Location** (`property_stock_inventory`) на товаре, блок Counterpart Locations. Он виден только в режиме разработчика. По умолчанию это виртуальная локация **Inventory adjustment** компании (тип **Inventory Loss**). Её создаёт Odoo для каждой компании. Если поменять поле на товаре, его недостачи и излишки пойдут в другую локацию. Так можно отделить, например, потери скоропорта.
:::

**Конфликт.** Подсчитали, но не применили, а тем временем товар уехал по доставке. On Hand изменился, строка подсвечивается (фильтр **Conflicts**). При Apply Odoo открывает окно **Conflict in Inventory Adjustment** с двумя кнопками:

- **Keep Counted Quantity** — оставить введённое число; разница пересчитывается от нового On Hand;
- **Keep Difference** — сохранить найденную разницу; Counted = новый On Hand + старая разница.

Если считали **до** отгрузки, правильный выбор — Keep Difference (пример в сценарии).

**Отмена.** *Inventory ‣ Reporting ‣ Moves History* → отметить строку → Actions → **Revert Inventory Adjustment**. Исходная строка остаётся, появляется обратное движение с пометкой **\[reverted\]**. Действие работает только для движений инвентаризации. Фильтр **Inventory Adjustments** в Moves History показывает все такие движения.

::: note
Новое в Odoo 19: на карточке товара поле **On Hand** можно править прямо в форме (release notes: «Update quantity»). В коде это inverse `_inverse_qty_available`: создаётся квант на основной локации склада и сразу вызывается `_apply_inventory()`. Это та же инвентаризация, просто без списка. Работает только у администратора склада и только в «простой» базе. Если включены Storage Locations, Packages, Consignment или товар отслеживается по лотам/серийным номерам, вместо поля будет ссылка на список квантов (`_should_open_product_quants`).
:::

## 5. Планирование: годовая дата, Request a Count, назначение

**Annual Inventory Day and Month.** *Inventory ‣ Configuration ‣ Settings*, блок **Operations**. По умолчанию **31 December**. От этой даты считается Scheduled у всех квантов, если у локации нет своей частоты.

**Request a Count** (большая инвентаризация): Physical Inventory → отметить строки (галка в шапке отмечает все) → **Request a Count**. В окне **Inventory Request**:

- **Assign to** — кто считает (пользователь с правами Inventory User);
- **Scheduled at** — дата подсчёта;
- **Show Expected Quantity** — видит ли счётчик ожидаемое количество (On Hand).

**Confirm** записывает в выбранные кванты Scheduled и User. Документов не создаётся.

::: warning
Две детали из кода 19.0 (`stock/wizard/stock_request_count.py`). (1) **Show Expected Quantity** — общий системный параметр `stock.show_expected_quantity_count`, а не настройка конкретного запроса: галка влияет на все подсчёты. (2) Если отметить квант товара с лотами или серийными номерами, в запрос попадут **все** кванты этого товара в этой локации. Логично: серийники считают вместе.
:::

Важно для Barcode: в приложении Barcode пользователь видит только подсчёты, **назначенные ему** и запланированные на **сегодня или раньше**. Там подсчёты по умолчанию сгруппированы по локациям.

Документация также предлагает «аудит»: Request a Count для всех строк → снова отметить все → *Print ‣ Count Sheet*. Это PDF-лист подсчёта для склада.

## 6. Циклические подсчёты (по локациям)

Циклический подсчёт в Odoo привязан к **локации**, поэтому нужны **Storage Locations** (Settings → блок Warehouse).

*Inventory ‣ Configuration ‣ Locations* → локация → блок **Cyclic Counting**: **Inventory Frequency** (дни, 0 = выключено), **Last Inventory** (только чтение), **Next Expected** (вычисляется). Блок виден только у локаций типа Internal или Transit с заданной компанией.

Как Odoo считает дату (проверено в `stock_location.py` и `stock_quant.py`):

```javascript
при Apply:  location.last_inventory_date = сегодня
Next Expected = Last Inventory + Inventory Frequency
               (если ещё ни разу не считали: сегодня + частота)
Scheduled кванта = min(Next Expected локации,
                       ближайшая Annual Inventory Day/Month компании)
```

::: note
**Ловушка:** годовая дата **тоже** участвует в минимуме. Пример: 15.12.2026 посчитали локацию с частотой 30 дней. Next Expected = 14.01.2027, но годовая дата 31.12.2026 ближе. Поэтому Scheduled = **31.12.2026**. Частота локации может только **ускорить** подсчёт относительно годовой даты, но не отложить его. Документация советует сделать первый подсчёт сразу после ввода частоты: тогда график запустится.
:::

Как проводить: Physical Inventory → Group By **Location** (или Custom Filter: Location contains «C-01») и фильтр **To Count** → ввести Counted → Apply.

## 7. Списание (Scrap)

Списание — когда ты **заранее знаешь**, что товар испорчен, и пересчитывать ничего не нужно. Документ — **Scrap Order** (модель `stock.scrap`, номер `SP/00001`).

**Со склада:** *Operations ‣ Adjustments ‣ Scrap* → **New**. Действие этого меню называется **Scrap Orders**: там же список всех списаний с видами pivot и graph для отчётов. Поля:

- **Product** (только товары типа Goods), **Quantity** (по умолчанию 1), единица, **Lot/Serial** (обязателен для отслеживаемых), Package, Owner;
- **Source Location** — по умолчанию основная локация склада; **Scrap Location** — по умолчанию первая по id локация типа Inventory Loss компании, на практике это **Inventory adjustment** (так и в документации). Оба поля видны только с Storage Locations;
- **Source Document**, **Scrap Reason** (теги), **Replenish Quantities** — после списания сразу запустить пополнение (процуремент по правилам) на исходную локацию;
- **Validate** → статус Done, появляется кнопка **Product Moves**. Проведённое списание удалить нельзя.

Если в исходной локации товара меньше, чем списываешь, появится окно «**Insufficient Quantity To Scrap**»: **Discard** или **Confirm**. Confirm списывает в минус.

**Из операции:** на форме приёмки, доставки или внутреннего трансфера: ⚙ **Actions ‣ Scrap** → окно **Scrap Products** (в списке только товары этой операции) → кнопка **Scrap Products**. На операции появится кнопка **Scraps**. В Manufacturing на MO то же самое: Actions ‣ Scrap, кнопка Scraps. Там предлагаются непотреблённые компоненты и уже выпущенная продукция.

::: note
Код 19.0, `stock_scrap.py`. Source Location при списании из операции: если операция уже Done — её **локация назначения** (товар уже на складе); если нет — её **исходная локация**. Движение создаётся с `picked=True` и сразу проводится с контекстом `is_scrap`, поэтому backorder не создаётся.
:::

**Своя локация для брака.** Odoo создаёт для каждой компании две виртуальные локации типа Inventory Loss: **Inventory adjustment** и **Scrap**. Документация советует отдельную локацию, если списания нужны в P&L: Locations → убрать фильтр Internal → New → Location Type = **Inventory Loss** → указать **Loss Account** (например, счёт расходов). Затем выбирать её в Scrap Location.

::: note
**Inventory adjustment vs Scrap:** обе операции уменьшают On Hand через локацию Inventory Loss. Разница в документе и намерении. Инвентаризация исправляет **ошибку учёта** (Difference может быть и плюсом). Списание фиксирует **известную порчу**: всегда минус, есть причина, источник и возможность сразу пополнить запас.
:::

**Бухгалтерия (кратко, подробно в 5.10).** В Odoo 19 оценка запасов переделана. На компании выбирается режим **Periodic (at closing)** (по умолчанию) или **Perpetual (at invoicing)**. По коду `stock_account` 19.0 отдельная проводка на движение инвентаризации или списания создаётся, только если товар в режиме Perpetual и у виртуальной локации задан счёт (Loss Account): Дт Loss Account / Кт счёт запасов при недостаче, обратная при излишке. В режиме Periodic потери попадают в учёт при закрытии периода.

## 8. Сценарий: годовая инвентаризация зоны C на складе MSK «ОфисКомфорт»

Склад MSK, включены Storage Locations. Зона C (`MSK/Stock/C-01…C-04`) — бумага и картриджи: дорогие, часто пропадают. Сегодня вторник, 15.12.2026.

**А. Настройка.** Settings → Annual Inventory Day and Month оставляем 31 December. На локациях C-01…C-04 ставим Inventory Frequency = 30. Создаём локацию «Брак MSK»: тип Inventory Loss, Loss Account — счёт расходов на потери.

**Б. Назначение.** Начальник склада: Physical Inventory → Group By Location → отмечает все строки C-01…C-04 → Request a Count → Assign to = Ирина, Scheduled at = 15.12.2026, Show Expected Quantity = выкл. (Ирина не видит, сколько «должно быть», и не подгоняет цифры) → Confirm.

**В. Подсчёт.** Ирина открывает Physical Inventory: включён фильтр My Counts, добавляет To Count. Вводит Counted:

| Локация | Товар | On Hand | Counted | Difference |
| --- | --- | --- | --- | --- |
| C-01 | Бумага A4, пачка | 120 | 117 | −3 |
| C-02 | Картридж HP 305 | 40 | 41 | +1 |
| C-03 | Скрепки 28 мм | 300 | 300 | 0 → Actions ‣ Set to quantity on hand |

**Г. Конфликт.** Пока подсчёт не применили, кладовщик отгрузил 5 пачек бумаги с C-01. On Hand = 115, строка в Conflicts. При Apply All появляется Conflict in Inventory Adjustment. Ирина считала **до** отгрузки, значит недостача 3 пачки реальна → **Keep Difference** → Counted = 115 − 3 = 112. Если нажать Keep Counted Quantity, Odoo применит 117 и «найдёт» лишние +2 пачки. Это ошибка.

**Д. Применение.** Apply All → Inventory Reason = «Годовая инвентаризация зоны C, 15.12» → Update Quantities. Движения: 3 пачки C-01 → Inventory adjustment; 1 картридж Inventory adjustment → C-02; скрепки — движение с количеством 0 (подтверждение подсчёта в истории). У C-01…C-04 Last Inventory = 15.12.2026, Next Expected = 14.01.2027, но Scheduled квантов = **31.12.2026** (годовая дата ближе, раздел 6).

**Е. Списание.** Во время подсчёта нашли 2 подмокшие пачки бумаги. Operations ‣ Adjustments ‣ Scrap → New: Бумага A4, 2, Source Location C-01, Scrap Location «Брак MSK», Scrap Reason «Повреждено», Replenish Quantities = да → Validate. Создаётся SP/00001, и сразу срабатывает правило пополнения бумаги.

**Ж. Списание из доставки.** При сборке WH/OUT/00045 упаковщик уронил картридж. На форме доставки (ещё не Done) ⚙ Actions ‣ Scrap → Scrap Products: Картридж HP 305, 1 → Scrap Products. Source Location = исходная локация доставки. На доставке появилась кнопка Scraps.

**З. Контроль.** Moves History → фильтр Inventory Adjustments: все движения подсчёта с причиной. Scrap Orders → pivot по Scrap Reason: сколько брака за месяц.

## 9. Что изменилось в Odoo 19

- Release notes: «The Physical inventory view and its related features have been simplified and improved». В списке остались History / Apply / Clear в строке и Apply All / Apply / Clear / Request a Count в шапке. «Set» — только через Actions.
- **Reservation upon adjustment validation**: после Apply сразу запускается резервирование (`_trigger_assign`).
- **Update quantity**: On Hand можно править прямо на карточке товара (в «простой» базе, для администратора склада).
- Locations: «unnecessary virtual locations created by default have been removed». Инвентаризация и списание работают через локации типа Inventory Loss компании: Inventory adjustment и Scrap.
- Оценка запасов упрощена: режим Periodic (at closing) / Perpetual (at invoicing), новый интерфейс закрытия периода. Подробно в уроке 5.10.
- Меню: Physical Inventory и Scrap находятся в *Operations ‣ Adjustments*. Поле Scrap Reason (теги) и флажок Replenish Quantities есть и на форме Scrap Order, и в окне Scrap Products.

## 10. Вопросы для самопроверки

1. Кладовщик ввёл в Physical Inventory Counted = 95 при On Hand = 100 и ушёл домой, не нажав Apply. Что сейчас с остатком в базе?
   - A) On Hand уже 95, создано движение в Inventory adjustment
   - B) On Hand по-прежнему 100; подсчёт хранится на кванте и применится только после Apply
   - C) On Hand 95, но движение создастся ночью планировщиком
   - D) Создан черновик документа инвентаризации в статусе Draft
2. Annual Inventory Day and Month = 31 December. У локации WH/Stock/A1 Inventory Frequency = 60 дней. 10.12.2026 в A1 применили подсчёт. Какая дата будет в Scheduled у квантов A1?
   - A) 08.02.2027
   - B) 31.12.2026
   - C) 10.12.2027
   - D) Пусто, пока не сделают Request a Count
3. Менеджер хочет, чтобы 2 разбитые коробки, найденные на полке, ушли в локацию с Loss Account для отчёта P&L, а запас сразу пополнился. Какой путь правильный в Odoo 19?
   - A) Physical Inventory → Counted −2 → Apply All
   - B) Operations ‣ Adjustments ‣ Scrap → New, Scrap Location = своя локация типа Inventory Loss с Loss Account, отметить Replenish Quantities → Validate
   - C) Создать внутренний трансфер в локацию Partners/Customers
   - D) Actions ‣ Set to 0 на кванте
4. Ты подсчитал 50 шт. (On Hand было 52). До Apply со склада отгрузили 10 шт., On Hand = 42. Подсчёт был сделан до отгрузки. Что выбрать в окне Conflict in Inventory Adjustment и какое будет On Hand?
   - A) Keep Counted Quantity → 50
   - B) Keep Difference → 40
   - C) Keep Difference → 50
   - D) Keep Counted Quantity → 40
5. Какие утверждения о Request a Count в Odoo 19 верны? (несколько ответов)
   - A) Кнопка доступна только Inventory Administrator
   - B) Подтверждение создаёт отдельный документ «Inventory Request» со своим номером
   - C) В приложении Barcode пользователь увидит подсчёт, только если он назначен ему и запланирован на сегодня или раньше
   - D) Show Expected Quantity задаётся отдельно для каждого запроса и не влияет на другие
6. Сценарий (ответ текстом). Склад «ОфисКомфорт», включены Storage Locations. Картриджи (локация MSK/Stock/C-02) нужно пересчитывать каждые 2 недели, остальной склад — раз в год 30 июня. Счётчик не должен видеть ожидаемое количество. Брак картриджей должен попадать в отдельную локацию со счётом потерь. Опиши для Odoo 19: что настроить (Settings, Locations), как назначить и провести первый подсчёт C-02, как списать 3 бракованных картриджа, найденных при подсчёте. Объясни, почему для брака лучше Scrap, а не отрицательная корректировка в Physical Inventory.

## Документация

- [Inventory adjustments](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/inventory_management/count_products.html) · [Cycle counts](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/inventory_management/cycle_counts.html) · [Scrap inventory](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/inventory_management/scrap_inventory.html)
- [Odoo 19 release notes](https://www.odoo.com/odoo-19-release-notes) (Inventory: Physical inventory, Reservation upon adjustment validation, Update quantity, Locations, Inventory valuation)
- Исходники 19.0: [stock/models/stock\_quant.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_quant.py) (\_apply\_inventory, action\_apply\_inventory, is\_outdated) · [stock/models/stock\_location.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_location.py) (cyclic\_inventory\_frequency, \_get\_next\_inventory\_date) · [stock/models/stock\_scrap.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_scrap.py) (Scrap Order) · [stock/wizard/stock\_request\_count.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/wizard/stock_request_count.py) · [stock/wizard/stock\_inventory\_conflict.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/wizard/stock_inventory_conflict.py)

Следующий урок: [Оценка запасов: стандарт, AVCO, FIFO; периодическая/перпетуальная; landed costs](/directions/odoo-functional/lessons/inventory-valuation-standard-avco-fifo-landed-costs/).
