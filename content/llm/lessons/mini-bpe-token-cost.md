---
title: 'Практика: мини-BPE, сравнение токенизаторов и оценка стоимости промпта'
slug: mini-bpe-token-cost
direction: llm
module: how-llms-work
order: 20
level: basic
kind: practice
est_minutes: 60
summary: 'Практика: учебный мини-BPE с тестами, сравнение токенизаторов o200k и cl100k на тикетах и оценка стоимости промпта и остатка окна контекста.'
outcomes:
- Обучение мини-BPE и кодирование нового слова
- Сравнение токенизаторов tiktoken на реальных текстах
- Расчёт стоимости промпта и остатка окна контекста
- Тесты с pytest.approx для денежных величин
prerequisites: []
tags:
- llm
- tokenization
- bpe
- tiktoken
- pytest
- practice
applies_to: []
sources: []
status: published
updated: 2026-12-09
lang: ru
---

*Практика · около 1,5 часа · Python 3.10+, tiktoken, pytest*

В [уроке 10](/directions/llm/lessons/tokenization-bpe/) мы руками прошли пять слияний на корпусе `order / orders / reorder` и посмотрели, почему русский, артикулы и XML «дороже» английского. В этом уроке это нужно написать в коде: учебный мини-BPE с теми же правилами, сравнение двух настоящих словарей tiktoken на тикетах Odoo и оценка стоимости промпта Helpdesk — те самые $1.62 / $8.46 / $46.62 / $777 из теории ты получишь из функций, а не из таблицы.

::: note
**Что получится в конце:** папка `llm-bpe/` с двумя модулями (`bpe.py`, `budget.py`) и тестами. Цель — **15 passed**. Плюс заполненная таблица эксперимента и ответы на 5 вопросов.
:::

## 0. План на полтора часа

| Шаг | Что делаешь | Время |
| --- | --- | --- |
| 1 | Окружение | 5 мин |
| 2 | Часть 1: мини-BPE до зелёных тестов | 40 мин |
| 3 | Часть 2: сравнение токенизаторов | 20 мин |
| 4 | Часть 3: стоимость промпта Helpdesk | 15 мин |
| 5 | Таблица эксперимента и ответы на вопросы | 10 мин |

Застрял на функции дольше 10 минут — открой подсказки в разделе 8. Смысл задания в механике BPE и в том, чтобы считать токены той моделью, в которую идёшь, а не в борьбе с индексами.

## 1. Подготовка

```bash
mkdir llm-bpe && cd llm-bpe
python3 -m venv .venv && source .venv/bin/activate
pip install tiktoken pytest
```

Структура папки к концу урока:

```text
llm-bpe/
├── bpe.py          # часть 1 — пишешь ты
├── test_bpe.py     # тесты к части 1 — копируешь как есть
├── budget.py       # части 2 и 3 — пишешь ты
└── test_budget.py  # тесты к частям 2 и 3 — копируешь как есть
```

## 2. Часть 1: учебный мини-BPE (bpe.py)

Это не byte-level BPE из gpt-4o. Это тот же учебный алгоритм, что в уроке 10: слово режется на буквы, в конец клеится маркер `</w>`, на каждом шаге сливается самая частая соседняя пара, при равенстве берётся пара, которая раньше по алфавиту (в Python это просто меньший кортеж `(a, b)`). Слияния учатся на корпусе, а кодирование нового слова только применяет уже выученный список — частоты заново не считаются.

Это важное различие. Обучение смотрит на корпус и решает, что клеить. Кодирование уже ничего не «придумывает»: идёт по списку слияний сверху вниз и применяет каждое, если пара встретилась. Поэтому слово, которого не было в корпусе (например, `preorder`), всё равно собирается из известных кусков, а не падает с UNK.

Правила, которые должны совпасть с [уроком 10](/directions/llm/lessons/tokenization-bpe/):

- пары считаются **только внутри слова**, не через пробел и не между соседними словами корпуса;
- частота пары — сумма по словам с учётом того, сколько раз слово встретилось (`order` вносит пару не 1 раз, а 6);
- слияние идёт слева направо и непересекающе: `aaa` плюс пара `(a, a)` даёт `aa + a`, а не `a + aa`;
- `encode_text` режет строку через `str.split()` и кодирует каждое слово отдельно. Учебный BPE не приклеивает пробел к токену — в этом он специально проще, чем o200k. Разницу ты увидишь в части 2.

Скопируй заготовку и замени каждый `raise NotImplementedError` на реализацию.

