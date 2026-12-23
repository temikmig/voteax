# Проверка Vercel Preview

Один проект Vercel Services обслуживает Next.js и FastAPI на одном домене. Корневой [vercel.json](../vercel.json) сначала направляет `/api/*` в FastAPI с сохранением префикса, затем остальные пути в Next.js. Автоматическая выкладка из Git отключена. [Конфигурация Services](https://vercel.com/docs/services/config-reference)

## Окружение

1. Используйте отдельный тестовый проект с корнем репозитория и Vercel Services. Убедитесь, что системные переменные Vercel доступны, чтобы приложение могло отличить `preview` от `production`.
2. Подключите изолированную PostgreSQL в регионе рядом с API. Для Preview API укажите пуловый `VOTEAX_DATABASE_URL` с TLS и отдельной ролью с доступом к данным. Для Alembic передайте прямой `VOTEAX_MIGRATION_DATABASE_URL` с правами на схему только процессу миграций. Если интеграция автоматически добавила учетные данные владельца, после настройки отдельной роли снимите привязку ресурса к проекту и оставьте только пуловое подключение. [Пул подключений Neon](https://neon.com/docs/connect/connection-pooling)
3. Примените миграции из проверенной ревизии в изолированной базе. Локальный `.env` для этой команды не используется. Прямой URL передаётся защищённым окружением процесса. В логи сохраняйте статус миграции и ревизию.

   ```sh
   uv run --locked --project apps/api alembic -c apps/api/alembic.ini upgrade head
   ```

4. Создайте Preview той же ревизии через CLI 69.7.0. Передайте `VOTEAX_REVISION` с её SHA и `VOTEAX_PREVIEW_PROBE=1` только этому Preview. Сохраните URL конкретного deployment.

   ```sh
   npm exec --package vercel@69.7.0 -- vercel deploy \
     --env VOTEAX_REVISION="$(git rev-parse HEAD)" --env VOTEAX_PREVIEW_PROBE=1
   ```

5. Проверьте deployment по HTTPS. Если включена защита Preview, передайте `VERCEL_AUTOMATION_BYPASS_SECRET` и `VERCEL_AUTOMATION_BYPASS_ORIGIN` с точным адресом deployment на `.vercel.app` в окружении проверяющего процесса.

   ```sh
   python3 scripts/check_preview.py https://example-preview.vercel.app "$(git rev-parse HEAD)"
   ```

Проверка запрашивает глубокую ссылку дважды, загружает реальный JavaScript из `/_next/static/`, сверяет SHA в живом API и готовность схемы PostgreSQL, а также проверяет возврат короткоживущей диагностической cookie по тому же адресу. Диагностические маршруты включаются только по явной переменной и блокируются в Vercel Production. Cookie не содержит данных пользователя.

Для приёмки автоматической выкладки откройте адрес из сводки задания `Preview`. Для входа используйте аккаунт Vercel с доступом к тестовому проекту. На этой сборке можно создать тестовый опрос, сверить адрес из QR, принять один голос и закрыть опрос. Временная база действует 72 часа. [Порядок автоматической выкладки](release.md#проверенные-preview-для-pr)

Для локальной проверки поднимите PostgreSQL, примените миграцию и запустите `npm exec --package vercel@69.7.0 -- vercel dev --local --listen 127.0.0.1:13090` с `VOTEAX_PREVIEW_PROBE=1`, `VOTEAX_REVISION=local-preview` и локальным `VOTEAX_DATABASE_URL`. Проверку запускайте с адресом `http://127.0.0.1:13090` и ревизией `local-preview`.

## Восстановление

При ошибке сохраните предыдущий рабочий Preview и отдельные тестовые данные до диагностики. Если Services недоступен для целевого проекта, проверьте два независимых проекта с проксированием `/api/*` через домен фронтенда. Повторите полный тест одного адреса, включая cookie. [Маршрутизация Services](https://vercel.com/docs/services/routing)
