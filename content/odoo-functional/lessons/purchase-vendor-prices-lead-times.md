---
title: Цены поставщиков, сроки поставки, минимальные количества
slug: purchase-vendor-prices-lead-times
direction: odoo-functional
module: purchase
order: 20
level: intermediate
kind: lesson
est_minutes: 15
summary: Цены поставщиков, сроки поставки, минимальные количества. Модуль «Закупки (Purchase)», подготовка к Odoo 19 Functional Certification.
outcomes:
- Где заводить цены поставщиков
- Как Odoo выбирает строку прайса (самое важное)
- Автоматическое пополнение прайса при подтверждении
- 'Сроки: Lead Time, Days to Purchase и даты RFQ'
prerequisites: []
tags:
- purchase
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Import vendor pricelist (Purchase, Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/products/pricelist.html
- title: Lead times — Purchase lead times (Inventory, Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment/lead_times.html
- title: Requests for quotation (Purchase, Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/rfq.html
- title: Reordering rules (Purchase, Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/products/reordering.html
- title: Odoo 19 Release Notes — Purchase
  url: https://www.odoo.com/odoo-19-release-notes
status: published
updated: 2026-12-09
lang: ru
---

## 1. Зачем этот урок

В уроке 4.1 мы разобрали жизненный цикл RFQ → PO. Сегодня разберём, **откуда в строке заказа берутся цена, количество и дата поставки**. Их подставляет **прайс-лист поставщика** (vendor pricelist). Это не тот прайс-лист продаж из урока 1.8, а отдельная таблица `product.supplierinfo`: строки «поставщик × продукт».

- **Цены поставщиков**: где их заводить, как Odoo выбирает строку, скидка, валюта, единица измерения, сроки действия.
- **Минимальные количества**: ценовые ступени («от 50 шт. дешевле»), подсказка количества в RFQ.
- **Сроки поставки**: Vendor Lead Time и Days to Purchase, как из них считаются Order Deadline и Expected Arrival.

> Главная мысль урока: строка прайса поставщика срабатывает, только если совпали **поставщик**, **количество ≥ Quantity**, **дата в пределах Validity** и **вариант**. Из подошедших строк берётся самая дешёвая с учётом скидки. Если ничего не подошло, цена = **Cost** продукта. **Expected Arrival = Order Deadline + Lead Time**.

## 2. Термины

- **Vendor pricelist** (прайс-лист поставщика) — строка «у этого поставщика этот продукт стоит столько-то от такого-то количества». Модель `product.supplierinfo`.
- **Quantity** (минимальное количество, `min_qty`) — с какого количества действует цена строки. 0 или 1 означает «с любого количества».
- **Lead Time** (срок поставки поставщика, `delay`) — дни от подтверждения PO до прихода товара на склад. По умолчанию 1.
- **Days to Purchase** — дни, за которые поставщик рассматривает и подтверждает RFQ. Это настройка компании, а не поставщика.
- **Order Deadline** (`date_order`) — последний день подтвердить RFQ. **Expected Arrival** (`date_planned`) — ожидаемая дата прихода.

## 3. Где заводить цены поставщиков

**Способ 1. Карточка продукта.** *Purchase ‣ Products ‣ Products* → продукт → вкладка **Purchase** → **Add a line**. Колонки по умолчанию:

- **Vendor** — поставщик (единственное обязательное поле).
- **Quantity** — минимальное количество для этой цены.
- **Unit** — единица закупки (видна с настройкой Units of Measure & Packagings, урок 1.7). Количество и цена строки задаются в этой единице.
- **Unit Price** и **Currency** (валюта видна в мультивалютной базе). Цена в валюте поставщика при подстановке в PO пересчитывается в валюту заказа по курсу.
- **Lead Time** — срок поставки в днях.

Через иконку настройки колонок можно включить скрытые колонки: **Vendor Product Name**, **Vendor Product Code**, **Start Date**/**End Date**, **Discount (%)**, **Company**. Если у продукта несколько вариантов, появляется колонка **Product Variant**. Пустой вариант значит, что цена действует для всех вариантов.

**Способ 2. Общий список.** *Purchase ‣ Configuration ‣ Vendor Pricelists* → **New**. Форма разбита на группы:

- **Vendor**: Vendor, Vendor Product Name, Vendor Product Code, Lead Time (… days).
- **Pricelist**: Product, Product Variant, Quantity + Unit, Unit Price + валюта, **Validity** (дата начала *to* дата окончания), Discount, Company.

**Способ 3. Импорт.** В том же меню: выделить строки → **Actions ‣ Export** → поправить файл → значок шестерёнки → **Import records**. Чтобы **обновить** существующие строки, а не создать дубли, в экспорте нужна галочка **I want to update data (import-compatible export)** и колонка **External ID**. Без External ID импорт создаст новые записи: у продукта окажется две строки одного поставщика со старой и новой ценой.

> Vendor Product Name / Code печатаются в RFQ вместо твоего внутреннего названия, и поставщик видит свой артикул. Пустые поля означают «использовать внутреннее название».

В списке Vendor Pricelists есть фильтры **Active** и **Archived**. Они смотрят на **End Date**: «Archived» — это просто строки с истёкшим сроком действия, а не архивированные записи. Группировки: **Product**, **Vendor**.

## 4. Как Odoo выбирает строку прайса (самое важное)

Когда ты добавляешь продукт в RFQ или меняешь в строке количество или единицу (а также поставщика заказа), Odoo заново ищет подходящую строку. Просто сдвинуть Order Deadline у уже заполненной строки мало: цена пересчитается при следующем изменении количества. Логика из исходников 19.0 (`product.product._select_seller`):

```text
1. Отфильтровать строки продукта:
   - компания строки пустая или текущая; поставщик не архивирован;
   - Vendor = поставщик RFQ (или его родительская компания);
   - Start Date ≤ дата Order Deadline ≤ End Date (пустые даты = без ограничения);
   - количество строки RFQ (в единице строки прайса) ≥ Quantity;
   - Product Variant пустой или совпадает.
2. Упорядочить: sequence (порядок перетаскиванием), потом Quantity по убыванию, потом цена.
3. Взять строки первого поставщика в этом порядке и выбрать самую дешёвую
   по цене со скидкой (Unit Price × (1 − Discount%), в валюте компании).
```

Что Odoo пишет в строку RFQ:

- **Unit Price** = Unit Price строки прайса, пересчитанный в валюту PO и в единицу строки PO. **Discount (%)** = скидка строки прайса.
- **Expected Arrival** = Order Deadline + Lead Time строки прайса.
- **Description** = \[Vendor Product Code\] Vendor Product Name, если они заполнены.

::: warning
**Если ни одна строка не подошла** (например, заказываешь 40 шт., а единственная строка поставщика — «от 50 шт.»), Odoo ставит **Unit Price = Cost** продукта, **Discount = 0**, а **Expected Arrival = Order Deadline** (+0 дней). Odoo не выдаёт ошибку, не отказывает и не берёт ближайшую ступень.
:::

**Подсказка количества.** При выборе продукта Odoo ставит в **Quantity** наименьшее минимальное количество этого поставщика (среди строк, действующих на дату заказа) и его единицу. Если строк нет, ставит 1. Если у поставщика есть строки «от 1» и «от 50», подставится 1.

**Ручная цена (новое в 19, «Unit price smart update»).** Если закупщик вручную исправил Unit Price в строке, Odoo больше не пересчитывает её при изменении количества или даты: ручная цена сохраняется. В 18 при смене количества цена перезаписывалась из прайса.

## 5. Автоматическое пополнение прайса при подтверждении

При **Confirm Order** Odoo проверяет каждую строку. Если поставщика PO (или его родительской компании) ещё нет в списке поставщиков продукта, а у продукта не больше 10 поставщиков, Odoo **сам добавляет строку прайса**:

- Vendor = поставщик PO (если в PO выбран контакт компании, то сама компания);
- Quantity = 1, Unit Price = цена из PO (в единице продукта), Discount = скидка строки, валюта = валюта PO;
- **Lead Time = 0**, новая строка встаёт в конец списка (sequence = максимальный + 1).

Если поставщик уже есть у продукта (хотя бы одной строкой), новая строка **не** создаётся и старая цена **не** обновляется. Новую цену меняют вручную или импортом.

## 6. Сроки: Lead Time, Days to Purchase и даты RFQ

| Срок | Где задаётся | На что влияет |
| --- | --- | --- |
| **Lead Time** поставщика | строка прайса (вкладка Purchase продукта) | Expected Arrival в RFQ/PO и окно планирования пополнения |
| **Days to Purchase** | *Inventory ‣ Configuration ‣ Settings* → раздел **Advanced Scheduling** (для каждой компании) | только пополнение через pull-правила (правила дозаказа, MTO): сдвигает Order Deadline раньше. Интервал Order Deadline → Expected Arrival не меняет |

```text
Пример из документации (сегодня 21 апреля):
Lead Time = 1 день, Days to Purchase = 2 дня
Order Deadline   = сегодня + 2 = 23 апреля
Expected Arrival = Order Deadline + 1 = 24 апреля
```

Как пополнение (урок 4.5 и модуль 5) выбирает поставщика, если поставщик заранее не задан:

- Odoo берёт **первого поставщика по порядку** (sequence) среди строк, подходящих по дате и количеству. Это не обязательно самый дешёвый поставщик. Документация: «The default vendor and lead time selected is the entry at the top of the list».
- Чтобы назначить основного поставщика, перетащи его строку наверх за ручку.
- Если поставщиков у продукта нет совсем, в отчёте прогноза срок пополнения получает +365 дней с пометкой «No Vendor Found». Правило дозаказа тогда выдаёт ошибку «There is no matching vendor price to generate the purchase order…».

> Lead time считается в **календарных** днях: выходные и праздники не учитываются.

Остальные даты RFQ (Order Deadline → Late, галочка Ask confirmation) разобраны в уроке 4.1. Напоминание о приёмке (Receipt Reminder) настраивается в карточке поставщика.

## 7. Сценарий от начала до конца: «ОфисКомфорт»

Компания «ОфисКомфорт» (валюта USD) закупает кресло **Ergo Chair**, Cost = 80 USD. Сегодня 26.11.2026.

**Шаг 1. Прайс.** На вкладке Purchase кресла заводим строки (включили колонки Discount и Start/End Date):

| # | Vendor | Quantity | Unit Price | Validity | Lead Time |
| --- | --- | --- | --- | --- | --- |
| 1 | Wood Corner | 1 | 100 | — | 10 |
| 2 | Wood Corner | 50 | 90 | — | 10 |
| 3 | Wood Corner | 100 | 88 | 01.12–31.12.2026 | 10 |
| 4 | Azure Interior | 1 | 95 | — | 3 |

**Шаг 2. RFQ для Wood Corner.** *Purchase ‣ Orders ‣ Requests for Quotation ‣ New*, Vendor = Wood Corner, добавляем Ergo Chair → Quantity = **1** (наименьшая ступень), Unit Price = **100**, Expected Arrival = Order Deadline + 10 дней.

**Шаг 3. Ступени.** Quantity = 40 → цена 100 (до ступени 50 не дотянули). Quantity = 120 → **90**: строка 3 на дату Order Deadline (26.11) ещё не действует. Ставим Order Deadline = 02.12.2026 и снова вводим количество 120 → **88**: теперь подходят строки 1–3, и самая дешёвая — 88.

**Шаг 4. Ручная цена.** Поставщик по телефону дал 86. Вписываем 86 вручную и меняем количество на 130: в Odoo 19 цена остаётся **86**. Подтверждаем: Wood Corner уже есть у продукта, поэтому прайс не меняется.

**Шаг 5. Новый поставщик.** Срочно нужны 5 кресел у «Gemini Furniture», которого нет в прайсе. В RFQ Unit Price = **80** (Cost), Expected Arrival = Order Deadline. Договорились на 92, вписали и подтвердили → у кресла появилась строка 5: Gemini Furniture, Quantity 1, 92 USD, **Lead Time 0**, в конце списка. Lead Time 0 стоит сразу исправить, иначе планирование будет неверным.

**Шаг 6. Пополнение.** В Inventory ставим Days to Purchase = 2. Правило дозаказа без указанного поставщика выберет **Wood Corner** (первый по порядку), хотя у Azure Interior срок короче. Чтобы основным стал Azure Interior, перетаскиваем его строку наверх.

## 8. Что изменилось в Odoo 19 по теме

- **Ручная цена не перетирается** (Unit price smart update): после ручной правки Unit Price строки PO больше не пересчитывается автоматически.
- **Единицы и упаковки объединены**, категорий UoM больше нет (урок 1.7). В строке прайса **Unit** может быть любой единицей или упаковкой продукта (например, «Коробка из 12»). Технически поле теперь называется `product_uom_id`, раньше было `product_uom`.
- **Каталог закупки** (кнопка Catalog в RFQ): если единица закупки отличается от единицы продукта, рядом с ценой в единице закупки показана стоимость в единице продукта. Каталог также предлагает количества по прогнозу (урок 4.5).
- **Группировка RFQ по поставщику**: в карточке поставщика можно задать, как объединять RFQ, созданные пополнением, по ожидаемой дате прихода (урок 4.5).

## 9. Технический взгляд (для разработчика)

```py
# product.supplierinfo — ключевые поля
partner_id, product_tmpl_id, product_id  # пустой product_id = все варианты
min_qty, product_uom_id, price, discount, currency_id
date_start, date_end, delay (default=1), sequence, company_id
# _order = 'sequence, min_qty DESC, price, id'

# purchase.order.line
selected_seller_id  # compute: product._select_seller(partner, qty, date_order, uom)
# нет seller → price_unit = standard_price, discount = 0
# technical_price_unit != price_unit → ручная цена, пересчёт пропускается
date_planned = date_order + seller.delay

# purchase.order.button_confirm → _add_supplier_to_product()
# stock.rule._get_lead_days (purchase_stock): + seller.delay + company.days_to_purchase
```

## 10. Вопросы для самопроверки

1. У продукта есть строки поставщика Wood Corner: «Quantity 1 → 100» и «Quantity 50 → 90». Ты создаёшь RFQ на 40 единиц у Wood Corner. Какая Unit Price подставится?  
   A) 90, потому что берётся самая дешёвая цена поставщика  
   B) 100  
   C) Cost продукта  
   D) Odoo выдаст предупреждение о минимальном количестве и не подставит цену
2. Где настраивается Days to Purchase и на что влияет?  
   A) В строке прайса поставщика; сдвигает Expected Arrival  
   B) Purchase ‣ Configuration ‣ Settings; влияет на все RFQ, включая ручные  
   C) Inventory ‣ Configuration ‣ Settings (Advanced Scheduling); влияет только на пополнение через pull-правила и не меняет интервал Order Deadline → Expected Arrival  
   D) В карточке поставщика; это срок напоминания о приёмке
3. Сценарий: закупщик создаёт RFQ у поставщика, которого нет в прайсе продукта, вручную ставит цену 47 и подтверждает заказ. Что появится на вкладке Purchase продукта? Назови значения Quantity, Unit Price и Lead Time. Что изменится, если этот поставщик уже был в списке со старой ценой 50?
4. В Odoo 19 закупщик вручную изменил Unit Price строки с 90 на 80, а затем увеличил количество с 10 до 60 (у поставщика есть ступень «от 50 → 85»). Какая цена будет в строке?  
   A) 85: ступень прайса всегда побеждает  
   B) 80  
   C) 90  
   D) Cost продукта
5. Сценарий: у продукта две строки — поставщик A (верхняя в списке, 100 USD, Lead Time 10) и поставщик B (вторая, 95 USD, Lead Time 3). Правило дозаказа не указывает поставщика. Кого выберет Odoo при пополнении и почему? Что нужно сделать, чтобы закупать у B?
6. У строки прайса End Date = 30.11.2026. Сегодня 26.11.2026. Ты создаёшь RFQ, сначала ставишь Order Deadline = 03.12.2026, потом добавляешь продукт. Применится ли цена этой строки?  
   A) Да, потому что сегодня срок действия ещё не истёк  
   B) Нет: Odoo проверяет срок действия по дате Order Deadline  
   C) Да, но только если включена Purchase Agreements  
   D) Нет: строки с датами работают только в бланкетных заказах

## Документация

- [Import vendor pricelist (Purchase, Odoo 19)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/products/pricelist.html)
- [Lead times — Purchase lead times (Inventory, Odoo 19)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/warehouses_storage/replenishment/lead_times.html)
- [Requests for quotation (Purchase, Odoo 19)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/rfq.html)
- [Reordering rules (Purchase, Odoo 19)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/products/reordering.html)
- [Odoo 19 Release Notes — Purchase](https://www.odoo.com/odoo-19-release-notes)
- Исходники 19.0: [product\_supplierinfo.py](https://github.com/odoo/odoo/blob/19.0/addons/product/models/product_supplierinfo.py) · [product\_product.py (\_select\_seller)](https://github.com/odoo/odoo/blob/19.0/addons/product/models/product_product.py) · [purchase\_order\_line.py](https://github.com/odoo/odoo/blob/19.0/addons/purchase/models/purchase_order_line.py) · [stock\_rule.py (purchase\_stock)](https://github.com/odoo/odoo/blob/19.0/addons/purchase_stock/models/stock_rule.py)
