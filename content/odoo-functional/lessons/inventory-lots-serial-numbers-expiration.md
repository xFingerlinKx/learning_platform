---
title: Лоты, серийные номера, сроки годности
slug: inventory-lots-serial-numbers-expiration
direction: odoo-functional
module: inventory
order: 20
level: intermediate
kind: lesson
est_minutes: 15
summary: 'Отслеживание: лоты, серийные номера, сроки годности. Модуль «Склад и логистика (Inventory)», подготовка к Odoo 19 Functional Certification.'
outcomes:
- 'Включаем функцию: Inventory ‣ Configuration ‣ Settings ‣ Traceability'
- Настраиваем товар
- 'Типы операций: где можно создавать номера'
- Номера на приёмке и доставке
prerequisites: []
tags:
- inventory
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Product tracking
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/product_tracking.html
- title: Removal strategies (FIFO/LIFO/FEFO)
  url: https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/removal_strategies.html
status: published
updated: 2026-12-09
lang: ru
---

## 1. Зачем этот урок

В уроке 5.1 мы выяснили, что остаток — это **количество** товара во внутренних местоположениях. Но часто одного количества мало:

- поставщик кофе отзывает партию — нужно найти, кому мы её уже продали;
- клиент приносит сломанную кофемашину — нужно понять, та ли это машина, когда она пришла и от кого;
- молоко портится — нельзя отгрузить клиенту просроченную партию.

Для этого в Odoo есть **отслеживание (tracking)**: каждому остатку присваивается **лот** или **серийный номер**, а для скоропортящихся товаров — ещё и **сроки годности**.

> Главная мысль урока: **лот** — номер партии, один номер на много единиц. **Серийный номер** — номер одной единицы, всегда количество 1. Сроки годности бывают только у товаров с лотами или серийными номерами и хранятся **на лоте**, а не на товаре: на товаре — только «сколько дней», на лоте — конкретные даты.

Технически за этим стоит модель `stock.lot`: и лот, и серийный номер — это одна и та же запись, разница только в поле `tracking` товара.

## 2. Включаем функцию: Inventory ‣ Configuration ‣ Settings ‣ Traceability

В блоке **Traceability** настроек Inventory:

- **Lots & Serial Numbers** — главная галочка. Без неё на товаре нельзя выбрать отслеживание, нет меню *Products ‣ Lots/Serial Numbers*.
- **Expiration Dates** — сроки годности (устанавливает модуль `product_expiry`). Появляется после Lots & Serial Numbers, а при включении Lots & Serial Numbers Odoo ставит эту галочку **сам** (onchange в коде). Если сроки не нужны, её можно снять перед Save.
- **Display Lots & Serial Numbers on Delivery Slips** — печатать номера в накладной клиенту (полезно для гарантии и возвратов).
- **Display Expiration Dates on Delivery Slips** — печатать в накладной и срок годности. Работает только вместе с предыдущей: если снять показ лотов в накладной, Odoo снимает и эту.

Не забудь **Save**.

## 3. Настраиваем товар

Включённая настройка ничего не отслеживает сама: отслеживание задаётся **на каждом товаре**. *Inventory ‣ Products ‣ Products* → товар.

### Вкладка General Information

1. **Product Type** = **Goods** (у услуг и комбо отслеживания нет).
2. Галочка **Track Inventory** (технически `is_storable`): товар учитывается на складе.
3. Рядом с ней выпадающий список (технически `tracking`):
   - **By Quantity** (`none`) — только количество, по умолчанию;
   - **By Lots** (`lot`) — номер партии на много единиц;
   - **By Unique Serial Number** (`serial`) — номер на каждую единицу.

::: warning
Если у товара **уже есть остаток**, а ты включаешь лоты или серийные номера, Odoo покажет предупреждение: старый остаток окажется без номера. Документация советует присвоить номера существующему остатку через **инвентаризацию (inventory adjustment)**.
:::

### Вкладка Inventory → группа Traceability

Видна, только когда выбран By Lots или By Unique Serial Number:

- **Custom Lot/Serial** — **новое в Odoo 19**: префикс собственной нумерации для этого товара и рядом следующий номер. Подробно — в разделе 8.
- **Expiration Date** — галочка «у товара есть срок годности» (технически `use_expiration_date`). Видна, только когда включена настройка Expiration Dates.

### Группа Dates (появляется после галочки Expiration Date)

Четыре числа в **днях**, из которых Odoo сам посчитает даты на каждом новом лоте:

| Поле на товаре | Как считается | Смысл |
| --- | --- | --- |
| **Expiration Date** | N дней **после приёмки** | товар может стать опасным, употреблять нельзя |
| **Best Before Date** | N дней **до** Expiration | товар начинает портиться, но ещё не опасен |
| **Removal Date** | N дней **до** Expiration | товар надо убрать со склада; эту дату использует стратегия FEFO |
| **Alert Date** | N дней **до** Expiration | с этой даты лот попадает в фильтр Expiration Alerts |

