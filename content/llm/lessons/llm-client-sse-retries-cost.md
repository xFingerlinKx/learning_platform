---
title: 'Практика: свой клиент к OpenAI и Anthropic — SSE, ретраи, лимиты и стоимость'
slug: llm-client-sse-retries-cost
direction: llm
module: api-prompting
order: 20
level: basic
kind: practice
est_minutes: 60
summary: 'Практика: свой клиент к OpenAI и Anthropic с разбором SSE, ретраями, обработкой лимитов и подсчётом стоимости, с тестами на pytest.'
outcomes:
- Подготовка
- 'Архитектура: почему транспорт передаётся снаружи'
- Заготовка llm_[client.py](http://client.py)
- Тесты test_llm_[client.py](http://client.py)
prerequisites: []
tags:
- llm
- api
- sse
- retries
- pytest
- practice
applies_to: []
sources: []
status: published
updated: 2026-12-20
lang: ru
---

*Практика · около 1,5 часа*

В [уроке 22](/directions/llm/lessons/openai-anthropic-api-basics/) мы разобрали, как устроен разговор с LLM по сети: два формата запросов, SSE-стриминг, какие ошибки повторять, full jitter, retry-after, двойные ретраи и лимиты RPM/TPM. Сегодня ты всё это **напишешь руками**: маленький клиент, который одинаково говорит с OpenAI и Anthropic, сам разбирает поток, ретраит правильные ошибки, не превышает лимиты и считает деньги.

Зачем писать то, что уже есть в SDK? Чтобы понимать, что SDK делает за тебя и где он не поможет. На собеседовании спрашивают именно это: «что будет, если поток оборвётся на середине», «почему ваши ретраи положили провайдера», «как вы считаете стоимость по фичам». А в капстоуне (AI-ассистент для Odoo) этот слой — шлюз к LLM — понадобится в любом случае: логирование usage, лимиты и переключение провайдера живут именно там.

::: note
**Цель:** `pytest -q` показывает **30 passed**. Ключ API не нужен: все тесты идут против фейкового сервера, который отдаёт заранее заготовленные ответы и ошибки. Нужны только Python 3.10+ и pytest. Математика — сложение, умножение и степени двойки.
:::

## 0. План на полтора часа

| Время | Что делаем |
| --- | --- |
| 5 мин | Подготовка, запуск тестов (все красные — это нормально) |
| 15 мин | Части 1–2: запрос и ответ в двух форматах |
| 20 мин | Части 3–4: разбор SSE руками и поток → текст |
| 15 мин | Части 5–6: ошибки, задержки, лимитер |
| 25 мин | Части 7–8: стоимость и сам клиент |
| 10 мин | Эксперимент и вопросы |

Если не успеваешь — сделай части 1–5 и 8 (без лимитера и стоимости клиент тоже работает), остальное доделай позже.

## 1. Подготовка

```bash
mkdir llm-client && cd llm-client
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install pytest
# создай llm_client.py и test_llm_client.py из разделов 3 и 4
pytest -q                      # 30 failed — начинаем
```

Работай в WSL (Ubuntu) на рабочем ноутбуке — там же, где твои проекты в \~/itra, только в отдельной папке.

## 2. Архитектура: почему транспорт передаётся снаружи

Клиент не ходит в сеть сам. Он получает функцию **transport(url, headers, body, stream) → Response** и вызывает её. В тестах это `FakeServer` со списком заготовленных ответов, в бою — настоящий HTTP (бонус в разделе 15). Так же, как и время: `sleep` и `clock` тоже передаются снаружи, поэтому тест «подождали 0,5 с, потом 1 с» выполняется мгновенно.

```txt
LLMClient.complete(messages)
   │  build_request       — формат провайдера (часть 1)
   │  RateLimiter         — ждём, если упрёмся в RPM/TPM (часть 6)
   │  transport(...)      — фейковый сервер или настоящий HTTP
   │  to_api_error / backoff_delay — ретраи (часть 5)
   │  parse_response      — единый Completion (часть 2)
   └─ CostLog             — сколько стоило и чья это фича (часть 7)

LLMClient.stream(messages)
   │  ... то же до ответа 200 ...
   │  parse_sse           — строки → события (часть 3)
   └─ stream_deltas       — события → куски текста + итоговый Completion (часть 4)
```

::: note
**Аналогия из Odoo.** В тестах Odoo ты наверняка подменял `requests.post` через `patch`, чтобы не дёргать внешний сервис. Здесь то же самое, но честнее: зависимость явная, её не нужно «патчить» по имени модуля. Это обычный dependency injection, и именно так устроены httpx.MockTransport и тестовые клиенты SDK.
:::

Все ответы фейкового сервера — в точности той формы, что отдают настоящие API (сверь с разделами 2–3 урока 22). Модели называются `model-small` и `model-large`, а цены в части 7 — **условные**, только для упражнения.

## 3. Заготовка llm\_[client.py](http://client.py)

Типы, исключения и `estimate_tokens` уже готовы. Тебе нужно заменить каждый `raise NotImplementedError` на реализацию — контракт описан в docstring.

```py
"""Урок 23. Свой клиент к LLM для OpenAI и Anthropic — без SDK, с тестами на фейковом сервере."""
from __future__ import annotations

import json
import math
import random
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Iterable, Iterator, Protocol

ANTHROPIC_VERSION = "2023-06-01"
BASE_URLS = {
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com/v1",
}

# ---------- Типы (готовые, менять не нужно) ----------

@dataclass
class Completion:
    text: str
    stop: str              # "end" | "length" | "tool" | "other"
    input_tokens: int
    output_tokens: int
    model: str
    provider: str
    attempts: int = 1      # сколько HTTP-запросов ушло на этот вызов

@dataclass
class SSEEvent:
    event: str | None      # значение строки "event:", если была
    data: str              # строки "data:", склеенные через "\n"

@dataclass
class Response:
    status: int
    headers: dict = field(default_factory=dict)   # ключи в нижнем регистре
    body: dict | None = None                      # JSON обычного ответа или ошибки
    lines: list[str] | None = None                # строки SSE для streaming

class Transport(Protocol):
    def __call__(self, url: str, headers: dict, body: dict, stream: bool) -> Response: ...

class LLMError(Exception):
    pass

class APIError(LLMError):
    def __init__(self, status: int, message: str, retry_after: float | None = None,
                 retryable: bool = False):
        super().__init__(f"{status}: {message}")
        self.status = status
        self.retry_after = retry_after
        self.retryable = retryable

class TransportTimeout(LLMError):
    """Таймаут соединения или чтения — транспорт бросает его сам."""

class StreamInterrupted(LLMError):
    def __init__(self, message: str, partial_text: str = ""):
        super().__init__(message)
        self.partial_text = partial_text

# ---------- Часть 1. Запрос ----------

def build_request(provider: str, model: str, messages: list[dict], *, max_tokens: int,
                  api_key: str, temperature: float | None = None,
                  stream: bool = False) -> tuple[str, dict, dict]:
    """Вернуть (url, headers, body) для POST-запроса.

    openai:    url = BASE_URLS["openai"] + "/chat/completions";
               headers: authorization = "Bearer <key>", content-type;
               body: model, messages (system остаётся внутри), max_tokens;
               при stream=True ещё stream=True и stream_options={"include_usage": True}.
    anthropic: url = BASE_URLS["anthropic"] + "/messages";
               headers: x-api-key, anthropic-version, content-type;
               все system-сообщения склеить через "\n\n" в body["system"] (если они есть),
               в body["messages"] — только user/assistant; при stream=True — stream=True.
    temperature кладём в body, только если она не None. Другой provider -> ValueError.
    """
    raise NotImplementedError

# ---------- Часть 2. Ответ ----------

OPENAI_STOP = {"stop": "end", "length": "length", "tool_calls": "tool", "function_call": "tool"}
ANTHROPIC_STOP = {"end_turn": "end", "stop_sequence": "end", "max_tokens": "length",
                  "tool_use": "tool"}

def parse_response(provider: str, raw: dict) -> Completion:
    """Сырой JSON ответа -> Completion. Неизвестная причина остановки -> "other".

    У Anthropic текст — это склейка всех блоков type == "text" (блоки tool_use пропускаем).
    """
    raise NotImplementedError

# ---------- Часть 3. Разбор SSE ----------

def parse_sse(lines: Iterable[str]) -> Iterator[SSEEvent]:
    """Строки потока -> события SSE.

    - пустая строка завершает событие (если в нём были data);
    - строка, начинающаяся с ":", — комментарий (keep-alive), пропустить;
    - "имя: значение" или "имя:значение" — один пробел после двоеточия срезается;
    - event: задаёт имя события, несколько data: склеиваются через "\n";
    - концы строк "\r\n" и "\n" нужно срезать;
    - событие без завершающей пустой строки (поток оборвался) — отбросить.
    """
    raise NotImplementedError

# ---------- Часть 4. Поток -> текст + итоговый Completion ----------

def stream_deltas(provider: str, events: Iterable[SSEEvent]) -> Iterator[str | Completion]:
    """Отдавать куски текста (str) по мере прихода, а в самом конце — один Completion.

    openai: "[DONE]" — конец; текст в choices[i].delta.content; finish_reason в одном из
            чанков; usage — в последнем чанке с пустым choices.
    anthropic: message_start (model, usage), content_block_delta с delta.type == "text_delta",
            message_delta (stop_reason и НАКОПИТЕЛЬНЫЙ usage.output_tokens), message_stop — конец;
            ping и прочие события игнорировать; событие error -> StreamInterrupted.
    Если поток кончился без финального события или без причины остановки ->
    StreamInterrupted(message, partial_text=уже полученный текст).
    """
    raise NotImplementedError

# ---------- Часть 5. Ошибки и задержки ----------

RETRYABLE_STATUS = {408, 409, 429, 500, 502, 503, 504, 529}

def parse_retry_after(headers: dict) -> float | None:
    """Заголовок retry-after в секундах (float). Нет заголовка или это HTTP-дата -> None."""
    raise NotImplementedError

def to_api_error(resp: Response) -> APIError:
    """Ответ с ошибкой -> APIError.

    Тело ошибки: {"error": {"type": ..., "code": ..., "message": ...}}.
    retryable = статус в RETRYABLE_STATUS и код не "insufficient_quota"
    (кончились деньги — ждать бесполезно). retry_after — из заголовков.
    """
    raise NotImplementedError

def backoff_delay(attempt: int, *, base: float = 0.5, cap: float = 20.0, rng=random) -> float:
    """Full jitter: случайное число от 0 до min(cap, base * 2**attempt). attempt = 0, 1, 2, ..."""
    raise NotImplementedError

# ---------- Часть 6. Лимиты ----------

class RateLimiter:
    """Скользящее окно 60 секунд: не больше rpm запросов и tpm токенов в любом окне."""

    def __init__(self, rpm: int, tpm: int, clock: Callable[[], float] = time.monotonic):
        self.rpm, self.tpm, self.clock = rpm, tpm, clock
        self.log: deque[tuple[float, int]] = deque()   # (время, токены) отправленных запросов

    def wait_time(self, tokens: int) -> float:
        """Сколько секунд подождать, чтобы запрос на tokens влез в оба лимита (0 — можно сразу).

        Запись, сделанная в момент ts, перестаёт учитываться в момент ts + 60.
        tokens > tpm -> ValueError (такой запрос не влезет никогда).
        """
        raise NotImplementedError

    def record(self, tokens: int) -> None:
        """Запомнить, что запрос на tokens отправлен сейчас."""
        raise NotImplementedError

def plan_capacity(rpm: float, itpm: float, otpm: float, in_tokens: float, out_tokens: float,
                  latency_s: float) -> dict:
    """Разбор из урока 22: {"requests_per_min", "bottleneck": "rpm"|"itpm"|"otpm", "concurrency"}.

    concurrency — по закону Литтла, без округления.
    """
    raise NotImplementedError

def estimate_tokens(messages: list[dict], max_tokens: int) -> int:
    """Грубая оценка для лимитера (готово): символы / 3 вверх + max_tokens."""
    chars = sum(len(m["content"]) for m in messages)
    return math.ceil(chars / 3) + max_tokens

# ---------- Часть 7. Стоимость ----------

# Условные цены для упражнения, $ за 1M токенов (вход, выход).
# Настоящие цены смотри на страницах pricing у провайдеров.
PRICES = {"model-small": (0.15, 0.60), "model-large": (2.50, 10.00)}

def cost_usd(c: Completion) -> float:
    raise NotImplementedError

class CostLog:
    def __init__(self):
        self.records: list[dict] = []

    def add(self, c: Completion, feature: str) -> None:
        """Добавить запись: feature, model, input, output, attempts, stop, usd."""
        raise NotImplementedError

    def total(self) -> float:
        raise NotImplementedError

    def by_feature(self) -> dict[str, float]:
        raise NotImplementedError

# ---------- Часть 8. Клиент ----------

class LLMClient:
    def __init__(self, provider: str, model: str, api_key: str, transport: Transport, *,
                 max_attempts: int = 4, max_retry_after: float = 60.0,
                 sleep: Callable[[float], None] = time.sleep, rng=random,
                 limiter: RateLimiter | None = None, cost_log: CostLog | None = None):
        self.provider, self.model, self.api_key = provider, model, api_key
        self.transport = transport
        self.max_attempts, self.max_retry_after = max_attempts, max_retry_after
        self.sleep, self.rng = sleep, rng
        self.limiter, self.cost_log = limiter, cost_log

    def _send(self, url: str, headers: dict, body: dict, stream: bool,
              est_tokens: int) -> tuple[Response, int]:
        """Отправить с ретраями. Вернуть (ответ со статусом 200, номер удачной попытки с 1).

        - перед КАЖДОЙ попыткой: если есть limiter — подождать wait_time и сделать record;
        - TransportTimeout — повторяемая ошибка, задержка backoff_delay(attempt);
        - не 200 -> to_api_error; неповторяемую сразу бросить;
        - есть retry_after: больше max_retry_after -> бросить сразу, иначе ждать ровно его;
          нет — backoff_delay(attempt, rng=self.rng);
        - всего не больше max_attempts запросов; после последней неудачи не спать, а бросить.
        """
        raise NotImplementedError

    def complete(self, messages: list[dict], *, max_tokens: int,
                 temperature: float | None = None, feature: str = "default") -> Completion:
        """build_request -> _send -> parse_response; проставить attempts; записать в cost_log."""
        raise NotImplementedError

    def stream(self, messages: list[dict], *, max_tokens: int,
               temperature: float | None = None,
               feature: str = "default") -> Iterator[str | Completion]:
        """Как complete, но stream=True: отдавать куски из stream_deltas(parse_sse(resp.lines)).

        Ретраим только до получения ответа 200; обрыв посередине потока НЕ ретраим.
        """
        raise NotImplementedError
```

## 4. Тесты test\_llm\_[client.py](http://client.py)

Не меняй тесты: если тест кажется неправильным, перечитай условие задачи и раздел с контрактом.

```py
import json

import pytest

from llm_client import (
    APIError, CostLog, Completion, LLMClient, RateLimiter, Response, SSEEvent,
    StreamInterrupted, TransportTimeout, backoff_delay, build_request, cost_usd,
    parse_response, parse_retry_after, parse_sse, plan_capacity, stream_deltas, to_api_error,
)

# ---------- Фейковый сервер, часы и генератор случайных чисел ----------

class FakeServer:
    """Отдаёт заранее заготовленные ответы по очереди и запоминает запросы."""

    def __init__(self, *script):
        self.script = list(script)
        self.requests = []

    def __call__(self, url, headers, body, stream):
        self.requests.append({"url": url, "headers": headers, "body": body, "stream": stream})
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.sleeps = []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds

class MaxRng:
    """Вместо случайного числа всегда возвращает верхнюю границу интервала."""

    def uniform(self, a, b):
        return b

def sse(*events):
    """Собирает строки SSE: каждое событие — (event_name | None, dict | str)."""
    lines = []
    for name, data in events:
        if name:
            lines.append(f"event: {name}")
        lines.append("data: " + (data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)))
        lines.append("")
    return lines

MSGS = [
    {"role": "system", "content": "Ты помощник службы поддержки Odoo. Отвечай кратко."},
    {"role": "user", "content": "Заказ SO/2026/0412 оплачен, но не подтверждён. Что ответить?"},
]

OPENAI_OK = {
    "model": "model-small",
    "choices": [{"index": 0, "message": {"role": "assistant", "content": "Проверим платёж."},
                 "finish_reason": "stop"}],
    "usage": {"prompt_tokens": 61, "completion_tokens": 7, "total_tokens": 68},
}
ANTHROPIC_OK = {
    "model": "model-large", "type": "message", "role": "assistant",
    "content": [{"type": "text", "text": "Проверим "}, {"type": "text", "text": "платёж."}],
    "stop_reason": "end_turn",
    "usage": {"input_tokens": 58, "output_tokens": 9},
}
OPENAI_STREAM = sse(
    (None, {"model": "model-small", "choices": [{"index": 0, "delta": {"role": "assistant", "content": ""}}]}),
    (None, {"model": "model-small", "choices": [{"index": 0, "delta": {"content": "Здравствуйте"}}]}),
    (None, {"model": "model-small", "choices": [{"index": 0, "delta": {"content": "! Проверим"}}]}),
    (None, {"model": "model-small", "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}),
    (None, {"model": "model-small", "choices": [], "usage": {"prompt_tokens": 61, "completion_tokens": 48}}),
    (None, "[DONE]"),
)
ANTHROPIC_STREAM = sse(
    ("message_start", {"type": "message_start", "message": {"model": "model-large", "content": [],
                                                            "usage": {"input_tokens": 61, "output_tokens": 1}}}),
    ("content_block_start", {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}}),
    ("ping", {"type": "ping"}),
    ("content_block_delta", {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "Здравствуйте"}}),
    ("content_block_delta", {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "! Проверим"}}),
    ("content_block_stop", {"type": "content_block_stop", "index": 0}),
    ("message_delta", {"type": "message_delta", "delta": {"stop_reason": "end_turn"}, "usage": {"output_tokens": 48}}),
    ("message_stop", {"type": "message_stop"}),
)

def err(status, code="", message="boom", headers=None):
    return Response(status, headers or {}, {"error": {"type": code, "code": code, "message": message}})

# ---------- Часть 1 ----------

def test_openai_request_keeps_system_in_messages():
    url, headers, body = build_request("openai", "model-small", MSGS, max_tokens=300, api_key="sk-test")
    assert url == "https://api.openai.com/v1/chat/completions"
    assert headers["authorization"] == "Bearer sk-test"
    assert body == {"model": "model-small", "messages": MSGS, "max_tokens": 300}

def test_anthropic_request_moves_system_to_top_level():
    url, headers, body = build_request("anthropic", "model-large", MSGS, max_tokens=300,
                                       api_key="key", temperature=0.3)
    assert url == "https://api.anthropic.com/v1/messages"
    assert headers["x-api-key"] == "key" and headers["anthropic-version"] == "2023-06-01"
    assert "authorization" not in headers
    assert body["system"] == MSGS[0]["content"]
    assert body["messages"] == [MSGS[1]]
    assert body["max_tokens"] == 300 and body["temperature"] == 0.3

def test_anthropic_joins_several_system_messages():
    msgs = [{"role": "system", "content": "A"}, {"role": "system", "content": "B"}, MSGS[1]]
    _, _, body = build_request("anthropic", "m", msgs, max_tokens=10, api_key="k")
    assert body["system"] == "A\n\nB"

def test_stream_flags_and_unknown_provider():
    _, _, b1 = build_request("openai", "m", MSGS, max_tokens=10, api_key="k", stream=True)
    _, _, b2 = build_request("anthropic", "m", MSGS, max_tokens=10, api_key="k", stream=True)
    assert b1["stream"] is True and b1["stream_options"] == {"include_usage": True}
    assert b2["stream"] is True and "stream_options" not in b2
    assert "temperature" not in b1
    with pytest.raises(ValueError):
        build_request("gigachat", "m", MSGS, max_tokens=10, api_key="k")

# ---------- Часть 2 ----------

def test_parse_openai_response():
    c = parse_response("openai", OPENAI_OK)
    assert (c.text, c.stop, c.input_tokens, c.output_tokens) == ("Проверим платёж.", "end", 61, 7)
    assert c.model == "model-small" and c.provider == "openai"

def test_parse_anthropic_response_joins_text_blocks():
    c = parse_response("anthropic", ANTHROPIC_OK)
    assert (c.text, c.stop, c.input_tokens, c.output_tokens) == ("Проверим платёж.", "end", 58, 9)

def test_stop_reasons_are_normalized():
    tool = dict(ANTHROPIC_OK, content=[{"type": "tool_use", "id": "t1", "name": "get_order", "input": {}}],
                stop_reason="tool_use")
    assert parse_response("anthropic", tool).stop == "tool"
    assert parse_response("anthropic", tool).text == ""
    cut = json.loads(json.dumps(OPENAI_OK))
    cut["choices"][0]["finish_reason"] = "length"
    assert parse_response("openai", cut).stop == "length"
    cut["choices"][0]["finish_reason"] = "content_filter"
    assert parse_response("openai", cut).stop == "other"

# ---------- Часть 3 ----------

def test_parse_sse_basic_and_event_names():
    events = list(parse_sse(["event: ping", 'data: {"type":"ping"}', "", "data: [DONE]", ""]))
    assert events == [SSEEvent("ping", '{"type":"ping"}'), SSEEvent(None, "[DONE]")]

def test_parse_sse_comments_multiline_crlf():
    lines = [": keep-alive\r\n", "data: line1\r\n", "data:line2\r\n", "\r\n", "\r\n"]
    assert list(parse_sse(lines)) == [SSEEvent(None, "line1\nline2")]

def test_parse_sse_drops_unterminated_event():
    assert list(parse_sse(["data: a", "", "data: half"])) == [SSEEvent(None, "a")]

# ---------- Часть 4 ----------

def test_openai_stream_yields_text_then_completion():
    items = list(stream_deltas("openai", parse_sse(OPENAI_STREAM)))
    assert items[:-1] == ["Здравствуйте", "! Проверим"]
    c = items[-1]
    assert isinstance(c, Completion)
    assert (c.text, c.stop, c.input_tokens, c.output_tokens) == ("Здравствуйте! Проверим", "end", 61, 48)

def test_anthropic_stream_output_tokens_are_cumulative():
    c = list(stream_deltas("anthropic", parse_sse(ANTHROPIC_STREAM)))[-1]
    assert (c.text, c.stop, c.input_tokens, c.output_tokens) == ("Здравствуйте! Проверим", "end", 61, 48)

def test_cut_stream_raises_with_partial_text():
    got = []
    with pytest.raises(StreamInterrupted) as e:
        for item in stream_deltas("openai", parse_sse(OPENAI_STREAM[:6])):
            got.append(item)
    assert got == ["Здравствуйте", "! Проверим"]
    assert e.value.partial_text == "Здравствуйте! Проверим"

def test_anthropic_error_event_mid_stream():
    lines = ANTHROPIC_STREAM[:12] + sse(("error", {"type": "error", "error": {"type": "overloaded_error",
                                                                              "message": "Overloaded"}}))
    with pytest.raises(StreamInterrupted) as e:
        list(stream_deltas("anthropic", parse_sse(lines)))
    assert e.value.partial_text == "Здравствуйте"
    assert "overloaded_error" in str(e.value)

# ---------- Часть 5 ----------

def test_retryable_statuses():
    assert to_api_error(err(429, "rate_limit_exceeded")).retryable
    assert to_api_error(err(529, "overloaded_error")).retryable
    assert to_api_error(err(500)).retryable
    assert not to_api_error(err(400, "invalid_request_error")).retryable
    assert not to_api_error(err(401, "authentication_error")).retryable
    assert not to_api_error(err(429, "insufficient_quota")).retryable

def test_retry_after_parsing():
    assert parse_retry_after({"retry-after": "20"}) == 20.0
    assert parse_retry_after({"retry-after": "0.5"}) == 0.5
    assert parse_retry_after({"retry-after": "Wed, 16 Dec 2026 16:00:00 GMT"}) is None
    assert parse_retry_after({}) is None
    e = to_api_error(err(429, "rate_limit_exceeded", headers={"retry-after": "7"}))
    assert e.retry_after == 7.0 and e.status == 429

def test_backoff_full_jitter_bounds():
    rng = MaxRng()
    assert [backoff_delay(a, rng=rng) for a in range(4)] == [0.5, 1.0, 2.0, 4.0]
    assert backoff_delay(10, rng=rng) == 20.0           # cap
    import random
    r = random.Random(0)
    assert all(0 <= backoff_delay(3, rng=r) <= 4.0 for _ in range(200))

# ---------- Часть 6 ----------

def test_rate_limiter_rpm():
    clock = FakeClock()
    lim = RateLimiter(rpm=2, tpm=10_000, clock=clock)
    assert lim.wait_time(100) == 0
    lim.record(100)
    clock.now = 10
    assert lim.wait_time(100) == 0
    lim.record(100)
    clock.now = 30
    assert lim.wait_time(100) == 30          # первый запрос «выйдет из окна» в t=60
    clock.now = 60
    assert lim.wait_time(100) == 0

def test_rate_limiter_tpm():
    clock = FakeClock()
    lim = RateLimiter(rpm=100, tpm=1_000, clock=clock)
    lim.record(600)
    clock.now = 5
    lim.record(300)
    clock.now = 20
    assert lim.wait_time(100) == 0
    assert lim.wait_time(200) == 40          # нужно дождаться, пока уйдут 600 токенов из t=0
    assert lim.wait_time(800) == 45          # а для 800 — пока уйдут обе записи
    with pytest.raises(ValueError):
        lim.wait_time(1_001)

def test_plan_capacity_matches_lesson_22():
    p = plan_capacity(rpm=500, itpm=200_000, otpm=40_000, in_tokens=600, out_tokens=150, latency_s=3)
    assert p["bottleneck"] == "otpm"
    assert p["requests_per_min"] == pytest.approx(266.67, abs=0.01)
    assert p["concurrency"] == pytest.approx(13.33, abs=0.01)

# ---------- Часть 7 ----------

def test_cost_and_cost_log():
    c1 = Completion("a", "end", 1_000_000, 0, "model-small", "openai")
    c2 = Completion("b", "end", 2_000, 500, "model-large", "anthropic")
    assert cost_usd(c1) == pytest.approx(0.15)
    assert cost_usd(c2) == pytest.approx(0.01)       # 2000·2.5/1e6 + 500·10/1e6
    log = CostLog()
    log.add(c1, "helpdesk.classify")
    log.add(c2, "chatter.reply")
    log.add(c2, "chatter.reply")
    assert log.total() == pytest.approx(0.17)
    assert log.by_feature() == pytest.approx({"helpdesk.classify": 0.15, "chatter.reply": 0.02})

# ---------- Часть 8 ----------

def make_client(server, provider="openai", model="model-small", **kw):
    clock = FakeClock()
    kw.setdefault("rng", MaxRng())
    return LLMClient(provider, model, "sk-test", server, sleep=clock.sleep, **kw), clock

def test_complete_retries_529_then_succeeds():
    server = FakeServer(err(529, "overloaded_error"), err(500), Response(200, {}, OPENAI_OK))
    log = CostLog()
    client, clock = make_client(server, cost_log=log)
    c = client.complete(MSGS, max_tokens=300, feature="chatter.reply")
    assert c.text == "Проверим платёж." and c.attempts == 3
    assert clock.sleeps == [0.5, 1.0]
    assert len(server.requests) == 3
    assert log.records[0]["attempts"] == 3 and log.records[0]["feature"] == "chatter.reply"

def test_complete_honours_retry_after():
    server = FakeServer(err(429, "rate_limit_exceeded", headers={"retry-after": "7"}),
                        Response(200, {}, OPENAI_OK))
    client, clock = make_client(server)
    client.complete(MSGS, max_tokens=300)
    assert clock.sleeps == [7.0]

def test_too_long_retry_after_is_not_waited():
    server = FakeServer(err(429, "rate_limit_exceeded", headers={"retry-after": "3600"}))
    client, clock = make_client(server)
    with pytest.raises(APIError) as e:
        client.complete(MSGS, max_tokens=300)
    assert e.value.status == 429 and clock.sleeps == []

def test_non_retryable_error_is_raised_immediately():
    server = FakeServer(err(400, "invalid_request_error", "context length exceeded"))
    client, clock = make_client(server)
    with pytest.raises(APIError) as e:
        client.complete(MSGS, max_tokens=300)
    assert e.value.status == 400 and len(server.requests) == 1 and clock.sleeps == []

def test_attempts_are_limited_and_timeouts_retried():
    server = FakeServer(TransportTimeout("read timeout"), err(503), err(503), err(503))
    client, clock = make_client(server, max_attempts=4)
    with pytest.raises(APIError):
        client.complete(MSGS, max_tokens=300)
    assert len(server.requests) == 4
    assert clock.sleeps == [0.5, 1.0, 2.0]           # после последней попытки не спим

def test_anthropic_complete_end_to_end():
    server = FakeServer(Response(200, {}, ANTHROPIC_OK))
    client, _ = make_client(server, provider="anthropic", model="model-large")
    c = client.complete(MSGS, max_tokens=300)
    assert c.text == "Проверим платёж." and c.provider == "anthropic"
    assert server.requests[0]["body"]["system"] == MSGS[0]["content"]

def test_stream_retries_before_first_byte_only():
    server = FakeServer(err(529, "overloaded_error"), Response(200, {}, lines=ANTHROPIC_STREAM))
    log = CostLog()
    client, clock = make_client(server, provider="anthropic", model="model-large", cost_log=log)
    items = list(client.stream(MSGS, max_tokens=300))
    assert "".join(i for i in items if isinstance(i, str)) == "Здравствуйте! Проверим"
    assert items[-1].attempts == 2 and server.requests[-1]["stream"] is True
    assert log.records[0]["output"] == 48

def test_cut_stream_is_not_retried():
    server = FakeServer(Response(200, {}, lines=OPENAI_STREAM[:6]), Response(200, {}, OPENAI_OK))
    client, _ = make_client(server)
    with pytest.raises(StreamInterrupted):
        list(client.stream(MSGS, max_tokens=300))
    assert len(server.requests) == 1

def test_client_waits_for_rate_limiter():
    server = FakeServer(*[Response(200, {}, OPENAI_OK) for _ in range(3)])
    clock = FakeClock()
    lim = RateLimiter(rpm=2, tpm=1_000_000, clock=clock)
    client = LLMClient("openai", "model-small", "k", server, sleep=clock.sleep, limiter=lim)
    for _ in range(3):
        client.complete(MSGS, max_tokens=5)
    assert clock.sleeps == [60.0]
```

## 5. Часть 1: build\_request

Цель — получить из одного списка messages два разных HTTP-запроса. Главное отличие, которое ломает код при смене провайдера: у Anthropic системный промпт — это **отдельный параметр верхнего уровня**, а не сообщение с role system. Если в messages несколько system-сообщений (например, общий промпт ассистента + правила конкретной компании), склей их через пустую строку.

- `max_tokens` кладём всегда: у Anthropic он обязателен, а для OpenAI это наша защита от «болтливой» модели и неожиданного счёта.
- `temperature=None` значит «не отправлять поле вообще» — тогда провайдер возьмёт своё значение по умолчанию. Отправить `0` и не отправить ничего — разные вещи.
- Для стрима OpenAI нужно явно попросить usage в конце потока: `stream_options={"include_usage": True}`, иначе ты не узнаешь, сколько стоил запрос.

::: warning
В настоящем OpenAI API у reasoning-моделей вместо `max_tokens` используется `max_completion_tokens`. Для нашего упражнения и большинства OpenAI-совместимых серверов (vLLM, Ollama) хватает `max_tokens`, но в бою сверяйся с документацией модели.
:::

## 6. Часть 2: parse\_response

Задача — единый `Completion`, с которым остальной код работает, не зная провайдера. Ты уже делал это в вопросе 6 урока 22 (normalize), теперь — с причинами остановки:

| Наш stop | OpenAI finish\_reason | Anthropic stop\_reason |
| --- | --- | --- |
| end | stop | end\_turn, stop\_sequence |
| length | length | max\_tokens |
| tool | tool\_calls, function\_call | tool\_use |
| other | content\_filter и всё неизвестное | всё неизвестное |

У Anthropic `content` — список блоков. Текст — это склейка блоков `type == "text"`; блоки `tool_use` пропускаем (к инструментам вернёмся в модуле 5). Используй `.get(...)` с дефолтами для usage: у некоторых OpenAI-совместимых серверов его нет.

## 7. Часть 3: parse\_sse

SSE — простой текстовый протокол, и его полезно один раз разобрать руками. Правила (это урезанная версия стандарта, но её хватает для LLM API):

1. Строка `event: имя` задаёт имя события, строка `data: ...` добавляет данные.
2. **Пустая строка** завершает событие. Если в событии были data — отдаём его.
3. Строка, начинающаяся с двоеточия (`: keep-alive`), — комментарий; прокси и серверы шлют их, чтобы соединение не закрылось по таймауту.
4. После двоеточия срезается ровно один пробел: `data: x` и `data:x` — одно и то же.
5. Несколько строк data в одном событии склеиваются через `\n`.
6. Концы строк бывают `\r\n` — срезай их.
7. Событие, которое не завершилось пустой строкой, **отбрасываем**: поток оборвался, данные могут быть обрезаны посреди JSON.

Подсказка: `line.partition(":")` делит строку по первому двоеточию — а в JSON двоеточий много, поэтому `split(":")` здесь не годится.

## 8. Часть 4: stream\_deltas

Генератор отдаёт куски текста по мере прихода, а последним элементом — один `Completion`. Потребитель различает их через `isinstance(item, Completion)`.

- **OpenAI:** текст в `choices[i].delta.content` (бывает пустой строкой или отсутствует — такие куски не отдаём), `finish_reason` приходит в одном из чанков, usage — в последнем чанке с пустым `choices`, затем `data: [DONE]`.
- **Anthropic:** `message_start` несёт модель и `input_tokens`, текст — в `content_block_delta` с `delta.type == "text_delta"`, `message_delta` — причину остановки и `output_tokens`, `message_stop` — конец. `ping` и `content_block_start/stop` игнорируем.

::: warning
**Ловушка:** `usage.output_tokens` в `message_delta` у Anthropic — **накопительное** значение, а не прибавка. Если сложить его с единицей из `message_start`, получишь 49 вместо 48 и будешь систематически завышать стоимость. Присваивай, а не прибавляй.
:::

Если поток закончился без финального события (`[DONE]` / `message_stop`) или без причины остановки, бросай `StreamInterrupted` и положи в `partial_text` всё, что уже успел получить. Событие `error` посреди потока (у Anthropic это, например, `overloaded_error`, пришедший уже после ответа 200) — тоже `StreamInterrupted`.

## 9. Часть 5: ошибки и задержки

- `to_api_error`: тело ошибки у обоих провайдеров — `{"error": {...}}`. У OpenAI код в `code`, у Anthropic — в `type`; бери тот, что есть.
- Повторяем 408, 409, 429, 500, 502, 503, 504, 529 и таймауты. Не повторяем 400 (запрос не изменится — ошибка тоже), 401/403 (ключ), 404 (модель).
- Особый случай — 429 с кодом `insufficient_quota`: кончились деньги на счёте. Это 429, но ждать бесполезно — повтор только сожжёт время воркера.
- `parse_retry_after`: заголовок может быть числом секунд или HTTP-датой. Дату мы не поддерживаем — возвращаем None, и клиент упадёт на обычный backoff.
- `backoff_delay` — full jitter: `uniform(0, min(cap, base · 2^attempt))`. С `MaxRng` из тестов задержки детерминированы: 0,5 → 1 → 2 → 4 → … → 20.

## 10. Часть 6: лимиты

`RateLimiter` — скользящее окно 60 секунд. В `log` лежат пары (время, токены) отправленных запросов. Новый запрос можно отправить, если после него в окне будет не больше `rpm` запросов и не больше `tpm` токенов. Если нельзя — нужно понять, **когда** из окна выпадет достаточно старых записей. Запись из момента `ts` выпадает в `ts + 60`, поэтому иди по записям от самой старой, «вычитай» их и найди первую, после которой запрос влезает: ответ — `ts + 60 − now`.

Разбор теста `test_rate_limiter_tpm`: лимит 1 000 токенов, в окне 600 (t=0) и 300 (t=5), сейчас t=20.

- Запрос на 100: 900 + 100 = 1 000 ≤ 1 000 → можно сразу.
- Запрос на 200: 1 100 > 1 000. Выпадает запись t=0 → остаётся 300 + 200 = 500 → ждать 0 + 60 − 20 = **40 с**.
- Запрос на 800: без первой записи 300 + 800 = 1 100 — мало, без обеих 800 → ждать 5 + 60 − 20 = **45 с**.

`plan_capacity` — это разбор из урока 22 в виде функции: три лимита в запросах в минуту, узкое место — минимальный, параллельность по закону Литтла = запросов в секунду × задержка. Тест сверяет с числами урока 22 (OTPM, 266,7 запроса в минуту, 13,3 параллельно).

## 11. Часть 7: стоимость

Формула простая: `(input · p_in + output · p_out) / 1 000 000`. Важнее — что логировать. `CostLog` хранит запись на каждый вызов: фича, модель, токены, число попыток, причина остановки, деньги. Поле `feature` в Odoo — это «кто тратит»: `helpdesk.classify`, `chatter.reply`, `sale.summary`. Когда в конце месяца придёт счёт, вопрос будет не «сколько мы потратили», а «какая фича съела бюджет» — и `by_feature()` отвечает именно на него.

## 12. Часть 8: LLMClient

Сердце клиента — `_send`. Порядок на каждой попытке:

```txt
для attempt = 0 .. max_attempts-1:
    лимитер: подождать wait_time(est), затем record(est)   # ретрай — тоже запрос!
    отправить
        TransportTimeout     → повторяемая, delay = backoff_delay(attempt)
        200                  → вернуть (resp, attempt + 1)
        ошибка               → to_api_error
            не повторяемая   → бросить сразу
            retry_after > 60 → бросить сразу (не держим воркер час)
            retry_after есть → delay = retry_after
            иначе            → delay = backoff_delay(attempt)
    если это последняя попытка → бросить ошибку (без sleep!)
    sleep(delay)
```

`stream()` использует тот же `_send`: ретраим, **пока не получили 200**. После того как пошли байты потока, обрыв уже не ретраим — пользователь видел половину ответа, а выходные токены уже оплачены. Решение «перезапросить заново или показать “ответ прервался”» принимает вызывающий код, у которого есть `partial_text`.

::: warning
**Один слой ретраев.** Если поверх своего клиента использовать SDK, создавай его с `max_retries=0`. И наоборот: не оборачивай этот клиент ещё одним циклом повторов. Эксперимент ниже показывает, во что это обходится.
:::

## 13. Эксперимент

Когда тесты зелёные, создай `experiment.py` рядом и запусти `python experiment.py`:

```py
"""Эксперимент: нестабильный «провайдер», ретраи и двойные ретраи."""
import random

from llm_client import CostLog, LLMClient, Response

class FlakyServer:
    """С вероятностью p_fail отвечает 529, иначе — нормальным ответом OpenAI-формата."""

    def __init__(self, p_fail, seed=0):
        self.p_fail, self.rnd, self.calls = p_fail, random.Random(seed), 0

    def __call__(self, url, headers, body, stream):
        self.calls += 1
        if self.rnd.random() < self.p_fail:
            return Response(529, {}, {"error": {"type": "overloaded_error", "message": "Overloaded"}})
        return Response(200, {}, {
            "model": body["model"],
            "choices": [{"index": 0, "message": {"content": "Оплата"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 600, "completion_tokens": 2},
        })

TICKETS = [{"role": "user", "content": f"Тикет HD-{i:04d}: деньги списались, заказ не подтверждён"}
           for i in range(200)]

for p_fail in (0.05, 0.3, 0.6):
    slept = []
    server = FlakyServer(p_fail)
    log = CostLog()
    client = LLMClient("openai", "model-small", "k", server, sleep=slept.append,
                       rng=random.Random(1), cost_log=log)
    ok = failed = 0
    for t in TICKETS:
        try:
            client.complete([t], max_tokens=5, feature="helpdesk.classify")
            ok += 1
        except Exception:
            failed += 1
    attempts = [r["attempts"] for r in log.records]
    print(f"p_fail={p_fail}: ok={ok} failed={failed} http_calls={server.calls} "
          f"max_attempts_seen={max(attempts)} sleep_total={sum(slept):.1f}s "
          f"cost_usd={log.total():.4f}")

# Двойные ретраи: свой цикл на 3 попытки поверх клиента с max_attempts=4
server = FlakyServer(1.0)          # провайдер лёг полностью
client = LLMClient("openai", "model-small", "k", server, sleep=lambda s: None)
for _ in range(3):
    try:
        client.complete([TICKETS[0]], max_tokens=5)
    except Exception:
        pass
print("double retry: HTTP calls for ONE ticket =", server.calls)
```

Посмотри на вывод и ответь себе:

1. Как растут число HTTP-запросов и суммарный сон при p\_fail = 0,05 → 0,3 → 0,6? Почему стоимость почти не меняется, хотя запросов стало вдвое больше?
2. При p\_fail = 0,6 часть тикетов не обработалась. Что ты сделаешь с ними в Odoo: ещё ретраи, отложенная задача, ручная очередь?
3. Сколько HTTP-запросов ушло на **один** тикет в последней строке? Представь, что так делают 13 параллельных воркеров во время инцидента у провайдера.

## 14. Подсказки

<details>
<summary>Часть 1–2</summary>

- Начни с `if provider == "openai": ... elif provider == "anthropic": ... else: raise ValueError`, а `temperature` добавь после ветвления — это общее.
- В `parse_response` пригодятся словари `OPENAI_STOP` и `ANTHROPIC_STOP` и `dict.get(key, "other")`.
- `choice["message"].get("content") or ""` — у ответа с tool\_calls content равен None.

</details>

<details>
<summary>Часть 3–4</summary>

- В `parse_sse` держи две переменные: `event = None` и `data = []`; на пустой строке отдавай событие и сбрасывай обе.
- В `stream_deltas` копи куски в список `parts` — пригодится и для итогового текста, и для `partial_text`.
- Флаг `done` ставь на `[DONE]` / `message_stop` и проверяй после цикла вместе с `stop is None`.

</details>

<details>
<summary>Часть 5–6</summary>

- `retryable = resp.status in RETRYABLE_STATUS and code != "insufficient_quota"`.
- `float("Wed, 16 Dec ...")` бросает ValueError — лови его.
- В `RateLimiter` сначала выкинь из `log` записи старше окна: `while self.log and self.log[0][0] <= now - 60: self.log.popleft()`.

</details>

<details>
<summary>Часть 8</summary>

- `error` и `delay` удобно вычислять в ветках try/except/else, а `sleep` делать один раз в конце тела цикла.
- `stream()` — генератор: внутри нужен `yield`. Учти, что код генератора (и `_send`) начнёт выполняться только при первой итерации.
- Не забудь проставить `attempts` в Completion до записи в `cost_log`.

</details>

## 15. Бонус (по желанию, 20 минут): настоящий HTTP

Транспорт на стандартной библиотеке — никаких зависимостей. Клиент при этом не меняется ни на строку:

```py
"""Бонус: настоящий транспорт на стандартной библиотеке (urllib)."""
import json
import socket
import urllib.error
import urllib.request

from llm_client import Response, TransportTimeout

def urllib_transport(url, headers, body, stream, timeout=30.0):
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                 headers=headers, method="POST")
    try:
        resp = urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as e:            # 4xx/5xx: тело ошибки тоже JSON
        raw = e.read().decode("utf-8", "replace")
        try:
            data = json.loads(raw)
        except ValueError:
            data = {"error": {"message": raw[:200]}}
        return Response(e.code, {k.lower(): v for k, v in e.headers.items()}, data)
    except (TimeoutError, socket.timeout, urllib.error.URLError) as e:
        raise TransportTimeout(str(e)) from e      # сеть/таймаут считаем повторяемыми
    hdrs = {k.lower(): v for k, v in resp.headers.items()}
    if stream:                                     # строки читаются лениво, по мере прихода
        return Response(resp.status, hdrs, lines=(line.decode("utf-8") for line in resp))
    with resp:
        return Response(resp.status, hdrs, json.loads(resp.read()))
```

```py
import os
from llm_client import LLMClient
from urllib_transport import urllib_transport

client = LLMClient("openai", "gpt-4o-mini", os.environ["OPENAI_API_KEY"], urllib_transport)
for item in client.stream([{"role": "user", "content": "Объясни в двух фразах, что такое KV-кэш"}],
                          max_tokens=120):
    print(item if isinstance(item, str) else f"\n{item}", end="", flush=True)
```

Для Anthropic поменяй provider, модель (актуальное имя возьми из документации) и переменную с ключом. Без ключа можно направить клиент на локальный OpenAI-совместимый сервер (Ollama, vLLM): поменяй `BASE_URLS["openai"]` на его адрес. Помни: `PRICES` знает только наши условные модели, поэтому `cost_log` для настоящей модели не передавай или добавь её цену из страницы pricing провайдера.

## 16. Как это ляжет в Odoo

Набросок для капстоуна — подумай, но код писать не нужно:

- Модуль `llm_gateway`: модель `llm.call.log` с полями из `CostLog.records` плюс `res_model`, `res_id`, `user_id`, задержка. Отчёт pivot по `feature` и месяцу — и у тебя готов дашборд расходов.
- Фоновые вызовы (классификация тикетов) идут через queue\_job или cron, с лимитером — один на всю базу, а не на воркер (иначе 4 воркера × лимит = 4 лимита). Почему это сложнее, чем кажется, — вопрос 4.
- Ключи — в переменных окружения сервера, не в `ir.config_parameter` (урок 22).

## 17. Вопросы

Отвечай своими словами, по 2–5 предложений.

1. Почему `stream()` не ретраит обрыв посреди потока, а `complete()` ретраит таймаут? Что знает вызывающий код такого, чего не знает клиент?
2. Зачем `transport`, `sleep`, `clock` и `rng` передаются в клиент снаружи? Что пришлось бы делать в тестах без этого, и почему тест «ретраи с full jitter» иначе был бы нестабильным?
3. Сервер вернул 429 с `retry-after: 3600`. Почему клиент сразу бросает ошибку, а не ждёт? Что в этот момент должен сделать фоновый job в Odoo?
4. Наш `RateLimiter` живёт в памяти процесса и считает токены по грубой оценке. Назови две причины, по которым он не защитит от 429 в Odoo с несколькими воркерами, и как это решают (подсказка: заголовки x-ratelimit-\* из урока 22, общее хранилище).
5. Коллега предлагает ретраить и 400 «на всякий случай — вдруг провайдер глючит». Что ответишь? Какие 4xx всё-таки стоит повторять и почему?

## Что дальше

В пятницу, 18.12 — закрепление: вопросы в стиле собеседования по LLM API (форматы, стриминг, ретраи, лимиты, стоимость) и задача у доски. Со следующей недели — промпт-инжиниринг.

Удачной практики!  

## Конспект урока (PDF)

Рукописный конспект: свой клиент к LLM — SSE, ретраи, лимиты и стоимость
</pdf>
