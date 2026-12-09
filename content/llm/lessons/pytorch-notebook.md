---
title: 'Практика: PyTorch в ноутбуке — формы, классификатор с маской, сэмплер'
slug: pytorch-notebook
direction: llm
module: math-tools
order: 80
level: intro
kind: practice
est_minutes: 60
summary: 'Практика в Jupyter: угадай форму тензора, сэмплер на тензорах, классификатор тикетов с маской padding и генерация по настоящим логитам небольшой LLM.'
outcomes:
- 'Разминка: предсказание форм тензоров перед запуском'
- Сэмплер на тензорах и тесты к нему
- 'Исправление классификатора: masked_mean и padding'
- Логиты настоящей LLM и генерация собственным сэмплером
prerequisites: []
tags:
- llm
- pytorch
- jupyter
- padding
- practice
applies_to: []
sources: []
status: published
updated: 2026-12-09
lang: ru
---

*Практика · около 1,5 часа · Python 3.10+, PyTorch (CPU), Jupyter в Cursor, pytest*

В [уроке 07](/directions/llm/lessons/jupyter-pytorch-reading/) мы *читали* PyTorch-код: тензоры, формы B/T/D/V, `nn.Module`, `forward`, обучение и инференс. В этом уроке ты всё это руками запустишь в ноутбуке. Сначала разминка «угадай форму», потом перенесёшь свой сэмплер из урока 05 на тензоры, починишь классификатор тикетов, который сейчас неправильно считает padding, и в конце посмотришь на **настоящие логиты настоящей LLM** и сгенерируешь ответ клиенту своим же сэмплером. Это ровно то, что делают внутри `model.generate()` в Hugging Face и внутри vLLM, только без оптимизаций.

::: note
**Что получится в конце:** папка `llm-torch/` с двумя модулями (`torch_sampler.py`, `ticket_model.py`), тестами (цель — **11 passed**) и ноутбуком `lesson08.ipynb`, который проходит **Restart Kernel → Run All** сверху донизу. Плюс ответы на 5 вопросов в конце.
:::

## 0. План на полтора часа

| Шаг | Что делаешь | Время |
| --- | --- | --- |
| 1 | Окружение и ноутбук | 10 мин |
| 2 | Часть 1: разминка «угадай форму» | 10 мин |
| 3 | Часть 2: `torch_sampler.py` до зелёных тестов | 30 мин |
| 4 | Часть 3: классификатор тикетов с маской + мини-обучение | 20 мин |
| 5 | Часть 4: настоящая LLM и генерация своим сэмплером | 15 мин |
| 6 | Ответы на вопросы | 5 мин |

Застрял на функции дольше 10 минут — открой подсказки в разделе 7. Смысл задания в механике, а не в борьбе с индексами.

## 1. Подготовка

```bash
mkdir llm-torch && cd llm-torch
python3 -m venv .venv && source .venv/bin/activate
pip install --index-url https://download.pytorch.org/whl/cpu torch   # CPU-версия, ~200 МБ, GPU не нужна
pip install transformers ipykernel pytest numpy
```

Открой папку в Cursor, создай файл `lesson08.ipynb`, справа сверху выбери ядро (kernel) — интерпретатор из `.venv`. Первая ячейка ноутбука:

```python
%load_ext autoreload
%autoreload 2
import torch
torch.manual_seed(0)
print(torch.__version__)
```

Структура папки к концу урока:

```text
llm-torch/
├── lesson08.ipynb          # ноутбук: разминка, обучение, настоящая LLM
├── torch_sampler.py        # часть 2 — пишешь ты
├── test_torch_sampler.py   # тесты к части 2 — копируешь как есть
├── ticket_model.py         # часть 3 — дописываешь
└── test_ticket_model.py    # тесты к части 3 — копируешь как есть
```

