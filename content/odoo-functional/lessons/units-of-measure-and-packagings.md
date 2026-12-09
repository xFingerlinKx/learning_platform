---
title: Единицы измерения и упаковки
slug: units-of-measure-and-packagings
direction: odoo-functional
module: basics
order: 70
level: basic
kind: lesson
est_minutes: 13
summary: Единицы измерения и упаковки (в 19 категории UoM убраны, упаковки объединены с UoM). Модуль «Основы и общие настройки», подготовка к Odoo 19 Functional Certification.
outcomes:
- Включение функции
- Как устроена единица в Odoo 19
- Единицы на форме продукта
- Автоматический пересчёт в документах
prerequisites: []
tags:
- basics
- configuration
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Units of measure (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/configure/uom.html
- title: Packaging (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/configure/packaging.html
- title: Packages и Package Types (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/configure/package.html
- title: Odoo 19 release notes
  url: https://www.odoo.com/odoo-19-release-notes
status: published
updated: 2026-12-09
lang: ru
---

## 1. Зачем нужны единицы измерения

Компания часто покупает, хранит и продаёт один и тот же товар в разных единицах. Ткань закупают в метрах у европейского поставщика, а склад считает её в ярдах. Воду закупают паллетами, продают упаковками по 6 бутылок, а на складе учитывают поштучно. Odoo умеет держать для одного продукта несколько единиц и **сам пересчитывает количество** между документами.

**Unit of Measure (UoM)** — единица, в которой выражено количество: Units, kg, m, Hours, L и т. д. **Packaging (упаковка)** — в Odoo 19 это тоже единица, только «упаковочная»: *Pack of 6* = 6 Units, *Box of 24* = 24 Units.

> Главная мысль урока: в Odoo 19 единицы и упаковки — это одна сущность. Каждая единица задаётся через другую (Reference Unit) и коэффициент (Quantity).

## 2. Включение функции

*Inventory ‣ Configuration ‣ Settings* → раздел *Products* → флажок **Units of Measure & Packagings** → *Save*. Та же настройка есть в *Purchase ‣ Configuration ‣ Settings*.

Пока флажок выключен:

- у всех продуктов используется единица по умолчанию **Units**, поле единицы на форме скрыто;
- нет меню **Units & Packagings**;
- на категории продукта нет поля **Reserve Packagings**.

После включения появляется меню *Inventory ‣ Configuration ‣ Units & Packagings* (такое же есть в конфигурации Sales и Purchase) и ссылка *Units & Packagings* прямо под настройкой.

## 3. Как устроена единица в Odoo 19

Откроем *Inventory ‣ Configuration ‣ Units & Packagings* → *New*. На форме всего несколько полей:

- **Unit Name** — название (обязательное), например *Bag 5 kg*.
- **Quantity** + **Reference Unit** — «эта единица содержит N референсных». Например, *yd*: Quantity 3, Reference Unit *ft*. Или *Box of 24*: 24 *Units*.
- **UNSPSC Category** — международный код товара/единицы (если нужен для локализации и электронных счетов).

Из таких связей строится **дерево**: g → kg → Ton, mm → cm → m → km, Units → Dozens / Pack of 6. Стандартные единицы уже есть после установки.

```javascript
uom.uom                (Odoo 19)
name               = "Box of 24"
relative_factor    = 24        # поле Quantity
relative_uom_id    = Units     # поле Reference Unit
factor             = 24        # вычисляется по цепочке до корня
# пересчёт: qty_to = qty_from * from.factor / to.factor
```

::: warning
**Категорий UoM больше нет.** Их роль играет ветка дерева: единицы закупки и упаковки должны иметь **общую референсную единицу** с основной единицей продукта (kg ↔ g ↔ lb ↔ Bag 5 kg — да; kg ↔ Units — нет). Odoo считает по коэффициентам и не остановит тебя, если ты свяжешь «несовместимые» единицы, поэтому выбирать нужно осознанно. В документации местами остался старый текст «в той же категории» — в 19 это означает «в той же цепочке референсов».
:::

Ещё правила, которые полезно знать:

- Стандартные системные единицы (kg, m, Units и др.) **нельзя удалить** — только архивировать. Изменение коэффициента у системной единицы в работающей базе Odoo разрешит, но предупредит, что старые данные не пересчитаются.
- Точность округления **одна на все единицы** — десятичная точность `Product Unit` (*Settings ‣ Technical ‣ Database Structure ‣ Decimal Accuracy*, режим разработчика). В старых версиях rounding задавался на каждой единице.

## 4. Единицы на форме продукта

### Основная единица (Unit)

В 19 у продукта одна основная единица — **Unit**. Она видна вторым полем рядом с **Sales Price** и **Cost**: «12,00 BYN per kg». В ней:

- ведутся остатки и все складские документы (приёмки, отгрузки, внутренние перемещения);
- задаются Sales Price и Cost.

> Единица у Sales Price и Cost **не меняется независимо**: меняешь одну — вторая меняется автоматически. Отдельного поля «Purchase UoM» на продукте, как в старых версиях, больше нет.

::: warning
Выбирай Unit **до начала работы** с продуктом. Если по нему уже были складские движения в **другой** единице (например, в упаковке), сменить Unit нельзя: Odoo выдаст ошибку и предложит архивировать продукт и создать новый. Если все движения были в основной единице, Odoo просто подставит новую единицу в них **без пересчёта количеств**.
:::

### Упаковки для продаж (Packagings)

Вкладка **Sales** → секция *Upsell & Cross-Sell* → поле **Packagings**. Сюда добавляются дополнительные единицы, в которых продукт можно продать: *Pack of 6*, *Box of 24*, *Pallet*. Через *Create and edit* открывается окно *Create Packagings*:

- **Unit Name**, **Quantity**, **Reference Unit** — обязательные;
- **Package Type** — тип упаковки с размерами и лимитом веса (для доставки);
- **Barcodes** — штрихкод упаковки для этого продукта: при сканировании в Barcode к приёмке добавляется сразу всё количество упаковки. Штрихкод упаковки уникален в системе.

В строке заказа продаж можно выбрать только основную единицу продукта или одну из его Packagings.

### Единица закупки (на строке поставщика)

Вкладка **Purchase** → строка поставщика → колонка **Unit**. Это единица, в которой **этот поставщик** продаёт товар, и цена поставщика указана именно за неё. У разных поставщиков могут быть разные единицы. Новую можно создать тут же через *Create and edit* (окно *Create Unit* с теми же полями).

## 5. Автоматический пересчёт в документах

| Документ | В какой единице | Что делает Odoo |
| --- | --- | --- |
| RFQ / PO | Unit со строки поставщика (можно изменить вручную) | При приёмке пересчитывает в Unit продукта (колонка Demand) |
| Replenish / reordering rule | Правило в Unit продукта | RFQ создаётся в единице поставщика |
| Квотация / SO | Unit продукта или Packaging (можно изменить) | В отгрузке Demand — в Unit продукта |
| Склад: перемещения, остатки | Unit продукта | — |

Пример из документации: Unit продукта — *yd*, поставщик продаёт в *m*. В PO 10 m, в приёмке — `10 / 0,9144 ≈ 10,94 yd`. Аналогично SO на 5 m → отгрузка ≈ 5,47 yd.

**Цена** тоже пересчитывается: если продукт стоит 2 BYN за Unit, то в строке SO с упаковкой *Box of 24* цена за единицу строки будет 48 BYN.

::: warning
RFQ из кнопки **Replenish** (с отчёта *Forecasted*) или из правила дозаказа создаётся только если на вкладке Purchase указан **хотя бы один поставщик**.
:::

## 6. Резервирование упаковок

На категории продукта (*Inventory ‣ Configuration ‣ Categories*), секция *Logistics*, поле **Reserve Packagings** (видно только при включённой настройке Units of Measure & Packagings):

- **Reserve Only Full Packagings** — резервируются только целые упаковки;
- **Reserve Partial Packagings** — можно резервировать неполные упаковки (по умолчанию).

> Пример из документации: упаковка = 12 шт., заказ = 2 упаковки, на складе 22 шт. Only Full → резерв 12; Partial → резерв 22.

## 7. Не путать: Packaging, Package, Package Type

| Понятие | Что это | Где включается |
| --- | --- | --- |
| **Packaging** (упаковка) | Единица продажи/закупки конкретного продукта: Pack of 6, Box of 24 | Units of Measure & Packagings |
| **Package** (пакет, PACK0000001) | Физический контейнер на складе с одним или многими продуктами; кнопка *Put in Pack* | Operations → Packages |
| **Package Type** | Тип контейнера: размеры (мм), вес пустой тары, макс. вес, перевозчик | *Inventory ‣ Configuration ‣ Package Types* |

Подробно пакеты и «пакеты в пакетах» (новое в 19) разберём в модуле 5 (урок 5.8).

## 8. POS и eCommerce

- **Group Products in POS**: по умолчанию каждая штука на кассе — отдельная строка. В режиме разработчика на форме единицы (*Units & Packagings*) можно включить *Group Products in POS* — одинаковые позиции сгруппируются, будет видно количество и общая цена.
- **eCommerce** (новое в 19): упаковки/единицы, добавленные продукту, покупатель может выбрать на сайте.

## 9. Что изменилось в Odoo 19

- **Упаковки объединены с единицами**: отдельной модели упаковок нет, Packaging = единица с Quantity и Reference Unit.
- **Категории UoM убраны**: вместо них дерево референсных единиц; меню называется *Units & Packagings*, настройка — *Units of Measure & Packagings*.
- Нет отдельной **Purchase UoM** на продукте: единица закупки задаётся на строке поставщика.
- Округление единое для всех единиц (`Product Unit`).
- Каталог продуктов в Purchase показывает цену за единицу продукта рядом с ценой за единицу/упаковку поставщика.
- Выбор единицы/упаковки на сайте eCommerce.

## 10. Сценарий от начала до конца

Кофейня «Зерно» продаёт зерно на развес и в упаковках, закупает молоко коробками.

1. *Inventory ‣ Configuration ‣ Settings* → **Units of Measure & Packagings** → Save.
2. **Зерно «Эфиопия»**: Unit = **kg**, Sales Price 60 BYN per kg, Cost 35 BYN per kg. Остатки — в килограммах.
3. Обжарщик продаёт мешками: создаём единицу **Bag 5 kg** (Quantity 5, Reference Unit kg). На вкладке Purchase строка поставщика: Unit = Bag 5 kg, цена 170 BYN.
4. PO на 4 мешка → приёмка показывает Demand **20 kg**. Цена поставщика в пересчёте на kg: 170 / 5 = 34 BYN.
5. Розница: в Packagings добавляем **Pack 250 g** (Quantity 0,25, Reference Unit kg) с отдельным штрихкодом. Клиент покупает 3 пачки → цена строки 15 BYN за пачку, в отгрузке **0,75 kg**.
6. Оптовику продаём **Box 6 kg** (24 пачки). Категория «Кофе» — Reserve Only Full Packagings: при заказе 2 коробок и остатке 10 kg зарезервируется только 6 kg (одна целая коробка); вторая ждёт поступления.
7. **Молоко 1 L**: Unit = Units; поставщик продаёт **Pack of 12** (12 Units). Литры здесь не подходят: Units и L в разных ветках дерева, общей референсной единицы нет.

## 11. Вопросы в стиле сертификации

1. Где включается работа с несколькими единицами измерения и упаковками в Odoo 19? A) *Sales ‣ Configuration ‣ Settings* → Variants B) *Inventory ‣ Configuration ‣ Settings* → Products → Units of Measure & Packagings C) Только в режиме разработчика на форме продукта D) *Accounting ‣ Configuration ‣ Settings*
2. Unit продукта — yd (1 yd = 0,9144 m). Клиент заказывает 10 m (единица m на строке SO). Что будет в колонке Demand отгрузки? A) 10 m B) ≈ 10,94 yd C) 10 yd D) Odoo не даст подтвердить заказ
3. Какое утверждение об Odoo 19 верно? A) Каждая единица задаётся через Reference Unit и Quantity, а упаковка — это тоже единица (uom) B) Пересчёт возможен только внутри одной категории UoM C) Упаковки хранятся в отдельной модели и не связаны с единицами D) Единицы у Sales Price и Cost можно задать разные
4. Продукт упакован по 12 шт. Заказ — 2 упаковки, на складе 22 шт. На категории Reserve Packagings = Reserve Only Full Packagings. Сколько штук зарезервирует Odoo? A) 22 B) 12 C) 24 D) 0
5. Продукт стоит 2 BYN за Unit, в Packagings добавлена «Box of 24» (24 Units). Продавец выбирает на строке SO «Box of 24», количество 3. Какая цена за единицу строки, сумма строки и Demand в отгрузке?
6. Сценарий: мука хранится в kg, поставщик продаёт мешками по 25 kg, а пекарня продаёт её в пачках по 2 kg. Что и где нужно настроить (настройка, единицы, поля продукта), чтобы PO на 8 мешков пришёл на склад правильным количеством? Сколько kg покажет приёмка?

## Документация

- [Units of measure (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/configure/uom.html)
- [Packaging (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/configure/packaging.html)
- [Packages и Package Types (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/configure/package.html)
- [Odoo 19 release notes](https://www.odoo.com/odoo-19-release-notes)
