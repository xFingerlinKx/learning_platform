---
title: 'Практика: attention с нуля на NumPy, GQA и сверка с PyTorch'
slug: attention-numpy-gqa
direction: llm
module: how-llms-work
order: 80
level: basic
kind: practice
est_minutes: 60
summary: 'Практика: attention на NumPy (одна голова, causal mask, multi-head, GQA) с тестами, padding в батче, параметры и KV-кэш по config.json и сверка с PyTorch SDPA.'
outcomes:
- Attention с causal mask, multi-head и GQA на NumPy
- Padding в батче и защита от NaN
- Параметры и KV-кэш по config.json настоящих моделей
- Сверка со scaled_dot_product_attention из PyTorch
prerequisites: []
tags:
- llm
- attention
- numpy
- pytorch
- pytest
- practice
applies_to: []
sources: []
status: published
updated: 2026-12-09
lang: ru
---

*Практика · около 1,5 часа · Python 3.10+, NumPy, pytest; для сверки — PyTorch из урока 08*

В [уроке 16](/directions/llm/lessons/attention-decoder-only/) мы разобрали attention как «мягкий поиск» по контексту, формулу `softmax(QKᵀ / √d_k + M) · V`, multi-head, GQA и посчитали параметры Qwen2.5-0.5B. В этом уроке всё это пишешь руками на NumPy, проверяешь тестами и сверяешь с тем, как attention считает PyTorch (`torch.nn.functional.scaled_dot_product_attention`, та самая функция, которую вызывают Llama и Qwen в transformers).

::: note
**Что получится в конце:** папка `llm-attn/` с модулем `attn.py` и тестами `test_attn.py`. Цель — **16 passed**. Плюс `compare_torch.py`, где все 4 строки показывают расхождение порядка 1e-16, вывод `experiment.py` по настоящим `config.json` и ответы на 5 вопросов.
:::

Зачем это senior LLM-инженеру, если attention за тебя уже написали? Три причины. На собеседованиях просят написать attention на доске или в ноутбуке, и это одна из самых частых задач. Без понимания масок ты не найдёшь баг, когда батч с padding даёт другой ответ, чем тот же запрос по одному. А формулы параметров и KV-кэша — это ответ на вопрос «влезет ли модель с 20 одновременными пользователями Odoo Helpdesk в одну видеокарту на 24 ГБ», который мы будем решать в модуле 7.

## 0. План на полтора часа

| Шаг | Что делаешь | Время |
| --- | --- | --- |
| 1 | Окружение и заготовка | 5 мин |
| 2 | Часть 1: одна голова и causal mask | 20 мин |
| 3 | Часть 2: multi-head (split/merge heads) | 15 мин |
| 4 | Часть 3: GQA и repeat_kv | 10 мин |
| 5 | Часть 4: padding в батче | 10 мин |
| 6 | Часть 5: параметры и KV-кэш по config.json | 10 мин |
| 7 | Сверка с PyTorch, эксперимент, вопросы | 20 мин |

Застрял на функции дольше 10 минут — открой подсказку в разделе 10. Это не стыдно: цель — понять формы тензоров, а не угадать трюк с `transpose`.

## 1. Подготовка

```bash
mkdir llm-attn && cd llm-attn
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install numpy pytest
# PyTorch только для сверки, CPU-версии хватит:
pip install torch --index-url https://download.pytorch.org/whl/cpu
python -c "import torch; print(torch.__version__)"
```

Если PyTorch уже стоит из урока 08, второй `pip install` можно пропустить. Нужна версия 2.5 или новее: в ней у `scaled_dot_product_attention` появился параметр `enable_gqa`. Код проверялся на NumPy 2.5 и PyTorch 2.15 (CPU).

Создай в папке два файла: `attn.py` (раздел 2) и `test_attn.py` (раздел 3). Запусти `pytest -q` — должно быть **16 failed**, все с `NotImplementedError`. Дальше заменяешь `raise NotImplementedError` на код, часть за частью.

## 2. Заготовка attn.py

Договорённость о масках на весь урок: **True = смотреть нельзя**. В PyTorch наоборот (True = можно), и в части сверки это специально всплывёт.

