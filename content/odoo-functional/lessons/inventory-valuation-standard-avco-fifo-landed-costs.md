---
title: 'Оценка запасов: стандарт, AVCO, FIFO; периодическая/перпетуальная; landed costs'
slug: inventory-valuation-standard-avco-fifo-landed-costs
direction: odoo-functional
module: inventory
order: 100
level: intermediate
kind: lesson
est_minutes: 15
summary: Методы оценки запасов (стандартная цена, AVCO, FIFO), периодическая и перпетуальная оценка, landed costs. Модуль «Склад и логистика (Inventory)», подготовка к Odoo 19 Functional Certification.
outcomes:
- 'Метод себестоимости: Standard, AVCO, FIFO'
- 'Что оценивается и как: движение хранит стоимость'
- 'Периодический и перпетуальный учёт: где настраивается'
- Закрытие периода и отчёт Inventory Valuation
prerequisites: []
tags:
- inventory
- valuation
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Valuation cheat sheet
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/inventory_valuation/cheat_sheet.html
- title: Valuation of stock movements and inventory operations
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/inventory_valuation/operations_valuation.html
- title: Landed costs
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/inventory_valuation/landed_costs.html
- title: Valuation by lots/serial numbers
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/inventory_valuation/valuation_by_lots.html
- title: Inventory valuation (Accounting)
  url: https://www.odoo.com/documentation/19.0/applications/finance/accounting/get_started/inventory_valuation.html
- title: Odoo 19 release notes
  url: https://www.odoo.com/odoo-19-release-notes
- title: stock_account/models/product.py
  url: https://github.com/odoo/odoo/blob/19.0/addons/stock_account/models/product.py
- title: stock_landed_costs/models/stock_landed_cost.py
  url: https://github.com/odoo/odoo/blob/19.0/addons/stock_landed_costs/models/stock_landed_cost.py
status: published
updated: 2026-12-20
lang: ru
---

::: tip
Оценка запасов — классическая тема сертификационных вопросов с цифрами: считай AVCO/FIFO руками.
:::

## 1. Зачем этот урок

Склад в Odoo живёт в двух «мирах» сразу:

- **приложение Inventory** знает количества и стоимость в реальном времени, по каждому движению;
- **приложение Accounting** знает только то, что попало в проводки: счета поставщиков, инвойсы клиентам, закрытие периода.

Сегодня мы связываем эти два мира. Темы:

- **метод себестоимости** (Cost Method): Standard Price, AVCO, FIFO;
- **метод оценки / учёта** (Inventory Valuation): Periodic (at closing) и Perpetual (at invoicing);
- счета оценки, закрытие периода и отчёт Inventory Valuation;
- **landed costs** (дополнительные расходы: фрахт, пошлины, страховка) и методы их распределения.

> Главная мысль урока: **Cost Method отвечает на вопрос «по какой цене оценить единицу товара»**, а **Inventory Valuation отвечает на вопрос «когда и как эта стоимость попадает в бухгалтерские проводки»**. Это два независимых выбора. Не путай их — на экзамене ловят именно на этом.

## 2. Метод себестоимости: Standard, AVCO, FIFO

Метод задаётся **на категории товара** (поле Costing Method) или берётся из настройки компании (см. раздел 4). Он определяет, как пересчитывается **Unit Cost** (цена единицы) и по какой цене оценивается каждое исходящее движение.

| Метод | Название в Odoo 19 | Как считается единица | Когда использовать |
| --- | --- | --- | --- |
| Standard | Standard Price | Фиксированная цена, которую ты меняешь вручную (поле Cost на товаре). Приход оценивается по ней, а не по цене закупки | Стабильные цены, производство с плановой себестоимостью |
| AVCO | Average Cost (AVCO) | Средневзвешенная: общая стоимость ÷ общее количество. Пересчитывается при каждом приходе | Однородный товар, частые закупки по разным ценам |
| FIFO | First In First Out (FIFO) | Каждая партия хранит свою цену; расход списывает самые старые партии первыми | Когда нужна точная стоимость партий, дорожающий/дешевеющий товар |

