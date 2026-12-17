# Внешняя проверка владельцем

Развернуть исходники 47f4ad96c1ab75ead1d229130d34ead428b383e5 для клиента и сервера. Приложенные сборки Vue используют локальный API. Для HTTPS пересобрать с VITE_API_BASE_URL=https://<домен-API>/api. Задать FRONTEND_URL и FRONTEND_ORIGINS с точным HTTPS-источником клиента без пути. Он же используется в CSRF_TRUSTED_ORIGINS. При раздельных адресах разрешить адрес API в connect-src в netlify.toml. Предпочтителен один сайт для cookie SameSite=Lax. Отключить DEBUG, настроить домен, доверенный прокси и HTTPS. Секреты хранить вне репозитория.

Адрес готового предпросмотра 47f4ad9 и имя OAuth-клиента в репозитории не заданы. В Netlify открыть Deploys → соответствующая сборка → URL и Commit. Для API в панели провайдера проверить внешний домен сервиса и исходную ревизию релиза, при сборке из архива сопоставить SHA-256 с журналом сборки. Зафиксировать оба адреса и полные SHA. Без домена нельзя указать фактический абсолютный redirect URI.

## TC-12

1. В Google Cloud Console открыть Google Auth Platform → Clients. Найти приложение по идентификатору из GOOGLE_OAUTH_CLIENT_ID, сверить название и разрешённый адрес перенаправления. Путь Django allauth строго /accounts/google/login/callback/ с завершающим слешем. Итоговый URI имеет вид `https://<домен-API>/accounts/google/login/callback/`. Если приложение смонтировано под префиксом, проверить фактически выданный redirect_uri. Для локальной конфигурации из README пример `http://localhost:8000/accounts/google/login/callback/`.
2. Открыть вход в чистом профиле. Нажать вход Google, использовать тестовую учётную запись. После возврата Django направляет на `<FRONTEND_URL>/oauth/callback`. Проверить ответы GET /api/auth/social/session/ и /api/auth/me/, код 200 и соответствие профиля.
3. Выйти, проверить отказ по завершённому сеансу. Реальный OAuth локально проверен. См. [TC-12](TC-12.md).

## Дополнительная проверка после публикации

TC-28 пройден локально. Внешний HTTPS и прокси в этот прогон не входили.

| Ресурс | Что сверить в Chrome → Network |
|---|---|
| /, /personalaccount, /admin | HTML, CSP с default-src 'self', object-src 'none', frame-ancestors 'none', form-action 'self', style-src 'self', ограниченным connect-src. Нет внешнего Google Fonts. X-Frame-Options DENY и X-Content-Type-Options nosniff. |
| /assets/*.css и *.ttf | text/css и font/ttf, nosniff, загрузка без ошибок. |
| /api/health/, /api/auth/login/, /api/auth/logout/, /api/subjects/ | JSON, nosniff, DENY, CSP с frame-ancestors 'none', Referrer-Policy same-origin и ограничение геолокации, камеры и микрофона. Server скрыт или без версий WSGI и Python. Django использует собственную CSP, отличную от Vue. |
| HTTPS | При штатных настройках без DEBUG ожидается HSTS с max-age=31536000 и includeSubDomains. Проверить заголовок после прокси и перенаправление HTTP на HTTPS. |
| GET /api/auth/csrf/ | Cache-Control с no-store, cookie csrftoken с HttpOnly, Secure на HTTPS, SameSite=Lax и Path=/. При создании Django-сессии проверить те же атрибуты у sessionid. |
| POST /api/subjects/ | При штатном сохранении проверить присутствие X-CSRFToken и CSRF-cookie, ответ 201. На тестовом стенде контроль без заголовка должен дать 403 без новой записи. Для OPTIONS разрешён только доверенный Origin, разрешены credentials и X-CSRFToken. |
| /api/admin/backup/ | no-store, доступ администратора. Не сохранять содержимое в отчёт. |

Закрыть значения Authorization, Cookie, Set-Cookie, X-CSRFToken, паролей, OAuth code/state, токенов, client_id и секретов. Скрыть адреса почты, ФИО, аватары, идентификаторы аккаунтов и параметры URL. Оставить названия заголовков, атрибуты cookie, метод, обезличенный путь, статус и номер сборки. Отдельно отметить ручные результаты по шагам записки. При автоматическом прогоне роль пользователя выполнял скрипт.