```python
import numpy as np

def softmax(x, axis=-1):
    """Устойчивый softmax из уроков 04–06 (уже готов)."""
    x = x - x.max(axis=axis, keepdims=True)
    e = np.exp(x)
    return e / e.sum(axis=axis, keepdims=True)

# ---------- Часть 1. Одна голова и causal mask ----------

def causal_mask(T):
    """(T, T) bool: True там, где смотреть НЕЛЬЗЯ (j > i, будущее)."""
    raise NotImplementedError

def attention(Q, K, V, mask=None):
    """Q: (..., Tq, d), K: (..., Tk, d), V: (..., Tk, dv).
    mask: bool, broadcast к (..., Tq, Tk), True = запрещено.
    Возвращает (out (..., Tq, dv), weights (..., Tq, Tk)).
    Строка, где запрещено всё, даёт нулевые веса и нулевой выход, а не NaN."""
    raise NotImplementedError

# ---------- Часть 2. Multi-head ----------

def split_heads(X, H):
    """(B, T, D) -> (B, H, T, D // H). Если D не делится на H — ValueError."""
    raise NotImplementedError

def merge_heads(X):
    """(B, H, T, hd) -> (B, T, H * hd). Обратная к split_heads."""
    raise NotImplementedError

def mha(X, Wq, Wk, Wv, Wo, H, mask=None):
    """Multi-head attention. X: (B, T, D), все W: (D, D).
    mask: (T, T) или (B, 1, T, T), True = запрещено. Возвращает (B, T, D)."""
    raise NotImplementedError

# ---------- Часть 3. GQA ----------

def repeat_kv(K, n_rep):
    """(B, KVH, T, hd) -> (B, KVH * n_rep, T, hd).
    kv-голова 0 обслуживает q-головы 0..n_rep-1, kv-голова 1 — следующие n_rep и т.д."""
    raise NotImplementedError

def gqa(X, Wq, Wk, Wv, Wo, H, KVH, mask=None):
    """Wq: (D, D), Wk и Wv: (D, KVH * hd), Wo: (D, D). hd = D // H.
    Если H не делится на KVH — ValueError."""
    raise NotImplementedError

# ---------- Часть 4. Padding в батче ----------

def build_mask(attention_mask):
    """attention_mask: (B, T) из 1 (токен) и 0 (padding), как в Hugging Face.
    -> (B, 1, T, T) bool, True = запрещено: будущее ИЛИ ключ-padding."""
    raise NotImplementedError

# ---------- Часть 5. Параметры и KV-кэш по config.json ----------

def head_dim(cfg):
    """cfg["head_dim"], если есть, иначе hidden_size // num_attention_heads (уже готово)."""
    return cfg.get("head_dim") or cfg["hidden_size"] // cfg["num_attention_heads"]

def count_params(cfg, qkv_bias=False):
    """Число параметров decoder-only модели в стиле Llama/Qwen2 по config.json:
    слои (q, k, v, o, bias у q/k/v если qkv_bias, MLP из 3 матриц, 2 RMSNorm)
    + таблица эмбеддингов (x2, если tie_word_embeddings = false) + финальный norm."""
    raise NotImplementedError

def kv_cache_bytes(cfg, n_tokens, batch=1, dtype_bytes=2):
    """Сколько байт занимает KV-кэш: K и V для каждого слоя, kv-головы и токена."""
    raise NotImplementedError
```

## 3. Тесты test_attn.py

Прочитай тесты прежде, чем писать код: тест — это спецификация. Особенно `test_future_does_not_leak` (меняем «будущие» токены — прошлые выходы не должны измениться) и `test_padding_is_ignored` (мусор в padding не должен влиять на настоящие токены).

