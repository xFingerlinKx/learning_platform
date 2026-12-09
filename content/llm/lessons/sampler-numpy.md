---
title: 'Практика: свой мини-сэмплер на NumPy (temperature, greedy, top-k, top-p)'
slug: sampler-numpy
direction: llm
module: math-tools
order: 50
level: intro
kind: practice
est_minutes: 60
summary: 'Практика: softmax с temperature, greedy, top-k и top-p на NumPy с тестами, генерация ответа Helpdesk по игрушечной модели и роутер тикетов по уверенности.'
outcomes:
- 'Сэмплер: softmax, greedy, top_k_filter, top_p_filter и sample_next'
- Генерация ответа по игрушечной модели и эксперименты с temperature
- 'Роутер тикетов: автоматическая обработка или передача человеку'
- Ловушки float, например накопленная сумма 0.8999999999
prerequisites: []
tags:
- llm
- sampling
- numpy
- pytest
- practice
applies_to: []
sources: []
status: published
updated: 2026-12-09
lang: ru
---

*Практика · около 1,5 часа · Python 3.10+, NumPy, pytest*

В [уроке 04](/directions/llm/lessons/softmax-sampling/) разобрали теорию: логиты, softmax, temperature, greedy, top-k и top-p. В этом уроке собираешь всё это руками — свой мини-сэмплер на NumPy, ровно тот шаг, который делает vLLM или OpenAI после каждого прохода модели. Потом подключишь его к игрушечной «модели» ответов Helpdesk и увидишь своими глазами, почему greedy зацикливается, а высокая temperature несёт чушь. В конце — роутер тикетов по уверенности модели: маленький, но уже вполне продакшен-паттерн для ассистента Odoo.

::: note
**Что получится в конце:** три файла — `sampler.py` (softmax, greedy, top-k, top-p, sample_next), `generate.py` (генерация ответа клиенту и эксперименты) и `router.py` (авто-маршрутизация тикета или передача человеку). Все тесты зелёные, таблица экспериментов заполнена, на 4 вопроса есть ответы.
:::

## 0. План на полтора часа

| Шаг | Что делаешь | Время |
| --- | --- | --- |
| 1 | Подготовка окружения | 5 мин |
| 2 | Часть 1: `sampler.py` до зелёных тестов | 40 мин |
| 3 | Часть 2: генерация ответов и эксперименты | 25 мин |
| 4 | Часть 3: роутер по уверенности | 15 мин |
| 5 | Ответы на вопросы | 5 мин |

Если застрял на одной функции дольше 10 минут — открой подсказку в разделе 6. Это нормально: смысл задания в том, чтобы понять механику, а не в том, чтобы мучиться с индексами.

## 1. Подготовка

```bash
mkdir llm-sampler && cd llm-sampler
python3 -m venv .venv && source .venv/bin/activate
pip install numpy pytest
```

Структура папки к концу урока:

```text
llm-sampler/
├── sampler.py        # часть 1 — пишешь ты
├── test_sampler.py   # тесты к части 1 — копируешь как есть
├── reply_model.py    # игрушечная «модель» — копируешь как есть
├── generate.py       # часть 2 — дописываешь
├── router.py         # часть 3 — пишешь ты
└── test_router.py    # тесты к части 3 — копируешь как есть
```

## 2. Часть 1: свой сэмплер (sampler.py)

Скопируй заготовку и замени каждый `raise NotImplementedError` на реализацию. Циклы `for` по элементам не запрещены, но попробуй обойтись операциями NumPy — это та же привычка, что и с `@` в [уроке 02](/directions/llm/lessons/numpy-mini-search/).