::: tip
Это тот самый путь из [урока 07](/directions/llm/lessons/jupyter-pytorch-reading/): функции живут в `.py` и покрыты тестами, а ноутбук их импортирует и экспериментирует. Благодаря `%autoreload 2` правишь `torch_sampler.py` — и ноутбук видит изменения без перезапуска ядра.
:::

## 2. Часть 1: разминка «угадай форму» (в ноутбуке)

Вставь ячейку ниже, но **не запускай сразу**. Сначала допиши в каждый комментарий свою догадку о форме (или о результате), и только потом запусти. Считай, сколько угадал из 10.

```python
x = torch.randn(2, 5, 8)   # B=2 тикета, T=5 токенов, D=8 чисел на токен
W = torch.randn(3, 8)      # как веса nn.Linear(8, 3): форма (out, in)
mask = torch.tensor([[1, 1, 1, 0, 0],
                     [1, 1, 1, 1, 1]])   # 1 — настоящий токен, 0 — padding

print(1, x[0].shape)                          # моя догадка: ...
print(2, x[:, -1, :].shape)                   # ...
print(3, x.sum(dim=-1).shape)                 # ...
print(4, (x @ W.T).shape)                     # ...
print(5, x.mean(dim=1, keepdim=True).shape)   # ...
print(6, torch.softmax(x @ W.T, dim=-1).sum(dim=-1))  # что за числа и какая форма?
print(7, x.view(2, -1).shape)                 # ...
print(8, mask.unsqueeze(-1).shape)            # ...
print(9, (x * mask.unsqueeze(-1)).shape)      # ...
x @ W                                         # 10: что произойдёт и почему?
```

<details>
<summary>Ответы к разминке (открывай только после запуска)</summary>

1. `(5, 8)` — первый тикет целиком: 5 токенов по 8 чисел.
2. `(2, 8)` — вектор последнего токена каждого тикета. Именно так берут логиты следующего токена.
3. `(2, 5)` — схлопнули последнюю ось D: одно число на токен.
4. `(2, 5, 3)` — `nn.Linear` применяется к каждому токену отдельно, меняется только последняя ось: 8 → 3.
5. `(2, 1, 8)` — `keepdim=True` оставляет ось размером 1. Это нужно, чтобы потом сработал broadcasting.
6. Тензор `(2, 5)` из единиц: softmax по последней оси даёт вероятности, сумма по каждой строке равна 1.
7. `(2, 40)` — `-1` значит «посчитай сам»: 5 × 8 = 40.
8. `(2, 5, 1)` — добавили ось в конец, чтобы маска «растянулась» по D.
9. `(2, 5, 8)` — broadcasting: `(2, 5, 1)` умножается на `(2, 5, 8)`, у padding-токенов вектор обнуляется.
10. Ошибка `RuntimeError: mat1 and mat2 shapes cannot be multiplied (10x8 and 3x8)`. PyTorch «расплющил» `(2, 5)` в 10 строк, и внутренние размеры 8 и 3 не совпали. Отсюда и `W.T` внутри `nn.Linear`. Такую ошибку ты ещё не раз увидишь в логах — теперь знаешь, как её читать: смотри на два внутренних числа.

</details>

## 3. Часть 2: сэмплер на тензорах (torch_sampler.py)

В уроке 05 сэмплер работал с одним вектором логитов в NumPy. В настоящих движках логиты приходят **батчем**: форма `(B, V)`, по строке на каждый запрос. Поэтому все функции ниже работают по последней оси (`dim=-1`) и должны правильно обрабатывать и один вектор `(V,)`, и батч `(B, V)`.

Правила: без циклов `for` по строкам или по токенам — только операции PyTorch. Пригодятся `torch.topk`, `torch.sort`, `cumsum`, `torch.where`, `scatter`, `torch.multinomial`.

