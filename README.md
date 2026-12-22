# Из зала

Ведущий открывает опрос на ноутбуке, выводит QR-код на проектор, а зрители голосуют с телефонов. Проект в разработке. [Дорожная карта](docs/ROADMAP.md) описывает десять этапов до публичного демо и нагрузочного отчёта.

## Локальный запуск

Понадобятся Node.js из `.nvmrc`, pnpm из `package.json`, Python из `apps/api/.python-version`, uv из `.uv-version`, Docker с Compose и GNU Make. Для полной локальной проверки workflow также нужен `actionlint`.

```sh
make setup
make dev
```

Первая команда устанавливает зависимости из lock-файлов и копирует `.env.example` в `.env`, если локального файла ещё нет. Вторая запускает PostgreSQL, применяет миграции и запускает оба приложения. Откройте [локальную страницу](http://127.0.0.1:3000) и [проверку API](http://127.0.0.1:3000/api/v1/health/ready) по тому же адресу.

Нажмите Ctrl+C для остановки приложений. `make db-down` останавливает базу и сохраняет локальные данные. Если меняете порт PostgreSQL, обновите его в `POSTGRES_PORT` и `VOTEAX_DATABASE_URL` в `.env`.

## Проверки

| Команда                      | Что проверяет                                                       |
| ---------------------------- | ------------------------------------------------------------------- |
| `make check`                 | Типы и линтеры приложений, форматирование, OpenAPI и GitHub Actions |
| `make test`                  | Тесты фронтенда и API                                               |
| `make build`                 | Сборку Next.js и импорт приложения FastAPI                          |
| `make db-up migrate test-db` | Готовность PostgreSQL после применения миграций                     |
| `make test-postgres`         | Миграции и конкурентные транзакции опроса на PostgreSQL             |
| `make format`                | Применяет форматирование                                            |

Для интеграционных тестов один раз создайте отдельную локальную БД `poll_integration_test`. Тесты применяют миграции во временной схеме, которую удаляют после прогона. Данные приложения остаются в отдельной БД.

```sh
make db-up
docker compose exec -T db createdb -U voteax poll_integration_test
VOTEAX_TEST_POSTGRES_URL=postgresql+psycopg://voteax:voteax_dev@127.0.0.1:55432/poll_integration_test make test-postgres
```

[Проверка Vercel Preview](docs/preview.md)

### Браузерная приёмка

Поднимите локальную PostgreSQL и создайте отдельную базу `voteax_e2e`. Установите
Playwright-браузеры и запустите приёмку по адресу `127.0.0.1:13108`.

```sh
make db-up
docker compose exec -T db createdb -U voteax voteax_e2e
pnpm exec playwright install chromium --only-shell
pnpm exec playwright install webkit
VOTEAX_E2E_DB_URL=postgresql+psycopg://voteax:voteax_dev@127.0.0.1:55432/voteax_e2e make e2e
```

Команда собирает фронтенд, применяет миграции к тестовой базе и запускает оба
браузера. Тестовые сервисы автоматически останавливаются. Снимки проверенных
экранов остаются в `test-results/`. Запись браузерных трасс и видео отключена,
чтобы ссылки ведущего не попадали в артефакты CI.
