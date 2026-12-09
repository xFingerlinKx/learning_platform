---
title: 'Продукты: типы, категории, атрибуты и варианты'
slug: products-types-categories-variants
direction: odoo-functional
module: basics
order: 60
level: basic
kind: lesson
est_minutes: 14
summary: 'Продукты: типы (товар, услуга, комбо), категории, атрибуты и варианты. Модуль «Основы и общие настройки», подготовка к Odoo 19 Functional Certification.'
outcomes:
- Продукт — фундамент почти всех приложений
- Продаётся или закупается
- 'Product Type: Goods, Service, Combo'
- Категории продуктов
prerequisites: []
tags:
- basics
- configuration
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Product type (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/configure/type.html
- title: Product variants (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/products/variants.html
- title: POS products, categories and combos (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/point_of_sale/products.html
- title: Removal strategies (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/removal_strategies.html
- title: Inventory valuation in Accounting (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/finance/accounting/get_started/inventory_valuation.html
- title: Import products (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/products/import.html
- title: Odoo 19 release notes
  url: https://www.odoo.com/odoo-19-release-notes
status: published
updated: 2026-12-09
lang: ru
---

## 1. Продукт — фундамент почти всех приложений

Продукт в Odoo — это и товар, и услуга. Одна карточка используется в Sales, Purchase, Inventory, Manufacturing, POS, eCommerce и Accounting. Несколько полей на форме определяют, **как продукт выставляется в счёт и учитывается на складе**, поэтому их нужно выбирать осознанно.

Форма продукта открывается из разных приложений, например *Inventory ‣ Products ‣ Products* или *Sales ‣ Products ‣ Products* → *New*.

```javascript
Шаблон продукта (Product)     →  product.template
Вариант (T-shirt: Blue, S)    →  product.product
Атрибут (Color) и значение    →  product.attribute / product.attribute.value
Категория продукта            →  product.category (иерархия All / ...)
```

*Для разработчика* модели знакомы, но на экзамене проверяют последствия настроек в интерфейсе: что появится на форме, что сможет склад, когда клиенту выставят счёт.

## 2. Продаётся или закупается

Вверху формы два флажка:

- **Sales** — продукт можно продавать клиентам (готовая продукция).
- **Purchase** — продукт можно закупать (сырьё, товары для перепродажи).

Магазин, который закупает джинсовые куртки и перепродаёт их, отмечает оба флажка. Если же он сам шьёт куртки, у ткани и ниток только *Purchase*, а у сшитой куртки только *Sales*.

## 3. Product Type: Goods, Service, Combo

Поле **Product Type** на вкладке *General Information*. Его выбор влияет на операции в других приложениях.

| Тип | Что это | Пример |
| --- | --- | --- |
| Goods | Материальный товар | от гамбургера до дома |
| Service | Нематериальная услуга | ремонт, стрижка, поддержка колл-центра |
| Combo | Набор товаров и/или услуг | новая машина + замена масла |

> Правило для экзамена: услуги нельзя отслеживать в Inventory, у них нет остатков.

### Что появляется у Goods

- **Invoicing Policy** — когда выставлять счёт клиенту. Поле видно, только если отмечен флажок Sales и установлено приложение Sales:
  - *Ordered quantities* — счёт по подтверждению заказа;
  - *Delivered quantities* — счёт после выполнения доставки.
- **Track Inventory** — флажок: вести ли остатки этого товара.
- Вкладка **Inventory**: маршруты закупки и производства, вес, срок поставки клиенту.
- **Smart buttons**: часть появляется для Goods, часть — только при включённом Track Inventory (например, *Forecasted Report*).

### Track Inventory: отслеживаемый или нет

Если флажок **Track Inventory** включён, появляется выбор способа учёта: **By Unique Serial Number**, **By Lots** или **By Quantity**.

Неотслеживаемые товары (non-inventory) расходуются быстро, и точный остаток не нужен: канцелярия, упаковка, мелочь для производства. Odoo считает их всегда доступными.

| Операция | Отслеживаемый | Неотслеживаемый |
| --- | --- | --- |
| On-hand и прогнозный остаток | Да | Нет |
| Правила дозаказа (reordering rules) | Да | Нет |
| Инвентаризация (adjustments) | Да | Нет |
| Оценка запасов (valuation) | Да | Нет |
| Лоты и серийные номера | Да | Нет |
| Складские отчёты | Да | Нет |
| Закупка в RFQ/PO | Да | Да |
| Правила размещения (putaway) | Да | Да |
| BoM, производство, субподряд, кит | Да | Да |
| Перемещения (transfers), упаковка в пакеты | Да | Да |

- Прогноз: `forecasted = on hand + incoming - outgoing`. На кнопке *Forecasted Report* остаток в наличии — фиолетовым в первой строке, прогноз — синим во второй.
- Неотслеживаемый товар можно закупить, но при проверке приёмки (*WH/IN*) его остаток **не меняется**.
- Включай Track Inventory, если нужны остатки по местоположениям, оценка запасов, лоты/серии или правила дозаказа.

### Combo

Комбо-продукт — это набор, который продаётся как одна позиция. Он состоит из **Combo Choices** (групп выбора), в каждой несколько товаров; покупатель выбирает один или несколько товаров из каждой группы. Пример: бургер-меню = бургер + напиток + картофель.

- Группы выбора: *Point of Sale ‣ Products ‣ Combo Choices* → *New*. Поля: имя, **Maximum items** (сколько можно выбрать), **Includes items** (сколько входит в цену), *Company* (пусто = для всех компаний), список товаров; у товара можно задать **Extra Price**.
- **Combo Price** — цена за каждый дополнительный товар сверх включённых; считается автоматически по самому дешёвому товару группы.
- Сам продукт: *Product Type* = **Combo**, выбрать Combo Choices, задать *Sales Price*.
- Итог = Sales Price + Combo Price за дополнительные товары + Extra Price выбранных товаров.

> Пример из документации: Office Combo за 300 €, второй стул +35 € (Combo Price), кожаное кресло +100 € (Extra Price) → 435 €.

## 4. Категории продуктов

*Inventory ‣ Configuration ‣ Categories*. Категории образуют иерархию с корнем **All** (например, `All / drinks`), а продукт указывает свою категорию на форме. Категория — это не просто папка: на ней задаются правила, которые действуют на все её продукты.

- **Force Removal Strategy** — стратегия изъятия (FIFO, LIFO, FEFO и т. д.). Если стратегия задана и на местоположении, и на категории, **приоритет у категории**. Если не задана нигде — FIFO.
- **Учёт и оценка запасов**: в Odoo 19 метод оценки (*Perpetual (at invoicing)* / *Periodic (at closing)*) и метод себестоимости (*Standard Price*, *FIFO*, *AVCO*) задаются на уровне компании в *Accounting ‣ Configuration ‣ Settings*, раздел *Inventory Valuation*. На форме категории их, как и счета по умолчанию, можно **переопределить**.
- **Putaway rules** можно задать на продукт или на категорию (*Inventory ‣ Configuration ‣ Putaway Rules*).
- **POS-категории** — отдельная сущность: *Point of Sale ‣ Configuration ‣ PoS Product Categories*. Они только группируют кнопки на кассе. Если POS-категории используются, продукт без POS-категории **не появится** на кассе.

> Не путай: категория продукта (product category) управляет учётом и складом; POS-категория — только навигацией на кассе; категория eCommerce — витриной сайта.

## 5. Атрибуты и варианты

**Шаблон** — это продукт «Футболка», **вариант** — «Футболка: Blue, S». **Атрибуты** — Color и Size, **значения** — Blue, S. 4 цвета × 5 размеров = 20 вариантов, и у каждого свой остаток, продажи и т. п.

1. Включить: *Sales ‣ Configuration ‣ Settings* → раздел *Product Catalog* → **Variants** → *Save*.
2. Атрибуты: *Sales ‣ Configuration ‣ Attributes* → *New*. Порядок атрибутов в списке = порядок в конфигураторе продукта, на кассе и в магазине.

### Поля атрибута

- **Display Type** — как показываются значения (сайт, POS, Product Configurator): *Pills* (кнопки), *Color* (цветные кружки), *Radio*, *Select* (выпадающий список), *Image*, *Multi-checkbox* (можно выбрать несколько, например добавки к еде).
- **Variant Creation** — когда создаются варианты:
  - *Instantly* — все комбинации сразу, как только атрибуты и значения добавлены в шаблон;
  - *Dynamically* — вариант создаётся, только когда эта комбинация добавлена в заказ продажи;
  - *Never* — варианты не создаются, атрибут только информационный.
- **eCommerce Filter Visibility** — *Visible* или *Hidden* для покупателей на сайте; **eCommerce Category** — группировка атрибутов.
- Вкладка **Attribute Values**: значения, флажок **Is custom value** (клиент вводит свою спецификацию), цвет для типа Color (можно картинку-узор).

::: warning
Если Display Type = **Multi-checkbox**, Variant Creation обязан быть **Never**. После того как атрибут добавлен в продукт, его режим Variant Creation **изменить нельзя**.
:::

### Варианты на форме продукта

- Вкладка **Attributes & Variants** → *Add a line* → атрибут и значения (атрибут можно создать прямо здесь через Create / Create and edit…). Число значений не ограничено.
- Кнопка **Configure** у строки атрибута → значения с **Value Price Extra** (надбавка к цене продажи) и полем **Exclude for** — исключить значение для определённых шаблонов или значений (например, размер XXL не бывает в красном).
- Smart button **Variants** показывает, сколько вариантов у шаблона. Все варианты: *Sales ‣ Products ‣ Product Variants*.

### Что у каждого варианта своё

- **Штрихкод**/SKU — на варианте, а не на шаблоне.
- **Цена** = цена шаблона + надбавки значений. Шаблон 20 $, красный +3 $ → красная футболка 23 \$. Правила прайс-листа можно задать на шаблон или на вариант.
- **Остатки** считаются по каждому варианту; на шаблоне видна сумма.
- **Картинка** — своя у варианта; **одна BoM** может обслуживать несколько вариантов.
- Изменения шаблона автоматически применяются ко всем вариантам.

### Удаление или добавление атрибута

- Варианты, которые **ни разу не были в заказах**, удаляются и создаются заново (их индивидуальные настройки теряются).
- Варианты, которые **уже использовались в заказах**, архивируются. Найти: Product Variants → фильтр *Archived*.

## 6. Что изменилось в Odoo 19

- **Импорт вариантов**: при импорте продуктов можно описать вариант на каждой строке с его данными: значения атрибутов, себестоимость, остаток и др. В *Action ‣ Import records* есть шаблон *Import Template for Products*.
- **Права на продукты** по умолчанию вынесены в отдельную группу (Product access rights), а не входят в другие группы.
- **Блокирующие сообщения** для продуктов и контактов убраны: только предупреждения вверху экрана.
- Массовое редактирование числовых полей в списке операторами `+=`, `-=`, `*=`, `/=`: выделить продукты и ввести `*=1.1` — цены вырастут на 10%.
- eCommerce: тип отображения атрибута **Image**, превью вариантов на карточках `/shop`, улучшенные конфигураторы продукта и комбо.
- Метод оценки и себестоимости — в настройках учёта компании, с переопределением на категории; поле *Down payment Account* перенесено с категории продукта в настройки учёта.

## 7. Сценарий от начала до конца

Кофейня «Зерно» в Минске продаёт кофе навынос, футболки с логотипом и ланч-комбо, а также делает выездной кофе-кейтеринг.

1. **Зерно для эспрессо** (закупается и продаётся в пачках): флажки Sales и Purchase, *Goods*, Track Inventory = *By Lots* (партии обжарки), Invoicing Policy = *Delivered quantities*. Категория `All / Кофе`, на ней Force Removal Strategy = FEFO — первыми уходят пачки с ближайшим сроком.
2. **Стаканчики**: только Purchase, Goods, Track Inventory **выключен**. Их можно закупать, но остаток не ведётся, и правила дозаказа для них не работают.
3. **Кейтеринг «Кофе-брейк»**: Sales, *Service*, Invoicing Policy = *Ordered quantities* — счёт сразу после подтверждения заказа.
4. **Футболка с логотипом**: включаем Variants в настройках Sales. Атрибут Color (Display Type *Color*, Instantly) — черная, белая, бордовая; Size (*Pills*, Instantly) — S, M, L, XL. Получаем 12 вариантов. Бордовая дороже: Value Price Extra +5 BYN. Размер XL не шьют в белом — *Exclude for*. У каждого варианта свой штрихкод.
5. **Гравировка имени** на футболке: атрибут со значением *Is custom value* и Variant Creation = *Never* — отдельные складские варианты не нужны.
6. **Ланч-комбо** 15 BYN: Combo Choice «Напиток» (кофе, чай, лимонад; Maximum items 1, Includes items 1, у латте Extra Price +2 BYN) и «Выпечка» (круассан, маффин). Продукт с Product Type = *Combo*, Sales Price 15 BYN. Латте + круассан = 17 BYN.
7. **Через полгода** отказываются от бордового цвета: проданные бордовые варианты архивируются, непроданные удаляются.

## 8. Вопросы в стиле сертификации

1. Компания закупает упаковочную плёнку, точное количество которой считать не нужно. Как настроить продукт? A) Service B) Goods без Track Inventory C) Goods с Track Inventory By Quantity D) Combo
2. Для какого товара Odoo позволяет создать правило дозаказа (reordering rule)? A) Для любого товара B) Только для Goods с включённым Track Inventory C) Для Goods и Service D) Для любого продукта с флажком Purchase
3. У атрибута Display Type = Multi-checkbox. Какой режим Variant Creation нужно выбрать? A) Instantly B) Dynamically C) Never D) Любой
4. На категории продукта Force Removal Strategy = FEFO, а на местоположении Removal Strategy = LIFO. Какая стратегия применится при изъятии из этого местоположения? A) LIFO B) FEFO C) FIFO как стратегия по умолчанию D) Odoo выдаст ошибку
5. Шаблон «Футболка» стоит 20 $, у значения Red Value Price Extra = 3 $, у значения XL — 2 $. Сколько стоит вариант «Red, XL» по публичной цене? A) 20 $ B) 23 $ C) 25 $ D) 22 \$
6. Сценарий: у куртки атрибуты Size (3 значения), Color (3) и Material (3). Часть вариантов уже продана. Компания удаляет атрибут Material. Сколько вариантов останется активными и что произойдёт с проданными и непроданными старыми вариантами? Где найти старые?

## Документация

- [Product type (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/configure/type.html)
- [Product variants (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/products/variants.html)
- [POS products, categories and combos (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/point_of_sale/products.html)
- [Removal strategies (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/removal_strategies.html)
- [Inventory valuation in Accounting (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/finance/accounting/get_started/inventory_valuation.html)
- [Import products (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/products/import.html)
- [Odoo 19 release notes](https://www.odoo.com/odoo-19-release-notes)