```python
import torch

def softmax_t(logits, temperature=1.0):
    """Стабильный softmax с temperature по последней оси.

    logits: тензор (V,) или (B, V).
    temperature <= 0 -> ValueError (режим T = 0 обрабатывает sample_next_t).
    Не должен давать nan на логитах вроде [1000, 999].
    Подсказка: max по последней оси с keepdim=True.
    """
    raise NotImplementedError

def top_k_filter_t(probs, k):
    """Оставляет в КАЖДОЙ строке k самых вероятных вариантов,
    остальные обнуляет, перенормирует. Позиции не меняются.
    Если k >= V — просто перенормировать.
    """
    raise NotImplementedError

def top_p_filter_t(probs, top_p):
    """Nucleus по каждой строке: минимальный набор самых вероятных вариантов
    с суммой >= top_p, остальные обнуляет, перенормирует.
    probs НЕ отсортированы — позиции надо сохранить.
    Самый вероятный вариант остаётся всегда.
    """
    raise NotImplementedError

def sample_next_t(logits, temperature=1.0, top_k=None, top_p=None, generator=None):
    """Индексы следующих токенов, порядок как в настоящих движках:

    1. temperature == 0 -> argmax (greedy), без случайности;
    2. softmax_t(logits, temperature);
    3. top_k -> top_k_filter_t; 4. top_p -> top_p_filter_t;
    5. torch.multinomial(probs, num_samples=1, generator=generator).

    Для logits (B, V) вернуть LongTensor формы (B,) — не (B, 1)!
    """
    raise NotImplementedError
```

## 4. Тесты к части 2 (test_torch_sampler.py)

Скопируй как есть и запусти `pytest -q test_torch_sampler.py`. Цель — **7 passed**. Числа в первом тесте — те же, что ты считал руками в уроке 04 и проверял в уроке 05.

```python
import torch
import pytest
from torch_sampler import softmax_t, top_k_filter_t, top_p_filter_t, sample_next_t

TICKET = torch.tensor([2.0, 1.0, 0.1])

def test_softmax_matches_lesson_05():
    assert torch.allclose(softmax_t(TICKET), torch.tensor([0.659, 0.242, 0.099]), atol=1e-3)
    assert torch.allclose(softmax_t(TICKET, 0.5), torch.tensor([0.864, 0.117, 0.019]), atol=1e-3)

def test_softmax_matches_torch_on_batch():
    x = torch.randn(4, 10)
    assert torch.allclose(softmax_t(x, 0.7), torch.softmax(x / 0.7, dim=-1), atol=1e-6)

def test_softmax_is_stable_and_validates():
    p = softmax_t(torch.tensor([[1000.0, 999.0]]))
    assert not torch.isnan(p).any()
    with pytest.raises(ValueError):
        softmax_t(TICKET, 0)

def test_top_k_keeps_positions_per_row():
    probs = torch.tensor([[0.1, 0.6, 0.3],
                          [0.5, 0.2, 0.3]])
    out = top_k_filter_t(probs, 2)
    assert torch.allclose(out, torch.tensor([[0.0, 0.6667, 0.3333],
                                             [0.625, 0.0, 0.375]]), atol=1e-3)

def test_top_p_unsorted_batch():
    probs = torch.tensor([[0.07, 0.5, 0.03, 0.25, 0.15],
                          [0.9, 0.05, 0.02, 0.02, 0.01]])
    out = top_p_filter_t(probs, 0.9)
    assert torch.allclose(out[0], torch.tensor([0.0, 0.556, 0.0, 0.278, 0.167]), atol=1e-3)
    assert torch.allclose(out[1], torch.tensor([1.0, 0.0, 0.0, 0.0, 0.0]))

def test_greedy_on_batch():
    logits = torch.tensor([[0.1, 3.0, 0.2],
                           [5.0, 1.0, 0.0]])
    ids = sample_next_t(logits, temperature=0)
    assert ids.tolist() == [1, 0]
    assert ids.dtype == torch.long and ids.shape == (2,)

def test_sampling_is_reproducible_and_respects_top_k():
    logits = torch.randn(8, 50)
    g1 = torch.Generator().manual_seed(42)
    g2 = torch.Generator().manual_seed(42)
    a = sample_next_t(logits, 1.0, top_k=3, generator=g1)
    b = sample_next_t(logits, 1.0, top_k=3, generator=g2)
    assert torch.equal(a, b) and a.shape == (8,)
    top3 = torch.topk(logits, 3, dim=-1).indices
    assert (top3 == a.unsqueeze(-1)).any(dim=-1).all()
```