```python
import numpy as np
import pytest
from attn import (softmax, causal_mask, attention, split_heads, merge_heads,
                  mha, repeat_kv, gqa, build_mask, count_params, kv_cache_bytes)

rng = np.random.default_rng(42)

QWEN_05B = {"hidden_size": 896, "num_attention_heads": 14, "num_key_value_heads": 2,
            "num_hidden_layers": 24, "intermediate_size": 4864, "vocab_size": 151936,
            "tie_word_embeddings": True}
LLAMA_31_8B = {"hidden_size": 4096, "num_attention_heads": 32, "num_key_value_heads": 8,
               "num_hidden_layers": 32, "intermediate_size": 14336, "vocab_size": 128256,
               "tie_word_embeddings": False}

# --- Часть 1 ---

def test_causal_mask():
    m = causal_mask(3)
    assert m.dtype == bool
    assert m.tolist() == [[False, True, True], [False, False, True], [False, False, False]]

def test_attention_weights_sum_to_one_and_shape():
    Q, K, V = rng.standard_normal((3, 5, 4))
    out, w = attention(Q, K, V)
    assert out.shape == (5, 4) and w.shape == (5, 5)
    assert np.allclose(w.sum(-1), 1)

def test_first_token_sees_only_itself():
    Q, K, V = rng.standard_normal((3, 5, 4))
    out, w = attention(Q, K, V, causal_mask(5))
    assert np.allclose(w[0], [1, 0, 0, 0, 0])
    assert np.allclose(out[0], V[0])
    assert np.allclose(np.triu(w, 1), 0)

def test_future_does_not_leak():
    X = rng.standard_normal((6, 8))
    out1, _ = attention(X, X, X, causal_mask(6))
    X2 = X.copy(); X2[4:] = rng.standard_normal((2, 8))   # меняем «будущее»
    out2, _ = attention(X2, X2, X2, causal_mask(6))
    assert np.allclose(out1[:4], out2[:4])
    assert not np.allclose(out1[4:], out2[4:])

def test_scaling_by_sqrt_dk():
    Q = np.array([[1.0, 1.0, 1.0, 1.0]]); K = np.array([[1.0, 1.0, 1.0, 1.0], [0.0, 0.0, 0.0, 0.0]])
    V = np.eye(2)
    _, w = attention(Q, K, V)
    # scores = [4/2, 0] = [2, 0]
    assert np.allclose(w[0], softmax(np.array([2.0, 0.0])))

def test_fully_masked_row_gives_zeros_not_nan():
    Q, K, V = rng.standard_normal((3, 3, 4))
    mask = np.zeros((3, 3), dtype=bool); mask[0] = True
    out, w = attention(Q, K, V, mask)
    assert not np.isnan(out).any()
    assert np.allclose(w[0], 0) and np.allclose(out[0], 0)

# --- Часть 2 ---

def test_split_merge_roundtrip():
    X = rng.standard_normal((2, 5, 12))
    S = split_heads(X, 3)
    assert S.shape == (2, 3, 5, 4)
    assert np.allclose(S[0, 1, 2], X[0, 2, 4:8])     # голова 1 = столбцы 4..7
    assert np.allclose(merge_heads(S), X)
    with pytest.raises(ValueError):
        split_heads(X, 5)

def test_mha_one_head_equals_attention():
    D = 8
    X = rng.standard_normal((1, 5, D))
    Wq, Wk, Wv, Wo = rng.standard_normal((4, D, D)) / np.sqrt(D)
    out = mha(X, Wq, Wk, Wv, Wo, H=1, mask=causal_mask(5))
    ref, _ = attention(X[0] @ Wq, X[0] @ Wk, X[0] @ Wv, causal_mask(5))
    assert np.allclose(out[0], ref @ Wo)

def test_mha_heads_are_independent():
    D, H = 8, 2
    X = rng.standard_normal((1, 4, D))
    Wq, Wk, Wv = rng.standard_normal((3, D, D))
    Wo = np.eye(D)
    out = mha(X, Wq, Wk, Wv, Wo, H, causal_mask(4))
    Wq2 = Wq.copy(); Wq2[:, 4:] *= 10                  # трогаем только голову 1
    out2 = mha(X, Wq2, Wk, Wv, Wo, H, causal_mask(4))
    assert np.allclose(out[..., :4], out2[..., :4])     # выход головы 0 не изменился
    assert not np.allclose(out[..., 4:], out2[..., 4:])

# --- Часть 3 ---

def test_repeat_kv_order():
    K = np.arange(2).reshape(1, 2, 1, 1).astype(float)   # kv-головы 0 и 1
    R = repeat_kv(K, 3)
    assert R.shape == (1, 6, 1, 1)
    assert R[0, :, 0, 0].tolist() == [0, 0, 0, 1, 1, 1]

def test_gqa_with_kvh_equal_h_is_mha():
    D, H = 8, 4
    X = rng.standard_normal((2, 5, D))
    Wq, Wk, Wv, Wo = rng.standard_normal((4, D, D)) / np.sqrt(D)
    assert np.allclose(gqa(X, Wq, Wk, Wv, Wo, H, KVH=H, mask=causal_mask(5)),
                       mha(X, Wq, Wk, Wv, Wo, H, mask=causal_mask(5)))

def test_gqa_equals_mha_with_copied_kv_weights():
    D, H, KVH = 8, 4, 2
    hd = D // H
    X = rng.standard_normal((1, 5, D))
    Wq, Wo = rng.standard_normal((2, D, D)) / np.sqrt(D)
    Wk, Wv = rng.standard_normal((2, D, KVH * hd)) / np.sqrt(D)
    # MHA, у которой веса K/V голов 0,1 одинаковые и 2,3 одинаковые
    Wk_full = np.repeat(Wk.reshape(D, KVH, hd), H // KVH, axis=1).reshape(D, D)
    Wv_full = np.repeat(Wv.reshape(D, KVH, hd), H // KVH, axis=1).reshape(D, D)
    assert np.allclose(gqa(X, Wq, Wk, Wv, Wo, H, KVH, causal_mask(5)),
                       mha(X, Wq, Wk_full, Wv_full, Wo, H, causal_mask(5)))

# --- Часть 4 ---

def test_padding_is_ignored():
    D, H = 8, 2
    Wq, Wk, Wv, Wo = rng.standard_normal((4, D, D)) / np.sqrt(D)
    real = rng.standard_normal((1, 3, D))
    garbage = rng.standard_normal((1, 2, D)) * 100
    X = np.concatenate([real, garbage], axis=1)          # правый padding: 3 токена + 2 pad
    am = np.array([[1, 1, 1, 0, 0]])
    out_batch = mha(X, Wq, Wk, Wv, Wo, H, build_mask(am))
    out_alone = mha(real, Wq, Wk, Wv, Wo, H, causal_mask(3))
    assert np.allclose(out_batch[:, :3], out_alone)
    assert build_mask(am).shape == (1, 1, 5, 5)

# --- Часть 5 ---

def test_count_params_qwen_05b():
    assert count_params(QWEN_05B, qkv_bias=True) == 494_032_768

def test_count_params_llama_8b():
    assert count_params(LLAMA_31_8B) == 8_030_261_248

def test_kv_cache():
    assert kv_cache_bytes(QWEN_05B, 1) == 12 * 1024
    assert kv_cache_bytes(LLAMA_31_8B, 1) == 128 * 1024
    assert kv_cache_bytes(LLAMA_31_8B, 32768) == 4 * 2**30          # 4 ГиБ на один диалог 32k
    assert kv_cache_bytes(QWEN_05B, 1000, batch=8, dtype_bytes=1) == 8 * 1000 * 6 * 1024
```

