---
title: 'Лексика: деплой, тесты, интеграции'
slug: vocabulary-deploy-tests-integrations
direction: english
module: week-8
order: 30
level: intermediate
kind: lesson
est_minutes: 30
summary: 'Лексика: деплой, тесты и интеграции — слова и фразы для работы с релизами, упражнения с ключами.'
outcomes:
- Деплой и окружения
- Интеграции и API
- Предлоги и артикли
- A. Вставь слово (word bank)
prerequisites: []
tags:
- english
- vocabulary
- b1-b2
applies_to: []
sources: []
status: published
updated: 2026-12-20
lang: ru
---

Формат урока — **лексика IT и работы**, тема недели — **деплой, тесты, интеграции**. Это слова, которые ты говоришь (или думаешь по-русски) каждый день: «залил на стейдж», «пайплайн упал», «тесты зелёные», «вебхук не пришёл», «запрос отвалился по таймауту». В [уроке грамматики](/directions/english/lessons/grammar-passive-voice/) мы разобрали пассив — здесь он сразу пойдёт в дело: *The fix **has been deployed** to staging*, *The module **is covered** by tests*.

Время: слова (части 1–3) — около 12 минут, модельный текст и ловушки — 5 минут, упражнения A–D — около 10 минут, задание E (15 своих предложений) — за компьютером.

## Часть 1. Деплой и окружения