::: warning
**Ловушка с формой.** `torch.multinomial` возвращает `(B, 1)`, а тест ждёт `(B,)`. Это та же история, что с `keepdim` из разминки: лишняя ось размером 1 — самая частая причина ошибок при склейке тензоров в цикле генерации.
:::

## 5. Часть 3: классификатор тикетов, который не путается в padding

Вот модель из [урока 07](/directions/llm/lessons/jupyter-pytorch-reading/), но с багом из вопроса 5: `mean(dim=1)` усредняет и padding-токены тоже. В итоге тикет «курьер не приехал» даёт **разные** логиты в зависимости от того, с какими тикетами он попал в один батч (потому что от этого зависит, сколько нулей допишут в конец). В продакшене это выглядит как «модель иногда отвечает по-другому на тот же запрос» — неприятный баг, который долго ищут.

Создай `ticket_model.py` и допиши `masked_mean`:

```python
import torch
import torch.nn as nn

PAD_ID = 0

def masked_mean(h, mask):
    """Среднее по оси токенов только по настоящим токенам.

    h:    (B, T, D) — векторы токенов
    mask: (B, T)    — 1 для настоящего токена, 0 для padding (как attention_mask)
    Возвращает (B, D). Без циклов. Не делить на ноль, даже если строка пустая.
    """
    raise NotImplementedError

class TicketClassifier(nn.Module):
    def __init__(self, vocab_size=1000, dim=16, n_classes=3):
        super().__init__()
        self.emb = nn.Embedding(vocab_size, dim, padding_idx=PAD_ID)
        self.head = nn.Linear(dim, n_classes)

    def forward(self, token_ids, attention_mask):   # (B, T), (B, T)
        h = self.emb(token_ids)                      # (B, T, dim)
        h = masked_mean(h, attention_mask)           # (B, dim)
        return self.head(h)                          # (B, n_classes) — логиты
```

Тесты `test_ticket_model.py` — копируешь как есть. Цель — **4 passed**, а вместе с частью 2 — **11 passed** на `pytest -q`.

```python
import torch
from ticket_model import TicketClassifier, masked_mean

def test_masked_mean_ignores_padding():
    h = torch.tensor([[[1.0, 1.0], [3.0, 3.0], [100.0, 100.0]]])
    mask = torch.tensor([[1, 1, 0]])
    assert torch.allclose(masked_mean(h, mask), torch.tensor([[2.0, 2.0]]))

def test_masked_mean_shape():
    h = torch.randn(4, 7, 16)
    mask = torch.ones(4, 7, dtype=torch.long)
    assert masked_mean(h, mask).shape == (4, 16)
    assert torch.allclose(masked_mean(h, mask), h.mean(dim=1), atol=1e-6)

def test_padding_does_not_change_logits():
    torch.manual_seed(0)
    model = TicketClassifier().eval()
    short = torch.tensor([[12, 7, 391]])
    padded = torch.tensor([[12, 7, 391, 0, 0, 0]])
    with torch.inference_mode():
        a = model(short, torch.ones_like(short))
        b = model(padded, (padded != 0).long())
    assert torch.allclose(a, b, atol=1e-6)

def test_param_count_and_output_shape():
    model = TicketClassifier()
    assert sum(p.numel() for p in model.parameters()) == 16_051
    ids = torch.randint(1, 1000, (5, 9))
    assert model(ids, torch.ones_like(ids)).shape == (5, 3)
```

Проверь себя: временно замени тело `masked_mean` на `return h.mean(dim=1)` и запусти тесты. Какие тесты упали (их должно быть два) и почему? Это и есть баг из [урока 07](/directions/llm/lessons/jupyter-pytorch-reading/), пойманный тестами.

