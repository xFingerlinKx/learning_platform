# Технический план MVP обучающей платформы

## Резюме

Обучающая платформа на Django + HTMX + PostgreSQL, развёрнутая на бесплатных тарифах Vercel Hobby и Neon Free.

**Главная идея:** Публичная часть (каталог, уроки, роадмапы) — готовые HTML-страницы, собираемые при деплое и отдаваемые с CDN без обращения к БД. Личная часть (вход, прогресс) — тонкий слой Django и Postgres, подгружаемый HTMX-фрагментами.

## Ключевые решения

| Тема | Решение | Почему |
|------|---------|--------|
| **Контент** | Markdown рендерится при сборке в HTML-фрагменты и JSON-индекс | Деплой и откат атомарны; публичные страницы не трогают БД |
| **Данные в БД** | Только пользователи, сессии, прогресс | Экономия лимита Neon Free (100 CU-часов) |
| **Публичные страницы** | Статичная HTML-оболочка без cookie, кэшируется на CDN | Убирает холодный старт Django с пути чтения урока |
| **Сессии/кэш** | Сессии в БД, кэш DatabaseCache, Argon2id | Нет общей памяти между serverless-инстансами |
| **Миграции** | GitHub Actions на прямом URL Neon | Деплой и миграция параллельны, expand/contract |
| **Почта** | django-anymail → Brevo через HTTP API | SMTP неудобен на serverless |

## Стек технологий

- **Python:** 3.13
- **Django:** 6.1.x
- **БД:** PostgreSQL 17 (Neon Free)
- **Аутентификация:** django-allauth 65.x (email + GitHub OAuth)
- **Frontend:** Vite 8.4 + Tailwind CSS 4.3 + HTMX 2.0
- **Markdown:** markdown-it-py + mdit-py-plugins
- **Санитайзер:** nh3 (ammonia Rust)
- **Пароли:** argon2-cffi
- **Deployment:** Vercel Hobby (Frankfurt)

## Архитектура

### Runtime

```
Браузер → Vercel CDN (кэш оболочек) → Django Function → Neon Postgres
           ↓
      Статика (Vite)
```

Публичные страницы кэшируются на CDN, персональные данные подгружаются фрагментами только при наличии cookie lg=1.

### Content Pipeline

```
content/*.md → validate_content → render (Markdown → HTML) 
  → sanitize (nh3) → content_dist/*.html + index.json
```

Контент валидируется и рендерится один раз при сборке, артефакты включены в бандл функции.

## Структура репозитория

```
learn-site/
├── pyproject.toml           # uv, зависимости, [tool.vercel]
├── vercel.json              # Vercel config
├── manage.py
├── config/
│   ├── settings/{base,local,prod,test}.py
│   ├── urls.py
│   └── wsgi.py
├── apps/
│   ├── core/                # healthz, middleware
│   ├── accounts/            # User, allauth adapters
│   ├── catalog/             # публичные view
│   ├── progress/            # LessonProgress, Enrollment
│   └── contentlib/          # schemas, loader, render, validators
├── content/                 # Markdown-уроки
│   └── odoo-functional/
│       ├── _direction.yml
│       └── lessons/*.md
├── frontend/
│   └── src/{main.ts, styles/}
├── templates/
├── content_dist/            # артефакт сборки
├── static_dist/             # артефакт Vite
├── scripts/vercel_build.py
└── .github/workflows/
```

## Формат урока

Уроки в `content/<direction>/lessons/<slug>.md` с YAML frontmatter:

```yaml
---
title: "Заголовок урока (до 80 символов)"
slug: lesson-slug
direction: odoo-functional
module: basics
order: 10
level: basic  # intro|basic|intermediate|advanced|expert
kind: lesson  # lesson|practice|cheatsheet|interview
est_minutes: 12
summary: "Краткое описание 60-200 символов"
outcomes:
  - "Настроить группу безопасности"
  - "Создать правило записи"
prerequisites: []
tags: [security, odoo]
applies_to: [odoo-17, odoo-18, odoo-19]
status: published  # draft|published
updated: 2026-12-09
lang: ru
---

# Markdown-тело урока

## Секция 1
...
```

## Модели данных

### User (apps.accounts)
- email (CITEXT, unique) — USERNAME_FIELD
- display_name (varchar 60)
- is_active, is_staff, is_superuser
- date_joined, last_login
- locale (varchar 5, default 'ru')

### LessonProgress (apps.progress)
- user (FK → User)
- direction_slug (varchar 64)
- lesson_key (varchar 128) — "direction/slug"
- done_at (timestamptz)
- content_hash (varchar 40)
- Уникальность: (user, lesson_key)