```python
import numpy as np

def softmax(logits, temperature=1.0):
    """Стабильный softmax с temperature.

    logits: список или np.ndarray, по числу на каждый вариант.
    temperature: > 0. При temperature <= 0 — ValueError
                 (режим T = 0 обрабатывает sample_next, а не softmax).
    Возвращает np.ndarray вероятностей той же длины, сумма = 1.
    Не должен ломаться на больших логитах вроде [1000, 999].
    """
    raise NotImplementedError

def greedy(logits):
    """Индекс (int) самого большого логита."""
    raise NotImplementedError

def top_k_filter(probs, k):
    """Оставляет k самых вероятных вариантов, остальные обнуляет, перенормирует.

    Позиции вариантов не меняются: вернуть массив той же длины.
    Если k >= len(probs), просто вернуть перенормированные probs.
    """
    raise NotImplementedError

def top_p_filter(probs, top_p):
    """Nucleus: оставляет минимальный набор самых вероятных вариантов,
    чья суммарная вероятность >= top_p, остальные обнуляет, перенормирует.

    probs могут прийти НЕ отсортированными — позиции сохранить.
    Пример: [0.5, 0.25, 0.15, 0.07, 0.03], top_p=0.9 -> [0.556, 0.278, 0.167, 0, 0]
    """
    raise NotImplementedError

def sample_next(logits, temperature=1.0, top_k=None, top_p=None, rng=None):
    """Выбирает индекс следующего токена. Порядок как в настоящих движках:

    1. temperature == 0 -> сразу greedy (никакой случайности);
    2. softmax(logits, temperature);
    3. если задан top_k -> top_k_filter;
    4. если задан top_p -> top_p_filter;
    5. случайный выбор по вероятностям через rng.choice.

    rng: np.random.Generator; если None — создать np.random.default_rng().
    Возвращает int.
    """
    raise NotImplementedError
```

## 3. Тесты к части 1 (test_sampler.py)

Скопируй как есть и запусти `pytest -q`. Цель — **11 passed**. Числа в тестах те же, что ты считал руками в [уроке 04](/directions/llm/lessons/softmax-sampling/).

```python
import numpy as np
import pytest
from sampler import softmax, greedy, top_k_filter, top_p_filter, sample_next

def test_softmax_basic():
    assert np.allclose(softmax([2.0, 1.0, 0.1]), [0.659, 0.242, 0.099], atol=1e-3)
    assert np.isclose(softmax([3.0, -1.0, 0.5]).sum(), 1.0)

def test_softmax_temperature():
    assert np.allclose(softmax([2.0, 1.0, 0.1], 0.5), [0.864, 0.117, 0.019], atol=1e-3)
    assert np.allclose(softmax([2.0, 1.0, 0.1], 2.0), [0.502, 0.304, 0.194], atol=1e-3)

def test_softmax_stable_and_shift_invariant():
    p = softmax([1000.0, 999.0])
    assert not np.isnan(p).any()
    assert np.allclose(p, [0.731, 0.269], atol=1e-3)
    assert np.allclose(softmax([1, 2, 3]), softmax([101, 102, 103]))

def test_softmax_bad_temperature():
    with pytest.raises(ValueError):
        softmax([1.0, 2.0], temperature=0)

def test_greedy():
    assert greedy([0.1, 3.0, 2.0]) == 1

def test_top_k():
    p = top_k_filter([0.5, 0.25, 0.15, 0.07, 0.03], 2)
    assert np.allclose(p, [0.667, 0.333, 0, 0, 0], atol=1e-3)
    assert np.allclose(top_k_filter([0.2, 0.8], 5), [0.2, 0.8])

def test_top_p():
    p = top_p_filter([0.5, 0.25, 0.15, 0.07, 0.03], 0.9)
    assert np.allclose(p, [0.556, 0.278, 0.167, 0, 0], atol=1e-3)
    assert np.allclose(top_p_filter([0.95, 0.03, 0.02], 0.9), [1, 0, 0])
    # вход не отсортирован: позиции должны сохраниться
    p = top_p_filter([0.15, 0.5, 0.03, 0.25, 0.07], 0.9)
    assert np.allclose(p, [0.167, 0.556, 0, 0.278, 0], atol=1e-3)

def test_sample_next_greedy_modes():
    logits = [0.5, 2.5, 1.0]
    assert all(sample_next(logits, temperature=0) == 1 for _ in range(50))
    rng = np.random.default_rng(0)
    assert all(sample_next(logits, top_k=1, rng=rng) == 1 for _ in range(50))

def test_sample_next_frequencies():
    rng = np.random.default_rng(42)
    logits = [2.0, 1.0, 0.1]
    draws = [sample_next(logits, rng=rng) for _ in range(20_000)]
    freq = np.bincount(draws, minlength=3) / len(draws)
    assert np.allclose(freq, softmax(logits), atol=0.02)

def test_sample_next_top_p_cuts_tail():
    rng = np.random.default_rng(7)
    logits = np.log([0.5, 0.25, 0.15, 0.07, 0.03])
    draws = {sample_next(logits, top_p=0.9, rng=rng) for _ in range(5_000)}
    assert draws <= {0, 1, 2}

def test_sample_next_reproducible():
    a = sample_next([1.0, 1.0, 1.0], rng=np.random.default_rng(1))
    b = sample_next([1.0, 1.0, 1.0], rng=np.random.default_rng(1))
    assert a == b
```