### Мини-обучение в ноутбуке

Когда тесты зелёные, вставь в ноутбук ячейку ниже как есть. Это игрушечный «токенизатор» по словам (настоящий BPE будет в модуле 1) и тот самый цикл обучения из четырёх шагов на 12 тикетах Helpdesk.

```python
import torch.nn as nn
from ticket_model import TicketClassifier
from torch_sampler import softmax_t

LABELS = ["Доставка", "Оплата", "Возврат"]
TICKETS = [
    ("где мой заказ уже неделя", 0), ("курьер не приехал сегодня", 0),
    ("когда доставят заказ", 0), ("трек номер не работает посылка потерялась", 0),
    ("деньги списали дважды", 1), ("не проходит оплата картой", 1),
    ("нужен счет для оплаты", 1), ("оплатил но заказ не подтвержден", 1),
    ("хочу вернуть товар", 2), ("пришел брак верните деньги", 2),
    ("как оформить возврат", 2), ("товар не подошел хочу вернуть", 2),
]

vocab = {"<pad>": 0, "<unk>": 1}
for text, _ in TICKETS:
    for w in text.split():
        vocab.setdefault(w, len(vocab))

def encode(texts):
    rows = [[vocab.get(w, 1) for w in t.split()] for t in texts]
    T = max(len(r) for r in rows)
    ids = torch.tensor([r + [0] * (T - len(r)) for r in rows])   # дописываем padding
    return ids, (ids != 0).long()                               # ids и attention_mask

torch.manual_seed(0)
ids, mask = encode([t for t, _ in TICKETS])
y = torch.tensor([label for _, label in TICKETS])
print("ids", tuple(ids.shape), "vocab", len(vocab))   # подпиши: что здесь B и T?

model = TicketClassifier(vocab_size=len(vocab), dim=16, n_classes=3)
opt = torch.optim.AdamW(model.parameters(), lr=0.01)
loss_fn = nn.CrossEntropyLoss()

model.train()
for step in range(61):
    opt.zero_grad()
    loss = loss_fn(model(ids, mask), y)
    loss.backward()
    opt.step()
    if step % 20 == 0:
        print(step, round(loss.item(), 4))

model.eval()
new = ["курьер потерял мой заказ", "хочу вернуть деньги за брак", "списали деньги дважды за заказ"]
with torch.inference_mode():
    nid, nmask = encode(new)
    probs = softmax_t(model(nid, nmask))
for t, p in zip(new, probs):
    print(t, "->", LABELS[p.argmax()], [round(v, 2) for v in p.tolist()])
```

Пример вывода (у тебя числа могут чуть отличаться в зависимости от версии PyTorch):

```text
ids (12, 6) vocab 41
0 1.1084
20 0.4189
40 0.0966
60 0.0243
курьер потерял мой заказ -> Доставка [0.94, 0.05, 0.01]
хочу вернуть деньги за брак -> Возврат [0.01, 0.19, 0.81]
списали деньги дважды за заказ -> Оплата [0.02, 0.96, 0.01]
```

Обрати внимание на второй тикет: 0.19 у «Оплаты». Слово «деньги» в обучающих данных встречалось и в оплате, и в возврате, и модель честно сомневается. Это ровно та уверенность, по которой твой `route_ticket` из урока 05 решал, отдавать тикет автомату или человеку.

## 6. Часть 4: настоящая LLM и генерация своим сэмплером

Берём маленькую открытую модель **Qwen2.5-0.5B-Instruct** (около 0,5 млрд параметров, скачивается примерно 1 ГБ, работает на CPU). Новая ячейка:

