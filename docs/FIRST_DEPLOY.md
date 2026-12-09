# First Deploy Checklist

Пошаговый чеклист для первого развёртывания на Vercel + Neon после merge PR в main.

## ✅ До deploy

- [x] PR смержен в `main`
- [ ] Создан проект Neon (Free tier)
- [ ] Созданы connection strings (pooled и direct)
- [ ] Добавлены GitHub Secrets для миграций
- [ ] Создан проект Vercel и подключён репозиторий

## 📝 Шаги после первого deploy

### 1. Дождаться успешного deploy

Vercel автоматически задеплоит `main` после merge.

Проверить в Vercel Dashboard:
- Deployment Status: ✅ Ready
- Build Logs: все шаги зелёные
- Function Logs: нет ошибок при старте

### 2. Проверить healthcheck

```bash
curl https://your-project.vercel.app/healthz
```

Должен вернуть:
```json
{"status": "ok"}
```

### 3. Создать кэш-таблицу для rate limits

Это **обязательный шаг** для работы allauth rate limits.

#### Вариант 1: Через Vercel CLI (рекомендуется)

```bash
# Установить Vercel CLI
npm install -g vercel

# Залогиниться
vercel login

# Перейти в директорию проекта
cd learning_platform

# Скачать environment variables
vercel env pull .env.production

# Создать кэш-таблицу
source .env.production
python manage.py createcachetable
```

#### Вариант 2: Локально с production БД

```bash
export DATABASE_URL="<direct connection от Neon>"
export DJANGO_SETTINGS_MODULE=config.settings.prod
python manage.py createcachetable
```

Команда создаст таблицу `django_cache` в базе данных.

### 4. Создать суперпользователя

#### Вариант 1: Через Vercel CLI

```bash
source .env.production
python manage.py createsuperuser
```

Ввести:
- Email: ваш email
- Password: надёжный пароль (минимум 10 символов)
- Password (again): повторить

#### Вариант 2: Временная команда (если CLI недоступен)

Создать файл `apps/core/management/commands/create_first_admin.py`:

```python
from django.core.management.base import BaseCommand
from apps.accounts.models import User

class Command(BaseCommand):
    help = 'Create first admin user'

    def add_arguments(self, parser):
        parser.add_argument('--email', type=str, required=True)
        parser.add_argument('--password', type=str, required=True)

    def handle(self, *args, **options):
        email = options['email']
        password = options['password']
        
        if User.objects.filter(email=email).exists():
            self.stdout.write(self.style.WARNING(f'User {email} already exists'))
            return
        
        User.objects.create_superuser(email, password)
        self.stdout.write(self.style.SUCCESS(f'Admin {email} created successfully'))
```

Закоммитить, задеплоить, потом запустить через Vercel CLI:

```bash
python manage.py create_first_admin --email=admin@example.com --password=YourSecurePassword123
```

После создания удалить эту команду и поменять пароль в админке.

### 5. Проверить админку

```bash
open https://your-project.vercel.app/admin/
```

Или:
```bash
curl -I https://your-project.vercel.app/admin/
# Должен вернуть 200 OK (или 302 redirect на login)
```

Войти с созданным email/password.

Проверить:
- Список пользователей виден
- Можно создать/редактировать пользователя
- Секция "Sites" от django.contrib.sites

### 6. Настроить email (опционально, но рекомендуется)

Без настройки email регистрация по email работать не будет.

#### Быстрый вариант: Gmail SMTP

1. Включить 2FA в Google Account
2. Создать App Password: https://myaccount.google.com/apppasswords
3. Добавить в Vercel Environment Variables:

```bash
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=abcdefghijklmnop
DEFAULT_FROM_EMAIL=noreply@example.com
```

4. Redeploy (Vercel → Deployments → Redeploy)

#### Продакшн-вариант: Brevo

Следовать инструкции в [DEPLOYMENT.md](../DEPLOYMENT.md).

### 7. Настроить GitHub OAuth (опционально)

1. Создать OAuth App: https://github.com/settings/developers
   - Homepage URL: `https://your-project.vercel.app`
   - Callback URL: `https://your-project.vercel.app/accounts/github/login/callback/`
2. Скопировать Client ID и Secret
3. Добавить в Vercel:

```bash
GITHUB_CLIENT_ID=...
GITHUB_CLIENT_SECRET=...
```

4. Redeploy

### 8. Проверить функциональность

#### Главная страница

```bash
curl https://your-project.vercel.app/
# Должна вернуть HTML с "Обучающая платформа"
```

#### Статика загружается

Открыть DevTools → Network:
- `/static/assets/main-*.js` → 200 OK
- `/static/assets/main-*.css` → 200 OK
- Cache-Control: `public, max-age=31536000, immutable`

#### Контент собран

```bash
# В Vercel Function Logs не должно быть ошибок о missing content
```

### 9. Мониторинг (опционально)

#### Vercel Analytics

1. Project Settings → Analytics → Enable
2. Бесплатно на Hobby: pageviews, top pages

#### Sentry

1. Создать проект: https://sentry.io
2. Скопировать DSN
3. Добавить в Vercel:

```bash
SENTRY_DSN=https://...@o....ingest.sentry.io/...
```

4. Redeploy

#### Neon Email Alerts

1. Neon Dashboard → Settings → Notifications
2. Включить Email alerts
3. Получишь уведомление при 70% compute time

## 🔍 Проверка после deploy

Быстрая проверка, что всё работает:

```bash
# Healthcheck
curl https://your-project.vercel.app/healthz
# → {"status":"ok"}

# Главная
curl -I https://your-project.vercel.app/
# → 200 OK

# Админка
curl -I https://your-project.vercel.app/admin/
# → 200 или 302

# Статика
curl -I https://your-project.vercel.app/static/assets/main-*.js
# → 200 OK, Cache-Control: immutable
```

Если всё зелёное — готово! 🚀

## ⚠️ Troubleshooting

### "Module not found: config.wsgi"

Проверить `vercel.json`:
```json
{
  "functions": {
    "config/wsgi.py": { ... }
  }
}
```

### "relation 'django_cache' does not exist"

Не выполнен `createcachetable`. Запустить через Vercel CLI.

### "ALLOWED_HOSTS validation failed"

Добавить в Vercel Environment Variables:
```bash
ALLOWED_HOSTS=your-project.vercel.app
```

### Миграции не запустились

Проверить в GitHub Actions → migrate workflow:
- `DATABASE_URL_UNPOOLED` в Secrets
- Neon не suspended (compute time не исчерпан)

### Email не отправляется

1. Проверить `EMAIL_HOST_USER` и `EMAIL_HOST_PASSWORD` в Vercel
2. Для Gmail: App Password (не обычный пароль!)
3. Проверить Function Logs: ошибки SMTP будут там

### GitHub OAuth не работает

1. Callback URL в OAuth App должен совпадать с deployment URL
2. `GITHUB_CLIENT_ID` и `GITHUB_CLIENT_SECRET` в Vercel
3. Redeploy после добавления переменных

## 📚 Дополнительно

- [DEPLOYMENT.md](../DEPLOYMENT.md) — полная инструкция по развёртыванию
- [ENV_VARIABLES.md](../ENV_VARIABLES.md) — справочник по переменным
- [README.md](../README.md) — локальная разработка

---

После выполнения всех шагов проект готов к использованию! 🎉