::: warning
**Ловушка, на которой спотыкаются почти все:** в `test_top_p` накопленная сумма 0.5 + 0.25 + 0.15 в float может оказаться 0.8999999999, а не 0.9, и тогда твой фильтр оставит лишний токен. Если тест падает именно тут — это не ты ошибся в логике, это арифметика с плавающей точкой. Как с этим жить — в подсказке 4.
:::

## 4. Часть 2: генерация ответа клиенту (reply_model.py + generate.py)

Настоящая LLM смотрит на весь предыдущий текст. Наша игрушечная «модель» — **биграммная**: она знает только последнее слово и для каждого возможного следующего слова хранит логит. Этого хватает, чтобы увидеть все эффекты сэмплинга. Скопируй как есть:

```python
# reply_model.py — для каждого слова: {следующее слово: логит}
NEXT = {
    "<s>":            {"Здравствуйте!": 3.0, "Добрый": 2.0, "Привет!": 0.3},
    "Здравствуйте!":  {"Спасибо": 2.5, "Ваш": 1.5, "Мы": 1.0},
    "Добрый":         {"день!": 3.0},
    "Привет!":        {"Спасибо": 2.0, "Ваш": 1.0},
    "день!":          {"Спасибо": 2.0, "Ваш": 1.8, "Мы": 1.0},
    "Спасибо":        {"за": 3.0},
    "за":             {"обращение.": 2.5, "ожидание.": 1.5, "терпение.": 1.0},
    "обращение.":     {"Спасибо": 2.2, "Ваш": 1.6, "Мы": 1.2, "<end>": 0.3},
    "ожидание.":      {"Ваш": 2.0, "Мы": 1.5, "<end>": 0.5},
    "терпение.":      {"Мы": 2.0, "Ваш": 1.0, "<end>": 0.5},
    "Ваш":            {"заказ": 2.0, "счёт": 1.4},
    "заказ":          {"SO042": 2.0, "уже": 1.0},
    "счёт":           {"INV/2026/0042": 2.0, "уже": 1.0},
    "SO042":          {"отгружен.": 2.0, "задерживается.": 1.6},
    "INV/2026/0042":  {"оплачен.": 2.2, "задерживается.": 0.5},
    "уже":            {"отгружен.": 1.8, "оплачен.": 1.5},
    "отгружен.":      {"<end>": 2.0, "Мы": 1.2, "Спасибо": 0.8},
    "оплачен.":       {"<end>": 2.0, "Спасибо": 1.0},
    "задерживается.": {"Мы": 2.5, "Приносим": 1.5},
    "Мы":             {"свяжемся": 2.0, "уже": 1.0, "проверим": 1.5},
    "свяжемся":       {"с": 3.0},
    "с":              {"вами": 3.0},
    "вами":           {"сегодня.": 2.0, "завтра.": 1.5},
    "проверим":       {"заказ": 1.5, "счёт": 1.0, "и": 1.0},
    "и":              {"свяжемся": 2.5},
    "сегодня.":       {"<end>": 2.0, "Спасибо": 1.0},
    "завтра.":        {"<end>": 2.0, "Спасибо": 1.0},
    "Приносим":       {"извинения.": 3.0},
    "извинения.":     {"Мы": 2.0, "<end>": 1.0},
}
```

Теперь допиши `generate.py`. Это тот самый цикл со схемы из [урока 04](/directions/llm/lessons/softmax-sampling/): логиты, сэмплер, дописали токен, повторили.

