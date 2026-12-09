---
title: 'Контроль счетов: по заказанному или полученному, 3-way matching'
slug: purchase-bill-control-3-way-matching
direction: odoo-functional
module: purchase
order: 30
level: intermediate
kind: lesson
est_minutes: 15
summary: 'Контроль счетов: по заказанному или полученному, 3-way matching. Модуль «Закупки (Purchase)», подготовка к Odoo 19 Functional Certification.'
outcomes:
- 'Control Policy: где настраивается'
- Received и Billed в строках PO
- Billing Status заказа
- Как создать счёт по заказу (Odoo 19)
prerequisites: []
tags:
- purchase
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Control policies (Purchase, Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/control_bills.html
- title: Manage vendor bills (Purchase, Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/manage.html
- title: Vendor bills (Accounting, Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/finance/accounting/vendor_bills.html
- title: Credit notes and refunds (Accounting, Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/finance/accounting/customer_invoices/credit_notes.html
- title: Requests for quotation (Purchase, Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/rfq.html
status: published
updated: 2026-12-09
lang: ru
---

## 1. Зачем этот урок

В уроке 4.1 мы довели RFQ до подтверждённого PO, в 4.2 разобрали, откуда в строке берётся цена. Теперь последний шаг цикла procure-to-pay внутри Purchase: **счёт поставщика** (vendor bill). Сегодня разберём:

- **Control Policy**: на какое количество Odoo предлагает выставить счёт, на заказанное или на полученное.
- **Billing Status** заказа: Nothing to Bill / Waiting Bills / Fully Billed и как он считается.
- **Как создать счёт из PO** в Odoo 19. Здесь важное изменение: на форме PO больше нет кнопки «Create Bill».
- **Частичные поставки, возвраты и кредит-ноты**: как они двигают колонки Received и Billed.
- **3-way matching**: заказ ↔ приёмка ↔ счёт и поле Should Be Paid.

> Главная мысль урока: Odoo считает для каждой строки PO **«сколько ещё выставить»**. При политике «по заказанному» это **Quantity − Billed**, при политике «по полученному» это **Received − Billed**. От этого числа зависят и количество в черновике счёта, и Billing Status заказа.

## 2. Термины

- **Vendor Bill** (счёт поставщика) — документ Accounting с типом «входящий счёт». Модель `account.move`, `move_type = 'in_invoice'`. Возврат денег от поставщика — **Credit Note** (кредит-нота, `in_refund`).
- **Control Policy** (политика контроля счетов) — поле продукта: **On ordered quantities** или **On received quantities**.
- **Received** (Received Qty) — сколько получено по строке PO. **Billed** (Billed Qty) — сколько уже есть в счетах поставщика по этой строке (черновики тоже считаются, отменённые нет).
- **To Invoice Quantity** — скрытое вычисляемое поле «сколько ещё выставить». Видно только в отчётах, но на нём держится вся логика.
- **Billing Status** — статус счетов на PO. **Receipt Status** — статус приёмки (Not Received / Partially Received / Fully Received, когда установлен Inventory).
- **3-way matching** — сверка трёх документов: заказ (что заказали), приёмка (что пришло) и счёт (что просит поставщик).

## 3. Control Policy: где настраивается

*Purchase ‣ Products ‣ Products* → продукт → вкладка **Purchase** → раздел **Vendor Bills** → поле **Control Policy** (переключатель):

- **On ordered quantities** — счёт можно выставить сразу после подтверждения PO на всё заказанное количество, даже если товар ещё не пришёл.
- **On received quantities** — в счёт попадает только то, что уже получено. Пока ничего не пришло, выставлять нечего.

Значение по умолчанию зависит от **типа продукта**:

- **Service** (услуга) → On ordered quantities. В коде это жёстко прописано в compute для услуг.
- **Goods** (товар) → On received quantities.

При смене типа продукта политика пересчитывается заново. Раздел Vendor Bills виден только группе **Purchase / Administrator**.

::: warning
**Odoo 19: глобальной настройки «Bill Control» больше нет.** В Odoo 18 в *Purchase ‣ Configuration ‣ Settings ‣ Invoicing* был переключатель **Bill Control** (Ordered quantities / Received quantities). Он задавал значение по умолчанию для новых продуктов. В 19.0 этого поля нет ни в модели настроек, ни в виде: в блоке **Invoicing** осталась только галочка **3-way matching**. Политика задаётся **только на продукте**. Документация 19 так и пишет: «The control policy is selected on the Product record». Если в вопросе экзамена или в старой статье встретится «Bill Control в настройках», это формулировка 18-й версии.
:::

> В документации 19 есть две опечатки: на странице Control policies пункт назван «On recieved quantities», а в описании умолчаний для товаров стоит «On delivered quantities». В интерфейсе пункт называется **On received quantities**.

## 4. Received и Billed в строках PO

После подтверждения заказа в таблице строк появляются колонки **Received** и **Billed** (обе `optional="show"`). В форме строки они называются **Received Quantity** и **Billed Quantity**.

Откуда берётся **Received**:

- **Товар (Goods) при установленном Inventory** — из проведённых (Done) приёмок. Колонка только для чтения: пока приёмка не проведена (**Validate**), Received = 0.
- **Услуга** (и товар без Inventory) — вводится **вручную**: колонка Received редактируемая.
- **Возврат поставщику** уменьшает Received (подробно в разделе 7).

Откуда берётся **Billed**: сумма количеств в строках счетов, связанных с этой строкой PO. Входящий счёт прибавляет, кредит-нота вычитает. Черновики учитываются, отменённые счета нет.

```text
Ordered quantities:   to bill = Quantity − Billed
Received quantities:  to bill = Received − Billed
(если PO не в статусе Purchase Order, to bill = 0)
```

Две полезные мелочи из вида PO:

- Когда по строке уже есть счёт (Billed ≠ 0), **Unit Price** и **Disc.%** строки становятся только для чтения.
- В статусе Fully Billed поля **Payment Terms** и **Fiscal Position** во вкладке Other Information блокируются.

## 5. Billing Status заказа

Поле **Billing Status** находится во вкладке **Other Information** формы PO и видно после подтверждения. В списке Purchase Orders это колонка-бейдж, а в поиске есть фильтры **Waiting Bills** и **Bills Received**. Логика из исходников 19.0 (`purchase.order._get_invoiced`):

```text
1. PO не в статусе Purchase Order (RFQ, отменён)  → Nothing to Bill
2. Хоть одна строка имеет to bill ≠ 0             → Waiting Bills
   (≠ 0 значит и плюс, и МИНУС: переплата или возврат)
3. Все строки to bill = 0 и у PO есть счета        → Fully Billed
4. Иначе (всё по нулям, счетов нет)               → Nothing to Bill
```

| Ситуация | On received quantities | On ordered quantities |
| --- | --- | --- |
| PO подтверждён, ничего не получено | Nothing to Bill | Waiting Bills |
| Часть или всё получено, счёта ещё нет | Waiting Bills | Waiting Bills |
| Счёт (даже черновик) на всё, что положено | Fully Billed | Fully Billed |

::: note
**Fully Billed не значит «оплачено» и не значит «получено всё».** При политике «по полученному» можно получить 60 из 100, выставить счёт на 60, и PO станет **Fully Billed**. Когда придут оставшиеся 40, статус вернётся в **Waiting Bills**. Черновик счёта уже даёт Fully Billed. Оплата на Billing Status не влияет.
:::

Один PO может смешивать политики: например, товар «по полученному» и услуга доставки «по заказанному». Статус считается по всем строкам. Если у услуги to bill = 1, PO будет **Waiting Bills**, даже если товар ещё не пришёл.

## 6. Как создать счёт по заказу (Odoo 19)

::: note
**Odoo 19: кнопки «Create Bill» на форме PO больше нет.** Коммит «\[IMP\] purchase: upload bill» (19.0): «The user will not generate or print the odoo's bill but instead use the vendor's bill». Вместо неё в шапке подтверждённого PO стоит кнопка **Upload Bill** (Shift+I): ты загружаешь файл счёта поставщика, и Odoo создаёт по нему черновик. Документация 19 местами ещё пишет «click Create Bill», это осталось от 18-й версии.
:::

**Способ 1. Upload Bill на форме PO.** PO в статусе Purchase Order → **Upload Bill** → выбрать PDF или картинку счёта поставщика (можно несколько файлов). Odoo:

1. создаёт **черновик Vendor Bill**: поставщик, валюта, фискальная позиция, условия оплаты и банковский счёт берутся из PO, **Source Document** = номер PO;
2. добавляет **все** строки PO с количеством = «to bill» (строка, по которой выставлять нечего, приходит с количеством 0);
3. прикрепляет файл к счёту и, если включена оцифровка (OCR), дополняет данные из документа;
4. если итог получился отрицательным, превращает документ в **кредит-ноту** (об этом в разделе 7).

**Bill Reference** (номер счёта поставщика) в 19 из PO не копируется: его вводишь сам по документу поставщика. Это отдельное изменение 19.0, коммит «remove vendor ref from po to bill».

**Способ 2. Список Purchase Orders → Create Bills.** *Purchase ‣ Orders ‣ Purchase Orders* → отметить один или несколько PO → кнопка **Create Bills** в шапке списка. Логика та же (`action_create_invoice`), только без файла. PO одного поставщика с одной компанией и валютой объединяются в **один** счёт, а Source Document перечисляет все номера через запятую. Рядом есть кнопка Upload Bill для выбранных PO, но только если они одного поставщика, иначе выйдет ошибка «You can only upload a bill for a single vendor at a time.».

**Способ 3. Из счёта: Auto-Complete.** *Accounting ‣ Vendors ‣ Bills ‣ New* (или **Vendor Bills** в Purchase) → указать **Vendor** → в поле **Auto-Complete** («Select a purchase document») выбрать PO. Выпадающий список показывает PO и прошлые счета этого поставщика. Odoo подтянет данные заказа и добавит строки PO, которых ещё нет в счёте, с количеством «to bill». Поле видно только в черновике входящего счёта или кредит-ноты и только пользователям Purchase. Если выбрать **прошлый счёт**, а не PO, он скопируется как шаблон.

**Способ 4. Purchase Matching / Bill Matching.** Если счёт уже создан (например, пришёл по почте на алиас журнала) и не все его строки связаны с PO, на счёте появляется смарт-кнопка **Purchase Matching**. Она открывает список строк PO и счетов этого поставщика: отмечаешь строки PO и черновик счёта → **Match**. Если подходящего PO нет, **Add to PO** создаст или дополнит заказ строками счёта. С формы PO то же самое открывает смарт-кнопка **Bill Matching**: она видна, если у поставщика есть счета, а PO ещё не Fully Billed.

После создания: смарт-кнопка **Vendor Bills** на PO показывает число счетов, а на счёте смарт-кнопка **Purchases** ведёт к исходному PO. В чаттере счёта появляется запись «This vendor bill has been created from: P000xx».

> Черновик можно править: количество, цену, добавлять строки. Odoo не запрещает выставить больше полученного. Защита от переплаты работает только через 3-way matching (раздел 8), и та не блокирует, а только предупреждает.

Дальше обычный путь учёта: **Bill Date** → **Confirm** (статус Posted) → **Register Payment** → **Create Payment**. Подробно это будет в модуле 6.

## 7. Частичные поставки, возвраты, кредит-ноты

**Частичная поставка.** Заказали 100, на приёмке провели 60 и создали backorder на 40 (приёмки и backorder подробно в модуле 5). При политике «по полученному» строка: Received 60, Billed 0 → to bill = 60 → Waiting Bills. Счёт на 60 → Fully Billed. Пришли 40 → снова Waiting Bills, второй счёт на 40 → Fully Billed. Каждый счёт ссылается на свои строки PO, Billed суммируется.

**Возврат поставщику.** На проведённой приёмке кнопка **Return** открывает мастер с кнопками **Return**, **Return All**, **Return for Exchange**. Возврат поставщику **уменьшает Received** строки PO. Это управляется флагом строки возврата **Update quantities on SO/PO** (`to_refund`). По умолчанию он включён, а колонка видна только в режиме разработчика (скрытая опциональная колонка мастера). Дальше:

- если счёт ещё не выставлен, просто выставляешь его на меньшее количество;
- если счёт **уже выставлен** на большее количество, to bill становится **отрицательным**: Received 95, Billed 100 → to bill = −5. Поэтому PO возвращается в **Waiting Bills**.

Как закрыть минус:

1. **Create Bills** из списка PO (или Upload Bill). Odoo соберёт документ с количеством −5, увидит отрицательный итог и автоматически превратит его в **Credit Note** на 5 штук (`action_switch_move_type`).
2. Или на проведённом счёте кнопка **Credit Note** (сторно счёта). Связь строк с PO при этом копируется, поэтому кредит-нота уменьшит Billed. В черновике кредит-ноты поставь количество 5 вместо полного.
3. В черновике Credit Note тоже есть поле Auto-Complete: можно подтянуть PO, и количество придёт с правильным знаком.

После кредит-ноты: Billed = 95 = Received → to bill = 0 → **Fully Billed**.

> Ловушка с политикой «по заказанному»: возврат уменьшает Received, но формула «Quantity − Billed» от Received не зависит. Значит, Billing Status **не** покажет, что нужна кредит-нота: о ней надо помнить самому (или уменьшить Quantity в строке PO, если это допустимо).

## 8. 3-way matching

**Включение:** *Purchase ‣ Configuration ‣ Settings* → блок **Invoicing** → галочка **3-way matching** → **Save**. Подсказка у настройки: «Make sure you only pay bills for which you received the goods you ordered». Технически галочка устанавливает модуль `account_3way_match`. Это модуль **Enterprise** (виджет `upgrade_boolean`: в Community вместо установки предложат апгрейд).

**Как работает** (по документации 19):

- На счёте поставщика во вкладке **Other Info** появляется поле **Should Be Paid** со значениями **Yes**, **No**, **Exception**.
- Новый счёт, созданный из PO по полученному количеству, получает **Yes**: всё в нём уже пришло.
- Если в черновике поменять количество или цену так, что счёт перестаёт совпадать с заказом и приёмкой (например, выставить 100 при полученных 60), статус становится **Exception**. Odoo видит расхождение, но **не блокирует** изменения и не показывает ошибку: «there might be a valid reason».
- После оплаты (зелёный баннер **Paid**) статус становится **No**: больше платить не нужно.
- Статус ставится автоматически, но его можно поменять вручную в той же вкладке Other Info.

::: note
**3-way matching рассчитан на политику On received quantities.** Документация 19: «The 3-way matching feature is only intended to work with the Bill Control policy set to Received quantities». При политике «по заказанному» счёт на ещё не полученный товар не даёт осмысленной сверки с приёмкой.
:::

Что 3-way matching **не** делает: не запрещает создать или подтвердить счёт, не запрещает Register Payment и не меняет Billing Status заказа. Это сигнал для бухгалтерии, что можно платить (Yes), а что нужно проверить (Exception).

## 9. Сценарий от начала до конца: «ОфисКомфорт»

Продолжаем с компанией из урока 4.2. Сегодня 27.11.2026. Включён 3-way matching.

**Шаг 1. Политики.** **Ergo Chair** (Goods) → Control Policy = On received quantities (по умолчанию). Услуга **«Сборка кресел»** (Service) → On ordered quantities (по умолчанию).

**Шаг 2. PO.** P00042 у Wood Corner: Ergo Chair 100 × 88 USD, «Сборка кресел» 1 × 500 USD → **Confirm Order**. Billing Status = **Waiting Bills**: у товара to bill = 0, но у услуги to bill = 1.

**Шаг 3. Частичная приёмка.** Пришло 60 кресел: в приёмке Quantity = 60 → **Validate** → создать backorder. В PO: Received 60, Billed 0.

**Шаг 4. Первый счёт.** Поставщик прислал PDF. На PO → **Upload Bill** → черновик: Ergo Chair **60**, сборка **1**. Вводим Bill Reference, Bill Date. Should Be Paid = **Yes**. PO → **Fully Billed** (60 − 60 = 0, 1 − 1 = 0).

**Шаг 5. Поставщик хитрит.** В PDF стоит 100 кресел. Бухгалтер исправил в черновике 60 на 100 → Should Be Paid = **Exception**. Odoo не мешает, но это сигнал. Правильно вернуть 60 (или не платить до прихода остатка). Возвращаем 60 → **Confirm** → **Register Payment** → Paid → Should Be Paid = No.

**Шаг 6. Остаток.** Пришли 40 → Validate backorder. Received 100, Billed 60 → PO снова **Waiting Bills**. Второй счёт (Upload Bill или Auto-Complete в новом счёте) на 40 → Fully Billed.

**Шаг 7. Брак.** 5 кресел бракованные: в проведённой приёмке → **Return** → 5 → Validate возврат. Received **95**, Billed **100** → to bill = −5 → PO **Waiting Bills**.

**Шаг 8. Кредит-нота.** Список PO → отмечаем P00042 → **Create Bills** → Odoo создаёт **Credit Note** на 5 × 88 = 440 USD (без налогов). Confirm → Billed 95 → **Fully Billed**. Итог: заплачено ровно за 95 кресел и сборку.

## 10. Что изменилось в Odoo 19 по теме

- **Нет кнопки Create Bill на форме PO**, вместо неё **Upload Bill** (загрузка счёта поставщика). Массовое создание осталось в списке: **Create Bills**.
- **Нет настройки Bill Control** в Purchase Settings, Control Policy задаётся только на продукте.
- **Create Bills больше не выдаёт ошибку** «There is no invoiceable line…», как в 18: в 19 создаётся черновик со всеми строками, где количество = to bill (может быть 0). Проверка «счёт уже выставлен» при создании тоже убрана. Поэтому смотри на Billing Status до нажатия, иначе получишь пустой черновик.
- **Bill Reference не копируется** из Vendor Reference заказа.
- **Bill Matching / Purchase Matching** (список `purchase.bill.line.match` с кнопками Match и Add to PO) — инструмент сопоставления счетов и строк PO.
- Статуса **Done** у PO нет, вместо него флаг Locked (урок 4.1). Billing Status считается только для статуса Purchase Order.

## 11. Технический взгляд (для разработчика)

```py
# product.template (purchase)
purchase_method = Selection([('purchase', 'On ordered quantities'),
                             ('receive', 'On received quantities')],
                            string="Control Policy", compute=..., store=True)
# service → 'purchase'; иначе default_get (ir.default) или 'receive'

# purchase.order.line
qty_received   # stock_moves (goods + purchase_stock) или manual (service)
qty_invoiced   # Σ in_invoice − Σ in_refund (кроме cancel)
qty_to_invoice = (product_qty if purchase_method == 'purchase'
                  else qty_received) - qty_invoiced   # только state == 'purchase'

# purchase.order
invoice_status: 'no' Nothing to Bill | 'to invoice' Waiting Bills | 'invoiced' Fully Billed
action_create_invoice(attachment_ids=False)
  # все строки, quantity = qty_to_invoice; группировка (company, partner, currency)
  # amount_total < 0 → action_switch_move_type() → in_refund

# account.move (purchase)
purchase_vendor_bill_id  # "Auto-complete" (purchase.bill.union), onchange
account.move.line.purchase_line_id  # copy=False, но копируется при сторно
# 3-way: модуль account_3way_match (Enterprise), поле Should Be Paid
```

## 12. Вопросы для самопроверки

1. Где в Odoo 19 задаётся, выставлять ли счёт поставщика по заказанному или по полученному количеству?  
   A) Purchase ‣ Configuration ‣ Settings ‣ Invoicing ‣ Bill Control  
   B) На продукте: вкладка Purchase → Vendor Bills → Control Policy  
   C) В карточке поставщика, вкладка Purchase  
   D) В строке PO, колонка Billed
2. Товар с Control Policy «On received quantities». PO на 100 подтверждён, проведена приёмка на 60, счетов нет. Какой Billing Status у PO и какое количество окажется в черновике счёта, созданного из PO?  
   A) Nothing to Bill; 0  
   B) Waiting Bills; 100  
   C) Waiting Bills; 60  
   D) Fully Billed; 60
