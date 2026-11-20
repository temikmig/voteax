# Состояние проекта

- Текущий этап — 2, связность Preview. Подготовка конфигурации и проверок в работе.
- Ветка — `main`. Этап 1 закрыт на `6f408cddeb80ffcdb2e9bd7c3671fbad05a8c983`, SHA на `origin/main` совпал.
- Готовы [дорожная карта](../ROADMAP.md), приложения, Compose, Alembic, lock-файлы, команды разработки и базовый CI.
- Прошли `make setup`, `make check`, `make test` и `make build`. На временной чистой PostgreSQL 17.9 прошли миграция и `make test-db`. Страница, статика и API ответили с одного адреса.
- Docker Desktop не завершил штатный перезапуск. Локальная проверка использовала отдельную PostgreSQL той же версии. [CI на GitHub](https://github.com/temikmig/voteax/actions/runs/51060160994) подтвердил точный путь через Compose, включая `make dev`. Подробности в [отчёте этапа](handoffs/01-foundation.md).
- Пользователь разрешил создать отдельную бесплатную Neon PostgreSQL и Vercel Preview. Вход Vercel подтверждён. Локальный сценарий `vercel dev --local` прошёл, включая прямой маршрут, статику, cookie и readiness на чистой PostgreSQL 17.9.
- Созданы отдельный проект Vercel `voteax-preview-connectivity` на Hobby и Neon `voteax-preview-db` на Free в `iad1`. Миграция применена по прямому подключению.
- Следующее действие — после разрешения на передачу строки подключения сохранить в Preview секрет для ограниченной роли, затем выложить проверенную ревизию и повторить проверки на облачном адресе.
