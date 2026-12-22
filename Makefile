API := uv run --locked --project apps/api
WEB := pnpm --filter @voteax/web run

.PHONY: setup dev db-up db-down migrate contract check format test test-db test-postgres build e2e

setup:
	@test "$$(node -v)" = "v$$(cat .nvmrc)" || { echo "Выберите Node.js из .nvmrc"; exit 1; }
	@test "$$(pnpm --version)" = "9.15.9" || { echo "Выберите pnpm из package.json"; exit 1; }
	@test "$$(uv --version | cut -d ' ' -f 2)" = "$$(cat .uv-version)" || { echo "Выберите uv из .uv-version"; exit 1; }
	@test -e .env || (set -C; cp -n .env.example .env)
	pnpm install --frozen-lockfile
	uv sync --locked --project apps/api

dev: db-up
	$(MAKE) migrate
	$(API) python scripts/dev.py

db-up:
	docker compose up -d --wait --wait-timeout 60 db

db-down:
	docker compose down

migrate:
	$(API) --env-file .env alembic -c apps/api/alembic.ini upgrade head

contract:
	$(API) python apps/api/export_openapi.py --check
	pnpm contract:types:check

check: contract
	$(WEB) check
	pnpm format:check
	$(API) ruff check --config apps/api/pyproject.toml apps/api scripts
	$(API) ruff format --check --config apps/api/pyproject.toml apps/api scripts
	cd apps/api && uv run --locked mypy
	actionlint

format:
	pnpm format
	$(API) ruff check --fix --config apps/api/pyproject.toml apps/api scripts
	$(API) ruff format --config apps/api/pyproject.toml apps/api scripts

test:
	$(WEB) test
	cd apps/api && uv run --locked pytest

test-db:
	$(API) --env-file .env python apps/api/check_database.py

test-postgres:
	@test -n "$$VOTEAX_TEST_POSTGRES_URL" || { echo "Укажите VOTEAX_TEST_POSTGRES_URL для изолированной тестовой БД"; exit 1; }
	cd apps/api && uv run --locked pytest tests/test_poll_postgres.py tests/test_poll_http.py

build:
	$(WEB) build
	cd apps/api && uv run --locked python -c "from app.main import app; assert app.openapi()"

e2e:
	@test -n "$$VOTEAX_E2E_DB_URL" || { echo "Укажите VOTEAX_E2E_DB_URL для локальной базы voteax_e2e"; exit 1; }
	API_INTERNAL_URL=http://127.0.0.1:18108 $(WEB) build
	pnpm exec playwright test $(PLAYWRIGHT_ARGS)