```python
from collections import Counter

EOW = "</w>"

def word_to_symbols(word: str) -> tuple[str, ...]:
    """Слово -> кортеж символов с маркером конца слова.

    'order' -> ('o', 'r', 'd', 'e', 'r', '</w>')
    Для пустой строки верни просто ('</w>',).
    """
    raise NotImplementedError

def get_stats(seqs: dict[tuple[str, ...], int]) -> Counter:
    """Частоты соседних пар внутри последовательностей.

    seqs: отображение «кортеж символов -> сколько раз такое слово встретилось».
    Пара (a, b) получает +freq за каждое соседство внутри этого слова.
    """
    raise NotImplementedError

def merge_seq(seq: tuple[str, ...], pair: tuple[str, str]) -> tuple[str, ...]:
    """Склеивает все непересекающиеся вхождения пары, слева направо.

    Новый токен — конкатенация a + b, как строка. Например,
    ('o', 'r', 'd', 'e', 'r', '</w>') и pair=('d', 'e')
    -> ('o', 'r', 'de', 'r', '</w>').
    """
    raise NotImplementedError

def best_pair(stats: Counter) -> tuple[str, str] | None:
    """Самая частая пара. При равенстве частоты — меньший кортеж (a, b).

    Если stats пустой, верни None.
    Подсказка: min(stats, key=...).
    """
    raise NotImplementedError

def train_bpe(word_freqs: dict[str, int], num_merges: int) -> list[tuple[str, str]]:
    """Учит список слияний. Пустые слова и частоты <= 0 пропускай.

    На каждом шаге: get_stats -> best_pair -> merge_seq во всех словах.
    Верни список пар длиной не больше num_merges (короче, если пары кончились).
    """
    raise NotImplementedError

def apply_bpe(word: str, merges: list[tuple[str, str]]) -> list[str]:
    """Кодирует одно слово: старт из букв, затем слияния в выученном порядке."""
    raise NotImplementedError

def encode_text(text: str, merges: list[tuple[str, str]]) -> list[str]:
    """Режет text.split() и кодирует каждое слово. Границу слов не клеит."""
    raise NotImplementedError

def decode_tokens(tokens: list[str]) -> str:
    """Собирает текст обратно: токены склеиваются, '</w>' заменяется пробелом между словами.

    decode_tokens(encode_text(s, merges)) должен давать ' '.join(s.split()).
    """
    raise NotImplementedError
```

## 3. Тесты к части 1 (test_bpe.py)

Скопируй как есть и запусти `pytest -q test_bpe.py`. Цель этой части — **9 passed**. Первые тесты сверяют твой код с таблицей слияний из урока 10: после пяти шагов `order` — один токен, `orders = order + s`, `reorder = r + e + order`.

```python
from collections import Counter

from bpe import (
    EOW,
    apply_bpe,
    best_pair,
    decode_tokens,
    encode_text,
    get_stats,
    merge_seq,
    train_bpe,
    word_to_symbols,
)

CORPUS = {"order": 6, "orders": 3, "reorder": 1}

def test_word_to_symbols_adds_eow():
    assert word_to_symbols("order") == ("o", "r", "d", "e", "r", EOW)

def test_initial_pair_counts():
    seqs = {word_to_symbols(w): f for w, f in CORPUS.items()}
    stats = get_stats(seqs)
    assert stats[("o", "r")] == 10
    assert stats[("r", "d")] == 10
    assert stats[("d", "e")] == 10
    assert stats[("e", "r")] == 10
    assert stats[("r", EOW)] == 7
    assert stats[("r", "s")] == 3
    assert stats[("s", EOW)] == 3
    assert stats[("r", "e")] == 1
    assert stats[("e", "o")] == 1
    # пары считаются только внутри слова
    assert ("r", "r") not in stats  # конец order и начало reorder не соседствуют

def test_first_five_merges_match_monday():
    merges = train_bpe(CORPUS, 5)
    assert merges == [
        ("d", "e"),
        ("de", "r"),
        ("o", "r"),
        ("or", "der"),
        ("order", EOW),
    ]

def test_encode_monday_words_after_five_merges():
    merges = train_bpe(CORPUS, 5)
    assert apply_bpe("order", merges) == ["order" + EOW]
    assert apply_bpe("orders", merges) == ["order", "s", EOW]
    assert apply_bpe("reorder", merges) == ["r", "e", "order" + EOW]

def test_decode_roundtrip():
    merges = train_bpe(CORPUS, 5)
    tokens = encode_text("reorder orders", merges)
    assert decode_tokens(tokens) == "reorder orders"

def test_unseen_word_is_composed():
    merges = train_bpe(CORPUS, 5)
    # preorder не было в корпусе — собирается из известных кусков
    assert apply_bpe("preorder", merges) == ["p", "r", "e", "order" + EOW]

def test_no_merge_across_spaces():
    merges = [("a", "b")]
    tokens = encode_text("a b", merges)
    assert tokens == ["a", EOW, "b", EOW]

def test_tie_break_is_lexicographic():
    stats = Counter({("a", "c"): 4, ("a", "b"): 4, ("x", "y"): 3})
    assert best_pair(stats) == ("a", "b")

def test_merge_seq_left_to_right_non_overlapping():
    # aaa + пара (a, a) -> "aa", "a", а не "a", "aa"
    assert merge_seq(("a", "a", "a"), ("a", "a")) == ("aa", "a")
```