3. В PO две строки: товар «по полученному» (ничего не получено) и услуга с политикой по умолчанию (количество 1). Счетов нет. Какой Billing Status?  
   A) Nothing to Bill, потому что товар не получен  
   B) Waiting Bills, потому что у услуги есть что выставить  
   C) Fully Billed  
   D) Статус не считается, пока PO не заблокирован
4. Сценарий: по строке «по полученному» Received = 100, Billed = 100, PO Fully Billed. Ты возвращаешь поставщику 5 штук через Return на приёмке. Какими станут Received, Billed и Billing Status? Назови два способа в Odoo 19 оформить документ, после которого PO снова станет Fully Billed, и какой это будет тип документа.
5. 3-way matching включён. Черновик счёта создан из PO на полученные 60 штук, бухгалтер исправил количество на 100 и нажимает Confirm. Что произойдёт?  
   A) Odoo выдаст ошибку и не даст подтвердить счёт  
   B) Счёт подтвердится, Should Be Paid = Exception  
   C) Счёт подтвердится, Should Be Paid = Yes, потому что заказано 100  
   D) Odoo автоматически вернёт количество 60
6. Сценарий: новый сотрудник говорит: «Открыл подтверждённый PO в Odoo 19 и не вижу кнопки Create Bill — наверное, у меня нет прав». Что ты ему ответишь? Какие три способа создать счёт по этому PO ты ему покажешь?

