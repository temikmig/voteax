# Этап 2. Связность Preview

- Развёрнутая ревизия — `c861504be984b8b4b585abf36254bbd3b09efb5c`. [Защищённый Preview](https://voteax-preview-connectivity-h72p3rwmc-temikmigs-projects.vercel.app), deployment `dpl_6vgQEeS5wtfQrZf4Rr5q2xwN5vUQ`, статус READY.
- Vercel Services запустил Next.js и FastAPI в `iad1`. Два независимых сквозных HTTPS-прогона через авторизованный Vercel CLI прошли. Проверены главная, два прямых запроса глубокой ссылки, JavaScript из `/_next/static/`, обе ручки здоровья с нужной ревизией, подключение к базе и возврат диагностической cookie с атрибутами Secure, HttpOnly и ограниченным путём.
- Миграция `0001_baseline` применена к отдельной Neon PostgreSQL 18.7. Локальный Compose использует PostgreSQL 17.9. Проверяющая роль в Neon читает `alembic_version` через пул и не изменяет данные или схему. Подключение хранится только в секрете окружения Preview. Переменные владельца, автоматически добавленные Marketplace, удалены из Vercel.
- По отдельному разрешению выполнена одна техническая первая выкладка `dpl_CqUiwhiUMFTaVuekzD1V2zycbkud` с `--prod --skip-domain`, без доступа к Neon. Ответ Vercel подтвердил отсутствие production URL и алиасов. Продвижение сборки не выполнялось.
- На развёрнутой ревизии локально прошли `make check test build` и сквозной сценарий `vercel dev --local`. Команды подготовки и проверки описаны в [инструкции Preview](../../preview.md).