```python
import numpy as np
from sampler import sample_next
from reply_model import NEXT

def generate(max_tokens=25, rng=None, **sampling):
    """Генерирует ответ, начиная с "<s>". Останавливается на "<end>"
    или после max_tokens слов. sampling — temperature, top_k, top_p.
    Возвращает строку из слов через пробел (без "<s>" и "<end>")."""
    raise NotImplementedError

def repetition_rate(text):
    """Доля повторов: 1 - (уникальных слов / всего слов). Пустой текст -> 0.0"""
    raise NotImplementedError

if __name__ == "__main__":
    rng = np.random.default_rng(42)
    configs = [
        {"temperature": 0},
        {"temperature": 0.7},
        {"temperature": 1.0, "top_p": 0.9},
        {"temperature": 1.5},
    ]
    for cfg in configs:
        texts = [generate(rng=rng, **cfg) for _ in range(200)]
        print(cfg)
        print("  пример:      ", texts[0])
        print("  уникальных:  ", len(set(texts)), "из 200")
        print("  повторы:     ", round(float(np.mean([repetition_rate(t) for t in texts])), 3))
        print("  средняя длина:", round(float(np.mean([len(t.split()) for t in texts])), 1))
```

**Что сделать:** запусти `python generate.py` и заполни таблицу:

| Настройки | Пример ответа | Уникальных из 200 | Повторы | Средняя длина |
| --- | --- | --- | --- | --- |
| T = 0 (greedy) |  |  |  |  |
| T = 0.7 |  |  |  |  |
| T = 1.0, top_p = 0.9 |  |  |  |  |
| T = 1.5 |  |  |  |  |

::: note
**На что смотреть.** У greedy будет ровно 1 уникальный ответ из 200, и он зациклится до лимита в 25 слов. Это не баг твоего кода: так выглядит greedy на модели, у которой есть петля «Спасибо за обращение. Спасибо...». Ещё ты наверняка увидишь фразы вроде «Мы уже оплачен.» — каждая пара слов допустима, а целиком бессмыслица. Модель видит только одно предыдущее слово. Настоящие LLM видят весь контекст через attention — это модуль 1.
:::

## 5. Часть 3: роутер тикетов по уверенности (router.py)

Ассистент Odoo классифицирует входящий тикет Helpdesk. Если модель уверена — тикет сразу уходит в нужную команду, если нет — человеку на ручной разбор. Логиты в жизни берутся из `logprobs` API, здесь даём их готовыми.

```python
import numpy as np
from sampler import softmax

LABELS = ["Доставка", "Оплата", "Возврат"]

def route_ticket(logits, labels=LABELS, threshold=0.6):
    """Возвращает dict:
    {
        "label":    метка с максимальной вероятностью,
        "prob":     её вероятность (float, округлить до 3 знаков),
        "logprob":  натуральный логарифм этой вероятности (float, 2 знака),
        "decision": "auto", если prob >= threshold, иначе "human",
    }
    """
    raise NotImplementedError
```

Тесты (`test_router.py`), копируешь как есть:

```python
from router import route_ticket

def test_confident_ticket_goes_auto():
    r = route_ticket([2.0, 1.0, 0.1])
    assert r == {"label": "Доставка", "prob": 0.659, "logprob": -0.42, "decision": "auto"}

def test_unsure_ticket_goes_to_human():
    r = route_ticket([1.0, 0.9, 0.8])
    assert r["label"] == "Доставка"
    assert r["decision"] == "human"

def test_threshold_is_configurable():
    assert route_ticket([2.0, 1.0, 0.1], threshold=0.7)["decision"] == "human"
```

::: note
**Связь с продом:** в реальном API ты попросишь модель ответить одним словом-категорией с `temperature = 0` и `logprobs = true`, а потом вытащишь вероятность первого токена ответа. Порог не берут с потолка: его подбирают на размеченной выборке тикетов так, чтобы доля ошибок в «auto» была приемлемой для бизнеса. Это уже evals, модуль 6.
:::

## 6. Подсказки

Открывай, только если застрял.

### Подсказка 1 · softmax

<details>
<summary>Раскрыть</summary>

Это код из [урока 04](/directions/llm/lessons/softmax-sampling/) почти дословно: привести к `np.asarray(logits, dtype=float)`, проверить temperature, поделить на неё, вычесть `z.max()`, взять `np.exp`, поделить на сумму. Проверку `temperature <= 0` делай первой строкой.

</details>