> Ловушка для экзамена: только Expiration Date считается **вперёд от приёмки**. Остальные три — **назад от Expiration Date**, а не от приёмки.

Если числа не заполнены, даты на лоте можно ввести вручную при приёмке. Даже посчитанные автоматически даты можно поменять руками.

Ещё одно поле для сроков — **Responsible** (вкладка Inventory, блок Logistics): этот пользователь получит уведомление, когда у лота наступит Alert Date (подробнее в разделе 6).

## 4. Типы операций: где можно создавать номера

*Inventory ‣ Configuration ‣ Operations Types* → тип → блок **Lots/Serial Numbers** (виден для Receipt, Delivery и Internal Transfer при включённых лотах):

- **Create New** (`use_create_lots`) — на этой операции можно вводить **новые** номера;
- **Use Existing ones** (`use_existing_lots`) — можно выбирать только **существующие** номера.

По документации по умолчанию: на **приёмке** новые номера создавать можно, а существующие использовать нельзя; на **доставке** — наоборот, только существующие. Это защита от опечатки: кладовщик не «придумает» серийник, которого нет на складе.

> Совет из документации: для межскладских перемещений с лотами удобно включить **Use Existing** и на приёмке склада-получателя: товар приходит с уже существующими номерами.

## 5. Номера на приёмке и доставке

### Приёмка

Подтвердил PO → смарт-кнопка **Receipt**. Если нажать **Validate** без номеров, Odoo выдаст ошибку: для отслеживаемого товара нужен лот или серийный номер.

На строке товара во вкладке **Operations** нажимаем **Details** → окно **Detailed Operations**. Три способа ввести номера:

1. **Add a line** — вручную: Lot/Serial Number и Quantity. Для лотов можно разбить приход на несколько партий: несколько строк, пока сумма не сравняется с Demand.
2. **Generate Serials/Lots** — **First Serial Number** (например `CM-0001`; Odoo сам поймёт шаблон по последнему числу) + **Number of SN** + галочка **Keep current lines** (оставить уже введённые строки; без неё список заменится) → **Generate**.
3. **Import Serials/Lots** — вставить список номеров, по одному в строке (удобно скопировать из Excel поставщика), Keep current lines → Generate. Кнопки нет, если в типе операции выключено Create New.

Для серийных номеров каждая строка имеет количество 1. Документация отдельно отмечает: если сгенерировать номеров больше, чем Demand, Odoo всё равно позволит принять или отгрузить это количество.

Если у товара есть срок годности, в Detailed Operations сразу заполнена колонка **Expiration Date**. Если дней на товаре нет, дату вводят вручную.

После Validate на приёмке появится смарт-кнопка **Traceability** — отчёт о прослеживаемости.

### Доставка

Подтвердил SO → смарт-кнопка **Delivery** → **Details** на строке. Колонка **Pick From** показывает, какой лот и из какого местоположения Odoo выбрал **сам**. Выбор зависит от стратегии изъятия (**FIFO, LIFO, FEFO**, урок 5.7) и от того, хватает ли остатка в одном лоте. Количество можно поменять и добрать из другого лота.

Номера также видны прямо в строке операции: значок настройки колонок справа от вкладки Operations → галочка **Serial Numbers**.

## 6. Сроки годности в работе

### Как Odoo считает даты (по коду 19.0)

- При приёмке: Expiration Date = **запланированная дата приёмки** (Scheduled Date) + дни из товара. Остальные три даты = Expiration Date − их дни.
- Если лот создают вручную в меню Lots/Serial Numbers, отсчёт идёт от **текущего момента**.
- Если на существующем лоте вручную сдвинуть Expiration Date, например на +5 дней, Odoo сдвинет Best Before, Removal и Alert на те же +5 дней.

### Где это видно

- Форма лота: группа **Dates** — **Expiration**, **Alert from**, **Best before**, **Removal Date**. Справа вверху значок: жёлтый **Expiring** (Alert Date уже наступила, Expiration ещё нет) или красный **Expired** (Expiration Date наступила).
- Список *Products ‣ Lots/Serial Numbers*: фильтр **Expiration Alerts** (все лоты, у которых Alert Date уже наступила). Колонки с датами скрыты, включаются через значок настройки колонок.
- В выпадающем списке выбора лота к имени добавляется пометка «--Expired--» или «--Expire on …--».
- **Уведомление:** плановое действие (cron) находит лоты, у которых наступила Alert Date и есть остаток во **внутреннем** местоположении, и создаёт активность **«Alert Date Reached»** пользователю из поля **Responsible** товара (если Responsible пуст — OdooBot). **Один раз на лот**: если потом сдвинуть дату, повторной активности не будет.

