---
title: План счетов, типы счетов, журналы
slug: accounting-chart-of-accounts-journals
direction: odoo-functional
module: accounting
order: 10
level: intermediate
kind: lesson
est_minutes: 15
summary: План счетов, типы счетов и их влияние на отчёты, журналы и их настройки. Модуль «Бухгалтерия и счета (Accounting)», подготовка к Odoo 19 Functional Certification.
outcomes:
- Двойная запись за 3 минуты
- Фискальная локализация
- 'Типы счетов: таблица, которую нужно знать наизусть'
- 'Сценарий: «ОфисКомфорт» запускает новое направление'
prerequisites: []
tags:
- accounting
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Chart of accounts
  url: https://www.odoo.com/documentation/19.0/applications/finance/accounting/get_started/chart_of_accounts.html
- title: 'Accounting and Invoicing: Get started'
  url: https://www.odoo.com/documentation/19.0/applications/finance/accounting/get_started.html
- title: Accounting cheat sheet
  url: https://www.odoo.com/documentation/19.0/applications/finance/accounting/get_started/cheat_sheet.html
- title: Odoo 19 release notes
  url: https://www.odoo.com/odoo-19-release-notes
- title: account/models/account_account.py
  url: https://github.com/odoo/odoo/blob/19.0/addons/account/models/account_account.py
- title: account/models/account_journal.py
  url: https://github.com/odoo/odoo/blob/19.0/addons/account/models/account_journal.py
- title: account/views/account_journal_views.xml
  url: https://github.com/odoo/odoo/blob/19.0/addons/account/views/account_journal_views.xml
status: published
updated: 2026-12-20
lang: ru
---

## 1. Зачем этот урок

Всё, что мы прошли (продажи, закупки, склад), в итоге превращается в **проводки** (journal entries). Чтобы понимать, куда они попадают, нужны три базовых понятия:

- **двойная запись**: как устроена любая проводка (дебет и кредит);
- **план счетов** (Chart of Accounts): список всех счетов компании, и прежде всего **тип счёта**, который определяет поведение счёта;
- **журналы** (Journals): «книги», через которые проходят документы: инвойсы, счета поставщиков, банк, касса, прочие операции.

> Главная мысль урока: **счёт отвечает на вопрос «где лежат деньги»** (дебиторка, банк, доход, расход), а **журнал отвечает на вопрос «через какой документ они туда попали»** (инвойс, выписка, ручная операция). Каждая проводка принадлежит ровно одному журналу, а её строки бьют по нескольким счетам.

## 2. Двойная запись за 3 минуты