Когда эти 9 тестов зелёные, ты своими глазами увидишь ещё одну вещь, которой не было в теории. Запусти в интерпретаторе:

```python
from bpe import train_bpe, apply_bpe

merges = train_bpe({"order": 6, "orders": 3, "reorder": 1}, 5)
print(apply_bpe("preorder", merges))
print(apply_bpe("ordering", merges))
```

::: note
`preorder` не был в корпусе, но собрался как `p + r + e + order`. Словарный токенизатор (по целым словам) здесь вернул бы UNK. В этом весь смысл subword: редкое и даже новое слово не обнуляется, а собирается из известных кусков. Если бы в корпусе было достаточно `orders` и ты продолжил обучение, следующим слиянием стал бы целый `orders` — как мы обсуждали в [уроке 10](/directions/llm/lessons/tokenization-bpe/).
:::

## 4. Часть 2: сравнение настоящих токенизаторов (budget.py)

Мини-BPE — учебный станок. В проде ты считаешь токены словарём **той** модели, в которую идёт запрос. В этом уроке два словаря из урока 10: `o200k_base` (gpt-4o и gpt-4o-mini) и более старый `cl100k_base` (gpt-4 / gpt-3.5). Один и тот же текст на них может стоить по-разному — особенно русский.

Напиши функции ниже в `budget.py`. Для кусков токенов декодируй **по одному id**: `enc.decode([i])` для каждого i. Если вызвать `enc.decode(ids)` на всём списке, ты снова получишь исходную строку и не увидишь границы.

```python
from __future__ import annotations

import tiktoken

# Тарифы из урока 10, официальный прайс OpenAI на ноябрь 2026.
PRICES = {
    "gpt-4o-mini": {"in": 0.15, "out": 0.60},
    "gpt-4o": {"in": 2.50, "out": 10.00},
}

ENCODINGS = {
    "gpt-4o-mini": "o200k_base",
    "gpt-4o": "o200k_base",
    "gpt-4": "cl100k_base",
}

def get_encoding(name: str):
    """name — имя словаря (o200k_base / cl100k_base) или модели (gpt-4o-mini, gpt-4)."""
    if name in ENCODINGS:
        name = ENCODINGS[name]
    return tiktoken.get_encoding(name)

def encode_pieces(text: str, encoding_name: str) -> list[str]:
    """Список кусков, как их видит токенизатор: по одному decode на каждый id."""
    raise NotImplementedError

def count_tokens(text: str, encoding_name: str) -> int:
    raise NotImplementedError

def compare_counts(texts: dict[str, str], encoding_names: list[str]) -> list[dict]:
    """Для каждого текста — число токенов в каждом словаре.

    Верни список словарей в том же порядке, что texts.
    У каждого: ключ 'label' (ключ из texts), 'chars' (len(text))
    и по ключу на каждое имя из encoding_names — int.
    """
    raise NotImplementedError

def request_cost(n_in: int, n_out: int, price_in: float, price_out: float) -> float:
    """Стоимость одного запроса в долларах. Цены — за 1M токенов."""
    raise NotImplementedError

def monthly_cost(
    tickets_per_day: int,
    days: int,
    n_in: int,
    n_out: int,
    price_in: float,
    price_out: float,
) -> float:
    """tickets_per_day * days запросов с одинаковыми n_in / n_out."""
    raise NotImplementedError

def remaining_context(n_in: int, reserved_out: int, window: int = 128_000) -> int:
    """Сколько входных токенов ещё влезает, если под ответ резервируем reserved_out.

    Отрицательное число означает, что уже не влезает.
    """
    raise NotImplementedError
```

## 5. Тесты к частям 2 и 3 (test_budget.py)

