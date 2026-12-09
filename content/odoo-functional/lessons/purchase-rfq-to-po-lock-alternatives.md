---
title: 'RFQ → PO: статусы, блокировка заказа и альтернативные RFQ'
slug: purchase-rfq-to-po-lock-alternatives
direction: odoo-functional
module: purchase
order: 10
level: intermediate
kind: lesson
est_minutes: 15
summary: 'RFQ → PO: статусы, блокировка заказа (в 19 вместо статуса Done), альтернативные RFQ. Модуль «Закупки (Purchase)», подготовка к Odoo 19 Functional Certification.'
outcomes:
- 'Подготовка: продукт и цена поставщика'
- 'Создание RFQ: ключевые поля'
- 'Статусы: полный жизненный цикл'
- Двухуровневое одобрение (Purchase Order Approval)
prerequisites: []
tags:
- purchase
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Requests for quotation (Purchase, Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/rfq.html
- title: Call for tenders — alternative RfQs (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/calls_for_tenders.html
- title: Manage vendor bills — bill control (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/manage.html
- title: Purchase & Vendor analysis dashboard (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/advanced/purchase_dashboard.html
- title: Odoo 19 Release Notes — Purchase
  url: https://www.odoo.com/odoo-19-release-notes
status: published
updated: 2026-12-09
lang: ru
---

## 1. Зачем этот урок

Начинаем модуль «Закупки». Это зеркало модуля «Продажи»: там мы продавали клиенту (котировка → заказ продажи), здесь покупаем у поставщика (запрос цены → заказ на закупку). Сегодня три темы:

- **RFQ → PO**: жизненный цикл документа `purchase.order` и все его статусы.
- **Одобрение и блокировка**: двухуровневое одобрение крупных заказов и блокировка подтверждённых заказов. В Odoo 19 блокировка стала флагом, а статуса «Locked/Done» больше нет.
- **Альтернативные RFQ**: запросить цену у нескольких поставщиков, сравнить строки и выбрать лучшее (call for tenders).

> Главная мысль урока: RFQ и PO — это **один и тот же документ** в разных статусах: **RFQ → RFQ Sent → (To Approve) → Purchase Order**, плюс **Cancelled**. Блокировка в 19 — это не статус, а отметка **Locked** на заказе в статусе Purchase Order. Альтернативные RFQ требуют настройки **Purchase Agreements**.

## 2. Термины

- **RFQ** (Request for Quotation, запрос коммерческого предложения) — документ, которым компания спрашивает у поставщика цену и сроки.
- **PO** (Purchase Order, заказ на закупку) — тот же документ после подтверждения (**Confirm Order**). Он обязывает купить. Со складом он создаёт приёмку (Receipt), потом по нему вводят счёт поставщика (Vendor Bill).
- **Buyer** — ответственный закупщик на заказе (поле на вкладке Other Information).

Меню: *Purchase ‣ Orders ‣ Requests for Quotation* (дашборд RFQ) и *Purchase ‣ Orders ‣ Purchase Orders* (только подтверждённые заказы).

## 3. Подготовка: продукт и цена поставщика

Чтобы RFQ заполнялся сам, настраивают продукт в *Purchase ‣ Products ‣ Products*:

- Галочка **Purchase** под названием продукта — продукт можно покупать.
- Вкладка **Inventory** → маршрут **Buy** (вкладка и маршруты видны только с приложением Inventory).
- Вкладка **Purchase** → **Add a line**: поставщик и его цена. Колонки по умолчанию: **Quantity**, **Unit Price**, **Delivery Lead Time**. Через иконку настроек колонок можно добавить **Vendor Product Code**, **Discount (%)**.
- Альтернатива: *Purchase ‣ Configuration ‣ Vendor Pricelists* → **New**.

Подробно цены поставщиков и сроки — в уроке 4.2.

## 4. Создание RFQ: ключевые поля

*Purchase ‣ Orders ‣ Requests for Quotation* → **New**:

- **Vendor** — поставщик (обязательно).
- **Vendor Reference** — номер документа поставщика (его заказ или накладная). Помогает сопоставить приёмку и PO.
- **Blanket Order** — появляется только с настройкой **Purchase Agreements** (урок 4.4).
- **Order Deadline** — дата, до которой поставщик должен подтвердить заказ. После неё RFQ считается просроченным (**Late**), но заказать всё равно можно.
- **Expected Arrival** — считается автоматически от Order Deadline и срока поставки (lead time) поставщика. Галочка **Ask confirmation** просит поставщика подтвердить дату доставки по email.
- **Deliver to** — тип операции приёмки (виден с настройкой **Storage Locations**). С настройкой **Dropshipping** можно выбрать Dropship и указать **Dropship address**.
- Вкладка **Products**: **Add a product** или **Catalog** (каталог товаров этого поставщика).

Для RFQ в другой валюте её нужно активировать в настройках Invoicing/Accounting.

## 5. Статусы: полный жизненный цикл

В Odoo 19 у `purchase.order` пять статусов. В строке статусов показаны три: RFQ, RFQ Sent, Purchase Order.

| Статус (UI) | Значение | Как попасть |
| --- | --- | --- |
| **RFQ** | Черновик запроса | New, или Set to Draft из Cancelled |
| **RFQ Sent** | Запрос отправлен поставщику | Send RFQ (email) или Print |
| **To Approve** | Ждёт одобрения менеджера | Confirm Order, если сработало правило одобрения |
| **Purchase Order** | Подтверждённый заказ | Confirm Order / Approve Order |
| **Cancelled** | Отменён | Cancel |

```text
RFQ ──Send RFQ / Print──► RFQ Sent ──Confirm Order──► Purchase Order
 │                           │                            ▲
 └──────Confirm Order────────┴──► To Approve ──Approve Order (менеджер)
Любой из них ──Cancel──► Cancelled ──Set to Draft──► RFQ
```

Что важно знать:

- Можно подтвердить заказ сразу из статуса **RFQ**, отправлять запрос не обязательно.
- Печать RFQ тоже переводит черновик в **RFQ Sent**, а не только отправка по email.
- После подтверждения поле **Order Deadline** заменяется на **Confirmation Date** (дата и время подтверждения).
- С приложением Inventory подтверждение PO сразу создаёт **приёмку**. На PO появляются smart-кнопка **Receipt** и кнопка **Receive**.
- Счёт поставщика создаётся по политике контроля счетов (On ordered / On received quantities) — это тема урока 4.3.
- На PO есть кнопки **Send PO** (отправить подтверждённый заказ) и **Acknowledge** (отметить, что поставщик подтвердил получение заказа).

::: note
Названия кнопок: в документации написано «Send by Email» и «Print RFQ», а в форме Odoo 19 кнопки называются **Send RFQ**, **Print** и **Send PO** (сверено по коду 19.0). Если на экзамене встретится один из вариантов, имеется в виду одно и то же действие.
:::

Дашборд RFQ показывает плашки: **To Send** (RFQ, ещё не отправленные поставщику), **Waiting** (отправлены, ждём подтверждения), **Late** (прошёл Order Deadline). Справа вверху показаны сводки по последним закупкам: сумма, сроки поставки и число отправленных RFQ.

## 6. Двухуровневое одобрение (Purchase Order Approval)

Путь: *Purchase ‣ Configuration ‣ Settings*, блок **Orders**, галочка **Purchase Order Approval** («Request managers to approve orders above a minimum amount»). Появляется поле **Minimum Amount** (по умолчанию **5 000** в валюте компании). Настройка задаётся для каждой компании отдельно.

Как работает:

- Пользователь нажимает **Confirm Order**. Если сумма заказа (Total, с налогами) **не меньше** Minimum Amount, заказ уходит в статус **To Approve**.
- Кнопку **Approve Order** видит только группа **Purchase: Administrator**. После одобрения заказ переходит в **Purchase Order**.
- Если Confirm Order нажимает сам администратор закупок, заказ подтверждается сразу, без шага To Approve.
- Сумма заказа в другой валюте сравнивается с порогом после пересчёта в валюту компании.

::: warning
Ловушка: порог сравнивается строго: «сумма \< Minimum Amount» — заказ проходит без одобрения. Заказ ровно на 5 000 при пороге 5 000 уйдёт в To Approve. И одобрение зависит от **группы прав** пользователя, а не от того, кто создал заказ.
:::

## 7. Блокировка заказов (Lock Confirmed Orders) — главное изменение 19

Путь: *Purchase ‣ Configuration ‣ Settings*, блок **Orders**, галочка **Lock Confirmed Orders** («Automatically lock confirmed orders to prevent editing»).

- С галочкой каждый заказ при подтверждении (или одобрении) автоматически получает отметку **Locked**. В форме появляется серый бейдж с замком **Locked**.
- **Статус при этом остаётся Purchase Order.** В Odoo 18 и раньше был отдельный статус `done` с подписью «Locked». В 19 его убрали, вместо него булево поле `locked`.
- У заблокированного заказа нельзя редактировать строки, условия оплаты и фискальную позицию. Кнопка **Cancel** скрыта, а отмена через код выдаёт ошибку «You must first unlock them».
- **Unlock** доступен только администратору закупок. После правки можно снова нажать **Lock**.
- Кнопка **Lock** на незаблокированном PO видна только при включённой настройке Lock Confirmed Orders.
- Блокировка не мешает приёмке и вводу счетов, она только защищает сам заказ от изменений.

```py
# addons/purchase/models/purchase_order.py (19.0), упрощённо
state = Selection([('draft','RFQ'), ('sent','RFQ Sent'), ('to approve','To Approve'),
                   ('purchase','Purchase Order'), ('cancel','Cancelled')])
locked = Boolean(help="Locked Purchase Orders cannot be modified.")

def button_approve(self):
    self.write({'state': 'purchase', 'date_approve': now()})
    self.filtered(lambda p: p.lock_confirmed_po == 'lock').write({'locked': True})
```

Это то же, что в Продажах (урок 3.1): там **Locked** тоже флаг, а не статус. Если в домене отчёта или фильтре когда-то был `state = 'done'` для закупок, в 19 его нужно заменить на `state = 'purchase' and locked = True`.

## 8. Отмена и удаление

- **Cancel** доступен в статусах RFQ, RFQ Sent, To Approve и Purchase Order, если заказ не заблокирован.
- Нельзя отменить заказ, у которого есть проведённые (не черновые и не отменённые) счета поставщика. Сначала отменяют счета.
- Если приёмка уже проведена, Odoo 19 всё равно отменит заказ. Проведённая приёмка останется, а в её чаттер запишется заметка, что связанный PO отменён. Непроведённые приёмки отменяются.
- Удалить можно только заказ в статусе **Cancelled** («you must cancel it first»). В release notes 19 сказано, что отменять и удалять PO теперь можно, чтобы убирать тестовые заказы.
- **Set to Draft** возвращает отменённый заказ в RFQ.

## 9. Альтернативные RFQ (call for tenders)

Настройка: *Purchase ‣ Configuration ‣ Settings*, блок **Orders**, галочка **Purchase Agreements** (устанавливает модуль `purchase_requisition`). Без неё на форме нет вкладки **Alternatives**.

Шаги по документации:

1. Создать RFQ для первого поставщика.
2. Вкладка **Alternatives** → **Create Alternative**. В окне выбрать **Vendor**. Галочка **Copy Products** включена по умолчанию и копирует продукты и количества из исходного RFQ. Без неё создаётся пустой RFQ.
3. Если поставщик указан в ценах поставщика на продукте, его цена подставится в альтернативу. Иначе цену правят вручную по ответу поставщика.
4. Уже существующий RFQ можно связать с группой: **Link to Existing RfQ**.
5. **Compare Product Lines** открывает страницу Compare Order Lines (по умолчанию сгруппирована по продукту). На лучшей строке жмут **Choose**. **Clear** обнуляет количество строки в её RFQ.
6. **Confirm Order** на выбранном RFQ открывает окно «What about the alternative Requests for Quotations?» с кнопками **Cancel Alternatives**, **Keep Alternatives** и **Discard**.

- **Cancel Alternatives** отменяет остальные альтернативы в статусах RFQ, RFQ Sent и To Approve.
- **Keep Alternatives** оставляет их открытыми, чтобы позже дозаказать у других поставщиков то, что выбрано по строкам.
- **Discard** закрывает окно без подтверждения.

::: note
**Новое в 19:** в окне Create Alternative можно выбрать **сразу несколько поставщиков**, и создастся по одному RFQ на каждого (в 18 был только один). Альтернатива берёт **валюту поставщика** и копирует **аналитическое распределение** исходного RFQ.
:::

## 10. Сценарий от начала до конца: «ВелоМастер»

Компания «ВелоМастер» (Минск) закупает комплектующие. Администратор закупок — Ольга, закупщик — Денис.

1. **Настройки** (Ольга): Purchase Order Approval с Minimum Amount = 5 000 BYN, Lock Confirmed Orders включён, Purchase Agreements включён.
2. **RFQ** (Денис): поставщик «ТрекПро», 40 колёс по 110 BYN = 4 400 BYN плюс 20% НДС, всего 5 280 BYN. Order Deadline — пятница, Ask confirmation включена.
3. **Альтернативы**: вкладка Alternatives → Create Alternative, выбраны сразу «ВелоСнаб» и «Колесо+» с Copy Products. Получились два RFQ с теми же строками. Денис отправляет все три запроса (Send RFQ), статусы стали RFQ Sent.
4. **Ответы**: «ВелоСнаб» — 100 BYN и срок 5 дней, «Колесо+» — 95 BYN, но 20 дней. Денис вводит цены, открывает Compare Product Lines и выбирает (Choose) строку «ВелоСнаб» — колёса нужны через неделю.
5. **Подтверждение**: на RFQ «ВелоСнаб» Денис жмёт Confirm Order, затем в окне выбирает **Cancel Alternatives**. «ТрекПро» и «Колесо+» отменены. Заказ стоит 4 000 + 20% = 4 800 BYN, это меньше порога, поэтому он сразу стал **Purchase Order** и получил отметку **Locked**. Создана приёмка.
6. **Одобрение**: на следующий день Денис заказывает рамы на 6 000 BYN. После Confirm Order заказ уходит в **To Approve**. Ольга видит его на дашборде, нажимает Approve Order, и заказ становится Purchase Order + Locked.
7. **Правка**: поставщик рам просит поменять количество. Денис не может править заблокированный заказ, и кнопки Unlock у него нет. Ольга жмёт **Unlock**, Денис меняет количество, Ольга снова жмёт **Lock**.

## 11. Что изменилось в Odoo 19 по теме

- Статус **Locked (done)** удалён. Блокировка — флаг `locked` при статусе Purchase Order, с бейджем Locked в форме.
- **Alternative RFQs**: можно создать сразу несколько альтернатив, с валютой поставщика и копией аналитики.
- **Cancel and delete purchase orders**: PO можно отменить и удалить, в том числе чтобы убрать тестовые заказы.
- **Group RFQs for vendors**: на карточке поставщика (вкладка Sales & Purchase) поле **Group RFQ** с вариантами On Order (по умолчанию), Daily, Weekly, Always. Работает только для автоматического пополнения, вручную созданные RFQ не группирует.
- **Improved RFQ dashboard and UX**.

## 12. Вопросы в стиле сертификации

1. Какие статусы есть у заказа на закупку в Odoo 19?  
   A) RFQ, RFQ Sent, To Approve, Purchase Order, Locked, Cancelled  
   B) RFQ, RFQ Sent, To Approve, Purchase Order, Cancelled  
   C) Draft, Sent, Purchase Order, Done, Cancelled  
   D) RFQ, Purchase Order, Received, Billed, Cancelled
