---
title: Прогноз, ожидаемая выручка, Win/Loss и переход к котировке
slug: crm-forecast-win-loss-to-quotation
direction: odoo-functional
module: crm
order: 60
level: intermediate
kind: lesson
est_minutes: 15
summary: 'Отчёты: прогноз, ожидаемая выручка, Win/Loss; переход к котировке. Модуль «CRM», подготовка к Odoo 19 Functional Certification.'
outcomes:
- 'Forecast: прогноз по дате закрытия'
- Prorated Revenue — то, что на самом деле рисует прогноз
- 'Pipeline Analysis: конструктор отчётов'
- Отчёт Expected Revenue
prerequisites: []
tags:
- crm
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Forecast report (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/crm/performance/forecast_report.html
- title: Expected revenue report (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/crm/performance/expected_revenue_report.html
- title: Pipeline Analysis / Win-Loss (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/crm/performance/win_loss.html
- title: Create and send quotations (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/crm/acquire_leads/send_quotes.html
- title: Odoo 19 release notes
  url: https://www.odoo.com/odoo-19-release-notes
status: published
updated: 2026-12-09
lang: ru
---

## 1. Зачем смотреть отчёты и зачем котировка

В 2.1–2.5 мы собрали пайплайн: этапы, команды, источники, скоринг, активности, Lost и дубли. Но руководитель смотрит не на отдельные карточки, а на три вопроса:

- сколько денег реально ожидать в ближайшие месяцы (**прогноз** и **ожидаемая выручка**);
- где воронка выигрывает и проигрывает (**Win/Loss**);
- доведена ли «горячая» сделка до коммерческого предложения (**New Quotation**).

Отчёты в CRM живут в меню *CRM ‣ Reporting*. Два главных пункта: **Forecast** и **Pipeline**. Отдельного пункта «Expected Revenue» или «Win/Loss» в меню нет: оба отчёта собираются на странице **Pipeline Analysis** фильтрами, мерами и группировками.

> Главная мысль урока: в шапке колонки Forecast число — это не сумма Expected Revenue, а сумма **Prorated Revenue** = Expected Revenue × Probability. А Lost-сделки попадут в Win/Loss только если включить **Include archived**.

## 2. Forecast: прогноз по дате закрытия

Путь: *CRM ‣ Reporting ‣ Forecast*.

По умолчанию отчёт показывает **opportunities текущего пользователя** (фильтр My Pipeline), у которых Expected Closing попадает в ближайшие **четыре месяца**, **плюс** сделки **без** даты Expected Closing. Группировка — по **месяцу** Expected Closing, вид по умолчанию — **канбан**. Фильтр периода в поиске называется **Upcoming Closings**.

На карточке opportunity поле называется **Expected Closing** (`date_deadline`). Именно по нему строятся колонки.

Как сдвинуть срок прямо из отчёта:

- перетащи карточку в другую месячную колонку — Odoo ставит Expected Closing на **последний день нового месяца**;
- или открой карточку с Forecast и поправь дату в календаре на форме — можно выбрать любой день, не только конец месяца.

Период группировки меняется так: стрелка у строки поиска → **Group By** → **Expected Closing** → день / неделя / месяц / квартал / год.

Другие виды того же отчёта (иконки справа вверху): график (столбцы, линия, круговая), сводная таблица (pivot) и список. В pivot можно взять несколько мер и смотреть разрез по месяцу и этапу.

::: note
**Для разработчика:** действие `crm_lead_action_forecast`, контекст `search_default_assigned_to_me`, `search_default_forecast` (фильтр Upcoming Closings, `forecast_filter: 1`), `search_default_date_deadline` (группировка `date_deadline:month`), `forecast_field: date_deadline`. Канбан — `js_class="forecast_kanban"`.
:::

## 3. Prorated Revenue — то, что на самом деле рисует прогноз

В шапке каждой месячной колонки Forecast, справа от прогресс-бара, показано число. Документация называет его то Expected Revenue, то prorated revenue — путаница нарочно полезна для экзамена. Считается так:

```javascript
Prorated Revenue = Expected Revenue × Probability
```

В коде 19 это хранимое вычисляемое поле `prorated_revenue`: `round(expected_revenue * probability / 100, 2)`. Если сделку перетащить в другой месяц, сумма колонки пересчитывается сразу.

Пример из официальной документации. Июнь, две opportunities:

- Global Solutions: Expected Revenue `$3 800`, вероятность `90 %` → prorated `$3 420`;
- Quote for 600 Chairs: `$22 500` × `20 %` → `$4 500`.

В шапке июня будет **\$7 920**, а не \$26 300. Большая «сырая» сделка с низкой вероятностью не должна перевешивать почти закрытую маленькую.

Если установлено приложение Subscriptions, в мерах появляются ещё Expected MRR, Prorated MRR, Recurring Revenues и Prorated Recurring Revenues. Для сертификации достаточно помнить обычную пару Expected / Prorated.

## 4. Pipeline Analysis: конструктор отчётов

Путь: *CRM ‣ Reporting ‣ Pipeline*. Открывается страница **Pipeline Analysis**.

По умолчанию: **столбчатая диаграмма с накоплением** (stacked bar) по всем opportunities, **созданным в текущем году**. Столбцы — это **количество** (мера Count) сделок, которые сейчас находятся на каждом этапе; цвет показывает месяц, когда сделка попала на этот этап.

Виды (справа вверху):

- **Graph** — вид по умолчанию, сравнение по этапам;
- **Pivot** — таблица, по умолчанию Expected Revenue по этапу и месяцу; можно добавить продавца, кампанию и другие разрезы;
- **Cohort** — динамика по датам **Created on** и **Closed Date** (день, неделя, месяц, квартал, год; по умолчанию неделя). Кастомные группировки cohort **не поддерживает**;
- **List** — список отдельных записей.

::: warning
**Перед сборкой своего отчёта** документация прямо требует: сначала **сними фильтры по умолчанию** в строке поиска, и только потом добавляй свои. Иначе «ожидаемая выручка за ноябрь» смешается с «создано в этом году» и «моя воронка».
:::

### Фильтры

Готовые фильтры: **My Pipeline**, **Active** (Ongoing или Rotting), **Inactive** (Lost, Won **и** Archived), **Won**, **Lost**, **Created on**, **Expected Closing**, **Date Closed** (когда сделку отметили как Won), **Archived**, **Custom Filter**. Если в настройках CRM включены лиды, появляются ещё **Opportunities** и **Leads**.

Помни из 2.5: Archived ≠ Lost. Фильтр Archived покажет и просто архив, и проигранные. Фильтр Lost — только записи со статусом Lost.

### Группировки

**Group By** применяется **последовательно**: порядок кликов меняет картинку. Готовые варианты: Salesperson, Sales Team, City, Country, Company (если мультикомпания), Stage, Campaign, Medium, Source, Creation Date, Conversion Date, Expected Closing, Closed Date, Lost Reason, плюс Custom Group.

Campaign / Medium / Source — это атрибуция маркетинга (приложение Marketing Automation). Для экзамена достаточно знать, что по ним можно группировать.

### Меры (Measures)

Кнопка **Measures** слева вверху. По умолчанию — **Count**. Другие меры:

- **Days to Assign** — сколько дней от создания до назначения продавца;
- **Days to Close** — сколько дней до закрытия; «закрыта» здесь = отмечена как **Won**;
- **Days To Convert** — сколько дней ушло на конвертацию в opportunity;
- **Exceeded Closing Days** — на сколько дней сделка превысила Expected Closing;
- **Expected Revenue** и **Prorated Revenue**;
- **Count**.

## 5. Отчёт Expected Revenue

Это не отдельный пункт меню, а готовый рецепт на Pipeline Analysis.

Смысл по документации: **ожидаемая выручка** — суммарная денежная стоимость лидов/сделок, которые планируют закрыть к определённой дате (обычно конец текущего месяца). В выборку попадают **активные** записи, у которых дата Expected Closing **заполнена**. Такой отчёт помогает руководителю увидеть, кто тянет план, а кому нужна помощь.

Как собрать (после того как снял фильтры по умолчанию):

1. **Measures** → **Expected Revenue**.
2. **Add Custom Filter**, вверху формы должно быть **Match all** (все правила сразу, не any).
3. Правило: **Expected Closing** → **is set** (без даты сделка в отчёт не попадает — в отличие от Forecast).
4. Плюсик рядом с правилом дублирует его: во второй копии оператор **is between** и границы периода (обычно начало и конец месяца или квартала).
5. **New Rule**: **Salesperson** → **is set** — отсекает сделки без продавца.
6. По желанию: **Sales Team** → **is in** → одна или несколько команд (несколько команд = логика «или»). Если нужен отчёт по всей компании, это правило **не добавляй**.
7. **Add**.

Виды:

- график по умолчанию — **stacked bar**; столбцы и линия умеют накопление, **круговая — нет**;
- список — клик открывает карточку; в дополнительные колонки стоит добавить Expected Closing и Probability;
- pivot: по оси X — этапы, по Y — дата создания; иконка ⇄ меняет оси местами; плюсик у Total добавляет группировку. **Insert in Spreadsheet** вставляет таблицу в редактируемую таблицу приложения Dashboards (и в Documents, если это приложение установлено).

## 6. Отчёт Win/Loss

Win/Loss — это отношение числа выигранных сделок к числу проигранных за период:

```javascript
Win/Loss Ratio = Opportunities Won / Opportunities Lost
```

Руководитель продаж обычно группирует по продавцу или команде (кто конвертирует лучше). Маркетинг — по Source / Medium (какой канал приносит победы).

Рецепт из документации, отчёт за текущий год, группировка Stage → Won/Lost → Salesperson:

1. *CRM ‣ Reporting ‣ Pipeline*.
2. Если лиды включены — в фильтрах должны быть и **Opportunities**, и **Leads**.
3. **Custom Filter**: поле **Won/Lost** = **Won**; **New Rule** → **Lost**; обязательно включи переключатель **Include archived** в правом верхнем углу окна → **Search**.
4. **Group By** → **Stage**, затем **Custom Group** → **Won/Lost**, затем **Salesperson**.
5. По умолчанию столбцы накопленные; чтобы стояли рядом, выключи переключатель **Stacked**.

::: warning
**Без Include archived отчёт Win/Loss почти наверняка врёт.** Проигранные сделки архивируются (урок 2.5). Даже при включённом фильтре Lost они могут не попасть в выборку, если архивные записи не включены. Простого Archived недостаточно: архив без Probability = 0 — это не Lost и в числитель/знаменатель Win/Loss не идёт.
:::

В списке выигранные строки **жирные**, проигранные — приглушённые. В pivot по умолчанию группировка по Stage и мера Expected Revenue. Если кнопка **Insert in Spreadsheet** серая из‑за дублирующих группировок, документация советует убрать группировку Stage из строки поиска. Cohort по Created on и Closed Date как раз удобен, чтобы увидеть «урожайные» и «тихие» недели; кастомные группы в нём недоступны.

## 7. Переход к котировке: New Quotation

Когда opportunity квалифицирована, следующий шаг — коммерческое предложение. Это уже документ Sales, но стартует он с карточки CRM.

На форме opportunity кнопка **New Quotation** слева вверху. Рядом смарт-кнопка **Quotations** с числом уже созданных котировок.

::: warning
Кнопка **New Quotation** появляется, только если установлено приложение **Sales**. Поле **Customer** на opportunity **не обязательно** — но отправить котировку без клиента нельзя.
:::

Если Customer пустой, по нажатию New Quotation откроется окно с тремя вариантами:

- **Create a new customer** — создать контакт из данных карточки;
- **Link to an existing customer** — привязать к уже существующему;
- **Do not link to a customer** — котировка без клиента (её можно подготовить, но для отправки клиента всё равно придётся указать).

На форме котировки проверь и при необходимости поправь: Customer, Referrer, Invoice Address, Delivery Address, **Quotation Template**, **Expiration**, Recurring Plan (если подписка), Pricelist, Payment Terms. Поле **Quotation Date** видно только в режиме разработчика: для черновика/отправленной это дата создания, для подтверждённой — дата подтверждения.

Срок действия:

- поле **Expiration** заполняется автоматически от даты создания и настройки *Sales ‣ Configuration ‣ Settings ‣ Quotations & Orders ‣ Default Quotation Validity*;
- чтобы отключить автоистечение, поставь в этой настройке **0**;
- если выбран шаблон, срок берётся из поля **Quotation Validity** на шаблоне (*Sales ‣ Configuration ‣ Sales Orders ‣ Quotation Templates*).

Строки заказа: вкладка **Order Lines** → **Add a product** или кнопка **Catalog** (карточки товаров, категории и атрибуты слева, Add / количество, затем **Back to Quotation**). Секции: **Add a section**, затем перетащить за иконку слева.

Дальше:

- **Preview** открывает котировку так, как её увидит клиент на портале; назад — **Return to edit mode**;
- **Send by Email** открывает письмо по шаблону (контакт, сумма, название) с PDF-вложением → **Send**. Копия письма падает в chatter. Шаблон меняется через **Load template** или его внутреннюю ссылку.

Счётчики на opportunity:

- **Quotations** считает котировки в состояниях draft и sent (черновик и отправлена). Подтверждённый заказ **уходит** из этого числа и появляется на смарт-кнопке **Orders** вместе с суммой подтверждённых заказов (без налога, в валюте компании).

Когда клиент ответил, вернись на opportunity по «хлебным крошкам» или через *CRM ‣ Sales ‣ My Pipeline* и нажми **Won** или **Lost** — иначе прогноз и Win/Loss разъедутся с реальностью (логика Lost — в уроке 2.5).

::: note
По коду 19 (`sale_crm`): `quotation_count` = заказы в `draft`/`sent`; `sale_order_count` и сумма Orders — все, кроме `draft`/`sent`/`cancel`. При подтверждении заказа, если сумма без налога больше Expected Revenue и валюта та же, Odoo может подтянуть Expected Revenue с заказа (сообщение в chatter: «Expected revenue has been updated based on the linked Sales Orders»).
:::

## 8. Сценарий: «ЛакКраска» смотрит ноябрь и выставляет счёт-предложение

Команда «B2B Office» (Анна и Борис) закрывает ноябрь. Директор хочет понять, что реально придёт в кассу, почему проигрываем и довести живую сделку до котировки.

1. Анна открывает *CRM ‣ Reporting ‣ Forecast*. В декабрьской колонке висит её opportunity «Поставка краски в ТЦ Galleria»: Expected Revenue 12 000, вероятность 70 % → в шапке декабря она даёт **8 400**, а не 12 000. Сделка «Офис на Немиге» у Бориса без даты закрытия тоже видна (фильтр Upcoming Closings включает пустую дату) — директор просит Бориса перетащить её в декабрь. Expected Closing становится **31 декабря**.
2. Чтобы увидеть всю команду, а не только свою воронку, директор снимает My Pipeline и ставит Group By → Sales Team. Для плана на декабрь он идёт в *Reporting ‣ Pipeline*, **снимает фильтры по умолчанию**, Measures → Expected Revenue, Custom Filter: Expected Closing is set, Expected Closing is between 1 и 31 декабря, Salesperson is set, Sales Team is in «B2B Office», Match all.
3. Win/Loss за год: Custom Filter Won/Lost = Won + Lost, **Include archived**, Group By Stage → Won/Lost → Salesperson, Stacked выключен. Половина потерь Анны — на этапе Negotiation, причина «Выбрали конкурента» (урок 2.5). Это уже не сюрприз, а аргумент пересмотреть прайс.
4. По сделке Galleria клиента ещё нет в поле Customer. Анна нажимает **New Quotation** → **Create a new customer** → шаблон, срок из Default Quotation Validity, позиции через Catalog → **Preview** → **Send by Email**. На карточке Quotations = 1. Клиент подтверждает, котировка становится заказом: Quotations = 0, сумма появляется на **Orders**. Анна возвращается на opportunity и жмёт **Won**. Прогноз и Win/Loss после этого начинают говорить правду.

## 9. Что важно в Odoo 19 по этой теме

- В официальных release notes Odoo 19 отдельных изменений для Forecast, Pipeline Analysis, Expected Revenue и Win/Loss нет: формула prorated, окно Include archived и кнопка New Quotation работают по той же логике, что и в 18.
- На экзамене опирайся на документацию 19: фильтры **Won / Lost / Active / Inactive** согласованы с хранимым **Won/Lost** (`won_status`) из урока 2.5; Inactive включает Won, Lost и Archived.
- Pivot можно вставить в Spreadsheet / Dashboards кнопкой Insert in Spreadsheet (серая, если группировки дублируются).

## 10. Вопросы в стиле сертификации

1. Что по умолчанию показывает отчёт **Forecast** в Odoo 19? A) Все сделки компании за текущий год B) Opportunities текущего пользователя, которые должны закрыться в ближайшие 4 месяца, плюс сделки без Expected Closing C) Только выигранные сделки текущего месяца D) Все лиды без исключения, сгруппированные по этапу
2. В июньской колонке Forecast две сделки: Expected Revenue `$3 800` при вероятности 90 % и `$22 500` при 20 %. Какое число будет в шапке колонки? A) `$26 300` B) `$7 920` C) `$3 420` D) `$22 500`
3. Менеджер в канбане Forecast перетащил opportunity из колонки июня в колонку июля. Что произойдёт с полем Expected Closing? A) Дата не изменится B) Станет первым днём июля C) Станет последним днём июля D) Вероятность обнулится, сделка станет Lost
4. Руководитель собирает Win/Loss: включает фильтр Lost, но не ставит **Include archived**. Что верно? A) Все проигранные сделки точно попадут в отчёт, потому что фильтр Lost достаточный B) Проигранные сделки могут не попасть в отчёт, потому что они архивированы C) В отчёт попадут только сделки со статусом Rotting D) Odoo запретит строить отчёт без группировки по этапу
5. На opportunity поле Customer пустое, приложение Sales установлено. Что будет при нажатии **New Quotation**? A) Ошибка, котировку создать нельзя, пока не заполнен Customer B) Откроется окно: Create a new customer / Link to an existing customer / Do not link to a customer C) Opportunity автоматически станет Won D) Кнопка New Quotation на opportunity не существует, котировку создают только в Sales
6. Сценарий: директор «ЛакКраски» хочет (а) увидеть прогноз выручки своей команды на декабрь с учётом вероятности, (б) посчитать Win/Loss за год по продавцам и причинам проигрыша, (в) выставить котировку по сделке без клиента и после подтверждения корректно закрыть opportunity. Опиши путь в меню, какие фильтры/меры/группировки включить или снять, и какие кнопки нажать.

## Документация

- [Forecast report (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/crm/performance/forecast_report.html)
- [Expected revenue report (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/crm/performance/expected_revenue_report.html)
- [Pipeline Analysis / Win-Loss (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/crm/performance/win_loss.html)
- [Create and send quotations (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/crm/acquire_leads/send_quotes.html)
- [Odoo 19 release notes](https://www.odoo.com/odoo-19-release-notes)