Пример из документации (Valuation cheat sheet), приход 8 шт. по 10, затем 4 по 16, затем расход 10:

- Standard (цена 10): стоимость расхода 10 × 10 = 100; остаток 2 шт. стоят 20.
- AVCO: после второго прихода средняя (80 + 64) ÷ 12 = 12; расход 10 × 12 = 120; остаток 2 × 12 = 24.
- FIFO: расход списывает 8 × 10 + 2 × 16 = 112; остаток 2 шт. по 16 = 32.

> Важно: **LIFO и FEFO — это стратегии изъятия (урок 5.7), а не методы оценки.** Они влияют на то, какую партию берёт кладовщик, но не на метод оценки. Документация прямо говорит: можно собирать по LIFO, а оценивать по средней — LIFO вообще не разрешён по IFRS.

### Что меняет каждый метод

- **Standard**: приход всегда оценивается по стандартной цене. Разница между стандартной ценой и фактической ценой в счёте поставщика уходит на **Price Difference Account** (поле на категории; работает при Perpetual). Стоимость запаса меняется только когда ты сам меняешь Cost.
- **AVCO**: цена единицы плавает. Каждый приход пересчитывает среднюю; расход всегда по текущей средней.
- **FIFO**: стоимость запаса = стоимость оставшихся партий. Стоимость расхода зависит от того, какие партии ещё лежат.
- Ручная смена Cost на товаре **переоценивает остаток**: изменение = (новая цена − старая) × количество на руках. Количество не меняется.
- **Landed costs работают только для AVCO и FIFO** (см. раздел 6).

## 3. Что оценивается и как: движение хранит стоимость

В Odoo 19 оценка упрощена. Каждое **движение склада** (stock move) хранит свою стоимость: поле Value, а также Remaining Quantity и Remaining Value. Это видно в отчёте **Moves Analysis**. Поделив Value на количество, получаешь цену единицы, применённую к движению.

| Операция | Эффект на стоимость запаса |
| --- | --- |
| Приёмка (Receipt) | Увеличивает: количество × цена в строке заказа закупки (без заказа — текущая цена товара) |
| Готовая продукция (MO) | Увеличивает: компоненты + трудозатраты |
| Возврат от клиента | Увеличивает; если возврат создан из отгрузки — по цене, по которой товар ушёл |
| Отгрузка, расход компонентов, возврат поставщику, списание (scrap) | Уменьшает по методу себестоимости |
| Инвентаризация | Разница количества × текущая средняя цена; пересчёт выше учёта — приход, ниже — расход |
| Смена Cost на товаре | (новая − старая цена) × количество на руках |
| Отрицательный остаток | Расход оценивается по последней известной цене, затем корректируется при приходе |
| Adjust Valuation (Moves Analysis) | Исправление стоимости одного конкретного движения |

Внутренние перемещения (склад → склад) стоимость не меняют. Незавершённые операции стоимость не меняют: учитываются только выполненные (Done).

> Стоимость в Inventory меняется сразу при движении, независимо от того, есть ли проводка в Accounting. Разница между оценкой в Inventory и тем, что уже проведено в бухгалтерии, называется в Accounting **Stock Variation**.

## 4. Периодический и перпетуальный учёт: где настраивается

Настройка находится **в приложении Accounting**: *Accounting ‣ Configuration ‣ Settings*, секция **Inventory Valuation** (это настройки компании):

