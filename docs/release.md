# Выпуск и восстановление

Решения по изоляции и полномочиям описаны в [ADR выпуска](ai/adr/09-release.md). Production и Preview используют разные проекты Vercel, базы Neon и ключи. Выкладку из Git отключает `vercel.json`. Изменения по одному SHA допускаются после полного успешного CI, включая Chromium и WebKit.

## Первый выпуск под контролем владельца

Workflow выпуска подготовлен для окружения GitHub `production`. Пока оно не настроено с безопасной областью секретов, владелец выполняет первый выпуск через уже авторизованные CLI и браузер. Этот путь сверяет CI тем же скриптом, что и workflow, и не переносит персональный токен Vercel или пароль мигратора в GitHub. Не запускайте локальную выкладку одновременно с workflow.

1. Владелец подтверждает первый выпуск для точного SHA. В новом проекте проверяет план, домен, готовность Production БД и точные области переменных. В `VOTEAX_DATABASE_URL` хранится только pooled TLS DSN ограниченной роли. Остальные секреты — `VOTEAX_SESSION_SECRET`, `VOTEAX_HOST_SECRET`, `VOTEAX_REF_SECRET` и `CRON_SECRET`. DSN мигратора передаётся только процессу миграции, из проверенного прямого подключения.
2. Если база ещё не подготовлена, примените миграции из проверенного коммита, указав прямой DSN через защищённое окружение, а также ожидаемые несекретные `VOTEAX_RELEASE_DB_HOST` и `VOTEAX_RELEASE_DB_NAME`. Для уже мигрированной выделенной базы готовность подтвердит защищённый кандидат до переключения домена.

   ```sh
   PYTHONPATH=apps/api uv run --locked --project apps/api python scripts/release_migrate.py
   ```

3. Используйте `gh` и Vercel CLI 69.7.0 с авторизацией владельца. Укажите точный SHA после его проверки владельцем и параметры целевого проекта. Команды не читают токены из файлов и не требуют вводить секреты в аргументы.

   ```sh
   export GH_REPO=temikmig/voteax
   export VERCEL_SCOPE=temikmigs-projects
   export VERCEL_TEAM_ID=team_mBWRufZL2qYo2yBLO4sA27Bf
   export VERCEL_PROJECT_ID=prj_xo77W5nMb5khcslaqu6VsGholrLW
   public=voteax-live.vercel.app
   sha="$(git rev-parse HEAD)"
   python3 scripts/release_verify.py production "$sha"
   archive="$(mktemp -d)"
   git archive "$sha" | tar -xf - -C "$archive"
   python3 scripts/release_cloud.py previous "$public" '' ''
   vercel deploy "$archive" --prod --skip-domain --yes --json \
     --scope "$VERCEL_SCOPE" --project "$VERCEL_PROJECT_ID" \
     --env "VOTEAX_REVISION=$sha"
   ```

4. Сохраните точный HTTPS-адрес из результата команды в `staged`. На первом выпуске откройте его в браузере с обычным входом Vercel. Проверьте главную и загруженные скрипты Next.js, `/api/v1/health/live` и `/api/v1/health/ready` со статусом `ok` и точным SHA, а также JSON 404 у валидного кода несуществующего опроса. Не отправляйте команды или голоса в эту проверку. При ошибке не назначайте домен. После успешной проверки и подтверждения владельца продвиньте тот же неизменяемый deployment.

   ```sh
   python3 scripts/release_verify.py production "$sha"
   python3 scripts/release_cloud.py previous "$public" '' ''
   vercel promote "$staged" --scope "$VERCEL_SCOPE"
   ```

После назначения домена повторите проверку только на чтение без авторизации и сверьте ID deployment в Vercel. При первом выпуске у домена ещё нет предыдущей рабочей выкладки. При ошибке до продвижения публичный домен оставляют неназначенным. При ошибке после назначения владелец проверяет состояние операции в Vercel и снимает публичный доступ к проекту до восстановления. Автоматический откат в пустом проекте невозможен.

## Последующие выпуски

`release.yml` запускает владелец с ветки `main`, повторяя полный SHA в поле подтверждения. Требуются прежний immutable hostname и его SHA. Повторный запуск в той же попытке запрещён. `production` получает переменные `VERCEL_SCOPE`, `VERCEL_TEAM_ID`, `VERCEL_PROJECT_ID`, `VERCEL_PUBLIC_HOST`, `VOTEAX_RELEASE_DB_HOST` и `VOTEAX_RELEASE_DB_NAME`, а также секреты `VERCEL_TOKEN`, `VOTEAX_MIGRATION_DATABASE_URL` и `VERCEL_AUTOMATION_BYPASS_SECRET`. Секреты добавляет владелец только в настроенное доверенное окружение. Скрипт проверки не создаёт ключ автоматизации самостоятельно и не следует перенаправлениям. [Доступность окружений и защиты GitHub](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments)

