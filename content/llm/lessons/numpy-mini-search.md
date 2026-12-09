---
title: 'Практика: NumPy с нуля и мини-поиск по базе знаний Odoo'
slug: numpy-mini-search
direction: llm
module: math-tools
order: 20
level: intro
kind: practice
est_minutes: 60
summary: 'Практика на NumPy: пять функций для скалярного произведения и косинуса, нормализация строк и top-k, затем мини-поиск по статьям базы знаний на мешке слов.'
outcomes:
- Векторизация и broadcasting в NumPy вместо циклов for
- Косинус запроса сразу со всеми документами и top_k
- Мешок слов (bag of words) и поисковик на матрице
- Где такой поиск ломается и зачем нужны эмбеддинги
prerequisites: []
tags:
- llm
- numpy
- search
- bag-of-words
- practice
applies_to: []
sources: []
status: published
updated: 2026-12-09
lang: ru
---

*Практика · около 1,5 часа · Python 3.10+ и NumPy*

В [уроке 01](/directions/llm/lessons/vectors-cosine-similarity/) мы разобрали векторы, скалярное произведение, норму и косинусное сходство. В этом уроке руками собираем из этого настоящий, хоть и игрушечный, поисковик по базе знаний Odoo. Это ровно тот механизм, на котором позже будет стоять retrieval в RAG для сквозного проекта курса, только вместо счётчиков слов там будут эмбеддинги.<br />Время: около 1,5 часа. Нужны Python 3.10+ и NumPy: python -m venv .venv, затем pip install numpy. Jupyter по желанию, обычного .py-файла хватит.

## Часть 0. NumPy за 15 минут

Главная идея NumPy: вместо цикла по элементам ты описываешь операцию над целым массивом, и она выполняется в скомпилированном C-коде. Для LLM-инженера это важно не ради скорости как таковой, а потому что весь код вокруг эмбеддингов, логитов и батчей написан именно так. Прогони этот кусок в интерпретаторе и посмотри на каждый результат:

```python
import numpy as np

v = np.array([1.0, 2.0, 3.0])       # вектор, shape (3,)
m = np.array([[1, 2], [3, 4]])      # матрица, shape (2, 2)
print(v.shape, m.shape, v.dtype)

v * 2              # поэлементно: [2. 4. 6.]
v + v              # поэлементно: [2. 4. 6.]
np.dot(v, v)       # скалярное произведение: 14.0 (то же, что v @ v)
np.linalg.norm(v)  # длина вектора: 3.7416...

docs = np.array([[1, 0], [0, 1], [1, 1]])  # 3 документа по 2 признака
docs.sum(axis=1)   # сумма по строке у каждого документа: [1 1 2]
docs @ np.array([1, 0])   # скалярное произведение КАЖДОЙ строки с вектором: [1 0 1]

np.linalg.norm(docs, axis=1, keepdims=True)  # длины строк, shape (3, 1)
docs / np.linalg.norm(docs, axis=1, keepdims=True)  # broadcasting: каждая строка делится на свою длину

scores = np.array([0.2, 0.9, 0.5])
np.argsort(scores)        # индексы по возрастанию: [0 2 1]
np.argsort(-scores)[:2]   # топ-2 по убыванию: [1 2]
```

## Три вещи, на которых чаще всего спотыкаются

1. **shape.** Почти любая ошибка в NumPy — это несовпадение форм. Когда что-то непонятно, печатай .shape у всех массивов.
2. **axis.** axis=1 значит «схлопнуть столбцы, оставить по одному числу на строку». Для матрицы документов (n, d) это «одно число на документ».
3. **keepdims=True.** Без него длины строк получатся формы (n,), и деление матрицы (n, d) на них упадёт или сделает не то. С ним форма (n, 1), и broadcasting делит каждую строку на её собственную длину.

## Задание

Скачивать ничего не нужно: стартовый код ниже, скопируй его в файл `search.py`. Заполни все места с TODO и raise NotImplementedError. Запусти python `search.py`: сначала должны пройти тесты, потом напечатаются результаты поиска и бенчмарк.<br />**Часть A** — пять функций: скалярное произведение на чистом Python, косинус двух векторов, нормализация строк матрицы, косинус запроса со всеми документами сразу (без for) и top_k.<br />**Часть B** — мини-поиск по статьям базы знаний Odoo. Каждую статью превращаем в вектор частот слов (это называется bag of words, «мешок слов»): столбец матрицы — слово из словаря, значение — сколько раз оно встретилось. Дальше поиск — это ровно твой cosine_scores плюс top_k.