Числа в тестах части 5 — не с потолка: 494 032 768 — официальное число параметров Qwen2.5-0.5B, 8 030 261 248 — Llama 3.1 8B, а 12 КиБ и 128 КиБ на токен мы получили в уроке 16.

## 4. Часть 1. Одна голова и causal mask

`causal_mask(T)` — верхний треугольник над диагональю. Строка i — это «кто смотрит», столбец j — «на кого». Токен i может смотреть на 0..i, значит запрещены j > i:

```text
          j=0    j=1    j=2
i=0  [  False  True   True  ]   «Клиент» видит только себя
i=1  [  False  False  True  ]   «оплатил» видит Клиент, оплатил
i=2  [  False  False  False ]   «счёт» видит всех
```

`attention` работает для любого числа ведущих осей: `(T, d)`, `(B, T, d)`, `(B, H, T, d)`. Поэтому вместо `K.T` нужно транспонировать только две последние оси. Порядок действий:

1. `scores = Q @ Kᵀ / √d` → форма `(..., Tq, Tk)`.
2. Где маска True, ставим `-inf`: после softmax там будет ровно 0.
3. Softmax по последней оси (по ключам): каждая строка весов в сумме 1.
4. `out = weights @ V`.

::: warning
**Ловушка с NaN.** Если в строке запрещено всё (например, у padding-токена при левом padding), то все scores = −∞, устойчивый softmax вычитает максимум, и получается `−∞ − (−∞) = NaN`. Один NaN в батче — и через несколько слоёв NaN во всём ответе. Тест `test_fully_masked_row_gives_zeros_not_nan` требует, чтобы такая строка давала нулевые веса. В настоящих библиотеках эту проблему решают похожим образом: вместо −∞ подставляют самое маленькое конечное число для dtype или отдельно обнуляют такие строки.
:::

## 5. Часть 2. Multi-head: split_heads и merge_heads

Multi-head — это не H разных слоёв, а **один** большой `X @ Wq` формы `(B, T, D)`, который режут на H кусков по `hd = D / H` столбцов. Голова 0 — столбцы 0..hd−1, голова 1 — следующие hd и так далее. Режем двумя операциями:

```text
(B, T, D)  --reshape-->  (B, T, H, hd)  --transpose(0, 2, 1, 3)-->  (B, H, T, hd)
```

Зачем transpose: `attention` умножает две **последние** оси, а нам нужно, чтобы последними были `(T, hd)`, а H ушла в «батчевые» оси. Тогда одна строчка `attention(Q, K, V, mask)` считает все головы сразу. `merge_heads` делает то же в обратном порядке, после чего результат умножается на `Wo` — это смешивание голов.

::: note
Аналогия из Odoo: `read_group` по полю `team_id`. Данные одни, но ты считаешь агрегаты отдельно в каждой группе, а потом собираешь общую таблицу. Головы — такие же группы столбцов: каждая считает свой attention независимо (это проверяет `test_mha_heads_are_independent`), а `Wo` собирает итог.
:::