### Попытка отгрузить просрочку

Когда ты нажимаешь **Validate** на перемещении, в котором есть отобранная строка с лотом, у которого **Expiration Date уже наступила** или **Removal Date уже прошла**, Odoo откроет окно **Confirmation**: «You are going to deliver … which is expired or should at least be removed from stock». Три кнопки:

- **Confirm** — провести всё как есть, с просрочкой;
- **Proceed except expired** — удалить просроченные строки и провести остальное;
- **Discard** — отменить.

::: note
Для FEFO (First Expired, First Out) важна именно **Removal Date** лота: в справке поля так и написано — «This date will be used in FEFO removal strategy». Подробно FEFO разберём в уроке 5.7. Документация пишет: чтобы продавать скоропортящиеся товары правильно, у местоположения или категории товара должна стоять стратегия FEFO.
:::

## 7. Управление номерами и прослеживаемость

*Inventory ‣ Products ‣ Lots/Serial Numbers* — список всех номеров, по умолчанию сгруппированный по товарам.

- Сгруппировать по номерам: сначала убрать фильтры по умолчанию → **Group By ‣ Add Custom Group ‣ Lot/Serial Number**. У настоящего серийного номера в группе ровно одна единица.
- **New** — создать номер заранее: Odoo предложит следующий номер, ты выбираешь **Product**. Это только **резерв номера**: он станет «живым» остатком, когда его выберут на приёмке или в инвентаризации.
- Поля формы: **Lot/Serial Number**, **Internal Reference** (свой внутренний номер, если он отличается от номера производителя), **Company**, **Description**. У лота с движениями **Product** и количество поменять нельзя.
- Свои поля без Studio: **Add Properties** (меню шестерёнки) или кнопка **Add a Property** — например «Страна происхождения зерна».
- Смарт-кнопки **Location** (где лежит остаток этого номера) и **Traceability** (все операции с ним: откуда пришёл, где хранился, кому ушёл).
- Номер можно фильтровать и в отчётах *Inventory ‣ Reporting*: Locations, Moves History, Moves Analysis.

## 8. Что изменилось в Odoo 19: своя нумерация лотов на товаре

В 18.0 у всех товаров была одна общая последовательность номеров лотов (`0000001`, `0000002`…). В 19.0 на товаре (вкладка Inventory → Traceability) появилось поле **Custom Lot/Serial** (`serial_prefix_format`) и рядом показан следующий номер (`next_serial`):

- вводишь префикс, например `CM-%(y)s-`, — Odoo создаёт последовательность «\<товар> Serial Sequence» с 7 цифрами, и новые номера для этого товара будут вида `CM-26-0000001`;
- в префиксе можно использовать коды дат: `%(year)s`, `%(y)s`, `%(month)s`, `%(day)s`, `%(doy)s`, `%(woy)s` и другие (подсказка к полю);
- если у **нескольких товаров одинаковый префикс**, у них **общая** последовательность, иначе она своя у каждого;
- если очистить поле, товар вернётся к общей последовательности по умолчанию.

Технически: `product.template.lot_sequence_id` (Many2one на `ir.sequence`), а имя нового `stock.lot` берётся из `product_id.lot_sequence_id.next_by_id()`. В документации 19.0 этого поля пока нет: я проверил его по исходникам `stock/models/product.py` (в 18.0 его нет).

Остальное (Track Inventory + By Lots / By Unique Serial Number, четыре даты, Expiration Alerts) работает как в 18.

## 9. Сценарий «ОфисКомфорт»: кофе с партиями и кофемашины с серийниками

«ОфисКомфорт» начинает продавать офисам кофе в зёрнах и кофемашины. Требования: при отзыве партии кофе находить всех клиентов; на каждую машину вести гарантию по серийному номеру; не отгружать кофе, у которого истекает срок.

**Шаг 1. Настройки.** Inventory ‣ Configuration ‣ Settings ‣ Traceability: Lots & Serial Numbers (Expiration Dates включится сама), Display Lots & Serial Numbers on Delivery Slips, Display Expiration Dates on Delivery Slips → Save.

**Шаг 2. Кофе «Арабика 1 кг».** General Information: Goods, Track Inventory → By Lots. Inventory: Custom Lot/Serial = `ARB-%(y)s-`, галочка Expiration Date; Dates: Expiration Date 365, Best Before 30, Removal 15, Alert 20; Responsible = кладовщик Ирина.

**Шаг 3. Кофемашина «Barista Pro».** Goods, Track Inventory → By Unique Serial Number, без сроков.

**Шаг 4. Приёмка.** PO на 50 кг кофе и 5 машин, приёмка `MSK/IN/00012` запланирована на **10.12.2026**.

