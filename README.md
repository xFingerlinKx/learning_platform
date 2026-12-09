# Обучающая платформа

Платформа для публикации и изучения образовательных материалов по Odoo и другим технологиям.

## Технологии

- **Backend:** Django 6.1 + HTMX
- **Frontend:** Vite + Tailwind CSS 4 + TypeScript
- **База данных:** PostgreSQL 17
- **Аутентификация:** django-allauth (email + GitHub OAuth)
- **Контент:** Markdown с YAML frontmatter
- **Деплой:** Vercel Hobby + Neon Free Postgres

## Быстрый старт (локальная разработка)

### С Docker Compose

```bash
# Клонировать репозиторий
git clone https://github.com/xFingerlinKx/learning_platform.git
cd learning_platform

# Скопировать переменные окружения
cp .env.example .env

# Запустить контейнеры
docker compose up

# В другом терминале: применить миграции
docker compose exec web python manage.py migrate

# Создать суперпользователя
docker compose exec web python manage.py createsuperuser
```

Приложение доступно на http://localhost:8000

### Без Docker

Требования:
- Python 3.13
- PostgreSQL 17
- Node.js 22+
- uv (установить: `curl -LsSf https://astral.sh/uv/install.sh | sh`)

```bash
# Установить Python-зависимости
uv pip install -r pyproject.toml

# Установить npm-зависимости
npm ci

# Собрать фронтенд
npm run build

# Создать БД
createdb learnsite

# Применить миграции
python manage.py migrate

# Собрать контент
python manage.py build_content

# Собрать статику
python manage.py collectstatic --noinput

# Создать суперпользователя
python manage.py createsuperuser

# Запустить сервер
python manage.py runserver
```

## Переменные окружения

Смотри `.env.example` для полного списка. Обязательные для production:

- `DJANGO_SECRET_KEY` — секретный ключ Django (сгенерировать новый!)
- `DATABASE_URL` — pooled connection string от Neon
- `DATABASE_URL_UNPOOLED` — direct connection для миграций (GitHub Actions)
- `ALLOWED_HOSTS` — список хостов через запятую

Опциональные:
- `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` — для Gmail SMTP
- `BREVO_API_KEY` — для Brevo/SendinBlue
- `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET` — для GitHub OAuth
- `SENTRY_DSN` — для мониторинга ошибок

## GitHub Secrets для CI/CD

Для работы автоматических миграций и деплоя добавьте в Settings → Secrets:

- `DATABASE_URL_UNPOOLED` — прямое подключение к Neon (без `-pooler`)
- `DJANGO_SECRET_KEY` — секретный ключ

## Структура проекта

```
├── apps/                    # Django-приложения
│   ├── accounts/           # Пользователи
│   ├── catalog/            # Каталог курсов
│   ├── contentlib/         # Работа с контентом
│   ├── core/               # Общие компоненты
│   └── progress/           # Отслеживание прогресса
├── config/                 # Конфигурация Django
│   └── settings/           # Настройки для разных окружений
├── content/                # Markdown-контент с уроками
│   └── odoo-functional/    # Пример направления
├── frontend/               # Фронтенд-код
│   └── src/
├── scripts/                # Утилиты и скрипты
├── templates/              # Django-шаблоны
└── tests/                  # Тесты
```

## Команды управления

```bash
# Валидация контента
python manage.py validate_content

# Сборка контента в HTML
python manage.py build_content

# Создание кэш-таблицы для rate limits
python manage.py createcachetable

# Очистка старых сессий
python manage.py clearsessions
```

## Добавление контента

1. Создайте направление в `content/<direction>/` с файлом `_direction.yml`
2. Добавьте уроки в `content/<direction>/lessons/*.md`
3. Запустите валидацию: `python manage.py validate_content`
4. Соберите контент: `python manage.py build_content`

Формат урока смотри в `docs/PLAN.md`.

## Deployment на Vercel

1. Подключите репозиторий к Vercel
2. Создайте проект на Neon (Free tier)
3. Добавьте переменные окружения в Vercel:
   - `DJANGO_SETTINGS_MODULE=config.settings.prod`
   - `DJANGO_SECRET_KEY`
   - `DATABASE_URL` (pooled connection от Neon)
   - `ALLOWED_HOSTS`
4. Добавьте секреты в GitHub Actions для миграций
5. Push в `main` → автоматический деплой

## Лицензия

Проект создан для личных образовательных целей.

## Поддержка

Вопросы и предложения: создайте Issue в репозитории.