| Поле | Значения | Что делает |
| --- | --- | --- |
| Inventory Valuation | Periodic (at closing) / Perpetual (at invoicing) | Когда стоимость запаса попадает в проводки |
| Periodic Valuation | Manual / Daily / Monthly | Как часто создаётся закрывающая проводка автоматически |
| Inventory Cost Method | Standard Price / FIFO / AVCO | Метод по умолчанию для компании |
| Valuation Account | счёт актива | Где хранится финансовая стоимость запаса |
| Variation Account | ссылка с поля Valuation Account | Буфер для разницы между Inventory и Accounting |
| Journal | журнал | Где проводятся проводки оценки |
| locations (ссылка) | Inventory Loss, Production | Счета потерь и себестоимости производства на специальных локациях |

Всё это можно **переопределить на категории товара** (Product Category): метод оценки, метод себестоимости, счета. В коде Odoo 19: `res.company.inventory_valuation` и `cost_method` задают значения по умолчанию, а `product.category.property_valuation` и `property_cost_method` их перекрывают. По умолчанию у новой компании метод оценки — **Periodic**.

### Как это называлось раньше и что изменилось

Раньше говорили «Manual (periodic)» и «Automated (perpetual / real-time)». В Odoo 19 в интерфейсе: **Periodic (at closing)** и **Perpetual (at invoicing)**. В коде значения поля: `periodic` и `real_time`. Название «at invoicing» важно: перпетуальные проводки теперь привязаны к счёту поставщика/инвойсу, а не к каждому складскому движению.

### Два режима

- **Periodic (at closing)**: счёт поставщика проводится как **расход по природе** (например, 604000 Goods for Resale). Стоимость запаса обновляется только при **закрытии**: проводка уменьшает расходы на сумму прироста запаса (Stock Variation). Типично для Европы и континентального стандарта.
- **Perpetual (at invoicing)**: счёт поставщика проводится **в актив** (счёт оценки запаса, например 110100 Inventory), а в расход (COGS) стоимость уходит при проведении инвойса клиенту. Типично для англосаксонского стандарта (США, Индия).

> Правило: **Continental**: расход = закупка, признаётся при проведении счёта поставщика. **Anglo-Saxon**: расход = себестоимость проданного (COGS), признаётся при проведении инвойса клиенту. Периодический обычно «ходит» с континентальным, перпетуальный — с англосаксонским, но это не жёсткая связка.

Пример из cheat sheet (закупка 50, НДС 9% = 4,5, счёт на 54,5):

```javascript
Periodic:   Dr 604000 Goods for Resale   50
            Dr 411000 VAT Recoverable    4.5
                Cr 440000 Suppliers           54.5
Perpetual:  Dr 110100 Inventory          50     (счёт оценки категории)
            Dr 131000 Tax Paid           4.5
                Cr 211000 Accounts Payable    54.5
```

Складская приёмка сама по себе проводку **не создаёт** ни в одном из режимов. В Periodic стоимость запаса догоняет закрытие, в Perpetual — проведение счёта и закрытие.

## 5. Закрытие периода и отчёт Inventory Valuation

Отчёт находится в *Accounting ‣ Review ‣ Inventory Valuation*. Разделы:

| Строка | Смысл |
| --- | --- |
| Initial Balance | Текущая бухгалтерская стоимость запаса (клик показывает проводки оценки) |
| Inventory Loss | Только Periodic и только если задан Loss Account на локации Inventory Loss |
| Cost of Production | Только Periodic и только если задан счёт на локации Production |
| Stock Variation | Разница между проведённой стоимостью и стоимостью в Inventory (остаток по движениям) |
| Ending Stock | Бухгалтерская стоимость запаса после закрытия (клик открывает Inventory Stock report) |

**Как закрыть:**

1. Открой отчёт Inventory Valuation. Дата закрытия по умолчанию — конец фискального периода; кнопка **As of** меняет дату.
2. Нажми **Generate Entry**.
3. Проверь черновик проводки **Stock Closing** и нажми **Post**.

После этого счета Stock Valuation и Stock Variation в главной книге обновлены. При Periodic Valuation = Daily или Monthly проводка создаётся автоматически.

