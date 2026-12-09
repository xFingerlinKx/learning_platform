---
title: Скидки, лояльность, купоны и промокоды, подарочные карты, eWallet
slug: sales-discounts-loyalty-gift-cards-ewallet
direction: odoo-functional
module: sales
order: 60
level: intermediate
kind: lesson
est_minutes: 15
summary: Скидки, лояльность, купоны и промокоды, подарочные карты, eWallet. Модуль «Продажи (Sales)», подготовка к Odoo 19 Functional Certification.
outcomes:
- 'Ручные скидки: настройка Discounts'
- Программы лояльности и промо
- 'Как это применяют: котировка, сайт, POS'
- Подарочные карты и eWallet
prerequisites: []
tags:
- sales
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Discount and loyalty programs (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/loyalty_discount.html
- title: Discounts (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/prices/discounts.html
- title: Use eWallets and gift cards (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/ewallets_giftcards.html
- title: Create quotations (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/sales/sales_quotations/create_quotations.html
- title: Pricing features (POS, Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/point_of_sale/extra/pricing.html
- title: eCommerce checkout (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/websites/ecommerce/checkout.html
- title: eCommerce product prices (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/websites/ecommerce/products/prices.html
- title: 'Odoo 19 Release Notes: Loyalty cards product domain'
  url: https://www.odoo.com/odoo-19-release-notes
status: published
updated: 2026-12-09
lang: ru
---

## 1. Зачем этот урок

В уроке 1.8 мы разобрали **прайс-листы**: это структурированные правила «обычной» цены. Сегодня три других механизма, которые на экзамене легко перепутать между собой и с прайс-листом.

- **Ручная скидка** на строке или на всём заказе (настройка **Discounts**) — продавец сам меняет цену на конкретной котировке или заказе.
- **Программы Discount & Loyalty** — публичные и часто ограниченные по времени акции: купоны, промокоды, карты лояльности, «купи X — получи Y», купон на следующий заказ.
- **Подарочные карты и eWallet** — это не скидка, а предоплаченный способ оплаты (баланс, которым платят).

> Главная мысль урока: прайс-лист задаёт обычную цену сегменту клиентов; колонка **Disc.%** и кнопка **Discount** — ручная правка продавца на конкретном заказе; программы лояльности — условные публичные акции; подарочная карта и eWallet списывают предоплаченный баланс, а не процент от цены.

Документация прямо противопоставляет программы прайс-листам: они дают более разнообразные, публичные и чувствительные ко времени варианты цены.

## 2. Ручные скидки: настройка Discounts

Путь: *Sales ‣ Configuration ‣ Settings*, раздел **Pricing**, галочка **Discounts**, затем **Save**.

После включения:

- во вкладке **Order Lines** котировки появляется колонка **Disc.%**. То же поле можно заполнить и на уже подтверждённом заказе: *Sales ‣ Orders ‣ Orders*;
- **положительное** значение — скидка, она **видна клиенту**;
- **отрицательное** значение — повышение цены. Клиенту колонка скидки с минусом **не показывается**: вместо этого меняется цена единицы (**unit price**).

Под строками заказа появляется кнопка **Discount**. Она открывает мастер с полем процента (или суммы) и тремя вариантами:

- **On All Order Lines** — указанный процент записывается в **Disc.%** всех **уже существующих** строк;
- **Global Discount** — в заказ добавляется отдельная строка-продукт скидки на сумму, равную проценту от текущей суммы. Пример из документации: 10% от \$4 200 → строка на −\$420;
- **Fixed Amount** — фиксированная сумма; появляется как строка с отрицательной **Unit Price**.

::: warning
Товары, которые добавили или удалили **после** строки **Global Discount**, её сумму сами не пересчитывают. Чтобы включить новый состав заказа, текущую строку скидки удаляют и повторяют шаги. Фиксированную сумму документация тоже советует накладывать, когда набор продуктов уже не будут менять; если заказ всё же изменился — поправить значение на строке скидки или удалить её и наложить заново.
:::

На котировке под строками документация 19 перечисляет кнопки **Coupon Code**, **Promotions**, **Discount** и **Add shipping**. **Discount** относится к этой ручной механике; **Coupon Code** и **Promotions** — к программам из следующего раздела.

## 3. Программы лояльности и промо

В том же *Sales ‣ Configuration ‣ Settings ‣ Pricing* включают программы лояльности и подарочные карты. В [документации по программам](https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/loyalty_discount.html) галочка подписана **Promotions, Loyalty & Gift Card**; в [документации по eWallet и подарочным картам](https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/ewallets_giftcards.html) тот же раздел **Pricing** назван **Discounts, Loyalty & Gift Card**. После сохранения в меню *Sales ‣ Products* появляются пункты **Discount & Loyalty** и **Gift cards & eWallet**.

Создание программ: *Sales ‣ Products ‣ Discount & Loyalty*. По умолчанию уже есть три примера:

- **Code for 10% on orders**
- **Buy 3 large cabinets, get one for free**
- **10% Discount Coupons**

Кнопка **New** открывает форму программы. Набор полей зависит от **Program Type** и установленных приложений. Типичные поля:

- **Program Name** — имя для себя, **клиенту не видно**;
- **Program Type**, **Currency**;
- **Start Date** / **End Date** — пустые поля означают, что программа всегда действует и не истекает;
- **Limit Usage** — ограничить, сколько раз программу можно использовать за период действия;
- **Available On** — в каких приложениях действует программа;
- **Pricelist** — один или несколько прайс-листов: одну программу можно дать разным сегментам с разными прайс-листами. Если поле **пустое**, программа действует **для всех, независимо от прайс-листа**;
- **Points Unit** — только для **Loyalty Cards** (например, `Loyalty Points`); это имя **клиенту видно**;
- **Company** — пустое = все компании в мультикомпании;
- **Website** — пустое = все сайты;
- **Point of Sale** — пустое = все кассы.

Сверху формы — smart button со всеми уже сгенерированными картами, кодами, купонами. Если карта или купон привязаны к контакту, на карточке контакта появляется smart button **Loyalty Cards**.

### Типы программ (Program Type)

- **Coupons** — одноразовые коды купонов, которые сразу дают доступ к награде.
- **Loyalty Cards** — клиент копит баллы с покупок и меняет их на награды в текущем и/или будущем заказе.
- **Promotions** — условные правила на состав заказа; когда условия выполнены, клиент получает доступ к награде.
- **Discount Code** — коды, которые при вводе на оформлении дают скидку.
- **Buy X Get Y** — за каждые (X) купленных позиций начисляется 1 кредит; накопив нужное число кредитов, клиент меняет их на (Y).
- **Next Order Coupons** — одноразовые коды, которые дают награду на **следующем** заказе клиента.

::: tip
Частый экзаменационный крючок: **Coupons** действуют сразу и одноразово; **Next Order Coupons** тоже одноразовые, но награда — на следующий заказ; **Discount Code** — код, который вводят на checkout, чтобы получить скидку.
:::

### Conditional rules

Во вкладке **Rules & Rewards** нажимают **Add** рядом с **Conditional rules** — открывается мастер **Create Conditional rules**. Набор полей зависит от типа программы.

- **Discount Code** — свой код или сгенерированный Odoo; поле есть, только если **Program Type** = **Discount Code**.
- **Minimum Quantity** — минимум позиций. Документация советует ставить хотя бы `1`, чтобы награда не давалась без покупки.
- **Minimum Purchase** — минимальная сумма, налог **Included** или **Excluded**. Если заданы и количество, и сумма, заказ должен выполнить **оба** условия.
- **Products** — конкретные продукты; пустое = все продукты.
- **Categories** — категория; **All** = все категории.
- **Product Tag** — тег продукта.
- **Grant** — сколько баллов начислять: за заказ, за валюту или за оплаченную единицу (для **Loyalty Cards** и **Buy X Get Y**).

Дальше **Save & Close** или **Save & New**.

### Rewards

Рядом с **Rewards** нажимают **Add** — мастер **Create Rewards**. **Reward Type**:

- **Free Product** — **Quantity Rewarded**, **Product** (можно выбрать только один) и при необходимости **Product Tag**.
- **Discount** — величина: процент, валюта за балл или валюта за заказ. К чему применяется: весь **Order**, только **Cheapest Product** или только **Specific Products**. В режиме разработчика скидку на **Cheapest Product** можно ограничить доменом (в документации — пример «самая дешёвая футболка», когда в заказе разная одежда). **Max Discount** — потолок в валюте; `0` = без ограничения.
- **Free Shipping** — тоже с **Max Discount**; `0` = без ограничения.

Для **Loyalty Cards** и **Buy X Get Y** есть поле **In exchange of** — сколько баллов нужно отдать за награду. **Description on order** — текст, который клиент видит при оформлении.

## 4. Как это применяют: котировка, сайт, POS

На котировке и заказе под строками: **Coupon Code**, **Promotions**, **Discount** (и **Add shipping**). Код вводят через **Coupon Code**, подходящие акции — через **Promotions**, ручную скидку — через **Discount**.

На сайте: *Website ‣ Configuration ‣ Settings*, раздел **eCommerce**, галочка **Discounts, Loyalty & Gift Card**. На форме программы включают опцию **Website** и при необходимости указывают **Pricelist** и **Website**. На шаге **Order summary** в редакторе сайта можно включить **Promo Code** — тогда клиент на checkout вводит промокод, код скидки или погашает подарочную карту. Оплатить eWallet или подарочной картой можно на шаге **Payment**; программы настраивают также в *Website ‣ eCommerce ‣ Gift cards & eWallet*.

В POS: *Point of Sale ‣ Configuration ‣ Settings*, раздел **Pricing**, настройка **Promotions, Coupons, Gift Card & Loyalty Program**. Программы: *Point of Sale ‣ Products ‣ Discount & Loyalty* (есть и ссылка из этой настройки). Они срабатывают, когда заказ подходит под условия; награда либо применяется автоматически, либо кассир применяет её вручную — зависит от типа:

- код или купон: меню ‣ **Enter Code** ‣ ввести или отсканировать ‣ **Apply**. Коды купонов и **next-order coupons** печатаются прямо на чеке клиента;
- **Promotions** применяются **полностью автоматически**, как только выполнены все условия (минимум суммы, конкретные продукты и т.д.);
- **Buy X Get Y**: награду нужно добавить **вручную** — меню ‣ **Reward** ‣ выбрать позицию;
- **Loyalty Cards**: сначала выбрать клиента в кассе, иначе баллы не видны; после выбора **Loyalty point(s)** отображаются внизу корзины и обновляются сразу. Списать баллы: меню ‣ **Reward**.

::: warning
Отдельно в POS ‣ Pricing есть **Global Discounts** и **Line Discounts** — это ручные скидки кассира на весь заказ или на строку. Их не путают с программами лояльности: это аналог колонки **Disc.%** / кнопки **Discount**, только в кассе.
:::

## 5. Подарочные карты и eWallet

Клиенты платят предоплаченным балансом в интернет-магазине и в обычном магазине.

Сначала в *Sales ‣ Configuration ‣ Settings ‣ Pricing* включают **Discounts, Loyalty & Gift Card** (формулировка [документации по картам](https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/ewallets_giftcards.html)). Дальше: *Sales ‣ Products ‣ Gift cards & eWallet*.

### eWallet

Клиент хранит кредиты в своём онлайн-аккаунте и платит ими. eWallet также можно использовать, чтобы **собрать несколько подарочных карт в одном месте**.

Сначала нужен продукт пополнения (top-up): *Sales ‣ Products ‣ Products* ‣ **New**:

- **Can be Sold** включён;
- **Product Type**: **Service**;
- **Invoicing Policy**: **Prepaid/Fixed Price**;
- **Create on Order**: **Nothing**;
- **Sales Price** = номинал пополнения.

Разные номиналы — это разные продукты.

Затем программу с **Program Type** = **eWallet**: в **eWallet Products** указывают продукты пополнения, плюс **Email template**, **Currency**, **Company**, **Available On**, **Website**, **Point of Sale**.

Кнопка **Generate eWallet** (верхний левый угол): выбирают **Customers** и/или **Customer Tags** (количество подставляется само), задают **eWallet value** и при необходимости **Valid Until**. Созданные кошельки открываются smart button **eWallets**; оттуда **Send** или **Share** письмом или ссылкой.

На карточке кошелька можно менять **Expiration Date**, **Partner** или **Balance**. **Code** нельзя изменить, удалить или дублировать.

### Подарочные карты

Клиент **покупает** карту и потом платит ею на checkout.

Продукт карты настраивают так же, как top-up: **Service**, **Prepaid/Fixed Price**, **Create on Order** = **Nothing**, **Can be Sold**, **Sales Price** = номинал. Разные номиналы — разные продукты.

Программа: **Program Type** = **Gift Card**, поле **Gift Card Products**, шаблон письма по умолчанию **Gift Card: Gift Card Information**, **Print Report** = **Gift Card**, плюс **Currency** / **Company** / **Available On** / **Website** / **Point of Sale**.

**Generate Gift Cards**: для **Anonymous Customers** указывают **Quantity**, для **Selected Customers** — **Customers** и/или **Customer Tags**; затем **Gift Card value** и при необходимости **Valid Until**. Smart button **Gift Cards**: **Send** или **Share**. На карте тоже можно менять **Expiration Date**, **Partner**, **Balance**; **Code** нельзя изменить, удалить или дублировать.

В POS (кратко; подробно — в модуле 11 «Точка продаж»):

- продать карту: добавить продукт карты, выбрать программу, при необходимости цену и количество, **Payment**. После оплаты PDF с кодом скачивается по шаблону из **Print Report**;
- физическая карта: **Sell physical gift card?** ‣ ввести или отсканировать код ‣ **Add Balance** (или **Add existing Gift Card**, если код уже есть в базе);
- погасить карту: меню ‣ **Enter Code**. Если карта не покупалась через эту кассу, появится предупреждение — **Ok**, чтобы принять её;
- пополнить eWallet: выбрать **Customer**, добавить продукт top-up, выбрать программу, при необходимости изменить цену, **Payment**;
- списать eWallet: клиент **должен быть выбран**, иначе пункта **eWallet Pay** не будет; меню ‣ **eWallet Pay**. Если у клиента только одна программа eWallet, баланс списывается автоматически.

## 6. Сценарий: магазин «Домашний уют»

Магазин домашнего текстиля и мебели в Минске к осени запускает промокод, акцию «3+1», программу лояльности и подарочные карты. Клиентка Анна покупает подушки и шкаф; сестра дарит ей карту на 50 €.

1. В *Sales ‣ Configuration ‣ Settings ‣ Pricing* включают **Discounts** и программу лояльности / подарочных карт, сохраняют. Появляются меню **Discount & Loyalty** и **Gift cards & eWallet**.
2. Продукты: подушка 25 € (товар), шкаф 400 €, подарочная карта 50 € и top-up eWallet 50 € — оба последних **Service**, **Prepaid/Fixed Price**, **Create on Order** = **Nothing**, **Can be Sold**.
3. *Sales ‣ Products ‣ Discount & Loyalty* ‣ **New**. **Program Type** = **Discount Code**, имя «Осенняя 10%» (клиенту это имя не видно). **Start Date** / **End Date** — ноябрь, при желании **Limit Usage**, **Available On** — Sales, Website и POS. В правиле: **Discount Code** = `AUTUMN10`, **Minimum Purchase** = 200, налог **Excluded**. Награда: **Discount** 10% на весь **Order**, **Max Discount** = 0 (без потолка). В **Description on order** — текст, который Анна увидит на оформлении.
4. Вторая программа: **Buy X Get Y** «3 подушки — четвёртая в подарок». В правиле **Products** = подушка; награда **Free Product**: та же подушка, **Quantity Rewarded** = 1, **In exchange of** по числу кредитов.
5. Третья программа: **Loyalty Cards**, **Points Unit** = «Баллы уюта» (это имя уже видно клиенту). **Grant** — баллы за потраченную валюту. Награда, например, **Free Shipping** за N баллов в поле **In exchange of**.
6. *Sales ‣ Products ‣ Gift cards & eWallet*: программа **Gift Card** с продуктом карты 50 €, **Print Report** = **Gift Card**, шаблон письма **Gift Card: Gift Card Information**. **Generate Gift Cards** для **Anonymous Customers**, **Quantity** 1, **Gift Card value** 50. Через smart button **Gift Cards** ‣ **Share** сестре Анны отправляют ссылку. Отдельно заводят программу **eWallet**, чтобы потом можно было собрать остатки нескольких карт.
7. Продавец открывает котировку Анны: 8 подушек (200 €) и шкаф (400 €), итог 600 € — порог `AUTUMN10` выполнен. Под строками нажимает **Coupon Code** и вводит `AUTUMN10`. Через **Promotions** применяет награду «3+1», если она ещё не появилась. Одну подушку продают с витрины с царапиной: в **Disc.%** этой строки ставят 15 — скидка будет видна Анне. Если нужна скидка на весь заказ фиксированной суммой, кнопку **Discount** ‣ **Fixed Amount** используют после того, как состав заказа уже не будут менять.
8. Котировку подтверждают в заказ. В другой раз на сайте на шаге **Order summary** Анна вводит код подарочной карты в **Promo Code**; остаток можно держать на eWallet (документация прямо говорит, что eWallet умеет централизовать несколько карт). В кассе кассир **сначала выбирает Анну** (иначе баллы лояльности и **eWallet Pay** не появятся), код карты вводит через **Enter Code**.

Контрольные ловушки в этой истории: если бы после **Global Discount** добавили ещё один шкаф, строка скидки сама не выросла бы; если бы в **Disc.%** поставили −10, Анна увидела бы не «скидку со знаком минус», а повышенную цену единицы; если бы в кассе забыли выбрать клиента, списать баллы и eWallet было бы нельзя; код уже сгенерированной карты изменить, удалить или скопировать как новый нельзя.

## 7. Что изменилось в Odoo 19

Сама модель программ (купоны, лояльность, промо, подарочные карты, eWallet) знакома по предыдущим версиям. Для экзамена по 19 запомнить актуальную картину:

- в [Release Notes](https://www.odoo.com/odoo-19-release-notes): **Loyalty cards: product domain** — при настройке условных правил для карт лояльности можно задать домен продуктов;
- в документации по наградам: в режиме разработчика скидку типа **Cheapest Product** тоже можно ограничить доменом;
- кнопки под строками котировки в документации 19: **Coupon Code**, **Promotions**, **Discount**, **Add shipping**;
- в POS аккуратно различают автоматические **Promotions**, ручной **Reward** для **Buy X Get Y** и лояльность, которая требует выбранного клиента.

## Вопросы

1. В *Sales ‣ Configuration ‣ Settings ‣ Pricing* включают галочку **Discounts**. Что это даёт и чем это **не** является?
   - A. Сразу появляются программы Coupons, Loyalty Cards и меню Gift cards & eWallet — это и есть настройка лояльности.
   - B. На строках котировки и заказа появляется колонка **Disc.%**, внизу — кнопка **Discount** (**On All Order Lines** / **Global Discount** / **Fixed Amount**). Это ручная правка цены продавцом, а не программа лояльности.
   - C. На checkout сайта автоматически появляется поле **Promo Code**.
   - D. В POS включаются **Enter Code** и **eWallet Pay**: отдельная настройка в Sales для этого не нужна, всё живёт только в настройках кассы.
2. Чем **Coupons** отличаются от **Discount Code** и от **Next Order Coupons**?
   - A. Ничем: все три — одноразовые коды, которые сразу уменьшают текущий заказ.
   - B. **Coupons** — одноразовые коды, которые сразу дают доступ к награде. **Discount Code** — коды, которые вводят на оформлении, чтобы получить скидку. **Next Order Coupons** — тоже одноразовые коды, но награда действует на **следующем** заказе клиента.
   - C. **Discount Code** всегда одноразовый, а **Coupons** — многоразовый публичный промокод.
   - D. **Next Order Coupons** можно применить только в POS, **Coupons** — только на сайте.
3. На заказ с промежуточным итогом \$4 200 наложили **Global Discount** 10%: появилась строка на −\$420. Затем добавили ещё товар на \$800. Что будет со скидкой?
   - A. Строка автоматически станет −\$500 (10% от новой суммы).
   - B. Товары, добавленные или удалённые после строки глобальной скидки, её сумму не меняют. Чтобы пересчитать, текущую строку скидки удаляют и повторяют шаги.
   - C. Odoo не даст добавить товары, пока в заказе висит **Global Discount**.
   - D. Скидка пересчитается только после того, как котировку подтвердят в заказ.
4. Клиенту нужно **повысить** цену одной позиции на 5% и не показывать в документе колонку «скидка». Как это делает **Disc.%**?
   - A. Вводят +5 в **Disc.%** — клиент увидит скидку 5%.
   - B. Вводят −5 в **Disc.%**. Отрицательное значение клиенту как колонка скидки не видно: вместо этого меняется цена единицы (**unit price**).
   - C. Отрицательные значения в **Disc.%** запрещены, нужен отдельный прайс-лист.
   - D. Создают программу **Loyalty Cards** с отрицательными баллами — только так цена вырастет незаметно.
5. Что принципиально отличает подарочную карту от eWallet, и какое общее ограничение у кода?
   - A. Оба — просто ещё один тип **Discount Code**; код карты можно править и дублировать.
   - B. Подарочную карту клиент покупает и потом платит ею; eWallet хранит кредиты в аккаунте клиента и может собрать несколько подарочных карт. Продукт и карты, и top-up — **Service** с **Prepaid/Fixed Price** и **Create on Order** = **Nothing**. **Code** нельзя изменить, удалить или дублировать; **Expiration Date**, **Partner** и **Balance** — можно.
   - C. eWallet продаётся как товар (Goods) с партионным учётом, подарочная карта — только услуга без номинала.
   - D. Подарочная карта действует только в POS, eWallet — только в eCommerce.
6. В кассе (POS) заказ подошёл под несколько программ. Как применяется каждая?
   - A. Все программы применяются автоматически, кассиру ничего нажимать не нужно.
   - B. **Promotions** применяются автоматически, как только выполнены условия. Для **Buy X Get Y** награду добавляют вручную: меню ‣ **Reward**. Для лояльности сначала выбирают клиента (иначе баллы в корзине не видны), списание — тоже меню ‣ **Reward**. Код купона вводят через меню ‣ **Enter Code** ‣ **Apply**.
   - C. **Loyalty Cards** применяются автоматически даже без клиента; **Promotions** кассир всегда включает вручную.
   - D. **Buy X Get Y** печатается на чеке как код, который клиент введёт в следующий раз — это и есть **Next Order Coupons**.

## Документация

- [Discount and loyalty programs (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/loyalty_discount.html)
- [Discounts (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/prices/discounts.html)
- [Use eWallets and gift cards (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/sales/products_prices/ewallets_giftcards.html)
- [Create quotations (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/sales/sales_quotations/create_quotations.html) — кнопки Coupon Code, Promotions, Discount под строками
- [Pricing features (POS, Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/point_of_sale/extra/pricing.html)
- [eCommerce checkout (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/websites/ecommerce/checkout.html) — Promo Code, оплата картой и eWallet
- [eCommerce product prices (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/websites/ecommerce/products/prices.html)
- [Odoo 19 Release Notes: Loyalty cards product domain](https://www.odoo.com/odoo-19-release-notes)
