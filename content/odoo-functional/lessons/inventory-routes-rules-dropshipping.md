---
title: Маршруты и правила (pull/push), дропшиппинг
slug: inventory-routes-rules-dropshipping
direction: odoo-functional
module: inventory
order: 40
level: intermediate
kind: lesson
est_minutes: 15
summary: Маршруты и правила (pull/push), дропшиппинг. Модуль «Склад и логистика (Inventory)», подготовка к Odoo 19 Functional Certification.
outcomes:
- Где это в интерфейсе
- 'Правило (stock.rule): из чего состоит'
- 'Маршрут (stock.route): где он применяется'
- 'Свой маршрут: push-правило «без контроля качества»'
prerequisites: []
tags:
- inventory
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Routes and push/pull rules
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/daily_operations/use_routes.html
- title: Replenish on order (MTO)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment/mto.html
status: published
updated: 2026-12-09
lang: ru
---

## 1. Зачем этот урок

В уроке 5.3 склад сам построил цепочки документов: IN → QC → STOR и PICK → PACK → OUT. За этим стоит механизм, который мы ещё не разбирали: **маршруты (routes)** и **правила (rules)**. Он же отвечает за то, что при продаже товара Odoo может создать заявку поставщику (Buy), заказ на производство (Manufacture) или попросить поставщика отвезти товар прямо клиенту (**дропшиппинг**).

> Главная мысль урока: **маршрут** — это контейнер, набор **правил**. Правило говорит: «откуда, куда, каким типом операции и по какому сигналу». Сигналов два: **pull** — «товар нужен в месте назначения» (спрос), **push** — «товар пришёл в место-источник» (приход).

## 2. Где это в интерфейсе

- *Inventory ‣ Configuration ‣ Settings*, блок **Warehouse** → **Multi-Step Routes** (Storage Locations включится сам, это мы видели в 5.3).
- Только с этой настройкой появляются меню *Inventory ‣ Configuration ‣* ***Routes*** и *Configuration ‣* ***Rules***, а также поле Routes на категории товара и колонка Routes на строке заказа.
- Маршруты конкретного склада: *Configuration ‣ Warehouses* → склад → смарт-кнопка **Routes**.
- На товаре: вкладка **Inventory** → группа **Operations** → поле **Routes** (чекбоксы) и кнопка **View Diagram**: она показывает, какие маршруты и правила применяются к товару, ничего не меняя.

::: warning
Стандартные потоки в 1, 2 и 3 шага настраиваются **только** полями Incoming Shipments / Outgoing Shipments на складе. Документация прямо запрещает создавать или менять правила ради этих потоков: Odoo переписывает правила складских маршрутов сам, а ручные правки стандартных правил «may cause unexpected errors».
:::

## 3. Правило (stock.rule): из чего состоит

Открой *Configuration ‣ Routes* → любой маршрут → строку в разделе **Rules**. Главные поля:

| Поле в UI | Что значит |
| --- | --- |
| **Action** | что делает правило (см. таблицу ниже) |
| **Operation Type** | тип документа, который будет создан (Receipts, Pick, Delivery Orders, Dropship…) |
| **Source Location** / **Destination Location** | откуда и куда двигается товар |
| **Supply Method** | только для pull: брать со склада или запускать следующее правило |
| **Automatic Move** | только для push: *Manual Operation* (новый документ) или *Automatic No Step Added* (без отдельного шага: в исходном движении просто подменяется место назначения) |
| **Lead Time** | сколько дней прибавить к плановой дате созданного документа |
| **Partner Address**, **Cancel Next Move** | адрес доставки по умолчанию; отменять ли следующее движение при отмене этого |

Справа на форме правила Odoo пишет фразу-подсказку вида «When products are needed in …, … are created from … to fulfill the need». Читай её: это самый быстрый способ понять чужое правило.

### Действия (Action)

| Action | Сигнал | Результат |
| --- | --- | --- |
| **Pull From** | товар **нужен** в Destination Location | создаётся документ выбранного типа из Source в Destination |
| **Push To** | товар **пришёл** в Source Location | создаётся документ, чтобы отправить его в Destination |
| **Pull & Push** | оба сигнала | работает и как pull, и как push |
| **Buy** | товар нужен в Destination | создаётся **RfQ** поставщику (нужно приложение Purchase) |
| **Manufacture** | товар нужен в Destination | создаётся **MO**, компоненты берутся из Source (нужно Manufacturing) |

::: note
Push срабатывает только на **уже существующее** движение: сначала кто-то должен привезти товар в Source (например, проведённая приёмка). Pull срабатывает от **спроса**: подтверждённый SO, MO, правило пополнения. Поэтому в многошаговых потоках из урока 5.3 первый документ создаёт pull-правило, а остальные — push-правила после Validate.
:::

