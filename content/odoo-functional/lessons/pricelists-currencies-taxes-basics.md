---
title: Прайс-листы, валюты и основы налогов
slug: pricelists-currencies-taxes-basics
direction: odoo-functional
module: basics
order: 80
level: basic
kind: lesson
est_minutes: 14
summary: 'Прайс-листы, правила цен, валюты; основы налогов: процент, фикс., включено в цену. Модуль «Основы и общие настройки», подготовка к Odoo 19 Functional Certification.'
outcomes:
- Откуда берётся цена на строке заказа
- Включение прайс-листов
- Форма прайс-листа
- Правило цены (Price Rule)
prerequisites: []
tags:
- basics
- configuration
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Pricelists (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/prices/pricing.html
- title: Foreign currencies (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/prices/currencies.html
- title: Discounts (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/prices/discounts.html
- title: Taxes (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/finance/accounting/taxes.html
- title: Tax computation (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/finance/accounting/taxes/tax_computation.html
- title: B2B and B2C pricing (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/finance/accounting/taxes/B2B_B2C.html
- title: Odoo 19 release notes
  url: https://www.odoo.com/odoo-19-release-notes
status: published
updated: 2026-12-09
lang: ru
---

## 1. Откуда берётся цена на строке заказа

Когда продавец добавляет продукт в котировку, Odoo подставляет цену не «из воздуха», а по цепочке:

1. **Sales Price** на форме продукта — базовая (публичная) цена в основной валюте компании.
2. **Прайс-лист** котировки (если функция включена) — может заменить эту цену: скидка, формула, фиксированная цена, другая валюта.
3. **Налоги** строки (из поля *Sales Taxes* продукта, с учётом фискальной позиции) — добавляются сверху или «сидят» внутри цены.
4. Ручная скидка **Disc.%** на строке (если включена настройка Discounts).

> Главная мысль урока: прайс-лист только **предлагает** цену. Продавец всегда может её переписать на строке заказа. Налог считается от итоговой цены строки.

## 2. Включение прайс-листов

*Sales ‣ Configuration ‣ Settings* → раздел *Pricing* → флажок **Pricelists** → *Save*. После этого появляется меню *Sales ‣ Products ‣ Pricelists* (и ссылка *Pricelists* под настройкой).

- При включении Odoo активирует (или создаёт) прайс-лист по умолчанию для компании.
- При **выключении** Odoo предупреждает и **архивирует все активные прайс-листы**.
- Рядом в том же разделе — настройка **Discounts** (колонка *Disc.%* на строках и кнопка *Discount* внизу заказа). Она понадобится, чтобы клиент видел скидку прайс-листа как скидку.

## 3. Форма прайс-листа

*Sales ‣ Products ‣ Pricelists* → *New*:

- **Название** и **Currency** — валюта, в которой прайс-лист выдаёт цены. От неё зависит валюта котировки.
- **Company** — в мультикомпании; пусто = прайс-лист доступен всем компаниям.
- **Country Groups** — страны, для которых прайс-лист выбирается автоматически.
- **Selectable** (колонка в списке) — касается только eCommerce: посетитель сайта может сам выбрать этот прайс-лист.
- Вкладки: **Price Rules**; с приложениями Subscriptions и Rental — ещё **Recurring Prices** и **Rental rules**.

::: warning
**Default pricelist** — первый (сверху вниз в списке *Pricelists*) прайс-лист **без Country Group**. Порядок меняется перетаскиванием. Если на котировке прайс-лист не задан, применяется именно он.
:::

## 4. Правило цены (Price Rule)

На вкладке *Price Rules* → *Add a line*. Поля правила:

- **Apply On** — *All Products*, *Product Category*, *Product* или *Product Variant*. Правило на категорию действует и на её подкатегории.
- **Price Type**:
  - **Discount** — процент от Sales Price. Отрицательный процент = наценка.
  - **Formula** — расчёт от базы **Based on**: *Sales Price*, *Cost* или *Other Pricelist* (цепочка прайс-листов). Поля: *Discount* (для базы Cost вместо него *Markup*), *Round off to*, *Extra Fee*, а также *Min. Price Margin / Max. Price Margin* (ограничение маржи над базой).
  - **Fixed Price** — конкретная цена.
- **Min. Quantity** — правило срабатывает, только если количество ≥ этого числа (в основной единице продукта — помнишь урок 1.7).
- **Validity** (Start Date / End Date) — период действия; пусто = всегда.

Порядок расчёта формулы (из кода Odoo 19):

```javascript
price = base * (1 - discount/100)        # Discount (или +Markup для Cost)
price = round(price, multiple=Round off) # округление ДО кратного
price = price + Extra Fee                # надбавка/вычет ПОСЛЕ округления
price = max(price, base + Min. Margin)   # если задана мин. маржа
price = min(price, base + Max. Margin)   # если задана макс. маржа
```

Классика из документации: цены «на 9,99» = *Round off to* 10 и *Extra Fee* −0,01. Пример: 50 × 0,8 = 40 → 40 → 39,99.

### Какое правило победит

Odoo перебирает правила прайс-листа в фиксированном порядке и берёт **первое подходящее** (по продукту, количеству, дате):

1. Сначала более конкретные: **Variant → Product → Category → All Products**.
2. Среди одинаково конкретных — с **большим Min. Quantity**.
3. Дальше — более вложенная категория, затем более новое правило.

::: note
Документация прямо говорит: если есть правило на продукт и правило на его категорию, Odoo берёт правило **продукта**. Но правило продукта с Min. Quantity 20 не подходит заказу на 10 шт., и тогда сработает правило категории. Это любимая ловушка экзаменационных вопросов.
:::

Если ни одно правило не подошло, используется Sales Price продукта (с пересчётом в валюту прайс-листа).

### Скидка видна клиенту или нет

- Price Type **Discount** + включена настройка **Discounts** → на строке остаётся исходная цена, а в *Disc.%* стоит процент. Клиент видит скидку.
- Price Type **Formula** или **Fixed Price** → в *Unit Price* сразу итоговая цена, скидка не видна.
- Наценка (отрицательный процент) клиенту как «скидка» не показывается — меняется сама цена.

### Цены прямо с формы продукта

На форме продукта smart button **Extra Prices** открывает правила, привязанные к этому продукту: выбираешь *Pricelist*, *Min. Quantity*, *Price*, даты и компанию. Удобно для фиксированных цен в иностранной валюте, которые не должны «гулять» вместе с курсом.

## 5. Как прайс-лист попадает в котировку

На контакте: вкладка *Sales & Purchase* → раздел *Sales* → поле **Pricelist**. Если ты его не задал явно, Odoo вычисляет его так:

1. Прайс-лист, явно выбранный на контакте.
2. Иначе — прайс-лист, у которого в *Country Groups* есть страна контакта.
3. Иначе — прайс-лист по умолчанию (первый без Country Group).

На котировке прайс-лист подставляется из клиента, его можно поменять, пока заказ не подтверждён. Если в котировке уже есть строки, после смены прайс-листа появляется кнопка **Update Prices** — без неё старые строки не пересчитаются.

## 6. Валюты

Работа с несколькими валютами в Sales требует установленного приложения Accounting (или Invoicing).

- *Accounting ‣ Configuration ‣ Settings* → раздел *Currencies* → **Main Currency** — основная валюта компании (по стране компании). Sales Price и Cost продуктов хранятся в ней.
- Ссылка **Currencies** под настройкой → список из 167 валют. Переключатель **Active** делает валюту доступной для прайс-листов и документов.
- Форма валюты → вкладка **Rates**: Date, Company, *Unit per BYN* и *BYN per Unit* (вместо BYN — твоя основная валюта). У основной валюты вкладки Rates нет и висит баннер «This is your company's currency».
- **Automatic Currency Rates**: выбрать *Service* (банк-источник), *Interval*, дату *Next Run*; кнопка с круговыми стрелками обновляет курс сразу.

Как это связано с прайс-листами:

- Документация советует иметь **минимум один прайс-лист на каждую активную валюту**.
- Если у прайс-листа валюта отличается от основной, а правила для продукта нет, Sales Price **автоматически пересчитывается по курсу** на дату заказа.
- Если нужна цена, не зависящая от курса, задай её правилом *Fixed Price* (например, через *Extra Prices*).

## 7. Основы налогов

### Где настраивается

- Список налогов: *Accounting ‣ Configuration ‣ Taxes*. Пакет локализации создаёт налоги страны, но активен обычно только основной; остальные включаются переключателем *Active*.
- Общие настройки: *Accounting ‣ Configuration ‣ Settings* → раздел *Taxes*: **Default Taxes** (Sales Tax и Purchase Tax подставляются в новые продукты) и **Prices**: *Tax Excluded* / *Tax Included* — по умолчанию цены без налога или с налогом. Эту настройку **нельзя менять после создания счетов**.
- На продукте: поля **Sales Taxes** и **Purchase Taxes**. Они автоматически применяются в котировках, заказах, счетах, PO и в POS. В POS налоги продукта на заказе меняет только фискальная позиция.

### Поля налога

- **Tax Name** — видят пользователи в бэкенде; **Label on Invoices** — видит клиент на строке PDF-счёта и в портале; **Tax Group** — строка в итогах счёта, налоги одной группы суммируются.
- **Tax Type** — *Sales*, *Purchase* или *None* (только для использования внутри группы налогов).
- **Tax Computation**:
  - *Percentage of Price* — самый частый вариант;
  - *Fixed* — фиксированная сумма × количество (например, экосбор 0,90 за штуку);
  - *Group of Taxes* — комбинация нескольких налогов;
  - *Percentage of Price Tax Included* — редкий (Бразилия, Боливия), ставка от суммы с налогом;
  - *Custom Formula* — Python-формула, нужен модуль `account_python_tax`.
- **Included in Price**: *Default* (как в настройке компании), *Tax Excluded*, *Tax Included*.
- **Affect Base of Subsequent Taxes** (вкладка Advanced Options) — сумма этого налога входит в базу следующих налогов. Порядок применения задаётся **только порядком в списке Taxes** (перетаскиванием), а не порядком на строке.

### Считаем руками

```javascript
Цена 1 000, налог 10 %, Tax Excluded:
  база 1 000, налог 1 000 × 10 % = 100, итого 1 100

Цена 1 000, налог 10 %, Tax Included:
  налог = 1 000 × 10 / 110 = 90,91, база 909,09, итого 1 000

Fixed 10 за штуку, 3 шт. по 1 000:
  налог 10 × 3 = 30
```

::: note
**B2B и B2C.** Документация советует выбрать **один** способ хранить цены (с налогом или без) и не смешивать. Если всё же нужны оба (B2B без налога, B2C с налогом), рецепт такой: Sales Price на продукте без налога, отдельный B2C-прайс-лист с ценами «с налогом» и фискальная позиция, которая меняет налог «excluded» на тот же налог «included». Подробно фискальные позиции будут в модуле бухгалтерии.
:::

## 8. Сценарий от начала до конца

Компания «ЛакКраска» (Минск, основная валюта BYN, НДС 20 % Tax Excluded) продаёт краску в розницу, оптовикам и в ЕС. Курс в примере условный: 1 EUR = 3,5 BYN.

1. *Sales ‣ Configuration ‣ Settings* → включаем **Pricelists** и **Discounts**. В *Accounting ‣ Configuration ‣ Settings ‣ Currencies* активируем **EUR** и включаем Automatic Currency Rates.
2. Продукт **«Краска белая 10 L»**, категория «Краски»: Sales Price 50 BYN, Cost 30 BYN, Sales Taxes = НДС 20 %.
3. Прайс-лист **«Розница»** (BYN, без правил, без Country Group) ставим **первым** в списке — это default.
4. Прайс-лист **«Опт»** (BYN):
   - правило 1: *Product Category* «Краски», *Formula*, Based on Sales Price, Discount 10 %, Round off to 1, Extra Fee −0,10 → 50 × 0,9 = 45 → 45 → **44,90**;
   - правило 2: *Product* «Краска белая 10 L», *Discount* 15 %, Min. Quantity 20 → **42,50**.
5. Оптовику ООО «Ремонт+» на вкладке *Sales & Purchase* ставим Pricelist «Опт».
6. Котировка на **10 шт.**: правило продукта не подходит (10 \< 20), срабатывает категория → Unit Price 44,90. Подытог 449,00, НДС 89,80, итого **538,80 BYN**. Скидки в Disc.% нет (это Formula).
7. Клиент увеличивает заказ до **25 шт.**: Odoo пересчитывает строку → Unit Price 50,00, Disc.% 15 → 42,50 за шт. Подытог 1 062,50, НДС 212,50, итого **1 275,00 BYN**. Клиент видит скидку, потому что Price Type = Discount и включены Discounts.
8. Прайс-лист **«Export EUR»**: Currency EUR, Country Groups «Europe». Через *Extra Prices* на продукте задаём фиксированную цену **15 EUR**. Новый клиент из Германии без явного прайс-листа получает «Export EUR» по стране. Краска — 15 EUR независимо от курса; продукт без правила (например, кисть за 7 BYN) пересчитается по курсу: 7 / 3,5 = **2 EUR**.
9. Менеджер сменил на готовой котировке прайс-лист с «Розница» на «Опт» → нажимает **Update Prices**, иначе строки останутся по старым ценам.

## 9. Что изменилось в Odoo 19

- **Фискальные позиции без таблицы соответствий**: теперь сам налог хранит, в каких фискальных позициях он применяется (пусто = во всех) и какие налоги он **Replaces**. Налоги на продуктах фильтруются по позиции Domestic (первой в списке).
- **eCommerce**: можно показывать цены без налога рядом с ценами с налогом.
- **Subscriptions**: в прайс-листах для регулярных цен доступны скидки и формулы.
- **Массовое редактирование с формулой** в списке: выделить продукты и ввести `*=1.1` в Sales Price — цены +10 %.
- **Разделы в документах**: на котировках и счетах можно скрыть цены и налоги строк раздела, оставив только итог.

## 10. Вопросы в стиле сертификации

1. В прайс-листе есть правило на категорию «Краски» (−10 %) и правило на продукт «Краска белая» из этой категории (−5 %, Min. Quantity 0). Какая скидка применится к краске? A) 10 % — категория шире B) 5 % — правило продукта важнее правила категории C) 15 % — правила суммируются D) Та, что дешевле для клиента
2. Правило Formula: Based on Sales Price, Discount 20 %, Round off to 10, Extra Fee −0,01. Sales Price продукта 100. Какая цена будет на строке? A) 80,00 B) 79,99 C) 79,90 D) 90,00
3. Менеджер хочет, чтобы клиент видел на котировке исходную цену и скидку 15 % в колонке Disc.%. Что нужно? A) Price Type *Formula* с Discount 15 % B) Price Type *Discount* 15 % и включённая настройка *Discounts* C) Price Type *Fixed Price* на 85 % от цены D) Ничего, Odoo всегда показывает скидку прайс-листа
4. Sales Price 1 100, налог 10 % *Percentage of Price* с *Included in Price = Tax Included*. Какая сумма налога? A) 110 B) 100 C) 90,91 D) 122,22
5. Сценарий: Cost продукта 30 BYN, Sales Price 50 BYN. Прайс-лист «Партнёры»: Formula, Based on Cost, Markup 40 %, Min. Price Margin 15. Какую цену получит партнёр? Покажи расчёт по шагам.
6. Сценарий: в списке прайс-листов по порядку: «Розница» (BYN, без Country Group), «Export EUR» (EUR, Country Group «Europe»). Создаём нового клиента из Франции, на его контакте прайс-лист явно не меняли. Какой прайс-лист подставится в котировку и какой будет цена продукта, у которого в «Export EUR» нет правила? А если клиент из Беларуси?

## Документация

- [Pricelists (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/prices/pricing.html)
- [Foreign currencies (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/prices/currencies.html)
- [Discounts (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/prices/discounts.html)
- [Taxes (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/finance/accounting/taxes.html)
- [Tax computation (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/finance/accounting/taxes/tax_computation.html)
- [B2B and B2C pricing (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/finance/accounting/taxes/B2B_B2C.html)
- [Odoo 19 release notes](https://www.odoo.com/odoo-19-release-notes)

Этим уроком закрывается модуль 1.
