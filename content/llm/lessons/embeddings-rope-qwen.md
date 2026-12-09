---
title: 'Практика: эмбеддинги, позиции и RoPE на NumPy + настоящая Qwen'
slug: embeddings-rope-qwen
direction: llm
module: how-llms-work
order: 50
level: basic
kind: practice
est_minutes: 60
summary: 'Практика: эмбеддинг-слой, позиционные кодирования и RoPE на NumPy с тестами, затем сверка с таблицей эмбеддингов настоящей Qwen2.5-0.5B.'
outcomes:
- Эмбеддинг-слой и расчёт веса таблицы
- 'Мешок токенов: где теряется порядок'
- Абсолютные позиции, RoPE и RoPE scaling в коде
- Проверка свойств RoPE тестами и сверка с настоящей Qwen
prerequisites: []
tags:
- llm
- embeddings
- rope
- numpy
- pytest
- practice
applies_to: []
sources: []
status: published
updated: 2026-12-09
lang: ru
---

*Практика · около 1,5 часа · Python 3.10+, NumPy, pytest; для части 5 — PyTorch и transformers из урока 08*

В [уроке 13](/directions/llm/lessons/embeddings-positional-encoding/) мы разобрали, что эмбеддинг-слой — это таблица `V × D`, что attention без позиций видит «мешок токенов», и что современные модели кодируют порядок поворотом (RoPE). В этом уроке всё это нужно написать руками на NumPy и проверить тестами. А в конце заглянуть в настоящую Qwen2.5-0.5B: посчитать её словарь своей функцией и проверить, что вход и выход у неё — одна и та же таблица.

::: note
**Что получится в конце:** папка `llm-embed/` с модулем `pos.py` и тестами `test_pos.py`. Цель — **15 passed**. Плюс вывод `experiment.py`, заполненная таблица по настоящей Qwen и ответы на 5 вопросов.
:::

## 0. План на полтора часа

| Шаг | Что делаешь | Время |
| --- | --- | --- |
| 1 | Окружение и заготовка | 5 мин |
| 2 | Часть 1: таблица эмбеддингов и её вес | 10 мин |
| 3 | Часть 2: attention и mean pooling — мешок токенов | 15 мин |
| 4 | Часть 3: синусоидальные и обучаемые позиции | 15 мин |
| 5 | Часть 4: RoPE и RoPE scaling | 25 мин |
| 6 | Часть 5: настоящая Qwen2.5-0.5B | 15 мин |
| 7 | Эксперимент и вопросы | 10 мин |

Застрял на функции дольше 10 минут — открой подсказки в разделе 10. Смысл задания в том, чтобы руками почувствовать, где теряется порядок и почему поворот его возвращает, а не в борьбе с индексами NumPy.

## 1. Подготовка

```bash
mkdir llm-embed && cd llm-embed
python3 -m venv .venv && source .venv/bin/activate
pip install numpy pytest
```

Для части 5 нужен PyTorch и transformers. Если окружение из урока 08 живо, запускай часть 5 в нём. Если нет: `pip install torch transformers` (CPU-версии хватит).

```text
llm-embed/
├── pos.py          # части 1–4 — пишешь ты
├── test_pos.py     # тесты — копируешь как есть
├── experiment.py   # раздел 7 — копируешь как есть
└── real_qwen.py    # часть 5 — копируешь как есть
```

## 2. Заготовка pos.py

Скопируй как есть и заменяй `raise NotImplementedError` на код. `softmax_rows` уже написан: это устойчивый softmax из уроков 04–06, в этом уроке он не главный.