## Стартовый код

```python
"""LLM · Модуль 0 · Практика: NumPy и мини-поиск по базе знаний Odoo."""
import re
import time

import numpy as np

# ================= Часть A. Основы на NumPy =================

def dot_python(a: list[float], b: list[float]) -> float:
    """Скалярное произведение на чистом Python, без NumPy."""
    # TODO: zip + sum
    raise NotImplementedError

def cosine(a: np.ndarray, b: np.ndarray) -> float:
    """Косинусное сходство двух векторов. Если один из векторов нулевой, верни 0.0."""
    # TODO: np.dot и np.linalg.norm
    raise NotImplementedError

def normalize_rows(m: np.ndarray) -> np.ndarray:
    """Приводит каждую строку матрицы (n, d) к длине 1. Нулевые строки остаются нулевыми."""
    # TODO: np.linalg.norm(m, axis=1, keepdims=True), аккуратно с делением на 0
    raise NotImplementedError

def cosine_scores(query: np.ndarray, docs: np.ndarray) -> np.ndarray:
    """Косинус запроса (d,) со всеми документами (n, d). Возвращает массив (n,). БЕЗ циклов for."""
    # TODO: нормализуй docs и query, потом одно матричное умножение @
    raise NotImplementedError

def top_k(query: np.ndarray, docs: np.ndarray, k: int = 3) -> list[tuple[int, float]]:
    """k самых похожих документов: [(индекс, скор), ...] по убыванию скора."""
    # TODO: np.argsort (подумай, как получить порядок по убыванию)
    raise NotImplementedError

# ================= Часть B. Мини-поиск по базе знаний Odoo =================

KB = [
    "Как сбросить пароль пользователя в Odoo через настройки",
    "Счёт не проводится: проверьте журнал и налоги в бухгалтерии",
    "Настройка складских маршрутов и правил пополнения запасов",
    "Как добавить нового пользователя и назначить ему права доступа",
    "Ошибка доступа при открытии заказа на продажу",
    "Импорт товаров из CSV файла в модуль склада",
]

def tokenize(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())

def build_vocab(texts: list[str]) -> dict[str, int]:
    """Словарь: слово -> номер столбца, в порядке первого появления."""
    # TODO
    raise NotImplementedError

def vectorize(text: str, vocab: dict[str, int]) -> np.ndarray:
    """Вектор частот слов длиной len(vocab). Слов не из словаря просто пропускаем."""
    # TODO
    raise NotImplementedError

class KnowledgeBase:
    def __init__(self, texts: list[str]):
        self.texts = texts
        self.vocab = build_vocab(texts)
        # TODO: матрица (n_docs, len(vocab)), строки сразу нормализованы — один раз при индексации
        self.matrix = None

    def search(self, query: str, k: int = 3) -> list[tuple[float, str]]:
        """До k пар (скор, текст) по убыванию. Документы со скором 0 не возвращаем."""
        # TODO
        raise NotImplementedError

# ================= Тесты =================

def run_tests() -> None:
    assert dot_python([1, 2, 3], [4, 5, 6]) == 32

    a, b = np.array([1.0, 0.0]), np.array([0.0, 1.0])
    assert abs(cosine(a, a) - 1.0) < 1e-9
    assert abs(cosine(a, b)) < 1e-9
    assert abs(cosine(a, -a) + 1.0) < 1e-9
    assert cosine(a, np.zeros(2)) == 0.0

    n = normalize_rows(np.array([[3.0, 4.0], [0.0, 0.0]]))
    assert np.allclose(n, [[0.6, 0.8], [0.0, 0.0]])

    docs = np.array([[1.0, 0.0], [0.0, 1.0], [1.0, 1.0]])
    q = np.array([1.0, 0.1])
    s = cosine_scores(q, docs)
    assert s.shape == (3,)
    assert [i for i, _ in top_k(q, docs, k=2)] == [0, 2]

    vocab = build_vocab(["a b", "b c"])
    assert vocab == {"a": 0, "b": 1, "c": 2}
    assert vectorize("b b z", vocab).tolist() == [0, 2, 0]

    kb = KnowledgeBase(KB)
    assert kb.search("сбросить пароль")[0][1] == KB[0]
    assert kb.search("квантовая физика") == []
    print("Все тесты прошли ✅")

def benchmark() -> None:
    """Бонус: три способа посчитать сходство запроса с 10 000 «эмбеддингами» размерности 384."""
    rng = np.random.default_rng(42)
    docs = rng.normal(size=(10_000, 384))
    q = rng.normal(size=384)

    t0 = time.perf_counter()
    q_list = q.tolist()
    py_scores = [dot_python(q_list, d) for d in docs.tolist()]      # 1) чистый Python
    t1 = time.perf_counter()
    loop_scores = np.array([cosine(q, d) for d in docs])             # 2) цикл по NumPy-векторам
    t2 = time.perf_counter()
    docs_n = normalize_rows(docs)                                     # индексация: делается ОДИН раз
    t3 = time.perf_counter()
    vec_scores = docs_n @ (q / np.linalg.norm(q))                     # 3) одно умножение матрицы на вектор
    t4 = time.perf_counter()

    assert np.allclose(loop_scores, vec_scores)
    print(f"чистый Python: {t1 - t0:.4f} c | цикл NumPy: {t2 - t1:.4f} c | "
          f"индексация: {t3 - t2:.4f} c | поиск через @: {t4 - t3:.5f} c")

if __name__ == "__main__":
    run_tests()
    kb = KnowledgeBase(KB)
    for query in ["сбросить пароль", "доступ запрещён к заказу", "проблема с правами пользователя", "в"]:
        print(f"\n> {query}")
        for score, text in kb.search(query):
            print(f"  {score:.3f}  {text}")
    benchmark()
```