Источник: [Accounting cheat sheet](https://www.odoo.com/documentation/19.0/applications/finance/accounting/get_started/cheat_sheet.html).

- Каждый финансовый документ записывается как **проводка**, которая затрагивает несколько счетов.
- Проводка сбалансирована: **сумма дебетов = сумма кредитов**. Odoo не даст провести несбалансированную проводку.
- Баланс счёта в Odoo: **Balance = Debit − Credit**.
- Активы и расходы растут по дебету. Обязательства, капитал и доходы растут по кредиту.

Три проводки, которые нужно уметь «читать» на экзамене:

| Операция | Дебет | Кредит |
| --- | --- | --- |
| Учредители внесли капитал 1 000 | Bank and Cash: Cash 1 000 | Equity: Common Stock 1 000 |
| Инвойс клиенту 1 000 + НДС 20% | Receivable 1 200 | Income 1 000; Tax (Current Liabilities) 200 |
| Клиент оплатил инвойс | Bank 1 200 | Receivable 1 200 |

> Ты разработчик, поэтому полезная аналогия: `account.move` = проводка (заголовок, журнал, дата, номер), `account.move.line` = её строки (счёт, дебет, кредит, партнёр). Инвойс — это тоже `account.move`, просто с типом документа «инвойс» и в журнале Sales.

## 3. Фискальная локализация

- Страна, выбранная при создании базы (или новой компании), определяет **пакет фискальной локализации**, который ставится по умолчанию. Пакет добавляет готовый план счетов по правилам страны, налоги и налоговые отчёты.
- Проверить пакет: *Accounting ‣ Configuration ‣ Settings*, раздел **Fiscal Localization**, поле **Package**.
- В Odoo 19 есть и базовый (generic) пакет: план счетов, налоги и два налоговых отчёта, для стран без собственной локализации.

::: warning
**Правило для экзамена:** сменить пакет локализации можно, только пока в компании не проведена ни одна проводка. После первой проведённой проводки сменить локализацию компании нельзя.
:::

Источники: [Accounting and Invoicing: Get started](https://www.odoo.com/documentation/19.0/applications/finance/accounting/get_started.html) · [Chart of accounts](https://www.odoo.com/documentation/19.0/applications/finance/accounting/get_started/chart_of_accounts.html).

## 4. План счетов: где он и что в форме счёта

Меню: *Accounting ‣ Configuration ‣ Chart of Accounts*. Список можно сортировать по Code, Account Name, Type. Чтобы создать счёт, нажми **New** и заполни минимум три обязательных поля: **Code**, **Account Name**, **Type**.

| Поле (Odoo 19) | Что оно меняет |
| --- | --- |
| Code / Account Name | Идентификация счёта. Код задаёт и группу (см. ниже) |
| Type | Самое важное поле: поведение счёта, отчёты, закрытие года, начальные остатки (раздел 5) |
| Default Taxes | Налоги, которые подставляются, когда этот счёт выбран в строке инвойса или счёта поставщика. **В Odoo 19 только на инвойсах и счетах поставщиков, не в прочих проводках (Miscellaneous)** |
| Tags | Теги нужны некоторым отчётам (например, локальным налоговым и финансовым отчётам) |
| Currency | Если указана, по счёту можно проводить строки только в этой валюте, и счёт участвует в расчёте нереализованных курсовых разниц. Пусто = любая валюта |
| Allow Reconciliation | Строки счёта можно сопоставлять (reconcile): например, инвойс с оплатой. Только такие строки видны как кандидаты при сверке банка |
| Active | Переключатель архивации. Счёт, по которому уже есть проводки, удалить нельзя, его архивируют |
| Companies | Общий счёт для нескольких компаний (Shared Accounts, multi-company) |
| Description (вкладка) | Пояснение, когда использовать счёт (новое в 19) |

Детали, которые любят спрашивать:

- **Счёт нельзя удалить, если по нему есть проводки.** Документация называет это «Deprecated». В форме счёта Odoo 19 этот флажок выглядит как переключатель **Active**: выключаешь его, и счёт уходит в архив и перестаёт предлагаться.
- **Группы счетов** (Account Groups) по умолчанию определяются автоматически по коду: например, новый счёт 131200 попадёт в группу 131000. Вручную группы создают редко: режим разработчика, *Accounting ‣ Configuration ‣ Account Groups*, одинаковый префикс кода в полях From и to. Чтобы увидеть иерархию: *Accounting ‣ Reporting ‣ Trial Balance*, меню Options, **Hierarchy and Subtotals**.
- Когда создаёшь счёт и вводишь код, Odoo подставляет **тип и теги ближайшего по коду существующего счёта** (в исходниках 19.0 это `_get_closest_parent_account`). Если не задано ничего, тип по умолчанию Current Assets. Всегда проверяй тип глазами.
- У счетов с типом Fixed Assets и Non-current Assets (с приложением Assets, Enterprise) есть вкладка **Automation**: No / Create in draft / Create and validate. Последний вариант требует модель (Deferred Expense Model) и автоматически создаёт и проводит запись актива при проводке на этот счёт.
- В списке плана счетов для счетов Receivable и Payable есть переключатель **Non Trade**: такой счёт попадает в «неторговую» дебиторку или кредиторку в отчётах (например, займы сотрудникам).

## 5. Типы счетов: таблица, которую нужно знать наизусть

| Отчёт | Категория | Типы (как в интерфейсе) |
| --- | --- | --- |
| Balance Sheet | Assets | Receivable, Bank and Cash, Current Assets, Non-current Assets, Prepayments, Fixed Assets |
| Balance Sheet | Liabilities | Payable, Credit Card, Current Liabilities, Non-current Liabilities |
| Balance Sheet | Equity | Equity, Current Year Earnings |
| Profit & Loss | Income | Income, Other Income |
| Profit & Loss | Expense | Expenses, Other Expenses, Depreciation, Cost of Revenue |
| Other | Other | Off-Balance Sheet |

Тип нужен для четырёх вещей (по документации): описывает назначение и поведение счёта, используется в локальных юридических и финансовых отчётах, задаёт правила закрытия финансового года и создания начальных остатков.

Поведение, которое следует из типа (проверено по исходникам 19.0, `account/models/account_account.py`):

1. **Receivable и Payable всегда сверяемые.** Если выключить Allow Reconciliation на таком счёте, Odoo выдаст ошибку «You cannot have a receivable/payable account that is not reconcilable».
2. Для Income, Expenses и Equity сверка по умолчанию выключена. Для Bank and Cash, Credit Card и Off-Balance Sheet переключатель сверки в списке скрыт: банк сверяется через выписки, а не сопоставлением строк самого банковского счёта.
3. **Перенос остатка на новый год** (Bring Accounts Balance Forward). Счета баланса (активы, обязательства, капитал) переносят остаток на следующий год. Доходы и расходы (вся группа Profit & Loss) и **Current Year Earnings** в отчётах начинают каждый финансовый год с нуля: результат года уходит в нераспределённую прибыль.
4. **Off-Balance Sheet**: проводки, которые не попадают ни в баланс, ни в отчёт о прибылях и убытках (например, учёт полученных гарантий). У такого счёта поле Default Taxes скрыто.

> Ловушка экзамена: **Bank and Cash — это тип счёта, а Bank и Cash — это типы журнала**. Банковский журнал использует счёт типа Bank and Cash как свой основной счёт (поле Bank Account на журнале).

## 6. Журналы

Меню: *Accounting ‣ Configuration ‣ Journals*. Стандартные журналы (продажи, закупки, банк, прочие и т. д.) создаются автоматически. Дополнительные журналы заводят, например, для:

- учёта выручки через несколько журналов продаж (разные направления бизнеса или точки продаж);
- нескольких банковских счетов, по журналу на каждый;
- займов, налоговых деклараций, зарплаты и других операций через прочие журналы (Miscellaneous).

### 6.1. Шесть типов журналов (поле Type)

| Type | Префикс по умолчанию | Для чего |
| --- | --- | --- |
| Sales | INV | Инвойсы клиентам и кредит-ноты |
| Purchase | BILL | Счета поставщиков и возвраты |
| Bank | BNK | Банковские выписки и платежи |
| Cash | CSH | Касса |
| Credit Card | CCD | Корпоративная кредитная карта |
| Miscellaneous | MISC | Прочие операции: корректировки, начальные остатки, зарплата, закрытие |

Префиксы взяты из исходников 19.0: когда создаёшь новый журнал того же типа, Odoo предлагает свободный код вида INV1, BILL1 и т. д. Его можно заменить на свой.

### 6.2. Форма журнала (в 19 форма переработана)

Шапка: **Journal Name**, **Type**, **Sequence Prefix** (короткий код, до 5 символов), **Active**, **Company**. Префикс используется в номере проводок, например INV/2026/00001.

**Вкладка Journal Entries** (название поля счёта зависит от типа):

- **Default Income Account** (Sales), **Default Expense Account** (Purchase), **Bank Account** (Bank), **Cash Account** (Cash), **Journal Account** (Credit Card), **Default Account** (Miscellaneous: используется для автоматической балансировки проводок).
- **Suspense Account** (Bank, Cash, Credit Card): сюда временно проводятся строки выписки, пока они не сверены.
- **Profit Account / Loss Account**: куда относить разницу, если остаток кассы не совпадает с расчётным.
- **Dedicated Credit Note Sequence**: отдельная нумерация кредит-нот (не общая с инвойсами). **Dedicated Payment Sequence**: отдельная нумерация платежей в банковском журнале.
- **Currency**: валюта журнала (например, отдельный банк в EUR). **Bank Account Number**, **Bank**, **Transaction Feeds** (как приходят выписки: синхронизация, импорт, вручную).

**Вкладки Incoming Payments / Outgoing Payments** (Bank, Cash, Credit Card): способы оплаты (Manual, чеки, SEPA и т. д.) и для каждого счёт **Outstanding Receipts accounts** / **Outstanding Payments accounts**. Если счёт не указан, отображается подсказка «No payment journal entries»: платёж регистрируется **без проводки**, а проводка появляется только при сверке с банком. По документации так и работает по умолчанию: чтобы платежи создавали проводки, нужно указать outstanding-счета на способах оплаты журнала.

**Вкладка Advanced Settings**:

- **Secure Posted Entries with Hash**: проведённые проводки хешируются, менять их нельзя (неизменяемость для аудита);
- **Self Billing**: журнал для self-billing инвойсов, с отдельной нумерацией по каждому партнёру;
- **Email Alias**: документы, присланные на этот адрес (PDF, XML), создаются как черновики в этом журнале;
- **Payment Communications**: Communication Type (Based on Customer / Based on Invoice) и Communication Standard: Full Reference (INV/2024/00001), European (RF…), Numbers only (новый формат в 19).

> Связь журналов с прошлыми модулями: инвойс из заказа продаж (модуль 3) попадает в журнал Sales, счёт по заказу закупки (модуль 4) попадает в Purchase, проводки оценки склада при Periodic (урок 5.10) попадают в журнал Inventory Valuation / прочие операции.

## 7. Сценарий: «ОфисКомфорт» запускает новое направление

Компания «ОфисКомфорт» продаёт офисную мебель и запускает платный **монтаж**. Финансовый директор хочет: (а) видеть выручку от монтажа отдельно, (б) отдельную нумерацию монтажных инвойсов и их кредит-нот, (в) завести второй банк в евро, (г) убрать старый счёт «Прочая выручка», который больше не нужен.

**Шаг 1. Проверить локализацию.** *Accounting ‣ Configuration ‣ Settings ‣ Fiscal Localization*: пакет нужной страны уже стоит. Проводки есть, поэтому пакет больше не трогаем.

**Шаг 2. Счёт дохода.** *Chart of Accounts ‣ New*: Code 400100, Account Name «Выручка: монтаж». Odoo подставит тип ближайшего счёта (например, 400000 Income), проверяем: **Type = Income**. Default Taxes = НДС 20% (подставится только на инвойсах). Allow Reconciliation выключен: это доходный счёт.

**Шаг 3. Журнал продаж «Монтаж».** *Configuration ‣ Journals ‣ New*: Journal Name «Монтаж», Type = Sales, Sequence Prefix = MNT, Default Income Account = 400100, включить **Dedicated Credit Note Sequence**.

**Шаг 4. Инвойс.** Бухгалтер создаёт инвойс в журнале «Монтаж» на 500 + НДС 20%. Номер MNT/2026/00001, проводка:

| Счёт | Тип | Дебет | Кредит |
| --- | --- | --- | --- |
| Дебиторка клиентов | Receivable | 600 |  |
| 400100 Выручка: монтаж | Income |  | 500 |
| НДС к уплате | Current Liabilities |  | 100 |

Кредит-нота на этот инвойс получит свою нумерацию, отдельную от MNT/2026/…

**Шаг 5. Банк в EUR.** Новый журнал Type = Bank, Sequence Prefix например BNK2, **Currency = EUR**, Bank Account Number. Odoo предложит создать для него банковский счёт типа **Bank and Cash** (поле Bank Account). Чтобы регистрация оплат сразу давала проводку, на вкладке Incoming Payments у способа Manual указываем Outstanding Receipts account.

**Шаг 6. Старый счёт.** «Прочая выручка» 400900 уже использовался в проводках, поэтому Delete недоступен. Выключаем **Active**: счёт архивирован, история проводок и отчёты прошлых периодов сохраняются.

**Шаг 7. Новый год.** 1 января остаток 400100 в отчётах начнётся с нуля (Income), а остатки дебиторки и банка перенесутся (Balance Sheet).

## 8. Что изменилось в Odoo 19

- На счетах появилось **описание** (Description): когда использовать счёт.
- **Default Taxes** счёта применяются только на инвойсах и счетах поставщиков, не в прочих проводках.
- При выборе счёта на строке **инвойса сначала предлагаются доходные счета**, а на строке **счёта поставщика сначала расходные счета и основные средства**. Фильтр можно снять.
- На дашборде появился **мастер создания журнала**, включая синхронизацию банка и кредитной карты. **Формы журнала и моделей сверки переработаны.**
- У прочих журналов на дашборде есть ссылка на **черновики, ожидающие ручной проводки**, включая документы, импортированные через email alias.
- В Payment Communications появился формат **Numbers only**.
- Fiscal categories перенесены на счета (это локальная деталь, для Бельгии). Счёт аванса (Down payment Account) перенесён с категории товара в настройки Accounting.
- В форме счёта нет флажка Deprecated: вместо него переключатель Active (архив).

## 9. Вопросы для самопроверки

1. Для какого типа счёта Odoo 19 не позволит выключить Allow Reconciliation?
   - A) Current Assets
   - B) Receivable
   - C) Bank and Cash
   - D) Income
