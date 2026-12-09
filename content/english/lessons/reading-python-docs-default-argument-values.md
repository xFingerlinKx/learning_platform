---
title: 'Техническое чтение: Python docs «Default Argument Values»'
slug: reading-python-docs-default-argument-values
direction: english
module: week-3
order: 40
level: intermediate
kind: lesson
est_minutes: 30
summary: 'Техническое чтение: Python docs «Default Argument Values». Оригинальный отрывок документации, словарь, вопросы и упражнения с ключами.'
outcomes:
- 'Глоссарий: 12 новых слов'
- Языковой фокус
prerequisites: []
tags:
- english
- reading
- b1-b2
applies_to: []
sources:
- title: 'Python Tutorial: More Control Flow Tools (4.9.1–4.9.2)'
  url: https://docs.python.org/3/tutorial/controlflow.html
lang: ru
status: published
updated: 2026-12-09
---

Читаем настоящую документацию Python, где слова из урока про типы, функции и ошибки живут «в дикой природе»: **Python Tutorial, 4.9.1 Default Argument Values и 4.9.2 Keyword Arguments**. Там default value, keyword argument, mutable, pass, return, raise. А ещё это отличный текст для темы артиклей: в доке очень аккуратно расставлены **артикли**, и мы разберём, почему где-то *a default value*, а где-то *the default value*. Время: 25–30 минут.

::: note
**План урока**. 1) читаем отрывок два раза (сначала бегло, потом внимательно), 2) глоссарий из 12 новых слов, 3) языковой фокус: артикли в тексте доки + язык правил, 4) упражнения A–D для самопроверки, 5) письменное задание E: объясни баг коллеге.
:::

## Часть 1. Текст