## Критерии приёмки

1. python `search.py` печатает «Все тесты прошли ✅» без правок в run_tests.
2. В cosine_scores, normalize_rows и в `KnowledgeBase.search` нет циклов for по документам — только операции над массивами.
3. Деления на ноль нет: нулевой вектор (например, запрос из незнакомых слов) не даёт nan и warning-ов, а search возвращает пустой список.
4. Матрица базы знаний нормализуется один раз в **init**, а не при каждом поиске.
5. Бенчмарк отрабатывает, и ты можешь объяснить, откуда разница во времени.

<toggle heading="h2">
Подсказки (открывай, только если застрял)

1. cosine: сначала посчитай обе нормы, если любая равна 0 — сразу return 0.0.
2. normalize_rows: посчитай norms с keepdims=True, затем замени нули на 1 (norms\[norms == 0\] = 1) — нулевая строка поделится на 1 и останется нулевой.
3. cosine_scores: если строки docs и сам query имеют длину 1, косинус — это просто скалярное произведение, то есть docs_normalized @ query_normalized.
4. top_k: np.argsort(-scores)\[:k\] даёт индексы по убыванию. Не забудь привести к обычным int и float при сборке списка.
5. build_vocab: dict.setdefault(word, len(vocab)) удобно выдаёт следующий номер новому слову.
6. search: если норма вектора запроса 0 — сразу return \[\]. Документы со скором 0 отфильтруй.
</toggle>

## Эксперимент после того, как всё заработает

Посмотри на вывод четырёх запросов в main и ответь себе:

1. Почему «доступ запрещён к заказу» не находит статью «Ошибка доступа при открытии заказа на продажу», хотя человек сразу видит, что это она? Какие два разных способа это починить ты можешь придумать?
2. Почему запрос из одного слова «в» что-то находит, и почему это плохо? Что бы ты сделал с такими словами?
3. Почему статья про сброс пароля всплывает на запрос «проблема с правами пользователя» выше, чем про права доступа? Что здесь ломает ранжирование?
4. В бенчмарке: во сколько раз поиск через @ по заранее нормализованной матрице быстрее цикла? Как это связано с тем, что векторные базы данных хранят уже нормализованные векторы и строят индекс заранее?

## Зачем это всё

Ответы на эксперимент — это мостик к модулям 1 и 3. Проблемы «доступ» против «доступа» и «права» против «правами» решаются либо лемматизацией (классический поиск, BM25), либо эмбеддингами, которые знают, что «забыл пароль» и «сбросить пароль» — про одно и то же. В модуле 3 ты заменишь vectorize на настоящую модель эмбеддингов, а матрицу — на pgvector прямо рядом с базой Odoo, и KnowledgeBase из этого урока превратится в retrieval для ассистента.