| # | Слово | Значение и нюансы | Примеры из твоей работы |
| --- | --- | --- | --- |
| 1 | **deploy** sth **to** · **a deployment** | \[dɪˈplɔɪ\] — выкатить, задеплоить. Куда — **to**: *deploy to production / to the staging server*. Существительное — **a deployment** (не *a deploy* в письме; в разговоре *a deploy* встречается, но в письме клиенту — *deployment*). Не *make a deploy* — просто **deploy** или **do a deployment**. | *I'll **deploy** the fix **to** staging after lunch.* · *The **deployment** took ten minutes.* · Пассив: *The changes **were deployed** yesterday evening.* |
| 2 | **an environment** | \[ɪnˈvaɪrənmənt\] — окружение: *a dev / test / staging / production environment*. Предлоги: **on staging**, **in production** (*on production* часто слышно, но *in production* — стандарт). Орфография: envi**ron**ment — не забудь **n** перед *m*. | *It works **on staging** but fails **in production**.* · *We have three **environments**: dev, staging and production.* |
| 3 | **merge** sth **into** · **a pull request / a merge request** | \[mɜːdʒ\] — слить ветку. Куда — **into**: *merge my branch **into** main*. **A pull request (PR)** на GitHub, **a merge request (MR)** на GitLab. **A merge conflict** — конфликт, его **resolve** (не *solve*). | *Could you review my **pull request** before I **merge** it **into** main?* · *I had to **resolve** a **merge conflict** in sale\_*[*order.py*](http://order.py)*.* |
| 4 | **a pipeline** (CI/CD) | \[ˈpaɪplaɪn\] — конвейер сборки/тестов/деплоя. *The pipeline **failed** / **is green** / **is red**.* **Trigger / run a pipeline.** **CI** = continuous integration, **CD** = continuous delivery/deployment. *in CI* — «в CI». | *The **pipeline failed** because of a linting error.* · *Tests **run in CI** on every push.* |
| 5 | **a dependency** · **depend on** | \[dɪˈpendənsi\] — зависимость (Python-пакет или модуль Odoo в *depends* манифеста). Глагол — **depend on** (никогда не *depend from*!). Мн. ч.: **dependencies**. **Install / update / pin a dependency.** | *Our module **depends on** stock and sale.* · *The build failed because of a **missing dependency**.* |

```py
# __manifest__.py
{
    'name': 'Warehouse Integration',
    'depends': ['stock', 'sale'],   # dependencies: the module depends on stock and sale
}
```

## Часть 2. Тесты

| # | Слово | Значение и нюансы | Примеры |
| --- | --- | --- | --- |
| 6 | **a unit test** · **an integration test** | **Unit test** — проверяет одну функцию/метод изолированно; **integration test** — проверяет, как части работают вместе (модуль + БД, Odoo + внешний API). Артикли: **a** unit test (\[ˈjuːnɪt\] начинается со звука «й») — но **an** integration test. **Write tests for** sth. | *I **wrote unit tests for** the price computation.* · *We need **an integration test** for the import from the warehouse API.* |
| 7 | **pass** / **fail** | Тест **passes** / **fails** — активный залог! Не *the test was passed / was failed* (это бы значило, что тест кто-то «сдал», как экзамен). *All tests pass.* *Two tests are failing.* (Present Continuous — прямо сейчас красные). | *The tests **pass** locally but **fail** in CI.* · *One of the tests **is failing** after my change.* |
| 8 | **test coverage** · **cover** | **Coverage** — покрытие тестами, неисчисляемое: *80% **coverage**, good coverage* (не *a coverage*). Глагол: *The method **is covered by** tests* (пассив + *by*). | *Our **test coverage** is about 70%.* · *This edge case **isn't covered** yet.* |
| 9 | **a mock** · **mock** sth | \[mɒk\] — подделка внешнего сервиса/функции в тесте. *mock the API, a mocked response.* В Python — *unittest.mock.patch*. | *In the test we **mock** the warehouse API, so no real request **is sent**.* |
| 10 | **a flaky test** | \[ˈfleɪki\] — нестабильный тест: то проходит, то падает без изменений в коде. **Fix / quarantine / rerun** a flaky test. | *It's not my change — that's a **flaky test**, it fails about once in ten runs.* |

```py
from unittest.mock import patch
from odoo.tests import TransactionCase, tagged

@tagged('post_install', '-at_install')
class TestWarehouseSync(TransactionCase):
    @patch('odoo.addons.warehouse_sync.models.api.requests.post')
    def test_order_is_sent(self, mock_post):
        mock_post.return_value.status_code = 200   # a mocked response
        self.order.action_confirm()
        mock_post.assert_called_once()              # the test passes if the request was sent once
```

## Часть 3. Интеграции и API

| # | Слово | Значение и нюансы | Примеры |
| --- | --- | --- | --- |
| 11 | **an API** · **an endpoint** | \[ˌeɪ piː ˈaɪ\] — начинается с гласного звука, поэтому **an** API (не *a API*). **Endpoint** — конкретный адрес API: *the /orders endpoint*. **Call an endpoint / expose an endpoint** (дать наружу). | *The client's **API** has an **endpoint** for stock levels.* · *We **expose an endpoint** in an Odoo controller.* |
| 12 | **a request** · **a response** · **a payload** | **Send a request to** sth; **the response contains / returns** sth; **payload** \[ˈpeɪləʊd\] — данные внутри запроса (обычно JSON). *Request* — исчисляемое: *two requests*. | *We **send a request to** their endpoint every five minutes.* · *The **payload** is missing the field "sku".* |
| 13 | **a webhook** | \[ˈwebhʊk\] — внешняя система сама вызывает наш URL, когда что-то случилось. **Receive a webhook from**, **the webhook fires / is triggered**, **register a webhook**. | *We **receive a webhook from** the payment provider when an invoice **is paid**.* |
| 14 | **authenticate** · **authentication** · **an API key / a token** | \[ɔːˈθentɪkeɪt\] — подтвердить, кто ты. **Authenticate with** an API key. **The token has expired** (Present Perfect — результат сейчас). Не путай: **authentication** (кто ты) vs **authorization** (что тебе можно). Орфография: auth**en**tication. | *The request **was rejected** because the token **had expired**.* (два момента в прошлом — тут Past Perfect оправдан!) |
| 15 | **time out** · **a timeout** · **retry** | Глагол — два слова: *The request **timed out** after 30 seconds.* Существительное — одно: *a **timeout** error, increase the timeout*. **Retry** \[ˌriːˈtraɪ\] — повторить попытку: *retry the request, three retries*. **Sync (synchronize) with** — синхронизировать с. | *If the request **times out**, we **retry** it three times.* · *Orders **are synced with** the warehouse every hour.* |

```py
response = requests.post(url, json=payload, headers={'Authorization': f'Bearer {token}'}, timeout=30)
# requests.exceptions.Timeout -> the request timed out -> retry
```

## Часть 4.

Прочитай вслух (2 раза), подчеркни все 15 слов и все пассивы:

> Hi team, a quick update on the warehouse integration. Yesterday I **merged** my **pull request into** main, and the changes **were deployed to staging**. All **unit tests pass**, but one of the **integration tests is** still **failing** in the **pipeline** — I think it's a **flaky test**, because it passes when I rerun it. The problem is that the warehouse **API** sometimes **times out**, so I've added a **retry** and increased the **timeout** to 30 seconds. In the tests the **API is mocked**, so no real **requests are sent**. We also **receive a webhook from** the warehouse when stock changes, and the **payload** is now validated. **Test coverage** for the module is about 75%. One question: the client's **API key** expires next week — could someone ask them for a new one? If everything is OK on staging, I'd like to **deploy** it **to production** on Thursday.

::: note
**Обрати внимание на времена.** *Yesterday I merged* — Past Simple (есть *yesterday*), а не *had merged*. *I've added a retry* — Present Perfect (результат сейчас, без времени). *one of the integration tests **is** failing* — подлежащее *one*, глагол в ед. ч., а *tests* — во мн. ч. *I'd like **to** deploy* — с *to*.
:::

## Часть 5. Предлоги и артикли

| Правильно | Типичная ошибка |
| --- | --- |
| deploy **to** production / **to** the server | deploy *on* production |
| **on** staging · **in** production · **in** CI | *at* staging |
| merge **into** main | merge *to / in* main |
| depend **on** | depend *from / of* |
| write tests **for** a method | tests *on / to* a method |
| be covered **by** tests (пассив) · cover sth **with** tests (актив) | covered *from* tests |
| send a request **to** the endpoint | send a request *on* |
| receive a webhook **from** | webhook *of* |
| authenticate **with** an API key | authenticate *by* a key |
| sync **with** the warehouse | sync *to* |
| time out **after** 30 seconds | *in* 30 seconds (= через 30 секунд, другой смысл) |

**Артикли:** **an** API, **an** endpoint, **an** environment, **an** integration test, **an** API key — но **a** unit test, **a** pipeline, **a** webhook. *Coverage* и *downtime* — неисчисляемые, без *a*. **The** pipeline / **the** staging server — когда понятно, какой именно (наш).

## Часть 6. Ловушки

::: warning
1. **The test was failed** ❌ → **The test failed** ✅ (pass/fail — без пассива, как *happen, occur*).
2. **One of the test fails** ❌ → **One of the tests fails** ✅.
3. **I had deployed it yesterday** ❌ → **I deployed it yesterday** ✅ (Past Perfect только когда есть второй, более поздний момент в прошлом).
4. **I would like deploy on Thursday** ❌ → **I'd like to deploy on Thursday** ✅.
5. **The request was timed out** ❌ → **The request timed out** ✅. **The timeout is 30 seconds** — существительное одним словом.
6. **a API / a integration** ❌ → **an API / an integration** ✅.
7. **enviroment, dependancy, authentification** ❌ → **environment, dependency, authentication** ✅ (*authentification* — калька с французского/русского).
8. **solve a conflict** ❌ → **resolve a conflict** ✅; **fix a bug** (не *solve a bug* — помнишь с 3.11).
:::

## Часть 7. Упражнения

### A. Вставь слово (word bank)

*word bank: deployed, environment, merge, pipeline, depends on, coverage, mock, flaky, endpoint, payload, webhook, timed out, retry, authenticate, unit tests*

1. Our module \_\_\_\_ stock, so stock must be installed first.
2. Please don't \_\_\_\_ your branch into main until the review is done.
3. The \_\_\_\_ is red again — the linter found an unused import.
4. The fix was \_\_\_\_ to production at 6 p.m.
5. We don't call the real API in tests — we \_\_\_\_ it.
6. The request \_\_\_\_ after 60 seconds, so the order wasn't sent.
7. The test \_\_\_\_ for this module is only 40%.
8. The warehouse sends us a \_\_\_\_ every time stock changes.
9. The \_\_\_\_ is missing the "quantity" field.
10. You need to \_\_\_\_ with an API key before calling any \_\_\_\_.
11. It's a \_\_\_\_ test — it fails once in twenty runs.
12. If the server doesn't answer, we \_\_\_\_ the request three times.
13. I wrote \_\_\_\_ for the discount computation.
14. The bug can't be reproduced in the test \_\_\_\_.

### B. Предлоги

1. It works \_\_\_\_ staging but fails \_\_\_\_ production.
2. I'll deploy the hotfix \_\_\_\_ the server tonight.
3. Merge your branch \_\_\_\_ main.
4. This method is covered \_\_\_\_ tests.
5. We send a request \_\_\_\_ their endpoint every hour.
6. We receive a webhook \_\_\_\_ the payment provider.
7. Orders are synced \_\_\_\_ the warehouse every 15 minutes.
8. The request timed out \_\_\_\_ 30 seconds.
9. Our module depends \_\_\_\_ sale and stock.
10. I need to write tests \_\_\_\_ the new method.

### C. Исправь ошибки (в каждом предложении 1–2)

1. The test was failed after my changes.
2. One of the integration test are failing in CI.
3. Yesterday I had deployed the fix on production.
4. I would like merge my branch to main today.
5. Our module depends from the stock module.
6. The request was timed out, so we must to retry it.
7. We need a integration test for a API.
8. The staging enviroment has a new dependancy.
9. I solved the merge conflict and the pipeline is green now.
10. This method is covered by a tests and the coverages is 90%.

### D. Переведи на английский

1. Фикс уже задеплоен на стейдж, но в прод его ещё не выкатили.
2. Один из юнит-тестов падает только в CI — думаю, это нестабильный тест.
3. Запрос отвалился по таймауту через 30 секунд, поэтому мы добавили повторную попытку.
4. Мы получаем вебхук от платёжной системы, когда счёт оплачен.
5. Запрос отклонили, потому что токен истёк.
6. Я бы хотел покрыть этот метод тестами перед мёржем.

### E. Главное задание: 15 своих предложений

Напиши **15 предложений о своём реальном проекте** — по одному на каждое слово урока (1–15). Условия:

- минимум **4 предложения в пассиве** (*was deployed, is covered by, are synced with, has been merged…*);
- одно предложение с **one of the … + глагол в ед. ч.**;
- одно с **I'd like to …**;
- одно, где **Past Perfect действительно нужен** (два момента в прошлом), и одно, где хочется его поставить, но правильно **Past Simple**;

::: tip
Удобнее за компьютером.
:::

Следующий урок: [Техническое чтение: Odoo docs «Testing Odoo»](/directions/english/lessons/reading-odoo-docs-testing-odoo/).

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A.** 1 depends on · 2 merge · 3 pipeline · 4 deployed · 5 mock · 6 timed out · 7 coverage · 8 webhook · 9 payload · 10 authenticate, endpoint · 11 flaky · 12 retry · 13 unit tests · 14 environment

**B.** 1 on, in · 2 to · 3 into · 4 by · 5 to · 6 from · 7 with · 8 after · 9 on · 10 for

**C.**

1. The test **failed** after my changes. (fail — без пассива)
2. One of the integration **tests is** failing in CI.
3. Yesterday I **deployed** the fix **to** production. (есть *yesterday* — Past Simple)
4. I would like **to** merge my branch **into** main today.
5. Our module depends **on** the stock module.
6. The request **timed out**, so we **must retry** / **need to retry** it.
7. We need **an** integration test for **an** API / **the** API.
8. The staging **environment** has a new **dependency**.
9. I **resolved** the merge conflict, and the pipeline is green now.
10. This method is covered by **tests** (без a), and the **coverage** is 90%. (coverage — неисчисляемое)

**D.** (возможны варианты)

1. The fix has already been deployed to staging, but it hasn't been deployed to production yet. / …but it hasn't been rolled out to production yet.
2. One of the unit tests fails only in CI — I think it's a flaky test.
3. The request timed out after 30 seconds, so we added a retry.
4. We receive a webhook from the payment provider when an invoice is paid.
5. The request was rejected because the token had expired. (Past Perfect: токен истёк раньше, чем запрос отклонили)
6. I'd like to cover this method with tests before I merge it / before merging. (*cover with tests* в активе нормально; в пассиве — *is covered by tests*)

</details>
