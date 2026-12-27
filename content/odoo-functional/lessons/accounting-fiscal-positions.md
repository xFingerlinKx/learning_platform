---
title: 'Фискальные позиции: автоопределение, замена налогов и счетов (новое в 19)'
slug: accounting-fiscal-positions
direction: odoo-functional
module: accounting
order: 30
level: intermediate
kind: lesson
est_minutes: 15
summary: 'Фискальные позиции в Odoo 19: автоопределение по стране, замена налогов и счетов без таблицы маппинга. Модуль «Бухгалтерия и счета (Accounting)», подготовка к Odoo 19 Functional Certification.'
outcomes:
- Где настраивается и как выглядит форма
- 'Tax mapping в Odoo 19: налог сам говорит, что он заменяет'
- Account mapping
- 'Применение: автоматически, вручную, через партнёра'
prerequisites: []
tags:
- accounting
- fiscal-positions
- taxes
- odoo-19
- certification
applies_to:
- odoo-19
sources: []
status: published
updated: 2026-12-27
lang: ru
---

## 1. Зачем этот урок

В уроке 6.2 мы разобрали сами налоги (`account.tax`): методы расчёта, Included in Price, группы, cash basis и схему B2B/B2C — там фискальная позиция уже мелькнула как способ заменить `VAT 21% Excluded` на `VAT 21% Included`. Сегодня разбираем сам механизм: **фискальные позиции** (`account.fiscal.position`).

Налоги и счета по умолчанию берутся из продукта (и его категории). Но один и тот же товар для разных клиентов облагается по-разному: внутренний клиент — местный НДС, B2B-клиент из другой страны ЕС с VAT-номером — 0% (intra-community), клиент вне ЕС — экспорт 0%. Фискальная позиция — это набор правил, который **автоматически адаптирует налоги и счета дохода/расхода** на документе под конкретного клиента/поставщика.

Применить её можно тремя способами: **автоматически**, **вручную** на документе или **назначив партнёру**.

::: note
**Главное новшество Odoo 19:** на форме фискальной позиции больше нет таблицы «Tax on Product → Tax to Apply». Документация говорит прямо: «Tax mapping is configured on taxes themselves». Теперь **налог-заменитель сам указывает**, к каким фискальным позициям он относится и какие налоги заменяет.
:::

---

## 2. Где настраивается и как выглядит форма

Путь: **Accounting ‣ Configuration ‣ Fiscal Positions** → открыть запись или **New**. Несколько позиций уже создаются пакетом фискальной локализации (например, для бельгийской компании — внутренняя, Intra-Community B2B, Extra-Community и т. п.).

Основные поля формы (сверено с `account/models/partner.py` в ветке 19.0):

- **Fiscal Position** (`name`) и **Company**.
- **Detect Automatically** (`auto_apply`) — включает автоопределение по условиям ниже.
- **VAT required** (`vat_required`) — «Apply only if partner has a VAT number».
- **Country Group** / **Country** — «Apply only if delivery country matches (the group)». Обрати внимание: сравнивается страна **адреса доставки**.
- **Federal States** и **Zip Range From/To** — дополнительные сужения внутри страны.
- **Foreign Tax ID** (`foreign_vat`) — ваш собственный налоговый номер в регионе, который покрывает эта позиция (регистрация НДС за рубежом, OSS-подобные сценарии). Требует указанной страны.
- **Account Mapping** — таблица **Account on Product → Account to Use Instead**.
- **Legal Notes…** — юридически обязательный текст, который печатается на котировках, SO, инвойсах и счетах поставщиков (например, «Reverse charge, art. 196 Directive 2006/112/EC»).
- Порядок позиций в списке (`sequence`, перетаскивание) — важен для автоопределения.

---

## 3. Tax mapping в Odoo 19: налог сам говорит, что он заменяет

На форме **налога** (**Accounting ‣ Configuration ‣ Taxes**) есть поля:

- **Fiscal Positions** (`fiscal_position_ids`) — к каким позициям относится этот налог.
- **Replaces** (`original_tax_ids`) — «List of taxes to replace when applying any of the stipulated fiscal positions». Выбрать можно только налоги **того же типа** (Sales/Purchase) и **«домашние»** (domestic: налог без фискальных позиций или привязанный к домашней позиции компании).
- **Replaced by** (`replacing_tax_ids`) — обратная сторона, только для чтения: на домашнем налоге видно, какие налоги его заменяют.

