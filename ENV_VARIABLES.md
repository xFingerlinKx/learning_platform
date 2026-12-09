# Environment Variables Reference

Полный список переменных окружения для обучающей платформы.

## 🔴 Обязательные для Production

Без этих переменных приложение не запустится на Vercel:

| Переменная | Описание | Пример значения |
|------------|----------|-----------------|
| `DJANGO_SETTINGS_MODULE` | Модуль настроек Django | `config.settings.prod` |
| `DJANGO_SECRET_KEY` | Секретный ключ для криптографии | Сгенерировать: см. ниже |
| `DATABASE_URL` | Pooled connection string от Neon | `postgresql://user:pass@ep-xxx-pooler.eu-central-1.aws.neon.tech/main?sslmode=require` |
| `ALLOWED_HOSTS` | Список разрешённых хостов (через запятую) | `your-project.vercel.app` |

### Генерация DJANGO_SECRET_KEY

```bash
python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())'
```

Или онлайн: https://djecrety.ir/

## 🟡 Обязательные для GitHub Actions

Для автоматических миграций добавить в GitHub Secrets:

| Secret | Описание | Значение |
|--------|----------|----------|
| `DATABASE_URL_UNPOOLED` | Direct connection от Neon (без `-pooler`) | `postgresql://user:pass@ep-xxx.eu-central-1.aws.neon.tech/main?sslmode=require` |
| `DJANGO_SECRET_KEY` | Тот же ключ, что в Vercel Production | Скопировать из Vercel |

## 🟢 Опциональные для Production

Эти переменные включают дополнительные функции:

### Email (регистрация и сброс пароля)

#### Вариант 1: Gmail SMTP

| Переменная | Описание | Пример |
|------------|----------|--------|
| `EMAIL_HOST_USER` | Gmail-адрес | `your-email@gmail.com` |
| `EMAIL_HOST_PASSWORD` | App Password (16 символов без пробелов) | `abcd efgh ijkl mnop` |
| `DEFAULT_FROM_EMAIL` | От кого письма | `noreply@your-domain.com` |

Как получить App Password:
1. Включить 2FA в Google Account
2. https://myaccount.google.com/apppasswords
3. Create → выбрать Mail и устройство → Generate

#### Вариант 2: Brevo (рекомендуется)

| Переменная | Описание | Пример |
|------------|----------|--------|
| `BREVO_API_KEY` | API ключ от Brevo | `xkeysib-xxx` |
| `EMAIL_HOST_USER` | Email отправителя | `noreply@your-domain.com` |
| `DEFAULT_FROM_EMAIL` | Тот же email | `noreply@your-domain.com` |

Получить API Key: https://app.brevo.com/settings/keys/api

**Примечание:** Без настроенной почты регистрация по email работать не будет. GitHub OAuth работает без настройки email.

### GitHub OAuth

| Переменная | Описание | Где получить |
|------------|----------|--------------|
| `GITHUB_CLIENT_ID` | Client ID OAuth App | https://github.com/settings/developers |
| `GITHUB_CLIENT_SECRET` | Client Secret OAuth App | Там же |

Callback URL при создании OAuth App:
```
https://your-project.vercel.app/accounts/github/login/callback/
```

### Мониторинг ошибок (Sentry)

| Переменная | Описание | Где получить |
|------------|----------|--------------|
| `SENTRY_DSN` | DSN проекта Sentry | https://sentry.io → Project Settings → Client Keys (DSN) |

Без Sentry ошибки будут только в логах Vercel (хранятся 1 час на Hobby).

## 🔵 Для локальной разработки

Создать файл `.env` в корне проекта (не коммитить!):

```bash
# Django
DJANGO_SETTINGS_MODULE=config.settings.local
DJANGO_SECRET_KEY=local-dev-secret-key-not-for-production
DEBUG=True

# Database (если используешь Postgres локально)
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/learnsite

# Allowed hosts
ALLOWED_HOSTS=localhost,127.0.0.1

# Email (опционально, по умолчанию консольный backend)
# EMAIL_HOST_USER=your-email@gmail.com
# EMAIL_HOST_PASSWORD=your-app-password

# GitHub OAuth (опционально)
# GITHUB_CLIENT_ID=your-client-id
# GITHUB_CLIENT_SECRET=your-client-secret
```

Или использовать SQLite (по умолчанию):
```bash
# Если DATABASE_URL не задан, используется SQLite
# База создаётся автоматически в db.sqlite3
```

## 🔧 Переменные для тестового окружения (CI)