```python
from transformers import AutoTokenizer, AutoModelForCausalLM
from torch_sampler import softmax_t, sample_next_t

name = "Qwen/Qwen2.5-0.5B-Instruct"
tok = AutoTokenizer.from_pretrained(name)
llm = AutoModelForCausalLM.from_pretrained(name, dtype=torch.float32).eval()
# в старых версиях transformers параметр называется torch_dtype=

print("params", sum(p.numel() for p in llm.parameters()))
print("len(tok)", len(tok), "vocab_size", llm.config.vocab_size, "hidden", llm.config.hidden_size)

prompt = "Клиент: Где мой заказ SO0042? Оператор поддержки:"
enc = tok(prompt, return_tensors="pt")
print("input_ids", tuple(enc.input_ids.shape))
print(tok.convert_ids_to_tokens(enc.input_ids[0])[:12])

with torch.inference_mode():
    out = llm(**enc)
print("logits", tuple(out.logits.shape), out.logits.dtype)

probs = softmax_t(out.logits[:, -1, :])          # (1, V) — следующий токен
top = torch.topk(probs, 5, dim=-1)
for p, i in zip(top.values[0], top.indices[0]):
    print(repr(tok.decode(int(i))), round(p.item(), 3))
```

Что у меня получилось (запускал перед публикацией урока):

```text
params 494032768
len(tok) 151665 vocab_size 151936 hidden 896
input_ids (1, 20)
['Ðļ', 'Ð»Ð¸', 'ÐµÐ½ÑĤ', ':', 'ĠÐĵ', 'Ð´Ðµ', 'ĠÐ¼Ð¾Ð¹', 'ĠÐ·Ð°ÐºÐ°Ð·', 'ĠSO', '0', '0', '4']
logits (1, 20, 151936) torch.float32
' С' 0.075
' Д' 0.068
' Н' 0.062
' В' 0.06
' Я' 0.049
```

Теперь свой цикл генерации — то самое, что прячется внутри `llm.generate()`:

```python
def generate(prompt, max_new_tokens=25, **sampling):
    ids = tok(prompt, return_tensors="pt").input_ids     # (1, T)
    start = ids.shape[1]
    g = torch.Generator().manual_seed(0)
    for _ in range(max_new_tokens):
        with torch.inference_mode():
            logits = llm(ids).logits[:, -1, :]            # (1, V)
        nxt = sample_next_t(logits, generator=g, **sampling)   # (1,)
        ids = torch.cat([ids, nxt.unsqueeze(-1)], dim=-1)      # (1, T+1)
        if nxt.item() == tok.eos_token_id:
            break
    return tok.decode(ids[0, start:], skip_special_tokens=True)

for s in [dict(temperature=0), dict(temperature=0.7, top_p=0.9), dict(temperature=1.5)]:
    print(s, "=>", repr(generate(prompt, **s)))
```

Пример вывода (у тебя случайные варианты могут отличаться):

```text
{'temperature': 0} => ' Спасибо за вашу помощь. Я не могу найти ваш заказ SO0042. Пожалуй'
{'temperature': 0.7, 'top_p': 0.9} => ' Заказы от SO0042? Давайте проверим, есть ли у вас доступ к этому заказ'
{'temperature': 1.5} => ' ZAAA меняключения. Д责асера - обращение executing incorrect check address mapping can lead to request we going to XXX'
```

::: note
Посмотри на три вещи. **Первое:** короткая русская фраза превратилась в 20 токенов, а странные символы вроде `Ðļ` — это байты UTF-8 кириллицы (byte-level BPE). Русский текст стоит дороже английского — подробно в модуле 1. **Второе:** логитов 151 936, а токенов в словаре 151 665. **Третье:** при temperature 1.5 модель сваливается в мешанину языков — ты видел то же самое на игрушечной модели в уроке 05, а теперь на настоящей.
:::

Обрати внимание: цикл каждый раз заново прогоняет через модель **весь** текст, хотя изменился только последний токен. На 25 токенах это незаметно, а на ответе в 500 токенов — квадратичное замедление. Именно эту проблему решает KV-кэш (модули 1 и 7).

## 7. Подсказки (открывай, если застрял)