```python
import numpy as np

# ---------- Часть 1. Таблица эмбеддингов ----------

def one_hot(ids, V):
    """ids: список/массив длины T -> матрица (T, V) из 0 и 1."""
    raise NotImplementedError

def lookup(E, ids):
    """E: (V, D), ids: (T,) или (B, T) -> (T, D) или (B, T, D)."""
    raise NotImplementedError

def embedding_params(V, D, tied=True):
    """Параметры словаря: входная таблица + lm_head (если не tied)."""
    raise NotImplementedError

def size_mb(n_params, bytes_per_param=2):
    """Размер в МБ (1 МБ = 10**6 байт), bf16 = 2 байта."""
    raise NotImplementedError

# ---------- Часть 2. Мешок токенов ----------

def softmax_rows(S):
    """Устойчивый softmax по последней оси (урок 06)."""
    S = S - S.max(axis=-1, keepdims=True)
    W = np.exp(S)
    return W / W.sum(axis=-1, keepdims=True)

def attn_simple(X):
    """Упрощённое self-attention без проекций: softmax(X X^T / sqrt(D)) X."""
    raise NotImplementedError

def mean_pool(X, mask=None):
    """X: (T, D), mask: (T,) из 0/1 или None -> (D,). Паддинг не учитывать."""
    raise NotImplementedError

# ---------- Часть 3. Абсолютные позиции ----------

def sinusoidal(T, D, base=10000.0):
    """(T, D): чётные столбцы sin, нечётные cos, угол = pos / base**(2i/D)."""
    raise NotImplementedError

def add_learned_positions(X, P):
    """X: (T, D), P: (max_len, D). Как wpe в GPT-2: T > max_len -> ValueError."""
    raise NotImplementedError

# ---------- Часть 4. RoPE ----------

def rope(X, positions, base=10000.0):
    """X: (T, D), D чётное; positions: (T,).
    Пары (0,1), (2,3), ... поворачиваются на угол pos * base**(-2i/D)."""
    raise NotImplementedError

def scaled_positions(positions, factor):
    """Position Interpolation: сжать позиции в factor раз."""
    raise NotImplementedError
```

## 3. Тесты test_pos.py

Скопируй без изменений. Запуск: `pytest -q`. На пустой заготовке будет **15 failed**, это нормально. Двигайся сверху вниз: тесты идут в том же порядке, что части.

```python
import numpy as np
import pytest

from pos import (one_hot, lookup, embedding_params, size_mb, attn_simple,
                 mean_pool, sinusoidal, add_learned_positions, rope,
                 scaled_positions)

E = np.array([
    [0.0, 0.0, 0.0, 0.0],   # 0 <pad>
    [0.9, 0.1, 0.0, 0.3],   # 1 клиент
    [0.0, 0.8, 0.5, 0.0],   # 2 отменил
    [0.2, 0.0, 0.9, 0.4],   # 3 заказ
    [0.1, 0.0, 0.7, 0.6],   # 4 склад
])
A = [1, 2, 3]   # клиент отменил заказ
B = [3, 2, 1]   # заказ отменил клиент

# --- Часть 1 ---
def test_one_hot_equals_lookup():
    assert np.allclose(one_hot(A, 5) @ E, lookup(E, A))

def test_lookup_batch_shape():
    E2 = np.random.default_rng(0).normal(size=(50, 8))
    ids = np.random.default_rng(1).integers(0, 50, size=(2, 10))
    out = lookup(E2, ids)
    assert out.shape == (2, 10, 8)
    assert np.array_equal(out[1, 3], E2[ids[1, 3]])

def test_params_qwen_tied():
    n = embedding_params(151936, 896, tied=True)
    assert n == 136_134_656
    assert round(size_mb(n)) == 272

def test_params_llama_untied():
    assert embedding_params(128256, 4096, tied=False) == 1_050_673_152

# --- Часть 2 ---
def test_attn_permutation_equivariant():
    X = np.random.default_rng(2).normal(size=(6, 4))
    perm = np.array([3, 0, 5, 1, 4, 2])
    assert np.allclose(attn_simple(X[perm]), attn_simple(X)[perm])

def test_attn_does_not_see_order():
    # «клиент» стоит на 0-м месте в A и на 2-м в B
    assert np.allclose(attn_simple(lookup(E, A))[0], attn_simple(lookup(E, B))[2])

def test_mean_pool_is_bag_of_tokens():
    assert np.allclose(mean_pool(lookup(E, A)), mean_pool(lookup(E, B)))

def test_mean_pool_ignores_padding():
    X = lookup(E, [1, 2, 3, 0, 0])
    got = mean_pool(X, mask=[1, 1, 1, 0, 0])
    assert np.allclose(got, lookup(E, A).mean(axis=0))

# --- Часть 3 ---
def test_sinusoidal_values():
    P = sinusoidal(3, 4)
    assert P.shape == (3, 4)
    assert np.allclose(P[0], [0, 1, 0, 1])
    assert np.allclose(P[1], [0.84, 0.54, 0.01, 1.00], atol=0.01)

def test_positions_break_symmetry():
    P = sinusoidal(3, 4)
    ha = attn_simple(lookup(E, A) + P)[0]
    hb = attn_simple(lookup(E, B) + P)[2]
    assert not np.allclose(ha, hb)

def test_learned_positions_ceiling():
    P = np.zeros((1024, 8))
    assert add_learned_positions(np.ones((1024, 8)), P).shape == (1024, 8)
    with pytest.raises(ValueError):
        add_learned_positions(np.ones((1025, 8)), P)

# --- Часть 4 ---
def test_rope_d2_is_rotation():
    q = np.array([[1.0, 0.5]])
    c, s = np.cos(2.0), np.sin(2.0)          # D=2 -> скорость 1 рад/позицию
    assert np.allclose(rope(q, [2]), [[c * 1 - s * 0.5, s * 1 + c * 0.5]])

def test_rope_pos0_and_norm():
    X = np.random.default_rng(3).normal(size=(5, 8))
    assert np.allclose(rope(X, [0] * 5), X)
    Y = rope(X, np.arange(5) * 37)
    assert np.allclose(np.linalg.norm(Y, axis=1), np.linalg.norm(X, axis=1))

def test_rope_only_relative_position_matters():
    rng = np.random.default_rng(4)
    q, k = rng.normal(size=(1, 8)), rng.normal(size=(1, 8))
    dots = [(rope(q, [m]) @ rope(k, [m + 3]).T).item() for m in (2, 10, 100, 5000)]
    assert np.allclose(dots, dots[0])
    other = (rope(q, [2]) @ rope(k, [3]).T).item()
    assert not np.isclose(other, dots[0])

def test_rope_scaling_maps_long_to_known():
    q = np.random.default_rng(5).normal(size=(1, 8))
    far = rope(q, scaled_positions([32000], factor=4))
    assert np.allclose(far, rope(q, [8000]))
```