Файл `config/settings/test.py` уже настроен, переменные не нужны.

GitHub Actions использует PostgreSQL из services в `.github/workflows/ci.yml`.

## Таблица всех переменных по окружениям

| Переменная | Local | Vercel Preview | Vercel Production | GitHub Actions |
|------------|-------|----------------|-------------------|----------------|
| `DJANGO_SETTINGS_MODULE` | `config.settings.local` | `config.settings.prod` | `config.settings.prod` | `config.settings.prod` (migrate) / `test` (CI) |
| `DJANGO_SECRET_KEY` | любой | ✅ генерировать | ✅ генерировать | ✅ тот же из Prod |
| `DATABASE_URL` | SQLite или Postgres | ✅ preview-ветка Neon | ✅ main Neon | ✅ (для migrate) |
| `DATABASE_URL_UNPOOLED` | — | — | — | ✅ direct Neon |
| `ALLOWED_HOSTS` | `localhost` | `*.vercel.app` | `your-project.vercel.app` | — |
| `EMAIL_HOST_USER` | ❓ опционально | ❓ опционально | ❓ опционально | — |
| `EMAIL_HOST_PASSWORD` | ❓ | ❓ | ❓ | — |
| `BREVO_API_KEY` | ❓ | ❓ | ❓ | — |
| `GITHUB_CLIENT_ID` | ❓ | ❓ | ❓ | — |
| `GITHUB_CLIENT_SECRET` | ❓ | ❓ | ❓ | — |
| `SENTRY_DSN` | — | ❓ опционально | ❓ опционально | — |

✅ — обязательно  
❓ — опционально  
— — не используется

## Проверка настроенных переменных

### Локально

```bash
python manage.py check --deploy
```

Покажет предупреждения о безопасности, если что-то не настроено.

### На Vercel

1. Vercel Dashboard → Project → Settings → Environment Variables
2. Проверить, что все обязательные переменные заданы
3. Для Preview и Production можно задавать разные значения

### В GitHub Actions

1. GitHub → Repository → Settings → Secrets and variables → Actions
2. Должны быть:
   - `DATABASE_URL_UNPOOLED`
   - `DJANGO_SECRET_KEY`

## Безопасность переменных

### ❌ Никогда не коммитить в репозиторий:
- Любые пароли, токены, API keys
- Production SECRET_KEY
- Реальные DATABASE_URL

### ✅ Можно коммитить:
- `.env.example` с примерами без реальных значений
- Настройки модулей (`DJANGO_SETTINGS_MODULE`)
- Публичные URL (`ALLOWED_HOSTS` можно, если домен известен)

### 🔒 Хранение секретов:
- **Vercel:** Environment Variables (зашифровано)
- **GitHub:** Secrets (зашифровано, не видны в логах)
- **Локально:** `.env` файл в `.gitignore`

## FAQ

### Можно ли использовать одну БД для Prod и Preview?

Не рекомендуется. Создать отдельную ветку БД в Neon:
1. Neon Dashboard → Create Branch
2. Имя: `preview`
3. Скопировать connection string
4. В Vercel добавить `DATABASE_URL` для Preview окружения

### Как поменять SECRET_KEY в production без downtime?

Django поддерживает список ключей в `SECRET_KEY_FALLBACKS`:

1. Сгенерировать новый ключ
2. Добавить старый в `SECRET_KEY_FALLBACKS` в `prod.py`
3. Задеплоить
4. Поменять `DJANGO_SECRET_KEY` в Vercel на новый
5. Редеплоить
6. Через неделю убрать `SECRET_KEY_FALLBACKS`

### Нужен ли ALLOWED_HOSTS для localhost?

Нет, `config/settings/local.py` уже содержит `localhost` и `127.0.0.1`.

### Как проверить, что Neon подключается?

```bash
# Локально с Neon URL
export DATABASE_URL="postgresql://..."
python manage.py migrate
python manage.py dbshell
# Должна открыться psql-консоль
```

### Можно ли использовать другую почту вместо Gmail/Brevo?

Да, любой SMTP или HTTP API. Настроить в `config/settings/prod.py` через django-anymail.

Поддерживаемые провайдеры: https://anymail.dev/en/stable/esps/

---

**Дополнительная документация:**
- [DEPLOYMENT.md](DEPLOYMENT.md) — пошаговая инструкция развёртывания
- [README.md](README.md) — быстрый старт и локальная разработка
- [docs/PLAN.md](docs/PLAN.md) — технический план MVP