Рядом работают **accrual entries** (начисления): в *Accounting ‣ Review* есть отчёты **Bill To Receive**, **Invoices To Be Issued**, **Billed Not Received**, **Invoiced Not Delivered**. Выбираешь строки, **Create Accrual Entries**, задаёшь Accrual Account и Reversal Date. Это нужно, когда поставка и счёт попали в разные периоды.

Счета:

- **Valuation Account** — актив в балансе (стоимость запаса).
- **Variation Account** — буфер: при Perpetual накапливает разницу по движениям, на которые ещё нет счёта/инвойса, пока не проведены начисления. При Continental+Periodic это расходный счёт (например, 609000 Decrease (Increase) in Stocks).
- **Loss Account** на локации типа Inventory Loss (инвентаризации и списания) и **Cost of Production** на локации Production — отделяют потери и производство от общей Stock Variation.

## 6. Landed costs (дополнительные расходы)

**Landed costs** добавляют к стоимости уже полученного товара фрахт, страховку, пошлины, сборы. Количество не меняется, растёт только стоимость.

### Настройка

1. *Inventory ‣ Configuration ‣ Settings*, секция **Valuation**: флажок **Landed Costs** → Save. Появится поле **Default Journal**: журнал, куда пишутся проводки landed costs.
2. Создай товар-услугу: *Inventory ‣ Products ‣ Products ‣ New*, например «International Shipping». **Product Type = Service** (обязательно), вкладка **Purchase**: флажок **Is a Landed Cost** → поле **Default Split Method**.
3. Товары в заказе закупки должны принадлежать категории с методом **AVCO или FIFO**. Для Standard Price landed costs не работают (в коде 19.0: «Landed costs can only be applied for products with FIFO or average costing method»).

### Методы распределения (Split Method)

| Метод | По чему делит |
| --- | --- |
| Equal | Поровну между всеми товарами приёмки, независимо от количества |
| By Quantity | По количеству единиц |
| By Current Cost | По стоимости: дорогой товар получает большую долю |
| By Weight | По весу (поле Weight на товаре) |
| By Volume | По объёму (поле Volume на товаре) |

### Как оформить

Два пути:

- **Из счёта поставщика**: в черновик счёта добавь строку с landed cost товаром (в колонке Landed Costs у него стоит флажок). Вверху появится кнопка **Create Landed Costs**.
- **Напрямую**: *Inventory ‣ Operations ‣ Landed Costs ‣ New*.

Дальше: в поле **Transfers** выбери приёмку (**только проведённые трансферы**), на вкладке Additional Costs проверь стоимость и Split Method, нажми **Compute**. Вкладка **Valuation Adjustments** покажет по каждой строке: Original Value, Additional Landed Cost, New Value. **Validate** проводит запись.

Проводка при Perpetual (по коду 19.0): **дебет — счёт оценки запаса** товара, **кредит — счёт расходов** (из строки landed cost или расходный счёт товара-услуги), на ту часть, которая ещё на складе (пропорционально остатку: стоимость × остаток ÷ количество в приёмке). Расходная строка счёта поставщика гасится этим кредитом. При **Periodic** для товаров с периодической оценкой проводка при Validate не создаётся: стоимость растёт в Inventory, а в бухгалтерию попадёт через закрывающую проводку.

> Проведённый landed cost **нельзя отменить**. Исправление — создать отрицательный landed cost (код: «you could create negative landed costs to reverse them»).

## 7. Сценарий: «ОфисКомфорт» завозит мебель

Компания «ОфисКомфорт» работает в режиме **Perpetual (at invoicing)**, метод **AVCO** на категории «Мебель». На складе уже лежат **50 стульев по \$42 = \$2 100**.

**Шаг 1. Закупка.** PO у поставщика: 100 стульев по \$40 (\$4 000) и 20 столов по \$300 (\$6 000). Приёмка Validate. Inventory сразу видит +\$10 000 стоимости; в Accounting проводок ещё нет.