Скопируй как есть и запусти `pytest -q` уже в всей папке. Вместе с частью 1 цель — **15 passed**. Цифры в тестах — те же, что получаются через tiktoken; тарифы и сценарии A/B/C — из урока 10. Для денег используй сравнение через `pytest.approx`: `6000 * 0.00777` в float не всегда «ровно 46.62», если считать иначе.

```python
import pytest

from budget import (
    PRICES,
    compare_counts,
    count_tokens,
    encode_pieces,
    monthly_cost,
    remaining_context,
    request_cost,
)

RU = "Клиент пишет: не проводится заказ продажи SO/00123, в журнале ошибка 'No appropriate journal found'."
EN = "Customer says: sale order SO/00123 is not posting, log error 'No appropriate journal found'."
XML = "<record id='sale.order' model='ir.model'>"

def test_o200k_counts_from_lesson_10():
    assert count_tokens("sale order", "o200k_base") == 2
    assert count_tokens("заказ продажи", "o200k_base") == 3
    assert count_tokens("SO/00123", "o200k_base") == 4
    assert count_tokens("INV/00045", "o200k_base") == 4
    assert count_tokens(RU, "o200k_base") == 24
    assert count_tokens(EN, "o200k_base") == 21
    assert count_tokens(XML, "o200k_base") == 12

def test_cl100k_russian_is_more_expensive():
    assert count_tokens(RU, "cl100k_base") == 35
    assert count_tokens(EN, "cl100k_base") == 21
    assert count_tokens("привет", "cl100k_base") == 4
    assert count_tokens("привет", "o200k_base") == 2

def test_sku_splits_into_four_pieces():
    assert encode_pieces("SO/00123", "o200k_base") == ["SO", "/", "001", "23"]
    assert encode_pieces("INV/00045", "o200k_base") == ["INV", "/", "000", "45"]

def test_compare_table_has_both_encodings():
    rows = compare_counts({"ru": RU, "en": EN}, ["o200k_base", "cl100k_base"])
    assert len(rows) == 2
    assert rows[0]["label"] == "ru"
    assert rows[0]["o200k_base"] == 24
    assert rows[0]["cl100k_base"] == 35
    assert rows[1]["o200k_base"] == 21
    assert rows[1]["cl100k_base"] == 21

def test_costs_match_lesson_10():
    mini = PRICES["gpt-4o-mini"]
    full = PRICES["gpt-4o"]
    a = request_cost(1000, 200, mini["in"], mini["out"])
    b = request_cost(8600, 200, mini["in"], mini["out"])
    c = request_cost(51000, 200, mini["in"], mini["out"])
    c4o = request_cost(51000, 200, full["in"], full["out"])
    assert a == pytest.approx(0.00027)
    assert b == pytest.approx(0.00141)
    assert c == pytest.approx(0.00777)
    assert c4o == pytest.approx(0.1295)
    assert monthly_cost(200, 30, 1000, 200, mini["in"], mini["out"]) == pytest.approx(1.62)
    assert monthly_cost(200, 30, 8600, 200, mini["in"], mini["out"]) == pytest.approx(8.46)
    assert monthly_cost(200, 30, 51000, 200, mini["in"], mini["out"]) == pytest.approx(46.62)
    assert monthly_cost(200, 30, 51000, 200, full["in"], full["out"]) == pytest.approx(777.0)

def test_remaining_context():
    assert remaining_context(1000, 200, window=128_000) == 126_800
    assert remaining_context(120_000, 16_384, window=128_000) < 0
```

::: warning
`remaining_context(120_000, 16_384)` отрицательный: 120k входа плюс зарезервированные 16 384 выходных токена уже не влезают в 128k. В проде это не «ну почти влезло», а отказ API или молча обрезанный хвост системной инструкции. Резать нужно по id, оставляя запас под ответ.
:::

## 6. Часть 3: эксперимент — сколько стоит живой промпт

Тесты проверяют формулы на круглых числах из урока 10. Теперь прогони **настоящий** короткий промпт Helpdesk через свои функции и заполни таблицу. Считать руками «на глаз» нельзя: только `count_tokens` и `monthly_cost`.

