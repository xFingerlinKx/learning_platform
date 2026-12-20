---
title: Стратегии изъятия FIFO/LIFO/FEFO и методы резервирования
slug: inventory-removal-strategies-reservation
direction: odoo-functional
module: inventory
order: 70
level: intermediate
kind: lesson
est_minutes: 15
summary: Стратегии изъятия FIFO, LIFO, FEFO, closest location и least packages, методы и сроки резервирования. Модуль «Склад и логистика (Inventory)», подготовка к Odoo 19 Functional Certification.
outcomes:
- Пять стратегий изъятия
- Где задаётся стратегия и кто главнее
- FEFO и даты годности подробнее
- Методы резервирования
prerequisites: []
tags:
- inventory
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Removal strategies
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/removal_strategies.html
- title: FIFO
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/removal_strategies/fifo.html
- title: LIFO
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/removal_strategies/lifo.html
- title: FEFO
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/removal_strategies/fefo.html
- title: Closest location
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/removal_strategies/closest_location.html
- title: Least packages
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/removal_strategies/least_packages.html
- title: Reservation methods
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/reservation_methods.html
- title: stock/models/stock_quant.py
  url: https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_quant.py
status: published
updated: 2026-12-20
lang: ru
---

## 1. Зачем этот урок

В уроке 5.6 мы решали, **куда положить** товар при приёмке (putaway). Сегодня обратная задача: товар лежит в нескольких местах, разными лотами и в разных упаковках. Odoo должен решить, **что именно взять** для отгрузки, и **когда** закрепить это за заказом.

- **Стратегия изъятия (removal strategy)** отвечает на вопрос «какой лот, какая ячейка, какая упаковка».
- **Метод резервирования (reservation method)** отвечает на вопрос «в какой момент товар резервируется за трансфером».

> Главная мысль урока: стратегия изъятия выбирает **что** брать, метод резервирования решает **когда**. Стратегия срабатывает в момент резервирования: пока трансфер не зарезервирован, никакой лот за ним не закреплён.

## 2. Пять стратегий изъятия

|  | FIFO | LIFO | FEFO | Closest Location | Least Packages |
| --- | --- | --- | --- | --- | --- |
| На основе чего | дата поступления | дата поступления | Removal Date лота | имя локации | количество в упаковках |
| Что берём первым | самое старое | самое новое | что раньше нужно снять с продажи | первую локацию по алфавиту | минимум вскрытых упаковок |
| Что нужно включить | Lots & Serial Numbers | Lots & Serial Numbers | Lots & Serial Numbers + Expiration Dates | Storage Locations + Multi-Step Routes | Packages |

- **FIFO (First In First Out)** — стратегия по умолчанию. Если стратегия не задана ни на категории, ни на локации, работает FIFO.
- **LIFO (Last In First Out)** — берёт самое свежее поступление. Документация предупреждает: во многих странах LIFO запрещён, потому что клиенту может уйти старый или просроченный товар.
- **FEFO (First Expiry First Out)** — берёт лот с самой ранней **Removal Date** (дата снятия с продажи), а не с самой ранней Expiration Date. Появляется только после включения **Expiration Dates** (модуль product\_expiry).
- **Closest Location** — берёт из подлокации, чьё полное имя идёт первым по алфавиту. Поэтому ячейки называют по удобству доступа: `A-01` у зоны упаковки, `C-09` в дальнем углу.
- **Least Packages** — подбирает упаковки так, чтобы вскрыть как можно меньше. Пример из документации: мука по 100 кг, одна упаковка уже вскрыта и в ней 54 кг. Заказ на 14 кг возьмёт её (останется 40 кг). Заказ на 80 кг возьмёт целую упаковку 100 кг, потому что 54 кг не хватает.

::: warning
Документация говорит, что FIFO/LIFO/FEFO требуют лотов или серийных номеров: дату поступления видно в *Inventory ‣ Products ‣ Lots/Serial Numbers*, поле **Created on** у лота. Для разработчика: в коде 19.0 FIFO и LIFO сортируют кванты по `in_date` (дата поступления кванта), так что для товара без лотов они тоже работают, но заметить это можно только по разным квантам.
:::