Частая ошибка: сделать `X.reshape(B, H, T, hd)` без transpose. Форма получится правильная, а данные перемешаются: в «голову» попадут куски разных токенов. Тест `test_split_merge_roundtrip` ловит это проверкой `S[0, 1, 2] == X[0, 2, 4:8]`.

## 6. Часть 3. GQA и repeat_kv

В GQA query-голов H, а key/value-голов меньше: KVH. У Qwen2.5-0.5B это 14 и 2, у Qwen2.5-7B — 28 и 4, у Llama 3.1 8B — 32 и 8. Каждая kv-голова обслуживает группу из `n_rep = H / KVH` query-голов. Поэтому `Wk` и `Wv` имеют форму `(D, KVH · hd)`, а не `(D, D)` — отсюда экономия и в параметрах, и, что важнее, в KV-кэше.

`repeat_kv` копирует каждую kv-голову n_rep раз **подряд**: `[0, 0, 0, 1, 1, 1]`, а не `[0, 1, 0, 1, 0, 1]`. Порядок важен: так устроены веса настоящих моделей, и именно так делают `repeat_kv` в transformers и `enable_gqa=True` в PyTorch. Перепутаешь порядок — тесты на случайных весах могут и пройти, а настоящая модель начнёт генерировать мусор.

Два теста задают смысл GQA: при `KVH = H` это обычный MHA, а GQA равен MHA, у которого веса K/V соседних голов одинаковые. То есть GQA — это MHA с «общими» ключами и значениями внутри группы.

## 7. Часть 4. Padding в батче

Когда ты отправляешь в модель два тикета разной длины одним батчем, короткий дополняют padding-токенами до длины длинного, и токенизатор возвращает `attention_mask`: 1 — настоящий токен, 0 — padding (урок 10). `build_mask` объединяет два запрета:

- causal: будущее, форма `(T, T)`;
- padding: ключи, которые являются padding, форма `(B, 1, 1, T)` — «никто не смотрит на столбец j».

Через broadcasting получается `(B, 1, T, T)`, а ось 1 растянется на H голов. Тест `test_padding_is_ignored` кладёт после 3 настоящих токенов 2 токена мусора, умноженного на 100, и требует, чтобы выходы настоящих токенов совпали с прогоном без padding. Это ровно тот баг, который в проде выглядит как «один и тот же вопрос в батче отвечается иначе, чем по одному».

## 8. Часть 5. Параметры и KV-кэш по config.json

Повтори расчёт из урока 16, но функцией, которая читает словарь config.json. Слой Llama/Qwen2:

- attention: `q` (D × H·hd), `k` и `v` (D × KVH·hd каждая), `o` (H·hd × D);
- bias у q, k, v — только у Qwen2 (`H·hd + 2·KVH·hd` чисел). В config.json Qwen2.5 этого флага нет, bias зашит в код модели, поэтому передаём `qkv_bias=True` руками;
- MLP SwiGLU: три матрицы `D × intermediate_size`;
- два RMSNorm по D весов.

Плюс таблица эмбеддингов `V × D` (вдвое, если `tie_word_embeddings` = false, урок 13) и финальный norm на D.

KV-кэш: для каждого слоя хранятся K и V (×2) для каждой kv-головы, каждого токена, по `hd` чисел по `dtype_bytes` байт:

```latex
\text{KV} = 2 \cdot L \cdot KVH \cdot hd \cdot \text{bytes} \cdot \text{tokens} \cdot \text{batch}
```

Заметь: в формуле **KVH**, а не H. Именно поэтому GQA придумали: у Llama 3.1 8B без GQA (32 kv-головы) было бы 512 КиБ на токен вместо 128.

## 9. Сверка с PyTorch: compare_torch.py

Тесты проверяют свойства, а сверка — что числа совпадают с «эталоном». Считаем в float64, поэтому расхождение должно быть на уровне погрешности округления, около 1e-16. Обрати внимание на часть 4: в PyTorch булева маска означает «True = можно смотреть», поэтому передаём `~ours_mask`. Сравниваем только первые 4 токена, потому что выходы padding-позиций никому не нужны, и разные библиотеки заполняют их по-разному.

