# Этап 1. Фундамент

Статус — локальные проверки завершены после восстановления места. Проверка Docker Compose перенесена на GitHub Actions. Ветка `main` до первого коммита.

## Изменения

- Монорепозиторий Next.js App Router и FastAPI с общим локальным адресом.
- PostgreSQL 17.9 через Compose, базовая миграция Alembic, ручки liveness и readiness, снимок OpenAPI.
- Makefile, локальная конфигурация, lock-файлы, проверки TypeScript и Python, базовый GitHub Actions CI и инструкция в README.

## Проверки

- `node --test apps/web/next.config.test.mjs` — 1 тест прошёл.
- `pnpm install --offline --frozen-lockfile --lockfile-only --ignore-scripts` — lock-файл принят.
- `docker compose --env-file .env.example config --quiet`, разбор YAML workflow и `make -n -j2 setup dev check test test-db build` — прошли.
- pytest без кэша и сторонних плагинов в доступном окружении Python 3.13.18 — 2 теста API прошли. Ruff и mypy в том же окружении — прошли. Prettier из доступной локальной установки — прошёл.
- Alembic `upgrade head --sql` в доступном окружении сформировал базовую миграцию PostgreSQL. OpenAPI совпал побайтно с FastAPI 0.168.4 и Starlette 1.11.2 из uv.lock и доступным Pydantic 2.14.3. Полностью зафиксированный набор зависимостей ещё требует проверки.
- Независимая статическая приёмка — ACCEPT-WITH-LIMITATIONS. Замечания к рабочему каталогу pytest и сборки, последовательности миграций и диагностике TCP исправлены.

`pnpm install --frozen-lockfile` и `uv sync --locked` упираются в ENOSPC при распаковке зависимостей. Docker не отвечает на запросы к daemon даже после запуска приложения. Полная сборка, actionlint, миграция на чистой PostgreSQL и живая проверка единого локального адреса ещё не пройдены.

## Повторная проверка

- `make setup` завершился с кодом 0. Установка использовала оба lock-файла.
- `make check` завершился с кодом 0 после исправления двух предупреждений ESLint и фиксации `allowJs`, который Next.js добавлял в tsconfig. Проверены OpenAPI с закреплёнными версиями зависимостей, TypeScript, ESLint, Stylelint, Prettier, Ruff, mypy и actionlint 1.7.7.
- `make test` завершился с кодом 0. Прошли один тест фронтенда и два теста API. Starlette предупредила о будущей замене httpx в TestClient.
- `make build` завершился с кодом 0. Next.js собрал страницы, FastAPI импортировался и сформировал OpenAPI.
- На пустой временной PostgreSQL 17.9, запущенной нативно, `make migrate test-db` завершился с кодом 0. Readiness подтвердила ожидаемую ревизию Alembic.
- Скрипт `scripts/dev.py` запустил оба приложения. Порт 8000 был занят, поэтому проверка использовала порты 13089 для Next.js и 18089 для FastAPI. Через один адрес Next.js получены 200 для страницы, JS по `/_next/static/`, liveness и readiness. Ответы проверок здоровья содержали `status: ok` и `revision: local`.
- Локальный сокет Docker Desktop по-прежнему не отвечает. В GitHub Actions добавлена проверка `make dev` на Linux с Compose. Она ждёт readiness по общему адресу, сверяет SHA и проверяет HTML страницы. Результат появится после отправки ветки.
