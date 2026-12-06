# Аудит зависимостей T Prepare

## Результат

Аудит выполнен 27 ноября 2026 года. Проверены прямые и транзитивные зависимости backend, тестов и frontend, включая инструменты разработки. После исправлений pip-audit и npm audit не находят известных уязвимостей в проверенных графах. Автотесты и production-сборка проходят.

| Область | До исправлений | После исправлений |
|---|---|---|
| Python по requirements-test.txt, включая requirements.txt | 184 записи об уязвимостях в 7 пакетах | 0 |
| Фактически установленное Python-окружение, включая инструменты | 197 записей в 12 пакетах | 0 |
| Frontend по package-lock.json | 23 затронутых пакета: 1 low, 9 moderate, 9 high, 4 critical | 0 |
| Старый корневой node_modules | 8 затронутых пакетов | Удалён из рабочего дерева; добавлен в .gitignore |

Числа pip-audit — записи advisories по пакетам, а npm — затронутые пакеты, включая родительские цепочки. Их нельзя складывать как число уникальных CVE. Аудит сообщает о известных уязвимых версиях, но не доказывает эксплуатацию каждой уязвимости именно в T-Prepare. Проверки исходного кода, ZAP и фаззинг относятся к отдельным этапам.

## Методика и исходные данные

Инструменты: pip-audit 2.10.1 с базой PyPI; npm audit 11.19.0 с реестром npm. Локальная среда: macOS ARM64, Python 3.14.5, Node 26.8.1. Python проверен двумя способами: разрешение requirements с транзитивными зависимостями и аудит фактически установленного окружения. Версии транзитивных пакетов в этих графах могут отличаться; оба итоговых графа проверены отдельно.

Исходные отчёты: [Python requirements](pip-before.json), [Python окружение](pip-installed-before.json), [frontend](npm-before.json), [старый node_modules](legacy-npm-before.json). Старый корневой node_modules проверен по его скрытому lock-файлу, скопированному во временный каталог для npm audit. Корневого package.json нет; рабочий frontend устанавливается в vue-project.

Исходные сканирования вернули код 1 из-за находок. Итоговые сканирования вернули код 0. Отдельные сетевые попытки завершались ошибками DNS/тайм-аутами; они повторены, ошибки соединения не засчитывались как отсутствие уязвимостей.

## Исправления Python

| Пакет | Исходная версия | Найдено записей | Исправленная версия |
|---|---|---:|---|
| django | 5.2.5 | 65 | 5.2.19 |
| django-allauth | 65.11.1 | 6 | 65.23.0 |
| pymongo | 4.14.0 | 5 | 4.20.2 |
| python-dotenv | 1.1.1 | 2 | 1.2.4 |
| pypdf | 6.0.0 | 101 | 6.21.4 |
| pytest | 8.4.2 | 2 | 9.2.0 |
| oauthlib | 3.3.1 | 3 | 4.0.1 |

Django сохранён в ветке 5.2. Обновлены django-allauth, pymongo, python-dotenv и pypdf. Pytest переведён на 9.2.0, поскольку исходное ограничение `<9` исключало исправленные версии. OAuthlib обновлён как транзитивная зависимость allauth.

В constraints-security.txt заданы минимальные исправленные версии oauthlib, certifi, dnspython, PyJWT и urllib3. Ограничения подключены из requirements.txt и действуют также при установке тестов. Дополнительно обновлён pip локального окружения. pip-audit закреплён отдельно в requirements-audit.txt и не добавлен в runtime-зависимости приложения.

Дополнительные находки установленного окружения:

| Пакет | До | После |
|---|---|---|
| certifi | 2026.7.22 | 2026.11.20 |
| dnspython | 2.8.0 | 2.9.2 |
| pip | 26.1.1 | 26.3 |
| pyjwt | 2.14.0 | 2.15.1 |
| urllib3 | 2.7.0 | 2.8.0 |

## Исправления frontend

Обновлены прямые и транзитивные зависимости; package-lock.json сохранён. Нижние границы прямых зависимостей подняты до проверенных версий. Vitest и coverage-v8 обновлены совместно с 3.2.4 до 4.1.12, Vue Test Utils — до 2.6.0, Vue DevTools — до 8.2.1. Минимальная версия Node указана в package.json; CI использует Node 24.

Для js-beautify закреплён glob 14.0.6, а для minimatch — 11.0.9 через overrides. Причина: актуальная цепочка Vue Test Utils → js-beautify → glob/editorconfig всё ещё ограничивала зависимости уязвимыми версиями. Эти overrides нужно пересмотреть при обновлении родительских библиотек. Совместимость проверена текущими компонентными тестами и сборкой; произвольные сценарии CLI js-beautify не входят в продуктовые тесты.