::: note
Тестовая таблица `E` — та же игрушечная таблица из урока 13: `<pad>`, «клиент», «отменил», «заказ», «склад». `A` = «клиент отменил заказ», `B` = «заказ отменил клиент». Одни и те же токены, разный порядок — ровно то, что модель должна уметь различать.
:::

## 4. Часть 1. Таблица эмбеддингов и её вес

Четыре маленькие функции. Они нужны, чтобы закрепить две мысли из урока 13.

1. **`one_hot(ids, V)`** — матрица `(T, V)`: в строке t стоит 1 на месте `ids[t]`, остальное нули. Тест проверяет, что `one_hot(ids, V) @ E` даёт то же, что `E[ids]`. Это та самая «математическая запись» lookup, которую никто так не считает.
2. **`lookup(E, ids)`** — одна строка кода. Важно, чтобы работало и для `(T,)`, и для батча `(B, T)`. Fancy indexing NumPy делает это сам: форма результата = форма `ids` + `(D,)`.
3. **`embedding_params(V, D, tied)`** — сколько параметров уходит на словарь. При `tied=True` вход и `lm_head` — одна таблица, при `False` — две.
4. **`size_mb(n, bytes_per_param=2)`** — вес в мегабайтах (десятичных, 1 МБ = 10⁶ байт, как в карточках моделей).

Тесты ждут числа из урока 13: Qwen2.5-0.5B — 136 134 656 параметров ≈ 272 МБ в bf16; Llama 3.1 8B (две таблицы, `tie_word_embeddings: false`) — 1 050 673 152.

::: note
Где это пригодится в работе: когда выбираешь модель для self-hosting (модуль 7), первая оценка памяти — «параметры × байты». Для маленьких моделей словарь — заметная часть этой суммы, и её легко посчитать из `config.json` ещё до скачивания весов.
:::

## 5. Часть 2. Мешок токенов: где теряется порядок