- Кофе: Details → Add a line → лот `ARB-26-0000001`, 50 шт. Expiration Date подставилась сама: **10.12.2027**.
- Машины: Details → Generate Serials/Lots → First Serial Number `BP-1001`, Number of SN = 5 → номера BP-1001 … BP-1005, по 1 шт. → Validate.

На лоте кофе Odoo посчитает: Best before = 10.11.2027, Alert = 20.11.2027, Removal = 25.11.2027.

**Шаг 5. Продажа.** SO на 10 кг кофе и 1 машину → Delivery → Details: Pick From показывает лот `ARB-26-0000001`; для машины выбираем существующий BP-1003 (новый номер ввести нельзя: у доставки выключено Create New) → Validate → в Delivery Slip печатаются лот, срок годности и серийник.

**Шаг 6. Сигнал о сроке.** 20.11.2027 у Ирины появляется активность «Alert Date Reached», лот получает значок Expiring и попадает в фильтр Expiration Alerts. Если 26.11.2027 кто-то попробует отгрузить этот лот, при Validate откроется Confirmation: правильный ответ — **Proceed except expired** или Discard.

**Шаг 7. Отзыв.** Поставщик сообщает о браке в партии. Lots/Serial Numbers → `ARB-26-0000001` → **Traceability**: все доставки с этим лотом и клиенты; **Location**: где лежит остаток.

## 10. Вопросы для самопроверки

1. Ты включил Lots & Serial Numbers и сохранил настройки, но на приёмке кофе нет ни кнопки Details для номеров, ни колонки Lot/Serial Number. Самая вероятная причина?  
   A) Не включены Expiration Dates  
   B) У товара в Track Inventory выбрано By Quantity  
   C) Не включена настройка Multi-Step Routes  
   D) Лоты работают только с модулем Manufacturing
2. Товар отслеживается By Unique Serial Number, на приёмке Demand = 5. Как это правильно оформить?  
   A) Одна строка: номер SN-1, Quantity 5  
   B) Пять строк по одной штуке, например через Generate Serials/Lots: First Serial Number SN-1, Number of SN 5  
   C) Серийные номера присваиваются только на доставке, приёмку можно провести без них  
   D) Одна строка без номера, номера потом добавит инвентаризация
3. У товара: Expiration Date 180 дней, Best Before 30, Removal 10, Alert 14. Приёмка запланирована на 01.03.2027, лот создан на ней. Какой будет **Removal Date** лота?  
   A) 28.08.2027  
   B) 18.08.2027  
   C) 14.08.2027  
   D) 11.03.2027
4. Кладовщик нажимает Validate на доставке, в которой отобран лот с уже прошедшей Removal Date (Expiration Date ещё не наступила). Что произойдёт?  
   A) Ничего особенного: важна только Expiration Date  
   B) Ошибка, провести доставку невозможно  
   C) Окно Confirmation с кнопками Confirm, Proceed except expired и Discard  
   D) Odoo сам заменит лот на свежий без вопросов
5. Что верно про поле Custom Lot/Serial в Odoo 19?  
   A) Оно задаёт формат штрихкода на этикетке  
   B) Это префикс последовательности номеров для товара; товары с одинаковым префиксом используют общую последовательность  
   C) Это обязательное поле для товаров с лотами  
   D) Оно есть только у товаров с серийными номерами, у лотов его нет
6. Сценарий: аптека-склад «ОфисКомфорт Мед» принимает витамины партиями. Нужно: номер партии вида `VIT-2027-0000001`; срок годности 2 года от приёмки; за 60 дней до него ответственный должен получить уведомление; за 30 дней партия должна перестать участвовать в отборе по FEFO; клиент видит партию и срок в накладной; на доставке нельзя придумать новый номер. Опиши по шагам все настройки: в Settings, на товаре (какие вкладки и значения) и в типах операций. И объясни, где искать всех клиентов, получивших партию, при отзыве.

## Документация

- [Product tracking](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/product_tracking.html) · [Lot numbers](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/product_tracking/lots.html) · [Serial numbers](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/product_tracking/serial_numbers.html) · [Expiration dates](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/product_tracking/expiration_dates.html)
- [Removal strategies (FIFO/LIFO/FEFO)](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/removal_strategies.html)
- Исходники 19.0: [stock/models/product.py (tracking, Custom Lot/Serial)](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/product.py) · [stock/models/stock\_lot.py](https://github.com/odoo/odoo/blob/19.0/addons/stock/models/stock_lot.py) · [product\_expiry/models/production\_lot.py](https://github.com/odoo/odoo/blob/19.0/addons/product_expiry/models/production_lot.py) · [product\_expiry/models/stock\_move\_line.py](https://github.com/odoo/odoo/blob/19.0/addons/product_expiry/models/stock_move_line.py) · [product\_expiry/models/stock\_picking.py](https://github.com/odoo/odoo/blob/19.0/addons/product_expiry/models/stock_picking.py)
