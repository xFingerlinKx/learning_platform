---
title: 'Техническое чтение: Python docs «Virtual Environments and Packages»'
slug: reading-python-docs-virtual-environments-and-packages
direction: english
module: week-9
order: 40
level: intermediate
kind: lesson
est_minutes: 30
summary: 'Техническое чтение: документация Python «Virtual Environments and Packages». Лексика, вопросы на понимание и ключи.'
outcomes:
- Оригинальный текст (Python 3 Official Documentation)
- Язык документации + связь с грамматикой Недели 9 и твоими ловушками
- E1. Interview Answer (100–130 words)
- E2. Quick Slack Reply to a Junior Colleague (2–3 sentences)
prerequisites: []
tags:
- english
- reading
- b1-b2
applies_to: []
sources: []
status: published
updated: 2026-12-27
lang: ru
---

Формат урока — **техническое чтение**.

Читаем реальную страницу из официальной документации Python 3 — [**«12. Virtual Environments and Packages»**](https://docs.python.org/3/tutorial/venv.html): зачем нужны виртуальные окружения, почему папка `.venv` лучше `.env`, в чём скрытая ловушка переменной `PYTHONPATH` и как работать с `pip freeze` и `requirements.txt`.

Почему именно эта тема в Неделе 9?

- В работе с Odoo ты постоянно держишь разные проекты и версии (Odoo 14 / 16 / 17, разные версии Python и пакетов в WSL и на серверах).
- На собеседованиях часто спрашивают про организацию окружений и зависимостей — и здесь отлично стыкуются **Reported speech** из [урока грамматики](/directions/english/lessons/grammar-reported-speech/) (*«документация утверждает, что…»*, *«тимлид попросил нас…»*) и **лексика про опыт и проекты** из вторника (*maintain, legacy code, migrate, deliver*).

Время на урок: **25–30 минут**. Сначала прочти рукописный конспект ниже, затем оригинальные отрывки, словарь и разбор ловушек — и выполни упражнения **A–E**.

---

---

## 📖 Оригинальный текст (Python 3 Official Documentation)

Читай без переводчика с первого раза: старайся уловить общую мысль каждого абзаца, а потом сверься со словарём ниже.

### Отрывок 1 — 12.1. Introduction

> Python applications will often use packages and modules that don’t come as part of the standard library. Applications will sometimes need a specific version of a library, because the application may require that a particular bug has been fixed or the application may be written using an **obsolete** version of the library’s interface. This means it may not be possible for one Python installation to **meet the requirements** of every application. If application A needs version 1.0 of a particular module but application B needs version 2.0, then the requirements are **in conflict** and installing either version 1.0 or 2.0 will **leave one application unable to run**. The solution for this problem is to create a virtual environment, a **self-contained** directory tree that contains a Python installation for a particular version of Python, plus a number of additional packages. Different applications can then use different virtual environments. To **resolve** the earlier example of **conflicting requirements**, application A can have its own virtual environment with version 1.0 installed while application B has another virtual environment with version 2.0. If application B requires a library be upgraded to version 3.0, this will not **affect** application A’s environment.

### Отрывок 2 — 12.2. Creating Virtual Environments

> A common directory location for a virtual environment is `.venv`. This name keeps the directory typically hidden in your shell and thus **out of the way** while giving it a name that explains why the directory exists. It also prevents **clashing with** `.env` environment variable definition files that some tooling supports. Once you’ve created a virtual environment, you may activate it. Activating the virtual environment will change your shell’s prompt to show what virtual environment you’re using, and modify the environment so that running `python` will get you that particular version and installation of Python. Note that the activated virtual environment does not **alter** the `PYTHONPATH` variable in any way. This may **lead to unexpected results** if the path includes references to code which is **incompatible with** the Python version the virtual environment is using. The best practice is to `unset PYTHONPATH` in bash or the equivalent for the shell you are using.

### Отрывок 3 — 12.3. Managing Packages with `pip`

> You can also install a specific version of a package by giving the package name followed by `==` and the version number. If you re-run this command, `pip` will notice that the requested version is already installed and do nothing. You can supply a different version number to get that version, or you can run `python -m pip install --upgrade` to upgrade the package to the latest version. `python -m pip list` will display all of the packages installed in the virtual environment. `python -m pip freeze` will produce a similar list of the installed packages, but the output uses the format that `python -m pip install` expects. A **common convention** is to put this list in a `requirements.txt` file:

```bash
(tutorial-env) $ python -m pip freeze > requirements.txt
(tutorial-env) $ cat requirements.txt
novas==3.1.1.3
numpy==1.9.2
requests==2.7.0
```

> The `requirements.txt` can then be **committed to version control** and **shipped** as part of an application. Users can then install all the necessary packages with `install -r`. `pip` has many more options. **Consult** the Installing Python modules guide for complete documentation for `pip`.

---

## 📚 Словарь урока (15 ключевых слов и фраз)

| # | Слово / выражение | Перевод и нюанс | Пример из Python / Odoo |
| --- | --- | --- | --- |
| 1 | **obsolete** | устаревший (вышедший из употребления; жёстче, чем *legacy*) | *This module still uses an **obsolete** XML-RPC endpoint.* |
| 2 | **meet the requirements** | соответствовать требованиям | *One global Python setup cannot **meet the requirements** of both Odoo 14 and Odoo 17.* |
| 3 | **be in conflict / conflicting requirements** | конфликтовать / противоречащие требования | *Two addons had **conflicting requirements** for `lxml`.* |
| 4 | **leave sb/sth unable to + V** | лишить возможности сделать что-то (сломать работу) | *Upgrading `werkzeug` globally **left the old project unable to start**.* |
| 5 | **self-contained** | самодостаточный, изолированный | *Each Odoo project runs in a **self-contained** `.venv` directory.* |
| 6 | **resolve (a conflict / an issue)** | разрешить (конфликт / проблему) | *Using separate environments **resolved** the dependency conflict.* |
| 7 | **affect** (+ сущ., **БЕЗ предлога!**) | влиять на (глагол; с предлогом *on* — только существительное *have an effect on*) | *Updating the library in project B will not **affect** project A.* |
| 8 | **out of the way** | в стороне, не мешаясь под ногами | *Keeping the venv hidden as `.venv` keeps it **out of the way**.* |
| 9 | **clash with** | конфликтовать с, пересекаться по имени / смыслу | *Naming the folder `.env` can **clash with** Docker environment files.* |
| 10 | **alter** | изменять, менять (формальнее и точнее, чем *change*) | *Activating `.venv` does not **alter** `PYTHONPATH`.* |
| 11 | **lead to (unexpected results)** | приводить к (неожиданным результатам) | *Leaving old paths in `PYTHONPATH` may **lead to** strange import errors.* |
| 12 | **incompatible with** | несовместимый с (предлог **with**, не ~~to~~!) | *That C-extension is **incompatible with** Python 3.12.* |
| 13 | **a common convention** | общепринятое соглашение, стандарт | *Pinning dependencies in `requirements.txt` is **a common convention**.* |
| 14 | **commit to version control** | закоммитить в систему контроля версий (Git) | *Always **commit** `requirements.txt` **to version control**, never `.venv`.* |
| 15 | **ship (as part of an app)** | поставлять (в составе приложения), выпускать | *The dependency list is **shipped** as part of the repository.* |

> 💡 **Бонус из текста:** **consult** *(the guide / the docs)* = свериться с документацией, обратиться к руководству (без предлога: *consult the guide*, НЕ ~~consult with the guide~~).

---

## 🔍 Язык документации + связь с грамматикой Недели 9 и твоими ловушками

### 1. Зачем в документации так часто стоит `will`?

Посмотри на фразы из текста:

- *«Python applications **will often use** packages…»*
- *«If you re-run this command, `pip` **will notice**…»*
- *«`pip list` **will display** all of the packages…»*

В технической документации `will` часто означает не «когда-нибудь в будущем», а **типичное, предсказуемое поведение системы** («обычно делает / поведёт себя так»). Переводить на русский лучше настоящим временем: *«Приложения на Python часто используют…», «pip замечает, что версия уже установлена…»*.

### 2. Пересказываем документацию и коллег (Reported speech из [урока грамматики](/directions/english/lessons/grammar-reported-speech/)!)

- **Общие факты и правила из документации — БЕЗ сдвига времён (Present Simple остаётся Present Simple):**
  - *The Python docs **state that** activating a virtual environment **does not alter** `PYTHONPATH`.*
  - *The documentation **notes that** `.venv` **prevents** clashing with `.env` files.*
- **Конкретный разговор с коллегой/клиентом в прошлом — сдвиг времён + прямой порядок слов в вопросах:**
  - *My teammate **told me** (НЕ* ~~*said me*~~*) **that** the upgrade **had broken** the legacy module.* (здесь Past Perfect оправдан, если речь про «сломал до того, как он сказал» — или допустим Past Simple *broke*).
  - *He **asked whether we had pinned** the package versions.* (НЕ ~~asked did we pin~~!)
  - *Our tech lead **told us to commit** `requirements.txt` to version control.* (*told/asked sb to V1*).

### 3. Твои типичные ловушки — проверь перед упражнениями!

1. **Предлоги:**
   - `affect` **без `on`**: *It won’t affect the staging server* (НЕ ~~affect on~~).
   - `incompatible with` (НЕ ~~incompatible to~~), `clash with`, `lead to`, `commit to version control`, `consult the docs` (без `with`).
2. **Артикли:**
   - `a virtual environment`, `an obsolete version`, `the standard library`, `a common convention`, но **без артикля**: `version control`, `best practice` (или `the best practice`), `Python 3.12`.
3. **`one of the` + множественное число + глагол в ед. ч.:**
   - *One of the main **advantages** of `.venv` **is** isolation.* (НЕ ~~one of the advantage are~~).
4. **`would like to + V1`:**
   - *I **would like to migrate** this legacy service to Python 3.12.* (НЕ ~~would like migrate~~).
5. **Лишний Past Perfect:**
   - Если просто рассказываешь факт в прошлом с указанием времени (*yesterday, last month, in 2024*), используй **Past Simple**: *Last month we **migrated** the Odoo project to Python 3.12* (НЕ ~~had migrated~~).
6. **Орфография:**
   - `envir**on**ment` (буква **n** перед **m**!), `req**uire**ments`, `incompat**i**ble`, `sep**a**rate`, `maint**e**nance`.

---

## ✍️ Упражнения (на английском)

### Exercise A — Reading Comprehension

Answer in **full English sentences** using information from the excerpts (try to paraphrase in your own words where possible):

1. Why might a single global Python installation fail to meet the requirements of two different applications?
2. What is a virtual environment, according to section 12.1?
3. If you upgrade a library to version 3.0 inside application B’s virtual environment, what happens to application A?
4. Give **two** reasons why `.venv` is a good directory name for a virtual environment.
5. What happens when you activate a virtual environment, and what important variable does activation **not** change?
6. Why does the documentation recommend running `unset PYTHONPATH`?
7. What is the key difference between `python -m pip list` and `python -m pip freeze`?

---

### Exercise B — Vocabulary in Context

Fill in the blanks with the correct word or phrase from today’s vocabulary (and 2 words from Tuesday’s lesson). Change the grammar form if needed:

**Word bank:** *obsolete · meet the requirements · conflicting · self-contained · resolve · affect · clash with · alter · lead to · incompatible with · convention · commit · ship · legacy code · migrate*

1. Upgrading `psycopg2` for the new service won’t \_\_\_\_\_\_\_\_\_\_ our other Odoo projects because each one has its own `.venv`.
2. We have to maintain some \_\_\_\_\_\_\_\_\_\_ written for Odoo 14, which relies on an \_\_\_\_\_\_\_\_\_\_ version of `Werkzeug`.
3. Running `python -m venv .venv` creates a \_\_\_\_\_\_\_\_\_\_ directory tree with its own interpreter and packages.
4. Two client modules had \_\_\_\_\_\_\_\_\_\_ requirements for `Pillow`, which left the invoice report unable to generate PDFs.
5. Naming your virtual environment `.env` may \_\_\_\_\_\_\_\_\_\_ configuration files used by Docker Compose.
6. Activating `.venv` does not \_\_\_\_\_\_\_\_\_\_ `PYTHONPATH`, and that can \_\_\_\_\_\_\_\_\_\_ unexpected import errors.
7. That older library is \_\_\_\_\_\_\_\_\_\_ Python 3.12, so we had to \_\_\_\_\_\_\_\_\_\_ the project carefully.
8. Following a common \_\_\_\_\_\_\_\_\_\_, our team pins package versions in `requirements.txt` and \_\_\_\_\_\_\_\_\_\_ it to version control.
9. Splitting the projects into separate environments quickly \_\_\_\_\_\_\_\_\_\_ the dependency issue.
10. One global environment simply cannot \_\_\_\_\_\_\_\_\_\_ of five different client repositories, and the dependency file is always \_\_\_\_\_\_\_\_\_\_ as part of the app.

---

### Exercise C — Reported Speech & Docs Paraphrasing (связка с уроком грамматики)

Rewrite each sentence in **Reported Speech**. Remember: keep Present Simple for timeless documentation facts; apply backshift and **statement word order** for past conversations!

1. Python docs: *“The activated virtual environment does not alter the `PYTHONPATH` variable.”*  
→ The Python documentation notes that \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_.
2. Python docs: *“`pip freeze` produces output in the format that `pip install` expects.”*  
→ The docs state that \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_.
3. Junior dev (yesterday): *“Did you activate the virtual environment before running `pip install`?”*  
→ Yesterday the junior developer asked me \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_.
4. Tech lead (on Monday): *“Don’t commit the `.venv` folder to Git, and pin every package in `requirements.txt`.”*  
→ On Monday our tech lead told us \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_.
5. Colleague (last week): *“I can’t install this package because it clashes with our current `lxml` version.”*  
→ Last week my colleague told me that \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_.
6. Client’s DevOps engineer (yesterday): *“Will upgrading Python 3.10 to 3.12 affect the Odoo 16 instance?”*  
→ Yesterday the DevOps engineer asked \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_.

---

### Exercise D — Spot and Fix the Mistakes (ловушки)

Every sentence has **1 or 2 mistakes** (prepositions, articles, `one of`, `would like`, Past Perfect, reported questions, or spelling). Rewrite each sentence correctly:

1. Upgrading this library in project B will not affect on project A’s enviroment.
2. One of the main advantage of virtual environments are isolation.
3. I would like isolate each Odoo project in a separate self-contained folder.
4. That old package is incompatible to Python 3.12 and can lead for unexpected results.
5. Last month we had migrated the billing service to Python 3.12 and resolved the conflict.
6. He said me that he had committed `requirments.txt` in version control.
7. My teammate asked did I unset `PYTHONPATH` before starting the server.
8. It is common convention to consult with the official docs before upgrading a major version.

---

#### E1. Interview Answer (100–130 words)

Imagine an interviewer asks you:

> **“How do you manage Python versions and dependencies across multiple Odoo projects?”**

Write a clear, natural B2-level answer (4–6 sentences or 2 short paragraphs). Include:

- at least **5 words/phrases from today’s reading** (e.g., *self-contained, conflicting requirements, affect, convention, commit to version control, incompatible with, resolve, alter*);
- at least **2 words from Tuesday’s lesson** (e.g., *maintain, legacy code, migrate, deliver, scalable, take ownership of*);
- at least **1 Reported Speech sentence** (e.g., *Our tech lead told us to…* or *The Python docs note that…*).

#### E2. Quick Slack Reply to a Junior Colleague (2–3 sentences)

A junior developer messages you in Slack:

> *“Hey! I activated `.venv`, but when I run Odoo it still imports an old module from another folder and crashes. Any idea why?”*

Reply in English using the explanation from **Excerpt 2** (*alter, PYTHONPATH, incompatible with, unset*).

---

<details>
<summary>🔑 Ключи для самопроверки (упражнения A–D) — открывай после выполнения</summary>

### Exercise A (sample answers)

1. Because different applications may require different (conflicting) versions of the same library — for example, one app may need a bug fix in a newer version while another relies on an obsolete interface.
2. It is a self-contained directory tree that holds a specific Python installation together with its own set of additional packages.
3. Nothing — upgrading a library inside application B’s virtual environment does not affect application A’s environment.
4. First, starting with a dot keeps it hidden in the shell and out of the way while still showing what it is for; second, it prevents clashing with `.env` files used for environment variables.
5. Activating it updates the shell prompt and modifies the environment so that `python` points to that environment’s interpreter. However, it does **not** alter the `PYTHONPATH` variable.
6. Because if `PYTHONPATH` points to code that is incompatible with the virtual environment’s Python version, it may lead to unexpected results.
7. `pip list` simply displays installed packages in a human-readable list, whereas `pip freeze` outputs them in the exact `package==version` format that `pip install -r` expects.

### Exercise B

1. **affect**
2. **legacy code**, **obsolete**
3. **self-contained**
4. **conflicting**
5. **clash with**
6. **alter**, **lead to**
7. **incompatible with**, **migrate**
8. **convention**, **commits** *(или commit, если «our team» как мн. ч., но в IT-английском чаще единственное: pins … and commits)*
9. **resolved**
10. **meet the requirements**, **shipped**

### Exercise C

1. The Python documentation notes that **the activated virtual environment does not alter the `PYTHONPATH` variable**. *(факт из доки — без backshift!)*
2. The docs state that **`pip freeze` produces output in the format that `pip install` expects**. *(факт из доки — без backshift!)*
3. Yesterday the junior developer asked me **if / whether I had activated** *(или **activated**)* **the virtual environment before running `pip install`**. *(прямой порядок слов, без did!)*
4. On Monday our tech lead told us **not to commit the `.venv` folder to Git and to pin every package in `requirements.txt`**.
5. Last week my colleague told me that **he/she couldn’t install that package because it clashed with our current `lxml` version**.
6. Yesterday the DevOps engineer asked **if / whether upgrading Python 3.10 to 3.12 would affect the Odoo 16 instance**.

### Exercise D

1. Upgrading this library in project B will not **affect** *(без on)* project A’s **environment** *(n перед m)*.
2. One of the main **advantages** of virtual environments **is** isolation.
3. I **would like to isolate** each Odoo project in a separate self-contained folder.
4. That old package is **incompatible with** Python 3.12 and can **lead to** unexpected results.
5. Last month we **migrated** *(Past Simple — есть маркер Last month, Past Perfect лишний)* the billing service to Python 3.12 and resolved the conflict.
6. He **told me** *(НЕ said me)* that he had committed **`requirements.txt`** *(u-i-r-e)* **to** *(НЕ in)* version control.
7. My teammate asked **if / whether I had unset** *(или **unset**)* `PYTHONPATH` before starting the server. *(прямой порядок слов!)*
8. It is **a** common convention to **consult the official docs** *(без with)* before upgrading a major version.

</details>