### Подсказка 2 · top_k_filter

<details>
<summary>Раскрыть</summary>

`np.argsort(p)` возвращает индексы от меньшего к большему. Значит, индексы k лучших — `np.argsort(p)[::-1][:k]`. Создай `out = np.zeros_like(p)`, скопируй туда значения только по этим индексам (`out[idx] = p[idx]`) и раздели на `out.sum()`. Так позиции сохраняются сами собой.

</details>

### Подсказка 3 · top_p_filter

<details>
<summary>Раскрыть</summary>

1. `order = np.argsort(p)[::-1]` — индексы от самого вероятного.
2. `cum = np.cumsum(p[order])` — накопленные суммы в этом порядке.
3. Нужно взять первые n элементов, где n — первая позиция, на которой `cum >= top_p`, плюс один. Это ровно то, что делает `np.searchsorted(cum, top_p) + 1`.
4. Дальше как в top-k: обнулить всё, кроме `order[:n]`, перенормировать.

</details>

### Подсказка 4 · float и 0.8999999

<details>
<summary>Раскрыть</summary>

Сравнивай с небольшим допуском: `np.searchsorted(cum, top_p - 1e-9)`. Так 0.8999999999 считается «дошли до 0.9». В настоящих библиотеках тоже есть такие допуски. Запомни как общее правило: **никогда не сравнивай float через == и строгие границы без допуска** — в деньгах Odoo ты это и так знаешь (там для этого есть `float_compare` и точность валюты).

</details>

### Подсказка 5 · sample_next

<details>
<summary>Раскрыть</summary>

`rng.choice(len(p), p=p)` выбирает индекс от 0 до len(p) − 1 с вероятностями p. Оберни в `int(...)`, чтобы вернуть обычное число, а не `np.int64`. Ветку `temperature == 0` проверяй до вызова softmax, иначе получишь ValueError из собственной же проверки.

</details>

### Подсказка 6 · generate

<details>
<summary>Раскрыть</summary>

```python
words, cur = [], "<s>"
for _ in range(max_tokens):
    candidates = list(NEXT[cur])
    logits = np.array([NEXT[cur][c] for c in candidates])
    nxt = candidates[sample_next(logits, rng=rng, **sampling)]
    # дальше: остановка на "<end>", иначе добавить слово и сдвинуть cur
```

</details>

## 7. Критерии приёмки

- [ ] `pytest -q` показывает **14 passed** (11 тестов сэмплера и 3 роутера).
- [ ] В `sampler.py` нет циклов по элементам массива внутри softmax, top_k_filter и top_p_filter.
- [ ] `softmax([1000, 999])` не даёт nan и не выдаёт предупреждений о переполнении.
- [ ] `python generate.py` печатает 4 блока, таблица экспериментов заполнена.
- [ ] Есть ответы на 4 вопроса ниже, своими словами, по 2–4 предложения.

## 8. Вопросы по экспериментам

1. Почему у greedy получился ровно один уникальный ответ из 200, и почему он упёрся в лимит 25 слов? Что бы ты сделал в проде, если бы ассистент для писем клиентам вёл себя так при `temperature = 0`?
2. Сравни T = 0.7 и T = 1.5 по таблице. Что выросло, что упало, и какую из этих настроек ты бы выбрал для писем клиентам и почему?
3. В `test_sample_next_frequencies` допуск 0.02 и 20 000 запусков. Что случится с тестом, если запусков будет 100? Почему тесты на случайный код всегда фиксируют seed?
4. Роутер отправил тикет в «auto» с p = 0.66, а это оказалась «Оплата». Назови две причины, почему уверенность модели — не то же самое, что вероятность быть правой, и как бы ты подобрал `threshold` на реальных тикетах.

## 9. Бонус (по желанию, +20 минут)

Добавь в `sample_next` параметр `repetition_penalty` (например, 1.3) и список уже сгенерированных индексов. Перед softmax логиты уже встречавшихся токенов делятся на penalty, если они положительные, и умножаются на него, если отрицательные. Пробрось это в `generate` и посмотри, разорвёт ли greedy-петлю «Спасибо за обращение». Такой параметр есть в Hugging Face и vLLM, а в OpenAI API похожую роль играют `frequency_penalty` и `presence_penalty`.
