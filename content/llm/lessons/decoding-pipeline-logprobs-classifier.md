---
title: 'Практика: конвейер декодирования на NumPy и классификатор тикетов на logprobs'
slug: decoding-pipeline-logprobs-classifier
direction: llm
module: how-llms-work
order: 110
level: basic
kind: practice
est_minutes: 60
summary: 'Практика: свой конвейер декодирования на NumPy (штрафы, logit_bias, temperature, top-k/top-p/min-p) и классификатор тикетов Helpdesk на logprobs с порогом передачи человеку.'
outcomes:
- Подготовка
- Заготовка [decode.py](http://decode.py)
- Тесты test_[decode.py](http://decode.py)
- 'Часть 1: log_softmax'
prerequisites: []
tags:
- llm
- decoding
- logprobs
- numpy
- pytest
- practice
applies_to: []
sources: []
status: published
updated: 2026-12-20
lang: ru
---

*Практика · около 1,5 часа · Python 3.10+, NumPy, pytest*

В уроке [19 · Модуль 1 · Теория: как модель выбирает следующий токен в API — temperature, top-p, logprobs](/directions/llm/lessons/next-token-logprobs/) мы разобрали путь «логиты → токен»: штрафы, `logit_bias`, temperature, top-k/top-p/min-p, `finish_reason` и logprobs. Сегодня ты сам пишешь этот декодер на NumPy, а потом на его logprobs строишь классификатор тикетов Helpdesk с порогом «отдать человеку». По сути это маленький кусок vLLM плюс первый настоящий компонент твоего будущего AI-ассистента для Odoo.

Ответов на уроки 01–19 пока нет.

::: note
**Что получится в конце:** папка `llm-decode/` с модулем `decode.py` и тестами `test_decode.py`. Цель — **30 passed**. Плюс вывод `experiment.py` (он должен совпасть с моим в разделе 11) и ответы на 5 вопросов.
:::

Зачем это senior-инженеру, если сэмплер уже написан в vLLM и у OpenAI? Во-первых, на собеседованиях часто просят написать top-p «на доске», и половина кандидатов ошибается на границе (сколько токенов оставить). Во-вторых, когда в продакшене классификатор вдруг начинает «плавать», ты должен сразу понимать, какой параметр запроса это делает. В-третьих, классификатор с уверенностью и порогом — это стандартный паттерн: автоматически обрабатываем то, в чём модель уверена, остальное отдаём менеджеру в Odoo.

## 0. План на полтора часа

| Шаг | Что делаешь | Время |
| --- | --- | --- |
| 1 | Окружение и заготовка | 5 мин |
| 2 | Часть 1: `log_softmax` | 5 мин |
| 3 | Часть 2: штрафы и `logit_bias` | 15 мин |
| 4 | Часть 3: top-k, top-p, min-p | 20 мин |
| 5 | Часть 4: один шаг декодирования | 10 мин |
| 6 | Часть 5: цикл генерации и `finish_reason` | 15 мин |
| 7 | Части 6–7: классификатор на logprobs и порог | 15 мин |
| 8 | Эксперимент и вопросы | 10 мин |

Застрял на функции дольше 10 минут — открой подсказку в разделе 12. Цель — понять механику, а не угадать трюк с NumPy.

## 1. Подготовка

```bash
mkdir llm-decode && cd llm-decode
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install numpy pytest
```

PyTorch сегодня не нужен. Создай два файла: `decode.py` (раздел 2) и `test_decode.py` (раздел 3). Запусти `pytest -q` — должно быть **30 failed**, все с `NotImplementedError`. Дальше заменяешь `raise NotImplementedError` на код, часть за частью, и после каждой части запускаешь тесты (`pytest -q -k penalties` — только тесты с этим словом в имени).

Готовы три вещи: `softmax`, `norm_label` и `process_logits`. Последнюю я оставил готовой специально: это и есть конвейер из урока 19, прочитай её первой — она показывает, в каком порядке будут вызываться твои функции.

## 2. Заготовка [decode.py](http://decode.py)

```py
import math
from dataclasses import dataclass, field

import numpy as np

NEG_INF = -np.inf

# ---------- Часть 1. softmax и log_softmax ----------

def softmax(x):
    """Устойчивый softmax по последней оси (уже готов, урок 04). -inf -> вероятность 0."""
    x = np.asarray(x, dtype=np.float64)
    e = np.exp(x - x.max(axis=-1, keepdims=True))
    return e / e.sum(axis=-1, keepdims=True)

def log_softmax(x):
    """log(softmax(x)) без переполнения: x - max - log(sum(exp(x - max)))."""
    raise NotImplementedError

# ---------- Часть 2. Штрафы и logit_bias ----------

def apply_penalties(logits, generated, frequency_penalty=0.0, presence_penalty=0.0,
                    repetition_penalty=1.0):
    """Новый массив (исходный не менять!).
    1) repetition_penalty (HF): для токенов из generated логит > 0 делим, <= 0 умножаем;
    2) OpenAI: logit -= count * frequency_penalty + (count > 0) * presence_penalty."""
    raise NotImplementedError

def apply_logit_bias(logits, bias):
    """bias: dict {token_id: число}. Новый массив, логиты прибавляются."""
    raise NotImplementedError

# ---------- Часть 3. Отсечение хвоста ----------

def top_k_filter(logits, k):
    """Оставить k наибольших логитов, остальным -inf. k <= 0 или k >= V — без изменений."""
    raise NotImplementedError

def top_p_filter(logits, p):
    """Nucleus: минимальный набор самых вероятных токенов с суммой вероятностей >= p.
    Хотя бы один токен остаётся всегда. p >= 1 — без изменений."""
    raise NotImplementedError

def min_p_filter(logits, min_p):
    """Оставить токены с вероятностью >= min_p * p(лидера). min_p = 0 — без изменений."""
    raise NotImplementedError

# ---------- Часть 4. Один шаг декодирования ----------

@dataclass
class SamplingParams:
    temperature: float = 1.0
    top_k: int = 0
    top_p: float = 1.0
    min_p: float = 0.0
    frequency_penalty: float = 0.0
    presence_penalty: float = 0.0
    repetition_penalty: float = 1.0
    logit_bias: dict = field(default_factory=dict)
    max_tokens: int = 16
    stop: list = field(default_factory=list)

def process_logits(logits, generated, sp):
    """Шаги 2-5 конвейера: штрафы -> logit_bias -> /temperature -> top_k -> top_p -> min_p.
    При temperature == 0 деление пропускается (дальше будет argmax)."""
    x = apply_penalties(logits, generated, sp.frequency_penalty, sp.presence_penalty,
                        sp.repetition_penalty)
    x = apply_logit_bias(x, sp.logit_bias)
    if sp.temperature > 0:
        x = x / sp.temperature
    x = top_k_filter(x, sp.top_k)
    x = top_p_filter(x, sp.top_p)
    x = min_p_filter(x, sp.min_p)
    return x

def decode_step(logits, generated, sp, rng):
    """id следующего токена: temperature == 0 -> argmax, иначе сэмпл из softmax."""
    raise NotImplementedError

# ---------- Часть 5. Цикл генерации и finish_reason ----------

def generate(next_logits, prompt_ids, vocab, sp, eos_id, rng):
    """next_logits(ids) -> логиты следующего токена. Штрафы считаются только по новым токенам.
    Возвращает dict: tokens (новые id без EOS), text, finish_reason ("stop" | "length"),
    logprobs (ln p выбранного токена по СЫРЫМ логитам модели, как в vLLM по умолчанию).
    Стоп-строка: text обрезается до её первого вхождения, finish_reason = "stop"."""
    raise NotImplementedError

# ---------- Часть 6. Классификатор тикетов на logprobs ----------

def norm_label(s):
    """' Оплата.' -> 'оплата': пробелы по краям, регистр, точка/двоеточие/кавычки."""
    return s.strip().strip(".:,\"'«»").strip().lower()

def parse_top_logprobs(response):
    """Ответ Chat Completions (dict) -> {token: logprob} для ПЕРВОГО токена ответа."""
    raise NotImplementedError

def label_probs(top_logprobs, labels):
    """{label: вероятность} — суммируем exp(logprob) всех вариантов написания метки.
    Токены, не совпавшие ни с одной меткой, игнорируем. Метки без кандидатов — 0.0."""
    raise NotImplementedError

def classify(response, labels, threshold=0.8):
    """-> {"label", "confidence", "route"}: route = "auto", если confidence >= threshold,
    иначе "human". При равенстве вероятностей — метка, что раньше в labels."""
    raise NotImplementedError

def sequence_stats(logprobs, risk_p=0.2):
    """Сумма, среднее, perplexity = exp(-среднее) и индексы токенов с p < risk_p."""
    raise NotImplementedError

# ---------- Часть 7. Порог по размеченным данным ----------

def choose_threshold(confidences, correct, target_accuracy=0.95):
    """Самый НИЗКИЙ порог t из значений confidences, при котором точность на тикетах
    с confidence >= t не ниже target_accuracy. -> (t, coverage = доля авто-тикетов).
    Если такого порога нет -> (None, 0.0)."""
    raise NotImplementedError
```

## 3. Тесты test\_[decode.py](http://decode.py)

Прочитай тесты прежде, чем писать код: тест — это спецификация. Логиты тикета те же, что в уроке 19 («Деньги списались, а заказ SO/2026/0412 всё ещё не подтверждён»), так что числа ты уже видел.

```py
import math

import numpy as np
import pytest

from decode import (SamplingParams, apply_logit_bias, apply_penalties, choose_threshold,
                    classify, decode_step, generate, label_probs, log_softmax, min_p_filter,
                    parse_top_logprobs, process_logits, sequence_stats, softmax, top_k_filter,
                    top_p_filter)

# Тикет из урока 19: «Деньги списались, а заказ SO/2026/0412 всё ещё не подтверждён»
TOKS = [" Оплата", " Доставка", " Возврат", " Счёт", " Другое", "\n"]
LOGITS = np.array([3.2, 2.1, 1.6, 1.0, 0.4, -1.0])

def n_alive(x):
    return int(np.isfinite(x).sum())

# ---------- Часть 1 ----------

def test_log_softmax_matches_log_of_softmax():
    assert np.allclose(log_softmax(LOGITS), np.log(softmax(LOGITS)))

def test_log_softmax_no_overflow():
    out = log_softmax(np.array([1000.0, 999.0]))
    assert np.all(np.isfinite(out))
    assert np.allclose(out, [-0.31326, -1.31326], atol=1e-5)

# ---------- Часть 2 ----------

def test_openai_penalties_flip_the_leader():
    out = apply_penalties(LOGITS, [0, 0, 0, 3], frequency_penalty=0.5, presence_penalty=0.5)
    assert np.allclose(out, [1.2, 2.1, 1.6, 0.0, 0.4, -1.0])
    assert int(np.argmax(out)) == 1                      # « Доставка» вместо « Оплата»

def test_penalties_do_not_mutate_input():
    x = LOGITS.copy()
    apply_penalties(x, [0, 1], frequency_penalty=1.0, repetition_penalty=1.5)
    apply_logit_bias(x, {0: -100})
    assert np.array_equal(x, LOGITS)

def test_repetition_penalty_respects_sign():
    out = apply_penalties(np.array([2.0, -1.0, 0.5]), [0, 1, 1], repetition_penalty=2.0)
    assert np.allclose(out, [1.0, -2.0, 0.5])            # повтор считается один раз

def test_no_generated_tokens_means_no_change():
    out = apply_penalties(LOGITS, [], 2.0, 2.0, 2.0)
    assert np.array_equal(out, LOGITS)

def test_logit_bias_bans_tokens():
    p = softmax(apply_logit_bias(LOGITS, {3: -100, 5: -100}))
    assert np.allclose(p, [0.627, 0.209, 0.127, 0.0, 0.038, 0.0], atol=1e-3)

# ---------- Часть 3 ----------

def test_top_k():
    out = top_k_filter(LOGITS, 2)
    assert n_alive(out) == 2 and np.isfinite(out[:2]).all()
    assert np.array_equal(top_k_filter(LOGITS, 0), LOGITS)

@pytest.mark.parametrize("T, alive", [(0.2, 1), (0.7, 3), (1.0, 4), (1.5, 4)])
def test_top_p_is_applied_after_temperature(T, alive):
    assert n_alive(process_logits(LOGITS, [], SamplingParams(temperature=T, top_p=0.9))) == alive

def test_top_p_keeps_at_least_one_token():
    out = top_p_filter(LOGITS, 1e-6)
    assert n_alive(out) == 1 and np.isfinite(out[0])

def test_min_p():
    out = min_p_filter(LOGITS, 0.1)                       # порог 0.1 * 0.581 = 0.058
    assert n_alive(out) == 4 and np.isinf(out[4])

# ---------- Часть 4 ----------

def test_greedy_ignores_rng():
    sp = SamplingParams(temperature=0)
    assert {decode_step(LOGITS, [], sp, np.random.default_rng(s)) for s in range(20)} == {0}

def test_greedy_still_sees_penalties():
    sp = SamplingParams(temperature=0, frequency_penalty=0.5, presence_penalty=0.5)
    assert decode_step(LOGITS, [0, 0, 0, 3], sp, np.random.default_rng(0)) == 1

def test_sampling_matches_softmax():
    rng, sp = np.random.default_rng(0), SamplingParams(temperature=1.0)
    draws = np.array([decode_step(LOGITS, [], sp, rng) for _ in range(20_000)])
    assert abs((draws == 0).mean() - 0.581) < 0.02

def test_banned_token_is_never_sampled():
    rng, sp = np.random.default_rng(1), SamplingParams(temperature=1.5, logit_bias={0: -100})
    assert all(decode_step(LOGITS, [], sp, rng) != 0 for _ in range(2_000))

# ---------- Часть 5 ----------

VOCAB = ["<eos>", " Заказ", " SO/2026/0412", " подтверждён", ".", "\n", " Спасибо", "<bos>"]
CHAIN = {7: 1, 1: 2, 2: 3, 3: 4, 4: 5, 5: 6, 6: 0}

def toy_model(ids):
    logits = np.zeros(len(VOCAB))
    logits[CHAIN[ids[-1]]] = 5.0
    return logits

def run(**kw):
    sp = SamplingParams(temperature=0, **kw)
    return generate(toy_model, [7], VOCAB, sp, eos_id=0, rng=np.random.default_rng(0))

def test_generate_stops_at_eos():
    out = run(max_tokens=16)
    assert out["finish_reason"] == "stop"
    assert out["tokens"] == [1, 2, 3, 4, 5, 6]            # EOS в ответ не входит
    assert out["text"] == " Заказ SO/2026/0412 подтверждён.\n Спасибо"

def test_generate_length():
    out = run(max_tokens=3)
    assert out["finish_reason"] == "length"
    assert out["text"] == " Заказ SO/2026/0412 подтверждён"

def test_generate_stop_string_is_cut():
    out = run(max_tokens=16, stop=["\n"])
    assert out["finish_reason"] == "stop"
    assert out["text"] == " Заказ SO/2026/0412 подтверждён."

def test_generate_logprobs_come_from_raw_logits():
    out = run(max_tokens=16)
    expected = 5.0 - math.log(math.exp(5.0) + 7)           # одинаково для каждого шага
    assert len(out["logprobs"]) == 6
    assert np.allclose(out["logprobs"], expected)

# ---------- Часть 6 ----------

def top(token, lp):
    return {"token": token, "logprob": lp}

RESPONSE = {"choices": [{"logprobs": {"content": [{
    "token": " Оплата", "logprob": -0.9,
    "top_logprobs": [top(" Оплата", -0.9), top("Оплата", -1.6), top(" Доставка", -1.8),
                     top(" оплата.", -2.5), top(" Возврат", -3.2)]}]}}]}
LABELS = ["Оплата", "Доставка", "Возврат", "Счёт", "Другое"]

def test_parse_top_logprobs():
    top5 = parse_top_logprobs(RESPONSE)
    assert len(top5) == 5 and top5["Оплата"] == -1.6

def test_label_probs_sums_spelling_variants():
    p = label_probs(parse_top_logprobs(RESPONSE), LABELS)
    assert p["Оплата"] == pytest.approx(math.exp(-0.9) + math.exp(-1.6) + math.exp(-2.5))
    assert p["Доставка"] == pytest.approx(math.exp(-1.8))
    assert p["Счёт"] == 0.0

@pytest.mark.parametrize("threshold, route", [(0.8, "human"), (0.6, "auto")])
def test_classify_routes_by_threshold(threshold, route):
    out = classify(RESPONSE, LABELS, threshold)
    assert out["label"] == "Оплата" and out["route"] == route
    assert out["confidence"] == pytest.approx(0.6906, abs=1e-4)

def test_sequence_stats():
    s = sequence_stats([-0.01, -0.05, -0.30, -2.30, -0.02])
    assert s["sum"] == pytest.approx(-2.68)
    assert s["perplexity"] == pytest.approx(1.709, abs=1e-3)
    assert s["risky"] == [3]                               # p = 0.10 < 0.2

# ---------- Часть 7 ----------

CONF = [0.95, 0.91, 0.88, 0.83, 0.79, 0.72, 0.65, 0.55]
OK = [1, 1, 1, 1, 0, 1, 0, 0]

@pytest.mark.parametrize("target, thr, coverage", [(0.95, 0.83, 0.5), (0.8, 0.72, 0.75)])
def test_choose_threshold(target, thr, coverage):
    t, cov = choose_threshold(CONF, OK, target)
    assert t == pytest.approx(thr) and cov == pytest.approx(coverage)

def test_choose_threshold_impossible():
    assert choose_threshold([0.9, 0.8], [0, 0], 0.95) == (None, 0.0)
```

## 4. Часть 1: log\_softmax

Logprobs, которые возвращает API, — это `ln p`. Наивно `np.log(softmax(x))` ломается: если вероятность токена меньше примерно 1e-308, softmax даёт ровно 0, а логарифм нуля — `-inf`. У словаря на 150 тысяч токенов такие хвосты обычны. Решение — не вычислять p вообще:

`log_softmax(x) = x − m − log(Σ exp(x − m))`, где `m = max(x)`.

Это тот же трюк со сдвигом на максимум, что в устойчивом softmax из урока 04, только в логарифмах. Тест `test_log_softmax_no_overflow` подаёт `[1000, 999]`: `np.exp(1000)` — это `inf`, а правильный ответ `[-0.31326, -1.31326]`.

## 5. Часть 2: штрафы и logit\_bias

Две разные школы, обе нужно знать:

- **Hugging Face / vLLM** `repetition_penalty` (1.0 = выключено): для каждого уже встречавшегося токена положительный логит делится на r, отрицательный — умножается. Почему не просто «делить»? Деление отрицательного логита на r > 1 приблизит его к нулю, то есть **повысит** вероятность — обратный эффект. Число повторов не важно: штраф один раз.
- **OpenAI** `frequency_penalty` и `presence_penalty` (−2…2): `logit -= count · freq + (count > 0) · pres`. Здесь число повторов важно.

Счётчики удобно получить одной строкой: `np.bincount(generated, minlength=V)`. Тест `test_openai_penalties_flip_the_leader` воспроизводит пример из урока 19: «Оплата» уже трижды была в ответе, и с штрафами 0.5 лидером становится «Доставка».

::: warning
**Не меняй входной массив.** `logits -= ...` внутри функции молча испортит логиты вызывающего кода (массивы NumPy передаются по ссылке, как recordset в Odoo). Первая строка каждой функции — `out = np.array(logits, dtype=np.float64, copy=True)`. Это проверяет `test_penalties_do_not_mutate_input`.
:::

`logit_bias` — словарь `{token_id: число}`; просто прибавить к нужным позициям.

## 6. Часть 3: top-k, top-p, min-p

Все три фильтра работают одинаково: решают, какие токены выжили, а остальным ставят `-np.inf`. После softmax у них будет вероятность ровно 0, а оставшиеся автоматически перенормируются.

- **top\_k**: найди k-й по величине логит (`np.sort(x)[-k]`) и обнули всё, что меньше. При равных значениях может выжить больше k — для нас это допустимо.
- **top\_p** (nucleus): посчитай вероятности, отсортируй по убыванию (`np.argsort(-p, kind="stable")`), возьми накопленную сумму и оставь минимальный префикс, сумма которого ≥ p. Номер последнего нужного токена даёт `np.searchsorted(cum, p)`, оставляешь на один больше. Пример при T=1: накопленные суммы 0.581, 0.774, 0.891, 0.955 → при p=0.9 нужно 4 токена (0.891 ещё меньше 0.9).
- **min\_p**: оставить токены с `p ≥ min_p · p_max`. При T=1 и `min_p=0.1` порог 0.058, «Другое» (0.035) отсекается.

::: note
Параметризованный тест `test_top_p_is_applied_after_temperature` проверяет таблицу из урока 19: при `top_p=0.9` выживает 1, 3, 4, 4 токена при T = 0.2, 0.7, 1.0, 1.5. Он идёт через `process_logits`, то есть проверяет и твой фильтр, и порядок шагов.
:::

## 7. Часть 4: один шаг

`decode_step` — три строки: прогнать логиты через `process_logits`; если `temperature == 0`, вернуть `argmax`; иначе `rng.choice(V, p=softmax(x))`. Генератор случайных чисел `rng` передаём явно (`np.random.default_rng(seed)`), а не используем глобальный `np.random`: так тесты воспроизводимы, а в сервере у каждого запроса свой seed. Обрати внимание на `test_greedy_still_sees_penalties`: greedy не означает «без обработки» — штрафы и bias применяются и при T=0.

## 8. Часть 5: цикл генерации и finish\_reason

`generate` — это то, что делает сервер на каждый запрос. Модель здесь игрушечная: функция `next_logits(ids)` возвращает логиты следующего токена (в тестах `toy_model` детерминированно выдаёт цепочку « Заказ SO/2026/0412 подтверждён.\\n Спасибо\<eos>»). Алгоритм:

1. Пока новых токенов меньше `max_tokens`: получить сырые логиты, выбрать токен через `decode_step` (штрафы — только по **новым** токенам).
2. Если это EOS — вернуть `finish_reason="stop"`; сам EOS в ответ не входит.
3. Иначе дописать токен в `ids` и в ответ, сохранить `log_softmax(raw)[tid]`, дописать его текст.
4. Если в тексте появилась стоп-строка — обрезать текст до её первого вхождения и вернуть `"stop"`.
5. Вышли из цикла по лимиту — `"length"`.

Два продакшен-нюанса, которые проверяют тесты:

- **Стоп-строку ищем в тексте, а не в токенах.** Строка `"\n"` может оказаться внутри токена вместе с другими символами, а длинная стоп-строка — растянуться на два токена. Поэтому сервер склеивает текст и проверяет его. И стоп-строка в ответ не попадает.
- **Logprobs — по сырым логитам.** Мы возвращаем вероятность выбранного токена по исходному распределению модели, а не после temperature и фильтров (так по умолчанию делает vLLM). Иначе при T=0.2 почти любой токен выглядел бы «уверенным» на 99%, и уверенность зависела бы от параметров запроса, а не от модели. Тест `test_generate_logprobs_come_from_raw_logits` проверяет это при T=0.

::: warning
`finish_reason="length"` в продакшене — тревожный сигнал: ответ обрезан, JSON не закрыт, номер счёта недописан. Код вокруг LLM должен проверять это поле, а не только парсить текст.
:::

## 9. Часть 6: классификатор тикетов на logprobs

Мы спрашиваем модель категорию тикета с `max_tokens=1`, `logprobs=True`, `top_logprobs=5` и получаем ответ в формате Chat Completions. Минимальный кусок, который нам нужен (это словарь `RESPONSE` в тестах):

```json
{"choices": [{"logprobs": {"content": [{
  "token": " Оплата", "logprob": -0.9,
  "top_logprobs": [
    {"token": " Оплата",   "logprob": -0.9},
    {"token": "Оплата",    "logprob": -1.6},
    {"token": " Доставка", "logprob": -1.8},
    {"token": " оплата.",  "logprob": -2.5},
    {"token": " Возврат",  "logprob": -3.2}]}]}}]}
```

Шаги:

1. `parse_top_logprobs` — достать словарь `{token: logprob}` для первого токена ответа.
2. `label_probs` — для каждого токена посчитать `norm_label(token)`, найти совпадающую метку и прибавить `exp(logprob)`. Три варианта «оплаты» дают 0.407 + 0.202 + 0.082 = **0.691**. Если брать только лучший токен, уверенность занижена почти в 1.7 раза, и порог будет срабатывать неправильно.
3. `classify` — метка с максимальной вероятностью, `route="auto"` при уверенности ≥ порога, иначе `"human"`. С порогом 0.8 этот тикет уходит человеку, с 0.6 — обрабатывается автоматически.

`sequence_stats` — то же для целого ответа: сумма logprobs, среднее, perplexity `= exp(-среднее)` и индексы «рискованных» токенов с `p < 0.2`. Пример из урока 19 даёт perplexity 1.709 и рискованный токен №3. В Odoo такие токены можно подсветить в черновике ответа или не записывать извлечённое поле сразу в `account.move`, а отправить на проверку.

## 10. Часть 7: порог по размеченным данным

Откуда брать 0.8? Не «на глаз». Берём размеченные тикеты (уверенность модели и правильно ли она ответила) и ищем **самый низкий** порог, при котором точность среди авто-тикетов не ниже цели. Чем ниже порог, тем больше тикетов обрабатывается без людей (coverage), поэтому нужен самый низкий из подходящих.

Алгоритм: перебрать кандидатов `t` из уникальных значений уверенности по возрастанию; для каждого взять тикеты с `conf ≥ t` и посчитать долю правильных; первый, где доля ≥ цели, — ответ. Ответ вида `(t, coverage)`. На данных из теста: цель 95% → порог 0.83, автоматически 50% тикетов; цель 80% → 0.72 и 75%.

## 11. Эксперимент

Создай `experiment.py` рядом с `decode.py`:

```py
import numpy as np

from decode import SamplingParams, apply_penalties, choose_threshold, decode_step, softmax

TOKS = ["Оплата", "Доставка", "Возврат", "Счёт", "Другое", "\n"]
LOGITS = np.array([3.2, 2.1, 1.6, 1.0, 0.4, -1.0])
N = 10_000

print("1) Один и тот же тикет, 10 000 запросов: доля ответов НЕ «Оплата»")
for T in (0.0, 0.2, 0.7, 1.0):
    rng = np.random.default_rng(2026)
    sp = SamplingParams(temperature=T)
    draws = np.array([decode_step(LOGITS, [], sp, rng) for _ in range(N)])
    print(f"   T={T:<4} не «Оплата»: {(draws != 0).mean():6.2%}   разных меток: {len(set(draws))}")

print("2) frequency_penalty в классификаторе (в истории уже 3 раза «Оплата», 1 раз «Счёт»)")
for fp in (0.0, 0.2, 0.4, 0.6):
    out = apply_penalties(LOGITS, [0, 0, 0, 3], frequency_penalty=fp)
    print(f"   freq={fp}: лидер {TOKS[int(np.argmax(out))]:<9} p={softmax(out).max():.3f}")

print("3) Порог по размеченным тикетам")
conf = [0.95, 0.91, 0.88, 0.83, 0.79, 0.72, 0.65, 0.55]
ok = [1, 1, 1, 1, 0, 1, 0, 0]
for target in (0.95, 0.8, 0.6):
    t, cov = choose_threshold(conf, ok, target)
    print(f"   точность >= {target:.0%}: порог {t}, автоматически {cov:.0%} тикетов")
```

Мой вывод (NumPy 2.5, Python 3.13). У тебя должно совпасть до цифры, потому что seed фиксирован:

```txt
1) Один и тот же тикет, 10 000 запросов: доля ответов НЕ «Оплата»
   T=0.0  не «Оплата»:  0.00%   разных меток: 1
   T=0.2  не «Оплата»:  0.51%   разных меток: 3
   T=0.7  не «Оплата»: 27.52%   разных меток: 6
   T=1.0  не «Оплата»: 42.69%   разных меток: 6
2) frequency_penalty в классификаторе (в истории уже 3 раза «Оплата», 1 раз «Счёт»)
   freq=0.0: лидер Оплата    p=0.581
   freq=0.2: лидер Оплата    p=0.439
   freq=0.4: лидер Доставка  p=0.338
   freq=0.6: лидер Доставка  p=0.398
3) Порог по размеченным тикетам
   точность >= 95%: порог 0.83, автоматически 50% тикетов
   точность >= 80%: порог 0.72, автоматически 75% тикетов
   точность >= 60%: порог 0.55, автоматически 100% тикетов
```

Если цифры в пункте 1 немного отличаются, а тесты зелёные, скорее всего, ты вызываешь `rng` иначе (например, `rng.random()` и свой поиск по cumsum). Это не ошибка, но разберись почему: так ты поймёшь, почему «тот же seed» на разных версиях движка не даёт тот же ответ.

Выводы: при T=1 почти каждый второй одинаковый тикет получает другую категорию, при T=0.2 — каждый двухсотый, и даже это для классификатора лишнее. А `frequency_penalty=0.4`, скопированный из настроек «чата», переворачивает ответ, если в контексте (например, в истории переписки по тикету) метка уже встречалась.

## 12. Подсказки

<details>
<summary>Подсказка: log\_softmax</summary>

```py
x = np.asarray(x, dtype=np.float64)
m = x.max(axis=-1, keepdims=True)
return x - m - np.log(np.exp(x - m).sum(axis=-1, keepdims=True))
```

</details>

<details>
<summary>Подсказка: apply\_penalties</summary>

```py
out = np.array(logits, dtype=np.float64, copy=True)
if len(generated) == 0:
    return out
counts = np.bincount(np.asarray(generated), minlength=out.shape[-1])
seen = counts > 0
# repetition_penalty: np.where(out[seen] > 0, out[seen] / r, out[seen] * r)
out -= counts * frequency_penalty + seen * presence_penalty
```

</details>

<details>
<summary>Подсказка: top\_p\_filter оставляет на один токен меньше или больше</summary>

```py
probs = softmax(out)
order = np.argsort(-probs, kind="stable")
cum = np.cumsum(probs[order])
n_keep = int(np.searchsorted(cum, p) + 1)   # индекс первого cum >= p, плюс 1
out[order[n_keep:]] = -np.inf
```

Проверь на T=1: `cum = [0.581, 0.774, 0.891, 0.955, 0.990, 1.0]`, `searchsorted(cum, 0.9) = 3`, оставляем 4. Типичная ошибка — `cum <= p`: тогда выживает 3, и мы теряем токен, который как раз «добирает» сумму до p.

</details>

<details>
<summary>Подсказка: generate — стоп-строка</summary>

```py
hits = [text.find(s) for s in sp.stop if s and s in text]
if hits:
    return {"tokens": new, "text": text[:min(hits)],
            "finish_reason": "stop", "logprobs": lps}
```

</details>

<details>
<summary>Подсказка: choose\_threshold</summary>

```py
c = np.asarray(confidences, dtype=np.float64)
ok = np.asarray(correct, dtype=bool)
for t in np.sort(np.unique(c)):
    sel = c >= t
    if ok[sel].mean() >= target_accuracy:
        return float(t), float(sel.mean())
return None, 0.0
```

</details>

## 13. Бонус (по желанию, 15 минут): настоящий API

Если у тебя есть ключ OpenAI (или любой OpenAI-совместимый сервер с поддержкой logprobs, например vLLM), проверь классификатор на живой модели. `response.model_dump()` возвращает словарь той же формы, что `RESPONSE`, поэтому твой `classify` работает без изменений:

```py
from openai import OpenAI
from decode import classify

LABELS = ["Оплата", "Доставка", "Возврат", "Счёт", "Другое"]
client = OpenAI()
resp = client.chat.completions.create(
    model="gpt-4o-mini",
    messages=[
        {"role": "system", "content": "Ответь одним словом — категорией тикета: " + ", ".join(LABELS)},
        {"role": "user", "content": "Деньги списались, а заказ SO/2026/0412 всё ещё не подтверждён"},
    ],
    temperature=0, max_tokens=1, logprobs=True, top_logprobs=5,
)
print(classify(resp.model_dump(), LABELS, threshold=0.8))
```

Попробуй 5–10 своих формулировок тикетов, включая неоднозначные («пришёл не тот товар, верните деньги»). Посмотри, какие токены попадают в top-5: часто это первый кусок слова («Воз», «Дост»), а не слово целиком — тогда `norm_label` их не узнаёт. Это и есть проблема многотокенных меток из урока 19; как её решают через коды меток и structured output, разберём в модуле 2.

## 14. Вопросы

Отвечай своими словами, по 2–5 предложений.

1. В `process_logits` temperature применяется до top-p. Что изменилось бы в таблице из теста `test_top_p_is_applied_after_temperature`, если поменять порядок? Какой из вариантов делает temperature «бесполезной» для отсечения хвоста?
2. Почему `generate` возвращает logprobs по сырым логитам? Приведи пример, когда logprobs после обработки ввели бы в заблуждение систему маршрутизации тикетов.
3. В `classify` мы не делим вероятность лучшей метки на сумму вероятностей всех меток. Что означает «остаток» `1 − Σ p(меток)` и почему нормировка завысила бы уверенность? Когда она всё же разумна?
4. Порог в части 7 мы подобрали на 8 тикетах. Чем это опасно и сколько примеров ты собрал бы для Helpdesk в своей компании? Как бы ты проверял порог после запуска (что логировать)?
5. По пункту 2 эксперимента: коллега жалуется, что «после обновления промпта модель стала путать Оплату и Доставку». В промпт добавили историю переписки по тикету. Как ты проверишь гипотезу, что виноват `frequency_penalty`, и как исправишь?

## Что дальше

[Закрепление и финал модуля 1](/directions/llm/lessons/decoding-logprobs-interview/): вопросы в стиле собеседования по декодированию и logprobs плюс обзор того, как модели обучают (pretraining → SFT → RLHF/DPO). Дальше — [модуль 2: API, промптинг и structured output](/directions/llm/lessons/openai-anthropic-api-basics/).

Удачной практики!  

## Конспект урока (PDF)

Рукописный конспект: конвейер декодирования и классификатор на logprobs
</pdf>