### Supply Method (procure\_method) у pull-правила

| В интерфейсе | Технически | Поведение |
| --- | --- | --- |
| Take From Stock | `make_to_stock` | резервирует то, что есть в Source Location |
| Trigger Another Rule | `make_to_order` | наличие игнорируется: создаётся потребность в Source Location, и Odoo ищет следующее правило, которое привезёт товар туда |
| Take From Stock, if unavailable, Trigger Another Rule | `mts_else_mto` | берёт со склада, а на **недостающее** количество запускает следующее правило |

Так строятся цепочки. Пример — маршрут **Replenish on Order (MTO)**: его правило «WH/Stock → Customers, Supply Method = Trigger Another Rule». Продали товар → нужно в Customers → MTO-правило создаёт доставку и потребность в WH/Stock → следующее правило (Buy) создаёт RfQ. Подробно MTO разберём в уроке 5.5.

```py
# addons/stock/models/stock_rule.py, 19.0 (сокращено)
action = fields.Selection([('pull', 'Pull From'), ('push', 'Push To'),
                           ('pull_push', 'Pull & Push')])      # + 'buy' (purchase_stock), 'manufacture' (mrp)
procure_method = fields.Selection([
    ('make_to_stock', 'Take From Stock'),
    ('make_to_order', 'Trigger Another Rule'),
    ('mts_else_mto', 'Take From Stock, if unavailable, Trigger Another Rule')],
    string='Supply Method')
auto = fields.Selection([('manual', 'Manual Operation'),
                         ('transparent', 'Automatic No Step Added')], string='Automatic Move')
```

## 4. Маршрут (stock.route): где он применяется

Форма маршрута: название, **Company** (пусто = для всех компаний), блок **Applicable On** и список **Rules**. Applicable On отвечает на вопрос «где этот маршрут можно выбрать»:

- **Product Categories** — выбирается на категории (*Configuration ‣ Product Categories* → блок Logistics → Routes); все товары категории наследуют маршрут;
- **Products** — появляется чекбоксом в Routes на вкладке Inventory товара;
- **Package Type** — выбирается на типе упаковки (*Configuration ‣ Package Types* → вкладка Configuration);
- **Warehouses** — маршрут становится маршрутом по умолчанию для выбранных складов;
- **Sales Order Lines** — выбирается на строке SO (колонка Routes включается через Optional Columns), только для этого заказа;
- **Shipping Methods** — на способе доставки (если установлен модуль доставки).

### Приоритет: какое правило победит

Когда Odoo ищет правило для потребности, он проверяет маршруты в таком порядке (по документации и по `_search_rule` в 19.0):

1. маршруты на **строке SO** (затем на способе доставки заказа);
2. маршруты **Package Type** упаковки, выбранной на строке;
3. маршруты **товара и его категории**;
4. маршруты **склада**.

Внутри одной группы выигрывает маршрут с меньшим **Sequence** (порядок перетаскиванием в списке Routes), затем правило с меньшим Sequence. Важно: правило должно подходить по месту — pull-правило ищется по **Destination Location** потребности, push-правило по **Source Location**, куда пришёл товар.

::: note
Следствие для экзамена и практики: маршрут на товаре или категории **перебивает** маршрут склада. Если поставить товару маршрут Dropship, **каждая** продажа этого товара пойдёт дропшипом, даже если на складе есть остаток.
:::

## 5. Свой маршрут: push-правило «без контроля качества»

Пример из документации, адаптированный под наш склад MSK из урока 5.3 (приёмка в 3 шага). Кофемашины должны проходить контроль качества, а дешёвые капсулы — нет.

1. *Configuration ‣ Routes* → **New** → Route = «Без QC», Applicable On: **Product Categories**.
2. В Rules → Add a line: Action = **Push To**, Operation Type = **MSK: Storage**, Source Location = `MSK/Input`, Destination Location = `MSK/Stock`, Automatic Move = Manual Operation.
3. *Configuration ‣ Product Categories* → «Капсулы» → Logistics → Routes = «Без QC».

Результат: после Validate приёмки капсулы идут `MSK/IN → MSK/STOR` (Input → Stock), потому что маршрут категории проверяется раньше маршрута склада. Кофемашины по-прежнему идут `IN → QC → STOR`. Проверяй такие правила на тестовой базе: это продвинутая настройка.

## 6. Стандартные маршруты в Odoo 19

