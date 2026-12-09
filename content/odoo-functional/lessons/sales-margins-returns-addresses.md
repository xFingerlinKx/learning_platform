---
title: Маржа, возвраты, разные адреса доставки и счёта
slug: sales-margins-returns-addresses
direction: odoo-functional
module: sales
order: 70
level: intermediate
kind: lesson
est_minutes: 15
summary: Маржа, возвраты, разные адреса доставки и счёта. Модуль «Продажи (Sales)», подготовка к Odoo 19 Functional Certification.
outcomes:
- Маржа (Margins)
- Возвраты и возмещения
- Разные адреса доставки и счёта
- Что важно именно в Odoo 19
prerequisites: []
tags:
- sales
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Margins (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/sales/sales_quotations/margin.html
- title: Returns and refunds (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/returns.html
- title: Credit notes and refunds (Accounting, Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/finance/accounting/customer_invoices/credit_notes.html
- title: Deliveries and invoices to different addresses (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/sales/sales_quotations/different_addresses.html
- title: Pricelists (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/prices/pricing.html
status: published
updated: 2026-12-09
lang: ru
---

## 1. Зачем этот урок

Сегодня три темы, которые «живут» вокруг заказа на продажу, но настраиваются в разных местах:

- **Маржа** — сколько компания зарабатывает на котировке или заказе. Настройка в **Sales**.
- **Возвраты и возмещения** — что делать, когда клиент возвращает товар. Механика зависит от того, выставлен ли уже счёт. Участвуют **Inventory** (обратная передача) и **Accounting** (кредит-нота).
- **Разные адреса доставки и счёта** — один клиент, но счёт уходит в бухгалтерию, а товар везут на склад. Настройка в **Accounting**, хотя пользуются ей в Sales.

> Главная мысль урока: маржа = цена продажи − **Cost** продукта, только для информации и без влияния на цену. Возврат до счёта — только обратная передача (**Return**), и клиенту выставят счёт за то, что он оставил. Возврат после счёта — **Return** плюс **Credit Note**: подтверждённый счёт не редактируют. Адреса счёта и доставки берутся из дочерних контактов типа **Invoice** / **Delivery**.

## 2. Маржа (Margins)

### 2.1 Включение

Путь: *Sales ‣ Configuration ‣ Settings*, раздел **Pricing**, галочка **Margins** (подсказка «Show margins on orders»), затем **Save**. Технически это установка модуля `sale_margin`: в настройках поле называется `module_sale_margin`.

### 2.2 Откуда берутся цифры

На каждом продукте (*Sales ‣ Products ‣ Products*, вкладка **General Information**) заполняют **Sales Price** и **Cost**. Формулы из документации:

- **Sales Margin = Sales Price − Cost**
- **Margin (%) = (Sales Price − Cost) / Sales Price × 100**

Маржа за единицу умножается на количество — получается маржа строки.

### 2.3 Где её видно

- Внизу котировки или заказа, как только добавлены продукты, автоматически появляется поле **Margin**: сумма в валюте заказа и процент в скобках.
- По строкам: на вкладке **Order Lines** нажми иконку настройки колонок (settings adjust) и отметь **Margin** и **Margin (%)**. По умолчанию эти колонки скрыты, но после включения появляются на всех новых и существующих котировках и заказах. В том же списке есть необязательная колонка **Cost**.
- Аналитика: *Sales ‣ Orders ‣ Quotations* → вид graph или pivot → **Measures** → **Margin**.

::: warning
Колонки **Margin** и **Margin (%)** нельзя редактировать: они вычисляются. Чтобы изменить маржу, меняют цену или себестоимость (**Cost**) — на продукте или, для конкретной строки, в колонке **Cost**. Маржа ничего не ограничивает: Odoo не запрещает продать ниже себестоимости, это только информация для менеджера.
:::

### 2.4 Маржа и прайс-листы

Маржа считается от **фактической цены строки**, а не от Sales Price в карточке. Документация показывает это на прайс-листе: создай прайс-лист (*Sales ‣ Products ‣ Pricelists* → **New** → **Add a line**), выбери его в поле **Pricelist** котировки и нажми **Update Prices**. После этого пересчитываются **Margin**, **Margin (%)** и **Amount**. Пример из документации: сезонная скидка 5% на джинсы при заказе от 2 штук с октября по конец декабря.

Для разработчика (полезно для «почему цифра такая»):

```py
# sale_margin, Odoo 19 — sale.order.line
purchase_price = Cost продукта (standard_price), пересчитанный в UoM и валюту строки  # колонка "Cost", editable
margin         = price_subtotal - purchase_price * product_uom_qty   # подытог без налогов
margin_percent = margin / price_subtotal
# sale.order: margin = сумма margin строк; margin_percent = margin / amount_untaxed
# sale_stock_margin: для категорий с AVCO/FIFO после доставки Cost берётся из стоимости stock moves
```

Вывод для экзамена: маржа считается **без налогов** (от подытога). Ручная скидка (Disc.%) и прайс-лист её уменьшают, потому что уменьшают подытог строки.

## 3. Возвраты и возмещения

Документация Sales описывает **два способа**, и выбор зависит от одного вопроса: **выставлен (подтверждён или отправлен) ли уже счёт?**

### 3.1 До выставления счёта: только Reverse Transfer

Нужно установленное приложение **Inventory**.

1. Открой заказ в Sales → смарт-кнопка **Delivery** → подтверждённая (validated) доставка.
2. Кнопка **Return** → окно **Reverse Transfer**.
3. **Quantity** по умолчанию равно подтверждённым количествам доставки; исправь его при необходимости. Иконка корзины 🗑️ убирает строку из возврата.
4. Ещё раз **Return** → создаётся новая складская операция на **входящий** возвращённый товар.
5. Склад получает товар и нажимает **Validate**.
6. В заказе обновляется **Delivered**: подтверждённое количество минус возвращённое.
7. Когда создаётся счёт, клиент получает счёт **только за товары, которые оставил**.

В Odoo 19 внизу мастера возврата (по исходникам `stock`) три кнопки действия: **Return**, **Return All** и **Return for Exchange** (возврат с созданием новой отгрузки на замену). Документация Sales описывает основной путь через **Return**.

::: note
Связь с уроком 3.4: счёт «за то, что оставил» получается естественно при политике **Invoice what is delivered**, потому что к выставлению берётся **Delivered**. При политике **Invoice what is ordered** к выставлению берётся заказанное количество, поэтому перед выставлением счёта проверь количества.
:::

### 3.2 После выставления счёта: Return + Credit Note

Подтверждённый или отправленный счёт изменить нельзя. Поэтому обратную передачу (Reverse Transfer) **комбинируют** с кредит-нотой.

1. Если по заказу зарегистрирован платёж, детали видны в chatter, а у счёта (смарт-кнопка **Invoices**) зелёный баннер **In Payment**.
2. Товар: **Delivery** → **Return** → поправить **Product**/**Quantity** → **Return** → склад нажимает **Validate**. В заказе обновляется **Delivered**.
3. Деньги: открой счёт (смарт-кнопка **Invoices**) → кнопка **Credit Note** вверху подтверждённого счёта.
4. В окне **Credit Note** заполни **Reason displayed on Credit Note** (причина), **Journal**, **Reversal Date**.
5. Выбери одну из кнопок: **Reverse** или **Reverse and Create Invoice**. При необходимости поправь черновик, затем **Confirm**.
6. Появляется синий баннер: *You have outstanding credits for this customer. You can allocate them to mark this invoice as paid.*

### 3.3 Reverse или Reverse and Create Invoice

По документации Accounting ([Credit notes and refunds](https://www.odoo.com/documentation/19.0/applications/finance/accounting/customer_invoices/credit_notes.html)):

- **Reverse** — открывает **черновик** кредит-ноты, заполненный точно как исходный счёт. Меняешь **Product** и **Quantity**, жмёшь **Confirm**. Это путь для **частичного** возврата денег или изменений.
- **Reverse and Create Invoice** — кредит-нота на всю сумму, которая **автоматически подтверждается и сверяется** (reconciled) с исходным счётом, плюс **новый черновик счёта** с теми же данными. Это путь «счёт был с ошибкой — отменить и выставить заново».

::: note
Ключевые правила Accounting:

• Кредит- или дебет-нота — **единственный законный способ** отменить, возместить или изменить подтверждённый счёт.

• Если деньги возвращают клиенту, после кредит-ноты нужно ещё **зарегистрировать платёж**. Если возвращается складируемый товар — подтвердить возврат на складе.

• Нумерация: **R** + номер счёта, например `RINV/2025/0004` для `INV/2025/0004`.

• Кредит-нота с нуля: *Accounting ‣ Customers ‣ Credit Notes* → **New**.

• **Debit Note** — для доначисления, на подтверждённом счёте рядом с кнопкой Credit Note.

• Кредит-нота создаёт обратную проводку, которая гасит проводки исходного счёта.
:::

Для разработчика: строки кредит-ноты, созданной кнопкой **Credit Note** со счёта, сохраняют связь с исходными строками заказа (`sale_line_ids` копируется при сторно). Поэтому в заказе уменьшается **Invoiced**. Кредит-нота «с нуля» из Accounting с заказом не связана, и количества в заказе она не меняет. В исходниках это прямо объяснено: иначе Odoo мог бы автоматически выставить счёт ещё раз.

## 4. Разные адреса доставки и счёта

### 4.1 Настройка Customer Addresses

Путь: *Accounting ‣ Configuration ‣ Settings*, раздел **Customer Invoices**, галочка **Customer Addresses** (подсказка «Select specific invoice and delivery addresses»). Без неё поля адресов на котировке не показываются.

```text
res.config.settings.group_sale_delivery_address  ->  implied group account.group_delivery_invoice_address
sale.order: partner_invoice_id ("Invoice Address"), partner_shipping_id ("Delivery Address")
```

Обрати внимание: настройка находится в **Accounting** (или Invoicing), а не в Sales Settings. Это любимая ловушка на экзамене.

### 4.2 Адреса в карточке клиента

*Sales ‣ Orders ‣ Customers* (сними фильтры по умолчанию) или приложение **Contacts** → карточка клиента → вкладка **Contacts** → кнопка **Add Contact** → окно **Create Contact**. Варианты типа:

- **Contact** — ещё одно контактное лицо, например сотрудник компании;
- **Invoice** — адрес счёта по умолчанию;
- **Delivery** — адрес доставки по умолчанию;
- **Other Address** — альтернативный адрес.

Сохранить: **Save & Close** (или **Save & New**, чтобы сразу добавить следующий).

### 4.3 Что происходит в котировке

Когда в котировку выбирают клиента, у которого есть адреса типов Invoice и Delivery, поля **Invoice Address** и **Delivery Address** заполняются автоматически. Их можно поменять прямо в котировке, а наведя мышь на адрес и нажав иконку **Internal Link**, — отредактировать сам адрес.

Что дальше делает каждый адрес (по исходникам `sale`):

- **Invoice Address** становится клиентом (partner) счёта. Туда уходит счёт, и его язык используется для документов.
- **Delivery Address** становится адресом получателя в доставке и **Delivery Address** на счёте.
- **Фискальная позиция** пересчитывается при смене **адреса доставки**: налоги зависят от того, куда везут товар. Если строки уже есть, рядом с полем **Fiscal Position** (вкладка **Other Info**) появляется кнопка **Update Taxes**.
- Если у клиента нет дочернего адреса нужного типа, используется сам клиент (`address_get` падает обратно на contact).

## 5. Сценарий от начала до конца: «ОфисКомфорт»

Компания «ОфисКомфорт» продаёт офисные кресла. Кресло «Эргон»: **Sales Price** 250 BYN, **Cost** 150 BYN. Политика счетов — **Invoice what is delivered**.

1. **Настройки.** В Sales ‣ Settings ‣ Pricing включаем **Margins**. В Accounting ‣ Settings ‣ Customer Invoices включаем **Customer Addresses**.
2. **Клиент.** «ООО Вектор»: головной офис в Минске. Через **Add Contact** добавляем **Invoice** «Вектор — бухгалтерия» (Минск) и **Delivery** «Вектор — склад» (Брест).
3. **Котировка.** Выбираем «ООО Вектор» — **Invoice Address** и **Delivery Address** подставились сами. 10 кресел × 250 = 2 500 BYN без налогов. Маржа: (250 − 150) × 10 = **1 000 BYN (40%)**.
4. **Торг.** Применяем прайс-лист «Опт −5%» и жмём **Update Prices**: цена 237,50, подытог 2 375. Маржа = 2 375 − 1 500 = **875 BYN (≈36,8%)**. Себестоимость не изменилась — упала только цена.
5. **Подтверждение и доставка.** Доставка уходит на брестский склад и подтверждается на 10 шт.
6. **Возврат до счёта.** Склад клиента сразу вернул 2 кресла с дефектом. **Delivery** → **Return** → Quantity 2 → **Return** → склад **Validate**. В заказе **Delivered** = 8.
7. **Счёт.** Create Invoice → счёт на **8** кресел, выставлен на бухгалтерию в Минске. Клиент оплатил, у счёта баннер **In Payment**.
8. **Возврат после счёта.** Через неделю ещё 1 кресло повреждено. **Return** на 1 шт. → **Validate** (Delivered = 7). Затем счёт → **Credit Note** → Reason «Повреждено при эксплуатации» → **Reverse** → в черновике оставляем 1 кресло → **Confirm**. Номер вида **RINV/…**; в заказе Invoiced = 7.
9. **Деньги.** На кредит-ноте появляется outstanding credit. Если клиент хочет деньги назад, регистрируем возвратный платёж (Register Payment на кредит-ноте). Если нет — кредит зачтут в следующий счёт.

## 6. Что важно именно в Odoo 19

- Документация 19 описывает включение колонок маржи через иконку настройки колонок (settings adjust) на вкладке **Order Lines**. Колонки скрыты по умолчанию.
- Мастер возврата в 19 предлагает **Return**, **Return All** и **Return for Exchange** (эти кнопки есть с версии 18, в 17 была только Return).
- Настройка **Customer Addresses** по-прежнему в Accounting ‣ Settings ‣ Customer Invoices.
- Отдельных изменений по марже, кредит-нотам и адресам в Release Notes 19 я не нашёл. Новизна в теме — именно кнопки мастера возврата из версии 18, которые сохранились в 19.

## 7. Вопросы в стиле сертификации

1. Где включается функция, показывающая поле **Margin** внизу котировки?
   - A. Accounting ‣ Configuration ‣ Settings ‣ Customer Invoices ‣ Margins
   - B. Sales ‣ Configuration ‣ Settings ‣ Pricing ‣ Margins
   - C. Sales ‣ Configuration ‣ Settings ‣ Quotations & Orders ‣ Margin Analysis
   - D. Inventory ‣ Configuration ‣ Settings ‣ Valuation ‣ Margins
2. Продукт: Sales Price 200, Cost 120. В котировке 5 шт. по прайс-листу с ценой 180. Какие Margin и Margin (%) покажет строка после **Update Prices**?
   - A. 400 и 40%
   - B. 300 и 33,33%
   - C. 300 и 25%
   - D. 400 и 33,33%
3. Клиент вернул 3 из 10 доставленных единиц. Счёт ещё не создан, политика — Invoice what is delivered. Что правильно?
   - A. Создать кредит-ноту на 3 единицы из Accounting ‣ Customers ‣ Credit Notes.
   - B. На доставке нажать **Return**, указать 3, подтвердить входящую операцию (**Validate**). Delivered станет 7, счёт будет на 7.
   - C. Отменить заказ и создать новый на 7 единиц.
   - D. Вручную уменьшить Quantity в подтверждённом заказе до 7. Возврат на складе не нужен.
4. Счёт уже оплачен. Клиент возвращает часть товара, и ему нужно вернуть деньги только за эту часть. Какие действия и какую кнопку в окне Credit Note выбрать?
   - A. Return на доставке + Credit Note → **Reverse and Create Invoice**
   - B. Только Credit Note → Reverse; складской возврат не нужен
   - C. Return на доставке + Credit Note → **Reverse**, исправить Quantity в черновике, Confirm, затем зарегистрировать возвратный платёж
   - D. Сбросить счёт в черновик (Reset to Draft), уменьшить количество и подтвердить снова
5. Сценарий: у «ООО Вектор» есть дочерние адреса Invoice (Минск) и Delivery (Брест), но в новой котировке нет полей Invoice Address и Delivery Address. В чём причина и как исправить?
   - A. Нужно включить Sales ‣ Settings ‣ Quotations & Orders ‣ Multiple Addresses.
   - B. Не включена галочка **Customer Addresses** в Accounting ‣ Configuration ‣ Settings ‣ Customer Invoices.
   - C. Адреса должны быть типа Other Address, а не Invoice/Delivery.
   - D. Эти поля есть только в подтверждённом заказе, в котировке их не бывает.
6. Сценарий: продавец меняет в котировке Delivery Address с Минска на адрес в другой стране. Какое поле Odoo может автоматически пересчитать, и от какого адреса оно зависит? Что увидит продавец, если строки уже добавлены?

## Документация

- [Margins (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/sales/sales_quotations/margin.html)
- [Returns and refunds (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/returns.html)
- [Credit notes and refunds (Accounting, Odoo 19)](https://www.odoo.com/documentation/19.0/applications/finance/accounting/customer_invoices/credit_notes.html)
- [Deliveries and invoices to different addresses (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/sales/sales_quotations/different_addresses.html)
- [Pricelists (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/prices/pricing.html) — к разделу «маржа и прайс-листы»