2. Включена настройка Purchase Order Approval с Minimum Amount = 5 000. Обычный пользователь (Purchase: User) подтверждает заказ на 5 000 (Total). Что произойдёт?  
   A) Заказ сразу станет Purchase Order, потому что сумма не больше порога  
   B) Заказ перейдёт в To Approve  
   C) Odoo выдаст ошибку, и заказ останется в RFQ  
   D) Заказ станет Purchase Order, а менеджеру назначится активность
3. Включена Lock Confirmed Orders. Как выглядит подтверждённый заказ?  
   A) Статус Locked, редактирование запрещено  
   B) Статус Purchase Order с отметкой Locked: строки не редактируются, Cancel скрыт, снять блокировку может только Purchase Administrator  
   C) Статус Done, приёмку создать нельзя  
   D) Статус Purchase Order, но заблокирован только ввод счетов
4. Где включить вкладку Alternatives на RFQ?  
   A) Inventory ‣ Configuration ‣ Settings ‣ Dropshipping  
   B) Purchase ‣ Configuration ‣ Settings ‣ Purchase Agreements  
   C) Purchase ‣ Configuration ‣ Settings ‣ Purchase Order Approval  
   D) Она доступна всегда
5. Сценарий: ты отправил RFQ трём поставщикам через альтернативы, на странице Compare Product Lines выбрал болты у поставщика A и гайки у поставщика B. Подтверждаешь RFQ поставщика A. Какую кнопку выбрать в окне «What about the alternative Requests for Quotations?» и почему?
6. Сценарий: бухгалтер пытается отменить PO, по которому уже проведён счёт поставщика, а сам PO заблокирован. Что ему мешает и в каком порядке нужно действовать? Что станет с уже проведённой приёмкой, если заказ всё-таки отменят?

## Документация

- [Requests for quotation (Purchase, Odoo 19)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/rfq.html)
- [Call for tenders — alternative RfQs (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/calls_for_tenders.html)
- [Manage vendor bills — bill control (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/manage_deals/manage.html)
- [Purchase & Vendor analysis dashboard (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/purchase/advanced/purchase_dashboard.html)
- [Odoo 19 Release Notes — Purchase](https://www.odoo.com/odoo-19-release-notes)
- Исходники 19.0: [purchase\_order.py](https://github.com/odoo/odoo/blob/19.0/addons/purchase/models/purchase_order.py) · [res\_config\_settings.py](https://github.com/odoo/odoo/blob/19.0/addons/purchase/models/res_config_settings.py) · [purchase\_requisition\_create\_alternative.py](https://github.com/odoo/odoo/blob/19.0/addons/purchase_requisition/wizard/purchase_requisition_create_alternative.py)
