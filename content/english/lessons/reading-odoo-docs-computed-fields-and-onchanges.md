---
title: 'Техническое чтение: Odoo docs «Computed Fields and Onchanges»'
slug: reading-odoo-docs-computed-fields-and-onchanges
direction: english
module: week-5
order: 40
level: intermediate
kind: lesson
est_minutes: 30
summary: 'Техническое чтение: Odoo docs «Computed Fields and Onchanges». Оригинальный отрывок документации, словарь, вопросы и упражнения с ключами.'
outcomes:
- Сложные места — разбор на русском
- Глоссарий (14 выражений)
- Грамматика документации
prerequisites: []
tags:
- english
- reading
- b1-b2
applies_to: []
sources: []
lang: ru
status: published
updated: 2026-12-09
---

До этого читалась документация Python, здесь — **официальная документация Odoo**: туториал Server Framework 101 (Odoo 18), глава 8 «*Computed Fields And Onchanges*». Тема знакома каждому Odoo-разработчику, поэтому весь фокус — на английском: как документация формулирует правила, условия и предупреждения. В тексте видно, как носители пишут условия: *when, whenever, unless, if* — и везде после них Present, а не will. Время: 25–30 минут.

::: note
**План урока**. 1) читаем 4 отрывка (≈ 450 слов) с подчёркнутыми ключевыми словами, 2) разбор сложных мест на русском, 3) глоссарий — 14 выражений, 4) грамматика документации: условия + passive + «the more…, the more…», 5) упражнения A–D для самопроверки, 6) задание E — письменно.
:::

