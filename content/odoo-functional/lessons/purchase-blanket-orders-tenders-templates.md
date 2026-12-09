---
title: Бланкетные заказы, тендеры, шаблоны закупок
slug: purchase-blanket-orders-tenders-templates
direction: odoo-functional
module: purchase
order: 40
level: intermediate
kind: lesson
est_minutes: 15
summary: Бланкетные заказы, тендеры, шаблоны закупок. Модуль «Закупки (Purchase)», подготовка к Odoo 19 Functional Certification.
outcomes:
- Форма Purchase Agreement
- 'Blanket Order: как он работает'
- Purchase Template
- Тендер = альтернативные RFQ
prerequisites: []
tags:
- purchase
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Blanket orders (Purchase, Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/blanket_orders.html
- title: Purchase templates (Purchase, Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/purchase_templates.html
- title: Call for tenders (Purchase, Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/calls_for_tenders.html
- title: Requests for quotation (Purchase, Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/rfq.html
status: published
updated: 2026-12-09
lang: ru
---

## 1. Зачем этот урок

В уроках 4.1–4.3 мы разобрали один заказ: RFQ → PO → счёт. В жизни закупщик редко работает с «одиночными» заказами. Чаще бывает так:

- С поставщиком подписан **годовой договор**: 400 кресел по фиксированной цене, забираем партиями. Это **Blanket Order** (рамочный, «бланкетный» заказ).
- Каждый месяц покупаем **один и тот же набор** (бумага, картриджи, вода), иногда у разных поставщиков. Это **Purchase Template** (шаблон закупки).
- Перед крупной разовой покупкой надо **собрать предложения** от нескольких поставщиков и выбрать лучшее. Это **call for tenders** (тендер). В Odoo 19 он делается через **альтернативные RFQ** (Alternatives).

Все три инструмента живут в одном модуле `purchase_requisition` (Purchase Agreements).

> Главная мысль урока: **Purchase Agreement** в Odoo 19 бывает только двух типов: **Blanket Order** (один поставщик, фиксированные цены, общий объём, учёт «сколько уже заказано») и **Purchase Template** (повторяемый набор строк с количествами, поставщик необязателен). **Тендер** — это не тип соглашения, а группа связанных **альтернативных RFQ** с экраном сравнения строк.

## 2. Термины

- **Purchase Agreement** (соглашение о закупке) — документ `purchase.requisition`. Поле **Agreement Type**: **Blanket Order** или **Purchase Template**.
- **Blanket Order** (BO) — долгосрочное соглашение с одним поставщиком о поставках по заранее согласованным ценам. Номер вида **BO00001**.
- **Purchase Template** (PT) — шаблон для повторяющихся RFQ: продукты, количества, цены. Номер вида **PT00001**.
- **Call for tenders** (тендер, запрос предложений) — пригласить нескольких поставщиков дать цену на одно и то же и выбрать лучшее. В Odoo 19 = **альтернативные RFQ**.
- **Alternative RFQs** — несколько RFQ разным поставщикам, связанных в одну группу (технически `purchase.order.group`). Видны на вкладке **Alternatives**.
- **Ordered** — колонка в строке Blanket Order: сколько уже заказано по этому соглашению в **подтверждённых** PO.

## 3. Настройка

*Purchase ‣ Configuration ‣ Settings*, блок **Orders**:

- **Purchase Agreements** — подсказка в настройках «Manage blanket orders and purchase templates». Галочка устанавливает модуль `purchase_requisition` и открывает меню *Purchase ‣ Orders ‣ Purchase Agreements*.
- Под ней, когда галочка стоит, появляется подпункт **Purchase Alternatives** — «Link RFQs together and compare them». Он даёт пользователям группу **Manage Purchase Alternatives**, и только тогда на форме RFQ видна вкладка **Alternatives**.
- **Save**.

::: warning
**Уточнение к уроку 4.1.** Там я написал, что для вкладки Alternatives достаточно галочки Purchase Agreements, так же пишет и документация 19. По исходникам 19 этого мало: вкладка `alternative_pos` показывается только группе `purchase_requisition.group_purchase_alternatives`. Её включает отдельный подпункт **Purchase Alternatives** (так сделано с версии 17, «no longer visible by default»). Нет вкладки — проверь этот подпункт.
:::

Если установлен Inventory, ставится ещё и связка `purchase_requisition_stock`. Она добавляет в соглашение поле **Operation Type** (тип приёмки, по умолчанию входящий тип склада) и колонку **OTD** (On-Time Delivery, процент поставок вовремя) в списке альтернатив и на странице сравнения. Operation Type на форме виден только при включённых **Multi-Step Routes**.

## 4. Форма Purchase Agreement

*Purchase ‣ Orders ‣ Purchase Agreements* → **New**. Поля:

- **Vendor** — для Blanket Order **обязателен**, после подтверждения не меняется. Для Purchase Template необязателен: пустое поле = шаблон для любых поставщиков.
- **Buyer** — ответственный закупщик, по умолчанию ты.
- **Agreement Type** — Blanket Order (по умолчанию) или Purchase Template. Менять можно только в черновике. При смене типа соглашение получает новый номер из своей последовательности (BO… ↔ PT…).
- **Currency** — по умолчанию валюта закупки поставщика, иначе валюта компании (поле видно при мультивалютности).
- **Agreement Validity** (From … to …) — только у Blanket Order. Дата окончания не может быть раньше даты начала.
- **Reference** — внешний номер (например, номер договора у поставщика).
- **Company** — в мультикомпании.
- Вкладка **Products**: Product, Quantity, **Ordered** (только у BO), Unit, Unit Price; ниже **Terms and Conditions**. Условия копируются в поле условий RFQ.

Кнопки и статусы:

**Blanket Order:**

- Статусы: **Draft → Confirmed → Closed** (+ Cancelled), статусная строка видна.
- **Confirm**: у каждой строки Quantity > 0 и Unit Price > 0, иначе ошибка.
- Кнопки после подтверждения: **New Quotation**, **Close**, **Cancel**; смарт-кнопка **RFQs/Orders**.

**Purchase Template:**

- Статусная строка скрыта, по сути Draft / Confirmed (+ Cancelled).
- **Confirm**: нужна хотя бы одна строка (это общее правило для обоих типов).
- Кнопки после подтверждения: **New Quotation**, **Cancel**; кнопки **Close** нет; смарт-кнопка **RFQs/Orders**.

Удалить можно только соглашение в статусе Draft или Cancelled. После Cancel есть **Reset to Draft**.

## 5. Blanket Order: как он работает

**Confirm.** Odoo проверяет количество и цену каждой строки и для каждой строки **создаёт строку прайс-листа поставщика** (`product.supplierinfo`) на вкладке Purchase продукта: Vendor, Price и поле **Agreement** со ссылкой на соглашение. Документация называет это блоком «Replenishment»: эта строка нужна автоматическому пополнению.

::: note
**Цены в Blanket Order задаются вручную.** Существующие цены поставщика в строки соглашения не подставляются. Не задашь Unit Price — останется 0, и Confirm выдаст ошибку «You cannot confirm a blanket order with lines missing a price.»
:::

**New Quotation.** Кнопка на подтверждённом BO открывает новый RFQ, уже связанный с соглашением (поле **Agreement** на RFQ):

- Vendor = поставщик соглашения, и поменять его **нельзя** (поле только для чтения).
- Строки = все продукты соглашения с ценой из соглашения, но **Quantity = 0**. Закупщик сам вводит, сколько берёт в этот раз, а лишние строки удаляет.
- Order Deadline = сегодня или дата начала соглашения, если она в будущем.
- В Source Document пишется номер BO, в условия копируются Terms and Conditions, в чаттере RFQ появляется ссылка на соглашение.

Связать уже открытый RFQ можно и руками: на RFQ поле **Agreement** (рядом с Vendor Reference) предлагает только **подтверждённые** соглашения этого поставщика или без поставщика.

**Колонка Ordered.** Считает количество по продукту во всех связанных PO в статусе **Purchase Order**. RFQ и отменённые не считаются. Odoo **не запрещает** заказать больше, чем в соглашении: превышение видно по Ordered > Quantity, но ошибки нет.

**Срок действия.** Agreement Validity информационное. По истечении To соглашение **не закрывается само** и не блокирует RFQ. В списке соглашений дата окончания просто подсвечивается красным. Закрывает закупщик.

**Изменения после подтверждения.** Продукты, количества и цены можно править. Новая цена сразу пишется в связанную строку прайс-листа поставщика. Цену 0 или меньше на подтверждённом BO поставить нельзя.

**Close.** Нельзя закрыть, пока есть связанные RFQ в статусах RFQ, RFQ Sent или To Approve (ошибка «To close this purchase requisition, cancel related Requests for Quotation…»). При закрытии строки прайс-листа, созданные соглашением, **удаляются**. Статус → **Closed**.

**Cancel.** Удаляет строки прайс-листа соглашения и отменяет связанные RFQ **в статусе RFQ** (черновики). В Odoo 19 подтверждённые PO и уже отправленные RFQ не трогаются, а в 18 отменялись все связанные заказы.

**При создании BO** на поставщика, у которого уже есть подтверждённый Blanket Order, Odoo покажет предупреждение «There is already an open blanket order for this supplier…». Это только предупреждение.

### Blanket Order и пополнение

Строка прайс-листа с полем Agreement работает так:

- **Ручной RFQ без соглашения** эти строки не использует: Odoo подбирает цену только из «обычных» строк поставщика или из строк того соглашения, с которым связан RFQ.
- **Автопополнение** (правило min/max, MTO; урок 4.5 и модуль 5) может выбрать такую строку как поставщика. Тогда созданный RFQ автоматически привязывается к соглашению: Agreement = BO, Vendor Reference = номер BO, валюта из соглашения. Новые потребности добавляются в открытый RFQ того же соглашения.

## 6. Purchase Template

Для повторяющихся закупок одного набора. Создание то же: *Purchase Agreements ‣ New*, **Agreement Type = Purchase Template**, Vendor можно оставить пустым, строки → **Confirm**.

Отличия от Blanket Order:

- **Количества копируются в RFQ**. New Quotation создаёт RFQ сразу с количествами шаблона, их можно поменять.
- **Поставщик необязателен**. Если в шаблоне его нет, Vendor выбираешь в RFQ. Один шаблон годится для разных поставщиков, а Blanket Order всегда для одного (документация: blanket order — «a large order split into several deliveries»).
- **Цена в черновике шаблона**: если указан Vendor, Odoo сам подставляет цену из прайс-листа этого поставщика (с учётом количества и единицы), а если её нет — себестоимость продукта (Cost). Без поставщика цену вводят вручную.
- Нет дат действия (при переключении на Purchase Template они очищаются), нет колонки Ordered, нет Close, Confirm **не создаёт** строк прайс-листа.

## 7. Тендер = альтернативные RFQ

Отдельного типа «Call for Tenders» в Agreement Type нет (он был в старых версиях, с 17 его заменили альтернативы). Процесс по документации 19 «Call for tenders»:

1. Создать обычный RFQ первому поставщику (урок 4.1).
2. Вкладка **Alternatives** → **Create Alternative**. В окне: **Vendor** (в 19 можно выбрать **несколько**, по одному RFQ на каждого), **Copy Products** (по умолчанию включено: копирует продукты и количества; выключено — пустой RFQ). Если у поставщика или продукта есть предупреждение Purchase Warning, оно показывается в окне. → **Create Alternative**.
3. Цена в альтернативе берётся из прайс-листа этого поставщика, если он там есть, иначе её вводят по ответу поставщика.
4. Чужой, уже существующий RFQ можно связать: вкладка Alternatives → **Link to Existing RfQ**. Убрать из группы — крестик в строке.
5. В списке альтернатив: Vendor, (OTD), Reference, Expected Arrival, Total, Status. Сортировка по сумме в валюте компании, потом по дате.

### Compare Product Lines

На вкладке Alternatives кнопка **Compare Product Lines** открывает **Compare Order Lines**: все строки всех альтернатив, сгруппированные по продукту.

- Зелёным подсвечиваются лучшие значения: **Total** (минимальная сумма строки в валюте компании), **Unit Price** (минимальная цена за единицу) и **Expected Arrival** (самая ранняя дата). Учитываются только строки с количеством > 0 и не в статусах Cancelled / Purchase Order.
- **Choose** на строке = выбрать этого поставщика для этого продукта: Odoo **обнуляет количество** этого продукта во всех других альтернативах.
- **Clear** = обнулить количество в этой строке. Отметить несколько строк → **Clear Selected**. В подтверждённых PO количества не обнуляются.

### Подтверждение

**Confirm Order** на RFQ, у которого есть открытые альтернативы, открывает окно **«What about the alternative Requests for Quotations?»**:

- **Cancel Alternatives** — подтвердить этот заказ и отменить остальные открытые альтернативы (RFQ / RFQ Sent / To Approve).
- **Keep Alternatives** — подтвердить этот заказ, а альтернативы оставить открытыми: нужно, когда часть продуктов ты берёшь у другого поставщика.
- **Discard** — ничего не подтверждать.

::: note
**Правило разделённого тендера:** если по строкам выбрано несколько поставщиков, на первом подтверждении жми **Keep Alternatives**, иначе нужный второй RFQ отменится. **Cancel Alternatives** жмёшь на последнем подтверждаемом RFQ.
:::

## 8. Сценарий от начала до конца: «ОфисКомфорт»

Продолжаем с компанией из уроков 4.2–4.3. Сегодня 30.11.2026. Закупщик — Денис, валюта закупок — USD.

**Шаг 1. Настройки.** *Purchase ‣ Configuration ‣ Settings* → **Purchase Agreements** + подпункт **Purchase Alternatives** → Save.

**Шаг 2. Годовой договор.** С Wood Corner подписан договор на 2027 год: 400 кресел Ergo Chair по 85 USD (вместо обычных 88). *Purchase Agreements ‣ New*: Vendor = Wood Corner, Agreement Type = Blanket Order, Agreement Validity 01.01.2027 – 31.12.2027, Reference = «Договор WC-2027». Строка: Ergo Chair, Quantity 400, Unit Price **85** (сам вводит, Odoo не подставит). **Confirm** → BO00001 Confirmed. На продукте во вкладке Purchase появилась строка Wood Corner · 85 USD · Agreement BO00001.

**Шаг 3. Первая партия.** В январе на BO00001 → **New Quotation**. RFQ: Vendor Wood Corner (не меняется), Ergo Chair **0** × 85. Денис ставит 150 → **Confirm Order**. В BO: Ordered = **150** из 400.

**Шаг 4. Автопополнение.** На Ergo Chair правило min/max. Склад опустел, планировщик создал RFQ у Wood Corner по 85 USD, уже с Agreement = BO00001 и Vendor Reference = BO00001. Денис подтверждает 100 штук → Ordered = 250.

**Шаг 5. Шаблон для офиса.** Каждый месяц нужно: бумага A4 — 50 пачек, картриджи — 10, вода 19 л — 30 бутылей. *New* → Agreement Type = **Purchase Template**, Vendor пусто, строки с количествами и ценами → **Confirm** → PT00001. В декабре: New Quotation → RFQ уже с 50/10/30 → Vendor = «Канц-Плюс» → убрал воду (её возят другие) → Confirm Order. Воду — второй RFQ из того же шаблона другому поставщику.

**Шаг 6. Тендер.** Нужно 30 мониторов и 30 док-станций. RFQ P00051 у «ТехноМир». Вкладка Alternatives → Create Alternative → Vendors «ДиджиСток» и «Мегабайт», Copy Products ✔ → два RFQ. Все три отправлены (Send RFQ), поставщики прислали цены, Денис вписал их в строки.

**Шаг 7. Сравнение.** Compare Product Lines: мониторы дешевле всего у «ДиджиСток» (зелёный Total), доки — у «Мегабайт», но «ТехноМир» привезёт раньше всех (зелёный Expected Arrival). Срок не критичен: **Choose** на мониторах «ДиджиСток» и на доках «Мегабайт». Количества в остальных строках стали 0.

**Шаг 8. Подтверждение.** RFQ «ДиджиСток» → Confirm Order → окно → **Keep Alternatives** (иначе отменится «Мегабайт»). RFQ «Мегабайт» → Confirm Order → **Cancel Alternatives** → «ТехноМир» отменён.

**Шаг 9. Конец года.** 31.12.2027 BO00001 сам не закроется. Денис проверяет, что связанных черновиков нет (или отменяет их), → **Close**. Строка прайс-листа 85 USD с Agreement BO00001 удалена, дальше снова работает обычная цена 88.

## 9. Что изменилось в Odoo 19 по теме

- **Create Alternative для нескольких поставщиков сразу** (поле Vendor стало многозначным). Альтернатива теперь берёт валюту закупки и платёжные условия своего поставщика и копирует аналитическое распределение строк (в 18 этого не было).
- **Нет «блокирующих» предупреждений**: окно Create Alternative только показывает Purchase Warning. В 18 блокирующее предупреждение не давало создать альтернативу.
- **Cancel соглашения** отменяет только связанные RFQ в статусе RFQ; в 18 отменялись все связанные заказы.
- Статуса **Done** у PO больше нет (урок 4.1): Ordered считает только статус Purchase Order, а сравнение исключает Cancelled и Purchase Order.
- Из списков PO убрали иконку **Has Alternatives** и фильтр «Requisition». Осталась группировка **Group By ‣ Agreement**.
- Единица в строке RFQ из соглашения = единица строки соглашения (в 19 убрана отдельная единица закупки продукта). При смене продукта или единицы в строке BO связанная строка прайс-листа обновляется.
- Неизменно с 17: только два типа соглашений (Blanket Order и Purchase Template), а Alternatives включаются отдельным подпунктом.

## 10. Технический взгляд (для разработчика)

```py
# purchase_requisition
purchase.requisition
  requisition_type = [('blanket_order','Blanket Order'), ('purchase_template','Purchase Template')]
  state = draft | confirmed | done ('Closed') | cancel
  name: ir.sequence 'purchase.requisition.blanket.order' (BO) / '...purchase.template' (PT)
  action_confirm()  # BO: qty>0 и price>0 → line._create_supplier_info()
  action_done()     # ошибка, если PO в draft/sent/to approve; unlink supplierinfo
  action_cancel()   # unlink supplierinfo; button_cancel() только для PO state == 'draft'
purchase.requisition.line.qty_ordered  # Σ product_qty по PO state == 'purchase'

purchase.order.requisition_id   # onchange: строки, qty = line.product_qty для PT, 0 для BO
purchase.order.purchase_group_id / alternative_po_ids   # группа альтернатив
get_tender_best_lines()         # best price (price_total_cc), unit price, date_planned
product.supplierinfo.purchase_requisition_id   # _prepare_sellers фильтрует по order.requisition_id
# purchase_requisition_stock: stock.rule._prepare_purchase_order → requisition_id, partner_ref
res.config.settings.group_purchase_alternatives → group 'Manage Purchase Alternatives'
```

## 11. Вопросы для самопроверки

1. Какие значения есть в поле Agreement Type у Purchase Agreement в Odoo 19?  
   A) Blanket Order и Call for Tenders  
   B) Blanket Order и Purchase Template  
   C) Blanket Order, Purchase Template и Call for Tenders  
   D) Только Blanket Order