## 3. Где задаётся стратегия и кто главнее

Два места:

1. **На категории товара:** *Inventory ‣ Configuration ‣ Categories* → категория → поле **Force Removal Strategy** (блок Logistics).
2. **На локации:** *Inventory ‣ Configuration ‣ Locations* → локация → поле **Removal Strategy** (блок Logistics). Для этого нужно включить **Storage Locations** и **Multi-Step Routes** в *Inventory ‣ Configuration ‣ Settings* (блок Warehouse).

Порядок поиска стратегии, когда Odoo резервирует товар:

1. **Force Removal Strategy на категории товара.** Если задана, она побеждает всегда («regardless of the source location»).
2. **Removal Strategy на исходной локации трансфера** (например, `WH/Stock`).
3. Если там пусто — на её **родителе**, потом на родителе родителя и так далее вверх.
4. Нигде не нашлось — **FIFO**.

> Ловушка экзамена: категория «Кофе» с FEFO и склад с Closest Location. Победит FEFO, потому что категория главнее локации. Closest Location задают **на родительской** локации (`WH/Stock`), а не на самих ячейках.

::: note
Код 19.0, `stock.quant._get_removal_strategy()`: сначала `product_id.categ_id.removal_strategy_id`, потом цикл `loc = loc.location_id` вверх по дереву, иначе `'fifo'`. Порядок квантов задаёт `_get_removal_strategy_order()`: FIFO и Least Packages — `in_date ASC`, LIFO — `in_date DESC`, FEFO (в product\_expiry) — `removal_date, in_date`, Closest — сортировка по `location_id.complete_name`. Least Packages ищет точное покрытие количества упаковками (поиск A\*), а в конце кванты с лотом всегда идут раньше квантов без лота.
:::

## 4. FEFO и даты годности подробнее

1. *Settings* → блок **Traceability** → **Lots & Serial Numbers**, затем появится **Expiration Dates** → включить.
2. На товаре: **Track Inventory** → By Lots / By Unique Serial Number. На вкладке **Inventory** в блоке Traceability отметить **Expiration Date** — появятся поля дат (в днях).
3. **Expiration Date** = дата приёмки + N дней. **Removal Date** = Expiration Date − M дней. Пример из документации: яйца, Expiration 30 дней, Removal 15 дней; приняты 1 января → годны до 31 января → снять с продажи 16 января.
4. Даты конкретных лотов смотри в *Inventory ‣ Products ‣ Lots/Serial Numbers* (убрать группировку по локации, сгруппировать по товару, добавить колонки Expiration Date и Removal Date).

::: note
**Важное правило (проверено в коде 19.0):** для товара с датами годности Odoo **не резервирует** лоты, у которых Removal Date раньше **запланированной даты** отгрузки. Лот с Removal Date 20.12 не попадёт в отгрузку, назначенную на 22.12, даже если сегодня 11.12. Если просроченный лот всё же выбрать вручную, при Validate Odoo покажет предупреждение о просроченных лотах.
:::

## 5. Методы резервирования

Резервирование — это когда Odoo закрепляет конкретные кванты (ячейку, лот, упаковку) за трансфером. Зарезервированный товар уменьшает **Available Quantity**, но не On Hand. Когда товар зарезервирован, трансфер становится **Ready** (при Shipping Policy «As soon as possible» — уже при частичном резерве, при «When all products are ready» — только когда зарезервировано всё).

Метод задаётся **на типе операции**: *Inventory ‣ Configuration ‣ Operations Types* → тип → вкладка General → **Reservation Method**:

- **At Confirmation** (по умолчанию) — резервирует сразу при подтверждении, если товар есть.
- **Manually** — ничего не резервирует сам. Кладовщик нажимает **Check Availability** на трансфере.
- **Before scheduled date** — появляются поля **days before** и **days before when starred** (по умолчанию 0). Odoo считает «дату резервирования» = Scheduled Date − N дней (для трансфера со звёздочкой берётся второе число).

