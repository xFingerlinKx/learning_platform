---
title: 'Техническое чтение: Python docs «Dealing with Bugs»'
slug: reading-python-docs-dealing-with-bugs
direction: english
module: week-2
order: 40
level: intermediate
kind: lesson
est_minutes: 30
summary: 'Техническое чтение: Python docs «Dealing with Bugs». Оригинальный отрывок документации, словарь, вопросы и упражнения с ключами.'
outcomes:
- 'Глоссарий: 12 слов и фраз'
- 'Языковой фокус: что заметить в тексте'
prerequisites: []
tags:
- english
- reading
- b1-b2
applies_to: []
sources:
- title: 'Python 3 documentation: Dealing with Bugs'
  url: https://docs.python.org/3/bugs.html
lang: ru
status: published
updated: 2026-12-09
---

Читаем настоящую страницу из официальной документации Python: «**Dealing with Bugs**» — как правильно сообщать о багах в самом Python. Это продолжение темы «задачи, баги, релизы» (file a bug, patch, release, steps to reproduce) и грамматики Past Simple vs Present Perfect: в тексте полно **Present Perfect**, причём в пассиве (*has already been reported*, *has already been fixed*). А ещё там дважды встречается *would like to* — в правильной форме. Время: 25–30 минут.

::: note
**План урока**. 1) читаем отрывок два раза (сначала бегло, потом внимательно), 2) глоссарий из 12 слов и фраз, 3) языковой фокус: Present Perfect Passive и would like to, 4) упражнения A–C для самопроверки, 5) письменное задание D: свой issue в стиле доки + апдейт клиенту.
:::

## Часть 1. Текст