::: note
**Как читать**. Сначала прочитай отрывок целиком, не останавливаясь на незнакомых словах — попробуй понять общий смысл. Потом второй раз — медленно, с глоссарием. Источник: [Odoo 18.0 documentation · Chapter 8: Computed Fields And Onchanges](https://www.odoo.com/documentation/18.0/developer/tutorials/server_framework_101/08_compute_onchange.html). Текст приведён дословно, с небольшими сокращениями (упражнения туториала пропущены).
:::

## Часть 1. Текст

### Computed Fields

> **\[1\]** So far fields have been stored directly in and retrieved directly from the database. Fields can also be computed. In this case, the field's value is not retrieved from the database but <u>computed on-the-fly</u> by calling a method of the model.

> **\[2\]** To create a computed field, create a field and set its attribute `compute` to the name of a method. The computation method should set the value of the computed field for every record in `self`. <u>By convention</u>, `compute` methods are private, meaning that they cannot be called from the presentation tier, only from the business tier.

### Dependencies

> **\[3\]** The value of a computed field usually <u>depends on</u> the values of other fields in the computed record. The ORM expects the developer to specify those <u>dependencies</u> on the compute method with the decorator `depends()`. The given dependencies are used by the ORM to <u>trigger</u> the recomputation of the field <u>whenever</u> some of its dependencies have been modified:

```python
from odoo import api, fields, models

class TestComputed(models.Model):
    _name = "test.computed"

    total = fields.Float(compute="_compute_total")
    amount = fields.Float()

    @api.depends("amount")
    def _compute_total(self):
        for record in self:
            record.total = 2.0 * record.amount
```

### Inverse Function

> **\[4\]** You might have noticed that computed fields are read-only <u>by default</u>. This is expected since the user is not supposed to set a value. In some cases, it might be useful to still be able to set a value directly. \[…\] A compute method sets the field while an inverse method sets the field's dependencies. Note that the `inverse` method is called <u>when saving the record</u>, while the `compute` method is called at each change of its dependencies.

### Additional Information

> **\[5\]** Computed fields are not stored in the database by default. Therefore it is not possible to search on a computed field <u>unless</u> a `search` method is defined. This topic is <u>beyond the scope of</u> this training, so we won't cover it.

> **\[6\]** Another solution is to store the field with the `store=True` attribute. While this is usually convenient, <u>pay attention to</u> the potential computation load added to your model.

```python
description = fields.Char(compute="_compute_description", store=True)
partner_id = fields.Many2one("res.partner")

@api.depends("partner_id.name")
def _compute_description(self):
    for record in self:
        record.description = "Test for partner %s" % record.partner_id.name
```

> **\[7\]** Every time the partner `name` is changed, the `description` is automatically recomputed for all the records referring to it! This can quickly become <u>prohibitive</u> to recompute when millions of records need recomputation. It is also worth noting that a computed field can depend on another computed field. The ORM is smart enough to correctly recompute all the dependencies in the right order… but sometimes <u>at the cost of</u> degraded performance.

> **\[8\]** In general performance must always be <u>kept in mind</u> when defining computed fields. <u>The more complex</u> is your field to compute (e.g. with a lot of dependencies or when a computed field depends on other computed fields), <u>the more time</u> it will take to compute. Always take some time to evaluate the cost of a computed field <u>beforehand</u>. Most of the time it is only when your code reaches a production server that you realize it slows down a whole process. Not cool :-(

### Onchanges

> **\[9\]** In this example, changing the partner will also change the name and the description values. <u>It is up to the user whether or not</u> to change the name and description values afterwards. Also note that we do not loop on `self`, this is because the method is only triggered in a form view, where `self` is always a single record.

### How to use them?

> **\[10\]** There is no strict rule for the use of computed fields and onchanges. In many cases, both computed fields and onchanges may be used to achieve the same result. Always prefer computed fields since they are also triggered outside of the context of a form view. Never ever use an onchange to add business logic to your model. This is a very bad idea since onchanges are not automatically triggered when creating a record programmatically; they are only triggered in the form view.

> **\[11\]** The usual <u>pitfall</u> of computed fields and onchanges is trying to be 'too smart' by adding too much logic. This can have the opposite result of what was expected: the end user is confused from all the automation. Computed fields tend to be easier to debug: such a field is set by a given method, so it's easy to track when the value is set. Onchanges, on the other hand, may be confusing: it is very difficult to know <u>the extent of</u> an onchange.

## Часть 2. Сложные места — разбор на русском

**\[1\] stored directly in and retrieved directly from the database**. Два глагола с разными предлогами делят одно дополнение: *stored in* + *retrieved from* → *the database*. Так пишут в документации, чтобы не повторять существительное. «До сих пор поля сохранялись прямо в базу и читались прямо из неё».

**\[3\] whenever some of its dependencies have been modified**. После *whenever* (= каждый раз, когда) — **Present Perfect**, не will: изменение уже *завершилось*, и только потом запускается пересчёт. Это та же логика, что в Conditionals 0 и 1: в if/when-части Present (Simple или Perfect), будущее — только в главной части.

**\[4\] the user is not supposed to set a value**. *be supposed to* = «предполагается, что…; должен по задумке». *not supposed to* — «не должен (по замыслу)». Очень частое слово в разговорах с клиентом: *This button is supposed to send the invoice*. — «Эта кнопка вообще-то должна отправлять счёт».

**\[4\] the inverse method is called when saving the record**. *when + -ing* — сокращённое придаточное: = *when the record is saved*. И снова пассив: *is called, is not stored, is defined* — документация почти всегда говорит о коде в Present Simple Passive.

**\[7\] It is also worth noting that**… — «стоит также отметить, что…». *worth + -ing*: *it's worth checking the logs*. Полезно в письмах клиенту.

**\[8\] The more complex is your field to compute, the more time it will take**. Конструкция «чем…, тем…» = *the + сравнительная степень…, the + сравнительная степень*…. Обрати внимание: в доке порядок слов разговорный и нестандартный. В учебном английском правильно: **The more complex your field is**, the more time it takes. (Подлежащее перед глаголом, как в обычном утверждении, — без инверсии.) Не копируй эту ошибку.

**\[10\] Never ever use an onchange**… *never ever* — эмоциональное усиление, «ни в коем случае». В официальном письме лучше просто *never* или *you should not*.

**\[11\] the end user is confused from all the automation**. Ещё одна неточность доки: стандартно *confused **by*** sth. Документацию Odoo часто пишут не носители — читай внимательно, но предлоги проверяй.

## Часть 3. Глоссарий (14 выражений)

Уже знакомые слова здесь новыми не считаются: *clause, execute, whether or not, out of scope, requirement, constraint* — они просто снова встречаются.

| # | Выражение | Значение и заметки | Пример из рабочей практики |
| --- | --- | --- | --- |
| 1 | **on the fly** (on-the-fly) | на лету, в момент запроса, без сохранения. С дефисами — когда стоит перед существительным: *on-the-fly calculation*. | *The margin isn't stored; it's computed **on the fly** when you open the order*. |
| 2 | **by default** · **by convention** | по умолчанию · по соглашению (так принято). Оба с **by**, без артикля. Не *on default*. | *Computed fields are read-only **by default**. **By convention**, compute methods start with an underscore*. |
| 3 | **depend on** · **a dependency** | зависеть **от** = depend **on** (не from!). Мн. ч.: *dependenc**ies*** (y → ies). Прилагательное: *dependent on*. | *The total **depends on** two fields, so I added both **dependencies** to `api.depends`*. |
| 4 | **trigger** | запускать, вызывать (событие, пересчёт, ошибку). Сущ.: *a trigger*. Без предлога: *trigger a recomputation*. | *Changing the partner **triggers** the recomputation of the description*. |
| 5 | **whenever** | каждый раз, когда; всякий раз. После него — Present (Zero Conditional), не will. | *The field is recomputed **whenever** the amount changes*. |
| 6 | **unless** | если не; кроме случая, когда. Уже было в [уроке 30](/directions/english/lessons/grammar-conditionals-0-and-1/): после unless — **утвердительная** форма, без второго «not». | *You can't search on it **unless** you define a search method*. |
| 7 | **be beyond the scope of** | выходить за рамки (задачи, курса, договора). Без *of* после beyond. Пара к *out of scope* из предыдущего урока. | *Multi-company support **is beyond the scope of** this task*. |
| 8 | **pay (close) attention to** | обращать (пристальное) внимание **на**. Только **to**: калька «pay attention on» — ошибка. | *Please **pay close attention to** the dependencies before you add `store=True`*. |
| 9 | **prohibitive** \[prəˈhɪbətɪv\] | непомерный, запредельный (о цене, времени, нагрузке) — настолько, что делать это нельзя. | *Recomputing two million move lines on every change is **prohibitive***. |
| 10 | **at the cost of** | ценой (чего-то). Обязательно **the**. Не путать с *at a cost* (= недёшево). | *We made the report faster **at the cost of** more memory*. |
| 11 | **keep in mind** · **be kept in mind** | иметь в виду, помнить. Пассив, как в доке: *performance must be kept in mind*. Актив: *keep in mind that*… | ***Keep in mind** that onchanges don't run when you create a record from code*. |
| 12 | **beforehand** | заранее (в конце фразы). Синоним: *in advance*. Не просто *before* в конце предложения. | *Estimate the cost of a stored field **beforehand**, not after the deploy*. |
| 13 | **a pitfall** | подводный камень, типичная ловушка. *a common pitfall*, *avoid pitfalls*. | *A common **pitfall** is putting business logic into an onchange*. |
| 14 | **it's up to sb (whether / to do)** | решать кому-то; на усмотрение. *It's up to you* — «решай сам». | ***It's up to the client whether** we store this field or compute it on the fly*. |

## Часть 4. Грамматика документации

**1. Условия: when / whenever / if / unless + Present**. Документация описывает, как система работает *всегда* — это Zero Conditional из [урока 30](/directions/english/lessons/grammar-conditionals-0-and-1/). В обеих частях Present Simple (часто пассив):

| Часть с условием | Главная часть |
| --- | --- |
| *Whenever* a dependency **changes**, | the field **is recomputed**. |
| *When* the record **is saved**, | the inverse method **is called**. |
| *Unless* a search method **is defined**, | you **can't** search on the field. |
| *If* the field **is stored**, | it **takes** space in the database. |

❌ *when the amount* <s>*will change*</s> → ✅ *when the amount **changes***. Will — только в главной части и только для конкретного будущего (First Conditional): *If we store this field, the migration **will take** an hour*.

**2. Present Simple Passive: am/is/are + V3**. В доке подлежащее — сам код: *Fields **are stored**. The method **is called**. The value **is set***. Отрицание — *are **not** stored*, не *don't stored*.

**3. The more…, the more**… = «чем…, тем…». Порядок слов в каждой половине обычный (без инверсии):

- ***The more dependencies** a field has, **the slower** it gets*.
- ***The earlier** we clarify the requirements, **the fewer** change requests we get*.

## Часть 5. Упражнения для самопроверки

**A. Понимание текста**. Ответь письменно по-английски, полными предложениями (1–2 предложения на вопрос).

1. Where does the value of a regular field come from, and where does the value of a computed field come from?
2. What does the ORM use the dependencies in `depends()` for?
3. Why are computed fields read-only by default?
4. When is the inverse method called, and when is the compute method called?
5. Why can't you search on a computed field by default? Give two ways around it.
6. What is the risk of `store=True` with the dependency `partner_id.name`?
7. Why should you never put business logic into an onchange?
8. Why are computed fields easier to debug than onchanges?

**B. Вставь выражение из глоссария**.

1. The value isn't stored in the database; it's calculated \_\_\_\_\_\_.
2. Computed fields are read-only \_\_\_\_\_\_.
3. Please pay close attention \_\_\_\_\_\_ the dependencies.
4. The field is recomputed \_\_\_\_\_\_ the amount changes.
5. You can't search on this field \_\_\_\_\_\_ you define a search method.
6. Multi-company support is \_\_\_\_\_\_ this task; we'll do it in phase 2.
7. Recomputing three million invoices on every change would be \_\_\_\_\_\_.
8. We made the report faster \_\_\_\_\_\_ higher memory usage.
9. Estimate the cost of a stored field \_\_\_\_\_\_, not after the deploy.
10. Whether the user changes the description afterwards is \_\_\_\_\_\_ the user.

**C. Найди и исправь ошибку** (в каждом предложении одна).

1. The field will be recomputed when the amount will change.
2. Computed fields don't stored in the database by default.
3. One of the computed field depends on `partner_id.name`.
4. You should pay attention on the dependencies.
5. The total depends from two other fields.
6. I would like add an inverse function to this field.
7. We had deployed the module yesterday, and the server slowed down.
8. The more complex is your field, the more time it takes.
9. This feature is beyond of the scope of the current task.
10. You can't search on the field unless it isn't stored.

**D. Переведи на английский**.

1. Поле пересчитывается каждый раз, когда меняется сумма.
2. По нехранимому вычисляемому полю нельзя искать, если не определён метод search.
3. Обрати внимание на зависимости, прежде чем добавлять store=True.
4. Оцени стоимость вычисляемого поля заранее.
5. Это выходит за рамки текущей задачи; решать клиенту, нужна ли эта функция.

## Часть 6. Задание E — письменно

Представь, что к тебе в команду пришёл джуниор и спрашивает: «*Когда делать compute, а когда onchange*?» Напиши ему ответ на английском, **7–10 предложений**:

- минимум **3 предложения с условием**: *when / whenever / if / unless* + Present (без will в условной части);
- минимум **2 предложения в пассиве** (*is recomputed, is called, are not stored*);
- одно предложение «**the more…, the more**…»;
- минимум **6 выражений из глоссария**;
- в конце — **короткая история из твоей практики** (2–3 предложения в Past Simple): когда stored compute или onchange создали проблему на проде. Past Perfect — только если одно прошлое действие действительно раньше другого.

Следи за своими ловушками: *one of the field**s***, *depend **on***, *pay attention **to***, *would like **to***, артикли (*a computed field, the ORM, an onchange*; *Odoo* — без артикля), орфография **dependencies**, **beforehand**, **environment**.

B–D проверь сам по ключу ниже.

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A. Образцы ответов** (формулировки могут отличаться)

1. A regular field's value is retrieved from the database. A computed field's value is computed on the fly by a method of the model.
2. The ORM uses them to trigger the recomputation of the field whenever one of the dependencies changes.
3. Because the user is not supposed to set the value: it comes from other fields.
4. The inverse method is called when the record is saved; the compute method is called at each change of its dependencies.
5. Because computed fields are not stored in the database by default. You can define a search method or store the field with `store=True`.
6. Every time a partner's name changes, the description is recomputed for all the records that refer to that partner. With millions of records this can become prohibitive.
7. Because onchanges are triggered only in the form view; they don't run when a record is created programmatically.
8. Because a computed field is set by one given method, so it's easy to track when the value is set. Several onchanges may set the same field, so it's hard to know where a value comes from.

**B**.

1. on the fly
2. by default
3. to
4. whenever
5. unless
6. beyond the scope of
7. prohibitive
8. at the cost of
9. beforehand
10. up to

**C**.

1. The field will be recomputed when the amount **changes**. (после when — Present)
2. Computed fields **aren't stored** in the database by default. (пассив: be + V3)
3. One of the computed **fields** depends on `partner_id.name`. (one of + мн. число)
4. You should pay attention **to** the dependencies.
5. The total depends **on** two other fields.
6. I would like **to add** an inverse function to this field.
7. We **deployed** the module yesterday, and the server slowed down. (Past Simple: события по порядку)
8. The more complex **your field is**, the more time it takes. (обычный порядок слов)
9. This feature is **beyond the scope** of the current task. (без of после beyond)
10. You can't search on the field unless it **is** stored. (unless = if not; второе отрицание не нужно)

**D**.

1. The field is recomputed whenever the amount changes.
2. You can't search on a non-stored computed field unless a search method is defined.
3. Pay attention to the dependencies before you add `store=True`.
4. Estimate (evaluate) the cost of the computed field beforehand / in advance.
5. This is beyond the scope of the current task; it's up to the client whether they need this feature.

**E. Образец** (часть ответа):

*Use a computed field when a value depends on other fields. By default, it isn't stored: it's computed on the fly whenever you read it. If you add `store=True`, pay close attention to the dependencies, because every change triggers a recomputation. The more records depend on a field, the more expensive each change gets. Use an onchange only to help the user fill in a form; keep in mind that it isn't triggered when a record is created from code. A common pitfall is putting business logic into an onchange. Last year we added a stored computed field on sale order lines. When we deployed it to production, the update took almost two hours, because the ORM recomputed the field for every existing line*.

</details>
