.PHONY: dev dev-d down test lint seed eval migrate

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

test:
	cd apps/api && uv run pytest -v
	pnpm --filter @creditledger/web test

lint:
	cd apps/api && uv run ruff check . && uv run black --check .
	pnpm --filter @creditledger/web lint
	pnpm --filter @creditledger/web typecheck

eval:
	cd apps/api && uv run python -m evals.score