### Enrollment (apps.progress)
- user (FK → User)
- direction_slug (varchar 64)
- last_lesson_key (varchar 128, null)
- started_at, last_seen_at
- Уникальность: (user, direction_slug)

## Настройки Vercel

`vercel.json`:
```json
{
  "regions": ["fra1"],
  "functions": {
    "config/wsgi.py": {
      "maxDuration": 30,
      "excludeFiles": "{frontend/**,node_modules/**,content/**}"
    }
  },
  "headers": [
    {
      "source": "/static/(.*)",
      "headers": [
        { "key": "Cache-Control", "value": "public, max-age=31536000, immutable" }
      ]
    }
  ]
}
```

## Настройки Django Production

Из `config/settings/prod.py`:

```python
# Database (pooled Neon connection)
DATABASES = {
    "default": dj_database_url.config(env="DATABASE_URL", conn_max_age=0)
}
DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True
DATABASES["default"]["OPTIONS"] = {"prepare_threshold": None}

# Sessions & Cache (shared state)
SESSION_ENGINE = "django.contrib.sessions.backends.db"
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "django_cache",
    }
}

# Security
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

# Allauth
ACCOUNT_EMAIL_VERIFICATION = "mandatory"
ACCOUNT_RATE_LIMITS = {
    "login_failed": "5/m/ip,5/5m/key",
    "signup": "10/h/ip",
}
ALLAUTH_TRUSTED_PROXY_COUNT = 1
```

## CI/CD Pipeline

### Pull Request
1. Vercel собирает Preview (отдельная ветка БД)
2. GitHub Actions: lint (ruff), tests (pytest), content validation

### Merge в main
1. **Параллельно:**
   - Vercel Production Build
   - GitHub Actions: миграции на прямом URL Neon
2. Vercel запускает `scripts/vercel_build.py`:
   - `npm ci && npm run build`
   - `python manage.py build_content`
   - `python manage.py collectstatic`

### Откат
Instant Rollback в Vercel на предыдущий деплой (код + контент откатываются вместе).

## Команды управления

```bash
# Локальная разработка
docker compose up
python manage.py migrate
python manage.py createsuperuser

# Валидация контента
python manage.py validate_content

# Сборка контента
python manage.py build_content

# Создание кэш-таблицы
python manage.py createcachetable

# Очистка сессий
python manage.py clearsessions
```

## Переменные окружения

### Обязательные для production
- `DJANGO_SECRET_KEY` — секретный ключ
- `DATABASE_URL` — pooled Neon connection
- `ALLOWED_HOSTS` — через запятую

### Для миграций (GitHub Secrets)
- `DATABASE_URL_UNPOOLED` — прямой хост Neon
- `DJANGO_SECRET_KEY`

### Опциональные
- `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` — Gmail SMTP
- `BREVO_API_KEY` — Brevo API
- `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET` — GitHub OAuth
- `SENTRY_DSN` — мониторинг ошибок

## Ограничения бесплатных тарифов

### Vercel Hobby
- Функция: до 300с, 2 ГБ RAM / 1 vCPU
- Деплоев: 100/день
- 1M вызовов, 4ч Active CPU, 100 ГБ transfer/месяц
- Только некоммерческое использование

### Neon Free
- 100 CU-часов/месяц (≈400ч при 0.25 CU)
- 1 ГБ хранилища, 5 ГБ egress
- Scale-to-zero через 5 мин
- 10 веток, 1 ручной снимок

## Безопасность

- **XSS:** markdown-it html=False, nh3 sanitizer, строгий CSP
- **CSRF:** токены для всех POST
- **Пароли:** Argon2id, минимум 10 символов
- **Rate limits:** allauth + DatabaseCache (общий для инстансов)
- **Сессии:** DB, Secure, HttpOnly, SameSite=Lax, 30 дней
- **Email verification:** обязательное
- **Headers:** HSTS, X-Content-Type-Options, CSP

## Портируемость

Проект можно перенести на Render/Fly.io/VPS:
- Dockerfile включён
- compose.yaml для локальной разработки
- WhiteNoise для статики на обычном сервере
- Вся Vercel-специфика в `vercel.json` и `[tool.vercel]`

## Следующие шаги (после MVP)

- Полнотекстовый поиск (Pagefind)
- MFA (TOTP через allauth)
- Turnstile вместо honeypot
- Комментарии и обратная связь
- Серии дней и бейджи
- LLM-генерация персонализированных уроков
- Кастомный домен и Resend для почты

## Источники

- [Vercel: Python runtime](https://vercel.com/docs/functions/runtimes/python)
- [Vercel: Django on Vercel](https://vercel.com/docs/frameworks/backend/django)
- [Neon: Plans and limits](https://neon.com/docs/introduction/plans)
- [django-allauth](https://docs.allauth.org/)