Как Odoo применяет позицию (метод `map_tax`):

```py
def map_tax(self, taxes):
    if not self:
        return taxes                       # нет позиции — налоги как есть
    if not self.tax_ids:                   # у позиции нет своих налогов
        return taxes.filtered(lambda tax: not tax.fiscal_position_ids)
    # иначе: каждый налог заменяется по tax_map, остальные остаются
    return browse(tax_map.get(tax.id, [tax.id]) for tax in taxes)
```

Отсюда три вывода для экзамена:

1. Домашний налог, для которого в позиции не нашлось заменителя, **остаётся** на строке.
2. Один домашний налог может заменяться **несколькими** налогами (список) — например, 0% + reverse-charge пара в закупках.
3. Чтобы налог «исчез» (полностью без налога), нужен налог-заменитель 0% или позиция без налогов — тогда со строки уберутся только налоги, привязанные к фискальным позициям.

::: warning
**Ловушка:** в 19 искать «где замапить налог» на форме позиции бесполезно. Открывай налог-заменитель (например, `0% EU`), заполни **Fiscal Positions** и **Replaces**.
:::

---

## 4. Account mapping

Работает от счетов дохода/расхода, заданных на продукте или категории продукта. В левой колонке — **Account on Product**, в правой — **Account to Use Instead**. Пример: `700000 Sales` → `700100 Sales EU`, чтобы выручка от ЕС-клиентов шла на отдельный счёт.

---

## 5. Применение: автоматически, вручную, через партнёра

**Автоматически.** Включить **Detect Automatically** и задать условия. Нюансы из доков:

- Если включена функция **Verify VAT Numbers**, позиции с **VAT required** применятся автоматически только при **валидном intra-community VAT**.
- В **eCommerce** налоги обновятся, когда клиент залогинится или заполнит billing-данные.

**Вручную.** На SO, PO, инвойсе или счёте поставщика — вкладка **Other Info** → поле **Fiscal Position**, причём **до добавления строк**.

**Через партнёра.** **Accounting ‣ Customers ‣ Customers** → партнёр → вкладка **Sales & Purchase** → **Fiscal Position** (или через приложение Contacts).

### Приоритет выбора (из `_get_fiscal_position`)

1. Позиция, назначенная вручную на партнёре, **всегда выигрывает** (сначала берётся адрес доставки, затем основной партнёр).
2. Если у партнёра нет страны — позиция не определяется.
3. Иначе берётся **первая подходящая** позиция с Detect Automatically по **sequence**.

::: note
Пример из доков: первая позиция — страна A, вторая — группа стран, включающая A. Клиенту из A применится только первая. Поэтому **конкретные** позиции ставь выше **общих**.
:::

---

## 6. Сценарий от начала до конца: бельгийская компания продаёт B2B в Германию

1. Компания в Бельгии, локализация BE. На продукте «Консультация» — домашний налог `21% S`, счёт дохода `700000`.
2. **Accounting ‣ Configuration ‣ Fiscal Positions**: позиция **Intra-Community B2B** — Detect Automatically ✓, VAT required ✓, Country Group = Europe. В Account Mapping: `700000 → 700100 Sales EU`. В Legal Notes — текст про reverse charge. В списке она стоит **выше** общей позиции для B2C ЕС (без VAT).
3. **Accounting ‣ Configuration ‣ Taxes**: налог `0% EU S` (intra-community) — Fiscal Positions = Intra-Community B2B, **Replaces** = `21% S`.
4. Контакт «Muster GmbH», страна Germany, VAT `DE…` (при включённом Verify VAT — валидный в VIES).
5. Создаём котировку: позиция подставляется автоматически (Other Info), строка получает `0% EU S` вместо `21% S`, при инвойсировании доход уходит на `700100`, Legal Notes печатаются на документе.
6. Тот же товар частному лицу из Германии (без VAT): VAT required не выполняется → B2B-позиция пропускается → срабатывает следующая подходящая по sequence (например, B2C ЕС или домашняя логика).
7. Клиент из США: ни одна ЕС-позиция не подходит — нужна отдельная позиция «Extra-Community» (Country Group = мир / без условий ниже по sequence) с налогом-заменителем экспорта 0%.

