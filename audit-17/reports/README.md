# T-Prepare — проверка 17 декабря 2026 года

База указана в base.txt. Патч fixes.patch применяется в корне чистого dfcc6b3 командой `git apply fixes.patch`. Готовые исходники поставляются и отдельным ZIP. Не накладывайте патч поверх готового ZIP или напрямую на development. В ZIP исключены локальная SQLite и кэш Python. Настройки внешних сервисов и секреты не включены.

## Как читать результаты

* before — исходное состояние. В первом Quality Gate нет условий сравнения. Нулевая метрика Security Hotspots зафиксирована в metrics.json и на скриншоте. Отдельная первая выгрузка hotspots API не сохранилась из-за устаревшего параметра запроса.
* intermediate — после изменения CSRF, SystemRandom и клиентских правок. Порог покрытия нового кода не пройден, остались два предупреждения.
* after — финальная версия. В issues.json только открытые замечания. В history.json все 34 закрытые записи с разрешением FIXED. В скриншоте issues.png видна история. Для общего покрытия используйте overall.png, для изменений — overview.png. В интерфейсе категории качества отличаются от классификации API. Таблица Word использует bugs, code_smells и vulnerabilities из metrics.json.
* В каждой папке есть scan.log, gate.json, данные о покрытии, журналы pytest-pinned.log и vue.log, safety.txt, safety.json, pip-audit.json. Пустой массив Safety означает отсутствие совпадений. Число пакетов указано в текстовом отчёте. В before/pytest.log дополнительный более ранний прогон с окружением от 14 декабря.
* after/smoke.log и снимки TC-01…TC-05, admin подтверждают локальные сценарии Chrome с тестовыми данными. В smoke.mjs использована адаптация сценария 987a91d для запросов с CSRF. API запускался на 127.0.0.1:18080, клиент на 127.0.0.1:5173. Пример запуска из каталога с установленным playwright-core — `node smoke.mjs final normal`. Нужна отдельная пустая тестовая БД.

## Safety

Открытая база https://github.com/pyupio/safety-db (CC BY-NC-SA 4.0), ревизия 92071b466e33095f20ea64d6a1f1ef519f3653fc от 01.12.2026. Для повторения нужны data/insecure.json и data/insecure_full.json этой ревизии. Хеши в safety-sha256.txt. Использовался Python 3.12 в отдельном окружении с safety==1.10.3, packaging==21.3, setuptools==80.10.2. Safety 3.8.1 запрашивал авторизацию, его статус сохранён отдельно. Результаты относятся к локальной базе. Вспомогательные инструменты аудита не входят в список 45 пакетов. Контрольный список со старым Django проверялся отдельно без установки этого пакета.

Из каталога отчётов после установки инструментов в отдельных окружениях выполните следующие команды с правильным путём к базе.

```sh
safety check --db /tmp/tp17-db -r dependencies/requirements.txt
safety check --db /tmp/tp17-db -r dependencies/requirements.txt --json
pip-audit --disable-pip --no-deps -r dependencies/requirements.txt -f json
```

## SonarQube

В корень копии проекта положите sonar-project.properties. В backend запустите pytest --cov --cov-report=xml --cov-report=term, в vue-project выполните npm ci и npm run test:coverage. Используйте отдельную MongoDB через TPREPARE_TEST_MONGO_URI. Для анализа из корня проекта пути в XML и LCOV приводятся к относительным. Задайте SONAR_HOST_URL и SONAR_TOKEN в окружении локального проекта t-prepare. Использовался образ sonarqube:community с digest sha256:823d10b1fb7b1524c9abd339f13caefbe52a5d1e26f5b3d436099b0aa7e941dc.

```sh
sed 's|<source>.*</source>|<source>backend/core</source>|' backend/coverage.xml > sonar-coverage.xml
sed 's|^SF:src/|SF:vue-project/src/|' vue-project/coverage/lcov.info > sonar-lcov.info
npx --yes @sonar/scan@5.1.0
```

Для сопоставимости сначала проверьте исходную версию, затем исправленную в том же проекте. В итоговой версии Vitest дополнительно включает main.js. Внешние OAuth, OpenAI и промышленное развёртывание не проверялись. Запускайте клиент и API на одном сайте с согласованными FRONTEND_ORIGINS и VITE_API_BASE_URL, иначе браузер может не передать CSRF cookie. Для записи сначала выполните GET /api/auth/csrf/ и верните поле token в X-CSRFToken вместе с cookie.
