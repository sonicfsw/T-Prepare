# Задание для GPT: отчет по лабораторной работе 5

## Роль

Ты помогаешь подготовить отчет по лабораторной работе по безопасности программного обеспечения. Нужно написать отчет на русском языке по фактически выполненной доработке проекта T-Prepare.

## Тема лабораторной работы

Добавление авторизации через Google с использованием протокола OAuth 2.0 в Django-проекте.

## Исходное задание

В веб-приложение нужно добавить авторизацию через сторонний сервис на основе OAuth 2.0, чтобы пользователи могли входить с помощью учетной записи Google или другого сервиса. В работе предлагается использовать SDK `django-allauth`.

## Описание проекта

T-Prepare - учебная веб-платформа для подготовки к тестированию. Пользователь может зарегистрироваться, войти в систему, загрузить вопросы из файла или создать их вручную, пройти тест и посмотреть результаты. Администратор управляет пользователями, просматривает статистику, журнал событий безопасности и выгружает резервную копию данных.

Технологии:

- Frontend: Vue 3, Vue Router, Vite, JavaScript, Less.
- Backend: Python, Django 5.2.5.
- База данных приложения: MongoDB.
- Служебная metadata-база Django: SQLite.
- Аутентификация до лабораторной: email/password и собственный подписанный Bearer-token Django.

## Что было реализовано

1. В backend добавлена зависимость `django-allauth[socialaccount]==65.11.1`.
2. В `settings.py` подключены:
   - `django.contrib.admin`;
   - `django.contrib.sites`;
   - `allauth`;
   - `allauth.account`;
   - `allauth.socialaccount`;
   - `allauth.socialaccount.providers.google`.
3. Добавлены middleware:
   - `django.contrib.auth.middleware.AuthenticationMiddleware`;
   - `django.contrib.messages.middleware.MessageMiddleware`;
   - `allauth.account.middleware.AccountMiddleware`.
4. Настроены:
   - `AUTHENTICATION_BACKENDS`;
   - `SITE_ID`;
   - `LOGIN_REDIRECT_URL`;
   - `ACCOUNT_LOGOUT_REDIRECT_URL`;
   - `SOCIALACCOUNT_PROVIDERS` для Google;
   - `OAUTH_PKCE_ENABLED`;
   - scope `profile` и `email`.
5. Google OAuth credentials вынесены в переменные окружения:
   - `GOOGLE_OAUTH_CLIENT_ID`;
   - `GOOGLE_OAUTH_CLIENT_SECRET`.
6. В `urls.py` добавлены:
   - `/admin/`;
   - `/accounts/` для маршрутов `django-allauth`;
   - `/api/auth/social/session/` для обмена Django/allauth-сессии на токен T-Prepare.
7. В backend добавлена функция `get_or_create_social_user()`:
   - получает email и имя из Django-пользователя после OAuth-входа;
   - ищет пользователя T-Prepare в MongoDB по email;
   - если пользователь есть и активен, выдает обычный токен приложения;
   - если пользователя нет, создает его с ролью `student`, либо `admin`, если это первый пользователь в системе;
   - записывает события аудита `auth.social_register`, `auth.social_login_success`, `auth.social_login_failed`.
8. В CORS middleware добавлен заголовок `Access-Control-Allow-Credentials: true`, чтобы frontend мог получить session cookie после OAuth callback.
9. Во frontend добавлены:
   - кнопка `Войти через Google` в форме входа;
   - helper `startGoogleLogin()`;
   - helper `completeSocialLogin()`;
   - страница `/oauth/callback`, которая завершает OAuth-вход и сохраняет Bearer-token в localStorage.

## Важные файлы

- `backend/requirements.txt`
- `backend/tprepare_backend/settings.py`
- `backend/tprepare_backend/urls.py`
- `backend/core/services/auth.py`
- `backend/core/views.py`
- `backend/core/security/middleware.py`
- `backend/.env.example`
- `vue-project/src/services/security.js`
- `vue-project/src/components/LoginPopUp.vue`
- `vue-project/src/pages/OAuthCallback.vue`
- `vue-project/src/router/index.js`

## Как работает сценарий входа

1. Пользователь нажимает кнопку `Войти через Google` во frontend.
2. Vue перенаправляет пользователя на backend route `/accounts/google/login/?process=login`.
3. `django-allauth` запускает OAuth 2.0 flow с Google.
4. После успешной авторизации Google возвращает пользователя на callback allauth.
5. allauth создает Django-сессию и перенаправляет пользователя на frontend `/oauth/callback`.
6. Страница `/oauth/callback` вызывает `/api/auth/social/session/` с `credentials: "include"`.
7. Backend проверяет, что Django/allauth-сессия активна.
8. Backend создает или находит пользователя T-Prepare в MongoDB.
9. Backend выдает обычный Bearer-token T-Prepare.
10. Frontend сохраняет token в localStorage и перенаправляет пользователя в личный кабинет.

## Что нужно упомянуть в разделе безопасности

- OAuth 2.0 позволяет не хранить пароль Google в приложении.
- Пароль пользователя Google не передается backend-приложению.
- Для OAuth-провайдера запрашиваются только минимально необходимые данные: профиль и email.
- Google OAuth client id/secret хранятся в `.env`, а не в исходном коде.
- Включен PKCE (`OAUTH_PKCE_ENABLED`), что снижает риск перехвата authorization code.
- После OAuth-входа приложение продолжает использовать собственную авторизацию API через короткоживущий подписанный токен.
- Для социальных входов ведется аудит успешных и неуспешных событий.
- Доступ к данным по-прежнему ограничивается ролями `student` и `admin` и проверкой владельца данных.

## Что нужно упомянуть как ограничения

- Для запуска нужно создать OAuth Client ID в Google Cloud Console.
- Для локальной проверки нужно добавить redirect URI: `http://127.0.0.1:8000/accounts/google/login/callback/` или `http://localhost:8000/accounts/google/login/callback/`, в зависимости от адреса backend.
- После установки `django-allauth` нужно выполнить миграции Django: `python manage.py migrate`.
- В учебной реализации включен `SOCIALACCOUNT_LOGIN_ON_GET=True`, чтобы кнопку входа было проще подключить во Vue. В production предпочтительнее запускать OAuth handshake через POST с CSRF-защитой.

## Желаемая структура отчета

1. Титульная часть.
2. Цель работы.
3. Постановка задачи.
4. Краткое описание проекта T-Prepare.
5. Теоретическая справка: OAuth 2.0 и `django-allauth`.
6. Архитектура реализованного решения.
7. Описание изменений backend.
8. Описание изменений frontend.
9. Настройка Google OAuth Client.
10. Проверка работоспособности.
11. Анализ безопасности.
12. Вывод.

## Стиль отчета

Пиши академично, но понятно. Не выдумывай скриншоты и результаты, которых нет. Если нужны места под изображения, добавь подписи вида: `[Скриншот 1 - кнопка входа через Google]`.