| Затронутый пакет или цепочка | Оценка npm | Версия до | Версия после или результат |
|---|---|---|---|
| @babel/core | low | 7.26.9 | 7.29.13 |
| @babel/helpers | moderate | 7.26.9 | 7.29.15 |
| @vitest/coverage-v8 | critical | 3.2.4 | 4.1.12 |
| @vitest/mocker | moderate | 3.2.4 | 4.1.12 |
| @vue/server-renderer | high | 3.5.13 | 3.5.46 |
| axios | high | 1.8.1 | 1.21.1 |
| browserslist | high | 4.24.4 | 4.29.6 |
| editorconfig | moderate | 1.0.7 | 3.0.2 |
| esbuild | moderate | 0.24.2 | 0.25.12 |
| follow-redirects | moderate | 1.15.9 | 1.16.3 |
| form-data | critical | 4.0.2 | 4.0.6 |
| glob | moderate | 10.5.0 | 14.0.6 |
| js-beautify | moderate | 1.15.4 | 2.0.3 |
| minimatch | moderate | 9.0.9 | 11.0.9 |
| nanoid | high | 3.3.8 | 3.3.20 |
| postcss | high | 8.5.2 | 8.5.34 |
| rollup | high | 4.34.8 | 4.68.8 |
| source-map-js | high | 1.2.1 | 1.2.4 |
| test-exclude | moderate | 7.0.2 | отсутствует на прежнем пути; итоговый граф проверен |
| tinypool | critical | 1.1.1 | отсутствует на прежнем пути; итоговый граф проверен |
| vite | high | 6.1.0 | 6.4.6 |
| vitest | critical | 3.2.4 | 4.1.12 |
| vue | high | 3.5.13 | 3.5.46 |

Старый корневой node_modules содержал уязвимые копии пакетов вне рабочего lock-файла. Папка удалена из рабочего дерева с локальной резервной копией во временном каталоге; в .gitignore добавлен `/node_modules/`. Удаление станет частью истории после коммита. Старые коммиты не переписывались.

## Повторная проверка работоспособности

- pip-audit по requirements с `--strict`: 0 находок; [отчёт](pip-after.json).
- pip-audit фактически установленного окружения: 0 находок; [отчёт](pip-installed-after.json).
- npm audit по итоговому lock-файлу: 0 находок всех уровней; [отчёт](npm-after.json).
- pip check: `No broken requirements found`.
- Чистая установка `npm ci`: успешна; [журнал](npm-ci.log).
- `python3 run_tests.py`: 97 серверных и 45 клиентских тестов прошли, 0 ошибок, 0 пропусков; [журнал](tests-after.log).
- `npm run build --prefix vue-project`: успешно; [журнал](build-after.log).

Локальные серверные интеграционные тесты используют mongomock. Живые Google OAuth/OpenAI, реальная MongoDB и ручные браузерные сценарии в этом этапе не проверялись. Для полного закрытия требования преподавателя о регрессии остаётся выполнить и записать ручное тестирование после обновлений. Метрики покрытия Vitest 4 рассчитываются иначе, поэтому прежние проценты из AUTOMATED_TESTS.md не следует напрямую сравнивать с новыми.

## Повторение аудита

Команды выполняются из корня репозитория. Для обращения к реестрам нужен доступ к сети. Отчёты ниже пишутся во временный каталог, чтобы не заменять исторические результаты этого этапа.

```sh
backend/.venv/bin/python -m pip install -r backend/requirements-test.txt -r backend/requirements-audit.txt
backend/.venv/bin/python -m pip_audit -r backend/requirements-test.txt --strict --format json --output /tmp/tprepare-pip-audit.json
backend/.venv/bin/python -m pip_audit --strict --format json --output /tmp/tprepare-pip-installed.json
npm ci --prefix vue-project
npm audit --prefix vue-project --json > /tmp/tprepare-npm-audit.json
backend/.venv/bin/python -m pip check
python3 run_tests.py
npm run build --prefix vue-project
```

Добавлен workflow `.github/workflows/dependency-audit.yml`: аудит Python и npm запускается на push, pull_request и вручную. Находки приводят к ошибке job; JSON-отчёты сохраняются даже при ошибке. Workflow подготовлен локально, удалённый запуск в рамках этого этапа не выполнялся.

## Реестр исходных уязвимостей

Полные описания, диапазоны версий и CVE/GHSA aliases сохранены в исходных JSON. Ниже перечислены все Python-находки requirements с применённой версией исправления. Для всех строк повторный аудит соответствующего пакета не выявил находок.