Для приёмок (тип операции Receipt) метод не показывается: приёмку резервировать не из чего. Кроме доставок, метод работает для внутренних перемещений, производственных заказов, ремонтов и снабжения субподрядчика.

Что происходит дальше:

1. Если к моменту резервирования товара не хватает, трансфер остаётся в **Waiting** (или резервируется частично).
2. Когда приходит товар (приёмка проведена), Odoo сам пробует зарезервировать ждущие трансферы, но **только** те, у которых метод At Confirmation или наступила дата резервирования. Сначала трансферы со звёздочкой, потом по дате. При Manually трансфер так и останется ждать, пока не нажать Check Availability.
3. Трансферы Before scheduled date резервирует плановый запуск планировщика (scheduler), когда дата резервирования наступила.
4. **Check Availability** можно нажать в любой момент при любом методе. Снять резерв: на форме трансфера меню ⚙ Actions → **Unreserve**, в списке трансферов есть кнопки Unreserve и Check Availability.

::: note
Код 19.0: `stock.picking.type.reservation_method` = `at_confirm` / `manual` / `by_date`, поля `reservation_days_before` и `reservation_days_before_priority`. На движении вычисляется `stock.move.reservation_date`. Автоматическое резервирование после приёмки делает `stock.move._trigger_assign()`, по расписанию — `stock.rule._run_scheduler_tasks()`.
:::

## 6. Сценарий: склад MSK «ОфисКомфорт»

Сегодня 11.12.2026. На складе MSK три задачи.

**А. Кофе в зёрнах (FEFO).** Категория «Кофе»: Force Removal Strategy = **First Expiry First Out (FEFO)**. Товар «Кофе Арабика 1 кг» отслеживается по лотам, даты годности включены. На складе:

| Лот | Кол-во | Поступил | Removal Date |
| --- | --- | --- | --- |
| K0 | 4 | 01.09 | 08.12.2026 (уже прошла) |
| K1 | 10 | 01.11 | 20.01.2027 |
| K2 | 6 | 20.11 | 10.01.2027 |

Тип операции MSK: Delivery Orders → Reservation Method = **Before scheduled date**, 2 days before, 5 days before when starred.

1. Заказ на 12 кг подтверждён 11.12, отгрузка назначена на 15.12. Дата резервирования = 13.12. Сегодня ничего не резервируется, трансфер в статусе Waiting.
2. 13.12 планировщик резервирует по FEFO: сначала **K2 — 6** (снять с продажи 10.01, хотя он пришёл позже K1), потом **K1 — 6**. K0 не берётся: его Removal Date раньше даты отгрузки.
3. Срочный заказ со звёздочкой, отгрузка 14.12: 14.12 − 5 = 09.12, то есть дата уже наступила, и товар резервируется сразу при подтверждении.
4. Лот K0 нужно списать (это тема урока 5.9) — Odoo его больше не предложит.

**Б. Бумага A4 (Closest Location).** Локация `MSK/Stock`: Removal Strategy = **Closest Location**. Бумага лежит в `MSK/Stock/A-01` (15 пачек), `A-02` (5), `B-01` (30). Заказ на 18 пачек → резерв **A-01 — 15** и **A-02 — 3**. В Details на строке доставки видно поле Pick From. Важно: у категории «Канцелярия» Force Removal Strategy должен быть пустым, иначе он перебьёт настройку локации.

**В. Кулеры (Manually).** Склад крупногабарита работает своим типом операции с методом **Manually**: кладовщик сам решает, какую доставку собрать первой. Пришла поставка кулеров → ждущие доставки сами не резервируются, их резервирует кладовщик через Check Availability.

## 7. Что изменилось в Odoo 19

- Набор стратегий тот же: FIFO, LIFO, Closest Location, Least Packages (модуль stock) и FEFO (product\_expiry). Логику выбора и три метода резервирования я сверил с кодом 19.0 и изменений по сути не нашёл.
- В документации 19 отслеживание включается на товаре галкой **Track Inventory** на вкладке General Information, а уже рядом выбирается By Lots / By Unique Serial Number.
- Кнопка Unreserve на форме трансфера убрана в меню ⚙ Actions. Так же было и в 18.0, но многие ищут её в шапке формы.

