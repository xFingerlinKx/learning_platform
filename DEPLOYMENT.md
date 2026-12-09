# Deployment Guide

Инструкция по развёртыванию обучающей платформы на Vercel + Neon.

## Предварительные требования

### 1. Создать аккаунт Vercel (Hobby)

1. Зарегистрироваться на https://vercel.com
2. Выбрать Hobby plan (бесплатный)
3. Подключить личный GitHub-аккаунт
4. Убедиться, что репозиторий `xFingerlinKx/learning_platform` доступен

### 2. Создать проект Neon (Free)

1. Зарегистрироваться на https://neon.tech
2. Создать новый проект:
   - Имя: `learning-platform` (или любое)
   - Регион: `EU Central (Frankfurt)` — aws-eu-central-1
   - PostgreSQL версия: 17
3. Создать базу данных `main` (создаётся автоматически)
4. Скопировать две connection strings:
   - **Pooled connection** (с `-pooler` в хосте) → `DATABASE_URL`
   - **Direct connection** (без `-pooler`) → `DATABASE_URL_UNPOOLED`

Пример:
```
# Pooled (для runtime)
postgresql://user:pass@ep-xxx-pooler.eu-central-1.aws.neon.tech/main?sslmode=require

# Direct (для миграций)
postgresql://user:pass@ep-xxx.eu-central-1.aws.neon.tech/main?sslmode=require
```

## Развёртывание на Vercel

### Шаг 1: Импортировать репозиторий

1. В Vercel Dashboard: **New Project**
2. Import Git Repository → выбрать `xFingerlinKx/learning_platform`
3. Framework Preset: **Other** (Vercel автоопределит Django)
4. Root Directory: оставить `.`

### Шаг 2: Настроить переменные окружения

Добавить в Project Settings → Environment Variables:

#### Production (обязательные)

```bash
DJANGO_SETTINGS_MODULE=config.settings.prod
DJANGO_SECRET_KEY=<сгенерировать ниже>
DATABASE_URL=<pooled connection от Neon>
ALLOWED_HOSTS=<имя-проекта>.vercel.app
```

Генерация SECRET_KEY:
```bash
python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())'
```

#### Preview (рекомендуется)

Создать отдельную ветку БД в Neon для Preview:
1. В Neon Dashboard: Create Branch → `preview`
2. Скопировать pooled connection для preview
3. В Vercel добавить переменную для Preview окружения:

```bash
DATABASE_URL=<pooled connection от preview-ветки>
```

Остальные переменные (`DJANGO_SETTINGS_MODULE`, `DJANGO_SECRET_KEY`, `ALLOWED_HOSTS`) наследуются из Production.

### Шаг 3: Deploy

1. Нажать **Deploy**
2. Дождаться сборки (2-4 минуты)
3. Проверить:
   - Открыть deployment URL
   - Перейти на `/healthz` → должен вернуть `{"status": "ok"}`
   - Главная страница должна открыться

## Настройка миграций (GitHub Actions)

### Добавить GitHub Secrets

В репозитории `xFingerlinKx/learning_platform`:

Settings → Secrets and variables → Actions → New repository secret

Добавить:

| Name | Value |
|------|-------|
| `DATABASE_URL_UNPOOLED` | Direct connection от Neon (без `-pooler`) |
| `DJANGO_SECRET_KEY` | Тот же ключ, что в Vercel |

### Первый запуск миграций

После первого deploy в `main`:

1. GitHub Actions автоматически запустит `migrate.yml`
2. Проверить в Actions tab, что миграции прошли успешно
3. Если упали — проверить секреты и логи

### Создание суперпользователя

Supabase/Neon не имеют встроенной консоли Django, поэтому:

**Вариант 1: Локально с production БД**

```bash
export DATABASE_URL="<direct connection от Neon>"
export DJANGO_SETTINGS_MODULE=config.settings.prod
python manage.py createsuperuser
```

**Вариант 2: Временный management command**

Добавить файл `apps/core/management/commands/create_admin.py`:

```python
from django.core.management.base import BaseCommand
from apps.accounts.models import User

class Command(BaseCommand):
    def handle(self, *args, **options):
        if not User.objects.filter(email="admin@example.com").exists():
            User.objects.create_superuser("admin@example.com", "changeme123")
            self.stdout.write(self.style.SUCCESS("Admin created"))
```

Запустить через Vercel CLI:
```bash
vercel env pull .env.production
source .env.production
python manage.py create_admin
```

Затем удалить команду и поменять пароль в админке.

## Настройка опциональных сервисов

### Email (для регистрации и сброса пароля)

#### Вариант 1: Gmail SMTP (быстрее, но может попадать в спам)