| Маршрут | Откуда берётся | Особенность 19 |
| --- | --- | --- |
| *WH: Receive in 1/2/3 steps*, *WH: Deliver in 1/2/3 steps* | создаются складом по Incoming/Outgoing Shipments | применяются ко всем товарам склада автоматически |
| **Buy** | Purchase | маршрут **склада**; работает сам, если у товара есть **Vendor**; на товаре по умолчанию не показывается |
| **Manufacture** | Manufacturing | работает сам, если у товара есть BoM; на товаре по умолчанию не показывается |
| **Replenish on Order (MTO)** | Inventory | **в архиве**; включается настройкой *Settings ‣ Logistics ‣ Replenish on Order (MTO)* |
| **Dropship** | настройка Dropshipping | выбирается на товаре, категории или строке SO |
| *X: Supply Product from Y* | поле **Resupply From** на складе X | пополнение одного склада из другого через транзитную локацию |

## 7. Дропшиппинг

Дропшиппинг: поставщик хранит товар и сам отвозит его твоему клиенту. Ты продаёшь, покупаешь, но товар через твой склад не проходит.

### Настройка

1. *Purchase ‣ Configuration ‣ Settings* → блок **Logistics** → **Dropshipping** → Save (та же галочка есть в настройках Inventory, блок Logistics). Ставится модуль `stock_dropshipping`.
2. Что Odoo создаёт сам: маршрут **Dropship** (Applicable On: Products, Product Categories, Sales Order Lines) с одним правилом **Buy** «Partners/Vendors → Partners/Customers»; тип операции **Dropship** (без склада, нумерация `DS/00001`) с карточкой на Inventory Overview.
3. Товар: включены **Sales** и **Purchase**; на вкладке **Purchase** указан поставщик и цена (берётся верхний в списке); на вкладке **Inventory** в Routes — галочка **Dropship**, *если* товар дропшипится всегда.

### Поток документов

1. **SO** подтверждён → создаётся **RfQ** поставщику (смарт-кнопка **Purchase** на SO). Складской доставки `WH/OUT` нет.
2. **Confirm Order** на RfQ → PO, и создаётся **дропшип-документ** `DS/0000x`: Source = `Partners/Vendors`, Destination = `Partners/Customers`. Его видно по смарт-кнопке **Dropship** на PO и на SO.
3. Поставщик отвёз товар → в DS-документе **Validate**. На SO колонка **Delivered** обновляется, и при политике «по доставленному» (урок 3.4) можно выставлять счёт клиенту.
4. **On Hand** твоих складов не меняется: товар ни секунды не лежал во внутренних локациях.

::: note
**Всегда или иногда.** Маршрут Dropship на товаре = всегда дропшип. Если товар обычно продаётся со склада, а дропшипом только крупные заказы, **не ставь** Dropship на товар: включи колонку Routes на строке SO и выбери Dropship только в нужной строке. Маршрут строки SO имеет высший приоритет.
:::

## 8. Сценарий: «ОфисКомфорт», дропшип кофемашины

Компания продаёт Barista Pro со склада MSK (поставщик «КофеТех» указан на вкладке Purchase, Buy работает автоматически). Банк заказывает 40 машин в свой офис: «КофеТех» отвезёт их напрямую.

1. Settings: Multi-Step Routes уже включены (урок 5.3), включаем **Dropshipping**.
2. Товар Barista Pro: Dropship на товаре **не** ставим, иначе все продажи пойдут дропшипом.
3. Sales → New → клиент «Банк», 40 × Barista Pro. В Order Lines через Optional Columns включаем **Routes**, в строке выбираем **Dropship**. **Confirm**.
4. Смарт-кнопка **Purchase**: RfQ для «КофеТех» на 40 штук, адрес доставки — адрес клиента. Проверяем цену и дату → **Confirm Order**.
5. Смарт-кнопка **Dropship** на PO: `DS/00001`, Partners/Vendors → Partners/Customers. Карточка **Dropship** на Overview показывает 1 To Process.
6. «КофеТех» подтвердил доставку → **Validate** DS. На SO Delivered = 40 → счёт клиенту; по PO Received = 40 → счёт поставщика (урок 4.3).
7. Остаток Barista Pro на MSK не изменился, документа MSK/PICK или MSK/OUT нет. Следующий обычный заказ на 2 машины идёт со склада, как в уроке 5.3.

## 9. Что изменилось в Odoo 19

- **Buy** стал маршрутом склада: в 19.0 у него `product_selectable = False`, `warehouse_selectable = True`, и он применяется, только если у товара есть поставщик. Документация: «As of Odoo 19.0, the Buy and Manufacture routes are hidden from the Routes field … by default». Показать их на товаре можно: маршрут → Applicable On → Products.
- **MTO** по-прежнему в архиве, но в 19 есть отдельная настройка *Inventory ‣ Settings ‣ Logistics ‣ Replenish on Order (MTO)*: она просто разархивирует маршрут. В 18 его нужно было искать в Routes через фильтр Archived.
- В Applicable On вместо **Packagings** теперь **Package Type**: в 19 упаковки стали единицами измерения, а маршрут берётся из типа упаковки.