**`attn_simple(X)`** — упрощённое self-attention без обучаемых проекций, как в уроке 13:

```text
S   = X @ X.T / sqrt(D)      # (T, T): «похожесть» каждого токена на каждый
W   = softmax по строкам S   # (T, T): веса, сумма строки = 1
out = W @ X                  # (T, D): каждый токен = взвешенное среднее всех
```

**`mean_pool(X, mask=None)`** — среднее по токенам. С маской — среднее только по тем позициям, где маска 1. Это тот же `masked_mean` из [08 · Модуль 0 · Практика: PyTorch в ноутбуке — формы, классификатор с маской и сэмплер на тензорах](/directions/llm/lessons/pytorch-notebook/), только на NumPy и для одного примера.

Что проверяют тесты:

- `test_attn_permutation_equivariant`: переставил строки на входе — получил те же строки, переставленные так же, на выходе. Это и есть «attention работает с множеством, а не с последовательностью».
- `test_attn_does_not_see_order`: вектор «клиента» в A и в B одинаковый — модель не знает, кто кого отменил.
- `test_mean_pool_is_bag_of_tokens`: среднее по A и по B совпадает. Любая сумма или среднее порядок не видит.
- `test_mean_pool_ignores_padding`: два паддинг-токена (id 0) в конце не должны тянуть среднее к нулю. Если делишь на T, а не на число единиц в маске, — тест упадёт. Это частый баг в продакшене: эмбеддинги текстов в батче начинают зависеть от длины соседнего текста.

## 6. Часть 3. Абсолютные позиции

**`sinusoidal(T, D, base=10000)`** — «часы со стрелками». Для позиции `pos` и номера пары `i = 0 … D/2 − 1` угол равен `pos / base**(2i/D)`. В чётный столбец `2i` кладём sin угла, в нечётный `2i+1` — cos. Сделай без циклов: позиции столбцом `(T, 1)`, номера пар строкой `(1, D/2)`, broadcasting даст матрицу углов `(T, D/2)`.

Тест ждёт значения из урока 13: позиция 0 = `[0, 1, 0, 1]`, позиция 1 ≈ `[0.84, 0.54, 0.01, 1.00]`.

**`add_learned_positions(X, P)`** — как `wpe` в GPT-2: прибавить первые T строк таблицы позиций. Если T больше числа строк — `ValueError`. Тест берёт `max_len = 1024`, как `n_positions` у GPT-2: 1024 токена проходят, 1025 — нет. Это и есть «окно контекста, зашитое в размер таблицы».

Тест `test_positions_break_symmetry` проверяет, что после `E + P` «клиент» в A и в B стал разным. Порядок стал виден attention.

## 7. Часть 4. RoPE и RoPE scaling

Главная функция урока. **`rope(X, positions, base=10000)`**:

1. Вектор длины D разбит на пары `(x[0], x[1]), (x[2], x[3]), …` — это D/2 «стрелок».
2. Скорость пары i: `inv_freq[i] = base ** (-2i / D)`. Пара 0 — самая быстрая (1 радиан на позицию), последняя — самая медленная.
3. Угол для токена на позиции p: `p × inv_freq[i]`.
4. Каждую пару поворачиваем на свой угол, как точку на плоскости:

```text
x0' = x0·cos(a) − x1·sin(a)
x1' = x0·sin(a) + x1·cos(a)
```

Это та же функция `rot` из урока 13, только сразу для всех пар и всех токенов. Опять без циклов: `X[:, 0::2]` — все первые числа пар, `X[:, 1::2]` — все вторые, углы — матрица `(T, D/2)`.

Что проверяют тесты:

