---
title: Предоплата, вехи (milestones), время и материалы
slug: sales-down-payments-milestones-time-materials
direction: odoo-functional
module: sales
order: 50
level: intermediate
kind: lesson
est_minutes: 15
summary: Предоплата, вехи (milestones), время и материалы. Модуль «Продажи (Sales)», подготовка к Odoo 19 Functional Certification.
outcomes:
- 'Предоплата: мастер Create Invoice'
- 'Вехи: политика Based on Milestones'
- Время и материалы
prerequisites: []
tags:
- sales
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Down payments (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/sales/invoicing/down_payment.html
- title: Invoice project milestones (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/sales/invoicing/milestone.html
- title: Project milestones (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/services/project/project_management/project_milestones.html
- title: Invoicing based on time and materials (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/sales/invoicing/time_materials.html
- title: Invoicing policies (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/sales/invoicing/invoicing_policy.html
- title: Track and bill time (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/services/helpdesk/advanced/track_and_bill.html
- title: 'Odoo 19 Release Notes: Down payment Account'
  url: https://www.odoo.com/odoo-19-release-notes
status: published
updated: 2026-12-09
lang: ru
---

## 1. Зачем этот урок

В уроке 3.4 мы разобрали, **когда строка вообще готова к обычному счёту**: для **Ordered quantities** / **Prepaid/Fixed Price** — сразу после подтверждения заказа, для **Delivered quantities** — когда появилось Delivered. Сегодня три способа выставлять деньги **не одним обычным счётом на готовые строки**.

- **Down payment** — предоплата: отдельный счёт на процент или фиксированную сумму **от заказа**, ещё до того как строки «созрели» для Regular invoice.
- **Based on Milestones** — услуга выставляется порциями, когда в проекте отмечают достигнутую веху.
- **Based on Timesheets** плюс перевыставление расходов и закупок — классические «время и материалы».

> Главная мысль урока: предоплата, вехи и T&M — это не взаимозаменяемые кнопки. Предоплата живёт в мастере **Create Invoice** на заказе и не равна условиям оплаты (Payment Terms). Вехи и табели — это политики **на услуге**: они наполняют колонку **Delivered**, после чего продавец сам нажимает **Create Invoice**. Достижение вехи счёт автоматически не создаёт.

## 2. Предоплата: мастер Create Invoice

После того как котировка стала заказом (статус **Sales Order**), на форме появляется кнопка **Create Invoice**. Она открывает мастер **Create invoice(s)**. В поле **Create Invoice** три варианта:

- **Regular invoice** — обычный счёт по строкам, которые уже можно выставить (урок 3.4);
- **Down payment (percentage)** — процент от суммы заказа;
- **Down payment (fixed amount)** — фиксированная сумма.

Для обоих типов предоплаты сумму (или процент) вводят в поле **Down Payment** и нажимают **Create Draft**. Счёт всегда сначала черновик: его можно проверить и только потом нажать **Confirm**.

::: warning
Предоплата — это **не** Payment Terms и не план рассрочки. Если один уже выставленный счёт нужно оплатить несколькими платежами, для этого на счёте ставят условие оплаты с рассрочкой (installment plan). Down payment создаёт **отдельный счёт-предоплату**, а остаток выставляют следующим счётом.
:::

На черновике предоплата видна как строка **Down Payment** во вкладке **Invoice Lines**. После **Confirm** на заказе во вкладке **Order Lines** появляется секция **Down Payments** с этой предоплатой. Оплату регистрируют кнопкой **Pay** → в мастере **Create Payment**. На счёте появится зелёный баннер **In Payment** или **Paid** — какой именно, зависит от настроек базы и того, нужно ли подтверждать платежи вручную.

Если всплывает ошибка **Invalid Operation**, документация просит проверить политику счетов: иногда она требует доставку, прежде чем выставлять счёт. При этом, как мы видели в 3.4, когда обычных строк «к счёту» ещё нет, мастер часто открывается сразу на **Down payment (percentage)**: Regular invoice в таком состоянии падает с «No items are available to invoice», а предоплату выставить ещё можно.

### 100% предоплата — это не обычный счёт на всю сумму

Можно указать 100% в **Down payment (percentage)**. Это **не то же самое**, что **Regular invoice** на весь заказ.

- После обычного счёта на всю сумму кнопку **Create Invoice** на заказе больше не показывают: дополнительных счетов не будет.
- После предоплаты даже на 100% кнопка **Create Invoice** **остаётся**. Система рассчитывает, что позже создадут ещё один счёт, чтобы закрыть заказ (предоплату зачесть / довести заказ до конца).

Это типичный экзаменационный крючок: «клиент уже заплатил 100%» не значит, что поток предоплаты на этом юридически и в системе завершён так же, как Regular invoice.

### Второй счёт: Already invoiced и остаток

Когда предоплата проведена и клиент готов закрыть остаток, снова **Create Invoice**. В мастере появляется новое поле **Already invoiced**. Выбирают **Regular invoice** — черновик строится на сумму, которую ещё нужно выставить; она видна в поле **Amount Due**. Дальше снова **Create Draft** → **Confirm** → при необходимости **Pay**.

### Пересечение с политикой «по доставленному»

Документация отдельно разбирает предоплату для продукта с **Delivered quantities**. Если стоимость товара **больше** предоплаты (в примере — 50%), обычный счёт на остаток сделать можно. Если товар стоит **меньше**, чем уже выставленная предоплата, зачесть предоплату в момент выставления остатка нельзя: в Odoo у счёта не может быть отрицательного итога.

Если к этому моменту **ничего не доставлено**, создаётся **Credit Note**, которая сторнирует черновик, появившийся после предоплаты. Чтобы пройти этот путь, нужен установленный Inventory (чтобы подтвердить доставку) либо Delivered вводят на заказе вручную.

::: tip
Практическое следствие: предоплату «на всякий случай» при политике delivered легко сделать, а аккуратно закрыть заказ, пока Delivered меньше уже выставленной предоплаты, — уже нет. Сначала доставка (или ручной Delivered), потом Regular invoice на остаток.
:::

### Счёт дохода по предоплате

Чтобы на черновике предоплаты была колонка **Account**, должно быть установлено приложение Accounting. Путь к счёту: *Sales ‣ Orders ‣ Orders*, заказ, smart button **Invoices**, открыть черновик, в колонке **Account** — стрелка и **Search more…** (выбрать существующий счёт) или **New** (создать). **Проведённую** (posted) предоплату так менять нельзя.

В Odoo 19 дефолтный счёт для предоплаты больше не живёт на категории продукта. По [Release Notes](https://www.odoo.com/odoo-19-release-notes): поле **Down payment Account** перенесено с **Product Category** в **Accounting Settings** (*Accounting ‣ Configuration ‣ Settings*).

## 3. Вехи: политика Based on Milestones

Вехи нужны, когда услугу с фиксированной ценой выставляют **по этапам**, а не целиком сразу и не в самом конце. Политика задаётся на продукте, прогресс ведут в Project, а счёт делают из Sales.

### Карточка услуги

*Sales ‣ Products ‣ Products* → **New** (или открыть услугу). **Product Type** = **Service**. Появляется поле **Create on Order**:

- **Project** — при подтверждении заказа создаётся проект;
- **Project & Task** (в документации по вехам то же значение иногда написано как **Project and Task**) — проект и задача;
- **Task** — только задача; тогда появляется поле **Project**, куда выбирают уже существующий проект.

Можно указать **Project Template**. На шаблоне вехи уже могут быть заведены, но поле **Quantity (%)** на каждом **вновь созданном** из шаблона проекте нужно проверить и при необходимости проставить вручную — документация это подчёркивает отдельно.

**Invoicing Policy** = **Based on Milestones**. Тогда Delivered на строке заказа обновляется, когда веху отмечают достигнутой.

::: warning
**Based on Milestones** в списке политики есть, только если в базе уже есть хотя бы один проект с включёнными вехами. Без этого пункта в выпадающем списке не будет.
:::

Сами вехи на проекте включают так: карточка проекта в Project, меню ⋮ → **Settings**, блок **Tasks Management**, галочка **Milestones**. Для проекта, который создался из заказа с услугой «по вехам», вехи включаются автоматически.

Создать веху: ⋮ на карточке проекта → **Milestones** → **New** → **Name**, при желании **Deadline** → **Save**. Для выставления счетов важны два поля:

- **Sales Order Item** — подтягивается само (строка заказа);
- **Quantity (%)** — доля заказанного количества, которая станет Delivered, когда веху отметят как достигнутую.

Задачу можно привязать к вехе полем **Milestone** на задаче. Если все связанные задачи в статусе **Done** или **Cancelled**, веха сама становится **Reached** (Project ‣ Settings ‣ Milestones). Галочку **Reached** можно поставить и вручную: на связанные задачи это не влияет.

### Как выставить счёт по вехе

После продажи услуги на заказе появляется smart button **Milestones**. Там можно смотреть, править и создавать вехи, а также менять **Delivered %** — это доля стоимости заказа, которая уйдёт в счёт, когда веха достигнута.

Отметить веху можно в Project или прямо отсюда: колонка **Reached**. Затем **View Sales Order** (или хлебные крошки). Колонка **Delivered** на строке заказа должна вырасти на Quantity (%) этой вехи.

> Достижение вехи **не создаёт счёт**. Оно только говорит заказу: эта доля уже «доставлена» и готова к выставлению. Счёт продавец делает сам: **Create Invoice**. Так можно идти по вехам, пока услуга не будет выставлена целиком.

## 4. Время и материалы

T&M берут, когда объём заранее плохо оценивается или требования плывут. Это не fixed-price: клиент платит за фактическое время, а также за согласованные расходы и закупки, которые вы перевыставляете.

### Что включить заранее

Нужны приложения **Project** и **Accounting**.

- *Accounting ‣ Configuration ‣ Settings*, секция **Analytics**: включить **Analytic Accounting**, сохранить.
- *Project ‣ Configuration ‣ Settings*, секция **Time Management**: включить **Timesheets**, сохранить.

Без аналитики дальше не склеить расходы и закупки с заказом. Без табелей не из чего наполнять Delivered по часам.

### Услуга «по табелям»

Только продукт с **Product Type** = **Service**. На вкладке **General Information**:

- **Invoicing Policy** = **Based on Timesheets**;
- **Create on Order**, как правило, **Project & Task** (новый проект и задача при подтверждении заказа). Либо **Task** — тогда указать существующий **Project**.

Подтвердили заказ — на форме появляются smart buttons **Projects** и **Tasks**. Время вносят на задаче, вкладка **Timesheets**: **Add a line**, поля **Date**, **Employee**, по желанию **Description**, обязательно **Hours Spent**. Часы сразу отражаются:

- в поле **Allocated Time** (в верхней части задачи) как процент выполнения выделенных часов;
- числами **Hours Spent** и **Remaining Hours** внизу вкладки Timesheets.

На заказе те же часы попадают в колонку **Delivered**, появляется smart button **Recorded Hours**. Дальше **Create Invoice** → **Regular invoice** → в документации по T&M кнопка мастера названа **Create Draft Invoice** (в мастере предоплаты та же кнопка — **Create Draft**). В черновике во **Invoice Lines** видно выполненную работу. Документация отдельно просит смотреть колонку **Analytic Distribution**: от неё зависит, корректно ли потом сядут расходы и закупки.

### Расходы, которые перевыставляют клиенту

Нужно приложение **Expenses**. Новый расход: *Expenses* → **New**. Заполняют **Description**, **Category** (категории — *Expenses ‣ Configuration ‣ Expense Categories*), **Total**, налоги, **Employee**, **Paid By** (сотрудник к возмещению или компания).

Ключевая связка с заказом — два поля:

- **Customer to Reinvoice** — нужный sales order;
- **Analytic Distribution** — та же аналитика заказа.

::: warning
В поле **Analytic Distribution** соответствующий заказ появится как вариант, **только если** в заказе есть услуга с политикой **Timesheets**, **Milestones** или **Delivered Quantities**. На заказе из одних Prepaid/Fixed Price (по заказанному) этой точки крепления нет — перевыставить расход через эту схему не получится.
:::

При желании прикладывают чек (**Attach Receipt**) — для согласования это может быть важно, но не обязательно для сохранения. Затем **Create Report** → **Submit to Manager** → руководитель **Approve** и **Post Journal Entries**. После этого расход появляется отдельной строкой во вкладке **Order Lines** заказа и его можно включить в **Regular invoice**.

### Закупки, которые перевыставляют клиенту

Нужно приложение **Purchase**. На заказе закупки во вкладке **Products** показывают колонку **Analytic Distribution** (её иногда нужно включить через меню дополнительных колонок — иконка из двух горизонтальных линий справа в заголовках).

Чтобы закупку можно было корректно перевыставить, на **продукте закупки** должны стоять:

- галочка **Can be Expensed**;
- **Invoicing Policy** = **Delivered quantities**;
- **Re-Invoice Expenses** = **At cost**.

В **Analytic Distribution** выбирают аналитику нужного sales order (в документации — в списке Departments). Далее **Confirm Order** → **Receive Products** → при необходимости серийные/партионные номера в **Detailed Operations** → **Confirm** / **Validate**. Затем на заказе закупки **Create Bill**. Перед проведением счета поставщика обязательно заполнить **Bill Date** — без даты подтверждение не пройдёт. После **Confirm** позиция автоматически попадает на связанный sales order, и её выставляют клиенту обычным Regular invoice (**Confirm**, затем регистрация оплаты).

## 5. Сценарий: «Мельница» ставит линию «Колосу»

Продолжаем компанию из урока 3.4. «Мельница» не только продаёт муку, но и внедряет небольшую фасовочную линию. Пекарня «Колос» заказывает внедрение за 16 000 € и заранее понимает, что возможны дополнительные электроработы по факту часов, плюс командировка инженера.

1. В Accounting включают **Analytic Accounting**, в Project — **Timesheets**. В Project заводят шаблон проекта «Внедрение линии» с четырьмя вехами по 25%: обследование площадки, монтаж, пусконаладка, обучение персонала. На каждой вехе проверяют **Quantity (%)** = 25. (Если копировать шаблон в новый проект, Quantity (%) на новом проекте ещё раз проверяют вручную.)
2. Услуга **Внедрение линии**: Service, **Invoicing Policy** = **Based on Milestones**, **Create on Order** = **Project & Task**, **Project Template** — шаблон выше, Sales Price 16 000 €. Если пункта Based on Milestones в списке нет, сначала включают Milestones хотя бы на одном проекте.
3. Услуга **Электромонтаж (часы)**: Service, **Based on Timesheets**, **Create on Order** = **Project & Task** (или Task в том же проекте, если он уже есть), цена за час, единицы — часы.
4. Котировка «Колосу»: строка внедрения 16 000 € и, например, резерв 10 часов электромонтажа. **Confirm**. Появились smart buttons проекта, задач и **Milestones**. Delivered по внедрению пока 0: Regular invoice на эту строку ещё нельзя.
5. «Мельница» берёт 20% предоплаты: **Create Invoice** → **Down payment (percentage)**, в **Down Payment** ставят 20 → **Create Draft**. В Invoice Lines — строка Down Payment на 3 200 € (20% от 16 000; если в заказе есть и часы, процент считается от суммы заказа — смотрите черновик, не считайте «в уме» только одну строку). **Confirm**, **Pay**, **Create Payment**. На заказе появилась секция **Down Payments**. Кнопка **Create Invoice** осталась — это предоплата, а не Regular invoice на всё.
6. Завершили обследование и монтаж: в smart button **Milestones** ставят **Reached** на первых двух вехах (по 25%). На заказе Delivered по внедрению = 50% (8 000 €). Счёт сам не создался. **Create Invoice** → **Regular invoice** (в мастере уже есть **Already invoiced**) → **Create Draft**. В счёт идёт достигнутая доля минус уже выставленная предоплата, итог к оплате смотрят в **Amount Due**. Проводят и при необходимости регистрируют оплату.
7. Электрик списал 6 часов во вкладке **Timesheets** задачи. На заказе Delivered по часовой строке = 6, есть **Recorded Hours**. Эти часы можно включить в обычный Regular invoice.
8. Командировка: в Expenses заводят расход «Отель, Минск», **Customer to Reinvoice** — этот заказ, **Analytic Distribution** — его аналитика (поле доступно, потому что в заказе есть услуги по вехам и табелям). **Create Report** → согласование → **Post Journal Entries**. На заказе появляется строка расхода, её тоже выставляют Regular invoice.
9. Последние две вехи отмечают **Reached**, довыставляют остаток внедрения. Когда по строкам больше нечего выставлять, поток закрыт.

Контрольные ловушки в этой истории: если бы попытались Regular invoice до первой вехи и до часов — «No items are available to invoice», предоплату при этом сделать можно; если бы отметили веху и ждали, что счёт «сам уйдёт клиенту» — не дождались бы; если бы внедрение было Prepaid/Fixed Price без вех и табелей, расход в Analytic Distribution к этому заказу могло быть не к чему привязать.

## 6. Что изменилось в Odoo 19

Сами идеи предоплаты, вех и T&M не новые. Для экзамена по 19 запомнить актуальную картину:

- поле **Down payment Account** перенесено с категории продукта в **Accounting Settings**;
- на черновике предоплаты счёт дохода по-прежнему можно сменить в колонке **Account**, если установлен Accounting; после проведения — нельзя;
- подписи политики услуг те же, что в уроке 3.4: **Prepaid/Fixed Price**, **Based on Delivered Quantity (Manual)**, **Based on Milestones**, **Based on Timesheets**;
- **Based on Milestones** появляется в списке, только если вехи уже включены хотя бы на одном проекте;
- кнопка мастера в документации называется **Create Draft** или **Create Draft Invoice**; счёт всегда сначала черновик;
- достижение вехи обновляет Delivered и не создаёт счёт.

## Вопросы

1. Чем предоплата на 100% отличается от обычного **Regular invoice** на всю сумму заказа?
   - A. Ничем: оба варианта полностью закрывают заказ, и кнопки **Create Invoice** после них уже нет.
   - B. После Regular invoice на всю сумму кнопку **Create Invoice** на заказе больше не показывают. После down payment даже на 100% кнопка остаётся, потому что система ждёт ещё один счёт, чтобы закрыть заказ.
   - C. 100% down payment провести нельзя: максимальный процент в мастере — 50.
   - D. 100% down payment сразу подтверждает заказ из котировки, а Regular invoice можно выставить только после доставки.
2. Клиенту нужно оплатить **один уже выставленный счёт** тремя платежами (например, 30/30/40). Что настраивают?
   - A. Три раза **Down payment (percentage)** на 30, 30 и 40 — это и есть рассрочка одного счёта.
   - B. На счёте ставят Payment Terms с планом рассрочки (installment plan). Down payment создаёт отдельный счёт-предоплату, это не рассрочка одного счёта.
   - C. Включают **Based on Milestones** на любом товаре в заказе — вехи всегда означают рассрочку счёта.
   - D. Меняют политику продукта на **Delivered quantities**: тогда один счёт сам разобьётся на три платежа.
3. Услуга с политикой **Based on Milestones**, заказ подтверждён, первую веху в smart button **Milestones** отметили как **Reached**. Что происходит сразу после этого?
   - A. Odoo автоматически создаёт и отправляет клиенту счёт на Quantity (%) этой вехи.
   - B. Автоматически проводится Regular invoice в статусе Posted, остаётся только нажать Pay.
   - C. На строке заказа обновляется **Delivered** (на Delivered % вехи). Счёт сам не создаётся: продавец проверяет Delivered и нажимает **Create Invoice**.
   - D. Строка заказа сразу становится Fully Invoiced, даже если остальные вехи ещё не достигнуты.
4. На карточке новой услуги в поле **Invoicing Policy** нет пункта **Based on Milestones**. Почему так бывает и что сделать?
   - A. Пункт доступен, только если в базе уже есть хотя бы один проект с включёнными **Milestones** (⋮ на карточке проекта → Settings → Tasks Management). После этого политику можно выбрать. Для проекта, созданного из заказа с такой услугой, вехи включаются сами.
   - B. Политика вех есть только у товаров (Goods), у услуг её быть не должно.
   - C. Нужно сначала выставить предоплату на 100% — иначе список политик неполный.
   - D. Пункт появляется только в Accounting ‣ Configuration ‣ Settings, на карточке продукта его не бывает.
5. Товар с политикой **Delivered quantities**. Выставили предоплату 50%, доставку ещё не подтвердили (Delivered = 0), стоимость товара меньше суммы предоплаты. Что говорит документация про закрытие такого заказа обычным счётом?
   - A. Regular invoice спокойно выставит отрицательный остаток и зачтёт предоплату.
   - B. Пока ничего не доставлено, предоплату зачесть в счёт с отрицательным итогом нельзя (у счетов не бывает отрицательного totals). В этом состоянии создаётся Credit Note, которая сторнирует черновик после предоплаты. Чтобы корректно закрыть поток, нужна подтверждённая доставка (Inventory) или ручной ввод Delivered на заказе.
   - C. Odoo удалит предоплату и выставит новый счёт на 100% заказа.
   - D. Система автоматически сменит политику товара на Ordered quantities и выставит остаток.
6. Сотрудник заполнил расход и хочет перевыставить его клиенту. В каком случае в **Analytic Distribution** появится нужный sales order, и что ещё должно быть верно для закупки «at cost»?
   - A. Заказ появится всегда, даже если в нём только услуги с **Prepaid/Fixed Price**. Для закупки достаточно обычного товара без галочек.
   - B. Заказ в Analytic Distribution доступен, только если в нём есть услуга с политикой Timesheets, Milestones или Delivered Quantities. Чтобы перевыставить закупку, на её продукте нужны **Can be Expensed**, политика **Delivered quantities** и **Re-Invoice Expenses** = **At cost**; счёт поставщика не провести без **Bill Date**.
   - C. Analytic Distribution заполнять нельзя: расходы перевыставляются только из Accounting ‣ Customers ‣ Invoices вручную.
   - D. Достаточно указать Customer to Reinvoice; аналитика, согласование отчёта и Post Journal Entries не нужны, строка сразу попадёт в заказ.

## Документация

- [Down payments (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/sales/invoicing/down_payment.html)
- [Invoice project milestones (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/sales/invoicing/milestone.html)
- [Project milestones (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/services/project/project_management/project_milestones.html)
- [Invoicing based on time and materials (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/sales/invoicing/time_materials.html)
- [Invoicing policies (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/sales/invoicing/invoicing_policy.html) — база из урока 3.4
- [Track and bill time (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/services/helpdesk/advanced/track_and_bill.html) — Prepaid/Fixed Price и down payment в смежном сценарии
- [Odoo 19 Release Notes: Down payment Account](https://www.odoo.com/odoo-19-release-notes)