Для последующих выпусков `VOTEAX_MIGRATION_DATABASE_URL` указывает на прямое TLS-подключение отдельной роли. Ей достаточно `CONNECT` на БД, `USAGE` в схеме `public` и `SELECT` на `public.alembic_version`. Workflow сверяет ревизию только чтением и останавливается, если она отличается от целевой. Права на применение миграций требуются только при отдельно одобренной подготовке первой выкладки. Для будущей схемы сначала проверьте обратно совместимый переход на копии данных и обновите проверку выпуска. Автоматический откат данных не предусмотрен.

Защищённая сборка определяется по проекту, Production target, уникальной метке попытки и SHA из API Vercel. Перед продвижением workflow проверяет точный адрес кандидата и повторно сверяет текущий публичный deployment. Запрос изменения трафика идёт непосредственно в API Vercel с ID команды, проекта и deployment. Workflow ждёт завершения операции и проверяет, что публичный алиас указывает на ожидаемую сборку. При отказе API в журнал попадёт HTTP-статус. Ключ и тело ответа в журнале не выводятся. [Vercel API для продвижения](https://vercel.com/docs/rest-api/projects/point-production-traffic-to-a-given-deployment) · [Vercel API для отката](https://vercel.com/docs/rest-api/projects/point-production-traffic-to-a-previous-production-deployment-by-id)

После неудачной проверки публичного адреса автоматический откат выполняется только если алиас всё ещё принадлежит кандидату, нет незавершённой операции с алиасом, прежний deployment заранее проверен и его ревизия совместима. При таймауте продвижения операция Vercel может продолжаться. Сверьте фактического владельца алиаса и состояние операции через Vercel, прежде чем повторять выпуск. [Отложенное продвижение](https://vercel.com/docs/deployments/promoting-a-deployment) и [откат](https://vercel.com/docs/instant-rollback)

## Проверенные Preview для PR

После успешного CI workflow `preview.yml` автоматически проверяет открытый PR владельца из ветки этого репозитория в `main`. Проверка SHA и CI использует только GitHub и работает без облачных секретов. Выкладка выполняется отдельно, после установки флага `VOTEAX_PREVIEW_ENABLED=true`. Запуск из форка, повтор автоматического запуска и изменения уже проверенного SHA отбрасываются. Для повторной проверки владелец может явно выбрать PR и SHA через ручной dispatch из `main`.

Ограничьте окружение `preview` веткой `main`. В нём хранятся `VERCEL_TOKEN`, `PREVIEW_NEON_API_KEY` и `PREVIEW_AUTOMATION_BYPASS_SECRET`, а также переменные `PREVIEW_VERCEL_PROJECT_ID`, `PREVIEW_VERCEL_SCOPE`, `PREVIEW_NEON_PROJECT_ID`, `PREVIEW_NEON_PARENT_BRANCH_ID`, `PREVIEW_NEON_DATABASE`, `PREVIEW_NEON_MIGRATION_ROLE` и `PREVIEW_NEON_RUNTIME_ROLE`. Используйте ключи двух выделенных тестовых проектов, защищённый Vercel Services без секретов других сред и пустую ветку-шаблон Neon с раздельными ролями. [Ветки Neon через API](https://neon.com/docs/guides/branching-neon-api)

Готовый SHA собирается на Vercel. На раннере с учётными данными мигратора запускаются миграции из `main`. Если в PR изменились миграции, Preview останавливается до обращения к провайдерам. Для таких PR миграции можно проверить на локальной PostgreSQL. После выкладки workflow проверяет защиту, HTML и JavaScript, точную ревизию и сценарий создания, голоса, повтора и закрытия.

Для первой облачной проверки откройте тестовый PR владельца из ветки этого репозитория и проверьте автоматический запуск `Preview` после CI. Сравните публичный SHA до и после проверки. После закрытия PR проверьте очистку. Срок жизни ветки Neon составляет 72 часа. Очистка после закрытия PR и ежедневная очистка затрагивают только ресурсы с ожидаемыми метками репозитория и PR.
