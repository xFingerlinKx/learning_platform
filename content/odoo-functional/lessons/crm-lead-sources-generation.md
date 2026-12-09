---
title: 'Источники лидов: email-алиасы, формы сайта, конвертация, lead mining, обогащение'
slug: crm-lead-sources-generation
direction: odoo-functional
module: crm
order: 20
level: intermediate
kind: lesson
est_minutes: 14
summary: 'Источники лидов: email-алиасы, формы сайта, конвертация, lead mining, обогащение. Модуль «CRM», подготовка к Odoo 19 Functional Certification.'
outcomes:
- Откуда берутся лиды
- Email-алиасы команд продаж
- Ручное создание и кнопка Generate Leads
- Форма «Contact Us» на сайте
prerequisites: []
tags:
- crm
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Create leads from email or manually (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/crm/acquire_leads/email_manual.html
- title: Create opportunities from web contact forms (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/crm/acquire_leads/opportunities_form.html
- title: Convert leads into opportunities (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/crm/acquire_leads/convert.html
- title: Lead mining (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/crm/acquire_leads/lead_mining.html
- title: Lead enrichment (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/sales/crm/optimize/lead_enrichment.html
status: published
updated: 2026-12-09
lang: ru
---

## 1. Откуда берутся лиды

В уроке 2.1 мы разобрали, что такое лид и opportunity и как устроена воронка. Сегодня — **каналы**, через которые записи попадают в CRM, и инструменты, которые делают их полезнее:

- **Email-алиас** команды продаж — письмо клиента само становится записью в CRM;
- **ручное создание** — менеджер заводит лид или opportunity сам (звонок, выставка, визитка);
- **форма «Contact Us» на сайте** — посетитель оставляет заявку;
- **Lead Mining** — Odoo генерирует лиды из своей базы компаний по фильтрам (платно, IAP);
- **Lead Enrichment** — дополняет существующие лиды данными о компании по домену email (платно, IAP).

Плюс ключевой шаг квалификации — **Convert to Opportunity** со слиянием дублей.

> Главная мысль урока: каждый канал создаёт запись одной модели `crm.lead`. **Лид** или сразу **opportunity** — решает настройка **Leads** (глобально и на команде), а не сам канал.

## 2. Email-алиасы команд продаж

### Настройка

*CRM ‣ Configuration ‣ Sales Teams* → открыть команду → поле **Email Alias** (например, `info@` или `office@` + домен базы). Рядом — **Accept Emails From**:

- **Everyone** — принимать письма от любого отправителя;
- **Authenticated Partners** — только от отправителей, которые уже есть в базе как контакты;
- **Followers only** — только от подписчиков (followers);
- **Authenticated Employees** — только от сотрудников/внутренних пользователей.

Чтобы алиасы работали, в базе должен быть настроен домен алиасов (на Odoo Online он есть по умолчанию).

### Что создаётся из письма

- Если **Leads включены** (и у команды не снят флажок Leads) → создаётся **лид** в *CRM ‣ Leads*.
- Если **Leads выключены** → сразу **opportunity** в pipeline команды.
- **Тема письма** → название записи (title); **тело письма** → в chatter; **Email** заполняется адресом отправителя.

::: warning
Типичная ловушка экзамена: «пришёл спам на алиас — как ограничить?» → поменять **Accept Emails From** (например, Authenticated Partners), а не удалять алиас.
:::

## 3. Ручное создание и кнопка Generate Leads

### Лид

*CRM ‣ Leads* → *New*: заголовок, **Contact Name**, **Company Name**, Email, Phone, Salesperson, Sales Team, Tags. **Company Name** потом используется при конвертации — чтобы найти существующего клиента или создать нового.

### Opportunity

*CRM ‣ Sales ‣ My Pipeline* → *New* (быстрая карточка в канбане):

- **Organization/Contact**;
- **Opportunity** — название, **обязательное** поле;
- Email, Phone;
- **Expected Revenue**;
- приоритет звёздами.

Затем *Add*; для полной формы — *Edit*.

### Generate Leads

Если включён **Lead Mining** (раздел 6), рядом с New появляется кнопка **Generate Leads** — в My Pipeline и в списке Leads.

## 4. Форма «Contact Us» на сайте

Нужно приложение **Website**. По умолчанию страница Contact Us содержит готовую форму, которая **просто отправляет email**.

*Website ‣ Contact Us* → *Edit* → клик по блоку формы → в правой панели (раздел Form):

- **Action**: по умолчанию *Send an Email* → меняем на **Create an Opportunity**;
- **Sales Team** — появляется **только** при Action = Create an Opportunity;
- **Salesperson** — опционально; если пусто, назначение идёт по правилам команды;
- **Marked Fields** — по умолчанию *Required* (рекомендуется); **Mark Text** — символ, обычно `*`;
- **Labels Width** — ширина подписей;
- **On Success**: *Nothing* (остаёмся на странице + сообщение об успехе), *Redirect* (переход по **URL**), *Show Message* (форма заменяется сообщением);
- **Visibility** — условия видимости.

Каждое поле формы тоже настраивается: Type, Input Type (Text/Email/Telephone/Url), Label, Position, Description, Placeholder, Default Value, Required, Visibility.

::: warning
**Самая частая ловушка:** если в CRM включены **Leads**, то Action «Create an Opportunity» создаёт **лид**, а не opportunity. Искать заявки тогда в *CRM ‣ Leads*, а не в My Pipeline.
:::

Куда попадают данные стандартной формы: **Subject** → название (Title), **Your Question** → вкладка **Internal Notes**. Если поля формы кастомизированы — набор заполненных полей на записи будет другим.

## 5. Конвертация лида в opportunity — подробно

На форме лида кнопка **Convert to Opportunity** открывает окно:

1. **Conversion Action**:
   - *Convert to opportunity* — лид просто становится opportunity;
   - *Merge with existing opportunities* — объединить с найденными дублями (список похожих записей показывается в окне).
2. **Salesperson** и **Sales Team** — кто ведёт сделку дальше.
3. **Customer**:
   - *Create a new customer* — из Contact Name / Company Name создаётся контакт;
   - *Link to an existing customer* — выбрать существующего.
4. *Create Opportunity*.

### Перед конвертацией — Similar Leads

На лиде есть smart button **Similar Leads**: показывает записи с совпадающим контактом/email/компанией. Хорошая практика — открыть его **до** конвертации и решить, не нужен ли merge.

### Правила слияния

- Приоритет у **самой ранней по дате создания** записи — её данные сохраняются в первую очередь;
- результат слияния — **всегда opportunity** (даже если сливаются лиды).

::: note
Лид с вероятностью **100 %** конвертировать нельзя — Odoo выдаст ошибку. Сначала понизь вероятность или работай с ним как с выигранной сделкой.
:::

## 6. Lead Mining (генерация лидов, IAP)

### Включение

*CRM ‣ Configuration ‣ Settings* → **Lead Mining** → *Save*.

### Где запускать

Кнопка **Generate Leads**:

- *CRM ‣ Sales ‣ My Pipeline*;
- *CRM ‣ Leads*;
- *CRM ‣ Configuration ‣ Lead Mining Requests* (история запросов).

### Окно запроса

- что искать: **Companies** (только данные компаний) или **Companies and their Contacts** (плюс контакты сотрудников);
- фильтры: **Countries**, **States**, **Industries**, **Filter on Size** (диапазон по числу сотрудников);
- для контактов — **Role** / **Seniority**;
- **Sales Team**, **Salesperson**, **Default Tags** — куда и с какими тегами положить результат.

Если **Leads выключены** — генерация создаёт **opportunities**. Подробности о найденной компании (число сотрудников, технологии, часовой пояс, контакты) — в chatter записи.

### Цена

- **1 кредит за каждый лид**;
- при *Companies and their Contacts* — **+1 кредит за каждый контакт**;
- кредиты Lead Generation **не взаимозаменяемы** с другими IAP-сервисами;
- покупка: *CRM ‣ Configuration ‣ Settings* → под Lead Mining → **Manage Service & Buy Credits** → *Buy Credit*. Enterprise-подписка даёт бесплатные кредиты для теста.

::: note
Пример: 10 компаний × «Companies and their Contacts», по 2 контакта у каждой = 10 + 20 = **30 кредитов**.
:::

Не забывай про **GDPR**: получая контактные данные людей из ЕС, соблюдай актуальные правила.

## 7. Lead Enrichment (обогащение, IAP)

Дополняет **существующие** лиды данными о компании: полное название и логотип, размер, выручка, соцсети, используемые технологии и т.д.

### Условия и настройка

- Требуется включённая настройка **Leads**.
- *CRM ‣ Configuration ‣ Settings* → раздел Lead Generation → **Lead Enrichment** → выбрать:
  - *Enrich leads on demand only* — вручную;
  - *Enrich all leads automatically* — автоматически.
- Обогащение идёт по **домену email** на лиде (поэтому `ivan@gmail.com` даст мало толку, а `ivan@stroyteh.by` — много).

### Автоматически

Плановое действие **CRM: enrich leads IAP** раз в **60 минут** обогащает все необогащённые лиды. Интервал меняется в Developer mode: *Settings ‣ Technical ‣ Automation ‣ Scheduled Actions*; минимум для Execute Every — **5 минут**.

### Вручную

- кнопка **Enrich** на форме лида;
- массово: *CRM ‣ Leads* → список → отметить → *Actions ‣ Enrich* (так же из списка My Pipeline / Pipeline).

### Цена

- **1 кредит за обогащение** (вручную и автоматически — одинаково);
- нет кредитов → подтягиваются **только сайт и логотип**;
- кредиты покупаются через **Manage Service & Buy Credits под Lead Enrichment** — ссылка под Lead Mining ведёт к другим кредитам. Все свои IAP-сервисы видны в *Settings* → раздел Contacts → *Odoo IAP ‣ View My Services*.

## 8. Сценарий от начала до конца

Продолжаем «ЛакКраска» (Минск), команда **«B2B Office»** из урока 2.1, Leads включены.

1. Алиас `office@lakkraska.example`, Accept Emails From = **Authenticated Partners** было слишком строго — новые клиенты не доходили. Ставим **Everyone**, а спам режем фильтром почты.
2. *Website ‣ Contact Us ‣ Edit* → форма: Action = **Create an Opportunity**, Sales Team = B2B Office, Salesperson пусто, On Success = Show Message.
3. ООО «СтройТех» оставляет заявку «20 столов для open space». Поскольку Leads включены — появляется **лид** в *CRM ‣ Leads*; Subject в названии, вопрос — во Internal Notes.
4. Включаем **Lead Enrichment → Enrich leads on demand only**. На лиде email `zakaz@stroyteh.by` → кнопка **Enrich** (1 кредит) → логотип, размер, сайт компании в chatter.
5. Анна открывает **Similar Leads** — там письмо от того же клиента, пришедшее неделю назад на алиас. **Convert to Opportunity** → *Merge with existing opportunities* → данные более **ранней** записи в приоритете, результат — opportunity, Link to an existing customer «СтройТех».
6. Для холодных продаж Борис включает **Lead Mining** → Generate Leads: Countries = Belarus, Industries = IT, Size 50–500, *Companies* (без контактов, экономим кредиты), Sales Team = B2B Office, Default Tags = «cold-2026». 25 лидов = 25 кредитов.

## 9. Что важно в Odoo 19 по этой теме

Честно: **механика источников лидов в 19 практически не изменилась** по сравнению с предыдущими версиями. Для экзамена держи в голове:

- алиасы, ручное создание, формы сайта и конвертация работают по тем же правилам; новое в CRM 19 (rotting, AI insights) мы разобрали в 2.1 и разберём в 2.3–2.4;
- форма сайта по-прежнему называет действие **Create an Opportunity**, но при включённых Leads создаёт **лид**;
- Lead Mining и Lead Enrichment — по-прежнему **IAP за кредиты**, кредиты сервисов **не взаимозаменяемы**;
- Enrichment работает **только с включёнными Leads** и опирается на **домен email**;
- Lead Mining без включённых Leads создаёт **opportunities**.

## 10. Вопросы в стиле сертификации

1. На алиас команды продаж приходит много писем от неизвестных отправителей. Нужно принимать письма только от тех, кто уже есть в базе как контакт. Что выбрать в *Accept Emails From*? A) Everyone B) Authenticated Partners C) Followers only D) Authenticated Employees
2. В CRM включены Leads. На форме Contact Us выбрано Action = *Create an Opportunity*, Sales Team = «B2B». Посетитель отправил форму. Что появится и где? A) Opportunity в My Pipeline команды B2B B) Лид в CRM ‣ Leads C) Только email на адрес компании D) Ошибка — Action несовместим с Leads
3. Менеджер нажимает Convert to Opportunity на лиде с Probability = 100 %. Что произойдёт? A) Создастся opportunity сразу в Won-этапе B) Odoo выдаст ошибку C) Лид станет opportunity на этапе New D) Лид архивируется
4. Лид создан 01.11, opportunity того же клиента — 04.11. При конвертации лида выбрали Merge with existing opportunities. Что верно? A) Приоритет у более новой записи (04.11), результат — лид B) Приоритет у более ранней записи (01.11), результат — opportunity C) Записи остаются отдельными, но связываются D) Приоритет у записи с большей Expected Revenue
5. Через Generate Leads выбрали *Companies and their Contacts*; найдено 10 компаний, у каждой по 3 контакта. Сколько кредитов спишется и можно ли использовать для этого кредиты Lead Enrichment? A) 10, да B) 30, да C) 40, нет D) 13, нет
6. Сценарий: Leads в базе выключены. Руководитель хочет, чтобы все новые лиды обогащались данными о компании без участия менеджеров. Что настроить, на чём основано обогащение, как часто оно работает и что будет, если кредиты закончатся?

## Документация

- [Create leads from email or manually (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/crm/acquire_leads/email_manual.html)
- [Create opportunities from web contact forms (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/crm/acquire_leads/opportunities_form.html)
- [Convert leads into opportunities (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/crm/acquire_leads/convert.html)
- [Lead mining (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/crm/acquire_leads/lead_mining.html)
- [Lead enrichment (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/sales/crm/optimize/lead_enrichment.html)