2. Ты нажимаешь New Quotation на подтверждённом Blanket Order (Ergo Chair 400 × 85) и на подтверждённом Purchase Template (бумага 50 × 4). Какие количества будут в строках новых RFQ?  
   A) В обоих RFQ количества скопируются: 400 и 50  
   B) Из Blanket Order — 0, из Purchase Template — 50  
   C) Из Blanket Order — 400, из Purchase Template — 0  
   D) В обоих 0, количество всегда вводится вручную
3. У Blanket Order Agreement Validity заканчивается 31.12.2026. Сегодня 15.01.2027, закупщик создаёт из него новый RFQ. Что произойдёт?  
   A) Odoo выдаст ошибку: срок соглашения истёк  
   B) Соглашение автоматически перешло в Closed, кнопки New Quotation нет  
   C) RFQ создастся: дата окончания не блокирует, она только подсвечена красным в списке, закрывать нужно вручную  
   D) RFQ создастся, но цены будут взяты из обычного прайс-листа поставщика
4. Сценарий: по Blanket Order три подтверждённых PO и один RFQ в статусе RFQ Sent. Закупщик жмёт Close. Что произойдёт и что ему делать? Что станет со строкой прайс-листа поставщика, созданной соглашением?
5. Ты включил Purchase Agreements, но на форме RFQ нет вкладки Alternatives. Самая вероятная причина?  
   A) Альтернативы есть только в Enterprise  
   B) Не включён подпункт Purchase Alternatives (группа Manage Purchase Alternatives)  
   C) Альтернативы доступны только для RFQ, созданных из Blanket Order  
   D) Нужно включить Multi-Step Routes