**Шаг 2. Счёт поставщика.** Приходит счёт на \$10 000 и отдельный счёт перевозчика на **\$1 000** за фрахт. Добавляем в черновик строку «International Shipping» (Is a Landed Cost, Split = **By Current Cost**). Проведение счёта на \$10 000: Dr 110100 Inventory 10 000 / Cr Accounts Payable 10 000 (Perpetual кладёт покупку в актив).

**Шаг 3. Landed cost.** Create Landed Costs → Transfers = приёмка → Compute. Распределение By Current Cost: общая стоимость приёмки 10 000, фрахт 1 000.

| Товар | Original Value | Доля | Additional Landed Cost | New Value | Цена единицы |
| --- | --- | --- | --- | --- | --- |
| Стулья (100) | 4 000 | 40% | 400 | 4 400 | 44,00 |
| Столы (20) | 6 000 | 60% | 600 | 6 600 | 330,00 |

Validate: Dr Inventory 1 000 / Cr расходный счёт landed cost товара 1 000 (на нём же стоит дебет строки счёта перевозчика, так что в P&L фрахт не остаётся).

Для сравнения, что было бы при других методах: Equal — по \$500 на каждый товар (стулья +5, столы +25); By Quantity — \$1 000 ÷ 120 шт. = \$8,33 на единицу (стулья +8,33, столы +8,33).

**Шаг 4. AVCO по стульям.** До прихода 50 шт. × 42 = 2 100. Приход 100 шт. с landed cost = 4 400. Итого 150 шт., 6 500, средняя **43,33**.

**Шаг 5. Продажа 60 стульев по \$70** (\$4 200). Сравним три метода:

| Метод | Стоимость 60 шт. (COGS) | Остаток 90 шт. | Валовая прибыль |
| --- | --- | --- | --- |
| AVCO | 60 × 43,33 = 2 600 | 3 900 | 4 200 − 2 600 = 1 600 |
| FIFO | 50 × 42 + 10 × 44 = 2 540 | 90 × 44 = 3 960 | 4 200 − 2 540 = 1 660 |
| Standard (цена 45) | 60 × 45 = 2 700 | 90 × 45 = 4 050 | 4 200 − 2 700 = 1 500 (landed costs недоступны, разницу по закупке покажет Price Difference) |

Проводка при проведении инвойса клиенту (Perpetual, AVCO): Dr Receivable 4 200 / Cr Income 4 200 и Dr COGS 2 600 / Cr Inventory 2 600.

**Шаг 6. Закрытие периода.** Бухгалтер идёт в *Accounting ‣ Review ‣ Inventory Valuation*, смотрит Stock Variation (например, на приход без счёта или отгрузки без инвойса), нажимает **Generate Entry** и **Post**. Для начислений использует отчёты Bill To Receive / Invoiced Not Delivered.

Если бы компания была в режиме **Periodic (at closing)**: счёт на \$10 000 ушёл бы в расход (Goods for Resale), инвойс клиенту — только в доход и дебиторку. Landed cost увеличил бы стоимость в Inventory, но без проводки; в бухгалтерию стоимость запаса пришла бы одной проводкой **Stock Closing**.

## 8. Что изменилось в Odoo 19