```python
import numpy as np
import torch
import torch.nn.functional as F
from attn import attention, causal_mask, mha, gqa, build_mask, split_heads, repeat_kv

torch.manual_seed(0)
rng = np.random.default_rng(0)

def t(x):
    return torch.tensor(x, dtype=torch.float64)

# 1. Одна голова, causal
Q, K, V = rng.standard_normal((3, 2, 7, 16))
ours, _ = attention(Q, K, V, causal_mask(7))
ref = F.scaled_dot_product_attention(t(Q), t(K), t(V), is_causal=True)
print("1. single head causal   max|diff| =", np.abs(ours - ref.numpy()).max())

# 2. Multi-head: сами режем головы, torch считает attention по головам
B, T, D, H = 2, 7, 32, 4
X = rng.standard_normal((B, T, D))
Wq, Wk, Wv, Wo = rng.standard_normal((4, D, D)) / np.sqrt(D)
ours = mha(X, Wq, Wk, Wv, Wo, H, causal_mask(T))
q, k, v = (t(split_heads(X @ W, H)) for W in (Wq, Wk, Wv))
o = F.scaled_dot_product_attention(q, k, v, is_causal=True)          # (B, H, T, hd)
ref = o.transpose(1, 2).reshape(B, T, D).numpy() @ Wo
print("2. multi-head (H=4)     max|diff| =", np.abs(ours - ref).max())

# 3. GQA: 8 q-голов, 2 kv-головы, enable_gqa=True
H, KVH = 8, 2
hd = D // H
Wk2, Wv2 = rng.standard_normal((2, D, KVH * hd)) / np.sqrt(D)
ours = gqa(X, Wq, Wk2, Wv2, Wo, H, KVH, causal_mask(T))
q = t(split_heads(X @ Wq, H)); k = t(split_heads(X @ Wk2, KVH)); v = t(split_heads(X @ Wv2, KVH))
o = F.scaled_dot_product_attention(q, k, v, is_causal=True, enable_gqa=True)
ref = o.transpose(1, 2).reshape(B, T, D).numpy() @ Wo
print("3. GQA (H=8, KVH=2)     max|diff| =", np.abs(ours - ref).max())

# 4. Padding: torch-маска bool, где True = МОЖНО смотреть (наоборот, чем у нас!)
am = np.array([[1, 1, 1, 1, 1, 1, 1], [1, 1, 1, 1, 0, 0, 0]])
ours_mask = build_mask(am)
ours = mha(X, Wq, Wk, Wv, Wo, 4, ours_mask)
q, k, v = (t(split_heads(X @ W, 4)) for W in (Wq, Wk, Wv))
o = F.scaled_dot_product_attention(q, k, v, attn_mask=torch.tensor(~ours_mask))
ref = o.transpose(1, 2).reshape(B, T, D).numpy() @ Wo
print("4. padding mask         max|diff| =", np.abs(ours[:, :4] - ref[:, :4]).max())
```

Пример вывода (у тебя последние цифры могут чуть отличаться, важно, что это порядок 1e-16 — 1e-15):

```text
1. single head causal   max|diff| = 2.7755575615628914e-16
2. multi-head (H=4)     max|diff| = 4.440892098500626e-16
3. GQA (H=8, KVH=2)     max|diff| = 4.440892098500626e-16
4. padding mask         max|diff| = 4.440892098500626e-16
```

Если в строке получилось что-то вроде 0.3 — у тебя ошибка, которую тесты не поймали. Самые частые: забыл `/ √d` там, где тест его не проверяет, или перепутал порядок в `repeat_kv`.

## 10. Эксперимент: experiment.py

Четыре вопроса, на которые отвечают числа: зачем делить на √d_k, почему attention квадратичен, сколько весят настоящие модели и влезет ли Helpdesk-ассистент в видеокарту. Скрипт скачивает `config.json` с Hugging Face (Qwen открыты, токен не нужен).