Источник: Python 3 documentation, The Python Tutorial, «4. More Control Flow Tools», разделы 4.9.1 и 4.9.2 — [docs.python.org/3/tutorial/controlflow.html](https://docs.python.org/3/tutorial/controlflow.html#default-argument-values). Цитирую дословно, с небольшими сокращениями в 4.9.2 (абзацы пронумеровал я).

::: note
**Как читать**. 1-й раз — бегло, не останавливаясь: просто пойми, о чём каждый абзац, и посмотри на код. 2-й раз — медленно, с глоссарием из части 2. Места, выделенные красным, — артикли и грамматика из части 3.
:::

### 4.9.1. Default Argument Values

> **\[1\]** The most useful form is to specify a default value for one or more arguments. This creates a function that can be called with fewer arguments than it is defined to allow. For example:

```python
def ask_ok(prompt, retries=4, reminder='Please try again!'):
    while True:
        reply = input(prompt)
        if reply in {'y', 'ye', 'yes'}:
            return True
        if reply in {'n', 'no', 'nop', 'nope'}:
            return False
        retries = retries - 1
        if retries < 0:
            raise ValueError('invalid user response')
        print(reminder)
```

> **\[2\]** This function can be called in several ways:
>
> - giving only the mandatory argument: `ask_ok('Do you really want to quit?')`
> - giving one of the optional arguments: `ask_ok('OK to overwrite the file?', 2)`
> - or even giving all arguments: `ask_ok('OK to overwrite the file?', 2, 'Come on, only yes or no!')`

> **\[3\]** This example also introduces the `in` keyword. This tests whether or not a sequence contains a certain value.

> **\[4\]** The default values are evaluated at the point of function definition in the defining scope, so that

```python
i = 5

def f(arg=i):
    print(arg)

i = 6
f()
```

> will print `5`.

> **\[5\]** Important warning: The default value is evaluated only once. This makes a difference when the default is a mutable object such as a list, dictionary, or instances of most classes. For example, the following function accumulates the arguments passed to it on subsequent calls:

```python
def f(a, L=[]):
    L.append(a)
    return L

print(f(1))
print(f(2))
print(f(3))
```

> **\[6\]** This will print

```text
[1]
[1, 2]
[1, 2, 3]
```

> **\[7\]** If you don't want the default to be shared between subsequent calls, you can write the function like this instead:

```python
def f(a, L=None):
    if L is None:
        L = []
    L.append(a)
    return L
```

### 4.9.2. Keyword Arguments (сокращено)

> **\[8\]** Functions can also be called using keyword arguments of the form `kwarg=value`. For instance, the following function:

```python
def parrot(voltage, state='a stiff', action='voom', type='Norwegian Blue'):
    print("-- This parrot wouldn't", action, end=' ')
    print("if you put", voltage, "volts through it.")
    print("-- Lovely plumage, the", type)
    print("-- It's", state, "!")
```

> **\[9\]** accepts one required argument (`voltage`) and three optional arguments (`state`, `action`, and `type`). This function can be called in any of the following ways:

```python
parrot(1000)                                          # 1 positional argument
parrot(voltage=1000)                                  # 1 keyword argument
parrot(voltage=1000000, action='VOOOOOM')             # 2 keyword arguments
parrot(action='VOOOOOM', voltage=1000000)             # 2 keyword arguments
parrot('a million', 'bereft of life', 'jump')         # 3 positional arguments
parrot('a thousand', state='pushing up the daisies')  # 1 positional, 1 keyword
```

> **\[10\]** but all the following calls would be invalid:

```python
parrot()                     # required argument missing
parrot(voltage=5.0, 'dead')  # non-keyword argument after a keyword argument
parrot(110, voltage=220)     # duplicate value for the same argument
parrot(actor='John Cleese')  # unknown keyword argument
```

> **\[11\]** In a function call, keyword arguments must follow positional arguments. All the keyword arguments passed must match one of the arguments accepted by the function (e.g. `actor` is not a valid argument for the `parrot` function), and their order is not important. This also includes non-optional arguments (e.g. `parrot(voltage=1000)` is valid too). No argument may receive a value more than once.

::: note
Пример с попугаем — отсылка к скетчу Monty Python «Dead Parrot» (Python и назван в честь Monty Python). *Bereft of life*, *pushing up the daisies* — шутливые способы сказать «мёртв». Учить их не надо, просто чтобы ты не споткнулся.
:::

## Часть 2. Глоссарий: 12 новых слов

Слова из предыдущего урока (default value, keyword argument, mutable, pass, return, raise) здесь не повторяются — тут то, что нового дал текст. Все они очень частые и в доках, и в рабочих разговорах.

| # | Слово / фраза | Значение | Из текста → свой пример | Заметки |
| --- | --- | --- | --- | --- |
| 1 | **specify** \[ˈspesɪfaɪ\] | указать, задать (явно) | *to specify a default value* → Please specify the Odoo version in the ticket. | Сущ.: *specification* (spec). *specific* = конкретный |
| 2 | **mandatory** / **optional** | обязательный / необязательный | *the mandatory argument*, *one of the optional arguments* → The VAT field is mandatory for companies. | = *required* / *not required*. В Odoo: *required=True* |
| 3 | **in several ways** | несколькими способами | *can be called in several ways* → We can solve this in several ways. | Предлог **in**: in a different way, in the same way |
| 4 | **introduce** | вводить, знакомить с (новым) | *This example also introduces the in keyword* → Odoo 17 introduced a new syntax for views. | Вводят и фичи, и баги: *the patch introduced a regression* = патч принёс регрессию |
| 5 | **test whether (or not)** | проверять, … ли | *This tests whether or not a sequence contains a certain value* → This method tests whether the invoice is posted. | whether = «ли». *or not* можно опустить |
| 6 | **evaluate** \[ɪˈvæljueɪt\] | вычислять (выражение); оценивать | *The default values are evaluated*… → The domain is evaluated on the server side. | В бизнесе: *evaluate a proposal* = оценить. Не путай с *estimate* (оценить сроки) |
| 7 | **at the point of** sth | в момент чего-то | *at the point of function definition* → The price is fixed at the point of order confirmation. | Всегда с **the**: at the point of… |
| 8 | **scope** | область видимости; рамки (проекта) | *in the defining scope* → This feature is out of scope for the MVP. | Два значения! Код: *local / global scope*. Проект: *in scope / out of scope* |
| 9 | **make a difference** | иметь значение, влиять | *This makes a difference when the default is a mutable object* → Adding an index made a huge difference. | **make**, не do. *It makes no difference* = без разницы |
| 10 | **such as** | такой как, например | *a mutable object such as a list* → modules such as Sales and Inventory | После него — сущ. В доках *such as*, в разговоре чаще *like* |
| 11 | **accumulate** \[əˈkjuːmjəleɪt\] | накапливать(ся) | *accumulates the arguments passed to it* → Old logs accumulate on the server and fill the disk. | Сущ.: *accumulation*. Похоже: *pile up* (разг.) |
| 12 | **subsequent** \[ˈsʌbsɪkwənt\] | последующий, следующий | *on subsequent calls* → The first deploy worked, but subsequent deploys failed. | Предлог: **on** subsequent calls. Наречие: *subsequently* = впоследствии |

::: note
**Бонус**: **be shared between** (абз. 7) = «быть общим для»: *the default is shared between subsequent calls*. **instead** в конце предложения = «вместо этого»: *you can write the function like this instead*. А **instead of** + сущ./‑ing — в середине: *use None instead of an empty list*.
:::

## Часть 3. Языковой фокус

### 3.1. Артикли в тексте доки: проверяем три вопроса из урока про артикли

Помнишь три вопроса из урока про артикли? 1) Исчисляемое в ед. числе — никогда не «голое». 2) Понятно, какой именно? → **the**. 3) Один из многих / впервые упоминаем → **a/an**. Смотри, как это работает в тексте:

