.PHONY: dev dev-d down migrate seed eval \
	install install-api install-web \
	lint lint-api lint-web test test-api test-web \
	eval-gate build-web check check-migrations

# CI (.github/workflows/ci.yml) calls the same targets as `make check`, so a
# green `make check` on a laptop means the same thing as a green CI run.

# Minimum extraction accuracy on the mock provider (issue #6). Matches the gate main set.
EVAL_MIN_SCORE ?= 0.85
# Only used at build time by Next.js; any reachable-looking URL will do for a check build.
NEXT_PUBLIC_API_URL ?= http://localhost:8000

dev:
	docker compose up --build

dev-d:
	docker compose up --build -d

down:
	docker compose down

migrate:
	cd apps/api && uv run alembic upgrade head

seed:
	@if docker compose ps --status running api 2>/dev/null | grep -q api; then \
		docker compose exec api uv run python -m scripts.seed; \
	else \
		cd apps/api && uv run python -m scripts.seed; \
	fi

# Strict installs: both fail when a lockfile is out of date instead of quietly re-resolving.
install: install-api install-web

install-api:
	cd apps/api && uv sync --locked --dev

install-web:
	pnpm install --frozen-lockfile

lint: lint-api lint-web

lint-api:
	cd apps/api && uv run ruff check . && uv run black --check .

lint-web:
	pnpm --filter @creditledger/web lint
	pnpm --filter @creditledger/web typecheck

test: test-api test-web

test-api:
	cd apps/api && uv run pytest -v

test-web:
	pnpm --filter @creditledger/web test

eval:
	cd apps/api && uv run python -m evals.score

eval-gate:
	cd apps/api && uv run python -m evals.score --cases eval- --only text --min-score $(EVAL_MIN_SCORE)

build-web:
	NEXT_PUBLIC_API_URL=$(NEXT_PUBLIC_API_URL) pnpm --filter @creditledger/web build

# Everything CI runs that needs no database.
check: install lint test eval-gate build-web

# Applies every migration to an empty database, checks the models match the
# result, then rolls all the way back and forward again. `downgrade base`
# drops every table, so this refuses to run without an explicit throwaway URL:
#   createdb creditledger_migrations_check
#   make check-migrations MIGRATIONS_DATABASE_URL=postgresql+psycopg://localhost:5432/creditledger_migrations_check
check-migrations:
	@test -n "$(MIGRATIONS_DATABASE_URL)" || { \
		echo "Set MIGRATIONS_DATABASE_URL to a throwaway Postgres database (this drops every table in it)."; \
		exit 1; \
	}
	cd apps/api && export DATABASE_URL_SYNC="$(MIGRATIONS_DATABASE_URL)" \
		&& uv run alembic upgrade head \
		&& uv run alembic check \
		&& uv run alembic downgrade base \
		&& uv run alembic upgrade head