6. Сценарий: тендер на 30 мониторов и 30 док-станций у трёх поставщиков (A, B, C) через альтернативы. Мониторы хочешь купить у A, доки у B, C не нужен. Опиши по шагам, что делаешь на странице Compare Product Lines и какую кнопку выбираешь в окне «What about the alternative Requests for Quotations?» при подтверждении A и при подтверждении B. Что будет с RFQ поставщика C?

## Документация

- [Blanket orders (Purchase, Odoo 19)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/blanket_orders.html)
- [Purchase templates (Purchase, Odoo 19)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/purchase_templates.html)
- [Call for tenders (Purchase, Odoo 19)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/calls_for_tenders.html) — Create Alternative, Compare Product Lines, Cancel/Keep Alternatives
- [Requests for quotation (Purchase, Odoo 19)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/rfq.html)
- Исходники 19.0: [purchase\_requisition.py](https://github.com/odoo/odoo/blob/19.0/addons/purchase_requisition/models/purchase_requisition.py) · [purchase.py (alternatives, onchange)](https://github.com/odoo/odoo/blob/19.0/addons/purchase_requisition/models/purchase.py) · [purchase\_requisition\_create\_alternative.py](https://github.com/odoo/odoo/blob/19.0/addons/purchase_requisition/wizard/purchase_requisition_create_alternative.py) · [res\_config\_settings\_views.xml](https://github.com/odoo/odoo/blob/19.0/addons/purchase_requisition/views/res_config_settings_views.xml) · [purchase\_requisition\_stock/models/stock.py](https://github.com/odoo/odoo/blob/19.0/addons/purchase_requisition_stock/models/stock.py) · [коммит 17.0 «purchase template»](https://github.com/odoo/odoo/commit/c344f8e36c)