| Из текста | Артикль | Почему |
| --- | --- | --- |
| to specify **a** default value | a | впервые, «какое-то» значение по умолчанию |
| **The** default value is evaluated only once | the | уже знаем, о каком речь: о том самом значении аргумента |
| giving only **the** mandatory argument | the | обязательный аргумент тут один (prompt) — понятно, какой |
| giving **one of the** optional argument**s** | one of the + мн. ч. | ⚠️ частая ошибка! после *one of the* — всегда мн. число |
| introduces **the** `in` keyword | the | конкретное ключевое слово с именем |
| whether **a** sequence contains **a** certain value | a, a | любая последовательность, какое-то значение |
| at **the** point of function definition | the + — | устойчивое *at the point of*; *function definition* — процесс, без артикля |
| **a** mutable object such as **a** list | a, a | один пример из класса |
| or instances of most classes | — | мн. число в общем смысле |
| one required argument and three optional argument**s** | — | числительное заменяет артикль; после *three* — мн. число |
| `None`, Python | — | имена собственные без артикля |

::: warning
**Ловушка**. *a function* (первый раз) → *the function* (дальше в том же тексте). Посмотри на абз. 1: *This creates **a** function that can be called*… — а в абз. 2 уже *This function*. Так и пиши в тикетах и код-ревью: сначала *a*, потом *the* / *this*.
:::

### 3.2. Язык правил: как дока формулирует, что «так работает»

- **Present Simple Passive** — для правил и того, как устроен язык: *The default value **is evaluated** only once*. *This function **can be called** in several ways*. Не *was evaluated*, не *has been evaluated*: это правило «всегда», не событие в прошлом.
- **Модальные для правил**: *keyword arguments **must** follow positional arguments* (обязательно), *No argument **may** receive a value more than once* (запрещено = *may not / no … may*).
- **will** — для результата кода: *This **will print** 5*. Так говорят на код-ревью: *This will raise a KeyError if the key is missing*.
- **If + Present Simple**, без will: ***If you don't want** the default to be shared…, you can write*… (не *If you won't want*).
- **would be** — гипотетически: *all the following calls **would be** invalid* («были бы, если бы ты так написал»).
- **Сокращённый пассив**: *the arguments **passed** to it* = the arguments *that are passed* to it; *the arguments **accepted** by the function*. Очень частая конструкция в доках Odoo тоже: *the records **returned** by search()*.
- **fewer** arguments (исчисляемое), не *less arguments* — это было в тексте «Dealing with Bugs».

### 3.3. Почему это важно именно в Odoo

Мутабельный default — классика и в Odoo-коде. Например, `def _prepare_lines(self, vals=[])` или `def action_send(self, partner_ids={})`: на первом вызове всё работает, а на следующих в списке «копятся» данные из прошлых вызовов — и баг проявляется только на продакшене под нагрузкой. Ровно про это задание E.

## Часть 4. Упражнения для самопроверки

### A. Вопросы по тексту (ответь коротко по-английски)

1. What does a default value allow you to do? (абз. 1)
2. In `ask_ok`, which argument is mandatory and which arguments are optional? (абз. 1–2)
3. What does the `in` keyword test? (абз. 3)
4. Why does the example with `i = 5` print 5, not 6? (абз. 4)
5. When does "the default value is evaluated only once" make a difference? (абз. 5)
6. Why does the function `f(a, L=[])` print `[1, 2, 3]` on the third call? (абз. 5–6)
7. How does the fixed version of `f` avoid the problem? (абз. 7)
8. Name three rules for keyword arguments in a function call. (абз. 11)

### B. Артикли: a / an / the / — (впиши)

Мини-дока к Odoo-методу. Помни про три вопроса из [урока 16](/directions/english/lessons/grammar-articles/).

> The method `_compute_total()` takes (1) \_\_\_ optional argument `currency`. If you don't pass (2) \_\_\_ currency, the method uses (3) \_\_\_ company currency. (4) \_\_\_ default value is evaluated only once, so never use (5) \_\_\_ empty list as a default. Use (6) \_\_\_ `None` instead. (7) \_\_\_ mutable objects such as lists and dictionaries are shared between subsequent calls. This is one of (8) \_\_\_ most common (9) \_\_\_ (mistake / mistakes) in Python code, and it can take (10) \_\_\_ hour or more to find it in (11) \_\_\_ production log.

### C. Вставь слово из глоссария (в нужной форме)

*specify · mandatory · optional · evaluate · at the point of · scope · make a difference · such as · accumulate · subsequent · test whether*