2. Начинается новый финансовый год. Остатки каких счетов в отчётах НЕ переносятся и начинают год с нуля? (несколько ответов)
   - A) Income
   - B) Payable
   - C) Expenses
   - D) Current Year Earnings
   - E) Fixed Assets
3. Компания уже провела первые инвойсы и поняла, что выбрала не тот пакет фискальной локализации. Что верно?
   - A) Сменить Package в Settings: Odoo пересчитает проводки по новому плану счетов
   - B) Сменить пакет после первой проведённой проводки нельзя: план счетов придётся дорабатывать вручную или заводить компанию заново
   - C) Удалить и заново установить модуль локализации из Apps
   - D) Сменить страну на форме компании, и пакет поменяется сам
4. Счёт 600200 годами использовался в проводках, но больше не нужен. Как правильно убрать его из выбора?
   - A) Удалить счёт (Delete)
   - B) Выключить на счёте переключатель Active (архивировать)
   - C) Сменить тип на Off-Balance Sheet
   - D) Снять Allow Reconciliation
5. Отдел продаж хочет отдельную нумерацию инвойсов за монтаж (MNT/2026/…) и отдельную нумерацию кредит-нот к ним. Что настроить?
   - A) Новый журнал типа Sales с Sequence Prefix MNT и включённым Dedicated Credit Note Sequence
   - B) Новый доходный счёт с кодом MNT
   - C) Новый журнал типа Miscellaneous с префиксом MNT
   - D) Достаточно поменять Communication Standard на Numbers only