- `test_rope_d2_is_rotation`: при D = 2 есть одна пара со скоростью 1, значит, позиция 2 = поворот на 2 радиана. Проверка, что формула поворота написана правильно (частая ошибка — перепутать знак у sin).
- `test_rope_pos0_and_norm`: позиция 0 ничего не меняет; поворот не меняет длину вектора. Позиция не «затирает» смысл токена.
- `test_rope_only_relative_position_matters`: главный тест. Скалярное произведение q на позиции m и k на позиции m + 3 одинаковое для m = 2, 10, 100 и 5000. А при разности 1 — другое. Модели всё равно, где в тикете стоит пара слов, важно только расстояние между ними.
- `test_rope_scaling_maps_long_to_known`: **`scaled_positions(positions, factor)`** — простейший RoPE scaling (Position Interpolation): делим позиции на factor. Позиция 32 000 при factor 4 поворачивается ровно как позиция 8 000, которую модель видела в обучении. Llama 3.1 с `factor: 8.0` и `original_max_position_embeddings: 8192` делает похожее, только хитрее (быстрые пары не трогает, медленные сжимает).

::: warning
Тонкость, которую спрашивают на собеседованиях. Как именно разбивать вектор на пары — договорённость. В статье RoFormer пары соседние: (0,1), (2,3)… В Hugging Face для Llama и Qwen — половинки: пара (i, i + D/2), функция `rotate_half`. Математически это одно и то же с точностью до перестановки координат, но веса, обученные с одной схемой, с другой работать не будут. Отсюда реальные баги при конвертации чекпойнтов между форматами. Бонус в разделе 11 — проверить это руками.
:::

## 8. Часть 5. Настоящая Qwen2.5-0.5B

Здесь твой `pos.py` встречается с реальной моделью. Нужен PyTorch и transformers (окружение урока 08). Модель та же, что в уроке 08, скачивать заново не придётся, если кэш Hugging Face цел.

```python
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from pos import embedding_params, size_mb

name = "Qwen/Qwen2.5-0.5B-Instruct"          # та же модель, что в уроке 08
tok = AutoTokenizer.from_pretrained(name)
model = AutoModelForCausalLM.from_pretrained(name, torch_dtype=torch.bfloat16)
cfg = model.config

W = model.get_input_embeddings().weight      # (V, D)
print("shape:", tuple(W.shape), W.dtype)
print("tied:", W.data_ptr() == model.get_output_embeddings().weight.data_ptr())
print("rope_theta:", cfg.rope_theta, "max_pos:", cfg.max_position_embeddings,
      "rope_scaling:", cfg.rope_scaling)

n = embedding_params(cfg.vocab_size, cfg.hidden_size, tied=cfg.tie_word_embeddings)
total = sum(p.numel() for p in model.parameters())   # tied-таблица считается один раз
print(f"словарь: {n:,} = {size_mb(n):.0f} МБ bf16, всего: {total:,}, доля: {n / total:.1%}")

# Косинус между эмбеддингами токенов
Wf = W.float()
Wn = Wf / Wf.norm(dim=1, keepdim=True)

def vec(word):
    ids = tok.encode(word, add_special_tokens=False)
    return Wn[ids].mean(0), [tok.decode([i]) for i in ids]

words = [" invoice", " order", " customer", " warehouse", " weather", " заказ", " счёт"]
vecs = {}
for w in words:
    v, pieces = vec(w)
    vecs[w] = v
    print(repr(w), "->", pieces)

base = " invoice"
for w in words[1:]:
    print(f"cos({base!r}, {w!r}) = {torch.dot(vecs[base], vecs[w]).item():.3f}")

# 5 ближайших соседей токена ' invoice' по всему словарю
ids = tok.encode(" invoice", add_special_tokens=False)
if len(ids) == 1:
    sims = Wn @ Wn[ids[0]]
    top = sims.topk(6).indices.tolist()[1:]
    print("соседи:", [tok.decode([i]) for i in top])
```

Запусти `python real_qwen.py` и заполни таблицу. Чисел я сюда не пишу специально: на этом box нет PyTorch, а придумывать вывод я не буду. Что ожидать по конфигу (проверял в уроке 13): форма `(151936, 896)`, `tie_word_embeddings: true`, `rope_theta: 1000000.0`.

| Что | Твой результат |
| --- | --- |
| shape и dtype таблицы |  |
| tied (одна таблица на вход и выход?) |  |
| rope_theta / max_position_embeddings / rope_scaling |  |
| словарь: параметры и МБ (твоя функция) |  |
| всего параметров и доля словаря |  |
| на сколько кусков режутся « invoice», « заказ», « счёт» |  |
| cos(« invoice», « order») и cos(« invoice», « weather») |  |
| 5 соседей « invoice» |  |