## Документация

- [Control policies (Purchase, Odoo 19)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/control_bills.html) — Control Policy, 3-way matching, Billing Status
- [Manage vendor bills (Purchase, Odoo 19)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/manage.html)
- [Vendor bills (Accounting, Odoo 19)](https://www.odoo.com/documentation/19.0/applications/finance/accounting/vendor_bills.html) — Auto-Complete, Purchase Matching
- [Credit notes and refunds (Accounting, Odoo 19)](https://www.odoo.com/documentation/19.0/applications/finance/accounting/customer_invoices/credit_notes.html)
- [Requests for quotation (Purchase, Odoo 19)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/rfq.html)
- Исходники 19.0: [product.py (purchase\_method)](https://github.com/odoo/odoo/blob/19.0/addons/purchase/models/product.py) · [purchase\_order.py (\_get\_invoiced, action\_create\_invoice)](https://github.com/odoo/odoo/blob/19.0/addons/purchase/models/purchase_order.py) · [purchase\_order\_line.py (qty\_to\_invoice)](https://github.com/odoo/odoo/blob/19.0/addons/purchase/models/purchase_order_line.py) · [account\_invoice.py (Auto-complete)](https://github.com/odoo/odoo/blob/19.0/addons/purchase/models/account_invoice.py) · [res\_config\_settings\_views.xml](https://github.com/odoo/odoo/blob/19.0/addons/purchase/views/res_config_settings_views.xml) · [коммит «upload bill»](https://github.com/odoo/odoo/commit/4030818414)