::: note
Для разработчика: в 19.0 модель `stock.route` лежит в `stock/models/stock_location.py`; класса `procurement.group` больше нет, `run()` и поиск правил живут в `stock.rule`; порядок поиска — `route_ids` потребности → `packaging_uom_id.package_type_id.route_ids` → `product.route_ids | categ_id.total_route_ids` → `warehouse.route_ids`, сортировка `route_sequence, sequence`.
:::

## 10. Типичные ловушки

- Нет меню Routes и колонки Routes на SO → не включены **Multi-Step Routes**.
- В Routes товара нет MTO → маршрут в архиве, включи *Replenish on Order (MTO)*.
- В Routes товара нет Buy, но RfQ создаются → это нормально для 19: Buy работает на уровне склада при наличии поставщика.
- «Почему ушёл дропшип, хотя товар есть на складе?» → Dropship стоит на товаре или категории и перебивает маршрут склада.
- Дропшип не создаёт RfQ → у товара нет поставщика на вкладке Purchase.
- Правишь стандартные правила склада ради 2–3 шагов → нельзя, меняй Incoming/Outgoing Shipments.

## 11. Вопросы для самопроверки

1. Правило: «Когда товар нужен в `WH/Output`, создать документ из `WH/Stock` в `WH/Output`». Какое у него Action?
   - A) Push To
   - B) Pull From
   - C) Buy
   - D) Automatic No Step Added
2. На категории товара стоит маршрут A, на складе — стандартный маршрут доставки, а менеджер на строке SO выбрал маршрут Dropship. Маршруты какого уровня Odoo проверит **первым**?
   - A) склада
   - B) категории товара
   - C) строки SO
   - D) маршрут с наименьшим Sequence среди всех, независимо от уровня
3. Что верно для дропшип-документа после подтверждения PO?
   - A) Тип операции Dropship (DS/…), Partners/Vendors → Partners/Customers, On Hand складов не меняется
   - B) Создаются две операции: Vendors → WH/Stock и WH/Stock → Customers
   - C) Тип операции Receipts, Vendors → WH/Input
   - D) Тип операции Delivery Orders, WH/Stock → Customers
4. В базе Odoo 19 у товара указан поставщик на вкладке Purchase, но в Routes на вкладке Inventory нет чекбокса Buy. Что верно?
   - A) Purchase установлен неправильно, его нужно переустановить
   - B) Маршрут Buy удалён в 19, вместо него используется Dropship
   - C) Нужно включить Replenish on Order (MTO)
   - D) В 19 Buy — маршрут склада, он применяется автоматически, если у товара есть поставщик; показать его на товаре можно через Applicable On ‣ Products
5. Что делает Supply Method «Take From Stock, if unavailable, Trigger Another Rule»?
   - A) всегда запускает следующее правило, игнорируя остаток
   - B) создаёт push-правило для Source Location
   - C) берёт доступный остаток из Source Location, а на недостающее количество запускает правило, которое привезёт товар туда
   - D) только резервирует товар, ничего не создавая
6. Сценарий (ответ текстом). «ОфисКомфорт» продаёт кофемолку Grinder Max со склада MSK. Иногда ресторанам нужна большая партия, и её должен везти напрямую поставщик «МолТех», а обычные продажи должны остаться со склада. Опиши: что включить в настройках; как настроить товар (и чего **не** делать); что сделать в SO; какие документы по очереди появятся (с источником и назначением), где их найти и что произойдёт с остатком на MSK и с колонкой Delivered на SO.

## Документация

- [Routes and push/pull rules](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/daily_operations/use_routes.html) · [Dropshipping](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/daily_operations/dropshipping.html)
- [Replenish on order (MTO)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment/mto.html) · [Inter-warehouse replenishment](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment/resupply_warehouses.html)
- Исходники 19.0: [stock/models/stock\_rule.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_rule.py) (действия, Supply Method, поиск правил) · [stock/models/stock\_location.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_location.py) (stock.route) · [stock\_dropshipping](https://github.com/odoo/odoo/tree/19.0/addons/stock_dropshipping) · [purchase\_stock/data/purchase\_stock\_data.xml](https://github.com/odoo/odoo/blob/19.0/addons/purchase_stock/data/purchase_stock_data.xml) (маршрут Buy)