```python
import json, urllib.request
import numpy as np
from attn import softmax, attention, causal_mask, count_params, kv_cache_bytes

# 1. Зачем делить на sqrt(d_k): средний максимальный вес при 8 ключах
rng = np.random.default_rng(0)
print("1. sqrt(d_k)")
for d in (16, 64, 128, 512):
    q = rng.standard_normal((2000, 1, d)); k = rng.standard_normal((2000, 8, d))
    s = (q * k).sum(-1)
    print(f"   d={d:4d}  max weight без деления {softmax(s).max(-1).mean():.2f}"
          f"   с делением {softmax(s / np.sqrt(d)).max(-1).mean():.2f}")

# 2. O(T^2): сколько весит матрица scores одной головы в fp32
print("2. scores (T, T) одной головы, fp32")
for T in (1024, 8192, 32768, 131072):
    print(f"   T={T:6d}  {T*T*4/2**20:10.0f} МиБ")

# 3. Настоящие config.json с Hugging Face
print("3. config.json")
for repo, bias in [("Qwen/Qwen2.5-0.5B-Instruct", True), ("Qwen/Qwen2.5-7B-Instruct", True)]:
    url = f"https://huggingface.co/{repo}/resolve/main/config.json"
    cfg = json.load(urllib.request.urlopen(url))
    keys = ["hidden_size", "num_attention_heads", "num_key_value_heads", "num_hidden_layers",
            "intermediate_size", "vocab_size", "tie_word_embeddings", "max_position_embeddings"]
    print("  ", repo, {k: cfg.get(k) for k in keys})
    print(f"     params {count_params(cfg, qkv_bias=bias):,}   KV/token {kv_cache_bytes(cfg, 1)/1024:.0f} KiB"
          f"   32k диалог {kv_cache_bytes(cfg, 32768)/2**30:.3f} GiB")

# 4. Сценарий Odoo Helpdesk: 20 операторов одновременно, у каждого тикет + история ~ 8000 токенов
cfg7 = json.load(urllib.request.urlopen("https://huggingface.co/Qwen/Qwen2.5-7B-Instruct/resolve/main/config.json"))
w = count_params(cfg7, qkv_bias=True) * 2 / 2**30
kv = kv_cache_bytes(cfg7, 8000, batch=20) / 2**30
print(f"4. Qwen2.5-7B bf16: веса {w:.1f} GiB + KV 20 x 8000 токенов {kv:.1f} GiB = {w+kv:.1f} GiB")
mha_cfg = dict(cfg7, num_key_value_heads=cfg7["num_attention_heads"])
print(f"   без GQA (28 kv-голов): KV {kv_cache_bytes(mha_cfg, 8000, batch=20)/2**30:.1f} GiB")
```

Пример вывода:

```text
1. sqrt(d_k)
   d=  16  max weight без деления 0.74   с делением 0.35
   d=  64  max weight без деления 0.88   с делением 0.36
   d= 128  max weight без деления 0.91   с делением 0.36
   d= 512  max weight без деления 0.96   с делением 0.37
2. scores (T, T) одной головы, fp32
   T=  1024           4 МиБ
   T=  8192         256 МиБ
   T= 32768        4096 МиБ
   T=131072       65536 МиБ
3. config.json
   Qwen/Qwen2.5-0.5B-Instruct {'hidden_size': 896, 'num_attention_heads': 14, 'num_key_value_heads': 2, 'num_hidden_layers': 24, 'intermediate_size': 4864, 'vocab_size': 151936, 'tie_word_embeddings': True, 'max_position_embeddings': 32768}
     params 494,032,768   KV/token 12 KiB   32k диалог 0.375 GiB
   Qwen/Qwen2.5-7B-Instruct {'hidden_size': 3584, 'num_attention_heads': 28, 'num_key_value_heads': 4, 'num_hidden_layers': 28, 'intermediate_size': 18944, 'vocab_size': 152064, 'tie_word_embeddings': False, 'max_position_embeddings': 32768}
     params 7,615,616,512   KV/token 56 KiB   32k диалог 1.750 GiB
4. Qwen2.5-7B bf16: веса 14.2 GiB + KV 20 x 8000 токенов 8.5 GiB = 22.7 GiB
   без GQA (28 kv-голов): KV 59.8 GiB
```

Как читать:

- **Строка 1.** Без деления scores растут как √d, softmax становится почти one-hot (0.96 при d = 512): модель смотрит на один токен, а градиенты через почти-нулевые веса почти не проходят. С делением распределение одинаково «мягкое» при любом d. Это тот же эффект, что temperature из урока 04: деление на √d — это temperature = √d.
- **Строка 2.** Матрица scores растёт как T²: в 32 раза длиннее контекст — в 1024 раза больше памяти. 64 ГиБ на одну голову при 128k — поэтому в проде используют FlashAttention, который никогда не хранит всю матрицу целиком (модуль 7).
- **Строка 3.** Твоя функция дала ровно официальные 7,62B для Qwen2.5-7B — значит, ты понимаешь, из чего состоит модель, до последнего параметра.
- **Строка 4.** 20 операторов с контекстом 8000 токенов на Qwen2.5-7B — 22,7 ГиБ: впритык в карту на 24 ГБ, без запаса на активации. Без GQA — 74 ГиБ, нужна была бы A100 80GB. GQA — это не академическая деталь, а разница в цене железа в несколько раз.

## 11. Подсказки

Открывай, только если застрял.

<details>
<summary>Подсказка: causal_mask</summary>

```python
np.triu(np.ones((T, T), dtype=bool), k=1)
```

`k=1` — начиная с первой диагонали над главной, сама диагональ (токен смотрит на себя) разрешена.

</details>

<details>
<summary>Подсказка: attention без NaN</summary>