1. The `partner_id` field is \_\_\_: you can't save an invoice without it.
2. The `note` field is \_\_\_, so the user can leave it empty.
3. Please \_\_\_ the Odoo version and the database name in the ticket.
4. The first deploy went fine, but \_\_\_ deploys failed because of a cache issue.
5. If we don't clean the queue, failed jobs will \_\_\_ and slow down the server.
6. Adding an index on this field \_\_\_ a huge \_\_\_: the report now takes 2 seconds instead of 40.
7. This method \_\_\_ the invoice is already posted.
8. Python \_\_\_ default values only once, \_\_\_ function definition.
9. A variable that you define inside a function isn't visible in the global \_\_\_.
10. Avoid mutable defaults, \_\_\_ lists, dictionaries and sets.

### D. Valid or invalid? (как в абз. 9–10)

```python
def send_invoice(invoice_id, email=None, attach_pdf=True, lang='en_US'):
    ...
```

Для каждого вызова напиши *valid* или *invalid*. Для invalid — одно предложение по-английски, почему (используй язык абз. 10–11: *required argument missing*, *must follow*, *receives a value more than once*, *doesn't match*…).

```python
send_invoice(42)                              # 1
send_invoice()                                # 2
send_invoice(42, lang='de_DE')                # 3
send_invoice(email='a@client.com', 42)        # 4
send_invoice(42, invoice_id=43)               # 5
send_invoice(42, 'a@client.com', False)       # 6
send_invoice(42, language='de_DE')            # 7
send_invoice(attach_pdf=False, invoice_id=42) # 8
```

## Часть 5. Письменное задание

::: note
Удобнее за компьютером. A–D проверь сам по ключам ниже.
:::

### E. Объясни баг junior-коллеге (6–8 предложений)

Ситуация: на код-ревью ты видишь в модуле метод

```python
def _prepare_lines(self, vals=[]):
    vals.append({'name': self.name})
    return vals
```

Напиши комментарий к pull request (или сообщение в Slack) junior-разработчику: что не так, что произойдёт на последующих вызовах, почему (как это объясняет дока) и как исправить. Можешь закончить фразой о том, как ты бы проверил фикс.

**Требования**: минимум 4 слова из глоссария (например, *evaluate, subsequent, accumulate, mandatory/optional, make a difference, such as*); минимум одно *one of the … + мн. число*; одно *will* для результата кода (*This will return*…); артикли — осознанно: сначала *a*, потом *the*.

**Чек-лист перед отправкой**: нет Past Perfect без второго, более раннего прошлого действия · правило → Present Simple (*is evaluated*), не *was* · *If you pass*…, а не *If you will pass*… · *one of the most common mistakes* · *I would like to*, а не *I would to* · *fewer* arguments · орфография: *argument* (не argue‑ment), *subsequent, separately, environment*.

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A**. (возможны другие формулировки)

1. It allows you to call a function with fewer arguments than it is defined to allow.
2. `prompt` is mandatory; `retries` and `reminder` are optional.
3. It tests whether or not a sequence contains a certain value.
4. Because default values are evaluated at the point of function definition: when `def` runs, `i` is still 5. Changing `i` later doesn't change the default.
5. When the default is a mutable object such as a list, a dictionary, or an instance of most classes.
6. Because the same list `L` is created only once and is shared between subsequent calls, so the arguments accumulate in it.
7. It uses `None` as the default and creates a new empty list inside the function on each call (`if L is None: L = []`).
8. Keyword arguments must follow positional arguments; they must match one of the arguments accepted by the function; their order is not important; no argument may receive a value more than once. (любые три)

**B**.

1. an (optional — гласный звук)
2. a (какую-то валюту)
3. the (у компании одна валюта — понятно, какая)
4. The (то самое значение по умолчанию)
5. an (empty — гласный звук)
6. — (`None` — имя, без артикля)
7. — (мн. число в общем смысле)
8. the (one of the most…)
9. mistakes (после one of the — мн. число!)
10. an (hour — h не читается, \[aʊə\])
11. the (конкретный лог продакшена) — допустимо и *a production log*, если имеешь в виду «какой-то из логов»

**C**.

1. mandatory
2. optional
3. specify
4. subsequent
5. accumulate
6. made … difference
7. tests whether
8. evaluates … at the point of
9. scope
10. such as

**D**.

1. valid — only the mandatory argument.
2. invalid — the required argument `invoice_id` is missing.
3. valid — 1 positional, 1 keyword argument.
4. invalid — a non-keyword (positional) argument follows a keyword argument; keyword arguments must follow positional arguments. (Это даже SyntaxError.)
5. invalid — `invoice_id` receives a value more than once (TypeError: got multiple values for argument 'invoice\_id').
6. valid — 3 positional arguments.
7. invalid — `language` doesn't match any of the arguments accepted by the function (unknown keyword argument).
8. valid — 2 keyword arguments; their order is not important.

</details>
