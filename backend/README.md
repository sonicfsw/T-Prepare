# T-Prepare backend

Backend реализует серверную часть T-Prepare по ТЗ и заданию по безопасности: учетные записи, роли, хранение данных в MongoDB, обработку учебных материалов, генерацию тестов, сохранение результатов, аудит и резервное копирование.

## Запуск

1. Создайте окружение и установите зависимости:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. Поднимите MongoDB и настройте переменные:

```bash
cp .env.example .env
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

3. Для генерации вариантов ответов через OpenAI заполните `OPENAI_API_KEY` в `.env`.

4. Для входа через Google создайте OAuth Client ID в Google Cloud Console и заполните в `.env`:

```env
GOOGLE_OAUTH_CLIENT_ID=...
GOOGLE_OAUTH_CLIENT_SECRET=...
```

Для локальной проверки добавьте redirect URI:

```text
http://localhost:8000/accounts/google/login/callback/
```

## Статический анализ Python

Команды для локального запуска из корня репозитория:

```bash
backend/.venv/bin/python -m pip install -r backend/requirements-bandit.txt
backend/.venv/bin/python -m bandit -r backend/core backend/tprepare_backend backend/manage.py \
  -x backend/tprepare_backend/test_settings.py -f json -o /tmp/tprepare-bandit.json
```

GitHub Actions запускает Bandit при push и pull request. Полный JSON-отчёт
доступен в артефакте `bandit-report`. Проверка падает при находках с уровнем
`MEDIUM` или `HIGH`. Находки уровня `LOW` видны в отчёте.

## API

- `POST /api/auth/register/` - регистрация пользователя.
- `POST /api/auth/login/` - вход и получение токена.
- `GET /api/auth/social/session/` - обмен OAuth-сессии Google на токен приложения.
- `GET /api/auth/me/` - текущий пользователь.
- `PUT /api/auth/profile/` - изменение имени и почты текущего пользователя.
- `POST /api/auth/change-password/` - смена пароля текущего пользователя.
- `GET|POST /api/subjects/` - список и создание блоков вопросов.
- `GET|PUT|DELETE /api/subjects/<id>/` - просмотр, редактирование и удаление блока.
- `GET /api/subjects/<id>/stats/` - статистика по блоку вопросов.
- `POST /api/subjects/<id>/tests/` - создание теста.
- `GET /api/tests/<id>/` - просмотр созданного теста.
- `POST /api/tests/<id>/submit/` - отправка ответов.
- `GET /api/results/` - результаты тестирования.
- `GET /api/results/<id>/` - просмотр одного результата тестирования.
- `GET /api/admin/overview/` - сводка администратора по пользователям, блокам, тестам, результатам и аудиту.
- `GET /api/admin/users/` - список пользователей, только администратор.
- `PUT /api/admin/users/<id>/` - изменение роли или статуса пользователя, только администратор.
- `GET /api/audit/` - журнал безопасности, только администратор.
- `GET /api/admin/backup/` - резервная копия, только администратор.

## Аудит зависимостей

Запуск из корня проекта с выводом всех результатов в терминал:

```bash
backend/.venv/bin/python -m pip install -r backend/requirements-audit.txt
python3 run_audit.py
```

Скрипт проверяет Python requirements, установленное Python-окружение и npm
package-lock.json, включая тестовые зависимости. Нужен доступ к PyPI и npm.
При находках выводятся пакеты, идентификаторы и доступные исправления;
при сетевой ошибке проверка помечается как незавершённая. Код выхода:
`0` — нет находок, `1` — уязвимости, `2` — ошибка, `130` — прерывание.
Скрипт не обновляет зависимости автоматически. Его можно запускать по абсолютному пути.

Результаты проверки, исправления и команды повторного запуска:
[отчёт от 27 ноября 2026 года](../docs/security/dependency-audit-2026-11-27/REPORT.md).

## Резервное копирование через CLI

```bash
python manage.py backup_mongo backup.json
```