- Release notes: «Inventory valuation has been simplified and new features have been added, including a new closing interface and support for transfer backdating». Это новый отчёт Accounting ‣ Review ‣ Inventory Valuation с Generate Entry и закрывающей проводкой Stock Closing.
- Настройки оценки теперь на уровне компании в Accounting (раздел Inventory Valuation) с переопределением на категории. Режимы называются **Periodic (at closing)** и **Perpetual (at invoicing)**.
- **Стоимость хранится на движении** (Value, Remaining Quantity, Remaining Value), а не в отдельных слоях оценки. Корректировка конкретного движения — **Adjust Valuation** в Moves Analysis.
- **Valuation by Lot/Serial**: флажок на товаре (Track Inventory ‣ By Lots / By Unique Serial Number ‣ Valuation by Lot/Serial number) для AVCO/FIFO даёт стоимость на уровне лота.
- Для Anglo-Saxon Perpetual при апгрейде с Odoo 18 остатки старых счетов stock input/output автоматически переносятся на счёт оценки: ручные проводки не нужны.
- Трудозатраты в MO при AVCO/FIFO: если у сотрудника нет почасовой ставки, берётся ставка рабочего центра, и это влияет на стоимость готового товара.

## 9. Вопросы для самопроверки

1. Где в Odoo 19 выбирается режим Periodic (at closing) или Perpetual (at invoicing) для компании?
   - A) Inventory ‣ Configuration ‣ Settings, секция Valuation
   - B) Accounting ‣ Configuration ‣ Settings, секция Inventory Valuation (с возможностью переопределить на категории товара)
   - C) Только на форме товара, вкладка Inventory
   - D) На форме склада (Warehouse)
2. Товар (AVCO): на складе 20 шт. по \$10. Принято 30 шт. по \$14. Затем отгружено 25 шт. Какова стоимость отгрузки?
   - A) 270
   - B) 310
   - C) 325
   - D) 350
3. Те же данные, но метод FIFO. Какова стоимость остатка (25 шт.) после отгрузки?
   - A) 250
   - B) 310
   - C) 325
   - D) 350
4. Какие утверждения о landed costs верны? (несколько ответов)
   - A) Товар-услуга для landed cost должен иметь Product Type = Service и флажок Is a Landed Cost
   - B) Landed costs можно применять к товарам с Standard Price
   - C) В поле Transfers можно выбрать только проведённые трансферы
   - D) Проведённый landed cost можно отменить кнопкой Cancel
5. Приёмка: 10 стульев по \$20 (\$200) и 5 столов по \$80 (\$400). Фрахт \$150, Split Method = By Current Cost. Сколько фрахта достанется столам?
   - A) 50
   - B) 75
   - C) 100
   - D) 120
6. Сценарий (ответ текстом). Компания в Беларуси/Европе работает на Periodic (at closing) с методом FIFO. В декабре принято 200 шт. товара по \$10 по заказу закупки, счёт поставщика придёт в январе. Ещё оплачен фрахт \$200, который нужно включить в стоимость партии. Опиши для Odoo 19: что настроить в Accounting и Inventory, как оформить landed cost, какое влияние на Inventory и на бухгалтерию будет у приёмки, у landed cost и у закрытия декабря, и как закрыть период.

## Документация

- [Valuation cheat sheet](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/inventory_valuation/cheat_sheet.html) · [Valuation of stock movements and inventory operations](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/inventory_valuation/operations_valuation.html) · [Landed costs](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/inventory_valuation/landed_costs.html) · [Valuation by lots/serial numbers](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/inventory_valuation/valuation_by_lots.html)
- [Inventory valuation (Accounting)](https://www.odoo.com/documentation/19.0/applications/finance/accounting/get_started/inventory_valuation.html)
- [Odoo 19 release notes](https://www.odoo.com/odoo-19-release-notes) (Inventory: Inventory valuation)
- Исходники 19.0: [stock\_account/models/product.py](https://github.com/odoo/odoo/blob/19.0/addons/stock_account/models/product.py) (cost\_method, valuation: periodic / real\_time) · [stock\_landed\_costs/models/stock\_landed\_cost.py](https://github.com/odoo/odoo/blob/19.0/addons/stock_landed_costs/models/stock_landed_cost.py) (SPLIT\_METHOD, button\_validate, get\_valuation\_lines)

Следующий урок: [План счетов, типы счетов, журналы](/directions/odoo-functional/lessons/accounting-chart-of-accounts-journals/).