---

## 7. Что нового в 19 — коротко

- Tax mapping перенесён на налог: поля **Fiscal Positions**, **Replaces**, **Replaced by**.
- Позиция без собственных налогов убирает с документа налоги, привязанные к позициям, а домашние оставляет.
- Компания знает свою **домашнюю** позицию (`domestic_fiscal_position_id`), от неё вычисляется «домашность» налога (`is_domestic`).

---

## 8. Вопросы для самопроверки (стиль сертификации)

**Вопрос 1.** Где в Odoo 19 настраивается замена налога `21% S` на `0% EU S` для фискальной позиции Intra-Community B2B?

- A. На форме фискальной позиции, вкладка Tax Mapping, колонки Tax on Product / Tax to Apply
- B. На форме налога `0% EU S`: поля Fiscal Positions и Replaces
- C. На карточке продукта, вкладка Accounting
- D. В Accounting ‣ Configuration ‣ Settings ‣ Default Taxes

**Вопрос 2.** Две позиции с Detect Automatically: «Germany» (Country = Germany) и «EU» (Country Group = Europe). «EU» стоит в списке выше. Что получит клиент из Германии?

- A. Germany, потому что страна всегда точнее группы
- B. EU, потому что применяется первая подходящая по sequence
- C. Обе позиции сразу
- D. Ни одну — конфликт условий

**Вопрос 3.** У клиента из Франции в карточке (Sales & Purchase) вручную стоит позиция «Domestic», хотя есть подходящая авто-позиция «Intra-Community B2B». Какая применится на новой SO?

- A. Intra-Community B2B — автоопределение важнее
- B. Domestic — позиция, назначенная партнёру, всегда выигрывает
- C. Никакая — Odoo выдаст ошибку
- D. Зависит от sequence

**Вопрос 4.** Включён Verify VAT Numbers. У позиции стоит VAT required. У клиента в поле VAT введён невалидный номер. Что произойдёт?

- A. Позиция применится, VAT required проверяет только заполненность
- B. Позиция не применится автоматически — нужен валидный intra-community VAT
- C. Odoo не даст сохранить контакт
- D. Позиция применится, но с предупреждением

**Вопрос 5 (сценарий).** Бухгалтер создал позицию «Export», включил Detect Automatically, но **не создал ни одного** налога, у которого в Fiscal Positions стоит «Export». На продукте — домашний `21% S` и экологический сбор, привязанный к позиции «Domestic». Какие налоги будут на строке инвойса для клиента-экспортёра и что нужно сделать, чтобы был 0%?

**Вопрос 6 (сценарий).** Нужно, чтобы выручка от клиентов вне ЕС шла на счёт `700200 Export Sales`, а на инвойсе печаталось «Export exempt». Опиши, какие поля и где заполнить.

---

## Полезные ссылки

- Официальная документация Odoo 19: [Fiscal positions (tax and account mapping)](https://www.odoo.com/documentation/19.0/applications/finance/accounting/taxes/fiscal_positions.html) · [Taxes](https://www.odoo.com/documentation/19.0/applications/finance/accounting/taxes.html) · [B2B and B2C pricing](https://www.odoo.com/documentation/19.0/applications/finance/accounting/taxes/B2B_B2C.html) · [VAT numbers verification (VIES)](https://www.odoo.com/documentation/19.0/applications/finance/accounting/taxes/vat_verification.html)
- Код Odoo 19: [account/models/partner.py](https://github.com/odoo/odoo/blob/19.0/addons/account/models/partner.py) (`account.fiscal.position`: `auto_apply`, `vat_required`, `country_group_id`, `foreign_vat`, `map_tax`, `_get_fiscal_position`) · [account/models/account\_tax.py](https://github.com/odoo/odoo/blob/19.0/addons/account/models/account_tax.py) (`fiscal_position_ids`, `original_tax_ids`, `replacing_tax_ids`)
- Прошлый урок: [Урок 6.2 · Налоги углублённо: расчёт, группы, налог по оплате (cash basis), B2B/B2C](/directions/odoo-functional/lessons/accounting-taxes-advanced-cash-basis/)

Следующий урок: [Счета клиентам: создание, кредит-ноты, debit notes, нумерация, review-флаг (19)](/directions/odoo-functional/lessons/accounting-customer-invoices-credit-notes/).