1. Включить 2FA в Google Account
2. Создать App Password: https://myaccount.google.com/apppasswords
3. Добавить в Vercel:

```bash
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=<16-значный app password>
DEFAULT_FROM_EMAIL=noreply@your-domain.com
```

#### Вариант 2: Brevo (рекомендуется для production)

1. Зарегистрироваться на https://www.brevo.com
2. Получить API key в Settings → API Keys
3. Добавить в Vercel:

```bash
BREVO_API_KEY=<your-api-key>
EMAIL_HOST_USER=noreply@your-domain.com
DEFAULT_FROM_EMAIL=noreply@your-domain.com
```

**Важно:** Для надёжной доставки нужен собственный домен с SPF/DKIM записями.

### GitHub OAuth

1. Создать OAuth App: https://github.com/settings/developers
   - Application name: `Learning Platform`
   - Homepage URL: `https://<ваш-проект>.vercel.app`
   - Authorization callback URL: `https://<ваш-проект>.vercel.app/accounts/github/login/callback/`
2. Скопировать Client ID и Client Secret
3. Добавить в Vercel:

```bash
GITHUB_CLIENT_ID=<client-id>
GITHUB_CLIENT_SECRET=<client-secret>
```

### Sentry (мониторинг ошибок)

1. Создать проект на https://sentry.io
2. Скопировать DSN
3. Добавить в Vercel:

```bash
SENTRY_DSN=<your-dsn>
```

## Проверка deployment

### Healthcheck

```bash
curl https://<ваш-проект>.vercel.app/healthz
# Должен вернуть: {"status":"ok"}
```

### Статика

Открыть DevTools → Network, проверить:
- JS/CSS файлы отдаются с `/static/assets/`
- Cache-Control: `public, max-age=31536000, immutable`

### База данных

```bash
curl https://<ваш-проект>.vercel.app/admin/
# Должен показать страницу входа в админку
```

## Troubleshooting

### Сборка упала на "npm ci"

Проверить `package-lock.json` закоммичен в репозиторий.

### Сборка упала на "build_content"

Проверить:
1. Все уроки проходят валидацию: `python manage.py validate_content`
2. Файл `_direction.yml` существует для каждого направления

### "Module not found: config.wsgi"

Проверить `vercel.json`:
```json
{
  "functions": {
    "config/wsgi.py": { ... }
  }
}
```

Путь должен совпадать с реальным расположением `wsgi.py`.

### Миграции не запускаются в GitHub Actions

Проверить:
1. `DATABASE_URL_UNPOOLED` в GitHub Secrets (без `-pooler`)
2. Neon не suspended (100 CU-часов не исчерпаны)
3. Логи в Actions → migrate workflow

### "OperationalError: database is suspended"

Neon Free исчерпал 100 CU-часов. Решения:
1. Дождаться начала следующего месяца
2. Апгрейд на Launch ($0.16/hour, только когда нужно)

### Статика не загружается

Проверить:
1. `npm run build` создаёт `static_dist/manifest.json`
2. `collectstatic` запущен в `vercel_build.py`
3. STATIC_URL в настройках

## Мониторинг

### Vercel Analytics

Включить в Project Settings → Analytics (бесплатно на Hobby).

### Neon Monitoring

Dashboard → Metrics:
- **Compute time:** следить, чтобы не превысить 100 CU-часов
- **Storage:** 1 ГБ лимит
- **Active time:** показывает, когда БД пробуждается

Алерт на 70% compute time:
1. Включить Email Notifications в Neon Settings
2. При достижении 70 CU-часов — уведомление на email

## Откат deployment

### В Vercel UI

1. Deployments → выбрать предыдущий успешный
2. `...` menu → Promote to Production
3. Instant Rollback (контент откатывается вместе с кодом)

### Откат миграций

Миграции **не откатываются** автоматически. Следовать правилу expand/contract:
1. Новые колонки добавляются как nullable
2. Старые колонки удаляются в отдельном релизе

Если нужен ручной откат:
```bash
python manage.py migrate app_name 0001_previous_migration
```

## Масштабирование (когда потребуется)

### Hobby → Pro

Когда исчерпаны квоты:
- 1M вызовов функции
- 4 часа Active CPU
- 100 ГБ transfer

Upgrade: Vercel Pro $20/месяц

### Neon Free → Launch

Когда исчерпаны:
- 100 CU-часов
- 1 ГБ storage

Upgrade: Launch pay-as-you-go ($0.16/compute hour, $0.000164/GB storage/hour)

### Миграция на VPS (если нужно)

Dockerfile готов, см. README раздел "Deployment на VPS".