```python
from budget import PRICES, count_tokens, monthly_cost

SYSTEM = (
    "Ты ассистент Helpdesk в Odoo. Отвечай кратко на русском, "
    "опирайся только на тикет и политику компании. Не выдумывай id заказов."
)
TICKET = (
    "Клиент пишет: не проводится заказ продажи SO/00123, в журнале "
    "ошибка 'No appropriate journal found'. Счёт выставлен, склад списал резерв. "
    "Что проверить?"
)
POLICY = (
    "Политика: если в журнале нет подходящего journal, сначала проверить "
    "company_id заказа, тип журнала (sale) и активность дневника. "
    "Не предлагать удалять проводки без подтверждения бухгалтера."
)

short = SYSTEM + "\n\n" + TICKET
full = short + "\n\n" + POLICY
mini = PRICES["gpt-4o-mini"]

for name, text in {"short": short, "full": full}.items():
    n = count_tokens(text, "o200k_base")
    n_old = count_tokens(text, "cl100k_base")
    print(name, "chars", len(text), "est4", len(text) // 4,
          "o200k", n, "cl100k", n_old,
          "usd/mo", monthly_cost(200, 30, n, 200, mini["in"], mini["out"]))
```

Заполни (числа возьми из вывода, не из памяти):

| Вариант | символов | chars/4 | o200k | cl100k | $/мес mini, 200 ток. ответа, 6000 запр. |
| --- | --- | --- | --- | --- | --- |
| SYSTEM + TICKET |  |  |  |  |  |
| • POLICY |  |  |  |  |  |
| C из урока 10 (51 000 входа, gpt-4o-mini) | — | — | 51000 | — | 46.62 |
| C, но gpt-4o | — | — | 51000 | — | 777 |

Посмотри также куски `encode_pieces(short, "o200k_base")`: где пробел приклеился к слову, как распался `SO/00123`, не разрезало ли русское слово так же мелко, как на cl100k. Сравни с учебным `encode_text`: там пробел — граница слов, здесь — часть токена.

## 7. Вопросы

1. После пяти слияний `orders` — это `order + s`, а не один токен. Что должно измениться в корпусе или в числе шагов, чтобы `orders` стал атомом? А `reorder`?
2. `preorder` не было в обучающем корпусе. Как его собрал твой BPE? Что вернул бы токенизатор «по целым словам» и почему это плохо для артикулов вроде `SO/00124`, которых модель никогда не видела?
3. На cl100k русский тикет — 35 токенов, английский с той же мыслью — 21. На o200k разрыв уже 24 против 21. Что из этого следует, когда выбираешь модель для русскоязычного ассистента Odoo?
4. Сравни `len(text) // 4` и реальный o200k на коротком промпте из раздела 6. Насколько соврала оценка? Почему резать «первые N символов» опасно, даже если число случайно близко?
5. Сценарий C на gpt-4o — $777 в месяц, на mini — $46.62. Что ты вырежешь из промпта первым, и почему «просто возьмём модель подешевле» — не полное решение?

## 8. Подсказки

<details>
<summary>Подсказка: get_stats и частоты</summary>

Иди по каждому слову, по каждой паре соседних символов `seq[i], seq[i+1]`, и добавляй не 1, а частоту этого слова. Иначе корпус `order × 6` схлопнется до одного вхождения, и первая пара будет не та. `Counter` здесь удобен: `stats[(a, b)] += freq`.

</details>

<details>
<summary>Подсказка: train_bpe и порядок слияний</summary>

На каждом шаге пересчитывай статистики заново — после слияния `de` пара `der` появляется только на следующем круге. Кодирование (`apply_bpe`) не считает частоты: оно просто применяет уже готовый список `merges` по очереди. Если в `apply_bpe` снова вызывать `best_pair`, это уже другой алгоритм, и тест с `preorder` поедет.

</details>

<details>
<summary>Подсказка: ничья и merge слева направо</summary>

Для ничьей сработает `min(stats, key=lambda p: (-stats[p], p))`: сначала большая частота, при равенстве меньший кортеж. В [уроке 10](/directions/llm/lessons/tokenization-bpe/) среди `de, er, or, rd` (все по 10) первой как раз идёт `de`. В `merge_seq` цикл с индексом: нашёл пару — склеил и перешагнул на два символа, иначе сдвинулся на один. Так `('a','a','a')` плюс `(a,a)` даёт `('aa','a')`.

</details>

<details>
<summary>Подсказка: decode и стоимость</summary>

В `decode_tokens` удобно копить токены в буфер, пока не встретится кусок, который оканчивается на `</w>`: это конец слова, буфер склеивается, маркер снимается, слово уходит в список. Несколько слов соединяются пробелом. Формула цены: `n_in * price_in / 1_000_000 + n_out * price_out / 1_000_000`. Месяц — это просто `tickets_per_day * days` таких запросов. Сравнивай через `pytest.approx`.

</details>