| Пакет | Идентификатор | Исправленная версия |
|---|---|---|
| django | PYSEC-2025-105 | 5.2.19 |
| django | PYSEC-2025-106 | 5.2.19 |
| django | PYSEC-2026-1296 | 5.2.19 |
| django | PYSEC-2025-107 | 5.2.19 |
| django | PYSEC-2025-108 | 5.2.19 |
| django | PYSEC-2025-104 | 5.2.19 |
| django | PYSEC-2025-109 | 5.2.19 |
| django | PYSEC-2026-42 | 5.2.19 |
| django | PYSEC-2026-44 | 5.2.19 |
| django | PYSEC-2026-47 | 5.2.19 |
| django | PYSEC-2026-46 | 5.2.19 |
| django | PYSEC-2026-45 | 5.2.19 |
| django | PYSEC-2026-43 | 5.2.19 |
| django | PYSEC-2026-2449 | 5.2.19 |
| django | PYSEC-2026-2448 | 5.2.19 |
| django | PYSEC-2026-48 | 5.2.19 |
| django | PYSEC-2026-49 | 5.2.19 |
| django | PYSEC-2026-53 | 5.2.19 |
| django | PYSEC-2026-52 | 5.2.19 |
| django | PYSEC-2026-51 | 5.2.19 |
| django | PYSEC-2026-50 | 5.2.19 |
| django | PYSEC-2026-55 | 5.2.19 |
| django | PYSEC-2026-54 | 5.2.19 |
| django | PYSEC-2026-50 | 5.2.19 |
| django | PYSEC-2026-43 | 5.2.19 |
| django | PYSEC-2026-42 | 5.2.19 |
| django | PYSEC-2025-107 | 5.2.19 |
| django | PYSEC-2025-109 | 5.2.19 |
| django | PYSEC-2026-44 | 5.2.19 |
| django | PYSEC-2025-108 | 5.2.19 |
| django | PYSEC-2026-46 | 5.2.19 |
| django | PYSEC-2025-106 | 5.2.19 |
| django | PYSEC-2026-45 | 5.2.19 |
| django | PYSEC-2025-104 | 5.2.19 |
| django | PYSEC-2026-53 | 5.2.19 |
| django | PYSEC-2026-48 | 5.2.19 |
| django | PYSEC-2026-49 | 5.2.19 |
| django | PYSEC-2026-52 | 5.2.19 |
| django | PYSEC-2026-47 | 5.2.19 |
| django | PYSEC-2026-51 | 5.2.19 |
| django | PYSEC-2026-55 | 5.2.19 |
| django | PYSEC-2026-54 | 5.2.19 |
| django | PYSEC-2025-105 | 5.2.19 |
| django | PYSEC-2026-199 | 5.2.19 |
| django | PYSEC-2026-197 | 5.2.19 |
| django | PYSEC-2026-200 | 5.2.19 |
| django | PYSEC-2026-198 | 5.2.19 |
| django | PYSEC-2026-201 | 5.2.19 |
| django | PYSEC-2026-1296 | 5.2.19 |
| django | PYSEC-2026-2090 | 5.2.19 |
| django | PYSEC-2026-2092 | 5.2.19 |
| django | PYSEC-2026-2091 | 5.2.19 |
| django | PYSEC-2026-2449 | 5.2.19 |
| django | PYSEC-2026-2448 | 5.2.19 |
| django | PYSEC-2026-200 | 5.2.19 |
| django | PYSEC-2026-3717 | 5.2.19 |
| django | PYSEC-2026-197 | 5.2.19 |
| django | PYSEC-2026-198 | 5.2.19 |
| django | PYSEC-2026-199 | 5.2.19 |
| django | PYSEC-2026-201 | 5.2.19 |
| django | PYSEC-2026-2090 | 5.2.19 |
| django | PYSEC-2026-2091 | 5.2.19 |
| django | PYSEC-2026-2092 | 5.2.19 |
| django | PYSEC-2026-3717 | 5.2.19 |
| django | PYSEC-2026-4035 | 5.2.19 |
| django-allauth | PYSEC-2025-111 | 65.23.0 |
| django-allauth | PYSEC-2025-110 | 65.23.0 |
| django-allauth | PYSEC-2026-56 | 65.23.0 |
| django-allauth | PYSEC-2025-111 | 65.23.0 |
| django-allauth | PYSEC-2026-56 | 65.23.0 |
| django-allauth | PYSEC-2025-110 | 65.23.0 |
| pymongo | PYSEC-2026-4295 | 4.20.2 |
| pymongo | PYSEC-2026-4294 | 4.20.2 |
| pymongo | PYSEC-2026-4297 | 4.20.2 |
| pymongo | PYSEC-2026-4296 | 4.20.2 |
| pymongo | CVE-2026-106435 | 4.20.2 |
| python-dotenv | PYSEC-2026-2270 | 1.2.4 |
| python-dotenv | PYSEC-2026-2270 | 1.2.4 |
| pypdf | PYSEC-2026-1833 | 6.21.4 |
| pypdf | PYSEC-2026-1831 | 6.21.4 |
| pypdf | PYSEC-2026-1832 | 6.21.4 |
| pypdf | PYSEC-2026-1829 | 6.21.4 |
| pypdf | PYSEC-2026-1828 | 6.21.4 |
| pypdf | PYSEC-2026-1827 | 6.21.4 |
| pypdf | PYSEC-2026-3015 | 6.21.4 |
| pypdf | PYSEC-2026-3013 | 6.21.4 |
| pypdf | PYSEC-2026-3024 | 6.21.4 |
| pypdf | PYSEC-2026-3005 | 6.21.4 |
| pypdf | PYSEC-2026-3027 | 6.21.4 |
| pypdf | PYSEC-2026-3017 | 6.21.4 |
| pypdf | PYSEC-2026-3014 | 6.21.4 |
| pypdf | PYSEC-2026-3019 | 6.21.4 |
| pypdf | PYSEC-2026-3023 | 6.21.4 |
| pypdf | PYSEC-2026-3012 | 6.21.4 |
| pypdf | PYSEC-2026-3006 | 6.21.4 |
| pypdf | PYSEC-2026-3021 | 6.21.4 |
| pypdf | PYSEC-2026-3007 | 6.21.4 |
| pypdf | PYSEC-2026-3011 | 6.21.4 |
| pypdf | PYSEC-2026-3026 | 6.21.4 |
| pypdf | PYSEC-2026-3004 | 6.21.4 |
| pypdf | PYSEC-2026-3016 | 6.21.4 |
| pypdf | PYSEC-2026-3020 | 6.21.4 |
| pypdf | PYSEC-2026-3025 | 6.21.4 |
| pypdf | PYSEC-2026-3010 | 6.21.4 |
| pypdf | PYSEC-2026-3022 | 6.21.4 |
| pypdf | PYSEC-2026-3009 | 6.21.4 |
| pypdf | PYSEC-2026-1833 | 6.21.4 |
| pypdf | PYSEC-2026-1829 | 6.21.4 |
| pypdf | PYSEC-2026-1832 | 6.21.4 |
| pypdf | PYSEC-2026-1831 | 6.21.4 |
| pypdf | PYSEC-2026-1827 | 6.21.4 |
| pypdf | PYSEC-2026-1828 | 6.21.4 |
| pypdf | PYSEC-2026-3018 | 6.21.4 |
| pypdf | PYSEC-2026-3023 | 6.21.4 |
| pypdf | PYSEC-2026-3022 | 6.21.4 |
| pypdf | PYSEC-2026-3017 | 6.21.4 |
| pypdf | PYSEC-2026-3019 | 6.21.4 |
| pypdf | PYSEC-2026-3020 | 6.21.4 |
| pypdf | PYSEC-2026-3018 | 6.21.4 |
| pypdf | PYSEC-2026-3021 | 6.21.4 |
| pypdf | PYSEC-2026-3011 | 6.21.4 |
| pypdf | PYSEC-2026-3007 | 6.21.4 |
| pypdf | PYSEC-2026-3004 | 6.21.4 |
| pypdf | PYSEC-2026-3005 | 6.21.4 |
| pypdf | PYSEC-2026-3006 | 6.21.4 |
| pypdf | PYSEC-2026-3014 | 6.21.4 |
| pypdf | PYSEC-2026-3024 | 6.21.4 |
| pypdf | PYSEC-2026-3026 | 6.21.4 |
| pypdf | PYSEC-2026-3016 | 6.21.4 |
| pypdf | PYSEC-2026-3010 | 6.21.4 |
| pypdf | PYSEC-2026-3015 | 6.21.4 |
| pypdf | PYSEC-2026-3025 | 6.21.4 |
| pypdf | PYSEC-2026-3013 | 6.21.4 |
| pypdf | PYSEC-2026-3009 | 6.21.4 |
| pypdf | PYSEC-2026-3012 | 6.21.4 |
| pypdf | PYSEC-2026-3027 | 6.21.4 |
| pypdf | PYSEC-2026-3611 | 6.21.4 |
| pypdf | PYSEC-2026-3610 | 6.21.4 |
| pypdf | PYSEC-2026-3613 | 6.21.4 |
| pypdf | PYSEC-2026-3612 | 6.21.4 |
| pypdf | PYSEC-2026-3613 | 6.21.4 |
| pypdf | PYSEC-2026-3610 | 6.21.4 |
| pypdf | PYSEC-2026-3612 | 6.21.4 |
| pypdf | PYSEC-2026-3611 | 6.21.4 |
| pypdf | PYSEC-2026-3656 | 6.21.4 |
| pypdf | PYSEC-2026-3655 | 6.21.4 |
| pypdf | PYSEC-2026-3655 | 6.21.4 |
| pypdf | PYSEC-2026-3656 | 6.21.4 |
| pypdf | PYSEC-2026-3910 | 6.21.4 |
| pypdf | PYSEC-2026-3912 | 6.21.4 |
| pypdf | PYSEC-2026-3911 | 6.21.4 |
| pypdf | PYSEC-2026-3913 | 6.21.4 |
| pypdf | PYSEC-2026-4160 | 6.21.4 |
| pypdf | PYSEC-2026-4153 | 6.21.4 |
| pypdf | PYSEC-2026-4154 | 6.21.4 |
| pypdf | PYSEC-2026-4159 | 6.21.4 |
| pypdf | PYSEC-2026-4156 | 6.21.4 |
| pypdf | PYSEC-2026-4155 | 6.21.4 |
| pypdf | PYSEC-2026-4158 | 6.21.4 |
| pypdf | PYSEC-2026-4157 | 6.21.4 |
| pypdf | CVE-2026-57204 | 6.21.4 |
| pypdf | CVE-2026-113792 | 6.21.4 |
| pypdf | CVE-2026-113795 | 6.21.4 |
| pypdf | CVE-2026-113793 | 6.21.4 |
| pypdf | CVE-2026-113794 | 6.21.4 |
| pypdf | CVE-2026-113786 | 6.21.4 |
| pypdf | CVE-2026-113791 | 6.21.4 |
| pypdf | CVE-2026-113790 | 6.21.4 |
| pypdf | CVE-2026-113789 | 6.21.4 |
| pypdf | CVE-2026-115572 | 6.21.4 |
| pypdf | CVE-2026-115585 | 6.21.4 |
| pypdf | CVE-2026-115580 | 6.21.4 |
| pypdf | CVE-2026-119208 | 6.21.4 |
| pypdf | CVE-2026-119206 | 6.21.4 |
| pypdf | CVE-2026-119209 | 6.21.4 |
| pypdf | CVE-2026-119207 | 6.21.4 |
| pypdf | CVE-2026-119203 | 6.21.4 |
| pypdf | CVE-2026-119205 | 6.21.4 |
| pypdf | CVE-2026-119204 | 6.21.4 |
| pytest | PYSEC-2026-1845 | 9.2.0 |
| pytest | PYSEC-2026-1845 | 9.2.0 |
| oauthlib | PYSEC-2026-4114 | 4.0.1 |
| oauthlib | PYSEC-2026-4114 | 4.0.1 |
| oauthlib | CVE-2026-49272 | 4.0.1 |