Источник: Python 3 documentation, «Dealing with Bugs» — [https://docs.python.org/3/bugs.html](https://docs.python.org/3/bugs.html). Цитирую дословно введение и два раздела (абзацы пронумеровал я, чтобы удобно ссылаться в вопросах).

::: note
**Как читать**. 1-й раз — бегло, не останавливаясь на незнакомых словах: просто пойми, о чём каждый абзац. 2-й раз — медленно, с глоссарием из части 2. Выделенные красным места — грамматика из части 3.
:::

### Dealing with Bugs

> **\[1\]** Python is a mature programming language which **has established** a reputation for stability. In order to maintain this reputation, the developers **would like to know** of any deficiencies you find in Python.

> **\[2\]** It can be sometimes faster to fix bugs yourself and contribute patches to Python as it streamlines the process and involves fewer people. Learn how to contribute.

### Documentation bugs

> **\[3\]** If you find a bug in this documentation or **would like to propose** an improvement, please submit a bug report on the issue tracker. If you have a suggestion on how to fix it, include that as well.

### Using the Python issue tracker

> **\[4\]** Issue reports for Python itself should be submitted via the GitHub issues tracker ([https://github.com/python/cpython/issues](https://github.com/python/cpython/issues)). The GitHub issues tracker offers a web form which allows pertinent information to be entered and submitted to the developers.

> **\[5\]** The first step in filing a report is to determine whether the problem **has already been reported**. The advantage in doing so, aside from saving the developers' time, is that you learn what **has been done** to fix it; it may be that the problem **has already been fixed** for the next release, or additional information is needed (in which case you are welcome to provide it if you can!). To do this, search the tracker using the search box at the top of the page.

> **\[6\]** If the problem you're reporting is not already in the list, log in to GitHub. If you don't already have a GitHub account, create a new account using the "Sign up" link. It is not possible to submit a bug report anonymously.

> **\[7\]** Being now logged in, you can submit an issue. Click on the "New issue" button in the top bar to report a new issue.

> **\[8\]** The submission form has two fields, "Title" and "Comment".

> **\[9\]** For the "Title" field, enter a very short description of the problem; fewer than ten words is good.

> **\[10\]** In the "Comment" field, describe the problem in detail, including what you expected to happen and what did happen. Be sure to include whether any extension modules were involved, and what hardware and software platform you were using (including version information as appropriate).

> **\[11\]** Each issue report **will be reviewed** by a developer who will determine what needs to be done to correct the problem. You will receive an update each time an action is taken on the issue.

### Getting started contributing to Python yourself

> **\[12\]** Beyond just reporting bugs that you find, you are also welcome to submit patches to fix them. You can find more information on how to get started patching Python in the Python Developer's Guide. If you have questions, the core-mentorship mailing list is a friendly place to get answers to any and all questions pertaining to the process of fixing issues in Python.

## Часть 2. Глоссарий: 12 слов и фраз

Слова из предыдущего урока (patch, file a bug, release, reproduce) не повторяются — здесь то, что нового дал текст. Многие из них — «книжные»: в документации и официальных письмах они звучат естественно, а в разговоре есть попроще (указал в колонке «Заметки»).

| # | Слово / фраза | Значение | Пример из текста → свой пример | Заметки |
| --- | --- | --- | --- | --- |
| 1 | **mature** \[məˈtʃʊə\] | зрелый, устоявшийся (о продукте, технологии) | *Python is a mature programming language* → Odoo is a mature ERP, but some community modules aren't mature yet. | ≠ «матёрый». Противоположность: *immature*, *early-stage* |
| 2 | **establish a reputation for** sth | заработать, сформировать репутацию | *has established a reputation for stability* → Our team has established a reputation for fast bug fixes. | Предлог **for**. Present Perfect: процесс шёл годами, результат — сейчас |
| 3 | **deficiency** | недостаток, изъян, слабое место | *any deficiencies you find in Python* → The audit found several deficiencies in the access rights. | Формально. В разговоре: *problem, issue, gap* |
| 4 | **streamline** | упростить и ускорить процесс (убрать лишние шаги) | *it streamlines the process* → The new CI pipeline has streamlined our deployments. | Очень частое в IT и в резюме: *streamlined the release process* |
| 5 | **contribute** (patches) **to** sth | внести вклад, прислать изменения в проект | *contribute patches to Python* → I've contributed a few fixes to OCA modules. | Предлог **to**. Сущ.: *a contribution*, *a contributor* |
| 6 | **issue tracker** | баг-трекер, система задач (GitHub Issues, Jira) | *submit a bug report on the issue tracker* → Please log it in the issue tracker, not in the chat. | **on** / **in** the tracker — оба ок |
| 7 | **submit** a report / an issue | отправить, подать (официально) | *please submit a bug report* → I've submitted the issue with steps to reproduce. | Синонимы: file, log, open an issue. submit — чуть официальнее |
| 8 | **pertinent** | относящийся к делу, существенный | *allows pertinent information to be entered* → Please attach only pertinent logs, not the whole file. | Книжное = *relevant*. В речи говори relevant |
| 9 | **determine whether** … | выяснить, определить, … ли | *determine whether the problem has already been reported* → First, we need to determine whether the bug is in Odoo core or in our module. | whether = «ли» (≈ if). После determine / check / find out |
| 10 | **aside from** | помимо, кроме | *aside from saving the developers' time* → Aside from the bug fix, this release includes two small features. | = apart from, besides. После него — сущ. или **-ing** |
| 11 | **you are welcome to**  • V | можете смело…, будем рады, если вы… | *you are welcome to provide it* → You're welcome to test it on staging before we deploy. | ≠ *You're welcome* («пожалуйста» в ответ на спасибо). Здесь **to + глагол** |
| 12 | **as appropriate** | по необходимости, где это уместно | *including version information as appropriate* → Update the documentation as appropriate. | Удобно в письмах и тикетах. Синоним: *where relevant* |

::: note
**Бонус**: **pertaining to** (абз. 12) = «касающийся» (*questions pertaining to the process*) — очень формально, в речи просто *about* / *related to*. **take (an) action on** sth (абз. 11) = «предпринять действие по задаче»: *each time an action is taken on the issue*.
:::

## Часть 3. Языковой фокус: что заметить в тексте

### 3.1. Present Perfect Passive: has / have been + V3

Present Perfect в активе (*I've fixed it*) разбирается в уроке про Past Simple vs Present Perfect. В документации и release notes его чаще встретишь в **пассиве**: важен результат и сам баг, а не то, *кто* это сделал.

| Из текста | Структура | Смысл |
| --- | --- | --- |
| whether the problem **has already been reported** | has + been + reported | кто-то уже завёл (кто — неважно) |
| what **has been done** to fix it | has + been + done | что уже сделано к этому моменту |
| the problem **has already been fixed** for the next release | has + been + fixed | результат есть сейчас, фикс попадёт в релиз |
| Python … **has established** a reputation | has + V3 (актив) | годы стабильности → репутация сейчас |

Как это строится:

```text
Active:   Someone has fixed the bug.        ->  Passive: The bug has been fixed.
Active:   We have deployed the patches.     ->  Passive: The patches have been deployed.
Negative: The issue hasn't been reproduced yet.
Question: Has the migration been tested on staging?
```

::: warning
**Те же правила, что в [уроке 9](/directions/english/lessons/grammar-past-simple-vs-present-perfect/)**. Есть точное время в прошлом (*yesterday, last week, on Monday, two days ago*) → **Past Simple Passive**: *The bug **was fixed** yesterday*, а не *has been fixed yesterday*. И не уходи в *had been fixed* — Past Perfect нужен только когда есть второе, более позднее действие в прошлом (*The bug had been fixed before the client noticed it*).
:::

А ещё в тексте есть **Future Passive**: *Each issue report **will be reviewed** by a developer* и **Present Simple Passive**: *each time an action **is taken***, *Issue reports should **be submitted***. Документация любит пассив: она описывает процесс, а не людей.

### 3.2. would like to + глагол

Абзацы 1 и 3: *the developers **would like to know***, *if you **would like to propose** an improvement*. Формула всегда одна: **would like + to + V**.

- ❌ I would to deploy it today. → ✅ I **would like to** deploy it today.
- ❌ I would like deploying it. → ✅ I **would like to** deploy it.
- В вопросе: ***Would you like** me **to** roll it back*?

### 3.3. Язык инструкций

- Повелительное наклонение: *Click on…, enter…, describe…, **Be sure to** include*… («обязательно укажите»). Так же пишутся шаги в баг-репорте.
- ***fewer** than ten words*: fewer — с исчисляемыми (fewer words, fewer people), **less** — с неисчисляемыми (less time, less downtime).
- *what you expected to happen and what **did** happen*: **did** перед глаголом в утверждении = усиление, контраст («а что произошло на самом деле»).
- ***Being now logged in**, you can*… — причастный оборот, книжный стиль. Сам так не пиши, проще: *Once you've logged in, you can*…

## Часть 4. Упражнения для самопроверки

### A. Вопросы по тексту (ответь коротко по-английски)

1. Why do the Python developers want to know about deficiencies in Python? (абз. 1)
2. Why can it be faster to fix a bug yourself? Give two reasons. (абз. 2)
3. Where should you report a bug in Python itself? (абз. 4)
4. What is the first step in filing a report? (абз. 5)
5. Apart from saving the developers' time, what is the advantage of searching the tracker first? (абз. 5)
6. Can you submit a bug report without a GitHub account? (абз. 6)
7. How long should the title be? (абз. 9)
8. List the things you should include in the "Comment" field. (абз. 10)

### B. Вставь слово или фразу из глоссария (в нужной форме)

*mature · streamline · deficiency · pertinent · determine whether · aside from · you are welcome to · as appropriate · issue tracker · contribute*

1. Automated tests and CI have \_\_\_ our release process: we now deploy twice a week.
2. Before we estimate the task, we need to \_\_\_ the client's requirement is a must-have or a nice-to-have.
3. \_\_\_ the bug fix, version 2.4 includes a new PDF report.
4. Odoo is a \_\_\_ product, but every new version still has some known issues.
5. Please create a ticket in the \_\_\_ instead of sending me screenshots in Telegram.
6. \_\_\_ check the changes on staging before we deploy them to production.
7. Include only \_\_\_ information in the bug report: version, environment, steps to reproduce.
8. I've \_\_\_ several fixes to OCA modules over the last few years.

### C. Present Perfect Passive или Past Simple Passive? Перепиши в пассиве

Пример: *Someone has already reported this issue*. → *This issue has already been reported*.

1. We have fixed the bug in the invoice report.
2. Someone has already reported this problem on GitHub.
3. We fixed the bug yesterday.
4. We haven't tested the migration script yet.
5. Have you deployed the patch to production?
6. The team lead reviewed my pull request two days ago.
7. A developer will review each issue report.
8. We have rolled out the new version to all servers.

## Часть 5. Письменное задание

::: note
Удобнее за компьютером. Ответы на A–C проверь сам по ключам ниже.
:::

### D1. Свой issue по правилам из доки

Вспомни реальный баг в Odoo или Python (свой или чужой модуль) и оформи его как GitHub issue по абзацам 9–10:

- **Title**: fewer than ten words.
- **Comment**: what you expected to happen and what did happen; whether any extra modules were involved; platform and versions (Odoo version, Python version, OS, staging / production); steps to reproduce.

### D2. Апдейт клиенту (4–6 предложений)

Тот же баг — но теперь напиши короткое письмо клиенту о его статусе. Используй минимум **2 пассива в Present Perfect** (*has been reported / fixed / deployed / tested*), минимум **1 Past Simple с маркером времени** и **1 фразу из глоссария** (например, *you're welcome to*… или *aside from*…).

**Чек-лист перед отправкой**: нет *has been + V3* рядом с yesterday / ago / last · нет *had been* без второго прошлого действия · *would like to*, а не *would to* · one of + мн. число · *the team lead*, но *Odoo* без артикля · орфография: *environment, requirement, experience*.

<details>
<summary>🔑 Ключи (не подглядывай до того, как сделаешь!)</summary>

**A**. (возможны другие формулировки)

1. To maintain Python's reputation for stability.
2. It streamlines the process, and it involves fewer people.
3. On the GitHub issues tracker ([github.com/python/cpython/issues](http://github.com/python/cpython/issues)).
4. To determine whether the problem has already been reported (search the tracker).
5. You learn what has been done to fix it: it may already be fixed for the next release, or the developers may need more information, which you can provide.
6. No. It is not possible to submit a bug report anonymously; you need a GitHub account.
7. Very short: fewer than ten words.
8. What you expected to happen and what actually happened; whether any extension modules were involved; the hardware and software platform; version information.

**B**.

1. streamlined
2. determine whether
3. Aside from
4. mature
5. issue tracker
6. You are welcome to (You're welcome to)
7. pertinent
8. contributed

Лишние: *deficiency*, *as appropriate*.

**C**.

1. The bug in the invoice report **has been fixed**.
2. This problem **has already been reported** on GitHub.
3. The bug **was fixed** yesterday. (yesterday → Past Simple Passive)
4. The migration script **hasn't been tested** yet.
5. **Has** the patch **been deployed** to production?
6. My pull request **was reviewed** by the team lead two days ago. (ago → Past Simple; *the team lead* — с артиклем)
7. Each issue report **will be reviewed** by a developer.
8. The new version **has been rolled out** to all servers.

</details>