## 8. Вопросы для самопроверки

1. У категории «Бытовая химия» Force Removal Strategy = FEFO. На локации `WH/Stock` Removal Strategy = Closest Location. Товар этой категории лежит в `WH/Stock/A-01` и `WH/Stock/B-02`. По какой стратегии Odoo зарезервирует товар для доставки из WH/Stock?
   - A) Closest Location, потому что локация ближе к товару
   - B) FEFO
   - C) FIFO, потому что стратегии конфликтуют
   - D) Odoo попросит выбрать стратегию при подтверждении
2. Категория товара без стратегии. На `WH/Stock` поле Removal Strategy пустое, на родительской локации `WH` стоит LIFO. Доставка идёт из WH/Stock. Какая стратегия сработает?
   - A) FIFO — значение по умолчанию
   - B) LIFO — Odoo ищет стратегию вверх по родителям
   - C) Closest Location
   - D) Никакая: резервирование невозможно без стратегии на WH/Stock
3. LIFO на категории. Лоты: LOT1 — 5 шт (поступил 01.03), LOT2 — 3 шт (01.04), LOT3 — 2 шт (01.05). Заказ на 6 шт. Что зарезервирует Odoo?
   - A) LOT1 — 5, LOT2 — 1
   - B) LOT3 — 2, LOT2 — 3, LOT1 — 1
   - C) LOT3 — 2, LOT2 — 4
   - D) LOT2 — 3, LOT3 — 2, LOT1 — 1
4. Тип операции доставки: Before scheduled date, 3 days before, 7 days before when starred. Доставка со звёздочкой назначена на 20.12. С какой даты Odoo будет резервировать её автоматически?
   - A) 20.12
   - B) 17.12
   - C) 13.12
   - D) Сразу при подтверждении, звёздочка отменяет метод
5. Тип операции доставки: Manually. Доставка ждёт товар (Waiting). Пришла и проведена приёмка нужного товара. Что произойдёт с доставкой?
   - A) Сама зарезервируется и станет Ready
   - B) Останется в Waiting, пока кто-то не нажмёт Check Availability
   - C) Зарезервируется на следующий день планировщиком
   - D) Будет отменена, и Odoo создаст новую
6. Сценарий (ответ текстом). «ОфисКомфорт» продаёт чай в пакетиках (категория «Чай»). Нужно, чтобы со склада уходил чай, который раньше всех надо снять с продажи, а доставки резервировались за 2 дня до отгрузки. Опиши для Odoo 19: какие настройки включить, что задать на товаре, где задать стратегию и метод резервирования. Затем: на складе лоты T1 — 8 шт (Removal Date 20.12.2026), T2 — 10 шт (05.01.2027), T3 — 10 шт (15.02.2027). Заказ на 15 шт подтверждён 11.12 с отгрузкой 22.12. Когда и какие лоты зарезервирует Odoo? Почему?

## Документация

- [Removal strategies](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/removal_strategies.html) · [FIFO](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/removal_strategies/fifo.html) · [LIFO](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/removal_strategies/lifo.html) · [FEFO](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/removal_strategies/fefo.html) · [Closest location](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/removal_strategies/closest_location.html) · [Least packages](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/removal_strategies/least_packages.html)
- [Reservation methods](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/reservation_methods.html)
- Исходники 19.0: [stock/models/stock\_quant.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_quant.py) (\_get\_removal\_strategy, \_get\_removal\_strategy\_order, least packages) · [product\_expiry/models/stock\_quant.py](https://github.com/odoo/odoo/blob/19.0/addons/product_expiry/models/stock_quant.py) (FEFO) · [stock/models/stock\_picking.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_picking.py) (reservation\_method) · [stock/models/stock\_move.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_move.py) (reservation\_date, \_trigger\_assign)

Следующий урок: [Batch, wave и cluster picking; упаковки и пакеты в пакетах](/directions/odoo-functional/lessons/inventory-batch-wave-cluster-picking/).