```python
scores = Q @ np.swapaxes(K, -1, -2) / np.sqrt(Q.shape[-1])
mask = np.broadcast_to(mask, scores.shape)
scores = np.where(mask, -np.inf, scores)
all_masked = mask.all(axis=-1, keepdims=True)
scores = np.where(all_masked, 0.0, scores)   # в такой строке softmax посчитается «как-нибудь»...
w = softmax(scores, axis=-1)
w = np.where(mask, 0.0, w)                   # ...а здесь мы его обнулим
```

Не забудь ветку `mask is None`: тогда маску не применяем.

</details>

<details>
<summary>Подсказка: split_heads и merge_heads</summary>

```python
B, T, D = X.shape
X.reshape(B, T, H, D // H).transpose(0, 2, 1, 3)     # split
B, H, T, hd = X.shape
X.transpose(0, 2, 1, 3).reshape(B, T, H * hd)        # merge
```

</details>

<details>
<summary>Подсказка: mha и gqa</summary>

```python
Q = split_heads(X @ Wq, H)
K = split_heads(X @ Wk, KVH)       # в mha здесь H
V = split_heads(X @ Wv, KVH)
out, _ = attention(Q, repeat_kv(K, H // KVH), repeat_kv(V, H // KVH), mask)
return merge_heads(out) @ Wo
```

`repeat_kv` — это одна строка: `np.repeat(K, n_rep, axis=1)`. Не путай с `np.tile`: tile даёт порядок `[0, 1, 0, 1, …]`.

</details>

<details>
<summary>Подсказка: build_mask</summary>

```python
am = np.asarray(attention_mask).astype(bool)
pad_keys = ~am[:, None, None, :]                  # (B, 1, 1, T)
return causal_mask(am.shape[1])[None, None] | pad_keys
```

</details>

<details>
<summary>Подсказка: count_params не сходится с 494 032 768</summary>

Проверь по шагам на Qwen2.5-0.5B (D = 896, hd = 64): q = 802 816, k + v = 229 376, o = 802 816, bias = 1 152, MLP = 13 074 432, norms = 1 792. Слой = 14 912 384, 24 слоя = 357 897 216, эмбеддинги 136 134 656 (один раз, tied), финальный norm 896. Если у тебя на 136 млн больше — ты посчитал lm_head, хотя таблица общая. Если на 27 648 меньше — забыл bias (1 152 × 24).

</details>

## 12. Бонус (по желанию, 15 минут): KV-кэш своими руками

При генерации модель не пересчитывает attention для всего текста: она хранит K и V прошлых токенов (это и есть KV-кэш) и для нового токена считает только одну строку. Маска при этом не нужна вовсе: в кэше просто нет будущего. Добавь `test_bonus.py` и убедись, что пошаговая генерация даёт те же выходы, что полный прогон с causal mask:

```python
import numpy as np
from attn import attention, causal_mask

def test_kv_cache_step_equals_full_attention():
    rng = np.random.default_rng(7)
    T, d = 6, 8
    Q, K, V = rng.standard_normal((3, T, d))
    full, _ = attention(Q, K, V, causal_mask(T))
    K_cache, V_cache = K[:0], V[:0]                  # пустой кэш
    for t in range(T):                               # генерация по одному токену
        K_cache = np.concatenate([K_cache, K[t:t + 1]])
        V_cache = np.concatenate([V_cache, V[t:t + 1]])
        step, _ = attention(Q[t:t + 1], K_cache, V_cache)   # маска не нужна!
        assert np.allclose(step[0], full[t])
```

Если тест прошёл, ты сам доказал, почему KV-кэш корректен и почему causal mask и кэш — две стороны одного и того же: каждый токен видит только прошлое.

## 13. Вопросы

Отвечай своими словами, по 2–5 предложений. Ответов здесь нет специально.

1. Почему `test_future_does_not_leak` требует, чтобы выходы **последних** токенов изменились (`assert not np.allclose(...)`)? Что было бы не так с моделью, если бы они не менялись?
2. По строке 1 эксперимента: что произойдёт с обучением, если забыть деление на √d_k при hd = 128? Свяжи с temperature из урока 04.
3. В части 4 мы игнорируем выходы padding-позиций. Почему при **левом** padding (как делают для генерации) без защиты из части 1 появляется NaN, а при правом — нет? Посмотри, какая строка весов оказывается пустой.
4. По строке 4: ты делаешь AI-ассистента для Odoo на Qwen2.5-7B и одной карте на 24 ГБ. Назови три способа поместить 20 одновременных пользователей и чем каждый платит (подсказка: длина контекста, dtype кэша, размер модели).
5. В бонусе маска при генерации не нужна. Тогда зачем она нужна при обучении и при обработке промпта (prefill), если там тоже «нельзя смотреть в будущее»?