<details>
<summary>softmax_t</summary>

Как в NumPy, только `axis` → `dim`, и `max` возвращает пару (значения, индексы): `z = logits / temperature`, затем `z = z - z.max(dim=-1, keepdim=True).values`, `e = torch.exp(z)`, `e / e.sum(dim=-1, keepdim=True)`. Именно `keepdim=True` позволяет одной строкой обработать и `(V,)`, и `(B, V)`.

</details>

<details>
<summary>top_k_filter_t</summary>

`torch.topk(probs, k, dim=-1).values` — отсортированные по убыванию k лучших в каждой строке. Последний из них, `[..., -1:]`, — порог формы `(B, 1)`. Дальше `torch.where(probs >= kth, probs, torch.zeros_like(probs))` и перенормировка по строке.

</details>

<details>
<summary>top_p_filter_t</summary>

1. `sorted_p, idx = torch.sort(probs, dim=-1, descending=True)`
2. `cum = sorted_p.cumsum(dim=-1)`
3. Оставляем вариант, если сумма **до него** ещё меньше top_p: `keep_sorted = (cum - sorted_p) < top_p`. Так самый вероятный остаётся всегда, и не нужна возня со сдвигом на один элемент.
4. Вернуть маску на исходные позиции: `keep = torch.zeros_like(keep_sorted).scatter(-1, idx, keep_sorted)`.
5. `torch.where(keep, probs, 0)` и перенормировка.

Почему `scatter`: `idx[i, j]` говорит, где в исходной строке стоял j-й по величине вариант. `scatter` раскладывает значения обратно по этим адресам.

</details>

<details>
<summary>sample_next_t</summary>

Greedy — `logits.argmax(dim=-1)`, он сразу даёт `(B,)`. Для сэмплинга: `torch.multinomial(probs, num_samples=1, generator=generator).squeeze(-1)`. Для одного вектора `(V,)` multinomial вернёт `(1,)`, и `squeeze(-1)` превратит его в скаляр — это нормально.

</details>

<details>
<summary>masked_mean</summary>

`m = mask.unsqueeze(-1).to(h.dtype)` — форма `(B, T, 1)`, как в пунктах 8–9 разминки. Затем `(h * m).sum(dim=1) / m.sum(dim=1).clamp(min=1)`. `clamp(min=1)` защищает от деления на ноль для пустой строки.

</details>

## 8. Критерии готовности

- [ ] `pytest -q` показывает **11 passed**.
- [ ] В `torch_sampler.py` и `masked_mean` нет циклов по строкам или токенам.
- [ ] Ноутбук проходит **Restart Kernel → Run All** без ошибок.
- [ ] В разминке ты записал свои догадки *до* запуска и знаешь, сколько из 10 угадал.
- [ ] Ты видел, какие тесты падают с наивным `h.mean(dim=1)`.
- [ ] Часть 4 запущена: в ноутбуке есть top-5 следующих токенов и три варианта генерации.

## 9. Вопросы по итогам

1. Сколько из 10 форм в разминке ты угадал? На каких ошибся и почему (одной фразой на каждую)?
2. Какие два теста упали при наивном `h.mean(dim=1)`? Объясни своими словами, как этот баг выглядел бы в продакшене у ассистента Odoo, который классифицирует тикеты батчами.
3. В части 4 `len(tok)` = 151 665, а последняя ось логитов — 151 936. Как ты думаешь, откуда разница и что делать с логитами «лишних» позиций? (Здесь можно поискать ответ — это полезный навык.)
4. Модель Qwen2.5-0.5B загружена в float32. Сколько примерно памяти занимают её веса? А в bfloat16? Посчитай из строчки `params`.
5. Твоя функция `generate` на каждом шаге заново прогоняет весь текст. Если промпт — 1 000 токенов, а ответ — 200, сколько токенов модель обработает суммарно? Во сколько раз меньше было бы, если бы обрабатывался только новый токен?
