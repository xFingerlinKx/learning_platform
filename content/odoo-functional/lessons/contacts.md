---
title: Контакты
slug: contacts
direction: odoo-functional
module: basics
order: 50
level: basic
kind: lesson
est_minutes: 14
summary: 'Контакты: компании и лица, адреса, теги, слияние дублей, доступ к порталу. Модуль «Основы и общие настройки», подготовка к Odoo 19 Functional Certification.'
outcomes:
- 'Форма контакта: Person или Company'
- 'Вкладка Contacts: лица и адреса'
- Вкладка Sales & Purchase
- Другие вкладки, smart buttons и архив
prerequisites: []
tags:
- basics
- configuration
- odoo-19
- certification
applies_to:
- odoo-19
sources:
- title: Contacts (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/essentials/contacts.html
- title: Merge contacts (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/essentials/contacts/merge.html
- title: User portals (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/general/users/user_portals.html
- title: Granting portal access (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/general/users/user_portals/portal_access.html
- title: Updating portal info (Odoo 19)
  url: https://www.odoo.com/documentation/19.0/applications/general/users/user_portals/updating_portal_info.html
- title: Odoo 19 release notes
  url: https://www.odoo.com/odoo-19-release-notes
status: published
updated: 2026-12-09
lang: ru
---

## 1. Зачем отдельный урок про контакты

Контакт — это одна запись, которой пользуются **все** приложения: CRM, продажи, закупки, склад, учёт, портал, сайт. Клиент, поставщик, сотрудник поставщика, адрес доставки и даже портальный пользователь опираются на одну и ту же карточку. Поэтому ошибка в контакте (не тот язык, не тот прайс-лист, дубль) потом всплывает в каждом документе.

```javascript
Contacts app  →  модель res.partner
Person / Company  →  флажок is_company
Компания у лица   →  parent_id
Адреса Invoice / Delivery / Other  →  дочерние партнёры с полем type
```

*Для разработчика* это знакомо, но на экзамене спросят не про поля модели, а про интерфейс и последствия: где задаётся, что поменяется в документах, кого затронет.

## 2. Форма контакта: Person или Company

*Contacts ‣ New*. Сначала выбираешь тип: **Person** (лицо) или **Company** (компания). Поле имени **обязательное**: именно так контакт будет называться во всей базе.

- Если выбран **Person**, появляется поле **Company**: так лицо привязывается к контакту-компании.
- Email (иконка конверта) пишется с доменом, телефон с кодом страны, ниже адрес.
- **Job Position** — должность, есть только у Person.
- **Tax ID** — налоговый идентификационный номер для учёта.
- **Partner Level** — уровень партнёра из выпадающего списка.
- **Website** — полный адрес, начиная с `http` или `https`.
- **Language** — язык контакта. **Все письма и документы**, которые уходят этому контакту, переводятся на этот язык.
- **Tags** — заранее настроенные теги: начни печатать или выбери в списке. Нового тега нет — напечатай его и нажми *Create* прямо в выпадающем списке.

> Правило для экзамена: язык документа клиенту берётся из поля Language на его контакте, а не из языка пользователя, который отправляет документ.

## 3. Вкладка Contacts: лица и адреса

На вкладке **Contacts** хранятся связанные лица и адреса. Несколько адресов можно добавить и компании, и лицу. Кнопка *Add Contact* открывает окно *Create Contact*, где выбирается тип:

| Тип | Для чего |
| --- | --- |
| Contact | Ещё одно лицо этой компании (появляется поле Job Position) |
| Invoice | Отдельный адрес для счетов |
| Delivery | Отдельный адрес доставки |
| Other | Любой другой адрес |

Дальше заполняются имя, адрес, email, телефон, при желании *Notes*. Кнопка *Save & Close* сохраняет и закрывает окно, *Save & New* сохраняет и сразу открывает следующий.

## 4. Вкладка Sales & Purchase

Вкладка видна, только если установлено **Sales**, **Purchase** или **Point of Sale**. Это «настройки по умолчанию» для документов с этим контактом:

- **Sales:** *Salesperson* (ответственный продавец), *Payment Terms*, *Pricelist*, *Delivery Method*.
- **Point Of Sale:** *Barcode* для идентификации клиента на кассе.
- **Purchase:** как группировать RFQ этого поставщика:
  - *On Order* — потребности группируются, кроме MTO;
  - *Daily* — если ожидаемое поступление в тот же день;
  - *Weekly* — если в ту же неделю или день недели;
  - *Always* — группируются всегда.
- Там же: *Buyer* по умолчанию, *Payment Terms* поставщика, *Payment Method*, *Receipt Reminder*, *Supplier Currency* (валюта закупок у этого контакта).
- **Fiscal information:** *Fiscal Position* контакта (подробно — в модуле учёта).
- **Misc:** *Citizen Identification* (для лица) или *Company ID* (для компании), *Reference*. Поле **Company** делает контакт доступным **только одной компании** в мультикомпанийной базе (связь с уроком 1.3: пусто = общий контакт). Ещё *Website*, *Website Tags* (фильтр на странице `/customers`), *Industry*, *SLA Policies* (Helpdesk).
- **Inventory:** *Customer Location* (куда отправляем товар), *Vendor Location* (откуда получаем), *Subcontractor Location* (для субподряда).

## 5. Другие вкладки, smart buttons и архив

- **Accounting** (если установлен Accounting): банковские счета, счета учёта по умолчанию, блок *Invoice Follow-Ups*: статус просрочки и напоминания *Automatic* или *Manual*, дата *Next Reminder*.
- **Partner Assignment** — только с модулем Resellers. **Internal Notes** — внутренние заметки. **UBO** — только с приложением Equity.
- **Smart buttons** вверху формы показывают связанные записи из других приложений: Opportunities, Meetings, Sales, POS Orders, Subscriptions, Tasks, а через *More* — Purchases, On-time Rate, Invoiced, Vendor Bills, Partner Ledger и т. д. Кнопка появляется **автоматически**, если соответствующее приложение установлено.
- **Архив:** Action (шестерёнка) ‣ *Archive* → подтвердить. Контакт пропадает из списка, но находится фильтром *Archived*. Вернуть — Action ‣ *Unarchive*.

## 6. Слияние дублей (Merge) и Deduplicate

::: warning
**Слияние необратимо.** Объединяй контакты, только если уверен, что это один и тот же клиент.
:::

1. Contacts → вид **список** → отметь два или больше дубля флажками слева.
2. Actions (шестерёнка) ‣ *Merge*. Откроется окно *Merge*.
3. Проверь список; лишний контакт убирается иконкой delete справа.
4. **Destination Contact** — запись, в которую всё сольётся. **По умолчанию это контакт, созданный первым**.
5. *Merge Contacts*.

После слияния появляется окно с кнопкой **Deduplicate the other Contacts**. Она ищет другие дубли по выбранным полям: *Email*, *Name*, *Is Company*, *VAT*, *Parent Company*.

> Если выбрано несколько полей, дублями считаются только записи, у которых совпадают **все** выбранные поля (логическое И).

Из поиска можно исключить контакты, у которых есть связанный пользователь (*A user associated to the contact*) или проводки (*Journal Items associated to the contact*). Затем: *Merge with Manual Check* (каждую группу подтверждаешь сам), *Merge Automatically* или *Merge Automatically all process*.

## 7. Доступ к порталу

Портал — модуль, доступный по умолчанию. Через него клиенты и поставщики смотрят и оплачивают заказы и счета (включая частичные оплаты и предоплаты), управляют способами оплаты, подписками, своими адресами. **Документы на портале только для просмотра**: редактировать их портальный пользователь не может.

- **Выдать доступ:** Contacts → контакт → Actions ‣ *Grant portal access*. Окно *Portal Access Management*: *Contact*, *Email* (этим адресом он будет входить), *Latest Authentication* (последний вход, пусто, если ни разу). Кнопка *Grant Access* → на email уходит письмо.
- **Доступ компании:** если выдать доступ контакту-компании, его получают **все связанные контакты** этой компании; лишних можно убрать по одному. Из карточки компании Action ‣ *Grant portal access* покажет список её контактов, и *Grant Access* нажимается для каждого.
- **Отозвать:** то же окно → *Revoke Access* (например, сотрудник клиента уволился).
- **Сам портальный пользователь** может менять имя, email, телефон, адрес и способ получения счетов (*Edit information*), способы оплаты, пароль, 2FA, passkeys, выйти со всех устройств и удалить аккаунт. **Страну** после появления документов сам не поменяет — нужен администратор.
- **Администратор:** *Settings ‣ Users ‣ Manage Users* → убрать фильтр *Internal Users* и добавить *Portal Users*. Там можно поменять email и пароль, отправить *Invite to use 2FA*. Пароль портала и аккаунта на [odoo.com](http://odoo.com) — разные, даже при одном email.

## 8. Что изменилось в Odoo 19

- Форма и модель контакта переработаны (*Contact form revamp*).
- Поле **Mobile удалено** из модели контактов, его значение записано в чаттер.
- На контактах доступны **Properties**.
- В списке контактов видно, сколько записей связано с контактом (*Contact statistics*).
- **Блокирующие сообщения** для продуктов и контактов убраны: остались только предупреждения (warnings), и они показываются вверху экрана, а не всплывающим окном.
- Автозаполнение компаний перешло на данные **Dun & Bradstreet** (функции и цена те же).
- Портальные пользователи управляют своими адресами из портала.
- Приложение Membership заменено модулем Partnership (уровни партнёров и прайс-листы для них) — отсюда поле *Partner Level*.

## 9. Сценарий от начала до конца

«Мебель BY» начинает работать с оптовым клиентом «Дом-Декор».

1. **Компания:** Contacts ‣ New → *Company* «Дом-Декор», Tax ID, сайт с `https://`, *Language* = русский (все котировки и счета уйдут на русском), тег «Опт» создаём прямо в поле Tags.
2. **Люди:** на вкладке Contacts → Add Contact → тип *Contact*: директор Анна (Job Position «Директор») и бухгалтер Павел. *Save & New* между ними.
3. **Адреса:** тип *Invoice* — бухгалтерия на ул. Немига; тип *Delivery* — склад в Колодищах. Теперь в заказе можно выбрать разные адреса для счёта и доставки.
4. **Условия продаж:** Sales & Purchase → Salesperson = Ольга (из урока 1.4), Payment Terms = 30 дней, Pricelist = «Оптовый».
5. **Мультикомпания:** поле Company в Misc оставляем пустым, чтобы клиент был общим для обеих компаний группы.
6. **Дубль:** после импорта нашлась запись «Дом Декор ООО». В списке отмечаем обе → Actions ‣ Merge → Destination Contact оставляем старую запись (созданную первой) → Merge Contacts. Затем Deduplicate the other Contacts по *VAT* с исключением контактов, у которых есть Journal Items, и *Merge with Manual Check*.
7. **Портал:** на компании Action ‣ Grant portal access → доступ получают все её контакты; оставляем Анну и Павла. Они видят свои заказы и счета, могут оплатить онлайн, но не редактировать документы.
8. **Через полгода** Павел уходит: на его контакте Grant portal access → *Revoke Access*, затем Action ‣ Archive.

## 10. Вопросы в стиле сертификации

1. Клиент просит, чтобы счета приходили в его бухгалтерию по одному адресу, а товар доставлялся на склад по другому. Что правильно сделать в Odoo? A) Создать два отдельных контакта-компании B) На вкладке Contacts его карточки добавить адреса типа Invoice и Delivery C) Указать второй адрес в Internal Notes D) Заполнить поле Reference
2. У клиента в поле *Language* стоит немецкий, а продавец работает в английском интерфейсе. На каком языке клиент получит котировку по email? A) На английском B) На языке компании C) На немецком D) На языке, выбранном в Settings
3. Ты объединяешь три дубля через Actions ‣ Merge. Какой контакт по умолчанию указан в *Destination Contact* и можно ли потом отменить слияние? A) Последний изменённый; можно B) Созданный первым; нельзя C) С наибольшим числом документов; нельзя D) Выбранный первым в списке; можно в течение 24 часов
4. В окне Deduplicate Contacts выбраны поля *Email* и *VAT*. Какие записи будут предложены как дубли? A) Совпадает email или VAT B) Совпадают и email, и VAT C) Совпадает только VAT D) Все компании без VAT
5. Сценарий: ты выдаёшь портальный доступ контакту-компании «Дом-Декор», у которой 5 связанных лиц. Кто получит доступ? Что смогут и чего не смогут делать портальные пользователи с заказами и счетами? Как закрыть доступ сотруднику клиента, который уволился?
6. Что из перечисленного верно для контактов в Odoo 19? A) Поля Phone и Mobile по-прежнему отдельные B) Поле Mobile удалено, его значение записано в чаттер C) Блокирующее сообщение на контакте по-прежнему запрещает подтвердить заказ D) Портальные пользователи не могут менять свои адреса

## Документация

- [Contacts (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/essentials/contacts.html)
- [Merge contacts (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/essentials/contacts/merge.html)
- [User portals (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/general/users/user_portals.html)
- [Granting portal access (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/general/users/user_portals/portal_access.html)
- [Updating portal info (Odoo 19)](https://www.odoo.com/documentation/19.0/applications/general/users/user_portals/updating_portal_info.html)
- [Odoo 19 release notes](https://www.odoo.com/odoo-19-release-notes)