::: note
На что смотреть. Если `tied: True`, значит, `lm_head` не хранит своих весов: логит токена i — это скалярное произведение последнего скрытого вектора на строку i той же таблицы. Если в «соседях» видишь варианты того же слова (с большой буквы, без пробела, во множественном числе) — это нормально: входная таблица группирует токены по употреблению, а не по «смыслу в словаре». И помни про оговорку из урока 13: это эмбеддинги **кусков**, без контекста. Для поиска похожих тикетов они не годятся — для этого будут модели эмбеддингов текста в модуле 3.
:::

## 9. Эксперимент: где именно появляется порядок

Когда все 15 тестов зелёные, скопируй и запусти `experiment.py`. Вывод ниже — настоящий. Твой должен совпасть.

```python
import numpy as np
from pos import lookup, attn_simple, mean_pool, sinusoidal, rope

E = np.array([
    [0.0, 0.0, 0.0, 0.0],
    [0.9, 0.1, 0.0, 0.3],
    [0.0, 0.8, 0.5, 0.0],
    [0.2, 0.0, 0.9, 0.4],
    [0.1, 0.0, 0.7, 0.6],
])
A, B = [1, 2, 3], [3, 2, 1]

def cos(u, v):
    return float(u @ v / (np.linalg.norm(u) * np.linalg.norm(v)))

Xa, Xb, P = lookup(E, A), lookup(E, B), sinusoidal(3, 4)
print("1 mean(E)            ", round(cos(mean_pool(Xa), mean_pool(Xb)), 4))
print("2 mean(E+P)          ", round(cos(mean_pool(Xa + P), mean_pool(Xb + P)), 4))
print("3 mean(attn(E))      ", round(cos(mean_pool(attn_simple(Xa)), mean_pool(attn_simple(Xb))), 4))
print("4 mean(attn(E+P))    ", round(cos(mean_pool(attn_simple(Xa + P)), mean_pool(attn_simple(Xb + P))), 4))

# «Стрелки» RoPE: сколько оборотов делает самая медленная пара к позиции 32768
for D, base in [(64, 1e4), (64, 1e6)]:
    slow = base ** (-(D - 2) / D)
    print(f"5 D={D} base={base:.0e}: оборотов медленной стрелки к 32768 = {32768 * slow / (2 * np.pi):.3f}")

rng = np.random.default_rng(4)
q, k = rng.normal(size=(1, 8)), rng.normal(size=(1, 8))
for m in (2, 10, 100, 5000):
    print(f"6 q@{m} k@{m + 3}:", round((rope(q, [m]) @ rope(k, [m + 3]).T).item(), 4))
```

```text
1 mean(E)             1.0
2 mean(E+P)           1.0
3 mean(attn(E))       1.0
4 mean(attn(E+P))     0.9994
5 D=64 base=1e+04: оборотов медленной стрелки к 32768 = 0.695
5 D=64 base=1e+06: оборотов медленной стрелки к 32768 = 0.008
6 q@2 k@5: 0.4757
6 q@10 k@13: 0.4757
6 q@100 k@103: 0.4757
6 q@5000 k@5003: 0.4757
```

Строки 1–4 — косинус между «смыслом» A и B после разной обработки. 1.0 значит «модель не отличает "клиент отменил заказ" от "заказ отменил клиент"». Строка 2 — сюрприз, над которым стоит подумать (вопрос 2 ниже). Строка 5 — как `rope_theta` замедляет самую медленную стрелку. Строка 6 — RoPE на векторах размерности 8: одинаковая разность позиций, одинаковый результат.

## 10. Подсказки

Открывай, только если застрял.

<details>
<summary>Подсказка: one_hot и lookup</summary>

```python
out = np.zeros((len(ids), V))
out[np.arange(len(ids)), ids] = 1.0
```

Для `lookup` достаточно `E[np.asarray(ids)]` — NumPy сам вернёт `(B, T, D)` для `ids` формы `(B, T)`.

</details>

<details>
<summary>Подсказка: attn_simple и mean_pool с маской</summary>