Уникальные прямые advisories npm перечислены ниже. Предупреждения о родительских пакетах закрыты обновлением их зависимостей; это видно в npm-after.json.

| Advisory | Описание |
|---|---|
| [GHSA-4x5r-pxfx-6jf8](https://github.com/advisories/GHSA-4x5r-pxfx-6jf8) | @babel/core: Arbitrary File Read via sourceMappingURL Comment |
| [GHSA-968p-4wvh-cqc8](https://github.com/advisories/GHSA-968p-4wvh-cqc8) | Babel has inefficient RegExp complexity in generated code with .replace when transpiling named capturing groups |
| [GHSA-82fw-gwwq-j7x9](https://github.com/advisories/GHSA-82fw-gwwq-j7x9) | Vitest: Path Traversal / Arbitrary File Read via @vitest/mocker Redirect Mock |
| [GHSA-qxg6-89mg-rqv8](https://github.com/advisories/GHSA-qxg6-89mg-rqv8) | Vitest: Code injection via unauthenticated manual mock registration |
| [GHSA-g2v6-rqmx-r4w6](https://github.com/advisories/GHSA-g2v6-rqmx-r4w6) | @vue/server-renderer: XSS via missing CR in attribute-name blacklist |
| [GHSA-jr5f-v2jv-69x6](https://github.com/advisories/GHSA-jr5f-v2jv-69x6) | axios Requests Vulnerable To Possible SSRF and Credential Leakage via Absolute URL |
| [GHSA-4hjh-wcwx-xvwj](https://github.com/advisories/GHSA-4hjh-wcwx-xvwj) | Axios is vulnerable to DoS attack through lack of data size check |
| [GHSA-3p68-rc4w-qgx5](https://github.com/advisories/GHSA-3p68-rc4w-qgx5) | Axios has a NO_PROXY Hostname Normalization Bypass that Leads to SSRF |
| [GHSA-w9j2-pvgh-6h63](https://github.com/advisories/GHSA-w9j2-pvgh-6h63) | Axios: Authentication Bypass via Prototype Pollution Gadget in `validateStatus` Merge Strategy |
| [GHSA-pmwg-cvhr-8vh7](https://github.com/advisories/GHSA-pmwg-cvhr-8vh7) | Axios: Incomplete Fix for CVE-2025-62718 — NO_PROXY Protection Bypassed via RFC 1122 Loopback Subnet (127.0.0.0/8) in Axios 1.15.0 |
| [GHSA-3w6x-2g7m-8v23](https://github.com/advisories/GHSA-3w6x-2g7m-8v23) | Axios: Invisible JSON Response Tampering via Prototype Pollution Gadget in `parseReviver` |
| [GHSA-xhjh-pmcv-23jw](https://github.com/advisories/GHSA-xhjh-pmcv-23jw) | Axios: Null Byte Injection via Reverse-Encoding in AxiosURLSearchParams |
| [GHSA-445q-vr5w-6q77](https://github.com/advisories/GHSA-445q-vr5w-6q77) | Axios: CRLF Injection in multipart/form-data body via unsanitized blob.type in formDataToStream |
| [GHSA-m7pr-hjqh-92cm](https://github.com/advisories/GHSA-m7pr-hjqh-92cm) | Axios: no_proxy bypass via IP alias allows SSRF |
| [GHSA-5c9x-8gcm-mpgx](https://github.com/advisories/GHSA-5c9x-8gcm-mpgx) | Axios' HTTP adapter-streamed uploads bypass maxBodyLength when maxRedirects: 0 |
| [GHSA-vf2m-468p-8v99](https://github.com/advisories/GHSA-vf2m-468p-8v99) | Axios: HTTP adapter streamed responses bypass maxContentLength |
| [GHSA-pf86-5x62-jrwf](https://github.com/advisories/GHSA-pf86-5x62-jrwf) | Axios: Prototype Pollution Gadgets - Response Tampering, Data Exfiltration, and Request Hijacking |
| [GHSA-6chq-wfr3-2hj9](https://github.com/advisories/GHSA-6chq-wfr3-2hj9) | Axios: Header Injection via Prototype Pollution |
| [GHSA-xx6v-rp6x-q39c](https://github.com/advisories/GHSA-xx6v-rp6x-q39c) | Axios: XSRF Token Cross-Origin Leakage via Prototype Pollution Gadget in `withXSRFToken` Boolean Coercion |
| [GHSA-43fc-jf86-j433](https://github.com/advisories/GHSA-43fc-jf86-j433) | Axios is Vulnerable to Denial of Service via __proto__ Key in mergeConfig |
| [GHSA-q8qp-cvcw-x6jj](https://github.com/advisories/GHSA-q8qp-cvcw-x6jj) | Axios has prototype pollution read-side gadgets in HTTP adapter that allow credential injection and request hijacking |
| [GHSA-fvcv-3m26-pcqx](https://github.com/advisories/GHSA-fvcv-3m26-pcqx) | Axios has Unrestricted Cloud Metadata Exfiltration via Header Injection Chain |
| [GHSA-62hf-57xw-28j9](https://github.com/advisories/GHSA-62hf-57xw-28j9) | Axios: unbounded recursion in toFormData causes DoS via deeply nested request data |
| [GHSA-hfxv-24rg-xrqf](https://github.com/advisories/GHSA-hfxv-24rg-xrqf) | Axios: Regular Expression Denial of Service (ReDoS) via Cookie Name Injection |
| [GHSA-777c-7fjr-54vf](https://github.com/advisories/GHSA-777c-7fjr-54vf) | Allocation of Resources Without Limits or Throttling in Axios |
| [GHSA-p92q-9vqr-4j8v](https://github.com/advisories/GHSA-p92q-9vqr-4j8v) | Axios: Proxy-Authorization Credential Leak to Origin Server Across HTTP-to-HTTPS Redirect in Axios Node.js HTTP Adapter |
| [GHSA-j5f8-grm9-p9fc](https://github.com/advisories/GHSA-j5f8-grm9-p9fc) | Axios: Proxy-Authorization header leaks to redirect target when proxy is re-evaluated to direct connection |
| [GHSA-3g43-6gmg-66jw](https://github.com/advisories/GHSA-3g43-6gmg-66jw) | axios Vulnerable to Credential Theft and Response Hijacking via Prototype Pollution Gadget in Config Merge |
| [GHSA-35jp-ww65-95wh](https://github.com/advisories/GHSA-35jp-ww65-95wh) | axios Vulnerable to Full Man-in-the-Middle via Prototype Pollution Gadget in `config.proxy` |
| [GHSA-898c-q2cr-xwhg](https://github.com/advisories/GHSA-898c-q2cr-xwhg) | axios has DoS & Header Injection via Prototype Pollution Read-Side Gadgets in axios merge functions |
| [GHSA-mmx7-hfxf-jppx](https://github.com/advisories/GHSA-mmx7-hfxf-jppx) | Axios: Prototype pollution gadgets can alter axios request construction |
| [GHSA-pmv8-rq9r-6j72](https://github.com/advisories/GHSA-pmv8-rq9r-6j72) | Axios: Deep formToJSON Key Recursion Can Cause Denial of Service |
| [GHSA-7q8q-rj6j-mhjq](https://github.com/advisories/GHSA-7q8q-rj6j-mhjq) | Axios: Nested axios option objects can consume polluted prototype values |
| [GHSA-jqh4-m9w3-8hp9](https://github.com/advisories/GHSA-jqh4-m9w3-8hp9) | Axios: Fetch adapter `ReadableStream` uploads bypass `maxBodyLength` |
| [GHSA-42h9-826w-cgv3](https://github.com/advisories/GHSA-42h9-826w-cgv3) | Axios: Excessive recursion in formDataToJSON can cause denial of service |
| [GHSA-vh66-26gq-q6x8](https://github.com/advisories/GHSA-vh66-26gq-q6x8) | Axios: Prototype pollution gadget in fetch adapter can alter outbound requests |
| [GHSA-9fr6-4gfg-395g](https://github.com/advisories/GHSA-9fr6-4gfg-395g) | Axios: Prototype-Pollution Gadget in the Default Instance Allows Inherited Object.prototype.method to Override HTTP Method |
| [GHSA-j8rh-479h-cp32](https://github.com/advisories/GHSA-j8rh-479h-cp32) | Axios: Header Injection via Inherited headers After Minimal Interceptor |
| [GHSA-c83g-rgw3-j3cx](https://github.com/advisories/GHSA-c83g-rgw3-j3cx) | Browserslist: Unbounded memory growth (no cache eviction) via distinct query results, leading to eventual OOM |
| [GHSA-73wf-gq98-2v4g](https://github.com/advisories/GHSA-73wf-gq98-2v4g) | Browserslist: Uncaught crash / prototype write via untrusted browserslist-stats.json custom stats (normalizeStats) |
| [GHSA-67mh-4wv8-2f99](https://github.com/advisories/GHSA-67mh-4wv8-2f99) | esbuild enables any website to send any requests to the development server and read the response |
| [GHSA-r4q5-vmmm-2653](https://github.com/advisories/GHSA-r4q5-vmmm-2653) | follow-redirects leaks Custom Authentication Headers to Cross-Domain Redirect Targets |
| [GHSA-fjxv-7rqg-78g4](https://github.com/advisories/GHSA-fjxv-7rqg-78g4) | form-data uses unsafe random function in form-data for choosing boundary |
| [GHSA-hmw2-7cc7-3qxx](https://github.com/advisories/GHSA-hmw2-7cc7-3qxx) | form-data: CRLF injection in form-data via unescaped multipart field names and filenames |
| [GHSA-3g3m-2fjr-6pw4](https://github.com/advisories/GHSA-3g3m-2fjr-6pw4) | Glob: AbortSignal cancellation bypass allows post-timeout filesystem traversal |
| [GHSA-g3hv-75wg-m249](https://github.com/advisories/GHSA-g3hv-75wg-m249) | minimatch has potential denial of service via globparts amplification |
| [GHSA-28wg-ghj8-5hjv](https://github.com/advisories/GHSA-28wg-ghj8-5hjv) | nanoid: non-secure generators can loop indefinitely with negative size |
| [GHSA-2v37-7h3g-55p8](https://github.com/advisories/GHSA-2v37-7h3g-55p8) | nanoid: custom generators can loop indefinitely when size is zero |
| [GHSA-xwg4-73v4-xw9w](https://github.com/advisories/GHSA-xwg4-73v4-xw9w) | nanoid: Integer Overflow or Wraparound |
| [GHSA-qx2v-qp2m-jg93](https://github.com/advisories/GHSA-qx2v-qp2m-jg93) | PostCSS has XSS via Unescaped </style> in its CSS Stringify Output |
| [GHSA-6g55-p6wh-862q](https://github.com/advisories/GHSA-6g55-p6wh-862q) | PostCSS: Arbitrary file read and information disclosure via attacker-controlled sourceMappingURL in CSS comments |
| [GHSA-fxqj-rqcc-2cmp](https://github.com/advisories/GHSA-fxqj-rqcc-2cmp) | PostCSS: incomplete fix of GHSA-6g55-p6wh-862q — attacker-controlled sourceMappingURL reads arbitrary .map files when `from` is unset |
| [GHSA-r28c-9q8g-f849](https://github.com/advisories/GHSA-r28c-9q8g-f849) | PostCSS: Path Traversal in Previous Source Map Auto-Loading (sourceMappingURL) leads to Arbitrary .map File Disclosure |
| [GHSA-mw96-cpmx-2vgc](https://github.com/advisories/GHSA-mw96-cpmx-2vgc) | Rollup 4 has Arbitrary File Write via Path Traversal |
| [GHSA-68fv-2mgg-jv7q](https://github.com/advisories/GHSA-68fv-2mgg-jv7q) | source-map-js allows event-loop denial of service through indexed source-map section offsets |
| [GHSA-5gmw-xhrv-c9v3](https://github.com/advisories/GHSA-5gmw-xhrv-c9v3) | Tinypool: Prototype Pollution gadget in worker options leads to Remote Code Execution |
| [GHSA-85c8-ppgw-ccpr](https://github.com/advisories/GHSA-85c8-ppgw-ccpr) | Tinypool: Prototype Pollution Gadget to RCE in run() options |
| [GHSA-x574-m823-4x7w](https://github.com/advisories/GHSA-x574-m823-4x7w) | Vite bypasses server.fs.deny when using ?raw?? |
| [GHSA-356w-63v5-8wf4](https://github.com/advisories/GHSA-356w-63v5-8wf4) | Vite has an `server.fs.deny` bypass with an invalid `request-target` |
| [GHSA-859w-5945-r5v3](https://github.com/advisories/GHSA-859w-5945-r5v3) | Vite's server.fs.deny bypassed with /. for files under project root |
| [GHSA-xcj6-pq6g-qj4x](https://github.com/advisories/GHSA-xcj6-pq6g-qj4x) | Vite allows server.fs.deny to be bypassed with .svg or relative paths |
| [GHSA-g4jq-h2w9-997c](https://github.com/advisories/GHSA-g4jq-h2w9-997c) | Vite middleware may serve files starting with the same name with the public directory |
| [GHSA-jqfw-vq24-v9c3](https://github.com/advisories/GHSA-jqfw-vq24-v9c3) | Vite's `server.fs` settings were not applied to HTML files |
| [GHSA-93m4-6634-74q7](https://github.com/advisories/GHSA-93m4-6634-74q7) | vite allows server.fs.deny bypass via backslash on Windows |
| [GHSA-4r4m-qw57-chr8](https://github.com/advisories/GHSA-4r4m-qw57-chr8) | Vite has a `server.fs.deny` bypassed for `inline` and `raw` with `?import` query |
| [GHSA-4w7w-66w2-5vf9](https://github.com/advisories/GHSA-4w7w-66w2-5vf9) | Vite Vulnerable to Path Traversal in Optimized Deps `.map` Handling |
| [GHSA-p9ff-h696-f583](https://github.com/advisories/GHSA-p9ff-h696-f583) | Vite Vulnerable to Arbitrary File Read via Vite Dev Server WebSocket |
| [GHSA-v6wh-96g9-6wx3](https://github.com/advisories/GHSA-v6wh-96g9-6wx3) | launch-editor: NTLMv2 hash disclosure via UNC path handling on Windows |
| [GHSA-698v-4r3x-3vcv](https://github.com/advisories/GHSA-698v-4r3x-3vcv) | launch-editor: escapeCmdArgs() omits % escaping on Windows |
| [GHSA-r825-w8mm-5pxw](https://github.com/advisories/GHSA-r825-w8mm-5pxw) | launch-editor: Editor CLI flag misinterpretation causing arbitrary command execution for some editors |
| [GHSA-587h-7wmj-h5pm](https://github.com/advisories/GHSA-587h-7wmj-h5pm) | launch-editor: `fs.existsSync()` existence check can be bypassed on Windows |
| [GHSA-9jrq-w75r-8gcw](https://github.com/advisories/GHSA-9jrq-w75r-8gcw) | Vite: Cross origin script execution through Vite custom middleware |
| [GHSA-rq7h-c2jc-7f22](https://github.com/advisories/GHSA-rq7h-c2jc-7f22) | Vite: Files outside `server.fs.allow` could be served when project paths match system paths on non-Windows machine |
| [GHSA-fx2h-pf6j-xcff](https://github.com/advisories/GHSA-fx2h-pf6j-xcff) | vite: `server.fs.deny` bypass on Windows alternate paths |
| [GHSA-5xrq-8626-4rwp](https://github.com/advisories/GHSA-5xrq-8626-4rwp) | When Vitest UI server is listening, arbitrary file can be read and executed |