6. Сценарий (ответ текстом). Компания открыла второй расчётный счёт в евро и хочет: отдельный журнал для выписок по нему; чтобы зарегистрированные оплаты клиентов сразу создавали проводки; чтобы несверенные строки выписки временно лежали на отдельном счёте. Опиши для Odoo 19: какой журнал и с какими полями создать (тип, префикс, валюта, счета на вкладке Journal Entries), что указать на вкладке Incoming Payments, какой тип будет у банковского счёта в плане счетов и нужен ли на нём Allow Reconciliation.

## Документация

- [Chart of accounts](https://www.odoo.com/documentation/19.0/applications/finance/accounting/get_started/chart_of_accounts.html) · [Accounting and Invoicing: Get started](https://www.odoo.com/documentation/19.0/applications/finance/accounting/get_started.html) · [Accounting cheat sheet](https://www.odoo.com/documentation/19.0/applications/finance/accounting/get_started/cheat_sheet.html)
- [Odoo 19 release notes](https://www.odoo.com/odoo-19-release-notes) (Accounting: Account selection, Menu and form organization and layout, Miscellaneous journals dashboard link)
- Исходники 19.0: [account/models/account\_account.py](https://github.com/odoo/odoo/blob/19.0/addons/account/models/account_account.py) (account\_type, \_check\_reconcile, include\_initial\_balance) · [account/models/account\_journal.py](https://github.com/odoo/odoo/blob/19.0/addons/account/models/account_journal.py) (type, префиксы по умолчанию, refund\_sequence) · [account/views/account\_journal\_views.xml](https://github.com/odoo/odoo/blob/19.0/addons/account/views/account_journal_views.xml) (вкладки формы журнала)

Следующий урок: [Налоги углублённо: расчёт, группы, налог по оплате (cash basis), B2B/B2C](/directions/odoo-functional/lessons/accounting-taxes-advanced-cash-basis/).