`D = X.shape[-1]`, затем `softmax_rows(X @ X.T / np.sqrt(D)) @ X`. Для маски: `m = np.asarray(mask, float)[:, None]` (форма `(T, 1)`), затем `(X * m).sum(0) / m.sum()`. Делить нужно на число реальных токенов, а не на T.

</details>

<details>
<summary>Подсказка: sinusoidal без циклов</summary>

```python
pos = np.arange(T)[:, None]          # (T, 1)
i = np.arange(D // 2)[None, :]       # (1, D/2)
ang = pos / base ** (2 * i / D)      # (T, D/2)
P = np.zeros((T, D))
P[:, 0::2] = np.sin(ang)
P[:, 1::2] = np.cos(ang)
```

</details>

<details>
<summary>Подсказка: rope: формы</summary>

- `pos = np.asarray(positions, float)[:, None]` → `(T, 1)`
- `inv_freq = base ** (-np.arange(0, D, 2) / D)` → `(D/2,)`
- `ang = pos * inv_freq[None, :]` → `(T, D/2)`
- `x0, x1 = X[:, 0::2], X[:, 1::2]`, результат собирай в `out = np.empty_like(X)` через те же срезы.

Не забудь `X = np.asarray(X, dtype=float)`: если на вход придёт массив int, `empty_like` тоже будет int и всё округлится.

</details>

<details>
<summary>Подсказка: test_rope_only_relative_position_matters не проходит</summary>

Скорее всего, разные пары получили одинаковую скорость или ты поворачиваешь весь вектор одним углом. Распечатай `inv_freq` при D = 8: должно быть `[1, 0.1, 0.01, 0.001]`. Другая частая ошибка — знак: в первой строке поворота минус стоит у sin.

</details>

## 11. Бонус (по желанию, 15 минут): rotate_half как в Hugging Face

Напиши `rope_half(X, positions, base)`, где пары — это `(i, i + D/2)`: первая половина вектора — «первые числа» пар, вторая — «вторые». Потом проверь, что после перестановки координат `[0, 4, 1, 5, 2, 6, 3, 7]` (для D = 8) он совпадает с твоим `rope`. Тест `test_bonus.py`:

```python
import numpy as np
from pos import rope, rope_half

def test_half_equals_interleaved_after_permutation():
    D = 8
    perm = np.ravel(np.column_stack([np.arange(D // 2), np.arange(D // 2) + D // 2]))
    X = np.random.default_rng(6).normal(size=(4, D))
    pos = [0, 1, 7, 300]
    assert np.allclose(rope_half(X, pos)[:, perm], rope(X[:, perm], pos))
```

Эталонная реализация проходит этот тест. После этого открой в transformers `modeling_qwen2.py`, найди `rotate_half` и `apply_rotary_pos_emb` — теперь это должно читаться как твой код.

## 12. Вопросы

Отвечай своими словами, по 2–5 предложений. Ответов здесь нет специально.

1. В выводе `experiment.py` строки 1 и 2 обе дают 1.0. Почему прибавление позиций (`E + P`) не помогло mean pooling различить A и B, а после attention (строка 4) разница появилась? Что из этого следует для выбора способа «свернуть» текст в один вектор?
2. Строка 4 дала 0.9994 — разница крошечная. Почему в игрушечном примере порядок «еле виден», а настоящая модель уверенно отличает «клиент отменил заказ» от «заказ отменил клиент»? Подумай про число слоёв и обучаемые проекции.
3. Тест `test_rope_only_relative_position_matters` прошёл. Объясни на примере тикета Odoo, почему для модели полезно, что важна только разность позиций, а не сами позиции.
4. По строке 5: что меняет `rope_theta = 1 000 000` вместо 10 000 для длинного контекста? И чем «растянутый» RoPE (`factor` в `rope_scaling`) отличается от модели, которую сразу обучали на длинных текстах?
5. По части 5: какая доля Qwen2.5-0.5B ушла на словарь и что было бы с этой долей, если бы `tie_word_embeddings` был `false`? Почему у Qwen2.5-7B и Llama 3.1 8B выбрали две отдельные таблицы?
